"""HTML parsing utilities for books.toscrape.com."""

import re
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from typing import Dict, List, Optional, Any
from utilities import get_logger

logger = get_logger(__name__)

# Rating mapping from class name to numeric value
RATING_MAP = {
    'One': 1,
    'Two': 2,
    'Three': 3,
    'Four': 4,
    'Five': 5,
    'Zero': 0
}


def parse_listing_page(html: str, current_page_url: str) -> List[str]:
    """
    Extract all book detail page URLs from a listing page.

    Args:
        html: HTML content of listing page
        current_page_url: URL of the current listing page (for resolving relative URLs)

    Returns:
        List of absolute book detail URLs
    """
    soup = BeautifulSoup(html, 'lxml')
    book_urls = []

    # Find all book articles
    books = soup.select('article.product_pod')

    for book in books:
        # Get book detail URL from title link
        link = book.select_one('h3 a')
        if link and link.get('href'):
            relative_url = link['href']
            # Use current_page_url to properly resolve relative paths
            absolute_url = urljoin(current_page_url, relative_url)
            book_urls.append(absolute_url)

    logger.debug(f"Found {len(book_urls)} books on listing page")
    return book_urls


def get_next_page_url(html: str, current_page_url: str) -> Optional[str]:
    """
    Extract the next page URL from pagination.

    Args:
        html: HTML content of current page
        current_page_url: URL of the current page (for resolving relative URLs)

    Returns:
        Absolute URL of next page, or None if on last page
    """
    soup = BeautifulSoup(html, 'lxml')

    # Find next button
    next_btn = soup.select_one('li.next a')

    if next_btn and next_btn.get('href'):
        relative_url = next_btn['href']
        # Use current_page_url to properly resolve relative paths
        next_url = urljoin(current_page_url, relative_url)
        logger.debug(f"Next page URL: {next_url}")
        return next_url

    logger.debug("No next page found - reached last page")
    return None


def parse_book_detail(html: str, source_url: str, base_url: str) -> Dict[str, Any]:
    """
    Extract complete book information from detail page.

    Args:
        html: HTML content of book detail page
        source_url: The URL of this detail page
        base_url: Base URL for making relative URLs absolute

    Returns:
        Dictionary containing all book data
    """
    soup = BeautifulSoup(html, 'lxml')

    # Initialize book data
    book: Dict[str, Any] = {
        'source_url': source_url,
        'raw_html': html  # Store for fallback parsing
    }

    try:
        # 1. Extract book_id from URL
        # URL format: .../catalogue/book-title_1000/index.html
        match = re.search(r'_(\d+)/index\.html', source_url)
        if match:
            book['book_id'] = match.group(1)
        else:
            # Fallback: use hash of URL
            import hashlib
            book['book_id'] = hashlib.md5(source_url.encode()).hexdigest()[:12]

        # 2. Title
        title_elem = soup.select_one('h1')
        book['name'] = title_elem.text.strip() if title_elem else ''

        # 3. Description
        desc_elem = soup.select_one('#product_description ~ p')
        book['description'] = desc_elem.text.strip() if desc_elem else ''

        # 4. Category (from breadcrumb)
        try:
            breadcrumb = soup.select('ul.breadcrumb li')
            if len(breadcrumb) > 2:
                category_elem = breadcrumb[2].select_one('a')
                book['category'] = category_elem.text.strip() if category_elem else 'Unknown'
            else:
                book['category'] = 'Unknown'
        except Exception as e:
            logger.warning(f"Error parsing category: {e}")
            book['category'] = 'Unknown'

        # 5. Rating (from star-rating class)
        try:
            rating_elem = soup.select_one('p.star-rating')
            if rating_elem and len(rating_elem.get('class', [])) > 1:
                rating_text = rating_elem['class'][1]  # 'Three', 'Four', etc.
                book['rating'] = RATING_MAP.get(rating_text, 0)
            else:
                book['rating'] = 0
        except Exception as e:
            logger.warning(f"Error parsing rating: {e}")
            book['rating'] = 0

        # 6. Product Information Table
        table_data = {}
        table = soup.select_one('table.table-striped')
        if table:
            for row in table.select('tr'):
                th = row.select_one('th')
                td = row.select_one('td')
                if th and td:
                    key = th.text.strip()
                    value = td.text.strip()
                    table_data[key] = value

        # Extract specific fields from table
        book['upc'] = table_data.get('UPC', '')

        # Prices (remove £ symbol and convert to float)
        price_excl_str = table_data.get('Price (excl. tax)', '£0.00')
        price_incl_str = table_data.get('Price (incl. tax)', '£0.00')

        try:
            book['price_excl_tax'] = float(price_excl_str.replace('£', '').strip())
            book['price_incl_tax'] = float(price_incl_str.replace('£', '').strip())
        except ValueError as e:
            logger.warning(f"Error parsing prices: {e}")
            book['price_excl_tax'] = 0.0
            book['price_incl_tax'] = 0.0

        # Availability
        book['availability'] = table_data.get('Availability', 'Unknown')

        # Extract number of items available (if present)
        avail_match = re.search(r'\((\d+) available\)', book['availability'])
        book['stock_quantity'] = int(avail_match.group(1)) if avail_match else None

        # Number of reviews
        reviews_str = table_data.get('Number of reviews', '0')
        try:
            book['num_reviews'] = int(reviews_str)
        except ValueError:
            book['num_reviews'] = 0

        # 7. Image URL
        img_elem = soup.select_one('#product_gallery img')
        if img_elem and img_elem.get('src'):
            relative_img = img_elem['src']
            book['image_url'] = urljoin(base_url, relative_img)
        else:
            book['image_url'] = ''

        logger.debug(f"Successfully parsed book: {book.get('name', 'Unknown')}")
        return book

    except Exception as e:
        logger.error(f"Error parsing book detail from {source_url}: {e}")
        # Return partial data
        return book


def validate_book_data(book: Dict[str, Any]) -> bool:
    """
    Validate that book has all required fields.

    Args:
        book: Book dictionary

    Returns:
        True if valid, False otherwise
    """
    required_fields = [
        'book_id', 'name', 'category', 'price_incl_tax',
        'price_excl_tax', 'availability', 'rating', 'source_url'
    ]

    missing_fields = [field for field in required_fields if not book.get(field)]

    if missing_fields:
        logger.warning(f"Book validation failed. Missing fields: {missing_fields}")
        return False

    return True
