"""CLI entry point for data ingestion and statistics calculation."""

import logging
import sys
from datetime import datetime

import click

from config import settings
from src.database.connection import engine, SessionLocal
from src.database.models import Base
from src.ingestion.ingester import Ingester
from src.statistics.calculator import StatisticsCalculator

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@click.group()
def cli():
    """Weather data ingestion and analysis CLI."""

    pass


@cli.command()
@click.option("--data-dir", default=settings.wx_data_dir, help="Directory containing weather data files")
def ingest(data_dir: str):
    """Ingest weather data from files into database."""
    try:
        logger.info("=" * 80)
        logger.info("STARTING DATA INGESTION")
        logger.info("=" * 80)

        start_time = datetime.utcnow()

        # Initialize database schema
        logger.info("Creating database schema...")
        Base.metadata.create_all(bind=engine)

        # Run ingestion
        ingester = Ingester(data_dir=data_dir)
        stats = ingester.ingest_all()

        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()

        # Print results
        logger.info("=" * 80)
        logger.info("INGESTION COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Duration: {duration:.2f} seconds")
        logger.info(f"Files processed: {stats['total_files']}")
        logger.info(f"Total records read: {stats['total_records']:,}")
        logger.info(f"Records inserted: {stats['inserted_records']:,}")
        logger.info(f"Duplicates skipped: {stats['skipped_duplicates']:,}")
        logger.info(f"Invalid records: {stats['invalid_records']:,}")

        if stats["errors"]:
            logger.warning(f"Errors encountered: {len(stats['errors'])}")
            for error in stats["errors"]:
                logger.warning(f"  - {error}")

        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Ingestion failed: {str(e)}", exc_info=True)
        sys.exit(1)


@cli.command()
def calculate_stats():
    """Calculate yearly statistics from ingested weather data."""
    try:
        logger.info("=" * 80)
        logger.info("CALCULATING YEARLY STATISTICS")
        logger.info("=" * 80)

        start_time = datetime.utcnow()

        # Run statistics calculation
        db = SessionLocal()
        try:
            calculator = StatisticsCalculator(db)
            stats = calculator.calculate_all()

            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()

            # Print results
            logger.info("=" * 80)
            logger.info("STATISTICS CALCULATION COMPLETE")
            logger.info("=" * 80)
            logger.info(f"Duration: {duration:.2f} seconds")
            logger.info(f"Statistics calculated: {stats['total_stats']:,}")
            logger.info(f"Stations processed: {stats['stations_processed']}")
            logger.info(f"Years processed: {stats['years_processed']}")

            if stats["errors"]:
                logger.warning(f"Errors encountered: {len(stats['errors'])}")
                for error in stats["errors"]:
                    logger.warning(f"  - {error}")

            logger.info("=" * 80)

        finally:
            db.close()

    except Exception as e:
        logger.error(f"Statistics calculation failed: {str(e)}", exc_info=True)
        sys.exit(1)


@cli.command()
def init_db():
    """Initialize database schema."""
    try:
        logger.info("Initializing database schema...")
        Base.metadata.create_all(bind=engine)
        logger.info("Database schema created successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    cli()
