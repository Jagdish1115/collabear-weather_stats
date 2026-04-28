"""Weather data router."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from src.database.connection import get_db
from src.database.models import WeatherRecord
from src.models.schemas.weather import WeatherRecordSchema, PaginatedResponse

router = APIRouter()


@router.get("", response_model=PaginatedResponse)
async def get_weather_records(
    station_id: Optional[str] = Query(None, description="Filter by NOAA station ID"),
    date_from: Optional[date] = Query(None, description="Start date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="End date (YYYY-MM-DD)"),
    include_missing: bool = Query(False, description="Include records with missing values"),
    limit: int = Query(100, ge=1, le=1000, description="Number of records to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    db: Session = Depends(get_db),
):
    """Get weather records with filtering and pagination.

    Query Parameters:
        - station_id: Filter by NOAA station ID (optional)
        - date_from: Start date filter in YYYY-MM-DD format (optional)
        - date_to: End date filter in YYYY-MM-DD format (optional)
        - include_missing: Include records with missing values (default: false)
        - limit: Number of records to return (default: 100, max: 1000)
        - offset: Pagination offset (default: 0)

    Returns:
        Paginated list of weather records
    """
    try:
        # Build query
        query = db.query(WeatherRecord)

        # Apply filters
        if station_id:
            query = query.filter(WeatherRecord.station_id == station_id)

        if date_from:
            query = query.filter(WeatherRecord.measurement_date >= date_from)

        if date_to:
            query = query.filter(WeatherRecord.measurement_date <= date_to)

        if not include_missing:
            query = query.filter(WeatherRecord.is_valid == True)

        # Get total count
        total = query.count()

        # Apply pagination
        records = query.order_by(WeatherRecord.measurement_date.desc()).limit(limit).offset(offset).all()

        # Convert to schemas
        items = [WeatherRecordSchema.model_validate(record) for record in records]

        return PaginatedResponse.create(items=items, total=total, limit=limit, offset=offset)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
