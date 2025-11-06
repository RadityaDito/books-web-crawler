"""Database migration scripts for index creation and maintenance."""

import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from utilities import settings, get_logger

logger = get_logger(__name__)


async def create_indexes():
    """
    Create all necessary indexes for the database.
    Run this script to set up indexes on a fresh database.
    """
    logger.info("Starting index creation...")

    client = AsyncIOMotorClient(settings.mongodb_uri)
    db = client[settings.database_name]

    try:
        # Books collection indexes
        logger.info("Creating books collection indexes...")
        books = db.books

        await books.create_index("source_url", unique=True)
        logger.info("  ✓ Created unique index on source_url")

        await books.create_index("book_id", unique=True)
        logger.info("  ✓ Created unique index on book_id")

        await books.create_index("category")
        logger.info("  ✓ Created index on category")

        await books.create_index("price_incl_tax")
        logger.info("  ✓ Created index on price_incl_tax")

        await books.create_index("rating")
        logger.info("  ✓ Created index on rating")

        await books.create_index("metadata.last_updated_at")
        logger.info("  ✓ Created index on metadata.last_updated_at")

        await books.create_index("content_hash")
        logger.info("  ✓ Created index on content_hash")

        # Change logs collection indexes
        logger.info("Creating change_logs collection indexes...")
        change_logs = db.change_logs

        await change_logs.create_index("book_id")
        logger.info("  ✓ Created index on book_id")

        await change_logs.create_index([("timestamp", -1)])
        logger.info("  ✓ Created descending index on timestamp")

        await change_logs.create_index("change_type")
        logger.info("  ✓ Created index on change_type")

        # Crawl sessions collection indexes
        logger.info("Creating crawl_sessions collection indexes...")
        sessions = db.crawl_sessions

        await sessions.create_index("session_id", unique=True)
        logger.info("  ✓ Created unique index on session_id")

        await sessions.create_index([("started_at", -1)])
        logger.info("  ✓ Created descending index on started_at")

        logger.info("All indexes created successfully!")

    except Exception as e:
        logger.error(f"Error creating indexes: {e}")
        raise
    finally:
        client.close()


async def drop_all_indexes():
    """
    Drop all indexes (except _id). Use with caution!
    This is useful for recreating indexes during development.
    """
    logger.warning("Dropping all indexes (except _id)...")

    client = AsyncIOMotorClient(settings.mongodb_uri)
    db = client[settings.database_name]

    try:
        for collection_name in ['books', 'change_logs', 'crawl_sessions']:
            collection = db[collection_name]
            await collection.drop_indexes()
            logger.info(f"  ✓ Dropped indexes for {collection_name}")

        logger.info("All indexes dropped!")

    except Exception as e:
        logger.error(f"Error dropping indexes: {e}")
        raise
    finally:
        client.close()


async def list_indexes():
    """List all indexes in the database."""
    logger.info("Listing all indexes...")

    client = AsyncIOMotorClient(settings.mongodb_uri)
    db = client[settings.database_name]

    try:
        for collection_name in ['books', 'change_logs', 'crawl_sessions']:
            collection = db[collection_name]
            indexes = await collection.list_indexes().to_list(length=None)

            logger.info(f"\n{collection_name} indexes:")
            for index in indexes:
                logger.info(f"  - {index['name']}: {index.get('key', {})}")

    except Exception as e:
        logger.error(f"Error listing indexes: {e}")
        raise
    finally:
        client.close()


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python migrations.py [create|drop|list]")
        sys.exit(1)

    command = sys.argv[1]

    if command == "create":
        asyncio.run(create_indexes())
    elif command == "drop":
        asyncio.run(drop_all_indexes())
    elif command == "list":
        asyncio.run(list_indexes())
    else:
        print(f"Unknown command: {command}")
        print("Available commands: create, drop, list")
        sys.exit(1)
