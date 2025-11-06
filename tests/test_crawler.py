"""Tests for crawler module."""

import pytest
from crawler.parser import (
    parse_listing_page,
    parse_book_detail,
    get_next_page_url,
    validate_book_data,
    RATING_MAP
)
from utilities.hashing import generate_content_hash, generate_book_id


class TestParser:
    """Test HTML parsing functions."""

    def test_parse_listing_page(self, sample_listing_html):
        """Test parsing listing page for book URLs."""
        if not sample_listing_html:
            pytest.skip("Sample HTML not available")

        current_page_url = "https://books.toscrape.com/index.html"
        book_urls = parse_listing_page(sample_listing_html, current_page_url)

        assert len(book_urls) == 20, "Should find 20 books per page"
        assert all(url.startswith("https://books.toscrape.com") for url in book_urls)
        assert all("catalogue" in url for url in book_urls)

    def test_get_next_page_url(self, sample_listing_html):
        """Test extracting next page URL."""
        if not sample_listing_html:
            pytest.skip("Sample HTML not available")

        base_url = "https://books.toscrape.com"
        next_url = get_next_page_url(sample_listing_html, base_url)

        if next_url:
            assert next_url.startswith(base_url)
            assert "page" in next_url.lower()

    def test_parse_book_detail(self, sample_book_html):
        """Test parsing book detail page."""
        if not sample_book_html:
            pytest.skip("Sample HTML not available")

        base_url = "https://books.toscrape.com"
        source_url = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"

        book = parse_book_detail(sample_book_html, source_url, base_url)

        # Check required fields
        assert book['book_id'] == "1000"
        assert book['name'] == "A Light in the Attic"
        assert book['category'] == "Poetry"
        assert book['rating'] == 3
        assert isinstance(book['price_incl_tax'], float)
        assert isinstance(book['price_excl_tax'], float)
        assert book['availability']
        assert book['source_url'] == source_url
        assert book['image_url']

    def test_validate_book_data(self):
        """Test book data validation."""
        valid_book = {
            'book_id': '1000',
            'name': 'Test Book',
            'category': 'Fiction',
            'price_incl_tax': 10.99,
            'price_excl_tax': 10.99,
            'availability': 'In stock',
            'rating': 4,
            'source_url': 'https://example.com'
        }

        assert validate_book_data(valid_book) is True

        # Test missing required field
        invalid_book = valid_book.copy()
        del invalid_book['name']
        assert validate_book_data(invalid_book) is False

    def test_rating_map(self):
        """Test rating mapping."""
        assert RATING_MAP['One'] == 1
        assert RATING_MAP['Two'] == 2
        assert RATING_MAP['Three'] == 3
        assert RATING_MAP['Four'] == 4
        assert RATING_MAP['Five'] == 5


class TestHashing:
    """Test hashing utilities."""

    def test_generate_content_hash(self):
        """Test content hash generation."""
        book1 = {
            'name': 'Test Book',
            'price_incl_tax': 10.99,
            'price_excl_tax': 10.99,
            'availability': 'In stock',
            'rating': 4,
            'num_reviews': 10
        }

        book2 = book1.copy()

        # Same data should produce same hash
        hash1 = generate_content_hash(book1)
        hash2 = generate_content_hash(book2)
        assert hash1 == hash2

        # Different data should produce different hash
        book2['price_incl_tax'] = 11.99
        hash3 = generate_content_hash(book2)
        assert hash1 != hash3

    def test_generate_book_id(self):
        """Test book ID generation from URL."""
        url_with_id = "https://books.toscrape.com/catalogue/test-book_1234/index.html"
        book_id = generate_book_id(url_with_id)
        assert book_id == "1234"

        # Test fallback for URLs without pattern
        url_without_id = "https://example.com/book"
        book_id = generate_book_id(url_without_id)
        assert len(book_id) == 12  # MD5 hash truncated


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
