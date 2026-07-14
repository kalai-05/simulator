from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import TIMESTAMP, MetaData, Uuid
from sqlalchemy.orm import DeclarativeBase

# Consistent, predictable constraint/index names — matters once migrations
# are introduced, since auto-generated default names differ across SQLAlchemy
# versions and cause spurious diffs.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Declarative base for all ORM models.

    Schema DDL lives in database/init/schema.sql (the source of truth,
    executed by the Postgres container on startup) — these models describe
    the same tables for querying, they never call create_all() against them.
    """

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map = {
        datetime: TIMESTAMP(timezone=True),
        uuid.UUID: Uuid(as_uuid=True, native_uuid=True),
    }
