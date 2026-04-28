"""Pydantic schemas for API requests and responses."""

from datetime import date, datetime
from typing import Optional, Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field

T = TypeVar("T")


class WeatherRecordSchema(BaseModel):
    """Schema for weather record response."""

    record_id: UUID
    station_id: str
    measurement_date: date
    max_temp_celsius: Optional[float] = None
    min_temp_celsius: Optional[float] = None
    precipitation_mm: Optional[float] = None
    is_valid: bool
    ingested_at: datetime

    class Config:
        from_attributes = True


class YearlyStatisticSchema(BaseModel):
    """Schema for yearly statistic response."""

    stat_id: UUID
    station_id: str
    year: int
    avg_max_temp_celsius: Optional[float] = None
    avg_min_temp_celsius: Optional[float] = None
    total_precipitation_mm: Optional[float] = None
    record_count: int
    calculated_at: datetime

    class Config:
        from_attributes = True


class StationSchema(BaseModel):
    """Schema for station response."""

    station_id: str
    name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    elevation: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class IngestionLogSchema(BaseModel):
    """Schema for ingestion log response."""

    log_id: UUID
    file_name: str
    station_id: str
    total_records: int
    inserted_records: int
    skipped_duplicates: int
    invalid_records: int
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    status: str
    error_message: Optional[str] = None

    class Config:
        from_attributes = True


class PaginationParams(BaseModel):
    """Pagination parameters."""

    limit: int = Field(default=100, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response."""

    items: list[T]
    total: int
    limit: int
    offset: int
    total_pages: int

    @staticmethod
    def create(items: list[T], total: int, limit: int, offset: int) -> "PaginatedResponse[T]":
        """Create a paginated response.

        Args:
            items: List of items
            total: Total count of items
            limit: Pagination limit
            offset: Pagination offset

        Returns:
            PaginatedResponse object
        """
        total_pages = (total + limit - 1) // limit if total > 0 else 0
        return PaginatedResponse(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            total_pages=total_pages,
        )
