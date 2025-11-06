"""API key authentication middleware."""

from fastapi import Security, HTTPException, status
from fastapi.security import APIKeyHeader
from typing import Optional

from utilities import settings, get_logger

logger = get_logger(__name__)

# API Key header scheme
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: Optional[str] = Security(api_key_header)) -> str:
    """
    Verify API key from request header.

    Args:
        api_key: API key from X-API-Key header

    Returns:
        Validated API key

    Raises:
        HTTPException: If API key is invalid or missing
    """
    if not api_key:
        logger.warning("API request without API key")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key. Provide X-API-Key header."
        )

    # Check if API key is valid
    valid_keys = settings.api_keys_list

    if api_key not in valid_keys:
        logger.warning(f"Invalid API key attempt: {api_key[:8]}...")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )

    logger.debug(f"API key validated: {api_key[:8]}...")
    return api_key


def get_api_key_for_testing() -> str:
    """
    Get a valid API key for testing purposes.

    Returns:
        First valid API key from settings
    """
    return settings.api_keys_list[0] if settings.api_keys_list else "test-key"
