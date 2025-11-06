# 📚 Books Web Crawler - Production-Grade Solution

A comprehensive web crawling system for monitoring [books.toscrape.com](https://books.toscrape.com) with change detection, scheduled updates, and a RESTful API.

## 🎯 Features

### Part 1: Robust Web Crawler

- ✅ Async web scraping using `httpx`
- ✅ Automatic pagination handling (50 pages, 1000 books)
- ✅ Retry logic with exponential backoff
- ✅ Resume capability from last successful URL
- ✅ High-performance concurrent processing (20 parallel requests)
- ✅ Compressed HTML storage in MongoDB
- ✅ Comprehensive error handling with specific exception types
- ✅ Smart update strategy (only updates changed books)

### Part 2: Change Detection & Scheduling

- ✅ Daily scheduled crawls using APScheduler
- ✅ Real-time content hash-based change detection
- ✅ Batch change log insertion for performance
- ✅ Detailed change logs (price, availability, rating, reviews, new books)
- ✅ JSON/CSV report generation with efficient aggregation
- ✅ Daily summary reports

### Part 3: Secure REST API

- ✅ FastAPI with OpenAPI/Swagger documentation
- ✅ API key authentication
- ✅ Rate limiting (100 requests/hour)
- ✅ Query filtering and pagination
- ✅ Multiple endpoints for books and changes

## 📋 Prerequisites

- **Python 3.11+**
- **MongoDB 7.0+**
- **Docker & Docker Compose** (optional, for containerized deployment)

## 🚀 Quick Start

### Option 1: Docker Deployment (Recommended)

```bash
# Clone and navigate to project
cd web-crawling

# Start all services
docker-compose up -d

# View logs
docker-compose logs -f api

# Run manual crawl
docker-compose run --rm crawler

# Stop services
docker-compose down
```

The API will be available at `http://localhost:8000`

### Option 2: Local Development

#### 1. Install Dependencies

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install packages
pip install -r requirements.txt
```

#### 2. Configure Environment

```bash
# Copy example env file
cp .env.example .env

# Edit .env with your settings
# Ensure MongoDB is running on localhost:27017
```

#### 3. Initialize Database

```bash
# Create indexes
python -m database.migrations create
```

#### 4. Run Components

```bash
# Run crawler (one-time crawl)
python -m crawler.scraper

# Run API server
python -m api.main

# Run scheduler (daily automated crawls)
python -m scheduler.job_manager

# Run manual scheduled crawl
python -m scheduler.job_manager manual
```

## 📖 API Documentation

### Base URL

```
http://localhost:8000
```

### Authentication

All endpoints require `X-API-Key` header:

```bash
curl -H "X-API-Key: dev-key-123" http://localhost:8000/books
```

Default API keys (from .env):

- `dev-key-123`
- `prod-key-456`
- `test-key-789`

### Endpoints

#### 📚 Get Books

```http
GET /books?category=Fiction&min_price=10&max_price=50&rating=4&sort_by=price&page=1&limit=20
```

**Query Parameters:**

- `category` (optional): Filter by category
- `min_price` (optional): Minimum price
- `max_price` (optional): Maximum price
- `rating` (optional): Filter by rating (1-5)
- `sort_by` (optional): Sort field (`rating`, `price`, `price_desc`, `reviews`)
- `page` (optional): Page number (default: 1)
- `limit` (optional): Items per page (default: 20, max: 100)

**Response:**

```json
{
  "items": [...],
  "total": 1000,
  "page": 1,
  "limit": 20,
  "pages": 50
}
```

#### 📖 Get Book by ID

```http
GET /books/{book_id}
```

**Response:**

```json
{
  "book_id": "1000",
  "name": "A Light in the Attic",
  "description": "...",
  "category": "Poetry",
  "price_incl_tax": 51.77,
  "price_excl_tax": 51.77,
  "availability": "In stock (22 available)",
  "rating": 3,
  "num_reviews": 0,
  "image_url": "https://...",
  "source_url": "https://...",
  ...
}
```

#### 📊 Get Changes

```http
GET /changes?change_type=price_change&start_date=2025-11-04T00:00:00&page=1&limit=20
```

**Query Parameters:**

- `change_type` (optional): Filter by type (`new_book`, `price_change`, `availability_change`, `rating_change`, `content_update`)
- `start_date` (optional): ISO format datetime
- `end_date` (optional): ISO format datetime
- `page`, `limit`: Pagination

#### 📈 Get Changes Summary

```http
GET /changes/summary?hours=24
```

Returns aggregated change statistics for the specified time period.

#### 🔍 Get Book Change History

```http
GET /changes/book/{book_id}
```

Returns all changes detected for a specific book.

#### 📚 Get Categories List

```http
GET /books/categories/list
```

Returns all available book categories.

### Interactive API Documentation

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### 📮 Postman Collection

A complete Postman collection is included for easy API testing:

**Files:**

- `Books_Crawler_API.postman_collection.json` - Complete collection with 28 requests
- `Books_Crawler_API.postman_environment.json` - Environment variables
- `POSTMAN_SETUP.md` - Detailed setup and usage guide

**Import to Postman:**

1. Open Postman
2. Click **Import**
3. Select both JSON files
4. Choose the environment from the dropdown (top right)

**Collection includes:**

- Health & info endpoints (2 requests)
- Books queries with filters (10 requests)
- Change tracking endpoints (9 requests)
- Authentication tests (3 requests)
- Error handling tests (4 requests)

See `POSTMAN_SETUP.md` for complete documentation.

## 🗂️ Project Structure

```
web-crawling/
├── api/                      # REST API
│   ├── main.py              # FastAPI app
│   ├── auth.py              # API key authentication
│   ├── rate_limiter.py      # Rate limiting
│   └── routes/
│       ├── books.py         # Books endpoints
│       └── changes.py       # Changes endpoints
├── crawler/                  # Web crawler
│   ├── scraper.py           # Main crawler logic
│   ├── parser.py            # HTML parsing
│   └── resilience.py        # Retry & error handling
├── scheduler/                # Task scheduling
│   ├── job_manager.py       # APScheduler config
│   ├── change_detector.py   # Change detection
│   └── reporter.py          # Report generation
├── database/                 # Database layer
│   ├── models.py            # Pydantic schemas
│   ├── mongodb.py           # MongoDB operations
│   └── migrations.py        # Index management
├── utilities/                # Shared utilities
│   ├── config.py            # Configuration
│   ├── logger.py            # Logging setup
│   └── hashing.py           # Content hashing
├── tests/                    # Test suite
│   ├── test_crawler.py
│   ├── test_api.py
│   └── test_scheduler.py
├── docker-compose.yml        # Docker orchestration
├── Dockerfile               # Container image
├── requirements.txt         # Python dependencies
├── .env.example             # Example configuration
└── README.md                # This file
```

## 🧪 Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html

# Run specific test file
pytest tests/test_crawler.py -v

# Run tests in Docker
docker-compose run --rm api pytest
```

## 🔧 Configuration

### Environment Variables

| Variable                      | Default                     | Description                      |
| ----------------------------- | --------------------------- | -------------------------------- |
| `MONGODB_URI`                 | `mongodb://localhost:27017` | MongoDB connection string        |
| `DATABASE_NAME`               | `books_crawler`             | Database name                    |
| `API_HOST`                    | `0.0.0.0`                   | API server host                  |
| `API_PORT`                    | `8000`                      | API server port                  |
| `API_KEYS`                    | `dev-key-123,...`           | Comma-separated API keys         |
| `RATE_LIMIT_PER_HOUR`         | `100`                       | Rate limit per API key           |
| `CRAWLER_CONCURRENT_REQUESTS` | `20`                        | Max concurrent requests          |
| `CRAWLER_REQUEST_DELAY`       | `0.1`                       | Delay between requests (seconds) |
| `SCHEDULER_ENABLED`           | `true`                      | Enable scheduler                 |
| `SCHEDULER_CRON`              | `0 2 * * *`                 | Cron expression (2 AM daily)     |
| `LOG_LEVEL`                   | `INFO`                      | Logging level                    |
| `ENVIRONMENT`                 | `development`               | Environment mode                 |

### Cron Schedule Format

```
SCHEDULER_CRON="minute hour day month day_of_week"

Examples:
0 2 * * *     # 2 AM every day
0 */6 * * *   # Every 6 hours
30 9 * * 1    # 9:30 AM every Monday
```

## 🗄️ MongoDB Schema

### Books Collection

```javascript
{
  "_id": ObjectId,
  "book_id": "1000",
  "name": "A Light in the Attic",
  "description": "Full description...",
  "category": "Poetry",
  "price_incl_tax": 51.77,
  "price_excl_tax": 51.77,
  "availability": "In stock (22 available)",
  "stock_quantity": 22,
  "num_reviews": 0,
  "image_url": "https://...",
  "rating": 3,
  "source_url": "https://...",
  "upc": "a897fe39b1053632",
  "content_hash": "sha256_hash",
  "raw_html": "base64_gzipped_html",
  "metadata": {
    "first_crawled_at": ISODate,
    "last_updated_at": ISODate,
    "crawl_status": "success",
    "last_check_at": ISODate
  }
}
```

**Indexes:** `source_url` (unique), `book_id` (unique), `category`, `price_incl_tax`, `rating`

### Change Logs Collection

```javascript
{
  "book_id": "1000",
  "change_type": "price_change",
  "timestamp": ISODate,
  "old_values": {"price_incl_tax": 51.77},
  "new_values": {"price_incl_tax": 49.99},
  "details": "Price decreased from £51.77 to £49.99"
}
```

**Indexes:** `book_id`, `timestamp` (desc), `change_type`

## 📊 Usage Examples

### Example 1: Run a Full Crawl

```bash
# Local
python -m crawler.scraper

# Docker
docker-compose run --rm crawler

# Resume from failure
python -m crawler.scraper --resume
```

### Example 2: Query Books via API

```bash
# Get all fiction books under £20
curl -H "X-API-Key: dev-key-123" \
  "http://localhost:8000/books?category=Fiction&max_price=20"

# Get highest rated books
curl -H "X-API-Key: dev-key-123" \
  "http://localhost:8000/books?sort_by=rating&limit=10"

# Get specific book
curl -H "X-API-Key: dev-key-123" \
  "http://localhost:8000/books/1000"
```

### Example 3: Monitor Changes

```bash
# Get recent changes
curl -H "X-API-Key: dev-key-123" \
  "http://localhost:8000/changes?hours=24"

# Get price changes only
curl -H "X-API-Key: dev-key-123" \
  "http://localhost:8000/changes?change_type=price_change"

# Get changes summary
curl -H "X-API-Key: dev-key-123" \
  "http://localhost:8000/changes/summary?hours=48"
```

### Example 4: Generate Reports

```python
# Generate daily report
from database import get_database
from scheduler.reporter import generate_change_report
import asyncio

async def main():
    db = await get_database()
    report = await generate_change_report(
        db,
        hours=24,
        format='json',
        output_path='reports/daily_report.json'
    )
    print(report)

asyncio.run(main())
```

**Example JSON Report Output:**
```json
{
  "summary": {
    "report_generated_at": "2025-11-06T10:38:27.534149",
    "time_period_hours": 24,
    "total_books_in_catalog": 1000,
    "total_changes": 1,
    "changes_by_type": {
      "price_change": 1
    }
  },
  "changes": [
    {
      "book_id": "1",
      "change_type": "price_change",
      "timestamp": "2025-11-06T10:38:27.443000",
      "old_values": {
        "price_incl_tax": 1000.0
      },
      "new_values": {
        "price_incl_tax": 26.08
      },
      "details": "Price changed from £1000.0 to £26.08"
    }
  ]
}
```

**Example CSV Report Output:**
```csv
# SUMMARY
Report Generated At,2025-11-06T10:38:27.534149
Time Period (hours),24
Total Books in Catalog,1000
Total Changes,1

# CHANGES BY TYPE
price_change,1

# DETAILED CHANGES
book_id,change_type,timestamp,details,old_values,new_values
1,price_change,2025-11-06T10:38:27.443000,"Price changed from £1000.0 to £26.08","{""price_incl_tax"": 1000.0}","{""price_incl_tax"": 26.08}"
```

Reports are automatically generated daily at 2 AM and saved to the `reports/` directory.

## 🐛 Troubleshooting

### MongoDB Connection Issues

```bash
# Check MongoDB is running
docker-compose ps mongodb

# View MongoDB logs
docker-compose logs mongodb

# Restart MongoDB
docker-compose restart mongodb
```

### API Not Responding

```bash
# Check API logs
docker-compose logs api

# Restart API
docker-compose restart api

# Check health endpoint
curl http://localhost:8000/health
```

### Crawler Errors

```bash
# Check crawler logs
docker-compose logs crawler

# Run with verbose logging
LOG_LEVEL=DEBUG python -m crawler.scraper

# Test with sample HTML
pytest tests/test_crawler.py -v
```

### Rate Limiting Issues

```bash
# Check rate limit headers in response
curl -i -H "X-API-Key: dev-key-123" http://localhost:8000/books

# Increase rate limit in .env
RATE_LIMIT_PER_HOUR=200
```

## 📄 License

This project is for educational/demonstration purposes.

## 👤 Author

Developed as a take-home assessment for Filerskeepers.

## 📧 Contact

For questions or issues, contact: sudipto@filerskeepers.co
