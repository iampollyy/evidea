import argparse
import json
import time
from pathlib import Path

from evidea_ml.dataset import load_features
from evidea_ml.training import build_targets, holdout_split, learning_curve


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--features", type=Path, default=Path("data/mimic/features.csv"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/learning_curve.json"))
    parser.add_argument("--min-patients", type=int, default=15)
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--validation-size", type=float, default=0.2)
    parser.add_argument("--fractions", type=float, nargs="+", default=[0.1, 0.25, 0.5, 0.75, 1.0])
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    started = time.monotonic()

    data = load_features(args.features)
    targets = build_targets(data.labels, args.min_patients)
    train, _ = holdout_split(targets.strata, args.test_size, args.seed)
    points = learning_curve(
        data.x[train], targets.y[train], [targets.strata[row] for row in train],
        fractions=args.fractions, validation_size=args.validation_size, seed=args.seed,
        on_step=lambda fraction: print(f"fraction {fraction} done, "
                                       f"{round(time.monotonic() - started)}s", flush=True),
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"seed": args.seed, "points": points}, indent=2),
                        encoding="utf-8")
    for point in points:
        print(point)


if __name__ == "__main__":
    main()
