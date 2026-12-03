import argparse
import json
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score

from evidea_ml.ablation import VARIANTS, variant
from evidea_ml.dataset import load_features
from evidea_ml.evaluation import ranking
from evidea_ml.training import build_targets, cross_validate, holdout_split, macro_auc


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--features", type=Path, default=Path("data/mimic/features.csv"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/ablation.json"))
    parser.add_argument("--min-patients", type=int, default=15)
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--folds", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--variants", nargs="+", default=list(VARIANTS))
    args = parser.parse_args()
    started = time.monotonic()

    data = load_features(args.features)
    targets = build_targets(data.labels, args.min_patients)
    train, _ = holdout_split(targets.strata, args.test_size, args.seed)
    y = targets.y[train]
    strata = [targets.strata[row] for row in train]
    truth = [targets.truth[row] for row in train]
    cases = np.flatnonzero(y.sum(axis=1) > 0)

    results = []
    for name in args.variants:
        x, overrides = variant(name, data.x[train], data.features)
        cv = cross_validate(
            x, y, strata, folds=args.folds, seed=args.seed, stages=(), **overrides
        )
        average_precision = np.mean(
            [average_precision_score(y[:, i], cv.scores[:, i]) for i in range(y.shape[1])]
        )
        result = {
            "variant": name,
            "description": VARIANTS[name],
            "features": x.shape[1],
            "macro_roc_auc": round(macro_auc(y, cv.scores), 4),
            "fold_macro_roc_auc_std": round(float(np.std(cv.fold_auc)), 4),
            "macro_average_precision": round(float(average_precision), 4),
            "top_1": ranking(cv.scores, truth, cases)["top_1"],
        }
        results.append(result)
        print(result, f"{round(time.monotonic() - started)}s", flush=True)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps({"folds": args.folds, "seed": args.seed, "results": results}, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
