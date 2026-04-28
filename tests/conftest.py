"""Pytest configuration and fixtures."""

import os
import tempfile
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.database.models import Base


@pytest.fixture(scope="session")
def test_db_url():
    """Create a test database URL."""
    # Use SQLite for testing to avoid needing a PostgreSQL server
    db_path = Path(tempfile.gettempdir()) / "test_weather.db"
    db_path.unlink(missing_ok=True)  # Remove if exists
    return f"sqlite:///{db_path}"


@pytest.fixture(scope="session")
def test_engine(test_db_url):
    """Create test database engine."""
    engine = create_engine(test_db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def test_session(test_engine):
    """Create test database session."""
    connection = test_engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection)()

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def sample_data_dir():
    """Create a temporary directory with sample weather data files."""
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)

        # Create sample data file
        sample_file = temp_path / "USC00110072.txt"
        sample_data = """\
19850101\t-22\t-128\t94
19850102\t-122\t-217\t0
19850103\t-106\t-244\t0
19850104\t-56\t-189\t0
19850105\t11\t-78\t0
19850106\t28\t-50\t0
19850107\t22\t-11\t0
19850108\t-6\t-106\t0
19850109\t-22\t-100\t0
19850110\t-39\t-106\t15
"""
        sample_file.write_text(sample_data)

        yield temp_path


@pytest.fixture
def sample_data_invalid_dir():
    """Create a temporary directory with invalid weather data."""
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)

        # Create invalid data file
        invalid_file = temp_path / "USC00110073.txt"
        invalid_data = """\
19850101\t-22\t-128\t94
INVALID_LINE\t-122\t-217\t0
19850103\tinvalid\t-244\t0
"""
        invalid_file.write_text(invalid_data)

        yield temp_path
