"""Pytest configuration and fixtures."""

import pytest
import asyncio
from pathlib import Path


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def sample_html_dir():
    """Get path to sample HTML fixtures."""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_listing_html(sample_html_dir):
    """Load sample listing page HTML."""
    html_file = sample_html_dir.parent.parent / "homepage.html"
    if html_file.exists():
        return html_file.read_text()
    return None


@pytest.fixture
def sample_book_html(sample_html_dir):
    """Load sample book detail HTML."""
    html_file = sample_html_dir.parent.parent / "book_detail.html"
    if html_file.exists():
        return html_file.read_text()
    return None
