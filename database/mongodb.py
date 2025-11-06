"""MongoDB connection and operations using Motor async driver."""

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase, AsyncIOMotorCollection
from typing import Optional, Dict, Any, List
from datetime import datetime
import gzip
import base64

from utilities import settings, get_logger
from .models import BookSchema, ChangeLogSchema, CrawlSessionSchema

logger = get_logger(__name__)


class MongoDB:
    """MongoDB connection manager and operations."""

    def __init__(self):
        self.client: Optional[AsyncIOMotorClient] = None
        self.db: Optional[AsyncIOMotorDatabase] = None

    async def connect(self):
        """Establish connection to MongoDB."""
        try:
            self.client = AsyncIOMotorClient(
                settings.mongodb_uri,
                maxPoolSize=50,  # Support high concurrency
                minPoolSize=10,   # Keep connections ready
                maxIdleTimeMS=45000,  # Close idle connections after 45s
                serverSelectionTimeoutMS=5000  # Fail fast on connection issues
            )
            self.db = self.client[settings.database_name]

            # Test connection
            await self.client.admin.command('ping')
            logger.info(f"Connected to MongoDB: {settings.database_name}")

            # Create indexes
            await self._create_indexes()
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            raise

    async def disconnect(self):
        """Close MongoDB connection."""
        if self.client:
            self.client.close()
            logger.info("Disconnected from MongoDB")

    async def _create_indexes(self):
        """Create database indexes for efficient querying."""
        logger.info("Creating database indexes...")

        # Books collection indexes
        books_collection = self.db.books
        await books_collection.create_index("source_url", unique=True)
        await books_collection.create_index("book_id", unique=True)
        await books_collection.create_index("category")
        await books_collection.create_index("price_incl_tax")
        await books_collection.create_index("rating")
        await books_collection.create_index("metadata.last_updated_at")
        await books_collection.create_index("content_hash")

        # Change logs collection indexes
        change_logs_collection = self.db.change_logs
        await change_logs_collection.create_index("book_id")
        await change_logs_collection.create_index([("timestamp", -1)])
        await change_logs_collection.create_index("change_type")

        # Crawl sessions collection indexes
        sessions_collection = self.db.crawl_sessions
        await sessions_collection.create_index("session_id", unique=True)
        await sessions_collection.create_index([("started_at", -1)])

        logger.info("Database indexes created successfully")

    @property
    def books(self) -> AsyncIOMotorCollection:
        """Get books collection."""
        return self.db.books

    @property
    def change_logs(self) -> AsyncIOMotorCollection:
        """Get change_logs collection."""
        return self.db.change_logs

    @property
    def crawl_sessions(self) -> AsyncIOMotorCollection:
        """Get crawl_sessions collection."""
        return self.db.crawl_sessions

    @staticmethod
    def compress_html(html: str) -> str:
        """Compress HTML content using gzip and base64 encode."""
        compressed = gzip.compress(html.encode('utf-8'))
        return base64.b64encode(compressed).decode('utf-8')

    @staticmethod
    def decompress_html(compressed: str) -> str:
        """
        Decompress base64 encoded gzipped HTML.

        Args:
            compressed: Base64 encoded gzipped HTML string

        Returns:
            Decompressed HTML string

        Raises:
            ValueError: If decompression fails due to corrupted data
        """
        try:
            decoded = base64.b64decode(compressed.encode('utf-8'))
            return gzip.decompress(decoded).decode('utf-8')
        except (base64.binascii.Error, gzip.BadGzipFile, UnicodeDecodeError) as e:
            logger.error(f"Failed to decompress HTML: {e}")
            raise ValueError(f"Corrupted HTML data: {e}")

    async def insert_book(self, book: BookSchema) -> str:
        """
        Insert a new book into the database.

        Args:
            book: BookSchema instance

        Returns:
            Inserted document ID
        """
        # Compress raw HTML if present
        book_dict = book.model_dump()
        if book_dict.get('raw_html'):
            book_dict['raw_html'] = self.compress_html(book_dict['raw_html'])

        result = await self.books.insert_one(book_dict)
        logger.info(f"Inserted book: {book.name} (ID: {book.book_id})")
        return str(result.inserted_id)

    async def update_book(self, book_id: str, update_data: Dict[str, Any]) -> bool:
        """
        Update an existing book.

        Args:
            book_id: Book ID
            update_data: Dictionary of fields to update

        Returns:
            True if updated, False if not found
        """
        # Compress raw HTML if present in update
        if update_data.get('raw_html'):
            update_data['raw_html'] = self.compress_html(update_data['raw_html'])

        update_data['metadata.last_updated_at'] = datetime.utcnow()

        result = await self.books.update_one(
            {"book_id": book_id},
            {"$set": update_data}
        )

        if result.modified_count > 0:
            logger.info(f"Updated book: {book_id}")
            return True
        return False

    async def update_book_timestamp(self, book_id: str) -> bool:
        """
        Update only the last_check_at timestamp for a book.
        Used when book data hasn't changed but we want to track that it was verified.

        Args:
            book_id: Book ID

        Returns:
            True if updated, False if not found
        """
        result = await self.books.update_one(
            {"book_id": book_id},
            {"$set": {"metadata.last_check_at": datetime.utcnow()}}
        )

        return result.modified_count > 0

    async def get_book_by_id(self, book_id: str) -> Optional[Dict[str, Any]]:
        """Get book by book_id."""
        book = await self.books.find_one({"book_id": book_id})

        # Decompress HTML if present
        if book and book.get('raw_html'):
            try:
                book['raw_html'] = self.decompress_html(book['raw_html'])
            except ValueError as e:
                logger.warning(f"Skipping corrupted HTML for book {book_id}: {e}")
                book['raw_html'] = None

        return book

    async def get_book_by_url(self, source_url: str) -> Optional[Dict[str, Any]]:
        """Get book by source URL."""
        book = await self.books.find_one({"source_url": source_url})

        # Decompress HTML if present
        if book and book.get('raw_html'):
            try:
                book['raw_html'] = self.decompress_html(book['raw_html'])
            except ValueError as e:
                logger.warning(f"Skipping corrupted HTML for URL {source_url}: {e}")
                book['raw_html'] = None

        return book

    async def get_books(
        self,
        category: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        rating: Optional[int] = None,
        sort_by: str = "rating",
        page: int = 1,
        limit: int = 20
    ) -> tuple[List[Dict[str, Any]], int]:
        """
        Get books with filtering, sorting, and pagination.

        Args:
            category: Filter by category
            min_price: Minimum price filter
            max_price: Maximum price filter
            rating: Filter by rating
            sort_by: Sort field (rating, price, reviews)
            page: Page number (1-indexed)
            limit: Items per page

        Returns:
            Tuple of (books list, total count)
        """
        # Build query filter
        query = {}
        if category:
            query['category'] = category
        if min_price is not None:
            query['price_incl_tax'] = query.get('price_incl_tax', {})
            query['price_incl_tax']['$gte'] = min_price
        if max_price is not None:
            query['price_incl_tax'] = query.get('price_incl_tax', {})
            query['price_incl_tax']['$lte'] = max_price
        if rating is not None:
            query['rating'] = rating

        # Build sort criteria
        sort_map = {
            'rating': [('rating', -1)],
            'price': [('price_incl_tax', 1)],
            'price_desc': [('price_incl_tax', -1)],
            'reviews': [('num_reviews', -1)]
        }
        sort_criteria = sort_map.get(sort_by, [('rating', -1)])

        # Get total count
        total = await self.books.count_documents(query)

        # Get paginated results
        skip = (page - 1) * limit
        cursor = self.books.find(query).sort(sort_criteria).skip(skip).limit(limit)
        books = await cursor.to_list(length=limit)

        # Remove compressed HTML from results (too large)
        for book in books:
            if 'raw_html' in book:
                del book['raw_html']

        return books, total

    async def get_distinct_categories(self) -> List[str]:
        """
        Get list of distinct book categories.

        Returns:
            Sorted list of unique categories
        """
        categories = await self.books.distinct("category")
        return sorted(categories)

    async def get_books_count_by_category(self) -> Dict[str, int]:
        """
        Get count of books grouped by category using aggregation.

        Returns:
            Dictionary mapping category names to counts
        """
        pipeline = [
            {"$group": {"_id": "$category", "count": {"$sum": 1}}},
            {"$sort": {"_id": 1}}
        ]

        result = {}
        async for doc in self.books.aggregate(pipeline):
            result[doc['_id']] = doc['count']

        return result

    async def insert_change_log(self, change_log: ChangeLogSchema) -> str:
        """Insert a change log entry."""
        result = await self.change_logs.insert_one(change_log.model_dump())
        logger.info(f"Logged change: {change_log.change_type} for book {change_log.book_id}")
        return str(result.inserted_id)

    async def bulk_insert_change_logs(self, change_logs: List[ChangeLogSchema]) -> List[str]:
        """
        Bulk insert multiple change log entries.

        Args:
            change_logs: List of ChangeLogSchema instances

        Returns:
            List of inserted document IDs
        """
        if not change_logs:
            return []

        # Convert all change logs to dictionaries
        change_log_dicts = [log.model_dump() for log in change_logs]

        # Bulk insert
        result = await self.change_logs.insert_many(change_log_dicts)
        logger.info(f"Bulk inserted {len(change_logs)} change logs")

        return [str(id) for id in result.inserted_ids]

    async def get_change_logs(
        self,
        change_type: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        page: int = 1,
        limit: int = 20
    ) -> tuple[List[Dict[str, Any]], int]:
        """Get change logs with filtering and pagination."""
        query = {}
        if change_type:
            query['change_type'] = change_type
        if start_date or end_date:
            query['timestamp'] = {}
            if start_date:
                query['timestamp']['$gte'] = start_date
            if end_date:
                query['timestamp']['$lte'] = end_date

        total = await self.change_logs.count_documents(query)
        skip = (page - 1) * limit

        cursor = self.change_logs.find(query).sort([('timestamp', -1)]).skip(skip).limit(limit)
        logs = await cursor.to_list(length=limit)

        return logs, total

    async def create_crawl_session(self, session: CrawlSessionSchema) -> str:
        """Create a new crawl session."""
        result = await self.crawl_sessions.insert_one(session.model_dump())
        logger.info(f"Created crawl session: {session.session_id}")
        return str(result.inserted_id)

    async def update_crawl_session(self, session_id: str, update_data: Dict[str, Any]) -> bool:
        """Update crawl session."""
        result = await self.crawl_sessions.update_one(
            {"session_id": session_id},
            {"$set": update_data}
        )
        return result.modified_count > 0

    async def get_incomplete_sessions(self) -> List[Dict[str, Any]]:
        """Get all incomplete crawl sessions for resuming."""
        cursor = self.crawl_sessions.find({"status": "in_progress"})
        return await cursor.to_list(length=None)


# Global database instance
_db_instance: Optional[MongoDB] = None


async def get_database() -> MongoDB:
    """Get or create global database instance."""
    global _db_instance
    if _db_instance is None:
        _db_instance = MongoDB()
        await _db_instance.connect()
    return _db_instance
