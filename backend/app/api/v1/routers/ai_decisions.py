from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status

from app.api.v1.deps import get_ai_decision_service, get_current_user, require_roles
from app.models.ai_decision import AIDecision
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.ai_decision import AIDecisionCreate, AIDecisionRead
from app.schemas.common import PaginatedResponse
from app.services.telemetry_service import TelemetryService

router = APIRouter(prefix="/simulations/{run_id}/ai-decisions", tags=["AI Decisions"])


@router.post(
    "",
    response_model=list[AIDecisionRead],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(UserRole.ADMIN, UserRole.RESEARCHER))],
)
async def ingest_ai_decisions(
    run_id: uuid.UUID,
    entries: list[AIDecisionCreate],
    service: TelemetryService[AIDecision] = Depends(get_ai_decision_service),
) -> list[AIDecision]:
    """Logged by the AI Engine (app/ai/, a future phase) as it recommends a
    control action for a base station at each simulation time step."""
    return await service.ingest(run_id, [entry.model_dump() for entry in entries])


@router.get("", response_model=PaginatedResponse[AIDecisionRead])
async def list_ai_decisions(
    run_id: uuid.UUID,
    base_station_id: uuid.UUID | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    _: User = Depends(get_current_user),
    service: TelemetryService[AIDecision] = Depends(get_ai_decision_service),
) -> PaginatedResponse[AIDecisionRead]:
    items, total = await service.list_for_run(
        run_id, base_station_id=base_station_id, offset=offset, limit=limit
    )
    return PaginatedResponse[AIDecisionRead](items=items, total=total, offset=offset, limit=limit)
