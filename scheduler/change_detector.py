"""Change detection logic for monitoring book updates.

NOTE: Change detection is now integrated directly into the crawler (crawler/scraper.py).
This module is kept for backward compatibility and testing purposes only.
The crawler's _detect_and_log_changes() method should be used in production.
"""

from datetime import datetime
from typing import Dict, List, Any, Optional
from database import MongoDB, ChangeLogSchema, ChangeType
from utilities import get_logger, generate_content_hash

logger = get_logger(__name__)


class ChangeDetector:
    """
    Detects changes in book data by comparing current crawl with stored data.

    DEPRECATED: This class is no longer used in the main crawl workflow.
    Change detection is now handled directly in crawler/scraper.py for better performance.
    This class is kept for unit testing purposes only.
    """

    def __init__(self, db: MongoDB):
        """
        Initialize change detector.

        Args:
            db: MongoDB instance
        """
        self.db = db

    async def detect_changes(
        self,
        crawled_books: List[Dict[str, Any]]
    ) -> Dict[str, List[ChangeLogSchema]]:
        """
        Detect changes between crawled books and stored books.

        Args:
            crawled_books: List of newly crawled book data

        Returns:
            Dictionary with change types and corresponding change logs
        """
        changes = {
            'new_books': [],
            'price_changes': [],
            'availability_changes': [],
            'rating_changes': [],
            'content_updates': []
        }

        for crawled_book in crawled_books:
            source_url = crawled_book.get('source_url')
            if not source_url:
                continue

            # Check if book exists in database
            existing_book = await self.db.get_book_by_url(source_url)

            if not existing_book:
                # New book detected
                change_log = ChangeLogSchema(
                    book_id=crawled_book['book_id'],
                    change_type=ChangeType.NEW_BOOK,
                    new_values={
                        'name': crawled_book.get('name'),
                        'category': crawled_book.get('category'),
                        'price_incl_tax': crawled_book.get('price_incl_tax')
                    },
                    details=f"New book added: {crawled_book.get('name')}"
                )
                changes['new_books'].append(change_log)
                await self.db.insert_change_log(change_log)
                logger.info(f"New book detected: {crawled_book.get('name')}")

            else:
                # Check for changes in existing book
                detected_changes = await self._compare_books(existing_book, crawled_book)

                for change in detected_changes:
                    change_type_key = f"{change.change_type.value}s"
                    if change_type_key in changes:
                        changes[change_type_key].append(change)
                    await self.db.insert_change_log(change)

        return changes

    async def _compare_books(
        self,
        old_book: Dict[str, Any],
        new_book: Dict[str, Any]
    ) -> List[ChangeLogSchema]:
        """
        Compare old and new book data to detect specific changes.

        Args:
            old_book: Existing book data from database
            new_book: Newly crawled book data

        Returns:
            List of detected changes
        """
        changes = []
        book_id = new_book['book_id']

        # Check content hash first for quick comparison
        old_hash = old_book.get('content_hash', '')
        new_hash = generate_content_hash(new_book)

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

        # Other content updates (reviews, description, etc.)
        other_changes = {}
        if old_book.get('num_reviews') != new_book.get('num_reviews'):
            other_changes['num_reviews'] = {
                'old': old_book.get('num_reviews'),
                'new': new_book.get('num_reviews')
            }

        if other_changes:
            change = ChangeLogSchema(
                book_id=book_id,
                change_type=ChangeType.CONTENT_UPDATE,
                old_values=other_changes,
                new_values={k: v['new'] for k, v in other_changes.items()},
                details=f"Content updated for {new_book.get('name')}"
            )
            changes.append(change)

        return changes

    async def get_recent_changes(
        self,
        hours: int = 24,
        change_type: Optional[ChangeType] = None
    ) -> List[Dict[str, Any]]:
        """
        Get recent changes from the database.

        Args:
            hours: Number of hours to look back
            change_type: Optional filter by change type

        Returns:
            List of change logs
        """
        from datetime import timedelta

        start_date = datetime.utcnow() - timedelta(hours=hours)

        query_filter = change_type.value if change_type else None

        logs, _ = await self.db.get_change_logs(
            change_type=query_filter,
            start_date=start_date,
            limit=1000
        )

        return logs


async def detect_and_log_changes(crawled_books: List[Dict[str, Any]]) -> Dict[str, int]:
    """
    Convenience function to detect and log changes.

    Args:
        crawled_books: List of crawled book data

    Returns:
        Summary of detected changes
    """
    from database import get_database

    db = await get_database()
    detector = ChangeDetector(db)

    changes = await detector.detect_changes(crawled_books)

    summary = {
        'new_books': len(changes['new_books']),
        'price_changes': len(changes['price_changes']),
        'availability_changes': len(changes['availability_changes']),
        'rating_changes': len(changes['rating_changes']),
        'content_updates': len(changes['content_updates'])
    }

    logger.info(f"Change detection complete: {summary}")
    return summary
