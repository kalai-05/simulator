from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base
from app.models.enums import AIAction


class AIDecision(Base):
    __tablename__ = "ai_decisions"
    __table_args__ = (
        UniqueConstraint(
            "simulation_run_id", "base_station_id", "time_step", name="uq_ai_decision_step"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    simulation_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("simulation_runs.id", ondelete="CASCADE"), nullable=False
    )
    base_station_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("base_stations.id", ondelete="RESTRICT"), nullable=False
    )
    time_step: Mapped[int] = mapped_column(Integer, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_version: Mapped[str] = mapped_column(String(50), nullable=False)
    recommended_action: Mapped[AIAction] = mapped_column(
        Enum(
            AIAction,
            name="ai_action",
            create_type=False,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
    )
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    predicted_load_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    expected_energy_saving_kwh: Mapped[Decimal | None] = mapped_column(Numeric(10, 4))
    applied: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
