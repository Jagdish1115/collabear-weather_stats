"""Main ingestion orchestrator."""

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Tuple

from sqlalchemy.orm import Session

from config import settings
from src.database.models import Station, WeatherRecord as WeatherRecordModel, IngestionLog
from src.database.connection import SessionLocal
from src.ingestion.parser import Parser, ParsingError
from src.ingestion.validator import Validator
from src.ingestion.duplicates import DuplicateDetector

logger = logging.getLogger(__name__)


class IngestionError(Exception):
    """Raised when ingestion fails."""

    pass


class Ingester:
    """Orchestrate weather data ingestion."""

    def __init__(self, data_dir: str = None, batch_size: int = None):
        """Initialize ingester.

        Args:
            data_dir: Directory containing weather data files
            batch_size: Number of records to batch insert
        """
        self.data_dir = data_dir or settings.wx_data_dir
        self.batch_size = batch_size or settings.batch_size

    def ingest_all(self) -> dict:
        """Ingest all weather data files.

        Returns:
            Dictionary with ingestion statistics
        """
        stats = {
            "total_files": 0,
            "total_records": 0,
            "inserted_records": 0,
            "skipped_duplicates": 0,
            "invalid_records": 0,
            "errors": [],
        }

        db = SessionLocal()
        try:
            # Get all txt files from data directory
            data_path = Path(self.data_dir)
            if not data_path.exists():
                raise IngestionError(f"Data directory not found: {self.data_dir}")

            txt_files = sorted(data_path.glob("*.txt"))
            stats["total_files"] = len(txt_files)

            logger.info(f"Found {len(txt_files)} weather data files")

            for file_path in txt_files:
                try:
                    self._ingest_file(db, file_path, stats)
                except Exception as e:
                    logger.error(f"Error ingesting {file_path.name}: {str(e)}")
                    stats["errors"].append(str(e))

            logger.info(f"Ingestion complete. Inserted: {stats['inserted_records']}, Duplicates: {stats['skipped_duplicates']}, Invalid: {stats['invalid_records']}")

        finally:
            db.close()

        return stats

    def _ingest_file(self, db: Session, file_path: Path, stats: dict) -> None:
        """Ingest a single weather data file.

        Args:
            db: Database session
            file_path: Path to weather data file
            stats: Statistics dictionary to update
        """
        file_name = file_path.name
        station_id = file_name.replace(".txt", "")

        logger.info(f"Ingesting {file_name}...")
        started_at = datetime.utcnow()

        try:
            # Ensure station exists
            station = db.query(Station).filter(Station.station_id == station_id).first()
            if not station:
                station = Station(station_id=station_id)
                db.add(station)
                db.commit()
                logger.debug(f"Created new station: {station_id}")

            # Parse file
            try:
                records = Parser.parse_file(str(file_path), station_id)
            except ParsingError as e:
                logger.error(f"Parsing failed for {file_name}: {str(e)}")
                self._log_ingestion(db, file_name, station_id, 0, 0, 0, 0, started_at, "failed", str(e))
                return

            file_total = len(records)
            stats["total_records"] += file_total

            # Validate records
            valid_records, invalid_records = Validator.validate_records(records)
            stats["invalid_records"] += len(invalid_records)

            if invalid_records:
                logger.warning(f"Found {len(invalid_records)} invalid records in {file_name}")

            # Check for duplicates
            new_records, duplicates = DuplicateDetector.check_batch(db, valid_records)
            stats["skipped_duplicates"] += len(duplicates)

            # Convert and insert new records
            inserted = self._batch_insert_records(db, new_records)
            stats["inserted_records"] += inserted

            # Log ingestion
            self._log_ingestion(db, file_name, station_id, file_total, inserted, len(duplicates), len(invalid_records), started_at, "success", None)

            logger.info(f"Completed {file_name}: inserted {inserted}, duplicates {len(duplicates)}, invalid {len(invalid_records)}")

        except Exception as e:
            logger.error(f"Unexpected error ingesting {file_name}: {str(e)}")
            self._log_ingestion(db, file_name, station_id, 0, 0, 0, 0, started_at, "failed", str(e))
            raise

    def _batch_insert_records(self, db: Session, records: list) -> int:
        """Batch insert parsed records into database.

        Args:
            db: Database session
            records: List of parsed weather records

        Returns:
            Number of records inserted
        """
        if not records:
            return 0

        count = 0
        for i in range(0, len(records), self.batch_size):
            batch = records[i : i + self.batch_size]
            try:
                for record in batch:
                    # Convert tenths to proper units
                    max_temp_celsius = None if record.max_temp_tenths is None else record.max_temp_tenths / 10.0
                    min_temp_celsius = None if record.min_temp_tenths is None else record.min_temp_tenths / 10.0
                    precipitation_mm = None if record.precipitation_tenths is None else record.precipitation_tenths / 10.0

                    date_obj = datetime.strptime(record.measurement_date, "%Y%m%d").date()

                    db_record = WeatherRecordModel(
                        station_id=record.station_id,
                        measurement_date=date_obj,
                        max_temp_tenths=record.max_temp_tenths,
                        min_temp_tenths=record.min_temp_tenths,
                        precipitation_tenths=record.precipitation_tenths,
                        max_temp_celsius=max_temp_celsius,
                        min_temp_celsius=min_temp_celsius,
                        precipitation_mm=precipitation_mm,
                        is_valid=not record.has_missing_values(),
                        source_file=record.station_id + ".txt",
                    )
                    db.add(db_record)
                    count += 1

                db.commit()
                logger.debug(f"Inserted batch of {len(batch)} records")
            except Exception as e:
                db.rollback()
                logger.error(f"Failed to insert batch: {str(e)}")
                raise

        return count

    def _log_ingestion(
        self,
        db: Session,
        file_name: str,
        station_id: str,
        total_records: int,
        inserted: int,
        duplicates: int,
        invalid: int,
        started_at: datetime,
        status: str,
        error_message: str = None,
    ) -> None:
        """Log ingestion results.

        Args:
            db: Database session
            file_name: Name of file ingested
            station_id: Station ID
            total_records: Total records in file
            inserted: Records inserted
            duplicates: Duplicate records skipped
            invalid: Invalid records
            started_at: Start time
            status: Ingestion status (success, partial, failed)
            error_message: Error message if failed
        """
        log_entry = IngestionLog(
            file_name=file_name,
            station_id=station_id,
            total_records=total_records,
            inserted_records=inserted,
            skipped_duplicates=duplicates,
            invalid_records=invalid,
            started_at=started_at,
            completed_at=datetime.utcnow(),
            status=status,
            error_message=error_message,
        )
        db.add(log_entry)
        db.commit()
