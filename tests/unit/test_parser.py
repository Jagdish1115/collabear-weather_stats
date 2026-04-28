"""Unit tests for the parser module."""

import pytest

from src.ingestion.parser import Parser, ParsingError, WeatherRecord


class TestParser:
    """Tests for the Parser class."""

    def test_parse_line_valid(self):
        """Test parsing a valid line."""
        line = "19850101\t-22\t-128\t94"
        record = Parser.parse_line(line, "USC00110072")

        assert record.station_id == "USC00110072"
        assert record.measurement_date == "19850101"
        assert record.max_temp_tenths == -22
        assert record.min_temp_tenths == -128
        assert record.precipitation_tenths == 94
        assert not record.has_missing_values()

    def test_parse_line_with_missing_values(self):
        """Test parsing a line with missing values (-9999)."""
        line = "19850201\t-83\t-9999\t0"
        record = Parser.parse_line(line, "USC00110072")

        assert record.station_id == "USC00110072"
        assert record.measurement_date == "19850201"
        assert record.max_temp_tenths == -83
        assert record.min_temp_tenths is None  # -9999 converted to None
        assert record.precipitation_tenths == 0
        assert record.has_missing_values()

    def test_parse_line_all_missing(self):
        """Test parsing a line with all missing values."""
        line = "19910723\t-9999\t-9999\t-9999"
        record = Parser.parse_line(line, "USC00110072")

        assert record.max_temp_tenths is None
        assert record.min_temp_tenths is None
        assert record.precipitation_tenths is None
        assert record.has_missing_values()

    def test_parse_line_whitespace(self):
        """Test parsing with extra whitespace."""
        line = "  19850101  \t  -22  \t  -128  \t  94  "
        record = Parser.parse_line(line, "USC00110072")

        assert record.max_temp_tenths == -22
        assert record.min_temp_tenths == -128
        assert record.precipitation_tenths == 94

    def test_parse_line_empty_line(self):
        """Test parsing an empty line raises error."""
        with pytest.raises(ParsingError):
            Parser.parse_line("", "USC00110072")

    def test_parse_line_invalid_date(self):
        """Test parsing invalid date format raises error."""
        with pytest.raises(ParsingError):
            Parser.parse_line("2024/01/01\t10\t5\t0", "USC00110072")

    def test_parse_line_missing_fields(self):
        """Test parsing line with missing fields raises error."""
        with pytest.raises(ParsingError):
            Parser.parse_line("19850101\t-22\t-128", "USC00110072")

    def test_parse_line_invalid_temperature(self):
        """Test parsing with invalid temperature value raises error."""
        with pytest.raises(ParsingError):
            Parser.parse_line("19850101\tabc\t-128\t94", "USC00110072")

    def test_weather_record_has_missing_values(self):
        """Test has_missing_values method."""
        # Record with no missing values
        record1 = WeatherRecord("USC00110072", "19850101", 100, 50, 25)
        assert not record1.has_missing_values()

        # Record with one missing value
        record2 = WeatherRecord("USC00110072", "19850101", None, 50, 25)
        assert record2.has_missing_values()

        # Record with all missing values
        record3 = WeatherRecord("USC00110072", "19850101", None, None, None)
        assert record3.has_missing_values()


if __name__ == "__main__":
    pytest.main([__file__])
