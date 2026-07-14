from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

# --------------------------------------------------------------------------
# DATA PROVENANCE DISCLAIMER
#
# The grid_emission_factor_gco2_per_kwh values below are illustrative,
# order-of-magnitude approximations for demonstration purposes — they are
# NOT live, certified, or up-to-date official statistics. Real national grid
# carbon intensity shifts year to year (renewable build-out, nuclear
# fleet changes, coal phase-outs) and depends heavily on methodology
# (production-based vs. consumption-based, annual average vs. real-time
# marginal). They are close enough to reflect the correct RELATIVE ranking
# (nuclear/hydro-heavy grids low, coal-heavy grids high), which is what the
# comparison reports in this module are for.
#
# A production deployment computing real carbon-liability figures should
# replace this static registry with a live data source — e.g. ElectricityMaps,
# Ember Climate, or a national grid operator's own API — rather than these
# constants.
# --------------------------------------------------------------------------


class Country(str, Enum):
    FRANCE = "FR"
    SWEDEN = "SE"
    NORWAY = "NO"
    BRAZIL = "BR"
    CANADA = "CA"
    UNITED_KINGDOM = "GB"
    UNITED_STATES = "US"
    GERMANY = "DE"
    JAPAN = "JP"
    SOUTH_KOREA = "KR"
    AUSTRALIA = "AU"
    CHINA = "CN"
    POLAND = "PL"
    INDIA = "IN"


@dataclass(frozen=True)
class CountryEmissionProfile:
    country: Country
    display_name: str
    grid_emission_factor_gco2_per_kwh: float
    grid_mix_note: str


COUNTRY_EMISSION_PROFILES: dict[Country, CountryEmissionProfile] = {
    Country.FRANCE: CountryEmissionProfile(
        Country.FRANCE, "France", 56.0, "Nuclear + hydro dominated"
    ),
    Country.SWEDEN: CountryEmissionProfile(
        Country.SWEDEN, "Sweden", 28.0, "Hydro + nuclear dominated"
    ),
    Country.NORWAY: CountryEmissionProfile(
        Country.NORWAY, "Norway", 24.0, "Near-100% hydro"
    ),
    Country.BRAZIL: CountryEmissionProfile(
        Country.BRAZIL, "Brazil", 90.0, "Hydro dominated"
    ),
    Country.CANADA: CountryEmissionProfile(
        Country.CANADA, "Canada", 130.0, "Hydro-heavy, some gas/coal provinces"
    ),
    Country.UNITED_KINGDOM: CountryEmissionProfile(
        Country.UNITED_KINGDOM, "United Kingdom", 190.0, "Gas + growing wind/solar share"
    ),
    Country.UNITED_STATES: CountryEmissionProfile(
        Country.UNITED_STATES, "United States", 380.0, "Mixed gas/coal/nuclear/renewables"
    ),
    Country.GERMANY: CountryEmissionProfile(
        Country.GERMANY, "Germany", 380.0, "Coal + renewables transition mix"
    ),
    Country.JAPAN: CountryEmissionProfile(
        Country.JAPAN, "Japan", 470.0, "Gas/coal heavy, limited nuclear restart"
    ),
    Country.SOUTH_KOREA: CountryEmissionProfile(
        Country.SOUTH_KOREA, "South Korea", 430.0, "Coal + nuclear mix"
    ),
    Country.AUSTRALIA: CountryEmissionProfile(
        Country.AUSTRALIA, "Australia", 550.0, "Coal dominated"
    ),
    Country.CHINA: CountryEmissionProfile(
        Country.CHINA, "China", 580.0, "Coal dominated, fast-growing renewables"
    ),
    Country.POLAND: CountryEmissionProfile(
        Country.POLAND, "Poland", 650.0, "Coal dominated"
    ),
    Country.INDIA: CountryEmissionProfile(
        Country.INDIA, "India", 700.0, "Coal dominated"
    ),
}

assert set(COUNTRY_EMISSION_PROFILES.keys()) == set(Country), (
    "Every Country member must have a COUNTRY_EMISSION_PROFILES entry"
)


@dataclass(frozen=True)
class DiurnalCarbonVariation:
    """A relative, country-agnostic multiplier layered on top of a
    country's average emission factor, reflecting the typical daily swing
    in grid carbon intensity as solar generation comes online around
    midday (lowering it) and fades in the evening (raising it back toward
    fossil-heavier generation).

        multiplier(t) = 1 - amplitude_fraction * cos(2*pi*(t - min_hour)/24)

    Ranges over [1 - amplitude_fraction, 1 + amplitude_fraction] and reaches
    its minimum exactly at t = min_hour (default 13:00, the typical solar
    peak). Expressed as a *fraction* of the country's own base factor
    (rather than a fixed absolute gCO2/kWh amount) so the same swing shape
    applies proportionally regardless of which country's baseline it's
    layered onto.
    """

    amplitude_fraction: float = 0.15
    min_hour: float = 13.0

    def multiplier(self, hour_of_day: float) -> float:
        phase = 2 * math.pi * (hour_of_day - self.min_hour) / 24.0
        return 1.0 - self.amplitude_fraction * math.cos(phase)
