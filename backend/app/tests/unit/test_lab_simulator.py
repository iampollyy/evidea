from collections import Counter
from random import Random

import pytest

from evidea.modules.lab_orders.simulator import (
    DIFFERENTIAL,
    DISEASES,
    HEALTHY,
    HEALTHY_RANGES,
    HEALTHY_WEIGHT,
    NORMAL_PT_SECONDS,
    SCENARIOS,
    SEX_RANGES,
    Range,
    Scenario,
    draw,
    pick_scenario,
    scenario_weights,
)


@pytest.mark.parametrize("seed", range(50))
def test_healthy_draw_stays_inside_the_reference_ranges(seed: int) -> None:
    values = draw(Random(seed))

    for code, value_range in HEALTHY_RANGES.items():
        if code == "INR":
            continue
        value = values[code]
        assert isinstance(value, float)
        assert value_range.low <= value <= value_range.high, code
    assert values["MYO_U"] is False


def test_same_seed_gives_the_same_draw() -> None:
    assert draw(Random("order:0")) == draw(Random("order:0"))
    assert draw(Random("order:0")) != draw(Random("order:1"))


def test_red_cell_indices_agree_with_each_other() -> None:
    values = draw(Random(7))

    hgb, rbc, hct = (float(values[c]) for c in ("HGB", "RBC", "HCT"))
    assert float(values["MCH"]) == pytest.approx(hgb / rbc * 10, abs=0.2)
    assert float(values["MCHC"]) == pytest.approx(hgb / hct * 100, abs=0.2)
    assert float(values["MCV"]) == pytest.approx(hct / rbc * 10, abs=1)


def test_differential_adds_up_and_absolute_counts_follow_the_white_cells() -> None:
    values = draw(Random(11))

    assert sum(float(values[code]) for code in DIFFERENTIAL) == pytest.approx(100, abs=0.5)
    for percent_code, absolute_code in DIFFERENTIAL.items():
        if absolute_code is not None:
            expected = float(values["WBC"]) * float(values[percent_code]) / 100
            assert float(values[absolute_code]) == pytest.approx(expected, abs=0.01)


def test_scenario_overrides_win_over_derived_values() -> None:
    scenario = Scenario(
        code="test",
        name="Test",
        group="strong",
        overrides={"BASO_PCT": Range(10.0, 10.0, 1), "RBC": Range(7.0, 7.0, 2)},
    )

    values = draw(Random(3), scenario)

    assert values["BASO_PCT"] == 10.0
    assert values["RBC"] == 7.0
    free = [code for code in DIFFERENTIAL if code != "BASO_PCT"]
    assert sum(float(values[code]) for code in free) == pytest.approx(90, abs=0.5)


def test_every_modelled_disease_has_one_scenario() -> None:
    orpha_codes = [scenario.orpha_code for scenario in DISEASES]

    assert len(DISEASES) == 23
    assert len(set(orpha_codes)) == 23 and None not in orpha_codes
    assert set(SCENARIOS) == {HEALTHY.code, *(scenario.code for scenario in DISEASES)}
    assert Counter(scenario.group for scenario in DISEASES) == {"strong": 16, "weak": 7}


def test_healthy_gets_thirty_percent_and_the_diseases_share_the_rest() -> None:
    weights = scenario_weights(age=60)

    assert weights[HEALTHY.code] == HEALTHY_WEIGHT == 0.3
    assert sum(weights.values()) == pytest.approx(1)
    assert len({round(w, 12) for code, w in weights.items() if code != HEALTHY.code}) == 1


@pytest.mark.parametrize("age", [None, 18, 49])
def test_age_restricted_diseases_are_left_out_for_younger_patients(age: int | None) -> None:
    weights = scenario_weights(age)

    assert "giant-cell-arteritis" not in weights
    assert weights[HEALTHY.code] == 0.3
    assert sum(weights.values()) == pytest.approx(1)


def test_picks_follow_the_weights() -> None:
    rng = Random(2026)
    picks = Counter(pick_scenario(rng, 60).code for _ in range(20_000))

    assert picks[HEALTHY.code] / 20_000 == pytest.approx(0.3, abs=0.015)
    assert set(picks) == set(SCENARIOS)


@pytest.mark.parametrize("scenario", DISEASES, ids=lambda scenario: scenario.code)
def test_disease_draws_are_consistent(scenario: Scenario) -> None:
    values = draw(Random(scenario.code), scenario)

    assert all(not isinstance(v, float) or v >= 0 for v in values.values())
    differential = sum(float(values[code]) for code in DIFFERENTIAL)
    assert 70 <= differential <= 100.5
    assert float(values["INR"]) == pytest.approx(float(values["PT"]) / NORMAL_PT_SECONDS, abs=0.01)
    for code, value_range in scenario.overrides.items():
        if code not in DIFFERENTIAL:
            assert value_range.low <= float(values[code]) <= value_range.high, code


@pytest.mark.parametrize("seed", range(20))
def test_a_differential_never_adds_up_to_more_than_all_cells(seed: int) -> None:
    for scenario in DISEASES:
        values = draw(Random(seed), scenario)
        assert sum(float(values[code]) for code in DIFFERENTIAL) <= 100.5, scenario.code


@pytest.mark.parametrize("sex", ["female", "male"])
def test_healthy_haemoglobin_follows_the_sex_specific_range(sex: str) -> None:
    value_range = SEX_RANGES[sex]["HGB"]

    for seed in range(30):
        assert value_range.low <= float(draw(Random(seed), HEALTHY, sex)["HGB"]) <= value_range.high


def test_the_lab_picks_a_known_scenario_reproducibly() -> None:
    assert pick_scenario(Random("order:-1")) is pick_scenario(Random("order:-1"))
    assert pick_scenario(Random(1)).code in SCENARIOS


def test_fixed_neutrophils_scale_the_rest_of_the_differential() -> None:
    scenario = Scenario(
        code="test", name="Test", group="strong", overrides={"NEUT_PCT": Range(85.0, 85.0, 1)}
    )

    values = draw(Random(5), scenario)

    assert values["NEUT_PCT"] == 85.0
    free = [code for code in DIFFERENTIAL if code != "NEUT_PCT"]
    assert sum(float(values[code]) for code in free) == pytest.approx(15, abs=0.5)
