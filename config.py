"""Application configuration settings."""

import os
from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    database_url: str = "postgresql://postgres:postgres@localhost:5432/weather_db"
    database_echo: bool = False
    database_pool_size: int = 20
    database_max_overflow: int = 0

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_title: str = "Weather Data API"
    api_version: str = "1.0.0"

    # Data paths
    wx_data_dir: str = "./wx_data"

    # Logging
    log_level: str = "INFO"

    # Ingestion
    batch_size: int = 1000
    date_range_start: str = "1985-01-01"
    date_range_end: str = "2014-12-31"

    class Config:
        """Pydantic config."""

        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
