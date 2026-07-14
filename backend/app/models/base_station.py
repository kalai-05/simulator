from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Enum, ForeignKey, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db.base import Base
from app.models.enums import BaseStationStatus, BaseStationTechnology, BaseStationType


def _enum_values(enum_cls):
    return [member.value for member in enum_cls]


class BaseStation(Base):
    __tablename__ = "base_stations"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    station_type: Mapped[BaseStationType] = mapped_column(
        Enum(
            BaseStationType,
            name="base_station_type",
            create_type=False,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    technology: Mapped[BaseStationTechnology] = mapped_column(
        Enum(
            BaseStationTechnology,
            name="base_station_technology",
            create_type=False,
            values_callable=_enum_values,
        ),
        nullable=False,
        server_default=BaseStationTechnology.SIX_G.value,
    )
    latitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    longitude: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    max_tx_power_w: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False)
    min_tx_power_w: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False)
    coverage_radius_m: Mapped[Decimal] = mapped_column(
        Numeric(9, 2), nullable=False, server_default="500"
    )
    status: Mapped[BaseStationStatus] = mapped_column(
        Enum(
            BaseStationStatus,
            name="base_station_status",
            create_type=False,
            values_callable=_enum_values,
        ),
        nullable=False,
        server_default=BaseStationStatus.ACTIVE.value,
    )
    region: Mapped[str | None] = mapped_column(String(100))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(nullable=True)
