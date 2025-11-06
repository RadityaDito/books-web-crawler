"""Pydantic schemas for data validation."""

from pydantic import BaseModel, Field, field_validator
from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum


class CrawlStatus(str, Enum):
    """Enum for crawl status."""
    SUCCESS = "success"
    FAILED = "failed"
    IN_PROGRESS = "in_progress"


class ChangeType(str, Enum):
    """Enum for change types."""
    NEW_BOOK = "new_book"
    PRICE_CHANGE = "price_change"
    AVAILABILITY_CHANGE = "availability_change"
    CONTENT_UPDATE = "content_update"
    RATING_CHANGE = "rating_change"


class BookMetadata(BaseModel):
    """Metadata for tracking book crawl history."""
    first_crawled_at: datetime = Field(default_factory=datetime.utcnow)
    last_updated_at: datetime = Field(default_factory=datetime.utcnow)
    crawl_status: CrawlStatus = CrawlStatus.SUCCESS
    last_check_at: datetime = Field(default_factory=datetime.utcnow)


class BookSchema(BaseModel):
    """Pydantic model for book validation and storage."""

    book_id: str
    name: str
    description: str = ""
    category: str
    price_incl_tax: float = Field(ge=0)
    price_excl_tax: float = Field(ge=0)
    availability: str
    stock_quantity: Optional[int] = None
    num_reviews: int = Field(ge=0, default=0)
    image_url: str
    rating: int = Field(ge=0, le=5)
    source_url: str
    upc: str = ""
    content_hash: str
    raw_html: Optional[str] = None
    metadata: BookMetadata = Field(default_factory=BookMetadata)

    @field_validator('rating')
    @classmethod
    def validate_rating(cls, v: int) -> int:
        """Ensure rating is between 0 and 5."""
        if not 0 <= v <= 5:
            raise ValueError('Rating must be between 0 and 5')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "book_id": "1000",
                "name": "A Light in the Attic",
                "description": "It's hard to imagine a world without A Light in the Attic...",
                "category": "Poetry",
                "price_incl_tax": 51.77,
                "price_excl_tax": 51.77,
                "availability": "In stock (22 available)",
                "stock_quantity": 22,
                "num_reviews": 0,
                "image_url": "https://books.toscrape.com/media/cache/2c/da/2cdad67c44b002e7ead0cc35693c0e8b.jpg",
                "rating": 3,
                "source_url": "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
                "upc": "a897fe39b1053632",
                "content_hash": "abc123...",
                "crawl_status": "success"
            }
        }


class ChangeLogSchema(BaseModel):
    """Schema for tracking changes to books."""

    book_id: str
    change_type: ChangeType
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    old_values: Dict[str, Any] = Field(default_factory=dict)
    new_values: Dict[str, Any] = Field(default_factory=dict)
    details: str = ""

    class Config:
        json_schema_extra = {
            "example": {
                "book_id": "1000",
                "change_type": "price_change",
                "timestamp": "2025-11-04T10:30:00",
                "old_values": {"price_incl_tax": 51.77},
                "new_values": {"price_incl_tax": 49.99},
                "details": "Price decreased from £51.77 to £49.99"
            }
        }


class SessionStatus(str, Enum):
    """Enum for crawl session status."""
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class SessionError(BaseModel):
    """Model for session error tracking."""
    url: str
    error: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class CrawlSessionSchema(BaseModel):
    """Schema for tracking crawl sessions for resumability."""

    session_id: str
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    status: SessionStatus = SessionStatus.IN_PROGRESS
    pages_crawled: int = 0
    books_processed: int = 0
    last_successful_url: Optional[str] = None
    errors: List[SessionError] = Field(default_factory=list)

    class Config:
        json_schema_extra = {
            "example": {
                "session_id": "550e8400-e29b-41d4-a716-446655440000",
                "started_at": "2025-11-04T10:00:00",
                "completed_at": None,
                "status": "in_progress",
                "pages_crawled": 25,
                "books_processed": 500,
                "last_successful_url": "https://books.toscrape.com/catalogue/page-25.html",
                "errors": []
            }
        }


class BookResponse(BaseModel):
    """Response model for book API endpoints."""
    items: List[BookSchema]
    total: int
    page: int
    limit: int
    pages: int


class ChangeLogResponse(BaseModel):
    """Response model for change log API endpoints."""
    items: List[ChangeLogSchema]
    total: int
    page: int
    limit: int
    pages: int
