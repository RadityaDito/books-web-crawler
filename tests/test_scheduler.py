"""Tests for scheduler and change detection."""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

from scheduler.change_detector import ChangeDetector
from database.models import ChangeType
from utilities.hashing import generate_content_hash


class TestChangeDetector:
    """Test change detection logic."""

    @pytest.fixture
    def mock_db(self):
        """Create mock database."""
        db = MagicMock()
        db.get_book_by_url = AsyncMock()
        db.insert_change_log = AsyncMock()
        return db

    @pytest.fixture
    def detector(self, mock_db):
        """Create change detector with mock DB."""
        return ChangeDetector(mock_db)

    @pytest.mark.asyncio
    async def test_detect_new_book(self, detector, mock_db):
        """Test detection of new books."""
        # Mock no existing book
        mock_db.get_book_by_url.return_value = None

        new_book = {
            'book_id': '1234',
            'name': 'New Book',
            'category': 'Fiction',
            'source_url': 'https://example.com/book1',
            'price_incl_tax': 10.99,
            'price_excl_tax': 10.99,
            'availability': 'In stock',
            'rating': 4,
            'num_reviews': 0
        }

        changes = await detector.detect_changes([new_book])

        assert len(changes['new_books']) == 1
        assert changes['new_books'][0].change_type == ChangeType.NEW_BOOK
        assert changes['new_books'][0].book_id == '1234'

    @pytest.mark.asyncio
    async def test_detect_price_change(self, detector, mock_db):
        """Test detection of price changes."""
        old_book = {
            'book_id': '1234',
            'name': 'Test Book',
            'price_incl_tax': 10.99,
            'price_excl_tax': 10.99,
            'availability': 'In stock',
            'rating': 4,
            'num_reviews': 0,
            'content_hash': generate_content_hash({
                'name': 'Test Book',
                'price_incl_tax': 10.99,
                'price_excl_tax': 10.99,
                'availability': 'In stock',
                'rating': 4,
                'num_reviews': 0
            })
        }

        new_book = old_book.copy()
        new_book['price_incl_tax'] = 12.99
        new_book['source_url'] = 'https://example.com/book1'

        mock_db.get_book_by_url.return_value = old_book

        # Compare books directly
        changes = await detector._compare_books(old_book, new_book)

        assert len(changes) > 0
        price_changes = [c for c in changes if c.change_type == ChangeType.PRICE_CHANGE]
        assert len(price_changes) == 1
        assert price_changes[0].old_values['price_incl_tax'] == 10.99
        assert price_changes[0].new_values['price_incl_tax'] == 12.99

    @pytest.mark.asyncio
    async def test_detect_availability_change(self, detector, mock_db):
        """Test detection of availability changes."""
        old_book = {
            'book_id': '1234',
            'name': 'Test Book',
            'price_incl_tax': 10.99,
            'price_excl_tax': 10.99,
            'availability': 'In stock (10 available)',
            'rating': 4,
            'num_reviews': 0,
            'content_hash': 'old_hash'
        }

        new_book = old_book.copy()
        new_book['availability'] = 'Out of stock'

        changes = await detector._compare_books(old_book, new_book)

        availability_changes = [c for c in changes if c.change_type == ChangeType.AVAILABILITY_CHANGE]
        assert len(availability_changes) == 1

    @pytest.mark.asyncio
    async def test_detect_rating_change(self, detector, mock_db):
        """Test detection of rating changes."""
        old_book = {
            'book_id': '1234',
            'name': 'Test Book',
            'price_incl_tax': 10.99,
            'price_excl_tax': 10.99,
            'availability': 'In stock',
            'rating': 3,
            'num_reviews': 0,
            'content_hash': 'old_hash'
        }

        new_book = old_book.copy()
        new_book['rating'] = 5

        changes = await detector._compare_books(old_book, new_book)

        rating_changes = [c for c in changes if c.change_type == ChangeType.RATING_CHANGE]
        assert len(rating_changes) == 1
        assert rating_changes[0].old_values['rating'] == 3
        assert rating_changes[0].new_values['rating'] == 5

    @pytest.mark.asyncio
    async def test_no_change_detected(self, detector, mock_db):
        """Test when no changes are detected."""
        book = {
            'book_id': '1234',
            'name': 'Test Book',
            'price_incl_tax': 10.99,
            'price_excl_tax': 10.99,
            'availability': 'In stock',
            'rating': 4,
            'num_reviews': 0
        }

        # Generate same hash for both
        content_hash = generate_content_hash(book)
        old_book = book.copy()
        old_book['content_hash'] = content_hash

        new_book = book.copy()

        changes = await detector._compare_books(old_book, new_book)
        assert len(changes) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
