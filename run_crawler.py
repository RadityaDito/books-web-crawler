#!/usr/bin/env python
"""Convenience script to run the crawler."""

import asyncio
import sys
from crawler.scraper import run_crawler
from utilities import get_logger

logger = get_logger(__name__)


def main():
    """Run crawler with command line options."""
    resume = "--resume" in sys.argv

    logger.info("=" * 60)
    logger.info("📚 Books Web Crawler")
    logger.info("=" * 60)

    if resume:
        logger.info("🔄 Resume mode: Continuing from last session")
    else:
        logger.info("🆕 Starting new crawl session")

    try:
        result = asyncio.run(run_crawler(resume=resume))

        logger.info("=" * 60)
        logger.info("✅ Crawl Complete!")
        logger.info("=" * 60)
        logger.info(f"📊 Statistics:")
        logger.info(f"   - Pages crawled: {result.get('pages_crawled', 0)}")
        logger.info(f"   - Books processed: {result.get('books_processed', 0)}")
        logger.info(f"   - Successful: {result.get('books_successful', 0)}")
        logger.info(f"   - Failed: {result.get('books_failed', 0)}")

        if result.get('errors'):
            logger.warning(f"   - Errors: {len(result['errors'])}")

    except KeyboardInterrupt:
        logger.info("\n⚠️  Crawl interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Crawl failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
