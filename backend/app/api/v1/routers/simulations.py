from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends, Query, status

from app.api.v1.deps import get_current_user, get_simulation_service, require_roles
from app.models.enums import SimulationStatus, UserRole
from app.models.simulation_result import SimulationResult
from app.models.simulation_run import SimulationRun
from app.models.user import User
from app.schemas.bulk import BulkImportResult
from app.schemas.common import PaginatedResponse
from app.schemas.simulation_result import SimulationResultRead, SimulationResultUpsert
from app.schemas.simulation_run import SimulationRunCreate, SimulationRunRead
from app.services.simulation_service import SimulationService

router = APIRouter(prefix="/simulations", tags=["Simulations"])


@router.get("", response_model=PaginatedResponse[SimulationRunRead])
async def list_simulations(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status_filter: SimulationStatus | None = Query(None, alias="status"),
    _: User = Depends(get_current_user),
    service: SimulationService = Depends(get_simulation_service),
) -> PaginatedResponse[SimulationRunRead]:
    runs, total = await service.list_runs(offset=offset, limit=limit, status=status_filter)
    return PaginatedResponse[SimulationRunRead](
        items=runs, total=total, offset=offset, limit=limit
    )


@router.post(
    "",
    response_model=SimulationRunRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.RESEARCHER))],
)
async def create_simulation(
    payload: SimulationRunCreate,
    current_user: User = Depends(get_current_user),
    service: SimulationService = Depends(get_simulation_service),
) -> SimulationRun:
    return await service.create(payload, created_by=current_user.id)


@router.post(
    "/bulk",
    response_model=BulkImportResult,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.RESEARCHER))],
)
async def bulk_import_simulations(
    rows: list[dict[str, Any]] = Body(
        ..., description="Array of simulation-run definitions to validate and insert."
    ),
    current_user: User = Depends(get_current_user),
    service: SimulationService = Depends(get_simulation_service),
) -> BulkImportResult:
    """Import many simulation-run definitions at once, with partial success."""
    return await service.bulk_create(rows, created_by=current_user.id)


@router.get("/{run_id}", response_model=SimulationRunRead)
async def get_simulation(
    run_id: uuid.UUID,
    _: User = Depends(get_current_user),
    service: SimulationService = Depends(get_simulation_service),
) -> SimulationRun:
    return await service.get(run_id)


@router.post(
    "/{run_id}/start",
    response_model=SimulationRunRead,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.RESEARCHER))],
)
async def start_simulation(
    run_id: uuid.UUID, service: SimulationService = Depends(get_simulation_service)
) -> SimulationRun:
    return await service.start(run_id)


@router.post(
    "/{run_id}/stop",
    response_model=SimulationRunRead,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.RESEARCHER))],
)
async def stop_simulation(
    run_id: uuid.UUID, service: SimulationService = Depends(get_simulation_service)
) -> SimulationRun:
    return await service.stop(run_id)


@router.delete(
    "/{run_id}",
    response_model=None,
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
async def delete_simulation(
    run_id: uuid.UUID, service: SimulationService = Depends(get_simulation_service)
) -> None:
    await service.delete(run_id)


@router.get("/{run_id}/results", response_model=SimulationResultRead)
async def get_simulation_results(
    run_id: uuid.UUID,
    _: User = Depends(get_current_user),
    service: SimulationService = Depends(get_simulation_service),
) -> SimulationResult:
    return await service.get_results(run_id)


@router.put(
    "/{run_id}/results",
    response_model=SimulationResultRead,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.RESEARCHER))],
)
async def upsert_simulation_results(
    run_id: uuid.UUID,
    payload: SimulationResultUpsert,
    service: SimulationService = Depends(get_simulation_service),
) -> SimulationResult:
    """Aggregate KPI upsert. In production this is called by the Simulation
    Engine when a run completes; exposed here so the contract is fully
    exercisable ahead of that engine being wired in."""
    return await service.upsert_results(run_id, payload)
