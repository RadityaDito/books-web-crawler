"""Books API endpoints."""

from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import Optional
import math

from database import MongoDB, get_database, BookSchema, BookResponse
from api.auth import verify_api_key
from utilities import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/books", tags=["Books"])


@router.get(
    "",
    response_model=BookResponse,
    summary="Get books with filtering and pagination",
    description="""
    Retrieve books with optional filtering by category, price range, and rating.
    Supports sorting and pagination.

    **Query Parameters:**
    - `category`: Filter by book category
    - `min_price`: Minimum price (inclusive)
    - `max_price`: Maximum price (inclusive)
    - `rating`: Filter by rating (1-5 stars)
    - `sort_by`: Sort field (rating, price, price_desc, reviews)
    - `page`: Page number (default: 1)
    - `limit`: Items per page (default: 20, max: 100)
    """
)
async def get_books(
    category: Optional[str] = Query(None, description="Filter by category"),
    min_price: Optional[float] = Query(None, ge=0, description="Minimum price"),
    max_price: Optional[float] = Query(None, ge=0, description="Maximum price"),
    rating: Optional[int] = Query(None, ge=0, le=5, description="Filter by rating"),
    sort_by: str = Query("rating", regex="^(rating|price|price_desc|reviews)$", description="Sort by field"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=100, description="Items per page"),
    api_key: str = Depends(verify_api_key),
    db: MongoDB = Depends(get_database)
):
    """Get books with filtering, sorting, and pagination."""
    try:
        # Query database
        books, total = await db.get_books(
            category=category,
            min_price=min_price,
            max_price=max_price,
            rating=rating,
            sort_by=sort_by,
            page=page,
            limit=limit
        )

        # Calculate total pages
        pages = math.ceil(total / limit) if total > 0 else 0

        # Convert to BookSchema objects
        book_schemas = []
        for book in books:
            try:
                # Remove MongoDB _id field
                if '_id' in book:
                    del book['_id']
                book_schemas.append(BookSchema(**book))
            except Exception as e:
                logger.warning(f"Error converting book to schema: {e}")
                continue

        logger.info(f"Retrieved {len(book_schemas)} books (page {page}/{pages})")

        return BookResponse(
            items=book_schemas,
            total=total,
            page=page,
            limit=limit,
            pages=pages
        )

    except Exception as e:
        logger.error(f"Error retrieving books: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving books"
        )


@router.get(
    "/{book_id}",
    response_model=BookSchema,
    summary="Get book details by ID",
    description="Retrieve full details about a specific book including raw HTML."
)
async def get_book_by_id(
    book_id: str,
    api_key: str = Depends(verify_api_key),
    db: MongoDB = Depends(get_database)
):
    """Get a single book by book_id."""
    try:
        book = await db.get_book_by_id(book_id)

        if not book:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Book with ID {book_id} not found"
            )

        # Remove MongoDB _id field
        if '_id' in book:
            del book['_id']

        logger.info(f"Retrieved book: {book_id}")
        return BookSchema(**book)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving book {book_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving book"
        )


@router.get(
    "/categories/list",
    summary="Get list of available categories",
    description="Retrieve all unique book categories available in the catalog."
)
async def get_categories(
    api_key: str = Depends(verify_api_key),
    db: MongoDB = Depends(get_database)
):
    """Get list of all available categories."""
    try:
        # Get distinct categories efficiently
        categories = await db.get_distinct_categories()

        logger.info(f"Retrieved {len(categories)} categories")

        return {
            "categories": categories,
            "total": len(categories)
        }

    except Exception as e:
        logger.error(f"Error retrieving categories: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving categories"
        )
