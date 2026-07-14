from __future__ import annotations

import csv
import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from app.simulation.carbon_emission_calculator import CarbonEmissionReport, MultiCountryCarbonReport
from app.simulation.simulation_loop import SimulationResults


def _coerce(value: Any) -> Any:
    """Enum members export their string `.value` (matching the DB enum
    labels) and datetimes export ISO-8601 — everything else passes through
    unchanged (csv.DictWriter stringifies scalars itself)."""
    if hasattr(value, "value"):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _coerce_deep(value: Any) -> Any:
    """Recursive version of _coerce for nested report dataclasses (dicts of
    dicts/lists from dataclasses.asdict), needed for json.dump — unlike
    csv.DictWriter's per-row dict, these can nest arbitrarily."""
    if isinstance(value, dict):
        return {key: _coerce_deep(v) for key, v in value.items()}
    if isinstance(value, list):
        return [_coerce_deep(v) for v in value]
    return _coerce(value)


class ResultsExporter:
    """Serialises a SimulationResults bundle to CSV — one file per record
    type, column names matching the backend's DB schema / bulk-ingest DTOs
    (app/schemas/*.py) — plus a JSON summary of headline KPIs. Output can be
    posted straight to the FastAPI ingest endpoints
    (POST /simulations/{id}/traffic-logs, .../energy-logs, .../carbon-logs,
    .../ai-decisions) without reshaping.
    """

    def __init__(self, output_dir: str | Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export_csv(self, results: SimulationResults) -> None:
        self._write_csv("traffic_logs.csv", results.traffic)
        self._write_csv("energy_logs.csv", results.energy)
        self._write_csv("carbon_logs.csv", results.carbon)
        self._write_csv("ai_decisions.csv", results.ai_decisions)

    def export_summary_json(
        self, results: SimulationResults, extra: dict[str, Any] | None = None
    ) -> None:
        summary = {
            "total_energy_kwh": round(results.total_energy_kwh, 4),
            "total_co2_kg": round(results.total_co2_kg, 4),
            "avg_prb_utilization_pct": round(results.avg_prb_utilization_pct, 2),
            "traffic_row_count": len(results.traffic),
            "ai_decision_row_count": len(results.ai_decisions),
            **(extra or {}),
        }
        with open(self.output_dir / "summary.json", "w") as f:
            json.dump(summary, f, indent=2, default=str)

    def export_multi_country_report(
        self, report: MultiCountryCarbonReport, filename: str = "carbon_report_multi_country"
    ) -> None:
        """Writes the country comparison as both JSON (full report,
        including metadata) and CSV (just the ranked rows, for spreadsheet
        use)."""
        with open(self.output_dir / f"{filename}.json", "w") as f:
            json.dump(_coerce_deep(asdict(report)), f, indent=2)

        with open(self.output_dir / f"{filename}.csv", "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["rank", "country", "display_name", "emission_factor_gco2_per_kwh", "total_co2_kg"])
            for row in report.rows:
                writer.writerow(
                    [row.rank, row.country.value, row.display_name, row.emission_factor_gco2_per_kwh, row.total_co2_kg]
                )

    def export_emission_report(
        self, report: CarbonEmissionReport, filename: str = "carbon_report"
    ) -> None:
        with open(self.output_dir / f"{filename}.json", "w") as f:
            json.dump(_coerce_deep(asdict(report)), f, indent=2)

    def _write_csv(self, filename: str, records: list[Any]) -> None:
        if not records:
            return
        rows = [asdict(record) for record in records]
        fieldnames = list(rows[0].keys())
        with open(self.output_dir / filename, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow({key: _coerce(value) for key, value in row.items()})
