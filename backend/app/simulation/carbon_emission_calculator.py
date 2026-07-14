from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone

from app.simulation.emission_factors import (
    COUNTRY_EMISSION_PROFILES,
    Country,
    CountryEmissionProfile,
    DiurnalCarbonVariation,
)
from app.simulation.records import CarbonRecord, EnergyRecord


@dataclass(frozen=True)
class CountryEmissionReportRow:
    country: Country
    display_name: str
    emission_factor_gco2_per_kwh: float
    total_co2_kg: float
    rank: int  # 1 = lowest emissions for the same energy consumption


@dataclass(frozen=True)
class MultiCountryCarbonReport:
    """'If this same energy consumption happened in country X instead' —
    ranks every supported country by the CO2 a fixed amount of energy would
    produce on that country's grid. A genuinely useful sibling to the
    single-station simulation: since Carbon = Energy x Emission Factor,
    re-scoring a known energy total against 14 different factors costs
    nothing beyond 14 multiplications — no re-simulation required.
    """

    total_energy_kwh: float
    rows: list[CountryEmissionReportRow]
    lowest_emission_country: Country
    highest_emission_country: Country
    emission_ratio_highest_to_lowest: float
    generated_at: datetime


@dataclass(frozen=True)
class CarbonEmissionReport:
    """Emissions report for a specific country over a collected set of
    EnergyRecords (e.g. one simulation run)."""

    country: Country
    display_name: str
    total_energy_kwh: float
    total_co2_kg: float
    avg_emission_factor_gco2_per_kwh: float
    min_emission_factor_gco2_per_kwh: float
    max_emission_factor_gco2_per_kwh: float
    record_count: int
    generated_at: datetime


class CarbonEmissionCalculator:
    """Converts energy consumption into CO2 emissions for a specific
    country's grid.

    Core formula:

        Carbon = Energy Used x Emission Factor
        CO2 [g] = Energy [kWh] x Emission Factor [gCO2/kWh]

    The emission factor is looked up from COUNTRY_EMISSION_PROFILES for the
    country this calculator is bound to, optionally scaled by a
    DiurnalCarbonVariation multiplier reflecting the typical daily swing in
    grid carbon intensity (solar lowering it around midday). See
    emission_factors.py for the data-provenance disclaimer on the country
    figures themselves.
    """

    def __init__(
        self,
        country: Country,
        diurnal_variation: DiurnalCarbonVariation | None = None,
    ):
        self.country = country
        self.profile: CountryEmissionProfile = COUNTRY_EMISSION_PROFILES[country]
        self.diurnal_variation = diurnal_variation or DiurnalCarbonVariation()

    def emission_factor_gco2_per_kwh(self, hour_of_day: float | None = None) -> float:
        """The effective emission factor: this country's grid-average
        factor, optionally adjusted by the time-of-day multiplier."""
        base = self.profile.grid_emission_factor_gco2_per_kwh
        if hour_of_day is None:
            return base
        return base * self.diurnal_variation.multiplier(hour_of_day)

    def calculate_emissions(
        self, energy_kwh: float, hour_of_day: float | None = None
    ) -> tuple[float, float]:
        """Carbon = Energy Used x Emission Factor.

        Returns (co2_emitted_grams, emission_factor_used_gco2_per_kwh).
        """
        factor = self.emission_factor_gco2_per_kwh(hour_of_day)
        return energy_kwh * factor, factor

    def calculate_emissions_kg(self, energy_kwh: float, hour_of_day: float | None = None) -> float:
        co2_grams, _ = self.calculate_emissions(energy_kwh, hour_of_day)
        return co2_grams / 1000.0

    # --- Reports ---------------------------------------------------------

    @staticmethod
    def total_co2_kg(carbon_records: Iterable[CarbonRecord]) -> float:
        """Sums already-computed co2_emitted_grams across records, in kg."""
        return sum(record.co2_emitted_grams for record in carbon_records) / 1000.0

    def generate_emission_report(
        self, energy_records: Iterable[EnergyRecord]
    ) -> CarbonEmissionReport:
        """Applies this calculator's country/diurnal model to a collected
        set of EnergyRecords, producing one summary report."""
        records = list(energy_records)
        total_energy = sum(r.energy_kwh for r in records)

        factors_used: list[float] = []
        total_co2_grams = 0.0
        for record in records:
            hour_of_day = record.recorded_at.hour + record.recorded_at.minute / 60.0
            co2_grams, factor = self.calculate_emissions(record.energy_kwh, hour_of_day)
            total_co2_grams += co2_grams
            factors_used.append(factor)

        return CarbonEmissionReport(
            country=self.country,
            display_name=self.profile.display_name,
            total_energy_kwh=round(total_energy, 4),
            total_co2_kg=round(total_co2_grams / 1000.0, 4),
            avg_emission_factor_gco2_per_kwh=round(
                sum(factors_used) / len(factors_used) if factors_used else 0.0, 2
            ),
            min_emission_factor_gco2_per_kwh=round(min(factors_used), 2) if factors_used else 0.0,
            max_emission_factor_gco2_per_kwh=round(max(factors_used), 2) if factors_used else 0.0,
            record_count=len(records),
            generated_at=datetime.now(timezone.utc),
        )

    @staticmethod
    def generate_multi_country_report(
        total_energy_kwh: float, countries: list[Country] | None = None
    ) -> MultiCountryCarbonReport:
        """Ranks every requested country (default: all supported countries)
        by the CO2 the same total_energy_kwh would produce on that
        country's grid — a straightforward application of Carbon = Energy x
        Emission Factor once per country, requiring no re-simulation.
        """
        countries = countries or list(Country)

        scored: list[tuple[Country, CountryEmissionProfile, float]] = []
        for country in countries:
            profile = COUNTRY_EMISSION_PROFILES[country]
            co2_kg = total_energy_kwh * profile.grid_emission_factor_gco2_per_kwh / 1000.0
            scored.append((country, profile, co2_kg))
        scored.sort(key=lambda row: row[2])

        rows = [
            CountryEmissionReportRow(
                country=country,
                display_name=profile.display_name,
                emission_factor_gco2_per_kwh=profile.grid_emission_factor_gco2_per_kwh,
                total_co2_kg=round(co2_kg, 4),
                rank=i + 1,
            )
            for i, (country, profile, co2_kg) in enumerate(scored)
        ]

        lowest, highest = rows[0], rows[-1]
        ratio = highest.total_co2_kg / lowest.total_co2_kg if lowest.total_co2_kg > 0 else float("inf")

        return MultiCountryCarbonReport(
            total_energy_kwh=round(total_energy_kwh, 4),
            rows=rows,
            lowest_emission_country=lowest.country,
            highest_emission_country=highest.country,
            emission_ratio_highest_to_lowest=round(ratio, 2),
            generated_at=datetime.now(timezone.utc),
        )
