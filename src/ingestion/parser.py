"""Parser for weather data files."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class WeatherRecord:
    """Represents a single weather record."""

    station_id: str
    measurement_date: str  # YYYYMMDD format
    max_temp_tenths: Optional[int]  # None if -9999
    min_temp_tenths: Optional[int]  # None if -9999
    precipitation_tenths: Optional[int]  # None if -9999

    def has_missing_values(self) -> bool:
        """Check if record has any missing values."""
        return any(v is None for v in [self.max_temp_tenths, self.min_temp_tenths, self.precipitation_tenths])


class ParsingError(Exception):
    """Raised when parsing fails."""

    pass


class Parser:
    """Parse weather data from tab-separated files."""

    MISSING_VALUE = -9999

    @staticmethod
    def parse_line(line: str, station_id: str) -> WeatherRecord:
        """Parse a single line from weather data file.

        Args:
            line: Tab-separated string with format: YYYYMMDD max_temp min_temp precipitation
            station_id: The NOAA station ID

        Returns:
            WeatherRecord object

        Raises:
            ParsingError: If line format is invalid
        """
        line = line.strip()
        if not line:
            raise ParsingError("Empty line")

        try:
            parts = line.split("\t")
            if len(parts) != 4:
                raise ParsingError(f"Expected 4 fields, got {len(parts)}")

            date_str = parts[0].strip()
            max_temp = int(parts[1].strip())
            min_temp = int(parts[2].strip())
            precipitation = int(parts[3].strip())

            # Validate date format (YYYYMMDD)
            if len(date_str) != 8 or not date_str.isdigit():
                raise ParsingError(f"Invalid date format: {date_str}")

            # Convert -9999 to None for missing values
            max_temp = None if max_temp == Parser.MISSING_VALUE else max_temp
            min_temp = None if min_temp == Parser.MISSING_VALUE else min_temp
            precipitation = None if precipitation == Parser.MISSING_VALUE else precipitation

            return WeatherRecord(
                station_id=station_id,
                measurement_date=date_str,
                max_temp_tenths=max_temp,
                min_temp_tenths=min_temp,
                precipitation_tenths=precipitation,
            )

        except (ValueError, IndexError) as e:
            raise ParsingError(f"Failed to parse line: {line}") from e

    @staticmethod
    def parse_file(file_path: str, station_id: str) -> list[WeatherRecord]:
        """Parse entire weather data file.

        Args:
            file_path: Path to weather data file
            station_id: The NOAA station ID

        Returns:
            List of WeatherRecord objects

        Raises:
            ParsingError: If file cannot be read or lines are invalid
        """
        records = []
        try:
            with open(file_path, "r") as f:
                for line_num, line in enumerate(f, 1):
                    try:
                        record = Parser.parse_line(line, station_id)
                        records.append(record)
                    except ParsingError as e:
                        raise ParsingError(f"Line {line_num}: {str(e)}") from e
        except IOError as e:
            raise ParsingError(f"Failed to read file {file_path}: {str(e)}") from e

        return records
