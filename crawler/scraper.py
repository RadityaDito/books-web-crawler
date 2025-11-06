"""Main crawler implementation with async support and resumability."""

import asyncio
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from asyncio import Semaphore

import httpx

from utilities import settings, get_logger, generate_content_hash
from database import MongoDB, BookSchema, CrawlSessionSchema, SessionStatus, ChangeLogSchema, ChangeType
from .parser import parse_listing_page, parse_book_detail, get_next_page_url, validate_book_data
from .resilience import retry_on_http_error, CrawlerError

logger = get_logger(__name__)


class Crawler:
    """
    Async web crawler for books.toscrape.com with resilience and resumability.
    """

    def __init__(self, db: MongoDB):
        """
        Initialize crawler.

        Args:
            db: MongoDB instance
        """
        self.db = db
        self.base_url = settings.crawler_base_url
        self.client: Optional[httpx.AsyncClient] = None
        self.session_id: Optional[str] = None
        self.semaphore = Semaphore(settings.crawler_concurrent_requests)

    async def __aenter__(self):
        """Async context manager entry."""
        self.client = httpx.AsyncClient(
            timeout=30.0,
            headers={
                'User-Agent': 'Mozilla/5.0 (compatible; BooksCrawler/1.0)',
                'Accept': 'text/html,application/xhtml+xml',
            },
            follow_redirects=True
        )
        logger.info("Crawler initialized")
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.client:
            await self.client.aclose()
            logger.info("Crawler closed")

    @retry_on_http_error()
    async def fetch_page(self, url: str) -> str:
        """
        Fetch a single page with retry logic.

        Args:
            url: Absolute URL to fetch

        Returns:
            HTML content as string

        Raises:
            httpx.HTTPError: After all retries exhausted
        """
        if not self.client:
            raise CrawlerError("Crawler not initialized. Use async context manager.")

        logger.debug(f"Fetching: {url}")
        response = await self.client.get(url)
        response.raise_for_status()
        return response.text

    async def crawl_book_detail(self, book_url: str) -> Optional[Dict[str, Any]]:
        """
        Fetch and parse a single book detail page.

        Args:
            book_url: Book detail page URL

        Returns:
            Book data dictionary or None if failed
        """
        try:
            # Rate limiting
            await asyncio.sleep(settings.crawler_request_delay)

            # Fetch HTML
            html = await self.fetch_page(book_url)

            # Parse book data
            book_data = parse_book_detail(html, book_url, self.base_url)

            # Validate required fields
            if not validate_book_data(book_data):
                logger.warning(f"Invalid book data for {book_url}")
                return None

            # Generate content hash
            book_data['content_hash'] = generate_content_hash(book_data)

            return book_data

        except httpx.HTTPError as e:
            logger.error(f"HTTP error crawling book {book_url}: {e}")
            return None
        except (KeyError, ValueError, AttributeError) as e:
            logger.error(f"Parsing error for book {book_url}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error crawling book {book_url}: {e}")
            return None

    async def crawl_listing_page(self, page_url: str) -> List[str]:
        """
        Fetch and extract book URLs from a listing page.

        Args:
            page_url: Listing page URL

        Returns:
            List of book detail URLs
        """
        try:
            html = await self.fetch_page(page_url)
            book_urls = parse_listing_page(html, page_url)
            return book_urls
        except Exception as e:
            logger.error(f"Error crawling listing page {page_url}: {e}")
            return []

    def _detect_and_log_changes(
        self,
        old_book: Dict[str, Any],
        new_book: Dict[str, Any]
    ) -> List[ChangeLogSchema]:
        """
        Detect changes between old and new book data and return them.

        Args:
            old_book: Existing book data from database
            new_book: Newly crawled book data

        Returns:
            List of detected changes
        """
        changes = []
        book_id = new_book['book_id']

        # Check content hash first for quick comparison
        # Recalculate old hash from actual field values to detect manual DB changes
        old_hash = generate_content_hash(old_book)
        new_hash = new_book.get('content_hash', generate_content_hash(new_book))

        if old_hash == new_hash:
            # No changes detected
            return changes

        # Price changes
        if old_book.get('price_incl_tax') != new_book.get('price_incl_tax'):
            change = ChangeLogSchema(
                book_id=book_id,
                change_type=ChangeType.PRICE_CHANGE,
                old_values={'price_incl_tax': old_book.get('price_incl_tax')},
                new_values={'price_incl_tax': new_book.get('price_incl_tax')},
                details=f"Price changed from £{old_book.get('price_incl_tax')} "
                       f"to £{new_book.get('price_incl_tax')}"
            )
            changes.append(change)
            logger.info(f"Price change detected for {new_book.get('name')}")

        # Availability changes
        if old_book.get('availability') != new_book.get('availability'):
            change = ChangeLogSchema(
                book_id=book_id,
                change_type=ChangeType.AVAILABILITY_CHANGE,
                old_values={'availability': old_book.get('availability')},
                new_values={'availability': new_book.get('availability')},
                details=f"Availability changed from '{old_book.get('availability')}' "
                       f"to '{new_book.get('availability')}'"
            )
            changes.append(change)
            logger.info(f"Availability change detected for {new_book.get('name')}")

        # Rating changes
        if old_book.get('rating') != new_book.get('rating'):
            change = ChangeLogSchema(
                book_id=book_id,
                change_type=ChangeType.RATING_CHANGE,
                old_values={'rating': old_book.get('rating')},
                new_values={'rating': new_book.get('rating')},
                details=f"Rating changed from {old_book.get('rating')} "
                       f"to {new_book.get('rating')} stars"
            )
            changes.append(change)
            logger.info(f"Rating change detected for {new_book.get('name')}")

        # Review count changes
        if old_book.get('num_reviews') != new_book.get('num_reviews'):
            change = ChangeLogSchema(
                book_id=book_id,
                change_type=ChangeType.CONTENT_UPDATE,
                old_values={'num_reviews': old_book.get('num_reviews')},
                new_values={'num_reviews': new_book.get('num_reviews')},
                details=f"Review count changed from {old_book.get('num_reviews')} "
                       f"to {new_book.get('num_reviews')}"
            )
            changes.append(change)
            logger.info(f"Review count change detected for {new_book.get('name')}")

        return changes

    async def process_book_batch(self, book_urls: List[str]) -> tuple[int, int]:
        """
        Process a batch of books concurrently.

        Args:
            book_urls: List of book detail URLs

        Returns:
            Tuple of (successful_count, failed_count)
        """
        # Collect all change logs for batch insert
        batch_changes = []

        async def process_single_book(url: str) -> bool:
            """Process a single book with semaphore limit."""
            async with self.semaphore:
                book_data = await self.crawl_book_detail(url)

                if not book_data:
                    return False

                # Check if book already exists
                existing_book = await self.db.get_book_by_url(url)

                try:
                    if existing_book:
                        # Detect changes before updating (returns list of changes)
                        changes = self._detect_and_log_changes(existing_book, book_data)

                        # Only update if there are changes
                        if changes:
                            batch_changes.extend(changes)
                            await self.db.update_book(
                                book_data['book_id'],
                                book_data
                            )
                            logger.info(f"Updated: {book_data['name']} ({len(changes)} changes)")
                        else:
                            # Just update the last_check_at timestamp
                            await self.db.update_book_timestamp(book_data['book_id'])
                            logger.debug(f"No changes for: {book_data['name']}")
                    else:
                        # Insert new book (this is a new book, log it)
                        book_schema = BookSchema(**book_data)
                        await self.db.insert_book(book_schema)

                        # Log as new book
                        change = ChangeLogSchema(
                            book_id=book_data['book_id'],
                            change_type=ChangeType.NEW_BOOK,
                            old_values={},
                            new_values={'name': book_data['name']},
                            details=f"New book added: {book_data['name']}"
                        )
                        batch_changes.append(change)
                        logger.info(f"Inserted: {book_data['name']}")

                    return True

                except (KeyError, ValueError) as e:
                    logger.error(f"Data validation error for book {url}: {e}")
                    logger.error(f"Book data: {book_data}")
                    return False
                except Exception as e:
                    logger.error(f"Database error saving book {url}: {e}")
                    logger.error(f"Book data: {book_data}")
                    return False

        # Process all books concurrently
        tasks = [process_single_book(url) for url in book_urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Batch insert all change logs
        if batch_changes:
            try:
                await self.db.bulk_insert_change_logs(batch_changes)
                logger.info(f"Batch inserted {len(batch_changes)} change logs")
            except Exception as e:
                logger.error(f"Error batch inserting change logs: {e}")

        # Count successes and failures
        successful = sum(1 for r in results if r is True)
        failed = len(results) - successful

        return successful, failed

    async def crawl_all(self, resume: bool = False) -> Dict[str, Any]:
        """
        Crawl all books from the website with pagination.

        Args:
            resume: Whether to resume from last incomplete session

        Returns:
            Dictionary with crawl statistics
        """
        # Create or resume crawl session
        if resume:
            incomplete_sessions = await self.db.get_incomplete_sessions()
            if incomplete_sessions:
                session_data = incomplete_sessions[0]
                self.session_id = session_data['session_id']
                start_url = session_data.get('last_successful_url') or self.base_url
                logger.info(f"Resuming session {self.session_id} from {start_url}")
            else:
                resume = False

        if not resume:
            self.session_id = str(uuid.uuid4())
            session = CrawlSessionSchema(session_id=self.session_id)
            await self.db.create_crawl_session(session)
            start_url = self.base_url
            logger.info(f"Starting new crawl session: {self.session_id}")

        # Initialize stats
        stats = {
            'session_id': self.session_id,
            'pages_crawled': 0,
            'books_processed': 0,
            'books_successful': 0,
            'books_failed': 0,
            'errors': []
        }

        current_page_url = start_url
        page_num = 1

        try:
            while current_page_url:
                logger.info(f"Processing page {page_num}: {current_page_url}")

                # Fetch listing page
                try:
                    listing_html = await self.fetch_page(current_page_url)
                except Exception as e:
                    error_msg = f"Failed to fetch listing page {current_page_url}: {e}"
                    logger.error(error_msg)
                    stats['errors'].append(error_msg)
                    break

                # Extract book URLs (pass current page URL for proper relative path resolution)
                book_urls = parse_listing_page(listing_html, current_page_url)
                logger.info(f"Found {len(book_urls)} books on page {page_num}")

                # Process books in parallel
                successful, failed = await self.process_book_batch(book_urls)

                # Update stats
                stats['pages_crawled'] += 1
                stats['books_processed'] += len(book_urls)
                stats['books_successful'] += successful
                stats['books_failed'] += failed

                # Update session in database
                await self.db.update_crawl_session(
                    self.session_id,
                    {
                        'pages_crawled': stats['pages_crawled'],
                        'books_processed': stats['books_processed'],
                        'last_successful_url': current_page_url
                    }
                )

                # Get next page URL (pass current page for proper relative URL resolution)
                next_url = get_next_page_url(listing_html, current_page_url)
                if not next_url:
                    logger.info("Reached last page")
                    break

                current_page_url = next_url
                page_num += 1

                # Small delay between pages
                await asyncio.sleep(1)

            # Mark session as completed
            await self.db.update_crawl_session(
                self.session_id,
                {
                    'status': SessionStatus.COMPLETED,
                    'completed_at': datetime.utcnow()
                }
            )

            logger.info(f"Crawl completed: {stats['books_successful']} successful, "
                       f"{stats['books_failed']} failed")

        except Exception as e:
            logger.error(f"Crawl failed: {e}")
            stats['errors'].append(str(e))

            # Mark session as failed
            await self.db.update_crawl_session(
                self.session_id,
                {
                    'status': SessionStatus.FAILED,
                    'errors': stats['errors']
                }
            )

        return stats


async def run_crawler(resume: bool = False) -> Dict[str, Any]:
    """
    Convenience function to run the crawler.

    Args:
        resume: Whether to resume from last incomplete session

    Returns:
        Crawl statistics dictionary
    """
    from database import get_database

    db = await get_database()

    async with Crawler(db) as crawler:
        stats = await crawler.crawl_all(resume=resume)
        return stats


if __name__ == "__main__":
    # Run crawler from command line
    import sys

    resume_flag = "--resume" in sys.argv

    logger.info("Starting crawler...")
    result = asyncio.run(run_crawler(resume=resume_flag))

    logger.info(f"Crawl complete. Statistics: {result}")
