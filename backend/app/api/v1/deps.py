from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.security import TokenType, decode_token
from app.db.session import get_db
from app.models.ai_decision import AIDecision
from app.models.carbon_log import CarbonLog
from app.models.energy_log import EnergyLog
from app.models.enums import UserRole
from app.models.traffic_log import TrafficLog
from app.models.user import User
from app.repositories.aggregation_repository import AggregationRepository
from app.repositories.base_station_repository import BaseStationRepository
from app.repositories.simulation_result_repository import SimulationResultRepository
from app.repositories.simulation_run_repository import SimulationRunRepository
from app.repositories.telemetry_repository import TelemetryRepository
from app.repositories.user_repository import UserRepository
from app.services.aggregation_service import AggregationService
from app.services.auth_service import AuthService
from app.services.base_station_service import BaseStationService
from app.services.simulation_service import SimulationService
from app.services.telemetry_service import TelemetryService
from app.services.user_service import UserService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/login")


# --- Repositories -----------------------------------------------------------


def get_user_repository(db: AsyncSession = Depends(get_db)) -> UserRepository:
    return UserRepository(db)


def get_base_station_repository(db: AsyncSession = Depends(get_db)) -> BaseStationRepository:
    return BaseStationRepository(db)


def get_simulation_run_repository(db: AsyncSession = Depends(get_db)) -> SimulationRunRepository:
    return SimulationRunRepository(db)


def get_aggregation_repository(db: AsyncSession = Depends(get_db)) -> AggregationRepository:
    return AggregationRepository(db)


def get_simulation_result_repository(
    db: AsyncSession = Depends(get_db),
) -> SimulationResultRepository:
    return SimulationResultRepository(db)


def get_traffic_log_repository(
    db: AsyncSession = Depends(get_db),
) -> TelemetryRepository[TrafficLog]:
    return TelemetryRepository(db, TrafficLog)


def get_energy_log_repository(
    db: AsyncSession = Depends(get_db),
) -> TelemetryRepository[EnergyLog]:
    return TelemetryRepository(db, EnergyLog)


def get_carbon_log_repository(
    db: AsyncSession = Depends(get_db),
) -> TelemetryRepository[CarbonLog]:
    return TelemetryRepository(db, CarbonLog)


def get_ai_decision_repository(
    db: AsyncSession = Depends(get_db),
) -> TelemetryRepository[AIDecision]:
    return TelemetryRepository(db, AIDecision)


# --- Services -----------------------------------------------------------------


def get_auth_service(user_repo: UserRepository = Depends(get_user_repository)) -> AuthService:
    return AuthService(user_repo)


def get_user_service(user_repo: UserRepository = Depends(get_user_repository)) -> UserService:
    return UserService(user_repo)


def get_base_station_service(
    repo: BaseStationRepository = Depends(get_base_station_repository),
) -> BaseStationService:
    return BaseStationService(repo)


def get_simulation_service(
    run_repo: SimulationRunRepository = Depends(get_simulation_run_repository),
    result_repo: SimulationResultRepository = Depends(get_simulation_result_repository),
) -> SimulationService:
    return SimulationService(run_repo, result_repo)


def get_aggregation_service(
    agg_repo: AggregationRepository = Depends(get_aggregation_repository),
    run_repo: SimulationRunRepository = Depends(get_simulation_run_repository),
) -> AggregationService:
    return AggregationService(agg_repo, run_repo)


def get_traffic_log_service(
    repo: TelemetryRepository[TrafficLog] = Depends(get_traffic_log_repository),
    run_repo: SimulationRunRepository = Depends(get_simulation_run_repository),
    bs_repo: BaseStationRepository = Depends(get_base_station_repository),
) -> TelemetryService[TrafficLog]:
    return TelemetryService(repo, run_repo, bs_repo)


def get_energy_log_service(
    repo: TelemetryRepository[EnergyLog] = Depends(get_energy_log_repository),
    run_repo: SimulationRunRepository = Depends(get_simulation_run_repository),
    bs_repo: BaseStationRepository = Depends(get_base_station_repository),
) -> TelemetryService[EnergyLog]:
    return TelemetryService(repo, run_repo, bs_repo)


def get_carbon_log_service(
    repo: TelemetryRepository[CarbonLog] = Depends(get_carbon_log_repository),
    run_repo: SimulationRunRepository = Depends(get_simulation_run_repository),
    bs_repo: BaseStationRepository = Depends(get_base_station_repository),
) -> TelemetryService[CarbonLog]:
    return TelemetryService(repo, run_repo, bs_repo)


def get_ai_decision_service(
    repo: TelemetryRepository[AIDecision] = Depends(get_ai_decision_repository),
    run_repo: SimulationRunRepository = Depends(get_simulation_run_repository),
    bs_repo: BaseStationRepository = Depends(get_base_station_repository),
) -> TelemetryService[AIDecision]:
    return TelemetryService(repo, run_repo, bs_repo)


# --- Auth / RBAC --------------------------------------------------------------


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    user_repo: UserRepository = Depends(get_user_repository),
) -> User:
    payload = decode_token(token, TokenType.ACCESS)
    user = await user_repo.get(uuid.UUID(payload.sub))
    if user is None or user.deleted_at is not None:
        raise UnauthorizedException("Could not validate credentials")
    if not user.is_active:
        raise UnauthorizedException("This account has been deactivated")
    return user


def require_roles(*allowed_roles: UserRole) -> Callable:
    """Dependency factory enforcing role-based access control on a route."""

    async def _guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            allowed = ", ".join(role.value for role in allowed_roles)
            raise ForbiddenException(f"This action requires one of the following roles: {allowed}")
        return current_user

    return _guard
