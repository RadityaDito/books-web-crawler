"""Rate limiting middleware using slowapi."""

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request

from utilities import settings, get_logger

logger = get_logger(__name__)


def get_api_key_from_request(request: Request) -> str:
    """
    Extract API key from request for rate limiting.

    Args:
        request: FastAPI request object

    Returns:
        API key or remote address as fallback
    """
    api_key = request.headers.get("X-API-Key")

    if api_key:
        return f"api_key:{api_key}"

    # Fallback to IP address
    return get_remote_address(request)


# Initialize rate limiter
limiter = Limiter(
    key_func=get_api_key_from_request,
    default_limits=[f"{settings.rate_limit_per_hour}/hour"],
    storage_uri="memory://",  # In-memory storage (use Redis for production)
    headers_enabled=True  # Enable rate limit headers in response
)


def setup_rate_limiting(app):
    """
    Setup rate limiting for FastAPI app.

    Args:
        app: FastAPI application instance
    """
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    logger.info(f"Rate limiting configured: {settings.rate_limit_per_hour} requests/hour")
