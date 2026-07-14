from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from pydantic import ValidationError
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException
from app.db.base import Base
from app.schemas.bulk import BulkImportResult, BulkRowError

# A hard ceiling so a single request can't try to insert an unbounded number
# of rows. The frontend paginates larger files into batches under this.
MAX_BULK_ROWS = 5000


def _format_validation_error(exc: ValidationError) -> str:
    """Turn Pydantic's structured errors into one short human-readable line,
    e.g. "latitude: Input should be less than or equal to 90; min_tx_power_w:
    ...". Only the first few are kept so the message stays scannable."""
    parts: list[str] = []
    for err in exc.errors()[:4]:
        loc = ".".join(str(p) for p in err.get("loc", ())) or "(row)"
        parts.append(f"{loc}: {err.get('msg', 'invalid')}")
    if len(exc.errors()) > 4:
        parts.append(f"(+{len(exc.errors()) - 4} more)")
    return "; ".join(parts)


# PostgreSQL SQLSTATE codes for the integrity-class errors a bulk import can
# hit — these are standardized and exposed on the wrapped asyncpg exception as
# `.sqlstate`, which is far more reliable than pattern-matching the message.
_SQLSTATE_MESSAGES = {
    "23505": "duplicate row — a record with the same key already exists",
    "23503": "references a record that does not exist (check base_station_id / run)",
    "23514": "a value is outside the allowed range",
    "23502": "a required value is missing",
}


def _describe_integrity_error(exc: IntegrityError) -> str:
    """Map a DB constraint violation to a message a user can act on, without
    leaking raw SQL. Keys off the standardized PostgreSQL SQLSTATE code carried
    on the wrapped driver exception."""
    sqlstate = getattr(exc.orig, "sqlstate", None) or getattr(
        getattr(exc.orig, "__cause__", None), "sqlstate", None
    )
    return _SQLSTATE_MESSAGES.get(sqlstate, "database constraint violation")


async def bulk_insert(
    session: AsyncSession,
    model: type[Base],
    rows: Sequence[Any],
    *,
    to_values: Callable[[Any], dict[str, Any]],
) -> BulkImportResult:
    """Insert `rows` one at a time with partial-success semantics.

    Each row is first turned into column values by `to_values` (which is
    expected to validate and raise ``ValidationError``/``ValueError`` on bad
    input), then inserted inside its own SAVEPOINT so that a per-row database
    failure (unique/FK/check violation) rolls back only that row and leaves the
    rest of the batch — and the surrounding transaction — intact. The request's
    outer transaction commits the survivors when the handler returns.
    """
    if len(rows) > MAX_BULK_ROWS:
        raise BadRequestException(
            f"Too many rows in one request ({len(rows)}); the maximum is {MAX_BULK_ROWS}."
        )

    errors: list[BulkRowError] = []
    created = 0

    for index, raw in enumerate(rows, start=1):
        try:
            values = to_values(raw)
        except ValidationError as exc:
            errors.append(BulkRowError(row=index, message=_format_validation_error(exc)))
            continue
        except (ValueError, TypeError) as exc:
            errors.append(BulkRowError(row=index, message=str(exc)))
            continue

        try:
            async with session.begin_nested():
                session.add(model(**values))
                await session.flush()
            created += 1
        except IntegrityError as exc:
            errors.append(BulkRowError(row=index, message=_describe_integrity_error(exc)))
        except DBAPIError:
            errors.append(BulkRowError(row=index, message="database error while inserting row"))

    return BulkImportResult(
        total=len(rows), created=created, failed=len(errors), errors=errors
    )
