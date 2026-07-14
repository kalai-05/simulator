"""Runs a Baseline (always-on) and an AI-Optimized simulation over the same
100-station network, reports the energy/CO2 savings between them, and
compares CO2 emissions for that same energy total across every supported
country's grid — using EnergyCalculationEngine and CarbonEmissionCalculator
for every figure shown.

Usage (from the backend/ directory, no third-party dependencies required):

    python3 scripts/run_demo_simulation.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.simulation import (  # noqa: E402
    CarbonEmissionCalculator,
    Country,
    EnergyCalculationEngine,
    ResultsExporter,
    SimulationConfig,
    SimulationLoop,
    SimulationResults,
    TowerStatus,
)


def _print_progress(step: int, total: int) -> None:
    if step % 24 == 0 or step == total:
        print(f"  step {step}/{total} ({step / total * 100:.0f}%)")


def run(ai_enabled: bool, output_dir: str, country: Country) -> SimulationResults:
    config = SimulationConfig()
    loop = SimulationLoop(config, ai_enabled=ai_enabled, country=country)
    label = "AI-Optimized" if ai_enabled else "Baseline"
    print(
        f"\n=== {label} run: {config.num_base_stations} base stations, "
        f"{loop.total_steps} steps ({config.horizon_hours}h @ {config.step_minutes}min), "
        f"country={country.value} ==="
    )

    start = time.perf_counter()
    results = loop.run(on_progress=_print_progress)
    elapsed = time.perf_counter() - start

    exporter = ResultsExporter(output_dir)
    exporter.export_csv(results)
    exporter.export_summary_json(
        results, extra={"ai_enabled": ai_enabled, "country": country.value, "elapsed_seconds": round(elapsed, 2)}
    )

    print(f"{label} run complete in {elapsed:.2f}s")
    print(f"  total energy : {results.total_energy_kwh:.2f} kWh")
    print(f"  total CO2    : {results.total_co2_kg:.2f} kg")
    print(f"  avg PRB util : {results.avg_prb_utilization_pct:.1f}%")
    print(f"  exported to  : {output_dir}")

    return results


def print_power_reference(config: SimulationConfig) -> None:
    """Illustrates Tower/Idle/Sleep Power for one representative macro
    station at a few load levels, showing EnergyCalculationEngine's named
    formulas evaluated on concrete numbers."""
    engine = EnergyCalculationEngine(config)
    macro_max_tx_power_w = 39.8  # ~46 dBm macro cell, see docs/SIMULATION_ENGINE.md §2

    print("\n=== Power reference (macro station, EnergyCalculationEngine) ===")
    print(f"  Idle Power (P0, zero load)      : {engine.idle_power_watts():.1f} W")
    for load_pct in (0, 25, 50, 100):
        p = engine.tower_power_watts(macro_max_tx_power_w, load_pct)
        print(f"  Tower Power  @ {load_pct:>3}% load ACTIVE_FULL      : {p:.1f} W")
    for load_pct in (0, 50, 100):
        p = engine.tower_power_watts(macro_max_tx_power_w, load_pct, low_power_mode=True)
        print(f"  Tower Power  @ {load_pct:>3}% load ACTIVE_LOW_POWER : {p:.1f} W")
    print(f"  Sleep Power  (MICRO_SLEEP)       : {engine.sleep_power_watts(TowerStatus.MICRO_SLEEP):.1f} W")
    print(f"  Sleep Power  (DEEP_SLEEP)        : {engine.sleep_power_watts(TowerStatus.DEEP_SLEEP):.1f} W")
    print(f"  OFF                              : {engine.off_power_watts():.1f} W")


def print_multi_country_report(total_energy_kwh: float) -> None:
    """Carbon = Energy Used x Emission Factor, applied once per country to
    the SAME total_energy_kwh -- no re-simulation needed, since energy
    consumption doesn't depend on which country's grid it's measured against."""
    report = CarbonEmissionCalculator.generate_multi_country_report(total_energy_kwh)

    print("\n=== Multi-country carbon report (Carbon = Energy Used x Emission Factor) ===")
    print(f"  Total Energy: {report.total_energy_kwh:.2f} kWh\n")
    print(f"{'Rank':<5}{'Country':<20}{'Factor (gCO2/kWh)':>20}{'Total CO2 (kg)':>18}")
    print("-" * 63)
    max_co2 = report.rows[-1].total_co2_kg or 1.0
    for row in report.rows:
        bar = "#" * int(row.total_co2_kg / max_co2 * 30)
        print(
            f"{row.rank:<5}{row.display_name:<20}{row.emission_factor_gco2_per_kwh:>20.0f}"
            f"{row.total_co2_kg:>18.1f}  {bar}"
        )
    print(
        f"\n  Lowest:  {report.lowest_emission_country.value} | "
        f"Highest: {report.highest_emission_country.value} | "
        f"Ratio highest/lowest: {report.emission_ratio_highest_to_lowest:.1f}x"
    )

    exporter = ResultsExporter("simulation_output/carbon_reports")
    exporter.export_multi_country_report(report)
    print("  exported to  : simulation_output/carbon_reports")

    return report


if __name__ == "__main__":
    config_preview = SimulationConfig()
    print_power_reference(config_preview)

    demo_country = Country.UNITED_KINGDOM
    baseline_results = run(ai_enabled=False, output_dir="simulation_output/baseline", country=demo_country)
    optimized_results = run(ai_enabled=True, output_dir="simulation_output/ai_optimized", country=demo_country)

    comparison = EnergyCalculationEngine.compare_energy(
        baseline_results.energy, optimized_results.energy
    )
    co2_saving_kg = baseline_results.total_co2_kg - optimized_results.total_co2_kg

    print(f"\n=== Baseline vs AI-Optimized (EnergyCalculationEngine.compare_energy, country={demo_country.value}) ===")
    print(f"  Total Energy  baseline : {comparison.baseline_total_energy_kwh:.2f} kWh")
    print(f"  Total Energy  actual   : {comparison.actual_total_energy_kwh:.2f} kWh")
    print(f"  Energy Saved           : {comparison.energy_saved_kwh:.2f} kWh ({comparison.energy_saved_pct:.1f}%)")
    print(f"  Avg Power     baseline : {comparison.baseline_avg_power_watts:.1f} W")
    print(f"  Avg Power     actual   : {comparison.actual_avg_power_watts:.1f} W")
    print(f"  Power Saved            : {comparison.power_saved_watts:.1f} W ({comparison.power_saved_pct:.1f}%)")
    print(f"  CO2 avoided (@ {demo_country.value})    : {co2_saving_kg:.2f} kg")

    print_multi_country_report(optimized_results.total_energy_kwh)
