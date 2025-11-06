"""Change logs API endpoints."""

from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import Optional
from datetime import datetime
import math

from database import MongoDB, get_database, ChangeLogSchema, ChangeLogResponse
from api.auth import verify_api_key
from utilities import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/changes", tags=["Changes"])


@router.get(
    "",
    response_model=ChangeLogResponse,
    summary="Get recent change logs",
    description="""
    Retrieve recent changes detected in the catalog.

    **Query Parameters:**
    - `change_type`: Filter by change type (new_book, price_change, availability_change, rating_change, content_update)
    - `start_date`: Filter changes after this date (ISO format: 2025-11-04T10:00:00)
    - `end_date`: Filter changes before this date (ISO format: 2025-11-05T10:00:00)
    - `page`: Page number (default: 1)
    - `limit`: Items per page (default: 20, max: 100)
    """
)
async def get_changes(
    change_type: Optional[str] = Query(
        None,
        regex="^(new_book|price_change|availability_change|rating_change|content_update)$",
        description="Filter by change type"
    ),
    start_date: Optional[datetime] = Query(None, description="Start date (ISO format)"),
    end_date: Optional[datetime] = Query(None, description="End date (ISO format)"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=100, description="Items per page"),
    api_key: str = Depends(verify_api_key),
    db: MongoDB = Depends(get_database)
):
    """Get change logs with filtering and pagination."""
    try:
        # Query database
        logs, total = await db.get_change_logs(
            change_type=change_type,
            start_date=start_date,
            end_date=end_date,
            page=page,
            limit=limit
        )

        # Calculate total pages
        pages = math.ceil(total / limit) if total > 0 else 0

        # Convert to ChangeLogSchema objects
        log_schemas = []
        for log in logs:
            try:
                # Remove MongoDB _id field
                if '_id' in log:
                    del log['_id']
                log_schemas.append(ChangeLogSchema(**log))
            except Exception as e:
                logger.warning(f"Error converting change log to schema: {e}")
                continue

        logger.info(f"Retrieved {len(log_schemas)} change logs (page {page}/{pages})")

        return ChangeLogResponse(
            items=log_schemas,
            total=total,
            page=page,
            limit=limit,
            pages=pages
        )

    except Exception as e:
        logger.error(f"Error retrieving change logs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving change logs"
        )


@router.get(
    "/summary",
    summary="Get changes summary",
    description="Get a summary of changes by type for a specified time period."
)
async def get_changes_summary(
    hours: int = Query(24, ge=1, le=168, description="Hours to look back (max 7 days)"),
    api_key: str = Depends(verify_api_key),
    db: MongoDB = Depends(get_database)
):
    """Get summary of changes by type."""
    try:
        from datetime import timedelta

        start_date = datetime.utcnow() - timedelta(hours=hours)

        # Get all changes in time period
        logs, total = await db.get_change_logs(
            start_date=start_date,
            limit=10000
        )

        # Count by type
        summary = {
            'time_period_hours': hours,
            'start_date': start_date.isoformat(),
            'total_changes': total,
            'by_type': {}
        }

        for log in logs:
            change_type = log['change_type']
            summary['by_type'][change_type] = summary['by_type'].get(change_type, 0) + 1

        logger.info(f"Generated changes summary for last {hours} hours")

        return summary

    except Exception as e:
        logger.error(f"Error generating changes summary: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error generating summary"
        )


@router.get(
    "/book/{book_id}",
    summary="Get change history for a book",
    description="Retrieve all changes detected for a specific book."
)
async def get_book_changes(
    book_id: str,
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=100, description="Items per page"),
    api_key: str = Depends(verify_api_key),
    db: MongoDB = Depends(get_database)
):
    """Get change history for a specific book."""
    try:
        # Check if book exists
        book = await db.get_book_by_id(book_id)
        if not book:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Book with ID {book_id} not found"
            )

        # Get changes for this book
        skip = (page - 1) * limit
        cursor = db.change_logs.find({"book_id": book_id}).sort([("timestamp", -1)]).skip(skip).limit(limit)
        logs = await cursor.to_list(length=limit)

        total = await db.change_logs.count_documents({"book_id": book_id})
        pages = math.ceil(total / limit) if total > 0 else 0

        # Convert to schemas
        log_schemas = []
        for log in logs:
            if '_id' in log:
                del log['_id']
            log_schemas.append(ChangeLogSchema(**log))

        logger.info(f"Retrieved {len(log_schemas)} changes for book {book_id}")

        return ChangeLogResponse(
            items=log_schemas,
            total=total,
            page=page,
            limit=limit,
            pages=pages
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving changes for book {book_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving book changes"
        )
