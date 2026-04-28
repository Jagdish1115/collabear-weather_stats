"""Unit tests for the validator module."""

import pytest

from src.ingestion.parser import WeatherRecord
from src.ingestion.validator import Validator


class TestValidator:
    """Tests for the Validator class."""

    def test_validate_record_valid(self):
        """Test validating a valid record."""
        record = WeatherRecord("USC00110072", "20140630", 220, 150, 50)
        is_valid, error = Validator.validate_record(record)

        assert is_valid
        assert error is None

    def test_validate_record_with_missing_values(self):
        """Test validating record with missing values is valid."""
        record = WeatherRecord("USC00110072", "20140630", 220, None, 50)
        is_valid, error = Validator.validate_record(record)

        assert is_valid
        assert error is None

    def test_validate_record_all_missing(self):
        """Test validating record with all missing values is valid."""
        record = WeatherRecord("USC00110072", "20140630", None, None, None)
        is_valid, error = Validator.validate_record(record)

        assert is_valid
        assert error is None

    def test_validate_record_date_before_range(self):
        """Test record with date before valid range is invalid."""
        record = WeatherRecord("USC00110072", "19840101", 10, 5, 0)
        is_valid, error = Validator.validate_record(record)

        assert not is_valid
        assert "out of range" in error

    def test_validate_record_date_after_range(self):
        """Test record with date after valid range is invalid."""
        record = WeatherRecord("USC00110072", "20150101", 10, 5, 0)
        is_valid, error = Validator.validate_record(record)

        assert not is_valid
        assert "out of range" in error

    def test_validate_record_temp_too_high(self):
        """Test record with temperature too high is invalid."""
        record = WeatherRecord("USC00110072", "20140630", 700, 150, 50)  # 70°C
        is_valid, error = Validator.validate_record(record)

        assert not is_valid
        assert "out of reasonable range" in error

    def test_validate_record_temp_too_low(self):
        """Test record with temperature too low is invalid."""
        record = WeatherRecord("USC00110072", "20140630", 220, -600, 50)  # -60°C
        is_valid, error = Validator.validate_record(record)

        assert not is_valid
        assert "out of reasonable range" in error

    def test_validate_record_min_greater_than_max(self):
        """Test record where min > max is invalid."""
        record = WeatherRecord("USC00110072", "20140630", 100, 200, 50)
        is_valid, error = Validator.validate_record(record)

        assert not is_valid
        assert "Min temp" in error and "max temp" in error

    def test_validate_record_negative_precipitation(self):
        """Test record with negative precipitation is invalid."""
        record = WeatherRecord("USC00110072", "20140630", 220, 150, -10)
        is_valid, error = Validator.validate_record(record)

        assert not is_valid
        assert "negative" in error

    def test_validate_records_batch(self):
        """Test validating a batch of records."""
        records = [
            WeatherRecord("USC00110072", "20140630", 220, 150, 50),  # Valid
            WeatherRecord("USC00110072", "20140701", 700, 150, 50),  # Invalid (temp)
            WeatherRecord("USC00110072", "20140702", 100, 200, 50),  # Invalid (min > max)
        ]

        valid, invalid = Validator.validate_records(records)

        assert len(valid) == 1
        assert len(invalid) == 2
        assert valid[0].measurement_date == "20140630"


if __name__ == "__main__":
    pytest.main([__file__])
