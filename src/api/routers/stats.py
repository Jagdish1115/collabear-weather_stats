"""Statistics data router."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from src.database.connection import get_db
from src.database.models import YearlyStatistic
from src.models.schemas.weather import YearlyStatisticSchema, PaginatedResponse

router = APIRouter()


@router.get("", response_model=PaginatedResponse)
async def get_statistics(
    station_id: Optional[str] = Query(None, description="Filter by NOAA station ID"),
    year_from: Optional[int] = Query(None, ge=1985, le=2014, description="Start year"),
    year_to: Optional[int] = Query(None, ge=1985, le=2014, description="End year"),
    limit: int = Query(100, ge=1, le=1000, description="Number of records to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    db: Session = Depends(get_db),
):
    """Get yearly weather statistics with filtering and pagination.

    Query Parameters:
        - station_id: Filter by NOAA station ID (optional)
        - year_from: Start year filter (1985-2014, optional)
        - year_to: End year filter (1985-2014, optional)
        - limit: Number of records to return (default: 100, max: 1000)
        - offset: Pagination offset (default: 0)

    Returns:
        Paginated list of yearly statistics (avg temps, total precipitation)
    """
    try:
        # Build query
        query = db.query(YearlyStatistic)

        # Apply filters
        if station_id:
            query = query.filter(YearlyStatistic.station_id == station_id)

        if year_from:
            query = query.filter(YearlyStatistic.year >= year_from)

        if year_to:
            query = query.filter(YearlyStatistic.year <= year_to)

        # Get total count
        total = query.count()

        # Apply pagination and sorting
        statistics = query.order_by(YearlyStatistic.year.desc(), YearlyStatistic.station_id).limit(limit).offset(offset).all()

        # Convert to schemas
        items = [YearlyStatisticSchema.model_validate(stat) for stat in statistics]

        return PaginatedResponse.create(items=items, total=total, limit=limit, offset=offset)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
