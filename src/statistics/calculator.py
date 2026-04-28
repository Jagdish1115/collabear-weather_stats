"""Statistics calculation module."""

import logging
from datetime import datetime
from typing import Optional

from sqlalchemy import func, extract
from sqlalchemy.orm import Session

from src.database.models import WeatherRecord, YearlyStatistic

logger = logging.getLogger(__name__)


class StatisticsCalculator:
    """Calculate yearly statistics from weather records."""

    def __init__(self, db: Session):
        """Initialize calculator with database session.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db

    def calculate_all(self) -> dict:
        """Calculate statistics for all stations and years.

        Returns:
            Dictionary with calculation statistics
        """
        stats = {
            "total_stats": 0,
            "stations_processed": 0,
            "years_processed": 0,
            "errors": [],
        }

        try:
            # Get all unique station/year combinations
            query = self.db.query(
                WeatherRecord.station_id,
                extract("year", WeatherRecord.measurement_date).label("year"),
            ).distinct()

            combinations = query.all()
            logger.info(f"Found {len(combinations)} station/year combinations")

            processed_stations = set()
            processed_years = set()

            for station_id, year in combinations:
                try:
                    self.calculate_yearly_stats(station_id, int(year))
                    stats["total_stats"] += 1
                    processed_stations.add(station_id)
                    processed_years.add(int(year))

                except Exception as e:
                    logger.error(f"Error calculating stats for {station_id}/{year}: {str(e)}")
                    stats["errors"].append(f"{station_id}/{year}: {str(e)}")

            stats["stations_processed"] = len(processed_stations)
            stats["years_processed"] = len(processed_years)

        except Exception as e:
            logger.error(f"Error in calculate_all: {str(e)}")
            stats["errors"].append(f"Fatal error: {str(e)}")

        return stats

    def calculate_yearly_stats(self, station_id: str, year: int) -> Optional[YearlyStatistic]:
        """Calculate yearly statistics for a specific station and year.

        Args:
            station_id: NOAA station ID
            year: Year to calculate for

        Returns:
            YearlyStatistic object or None if no data
        """
        # Query valid records for the station/year
        records = (
            self.db.query(
                func.avg(WeatherRecord.max_temp_celsius).label("avg_max_temp"),
                func.avg(WeatherRecord.min_temp_celsius).label("avg_min_temp"),
                func.sum(WeatherRecord.precipitation_mm).label("total_precipitation"),
                func.count(WeatherRecord.record_id).label("record_count"),
            )
            .filter(
                WeatherRecord.station_id == station_id,
                WeatherRecord.is_valid == True,
                extract("year", WeatherRecord.measurement_date) == year,
            )
            .first()
        )

        if not records:
            logger.debug(f"No valid records for {station_id}/{year}")
            return None

        # Create or update yearly statistic
        existing_stat = (
            self.db.query(YearlyStatistic)
            .filter(
                YearlyStatistic.station_id == station_id,
                YearlyStatistic.year == year,
            )
            .first()
        )

        stat_data = {
            "avg_max_temp_celsius": records.avg_max_temp,
            "avg_min_temp_celsius": records.avg_min_temp,
            "total_precipitation_mm": records.total_precipitation,
            "record_count": records.record_count or 0,
            "calculated_at": datetime.utcnow(),
        }

        if existing_stat:
            # Update existing statistic
            for key, value in stat_data.items():
                setattr(existing_stat, key, value)
            logger.debug(f"Updated stats for {station_id}/{year}")
        else:
            # Create new statistic
            yearly_stat = YearlyStatistic(
                station_id=station_id,
                year=year,
                **stat_data,
            )
            self.db.add(yearly_stat)
            logger.debug(f"Created stats for {station_id}/{year}")

        self.db.commit()
        return existing_stat or yearly_stat

    def recalculate_all(self) -> dict:
        """Recalculate all statistics (delete and recreate).

        Returns:
            Dictionary with calculation statistics
        """
        logger.info("Deleting all existing yearly statistics...")
        self.db.query(YearlyStatistic).delete()
        self.db.commit()

        logger.info("Recalculating all statistics...")
        return self.calculate_all()
