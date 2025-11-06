"""Report generation for crawl and change detection results."""

import json
import csv
from datetime import datetime
from typing import Dict, List, Any, Optional
from pathlib import Path

from utilities import get_logger
from database import MongoDB

logger = get_logger(__name__)


async def generate_change_report(
    db: MongoDB,
    hours: int = 24,
    format: str = 'json',
    output_path: Optional[str] = None
) -> str:
    """
    Generate a report of changes detected in the last N hours.

    Args:
        db: MongoDB instance
        hours: Number of hours to look back
        format: Output format ('json' or 'csv')
        output_path: Optional path to save report

    Returns:
        Report content as string
    """
    from datetime import timedelta

    start_date = datetime.utcnow() - timedelta(hours=hours)

    # Get change logs (limit to reasonable amount for reports)
    change_logs, total = await db.get_change_logs(
        start_date=start_date,
        limit=1000  # Reduced from 10000 for memory efficiency
    )

    # Get total books count efficiently (count only, no data)
    _, books_count = await db.get_books(limit=1)

    # Aggregate statistics
    stats = {
        'report_generated_at': datetime.utcnow().isoformat(),
        'time_period_hours': hours,
        'total_books_in_catalog': books_count,
        'total_changes': total,
        'changes_by_type': {}
    }

    # Count changes by type
    for log in change_logs:
        change_type = log['change_type']
        stats['changes_by_type'][change_type] = stats['changes_by_type'].get(change_type, 0) + 1

    # Generate report based on format
    if format.lower() == 'json':
        report_content = generate_json_report(stats, change_logs)
    elif format.lower() == 'csv':
        report_content = generate_csv_report(stats, change_logs)
    else:
        raise ValueError(f"Unsupported format: {format}")

    # Save to file if path provided
    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w') as f:
            f.write(report_content)
        logger.info(f"Report saved to {output_path}")

    return report_content


def generate_json_report(stats: Dict[str, Any], change_logs: List[Dict[str, Any]]) -> str:
    """
    Generate JSON format report.

    Args:
        stats: Statistics dictionary
        change_logs: List of change log entries

    Returns:
        JSON string
    """
    report = {
        'summary': stats,
        'changes': []
    }

    # Format change logs
    for log in change_logs:
        report['changes'].append({
            'book_id': log['book_id'],
            'change_type': log['change_type'],
            'timestamp': log['timestamp'].isoformat() if isinstance(log['timestamp'], datetime) else log['timestamp'],
            'old_values': log.get('old_values', {}),
            'new_values': log.get('new_values', {}),
            'details': log.get('details', '')
        })

    return json.dumps(report, indent=2)


def generate_csv_report(stats: Dict[str, Any], change_logs: List[Dict[str, Any]]) -> str:
    """
    Generate CSV format report.

    Args:
        stats: Statistics dictionary
        change_logs: List of change log entries

    Returns:
        CSV string
    """
    import io

    output = io.StringIO()

    # Write summary section
    output.write("# SUMMARY\n")
    output.write(f"Report Generated At,{stats['report_generated_at']}\n")
    output.write(f"Time Period (hours),{stats['time_period_hours']}\n")
    output.write(f"Total Books in Catalog,{stats['total_books_in_catalog']}\n")
    output.write(f"Total Changes,{stats['total_changes']}\n")
    output.write("\n# CHANGES BY TYPE\n")

    for change_type, count in stats['changes_by_type'].items():
        output.write(f"{change_type},{count}\n")

    # Write detailed changes
    output.write("\n# DETAILED CHANGES\n")
    writer = csv.DictWriter(
        output,
        fieldnames=['book_id', 'change_type', 'timestamp', 'details', 'old_values', 'new_values']
    )
    writer.writeheader()

    for log in change_logs:
        writer.writerow({
            'book_id': log['book_id'],
            'change_type': log['change_type'],
            'timestamp': log['timestamp'].isoformat() if isinstance(log['timestamp'], datetime) else log['timestamp'],
            'details': log.get('details', ''),
            'old_values': json.dumps(log.get('old_values', {})),
            'new_values': json.dumps(log.get('new_values', {}))
        })

    return output.getvalue()


async def generate_daily_summary(db: MongoDB) -> Dict[str, Any]:
    """
    Generate a daily summary of the catalog and changes.

    Args:
        db: MongoDB instance

    Returns:
        Summary dictionary
    """
    from datetime import timedelta

    # Get stats for last 24 hours
    start_date = datetime.utcnow() - timedelta(hours=24)

    # Get change logs
    change_logs, total_changes = await db.get_change_logs(
        start_date=start_date,
        limit=10000
    )

    # Get books count and category stats efficiently using aggregation
    _, total_books = await db.get_books(limit=1)  # Just get count
    categories = await db.get_books_count_by_category()  # Efficient aggregation

    # Count changes by type
    changes_by_type = {}
    for log in change_logs:
        change_type = log['change_type']
        changes_by_type[change_type] = changes_by_type.get(change_type, 0) + 1

    summary = {
        'date': datetime.utcnow().date().isoformat(),
        'total_books': total_books,
        'total_categories': len(categories),
        'books_by_category': categories,
        'changes_last_24h': {
            'total': total_changes,
            'by_type': changes_by_type,
            'new_books': changes_by_type.get('new_book', 0),
            'price_changes': changes_by_type.get('price_change', 0),
            'availability_changes': changes_by_type.get('availability_change', 0),
            'rating_changes': changes_by_type.get('rating_change', 0),
            'content_updates': changes_by_type.get('content_update', 0)
        }
    }

    logger.info(f"Daily summary generated: {total_books} books, {total_changes} changes")
    return summary


if __name__ == "__main__":
    import asyncio
    from database import get_database

    async def main():
        """Generate sample report."""
        db = await get_database()

        # Generate JSON report for last 24 hours
        report = await generate_change_report(
            db,
            hours=24,
            format='json',
            output_path='reports/daily_changes.json'
        )

        print("Report generated:")
        print(report)

        # Generate daily summary
        summary = await generate_daily_summary(db)
        print("\nDaily summary:")
        print(json.dumps(summary, indent=2))

    asyncio.run(main())
