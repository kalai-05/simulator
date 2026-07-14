from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Integer, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base


class TrafficLog(Base):
    __tablename__ = "traffic_logs"
    __table_args__ = (
        UniqueConstraint(
            "simulation_run_id", "base_station_id", "time_step", name="uq_traffic_step"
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
    active_users: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    prb_utilization_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    throughput_mbps: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
