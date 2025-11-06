"""FastAPI main application."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager

from utilities import settings, get_logger
from database import get_database
from .rate_limiter import setup_rate_limiting, limiter
from .routes import books_router, changes_router

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info("Starting application...")

    # Initialize database connection
    try:
        db = await get_database()
        logger.info("Database connection established")
    except Exception as e:
        logger.error(f"Failed to connect to database: {e}")
        raise

    yield

    # Shutdown
    logger.info("Shutting down application...")

    # Cleanup database connection
    try:
        await db.disconnect()
        logger.info("Database connection closed")
    except Exception as e:
        logger.error(f"Error closing database connection: {e}")


# Create FastAPI app
app = FastAPI(
    title="Books Crawler API",
    description="""
    RESTful API for accessing crawled book data from books.toscrape.com.

    ## Features
    - 📚 Browse books with filtering and pagination
    - 🔍 Search by category, price, and rating
    - 📊 Track changes in book data over time
    - 🔐 API key authentication
    - ⏱️ Rate limiting (100 requests/hour)

    ## Authentication
    All endpoints require an API key provided in the `X-API-Key` header.

    Example:
    ```
    curl -H "X-API-Key: your-api-key" http://localhost:8000/books
    ```
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Setup rate limiting
setup_rate_limiting(app)

# Include routers
app.include_router(books_router)
app.include_router(changes_router)


@app.get("/", tags=["Health"])
@limiter.exempt
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Books Crawler API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "endpoints": {
            "books": "/books",
            "book_detail": "/books/{book_id}",
            "categories": "/books/categories/list",
            "changes": "/changes",
            "changes_summary": "/changes/summary",
            "book_changes": "/changes/book/{book_id}"
        }
    }


@app.get("/health", tags=["Health"])
@limiter.exempt
async def health_check():
    """Health check endpoint."""
    try:
        # Check database connection
        db = await get_database()
        await db.client.admin.command('ping')

        return {
            "status": "healthy",
            "database": "connected",
            "environment": settings.environment
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "database": "disconnected",
                "error": str(e)
            }
        )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "path": str(request.url)
        }
    )


if __name__ == "__main__":
    import uvicorn

    logger.info(f"Starting API server on {settings.api_host}:{settings.api_port}")

    uvicorn.run(
        "api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=(settings.environment == "development"),
        log_level=settings.log_level.lower()
    )
