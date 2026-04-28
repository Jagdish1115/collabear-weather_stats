"""Validator for weather data records."""

from datetime import datetime
from typing import Optional, Tuple

from src.ingestion.parser import WeatherRecord


class ValidationError(Exception):
    """Raised when validation fails."""

    pass


class Validator:
    """Validate weather records."""

    DATE_FORMAT = "%Y%m%d"
    MIN_DATE = datetime.strptime("19850101", DATE_FORMAT).date()
    MAX_DATE = datetime.strptime("20141231", DATE_FORMAT).date()

    # Temperature bounds in tenths of Celsius
    MIN_TEMP_TENTHS = -500  # -50°C
    MAX_TEMP_TENTHS = 600  # 60°C

    @staticmethod
    def validate_record(record: WeatherRecord) -> Tuple[bool, Optional[str]]:
        """Validate a weather record.

        Args:
            record: WeatherRecord to validate

        Returns:
            Tuple of (is_valid: bool, error_message: Optional[str])
        """
        try:
            # Validate date format and range
            date = datetime.strptime(record.measurement_date, Validator.DATE_FORMAT).date()
            if date < Validator.MIN_DATE or date > Validator.MAX_DATE:
                return False, f"Date {record.measurement_date} out of range [{Validator.MIN_DATE}, {Validator.MAX_DATE}]"

            # Validate temperature values (if not missing)
            if record.max_temp_tenths is not None:
                if record.max_temp_tenths < Validator.MIN_TEMP_TENTHS or record.max_temp_tenths > Validator.MAX_TEMP_TENTHS:
                    return False, f"Max temp {record.max_temp_tenths} out of reasonable range"

            if record.min_temp_tenths is not None:
                if record.min_temp_tenths < Validator.MIN_TEMP_TENTHS or record.min_temp_tenths > Validator.MAX_TEMP_TENTHS:
                    return False, f"Min temp {record.min_temp_tenths} out of reasonable range"

            # Check that min <= max temperature
            if record.max_temp_tenths is not None and record.min_temp_tenths is not None:
                if record.min_temp_tenths > record.max_temp_tenths:
                    return False, f"Min temp ({record.min_temp_tenths}) > max temp ({record.max_temp_tenths})"

            # Validate precipitation (should be non-negative)
            if record.precipitation_tenths is not None:
                if record.precipitation_tenths < 0:
                    return False, f"Precipitation {record.precipitation_tenths} is negative"

            return True, None

        except (ValueError, AttributeError) as e:
            return False, f"Validation error: {str(e)}"

    @staticmethod
    def validate_records(records: list[WeatherRecord]) -> Tuple[list[WeatherRecord], list[Tuple[WeatherRecord, str]]]:
        """Validate multiple records.

        Args:
            records: List of WeatherRecord objects

        Returns:
            Tuple of (valid_records, invalid_records_with_errors)
        """
        valid_records = []
        invalid_records = []

        for record in records:
            is_valid, error_msg = Validator.validate_record(record)
            if is_valid:
                valid_records.append(record)
            else:
                invalid_records.append((record, error_msg or "Unknown error"))

        return valid_records, invalid_records
