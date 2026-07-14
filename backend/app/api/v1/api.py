from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.routers import ai_decisions, auth, base_stations, simulations, telemetry, users

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(base_stations.router)
api_router.include_router(simulations.router)
api_router.include_router(telemetry.router)
api_router.include_router(ai_decisions.router)
