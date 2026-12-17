import numpy as np

from evidea_ml.evaluation import (
    alert_thresholds,
    best_thresholds,
    disease_auc,
    disease_metrics,
    evaluate,
    paired_auc_delta,
    ranking,
    threshold_metrics,
    top1_confusion,
)


def test_threshold_metrics_count_the_confusion_matrix() -> None:
    y = np.array([1, 1, 0, 0, 1])
    scores = np.array([0.9, 0.2, 0.7, 0.1, 0.6])
    result = threshold_metrics(y, scores, 0.5)

    assert (result["tp"], result["fp"], result["fn"], result["tn"]) == (2, 1, 1, 1)
    assert result["precision"] == 0.667
    assert result["recall"] == 0.667
    assert result["f1"] == 0.667


def test_threshold_metrics_without_positive_predictions() -> None:
    result = threshold_metrics(np.array([1, 0]), np.array([0.1, 0.2]), 0.9)
    assert (result["precision"], result["recall"], result["f1"]) == (0.0, 0.0, 0.0)


def test_best_threshold_maximises_f1() -> None:
    y = np.array([[0, 0], [0, 0], [1, 0], [1, 0]])
    scores = np.array([[0.1, 0.1], [0.3, 0.2], [0.4, 0.3], [0.8, 0.4]])
    thresholds = best_thresholds(y, scores)

    assert thresholds[0] == 0.4
    assert thresholds[1] == 0.5


def test_ranking_takes_the_best_ranked_true_disease() -> None:
    scores = np.array([[0.1, 0.9, 0.5], [0.9, 0.2, 0.1], [0.2, 0.1, 0.3]])
    truth = [{0, 2}, {0}, {1}]
    result = ranking(scores, truth, np.arange(3))

    assert result["top_1"] == 0.333
    assert result["top_3"] == 1.0
    assert result["median_rank"] == 2.0


def test_top1_confusion_counts_single_label_cases() -> None:
    scores = np.array([[0.9, 0.1], [0.3, 0.7], [0.6, 0.4], [0.2, 0.8]])
    truth = [{0}, {0}, {1}, {0, 1}]
    matrix = top1_confusion(scores, truth, np.arange(4), 2)

    assert matrix.tolist() == [[1, 1], [1, 0]]


def test_disease_metrics_on_a_perfect_ranking() -> None:
    y = np.array([0, 0, 1, 1])
    scores = np.array([0.1, 0.2, 0.8, 0.9])
    result = disease_metrics(y, scores, scores)

    assert result["roc_auc"] == 1.0
    assert result["average_precision"] == 1.0
    assert result["prevalence"] == 0.5


def test_evaluate_reports_macro_metrics_for_the_masked_rows() -> None:
    y = np.array([[1, 0], [1, 0], [0, 1], [0, 1], [0, 0], [0, 0], [0, 1]])
    scores = np.array(
        [[0.9, 0.1], [0.8, 0.2], [0.1, 0.7], [0.2, 0.9], [0.1, 0.1], [0.3, 0.2], [0.1, 0.6]]
    )
    truth = [{0}, {0}, {1}, {1}, set(), set(), {1}]
    mask = np.array([True] * 6 + [False])
    result = evaluate(
        y, scores, scores, truth, mask, ["A", "B"], {"A": "Alpha"}, np.array([0.5, 0.5])
    )

    assert result["rows"] == 6
    assert result["macro_roc_auc"] == 1.0
    assert result["macro_f1"] == 1.0
    assert result["ranking_among_cases"]["patients"] == 4
    assert result["diseases"]["A"]["name"] == "Alpha"
    assert result["diseases"]["B"]["tp"] == 2


def test_evaluate_without_thresholds_skips_rare_diseases() -> None:
    y = np.array([[1, 1], [1, 0], [0, 0], [0, 0]])
    scores = np.array([[0.9, 0.9], [0.8, 0.1], [0.1, 0.1], [0.2, 0.2]])
    truth = [{0, 1}, {0}, set(), set()]
    result = evaluate(y, scores, scores, truth, np.ones(4, dtype=bool), ["A", "B"], {})

    assert list(result["diseases"]) == ["A"]
    assert "macro_f1" not in result


def test_alert_thresholds_skip_diseases_the_model_cannot_separate() -> None:
    roc_auc = {"ORPHA:2": 0.9, "ORPHA:1": 0.6, "ORPHA:3": 0.75}
    thresholds = {"ORPHA:2": 0.25, "ORPHA:1": 0.002, "ORPHA:3": 0.123456}

    assert alert_thresholds(roc_auc, thresholds, min_roc_auc=0.75, beta=2.0) == {
        "alert_beta": 2.0,
        "alert_min_roc_auc": 0.75,
        "alert_thresholds": {"ORPHA:2": 0.25, "ORPHA:3": 0.1235},
        "weak_signal": ["ORPHA:1"],
    }


def test_f2_threshold_favours_recall() -> None:
    y = np.array([[0], [1], [0], [0], [0], [1]])
    scores = np.array([[0.1], [0.2], [0.3], [0.4], [0.5], [0.9]])

    assert best_thresholds(y, scores)[0] == 0.9
    assert best_thresholds(y, scores, beta=2.0)[0] == 0.2


def test_disease_auc_is_nan_without_both_classes() -> None:
    y = np.array([[1, 0], [0, 0], [1, 0], [0, 0]])
    scores = np.array([[0.9, 0.1], [0.2, 0.2], [0.8, 0.3], [0.1, 0.4]])
    auc = disease_auc(y, scores)
    assert auc[0] == 1.0
    assert np.isnan(auc[1])


def test_paired_auc_delta_is_zero_for_identical_scores_and_positive_for_better() -> None:
    rng = np.random.default_rng(0)
    y = (rng.random((200, 2)) < 0.3).astype(int)
    noise = rng.random((200, 2))
    same = paired_auc_delta(y, noise, noise, iterations=50, seed=0)
    assert same == {"delta": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    better = paired_auc_delta(y, noise, y + noise, iterations=50, seed=0)
    assert better["delta"] > 0.3
    assert better["ci_low"] > 0
