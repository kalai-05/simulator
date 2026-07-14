from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Enum, ForeignKey, Integer, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base
from app.models.enums import PowerState


class EnergyLog(Base):
    __tablename__ = "energy_logs"
    __table_args__ = (
        UniqueConstraint(
            "simulation_run_id", "base_station_id", "time_step", name="uq_energy_step"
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
    power_watts: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    energy_kwh: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    power_state: Mapped[PowerState] = mapped_column(
        Enum(
            PowerState,
            name="power_state",
            create_type=False,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
