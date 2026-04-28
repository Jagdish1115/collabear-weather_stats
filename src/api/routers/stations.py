"""Stations router."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Path
from sqlalchemy.orm import Session

from src.database.connection import get_db
from src.database.models import Station
from src.models.schemas.weather import StationSchema, PaginatedResponse

router = APIRouter()


@router.get("", response_model=PaginatedResponse)
async def list_stations(
    limit: int = Query(100, ge=1, le=1000, description="Number of records to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    db: Session = Depends(get_db),
):
    """Get all weather stations.

    Args:
        limit: Pagination limit (default 100, max 1000)
        offset: Pagination offset (default 0)
        db: Database session

    Returns:
        Paginated list of stations
    """
    try:
        # Get total count
        total = db.query(Station).count()

        # Get paginated stations
        stations = db.query(Station).order_by(Station.station_id).limit(limit).offset(offset).all()

        # Convert to schemas
        items = [StationSchema.model_validate(station) for station in stations]

        return PaginatedResponse.create(items=items, total=total, limit=limit, offset=offset)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@router.get("/{station_id}", response_model=StationSchema)
async def get_station(
    station_id: str = Path(..., description="NOAA station ID"),
    db: Session = Depends(get_db),
):
    """Get a specific weather station.

    Args:
        station_id: NOAA station ID
        db: Database session

    Returns:
        Station details
    """
    try:
        station = db.query(Station).filter(Station.station_id == station_id).first()

        if not station:
            raise HTTPException(status_code=404, detail=f"Station {station_id} not found")

        return StationSchema.model_validate(station)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
