#!/usr/bin/env python
"""Convenience script to run the API server."""

import uvicorn
from utilities import settings, get_logger

logger = get_logger(__name__)


def main():
    """Run API server."""
    logger.info("=" * 60)
    logger.info("🚀 Starting Books Crawler API")
    logger.info("=" * 60)
    logger.info(f"📍 URL: http://{settings.api_host}:{settings.api_port}")
    logger.info(f"📚 Docs: http://{settings.api_host}:{settings.api_port}/docs")
    logger.info(f"🔐 API Keys: {len(settings.api_keys_list)} configured")
    logger.info(f"⚡ Environment: {settings.environment}")
    logger.info("=" * 60)

    uvicorn.run(
        "api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=(settings.environment == "development"),
        log_level=settings.log_level.lower()
    )


if __name__ == "__main__":
    main()
