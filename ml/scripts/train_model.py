import argparse
import csv
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import sklearn

from evidea_ml.dataset import load_features
from evidea_ml.evaluation import best_thresholds, evaluate
from evidea_ml.training import (
    HYPERPARAMETERS,
    apply_calibration,
    build_targets,
    cross_validate,
    fit_calibration,
    fit_models,
    holdout_split,
    predict,
)

SUBSETS = ("all", "icd10_admissions")
COLUMNS = (
    "patients", "prevalence", "roc_auc", "average_precision", "mean_score", "mean_calibrated",
    "brier", "brier_calibrated", "threshold", "tp", "fp", "fn", "tn", "precision", "recall", "f1",
)


def subsets(rows: np.ndarray, icd10: np.ndarray, total: int) -> dict[str, np.ndarray]:
    mask = np.zeros(total, dtype=bool)
    mask[rows] = True
    return {"all": mask, "icd10_admissions": mask & icd10}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--features", type=Path, default=Path("data/mimic/features.csv"))
    parser.add_argument("--selected", type=Path, default=Path("data/processed/selected_diseases.csv"))
    parser.add_argument("--out", type=Path, default=Path("artifacts"))
    parser.add_argument("--min-patients", type=int, default=15)
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    started = time.monotonic()
    sys.stdout.reconfigure(encoding="utf-8")

    data = load_features(args.features)
    with args.selected.open(encoding="utf-8") as handle:
        names = {row["orpha_code"]: row["name"] for row in csv.DictReader(handle)}
    targets = build_targets(data.labels, args.min_patients)
    diseases, y, truth = targets.diseases, targets.y, targets.truth
    train, test = holdout_split(targets.strata, args.test_size, args.seed)
    print(f"{len(data.subjects)} rows, {len(diseases)} diseases: "
          f"{len(train)} train, {len(test)} test", flush=True)

    validation = cross_validate(
        data.x[train], y[train], [targets.strata[row] for row in train],
        folds=args.folds, seed=args.seed,
        on_fold=lambda fold: print(f"fold {fold}/{args.folds} done, "
                                   f"{round(time.monotonic() - started)}s", flush=True),
    )
    oof_calibrated, calibration = fit_calibration(
        validation.scores, y[train], folds=args.folds, seed=args.seed
    )
    thresholds = best_thresholds(y[train], oof_calibrated)

    models = fit_models(data.x[train], y[train], seed=args.seed)
    test_scores = predict(models, data.x[test])
    test_calibrated = apply_calibration(test_scores, calibration)
    print(f"final models done, {round(time.monotonic() - started)}s", flush=True)

    total = len(data.subjects)
    scores = np.zeros(y.shape)
    calibrated = np.zeros(y.shape)
    scores[train], calibrated[train] = validation.scores, oof_calibrated
    scores[test], calibrated[test] = test_scores, test_calibrated
    metrics = {}
    for split, rows in (("validation", train), ("test", test)):
        masks = subsets(rows, data.icd10, total)
        metrics[split] = {
            subset: evaluate(y, scores, calibrated, truth, masks[subset], diseases, names, thresholds)
            for subset in SUBSETS
        }

    args.out.mkdir(parents=True, exist_ok=True)
    trained_at = datetime.now(UTC).isoformat(timespec="seconds")
    joblib.dump(
        {"features": data.features, "diseases": diseases,
         "names": {d: names.get(d, "") for d in diseases},
         "models": dict(zip(diseases, models, strict=True)),
         "calibration": dict(zip(diseases, calibration, strict=True)),
         "trained_at": trained_at, "sklearn": sklearn.__version__},
        args.out / "model.joblib",
    )
    np.savez_compressed(
        args.out / "scores.npz", diseases=np.array(diseases), y=y, scores=scores,
        calibrated=calibrated, train=train, test=test, icd10=data.icd10, thresholds=thresholds,
    )
    report = {
        "trained_at": trained_at,
        "rows": total,
        "train_rows": len(train),
        "test_rows": len(test),
        "cases": int((y.sum(axis=1) > 0).sum()),
        "features": len(data.features),
        "diseases": len(diseases),
        "folds": args.folds,
        "test_size": args.test_size,
        "seed": args.seed,
        "hyperparameters": HYPERPARAMETERS,
        "cross_validation": {
            "fold_macro_roc_auc": [round(v, 4) for v in validation.fold_auc],
            "stages": validation.stages,
            "train_stage_auc": np.round(validation.train_stage_auc, 4).tolist(),
            "validation_stage_auc": np.round(validation.validation_stage_auc, 4).tolist(),
        },
        "metrics": metrics,
        "seconds": round(time.monotonic() - started),
    }
    (args.out / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    with (args.out / "metrics_by_disease.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["orpha_code", "name", "split", "subset", *COLUMNS])
        for split, by_subset in metrics.items():
            for subset, result in by_subset.items():
                for disease, m in result["diseases"].items():
                    writer.writerow([disease, m["name"], split, subset, *(m[c] for c in COLUMNS)])

    folds = validation.fold_auc
    print(f"\nvalidation fold macro ROC AUC: {np.mean(folds):.3f} ± {np.std(folds):.3f}")
    for split, by_subset in metrics.items():
        for subset, result in by_subset.items():
            print(f"{split} {subset}: macro ROC AUC {result['macro_roc_auc']}, "
                  f"macro AP {result['macro_average_precision']}, macro F1 {result['macro_f1']}, "
                  f"Brier {result['macro_brier']} -> {result['macro_brier_calibrated']}, "
                  f"ranking {result['ranking_among_cases_calibrated']}")


if __name__ == "__main__":
    main()
