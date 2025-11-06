"""APScheduler job manager for periodic crawling and change detection."""

import asyncio
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from utilities import settings, get_logger
from database import get_database
from crawler import Crawler
from .reporter import generate_change_report, generate_daily_summary

logger = get_logger(__name__)


class SchedulerManager:
    """
    Manages scheduled jobs for crawling and change detection.
    """

    def __init__(self):
        """Initialize scheduler manager."""
        self.scheduler = AsyncIOScheduler()
        self.db = None

    async def initialize(self):
        """Initialize database connection."""
        self.db = await get_database()
        logger.info("Scheduler manager initialized")

    async def daily_crawl_and_detect(self):
        """
        Scheduled job: Crawl the website and detect changes.
        This is the main scheduled task that runs daily.
        """
        logger.info("Starting scheduled crawl and change detection...")

        try:
            # Run crawler
            logger.info("Running crawler...")
            async with Crawler(self.db) as crawler:
                crawl_stats = await crawler.crawl_all()

            logger.info(f"Crawl completed: {crawl_stats}")

            # Generate daily summary
            logger.info("Generating daily summary...")
            summary = await generate_daily_summary(self.db)
            logger.info(f"Daily summary: {summary}")

            # Generate change report
            logger.info("Generating change report...")
            timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
            report_path = f"reports/changes_{timestamp}.json"

            await generate_change_report(
                self.db,
                hours=24,
                format='json',
                output_path=report_path
            )

            logger.info(f"Daily crawl and change detection completed successfully")

        except Exception as e:
            logger.error(f"Error in scheduled crawl: {e}", exc_info=True)

    async def manual_crawl(self):
        """Manually trigger a crawl (useful for testing)."""
        logger.info("Manual crawl triggered")
        await self.daily_crawl_and_detect()

    def start(self):
        """Start the scheduler with configured jobs."""
        if not settings.scheduler_enabled:
            logger.info("Scheduler is disabled in settings")
            return

        logger.info("Starting scheduler...")

        # Parse cron expression from settings
        # Format: "minute hour day month day_of_week"
        # Example: "0 2 * * *" = 2 AM daily
        cron_parts = settings.scheduler_cron.split()

        if len(cron_parts) != 5:
            logger.error(f"Invalid cron expression: {settings.scheduler_cron}")
            logger.error("Expected format: 'minute hour day month day_of_week'")
            return

        minute, hour, day, month, day_of_week = cron_parts

        # Add daily crawl job
        self.scheduler.add_job(
            self.daily_crawl_and_detect,
            trigger=CronTrigger(
                minute=minute,
                hour=hour,
                day=day,
                month=month,
                day_of_week=day_of_week
            ),
            id='daily_crawl',
            name='Daily Crawl and Change Detection',
            replace_existing=True
        )

        logger.info(f"Scheduled daily crawl with cron: {settings.scheduler_cron}")

        # Start scheduler
        self.scheduler.start()
        logger.info("Scheduler started")

    def stop(self):
        """Stop the scheduler."""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Scheduler stopped")

    def list_jobs(self):
        """List all scheduled jobs."""
        jobs = self.scheduler.get_jobs()
        logger.info(f"Scheduled jobs ({len(jobs)}):")
        for job in jobs:
            logger.info(f"  - {job.id}: {job.name} (next run: {job.next_run_time})")
        return jobs


async def run_scheduler():
    """
    Run the scheduler in standalone mode.
    This keeps the scheduler running indefinitely.
    """
    manager = SchedulerManager()
    await manager.initialize()
    manager.start()

    logger.info("Scheduler is running. Press Ctrl+C to exit.")

    try:
        # Keep the scheduler running
        while True:
            await asyncio.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down scheduler...")
        manager.stop()


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "manual":
        # Run manual crawl immediately
        logger.info("Running manual crawl...")

        async def manual():
            manager = SchedulerManager()
            await manager.initialize()
            await manager.manual_crawl()

        asyncio.run(manual())
    else:
        # Run scheduler
        asyncio.run(run_scheduler())
