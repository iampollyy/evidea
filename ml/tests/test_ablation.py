import numpy as np
import pytest

from evidea_ml.ablation import VARIANTS, variant

FEATURES = ["gender_male", "age", "HGB_first", "HGB_last", "HGB_min", "HGB_max"]


@pytest.fixture
def x() -> np.ndarray:
    rng = np.random.default_rng(0)
    values = rng.normal(10, 3, size=(50, len(FEATURES)))
    values[::5, 3] = np.nan
    return values


def test_baseline_and_unweighted_keep_the_features(x: np.ndarray) -> None:
    assert variant("baseline", x, FEATURES)[0] is x
    matrix, overrides = variant("unweighted", x, FEATURES)
    assert matrix is x
    assert overrides == {"class_weight": None}


def test_scaling_keeps_missing_values_and_standardises(x: np.ndarray) -> None:
    scaled, _ = variant("standard_scaled", x, FEATURES)
    assert np.isnan(scaled[::5, 3]).all()
    np.testing.assert_allclose(np.nanmean(scaled, axis=0), 0, atol=1e-9)


def test_median_imputation_fills_every_gap(x: np.ndarray) -> None:
    imputed, _ = variant("median_imputed", x, FEATURES)
    assert not np.isnan(imputed).any()
    assert imputed[0, 3] == np.nanmedian(x[:, 3])


def test_last_value_only_drops_first_min_and_max(x: np.ndarray) -> None:
    reduced, _ = variant("last_value_only", x, FEATURES)
    assert reduced.shape == (50, 3)
    np.testing.assert_array_equal(reduced[:, 2], x[:, 3])


def test_every_variant_is_described_and_unknown_ones_fail(x: np.ndarray) -> None:
    for name in VARIANTS:
        variant(name, x, FEATURES)
    with pytest.raises(ValueError, match="unknown variant"):
        variant("dropout", x, FEATURES)
