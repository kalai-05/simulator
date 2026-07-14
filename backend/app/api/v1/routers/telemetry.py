from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends, Query, status

from app.api.v1.deps import (
    get_aggregation_service,
    get_carbon_log_service,
    get_current_user,
    get_energy_log_service,
    get_traffic_log_service,
    require_roles,
)
from app.models.carbon_log import CarbonLog
from app.models.energy_log import EnergyLog
from app.models.enums import UserRole
from app.models.traffic_log import TrafficLog
from app.models.user import User
from app.schemas.bulk import BulkImportResult
from app.schemas.carbon_log import CarbonLogCreate, CarbonLogRead
from app.schemas.common import PaginatedResponse
from app.schemas.energy_log import EnergyLogCreate, EnergyLogRead
from app.schemas.telemetry_summary import TelemetrySeries, TelemetrySummary
from app.schemas.traffic_log import TrafficLogCreate, TrafficLogRead
from app.services.aggregation_service import AggregationService
from app.services.telemetry_service import TelemetryService

router = APIRouter(prefix="/simulations/{run_id}", tags=["Telemetry"])

_write_roles = Depends(require_roles(UserRole.ADMIN, UserRole.RESEARCHER))


# --- Aggregations -------------------------------------------------------------
# Server-side rollups so dashboards fetch a few numbers instead of every row.


@router.get("/telemetry/summary", response_model=TelemetrySummary)
async def get_telemetry_summary(
    run_id: uuid.UUID,
    _: User = Depends(get_current_user),
    service: AggregationService = Depends(get_aggregation_service),
) -> TelemetrySummary:
    return await service.summary(run_id)


@router.get("/telemetry/series", response_model=TelemetrySeries)
async def get_telemetry_series(
    run_id: uuid.UUID,
    _: User = Depends(get_current_user),
    service: AggregationService = Depends(get_aggregation_service),
) -> TelemetrySeries:
    return await service.series(run_id)


# --- Traffic logs -------------------------------------------------------------


@router.post(
    "/traffic-logs",
    response_model=list[TrafficLogRead],
    status_code=status.HTTP_201_CREATED,
    dependencies=[_write_roles],
)
async def ingest_traffic_logs(
    run_id: uuid.UUID,
    entries: list[TrafficLogCreate],
    service: TelemetryService[TrafficLog] = Depends(get_traffic_log_service),
) -> list[TrafficLog]:
    return await service.ingest(run_id, [entry.model_dump() for entry in entries])


@router.post(
    "/traffic-logs/bulk",
    response_model=BulkImportResult,
    status_code=status.HTTP_200_OK,
    dependencies=[_write_roles],
)
async def bulk_import_traffic_logs(
    run_id: uuid.UUID,
    rows: list[dict[str, Any]] = Body(..., description="Array of traffic-log rows."),
    service: TelemetryService[TrafficLog] = Depends(get_traffic_log_service),
) -> BulkImportResult:
    """Partial-success import of traffic logs into a run (per-row validation)."""
    return await service.bulk_import(run_id, rows, TrafficLogCreate)


@router.get("/traffic-logs", response_model=PaginatedResponse[TrafficLogRead])
async def list_traffic_logs(
    run_id: uuid.UUID,
    base_station_id: uuid.UUID | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    _: User = Depends(get_current_user),
    service: TelemetryService[TrafficLog] = Depends(get_traffic_log_service),
) -> PaginatedResponse[TrafficLogRead]:
    items, total = await service.list_for_run(
        run_id, base_station_id=base_station_id, offset=offset, limit=limit
    )
    return PaginatedResponse[TrafficLogRead](items=items, total=total, offset=offset, limit=limit)


# --- Energy logs ----------------------------------------------------------------


@router.post(
    "/energy-logs",
    response_model=list[EnergyLogRead],
    status_code=status.HTTP_201_CREATED,
    dependencies=[_write_roles],
)
async def ingest_energy_logs(
    run_id: uuid.UUID,
    entries: list[EnergyLogCreate],
    service: TelemetryService[EnergyLog] = Depends(get_energy_log_service),
) -> list[EnergyLog]:
    return await service.ingest(run_id, [entry.model_dump() for entry in entries])


@router.post(
    "/energy-logs/bulk",
    response_model=BulkImportResult,
    status_code=status.HTTP_200_OK,
    dependencies=[_write_roles],
)
async def bulk_import_energy_logs(
    run_id: uuid.UUID,
    rows: list[dict[str, Any]] = Body(..., description="Array of energy-log rows."),
    service: TelemetryService[EnergyLog] = Depends(get_energy_log_service),
) -> BulkImportResult:
    """Partial-success import of energy logs into a run (per-row validation)."""
    return await service.bulk_import(run_id, rows, EnergyLogCreate)


@router.get("/energy-logs", response_model=PaginatedResponse[EnergyLogRead])
async def list_energy_logs(
    run_id: uuid.UUID,
    base_station_id: uuid.UUID | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    _: User = Depends(get_current_user),
    service: TelemetryService[EnergyLog] = Depends(get_energy_log_service),
) -> PaginatedResponse[EnergyLogRead]:
    items, total = await service.list_for_run(
        run_id, base_station_id=base_station_id, offset=offset, limit=limit
    )
    return PaginatedResponse[EnergyLogRead](items=items, total=total, offset=offset, limit=limit)


# --- Carbon logs ----------------------------------------------------------------


@router.post(
    "/carbon-logs",
    response_model=list[CarbonLogRead],
    status_code=status.HTTP_201_CREATED,
    dependencies=[_write_roles],
)
async def ingest_carbon_logs(
    run_id: uuid.UUID,
    entries: list[CarbonLogCreate],
    service: TelemetryService[CarbonLog] = Depends(get_carbon_log_service),
) -> list[CarbonLog]:
    return await service.ingest(run_id, [entry.model_dump() for entry in entries])


@router.post(
    "/carbon-logs/bulk",
    response_model=BulkImportResult,
    status_code=status.HTTP_200_OK,
    dependencies=[_write_roles],
)
async def bulk_import_carbon_logs(
    run_id: uuid.UUID,
    rows: list[dict[str, Any]] = Body(..., description="Array of carbon-log rows."),
    service: TelemetryService[CarbonLog] = Depends(get_carbon_log_service),
) -> BulkImportResult:
    """Partial-success import of carbon logs into a run (per-row validation)."""
    return await service.bulk_import(run_id, rows, CarbonLogCreate)


@router.get("/carbon-logs", response_model=PaginatedResponse[CarbonLogRead])
async def list_carbon_logs(
    run_id: uuid.UUID,
    base_station_id: uuid.UUID | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    _: User = Depends(get_current_user),
    service: TelemetryService[CarbonLog] = Depends(get_carbon_log_service),
) -> PaginatedResponse[CarbonLogRead]:
    items, total = await service.list_for_run(
        run_id, base_station_id=base_station_id, offset=offset, limit=limit
    )
    return PaginatedResponse[CarbonLogRead](items=items, total=total, offset=offset, limit=limit)
