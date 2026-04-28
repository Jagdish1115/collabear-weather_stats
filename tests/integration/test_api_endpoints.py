"""Integration tests for API endpoints."""

from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from src.app import app
from src.database.models import Station, WeatherRecord, YearlyStatistic


@pytest.fixture
def client(test_session, monkeypatch):
    """Create FastAPI test client with test database."""
    # Patch the get_db dependency
    from src.database.connection import get_db

    def override_get_db():
        yield test_session

    app.dependency_overrides[get_db] = override_get_db

    yield TestClient(app)

    app.dependency_overrides.clear()


@pytest.fixture
def sample_database(test_session):
    """Populate test database with sample data."""
    # Create stations
    station1 = Station(station_id="USC00110072")
    station2 = Station(station_id="USC00110073")
    test_session.add(station1)
    test_session.add(station2)

    # Create weather records
    records = [
        WeatherRecord(
            station_id="USC00110072",
            measurement_date=date(1985, 1, 1),
            max_temp_tenths=100,
            min_temp_tenths=50,
            precipitation_tenths=25,
            max_temp_celsius=10.0,
            min_temp_celsius=5.0,
            precipitation_mm=2.5,
            is_valid=True,
            source_file="USC00110072.txt",
        ),
        WeatherRecord(
            station_id="USC00110072",
            measurement_date=date(1985, 1, 2),
            max_temp_tenths=None,
            min_temp_tenths=50,
            precipitation_tenths=25,
            max_temp_celsius=None,
            min_temp_celsius=5.0,
            precipitation_mm=2.5,
            is_valid=False,
            source_file="USC00110072.txt",
        ),
        WeatherRecord(
            station_id="USC00110073",
            measurement_date=date(1985, 1, 1),
            max_temp_tenths=150,
            min_temp_tenths=80,
            precipitation_tenths=30,
            max_temp_celsius=15.0,
            min_temp_celsius=8.0,
            precipitation_mm=3.0,
            is_valid=True,
            source_file="USC00110073.txt",
        ),
    ]
    for record in records:
        test_session.add(record)

    # Create yearly statistics
    stats = [
        YearlyStatistic(
            station_id="USC00110072",
            year=1985,
            avg_max_temp_celsius=10.0,
            avg_min_temp_celsius=5.0,
            total_precipitation_mm=2.5,
            record_count=1,
        ),
        YearlyStatistic(
            station_id="USC00110073",
            year=1985,
            avg_max_temp_celsius=15.0,
            avg_min_temp_celsius=8.0,
            total_precipitation_mm=3.0,
            record_count=1,
        ),
    ]
    for stat in stats:
        test_session.add(stat)

    test_session.commit()
    return test_session


class TestWeatherEndpoints:
    """Tests for /api/weather endpoints."""

    def test_get_all_weather_records(self, client, sample_database):
        """Test GET /api/weather returns all records."""
        response = client.get("/api/weather")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert len(data["items"]) == 3
        assert data["limit"] == 100
        assert data["offset"] == 0

    def test_get_weather_with_pagination(self, client, sample_database):
        """Test pagination works correctly."""
        response = client.get("/api/weather?limit=2&offset=0")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert len(data["items"]) == 2
        assert data["total_pages"] == 2

    def test_get_weather_filter_by_station(self, client, sample_database):
        """Test filtering by station_id."""
        response = client.get("/api/weather?station_id=USC00110072")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert all(item["station_id"] == "USC00110072" for item in data["items"])

    def test_get_weather_filter_by_date(self, client, sample_database):
        """Test filtering by date range."""
        response = client.get("/api/weather?date_from=1985-01-01&date_to=1985-01-01")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert all(item["measurement_date"] == "1985-01-01" for item in data["items"])

    def test_get_weather_exclude_missing(self, client, sample_database):
        """Test excluding records with missing values."""
        # Without filter (should include missing)
        response1 = client.get("/api/weather?station_id=USC00110072")
        data1 = response1.json()

        # With filter (should exclude missing)
        response2 = client.get("/api/weather?station_id=USC00110072&include_missing=false")
        data2 = response2.json()

        assert data1["total"] == 2
        assert data2["total"] == 1
        assert all(item["is_valid"] for item in data2["items"])

    def test_get_station_weather(self, client, sample_database):
        """Test GET /api/weather/{station_id}."""
        response = client.get("/api/weather/USC00110072")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert all(item["station_id"] == "USC00110072" for item in data["items"])

    def test_get_station_weather_not_found(self, client, sample_database):
        """Test GET /api/weather/{station_id} with invalid station."""
        response = client.get("/api/weather/INVALID_STATION")

        assert response.status_code == 404


class TestStatsEndpoints:
    """Tests for /api/weather/stats endpoints."""

    def test_get_all_statistics(self, client, sample_database):
        """Test GET /api/weather/stats returns all statistics."""
        response = client.get("/api/weather/stats")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2

    def test_get_stats_filter_by_station(self, client, sample_database):
        """Test filtering statistics by station_id."""
        response = client.get("/api/weather/stats?station_id=USC00110072")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["station_id"] == "USC00110072"

    def test_get_stats_filter_by_year(self, client, sample_database):
        """Test filtering statistics by year."""
        response = client.get("/api/weather/stats?year_from=1985&year_to=1985")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert all(item["year"] == 1985 for item in data["items"])

    def test_get_station_statistics(self, client, sample_database):
        """Test GET /api/weather/stats/{station_id}."""
        response = client.get("/api/weather/stats/USC00110072")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["station_id"] == "USC00110072"


class TestStationEndpoints:
    """Tests for /api/stations endpoints."""

    def test_get_all_stations(self, client, sample_database):
        """Test GET /api/stations returns all stations."""
        response = client.get("/api/stations")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2

    def test_get_station(self, client, sample_database):
        """Test GET /api/stations/{station_id}."""
        response = client.get("/api/stations/USC00110072")

        assert response.status_code == 200
        data = response.json()
        assert data["station_id"] == "USC00110072"

    def test_get_station_not_found(self, client, sample_database):
        """Test GET /api/stations/{station_id} with invalid station."""
        response = client.get("/api/stations/INVALID_STATION")

        assert response.status_code == 404


class TestHealthEndpoints:
    """Tests for health check endpoints."""

    def test_health_check(self, client):
        """Test GET / health check."""
        response = client.get("/")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"

    def test_api_info(self, client):
        """Test GET /api info endpoint."""
        response = client.get("/api")

        assert response.status_code == 200
        data = response.json()
        assert "title" in data
        assert "endpoints" in data


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
