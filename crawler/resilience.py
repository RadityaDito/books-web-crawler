"""Retry logic and error handling for web scraping."""

import httpx
import logging
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
    after_log
)
from utilities import get_logger

logger = get_logger(__name__)


# Retry decorator for HTTP requests
def retry_on_http_error():
    """
    Decorator for retrying HTTP requests with exponential backoff.

    Retries on:
    - Network errors (httpx.NetworkError)
    - Timeout errors (httpx.TimeoutException)
    - Server errors (5xx status codes via httpx.HTTPStatusError)

    Strategy:
    - Max 5 attempts
    - Exponential backoff: 1s, 2s, 4s, 8s, 16s
    - Log before each retry
    """
    return retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=1, max=16),
        retry=(
            retry_if_exception_type(httpx.NetworkError) |
            retry_if_exception_type(httpx.TimeoutException) |
            retry_if_exception_type(httpx.HTTPStatusError)
        ),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        after=after_log(logger, logging.INFO)
    )


class CrawlerError(Exception):
    """Base exception for crawler errors."""
    pass


class ParseError(CrawlerError):
    """Exception raised when parsing fails."""
    pass


class SessionError(CrawlerError):
    """Exception raised when crawl session management fails."""
    pass


