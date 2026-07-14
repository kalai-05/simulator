from __future__ import annotations

from pydantic import BaseModel


class BulkRowError(BaseModel):
    """One rejected row from a bulk import, tied back to its position in the
    submitted list so the client can point the user at the offending row."""

    row: int  # 1-based index within the submitted array
    message: str


class BulkImportResult(BaseModel):
    """Outcome of a partial-success bulk import: valid rows are committed even
    when others fail, and every failure is reported with its reason. `created`
    and `failed` always sum to `total`."""

    total: int
    created: int
    failed: int
    errors: list[BulkRowError]
