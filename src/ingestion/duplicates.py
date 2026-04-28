"""Duplicate detection for weather records."""

from datetime import datetime
from typing import Tuple

from sqlalchemy.orm import Session

from src.database.models import WeatherRecord as WeatherRecordModel


class DuplicateDetector:
    """Detect duplicate weather records in database."""

    @staticmethod
    def record_exists(db: Session, station_id: str, measurement_date: str) -> bool:
        """Check if a record already exists.

        Args:
            db: Database session
            station_id: NOAA station ID
            measurement_date: Date in YYYYMMDD format

        Returns:
            True if record exists, False otherwise
        """
        try:
            # Convert date string to date object
            date_obj = datetime.strptime(measurement_date, "%Y%m%d").date()

            # Query for existing record
            existing = (
                db.query(WeatherRecordModel)
                .filter(
                    WeatherRecordModel.station_id == station_id,
                    WeatherRecordModel.measurement_date == date_obj,
                )
                .first()
            )

            return existing is not None
        except Exception:
            return False

    @staticmethod
    def check_batch(db: Session, records: list) -> Tuple[list, list]:
        """Check a batch of records for duplicates.

        Args:
            db: Database session
            records: List of WeatherRecord objects (from parser)

        Returns:
            Tuple of (new_records, duplicate_records)
        """
        new_records = []
        duplicate_records = []

        for record in records:
            if DuplicateDetector.record_exists(db, record.station_id, record.measurement_date):
                duplicate_records.append(record)
            else:
                new_records.append(record)

        return new_records, duplicate_records
