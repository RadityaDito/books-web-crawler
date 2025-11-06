"""Configuration management using pydantic-settings."""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # MongoDB Configuration
    mongodb_uri: str = "mongodb://localhost:27017"
    database_name: str = "books_crawler"

    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_keys: str = "dev-key-123,prod-key-456,test-key-789"

    # Rate Limiting
    rate_limit_per_hour: int = 100

    # Crawler Configuration
    crawler_base_url: str = "https://books.toscrape.com"
    crawler_concurrent_requests: int = 10
    crawler_request_delay: float = 0.5
    crawler_max_retries: int = 5

    # Scheduler Configuration
    scheduler_enabled: bool = True
    scheduler_cron: str = "0 2 * * *"

    # Logging Configuration
    log_level: str = "INFO"
    log_format: str = "json"

    # Application Mode
    environment: str = "development"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False
    )

    @property
    def api_keys_list(self) -> List[str]:
        """Parse API keys from comma-separated string."""
        return [key.strip() for key in self.api_keys.split(",")]

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.environment.lower() == "production"


# Global settings instance
settings = Settings()
