from random import Random

import pytest

from evidea.modules.lab_orders.simulator import (
    DIFFERENTIAL,
    HEALTHY,
    HEALTHY_RANGES,
    SCENARIOS,
    Range,
    Scenario,
    draw,
    pick_scenario,
)


@pytest.mark.parametrize("seed", range(50))
def test_healthy_draw_stays_inside_the_reference_ranges(seed: int) -> None:
    values = draw(Random(seed))

    for code, value_range in HEALTHY_RANGES.items():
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


def test_healthy_is_the_only_scenario_for_now() -> None:
    assert SCENARIOS == {"healthy": HEALTHY}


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
