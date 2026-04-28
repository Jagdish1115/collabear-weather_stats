"""Integration tests for the ingestion flow."""

import pytest
from pathlib import Path

from src.ingestion.ingester import Ingester
from src.database.models import Station, WeatherRecord, IngestionLog


class TestIngestionFlow:
    """Integration tests for end-to-end ingestion."""

    def test_ingest_sample_file(self, test_session, sample_data_dir, monkeypatch):
        """Test ingesting a sample weather data file."""
        # Patch the SessionLocal to use test session
        import src.ingestion.ingester

        original_sessionlocal = src.ingestion.ingester.SessionLocal

        def mock_sessionlocal():
            return test_session

        monkeypatch.setattr(src.ingestion.ingester, "SessionLocal", mock_sessionlocal)

        # Run ingestion
        ingester = Ingester(data_dir=str(sample_data_dir), batch_size=5)
        stats = ingester.ingest_all()

        # Verify stats
        assert stats["total_files"] == 1
        assert stats["total_records"] == 10
        assert stats["inserted_records"] == 10
        assert stats["skipped_duplicates"] == 0
        assert stats["invalid_records"] == 0

        # Verify station was created
        station = test_session.query(Station).filter(Station.station_id == "USC00110072").first()
        assert station is not None

        # Verify records were inserted
        records = test_session.query(WeatherRecord).filter(WeatherRecord.station_id == "USC00110072").all()
        assert len(records) == 10

        # Verify record data was converted correctly
        record = records[0]
        assert record.measurement_date.isoformat() == "1985-01-01"
        assert record.max_temp_celsius == -2.2
        assert record.min_temp_celsius == -12.8
        assert record.precipitation_mm == 9.4
        assert record.is_valid

    def test_ingest_file_twice_no_duplicates(self, test_session, sample_data_dir, monkeypatch):
        """Test that running ingestion twice doesn't create duplicates."""
        # Patch SessionLocal
        import src.ingestion.ingester

        original_sessionlocal = src.ingestion.ingester.SessionLocal

        def mock_sessionlocal():
            return test_session

        monkeypatch.setattr(src.ingestion.ingester, "SessionLocal", mock_sessionlocal)

        # Run ingestion twice
        ingester = Ingester(data_dir=str(sample_data_dir), batch_size=5)

        stats1 = ingester.ingest_all()
        assert stats1["inserted_records"] == 10

        stats2 = ingester.ingest_all()
        assert stats2["inserted_records"] == 0  # No new records
        assert stats2["skipped_duplicates"] == 10  # All were duplicates

        # Verify only 10 records total
        total_records = test_session.query(WeatherRecord).count()
        assert total_records == 10

    def test_ingest_missing_values_marked_invalid(self, test_session, sample_data_dir, monkeypatch):
        """Test that records with missing values are marked as invalid."""
        # Create a test file with missing values
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            test_file = temp_path / "USC00110074.txt"
            test_file.write_text(
                """\
19850101\t100\t50\t25
19850102\t-9999\t50\t25
19850103\t100\t-9999\t25
19850104\t100\t50\t-9999
"""
            )

            # Patch SessionLocal
            import src.ingestion.ingester

            def mock_sessionlocal():
                return test_session

            monkeypatch.setattr(src.ingestion.ingester, "SessionLocal", mock_sessionlocal)

            # Run ingestion
            ingester = Ingester(data_dir=str(temp_path), batch_size=10)
            stats = ingester.ingest_all()

            # Verify records
            records = test_session.query(WeatherRecord).order_by(WeatherRecord.measurement_date).all()

            assert records[0].is_valid is True  # All values present
            assert records[1].is_valid is False  # Max temp missing
            assert records[2].is_valid is False  # Min temp missing
            assert records[3].is_valid is False  # Precipitation missing

    def test_ingestion_log_created(self, test_session, sample_data_dir, monkeypatch):
        """Test that ingestion logs are created."""
        # Patch SessionLocal
        import src.ingestion.ingester

        def mock_sessionlocal():
            return test_session

        monkeypatch.setattr(src.ingestion.ingester, "SessionLocal", mock_sessionlocal)

        # Run ingestion
        ingester = Ingester(data_dir=str(sample_data_dir), batch_size=5)
        stats = ingester.ingest_all()

        # Verify log was created
        log = test_session.query(IngestionLog).first()
        assert log is not None
        assert log.file_name == "USC00110072.txt"
        assert log.station_id == "USC00110072"
        assert log.total_records == 10
        assert log.inserted_records == 10
        assert log.status == "success"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
