"""Content hashing utilities for change detection."""

import hashlib
from typing import Dict, Any


def generate_content_hash(book: Dict[str, Any]) -> str:
    """
    Generate SHA256 hash of key fields for change detection.

    The hash is created from fields that are likely to change and
    matter for tracking (price, availability, reviews, rating).
    Description and metadata are excluded as they rarely change.

    Args:
        book: Book dictionary with extracted data

    Returns:
        Hex string of SHA256 hash
    """
    # Concatenate key fields that matter for change detection
    content_str = (
        f"{book.get('name', '')}"
        f"{book.get('price_incl_tax', 0):.2f}"
        f"{book.get('price_excl_tax', 0):.2f}"
        f"{book.get('availability', '')}"
        f"{book.get('rating', 0)}"
        f"{book.get('num_reviews', 0)}"
    )

    return hashlib.sha256(content_str.encode('utf-8')).hexdigest()


def generate_book_id(source_url: str) -> str:
    """
    Generate a unique book ID from the source URL.

    Args:
        source_url: The detail page URL

    Returns:
        Book ID (either extracted from URL or hash of URL)
    """
    import re

    # Try to extract numeric ID from URL pattern
    # Example: .../catalogue/book-title_1000/index.html -> "1000"
    match = re.search(r'_(\d+)/index\.html', source_url)
    if match:
        return match.group(1)

    # Fallback: use hash of URL
    return hashlib.md5(source_url.encode('utf-8')).hexdigest()[:12]
