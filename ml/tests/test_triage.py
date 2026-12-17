import gzip

import numpy as np
import pytest

from evidea_ml.triage import VITALS, clean_vitals, latest_stays, load_triage, to_celsius


def triage_row(**values: str) -> dict[str, str]:
    return {name: values.get(name, "") for name in VITALS}


def test_fahrenheit_is_converted_and_celsius_is_kept() -> None:
    assert to_celsius(98.6) == pytest.approx(37.0)
    assert to_celsius(36.6) == 36.6


def test_clean_vitals_keeps_plausible_values_in_order() -> None:
    row = triage_row(
        temperature="98.6", heartrate="88", resprate="16", o2sat="97", sbp="120", dbp="80"
    )
    values = clean_vitals(row)
    assert values[0] == pytest.approx(37.0)
    assert values[1:] == [88.0, 16.0, 97.0, 120.0, 80.0]


def test_clean_vitals_drops_missing_text_and_impossible_values() -> None:
    row = triage_row(temperature="0", heartrate="", resprate="unable", o2sat="140", sbp="120")
    values = clean_vitals(row)
    assert np.isnan(values[:4]).all()
    assert values[4] == 120.0
    assert np.isnan(values[5])


def test_latest_stay_wins_and_other_admissions_are_ignored() -> None:
    stays = [
        {"hadm_id": "1", "stay_id": "a", "intime": "2150-01-01 10:00:00"},
        {"hadm_id": "1", "stay_id": "b", "intime": "2150-01-02 10:00:00"},
        {"hadm_id": "9", "stay_id": "c", "intime": "2150-01-01 10:00:00"},
    ]
    assert latest_stays(stays, {"1"}) == {"1": "b"}


def test_load_triage_aligns_rows_with_admissions(tmp_path) -> None:
    with gzip.open(tmp_path / "edstays.csv.gz", "wt", encoding="utf-8") as handle:
        handle.write("subject_id,hadm_id,stay_id,intime\n1,10,100,2150-01-01 10:00:00\n")
        handle.write("2,20,200,2150-01-01 10:00:00\n")
    (tmp_path / "triage.csv").write_text(
        "subject_id,stay_id,temperature,heartrate,resprate,o2sat,sbp,dbp,chiefcomplaint\n"
        "1,100,37.2,90,18,95,130,85,Fever\n",
        encoding="utf-8",
    )
    x, present = load_triage(tmp_path, ["30", "10", "20"])

    assert present.tolist() == [False, True, False]
    assert np.isnan(x[0]).all() and np.isnan(x[2]).all()
    np.testing.assert_allclose(x[1], [37.2, 90, 18, 95, 130, 85])
