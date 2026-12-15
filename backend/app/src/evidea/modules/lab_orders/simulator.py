from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import timedelta
from random import Random
from typing import Literal

LabDraw = dict[str, float | bool]
ScenarioGroup = Literal["healthy", "strong", "weak"]

ARCHIVE_DRAWS = (timedelta(days=180), timedelta(days=60))
SAMPLE_MARGIN = 0.15


@dataclass(frozen=True)
class Range:
    low: float
    high: float
    digits: int


@dataclass(frozen=True)
class Scenario:
    code: str
    name: str
    group: ScenarioGroup
    overrides: Mapping[str, Range] = field(default_factory=dict)


HEALTHY_RANGES: dict[str, Range] = {
    "HGB": Range(12.5, 16.5, 1),
    "MCH": Range(27.5, 32.0, 1),
    "MCHC": Range(32.5, 35.0, 1),
    "RBC": Range(4.0, 5.9, 2),
    "HCT": Range(36.0, 50.0, 1),
    "MCV": Range(80.0, 100.0, 0),
    "WBC": Range(4.5, 10.0, 1),
    "PLT": Range(160.0, 380.0, 0),
    "RDW": Range(11.8, 14.5, 1),
    "RDW_SD": Range(39.0, 46.0, 1),
    "NEUT_PCT": Range(45.0, 70.0, 1),
    "LYMPH_PCT": Range(22.0, 40.0, 1),
    "MONO_PCT": Range(3.0, 10.0, 1),
    "EOS_PCT": Range(1.0, 5.0, 1),
    "BASO_PCT": Range(0.2, 1.0, 1),
    "IG_PCT": Range(0.0, 0.5, 1),
    "NEUT_ABS": Range(2.0, 6.5, 2),
    "LYMPH_ABS": Range(1.0, 4.0, 2),
    "MONO_ABS": Range(0.2, 1.0, 2),
    "EOS_ABS": Range(0.0, 0.5, 2),
    "BASO_ABS": Range(0.0, 0.1, 2),
    "PT": Range(11.0, 13.5, 1),
    "INR": Range(0.9, 1.1, 2),
    "APTT": Range(26.0, 35.0, 1),
    "NA": Range(136.0, 144.0, 0),
    "K": Range(3.6, 4.9, 1),
    "CL": Range(99.0, 107.0, 0),
    "HCO3": Range(23.0, 29.0, 0),
    "AGAP": Range(8.0, 15.0, 0),
    "BUN": Range(8.0, 20.0, 0),
    "CREA": Range(0.6, 1.1, 2),
    "GLU": Range(75.0, 105.0, 0),
    "CA": Range(8.7, 10.1, 1),
    "MG": Range(1.8, 2.4, 1),
    "PHOS": Range(2.7, 4.4, 1),
    "LACT": Range(0.6, 1.6, 1),
    "ALT": Range(10.0, 35.0, 0),
    "AST": Range(12.0, 33.0, 0),
    "ALP": Range(45.0, 110.0, 0),
    "TBIL": Range(0.3, 1.0, 1),
    "ALB": Range(3.8, 4.9, 1),
    "CK": Range(50.0, 200.0, 0),
    "LDH": Range(140.0, 240.0, 0),
    "U_PH": Range(5.5, 7.0, 1),
    "U_SG": Range(1.010, 1.025, 3),
    "U_RBC": Range(0.0, 2.0, 0),
    "U_WBC": Range(0.0, 4.0, 0),
    "U_EPI": Range(0.0, 3.0, 0),
}

HEALTHY_FLAGS: dict[str, bool] = {"MYO_U": False}

DIFFERENTIAL = {
    "NEUT_PCT": "NEUT_ABS",
    "LYMPH_PCT": "LYMPH_ABS",
    "MONO_PCT": "MONO_ABS",
    "EOS_PCT": "EOS_ABS",
    "BASO_PCT": "BASO_ABS",
    "IG_PCT": None,
}
REMAINDER = "NEUT_PCT"

HEALTHY = Scenario(code="healthy", name="Healthy", group="healthy")

SCENARIOS: dict[str, Scenario] = {scenario.code: scenario for scenario in (HEALTHY,)}


def pick_scenario(rng: Random) -> Scenario:
    return rng.choice(list(SCENARIOS.values()))


def draw(rng: Random, scenario: Scenario = HEALTHY) -> LabDraw:
    ranges = {**HEALTHY_RANGES, **scenario.overrides}
    values = {code: _sample(rng, value_range) for code, value_range in ranges.items()}
    fixed = set(scenario.overrides)
    _derive_red_cell_indices(values, ranges, fixed)
    _derive_differential(values, ranges, fixed)
    result: LabDraw = dict(values)
    result.update(HEALTHY_FLAGS)
    return result


def _sample(rng: Random, value_range: Range) -> float:
    margin = (value_range.high - value_range.low) * SAMPLE_MARGIN
    value = rng.uniform(value_range.low + margin, value_range.high - margin)
    return round(value, value_range.digits)


def _set(
    values: dict[str, float], ranges: Mapping[str, Range], fixed: set[str], code: str, value: float
) -> None:
    if code not in fixed:
        values[code] = round(value, ranges[code].digits)


def _derive_red_cell_indices(
    values: dict[str, float], ranges: Mapping[str, Range], fixed: set[str]
) -> None:
    _set(values, ranges, fixed, "RBC", values["HGB"] / values["MCH"] * 10)
    _set(values, ranges, fixed, "HCT", values["HGB"] / values["MCHC"] * 100)
    _set(values, ranges, fixed, "MCV", values["HCT"] / values["RBC"] * 10)


def _derive_differential(
    values: dict[str, float], ranges: Mapping[str, Range], fixed: set[str]
) -> None:
    if REMAINDER not in fixed:
        others = sum(values[code] for code in DIFFERENTIAL if code != REMAINDER)
        _set(values, ranges, fixed, REMAINDER, max(100 - others, 0))
    else:
        free = [code for code in DIFFERENTIAL if code not in fixed]
        fixed_share = sum(values[code] for code in DIFFERENTIAL if code in fixed)
        free_share = sum(values[code] for code in free)
        if free_share > 0:
            scale = max(100 - fixed_share, 0) / free_share
            for code in free:
                _set(values, ranges, fixed, code, values[code] * scale)
    for percent_code, absolute_code in DIFFERENTIAL.items():
        if absolute_code is not None:
            _set(values, ranges, fixed, absolute_code, values["WBC"] * values[percent_code] / 100)
