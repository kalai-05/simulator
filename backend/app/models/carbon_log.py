from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, ForeignKey, Integer, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class CarbonLog(Base):
    __tablename__ = "carbon_logs"
    __table_args__ = (
        UniqueConstraint(
            "simulation_run_id", "base_station_id", "time_step", name="uq_carbon_step"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    simulation_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("simulation_runs.id", ondelete="CASCADE"), nullable=False
    )
    base_station_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("base_stations.id", ondelete="RESTRICT"), nullable=False
    )
    energy_log_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("energy_logs.id", ondelete="SET NULL")
    )
    time_step: Mapped[int] = mapped_column(Integer, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(nullable=False)
    grid_carbon_intensity_gco2_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    co2_emitted_grams: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
