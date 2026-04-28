"""SQLAlchemy ORM models for the weather database."""

import uuid
from datetime import datetime

from sqlalchemy import Column, Date, DateTime, Enum, Float, ForeignKey, Integer, String, UniqueConstraint, Boolean, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import declarative_base
from sqlalchemy.types import TypeDecorator, CHAR

Base = declarative_base()


class GUID(TypeDecorator):
    """Platform-independent GUID type that uses CHAR(32) on SQLite and UUID on PostgreSQL."""

    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(UUID())
        return dialect.type_descriptor(CHAR(32))

    def process_bind_param(self, value, dialect):
        if value is None:
            return value
        if dialect.name == "postgresql":
            return str(value)
        if not isinstance(value, uuid.UUID):
            return "%.32x" % uuid.UUID(value).int
        return "%.32x" % value.int

    def process_result_value(self, value, dialect):
        if value is None:
            return value
        if not isinstance(value, uuid.UUID):
            return uuid.UUID(value)
        return value


class Station(Base):
    """Weather station reference data."""

    __tablename__ = "stations"

    station_id = Column(String(12), primary_key=True)  # NOAA station ID
    name = Column(String(255), unique=True, nullable=True)  # Optional station name
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    elevation = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<Station(station_id={self.station_id}, name={self.name})>"


class WeatherRecord(Base):
    """Daily weather records."""

    __tablename__ = "weather_records"

    record_id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    station_id = Column(String(12), ForeignKey("stations.station_id"), nullable=False)
    measurement_date = Column(Date, nullable=False)

    # Raw values (in tenths of units)
    max_temp_tenths = Column(Integer, nullable=True)  # NULL if missing
    min_temp_tenths = Column(Integer, nullable=True)  # NULL if missing
    precipitation_tenths = Column(Integer, nullable=True)  # NULL if missing

    # Converted values (proper units)
    max_temp_celsius = Column(Float, nullable=True)  # NULL if missing
    min_temp_celsius = Column(Float, nullable=True)  # NULL if missing
    precipitation_mm = Column(Float, nullable=True)  # NULL if missing

    is_valid = Column(Boolean, default=True)  # False if any -9999 values
    source_file = Column(String(255), nullable=True)
    ingested_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Unique constraint on (station_id, measurement_date)
    __table_args__ = (
        UniqueConstraint("station_id", "measurement_date", name="uq_station_date"),
        Index("idx_station_date", "station_id", "measurement_date"),
    )

    def __repr__(self):
        return f"<WeatherRecord(station_id={self.station_id}, date={self.measurement_date})>"


class YearlyStatistic(Base):
    """Aggregated yearly statistics per station."""

    __tablename__ = "yearly_statistics"

    stat_id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    station_id = Column(String(12), ForeignKey("stations.station_id"), nullable=False)
    year = Column(Integer, nullable=False)

    avg_max_temp_celsius = Column(Float, nullable=True)  # NULL if all missing
    avg_min_temp_celsius = Column(Float, nullable=True)  # NULL if all missing
    total_precipitation_mm = Column(Float, nullable=True)  # NULL if all missing
    record_count = Column(Integer, default=0)  # Count of valid records used

    calculated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Unique constraint on (station_id, year)
    __table_args__ = (
        UniqueConstraint("station_id", "year", name="uq_station_year"),
        Index("idx_station_year", "station_id", "year"),
    )

    def __repr__(self):
        return f"<YearlyStatistic(station_id={self.station_id}, year={self.year})>"


class IngestionLog(Base):
    """Audit trail for data ingestion."""

    __tablename__ = "ingestion_log"

    log_id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    file_name = Column(String(255), nullable=False)
    station_id = Column(String(12), ForeignKey("stations.station_id"), nullable=False)

    total_records = Column(Integer, default=0)
    inserted_records = Column(Integer, default=0)
    skipped_duplicates = Column(Integer, default=0)
    invalid_records = Column(Integer, default=0)

    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    status = Column(String(20), default="pending")  # 'pending', 'success', 'partial', 'failed'
    error_message = Column(String(1000), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<IngestionLog(file_name={self.file_name}, status={self.status})>"
