from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Integer, Numeric, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class SimulationResult(Base):
    __tablename__ = "simulation_results"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    simulation_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("simulation_runs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    total_energy_kwh: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    total_co2_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    baseline_energy_kwh: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    energy_saving_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    co2_saving_kg: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    avg_prb_utilization_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    sla_violations: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    generated_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
