import math
from collections import Counter

import numpy as np

from evidea_ml.training import (
    HYPERPARAMETERS,
    apply_calibration,
    build_targets,
    cross_validate,
    fit_calibration,
    fit_models,
    holdout_split,
    learning_curve,
    logit,
    macro_auc,
    make_model,
    predict,
    staged_auc,
)


def test_build_targets_keeps_diseases_with_enough_patients() -> None:
    labels = [{"A"}] * 3 + [{"A", "B"}] * 2 + [{"C"}] + [set()] * 4
    targets = build_targets(labels, min_patients=2)

    assert targets.diseases == ["A", "B"]
    assert targets.y.sum(axis=0).tolist() == [5, 2]
    assert targets.truth[3] == {0, 1}
    assert targets.truth[5] == set()


def test_strata_use_the_rarest_label_and_fold_small_groups_into_controls() -> None:
    labels = [{"A"}] * 30 + [{"A", "B"}] * 12 + [{"B", "C"}] * 12 + [{"D"}] * 3 + [set()] * 20
    strata = build_targets(labels, min_patients=3).strata

    assert Counter(strata) == {"A": 30, "B": 12, "C": 12, "control": 23}


def test_strata_do_not_depend_on_set_order() -> None:
    labels = [{"A", "B"}] * 10 + [{"B", "A"}] * 10
    assert set(build_targets(labels, min_patients=1).strata) == {"A"}


def test_holdout_split_is_disjoint_sorted_and_stratified() -> None:
    strata = ["A"] * 50 + ["control"] * 150
    train, test = holdout_split(strata, 0.2, seed=1)

    assert len(test) == 40
    assert not set(train) & set(test)
    assert list(train) == sorted(train)
    assert sum(strata[row] == "A" for row in test) == 10


def test_model_uses_fixed_hyperparameters_without_early_stopping() -> None:
    model = make_model(7)
    assert model.get_params()["early_stopping"] is False
    assert model.get_params()["random_state"] == 7
    assert make_model(7, max_iter=5).max_iter == 5
    assert HYPERPARAMETERS["class_weight"] == "balanced"


def test_cross_validation_scores_every_row_out_of_fold(synthetic) -> None:
    x, targets = synthetic
    folds: list[int] = []
    result = cross_validate(
        x,
        targets.y,
        targets.strata,
        folds=3,
        seed=0,
        stages=(5, 20),
        on_fold=folds.append,
        max_iter=20,
    )

    assert folds == [1, 2, 3]
    assert result.scores.shape == targets.y.shape
    assert ((result.scores > 0) & (result.scores < 1)).all()
    assert len(result.fold_auc) == 3
    assert macro_auc(targets.y, result.scores) > 0.8
    assert result.validation_stage_auc.shape == (3, 2)
    assert (result.train_stage_auc >= result.validation_stage_auc - 0.05).all()


def test_staged_auc_is_undefined_for_a_single_class() -> None:
    x = np.arange(40, dtype=float).reshape(-1, 1)
    model = make_model(0, max_iter=3).fit(x, np.r_[np.zeros(20), np.ones(20)])
    assert all(math.isnan(v) for v in staged_auc(model, x, np.zeros(40), (1, 3)))
    assert staged_auc(model, x, np.zeros(40), ()) == []
    assert staged_auc(model, x, np.r_[np.zeros(20), np.ones(20)], (1, 3)) == [1.0, 1.0]


def test_macro_auc_skips_columns_without_both_classes() -> None:
    y = np.array([[1, 0], [0, 0], [1, 0], [0, 0]])
    scores = np.array([[0.9, 0.1], [0.1, 0.2], [0.8, 0.3], [0.2, 0.4]])
    assert macro_auc(y, scores) == 1.0
    assert math.isnan(macro_auc(np.zeros((3, 1)), np.zeros((3, 1))))


def test_calibration_parameters_reproduce_the_fitted_logistic_regression(synthetic) -> None:
    x, targets = synthetic
    scores = predict(fit_models(x, targets.y, seed=0), x)
    calibrated, parameters = fit_calibration(scores, targets.y, folds=3, seed=0)

    assert calibrated.shape == scores.shape
    assert len(parameters) == len(targets.diseases)
    applied = apply_calibration(scores, parameters)
    slope, intercept = parameters[0]
    expected = 1 / (1 + np.exp(-(slope * logit(scores[:, 0]) + intercept)))
    np.testing.assert_allclose(applied[:, 0], expected)
    assert abs(applied.mean(axis=0) - targets.y.mean(axis=0)).max() < 0.02


def test_logit_is_finite_at_the_edges() -> None:
    assert np.isfinite(logit(np.array([0.0, 0.5, 1.0]))).all()


def test_learning_curve_grows_the_training_set(synthetic) -> None:
    x, targets = synthetic
    steps: list[float] = []
    points = learning_curve(
        x,
        targets.y,
        targets.strata,
        fractions=(0.3, 1.0),
        validation_size=0.25,
        seed=0,
        on_step=steps.append,
    )

    assert steps == [0.3, 1.0]
    assert [p["fraction"] for p in points] == [0.3, 1.0]
    assert points[0]["rows"] < points[1]["rows"] == 450
    assert all(0.5 < p["validation_auc"] <= p["train_auc"] + 0.05 for p in points)
