import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from sklearn.metrics import precision_recall_curve, roc_curve

from evidea_ml.evaluation import top1_confusion

SURFACE = "#ffffff"
TEXT = "#191919"
MUTED = "#666666"
GRID = "#e6e6e6"
BLUE = "#257de0"
ORANGE = "#f47230"
AQUA = "#00b894"
SERIES = (BLUE, ORANGE, AQUA)
SEQUENTIAL = LinearSegmentedColormap.from_list(
    "evidea_blue", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
)

plt.rcParams.update({
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "axes.edgecolor": GRID,
    "axes.labelcolor": TEXT,
    "axes.titlecolor": TEXT,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "font.size": 10,
    "legend.frameon": False,
    "lines.linewidth": 2,
    "savefig.dpi": 150,
    "savefig.bbox": "tight",
})


def short(name: str, limit: int = 34) -> str:
    return name if len(name) <= limit else name[: limit - 1] + "…"


def save(figure: plt.Figure, path: Path) -> None:
    figure.savefig(path)
    plt.close(figure)
    print(path)


def iterations_figure(report: dict, out: Path) -> None:
    curve = report["cross_validation"]
    stages = np.array(curve["stages"])
    figure, axis = plt.subplots(figsize=(7, 4))
    for key, label, color in (("train_stage_auc", "Training folds", BLUE),
                              ("validation_stage_auc", "Validation folds", ORANGE)):
        values = np.array(curve[key])
        mean, spread = values.mean(axis=0), values.std(axis=0)
        axis.fill_between(stages, mean - spread, mean + spread, color=color, alpha=0.15, lw=0)
        axis.plot(stages, mean, color=color, marker="o", markersize=5, label=label)
        axis.annotate(f"{mean[-1]:.3f}", (stages[-1], mean[-1]), xytext=(6, 0),
                      textcoords="offset points", va="center", color=TEXT)
    chosen = report["hyperparameters"]["max_iter"]
    axis.axvline(chosen, color=MUTED, lw=1, ls="--")
    axis.set_xlabel("Boosting iterations")
    axis.set_ylabel("Macro ROC AUC")
    axis.set_title(f"ROC AUC by boosting iteration, {report['folds']}-fold CV on the training set")
    axis.legend(loc="lower right")
    save(figure, out / "iterations.png")


def learning_curve_figure(path: Path, out: Path) -> None:
    if not path.is_file():
        print(f"{path} not found, learning curve skipped")
        return
    points = json.loads(path.read_text(encoding="utf-8"))["points"]
    rows = [p["rows"] for p in points]
    figure, axis = plt.subplots(figsize=(7, 4))
    for key, label, color in (("train_auc", "Training subset", BLUE),
                              ("validation_auc", "Validation set", ORANGE)):
        values = [p[key] for p in points]
        axis.plot(rows, values, color=color, marker="o", markersize=5, label=label)
        axis.annotate(f"{values[-1]:.3f}", (rows[-1], values[-1]), xytext=(6, 0),
                      textcoords="offset points", va="center", color=TEXT)
    axis.set_xlabel("Training rows")
    axis.set_ylabel("Macro ROC AUC")
    axis.set_title("Learning curve")
    axis.legend(loc="center right")
    save(figure, out / "learning_curve.png")


def auc_figure(report: dict, out: Path) -> None:
    validation = report["metrics"]["validation"]["icd10_admissions"]["diseases"]
    test = report["metrics"]["test"]["icd10_admissions"]["diseases"]
    codes = sorted(validation, key=lambda code: validation[code]["roc_auc"])
    positions = np.arange(len(codes))
    figure, axis = plt.subplots(figsize=(7.5, 8))
    axis.axvline(0.5, color=MUTED, lw=1, ls="--")
    axis.annotate("chance", (0.5, len(codes) - 0.4), xytext=(4, 0), textcoords="offset points",
                  color=MUTED, fontsize=9)
    for code, position in zip(codes, positions, strict=True):
        if code in test:
            axis.plot([validation[code]["roc_auc"], test[code]["roc_auc"]], [position] * 2,
                      color=GRID, lw=2, zorder=1)
    axis.scatter([validation[c]["roc_auc"] for c in codes], positions, s=40, color=BLUE,
                 edgecolor=SURFACE, linewidth=1.5, zorder=2, label="Validation (out-of-fold)")
    tested = [c for c in codes if c in test]
    axis.scatter([test[c]["roc_auc"] for c in tested], [codes.index(c) for c in tested], s=40,
                 color=ORANGE, edgecolor=SURFACE, linewidth=1.5, zorder=3, label="Test")
    axis.set_yticks(positions, [f"{short(validation[c]['name'])} ({validation[c]['patients']})"
                                for c in codes])
    axis.set_xlim(0.3, 1.0)
    axis.set_xlabel("ROC AUC, ICD-10 coded admissions")
    axis.set_title("ROC AUC by disease (training patients in brackets)")
    axis.grid(axis="y", visible=False)
    axis.legend(loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=2)
    save(figure, out / "auc_by_disease.png")


def curves_figure(scores: np.lib.npyio.NpzFile, names: dict[str, str], out: Path) -> None:
    test = scores["test"]
    y, calibrated = scores["y"][test], scores["calibrated"][test]
    codes = list(scores["diseases"])
    top = np.argsort(-y.sum(axis=0), kind="stable")[: len(SERIES)]
    figure, (roc_axis, pr_axis) = plt.subplots(1, 2, figsize=(11, 4.5))
    roc_axis.plot([0, 1], [0, 1], color=MUTED, lw=1, ls="--")
    for index, color in zip(top, SERIES, strict=True):
        label = f"{short(names[codes[index]], 28)} (n={int(y[:, index].sum())})"
        fpr, tpr, _ = roc_curve(y[:, index], calibrated[:, index])
        roc_axis.plot(fpr, tpr, color=color, label=label)
        precision, recall, _ = precision_recall_curve(y[:, index], calibrated[:, index])
        pr_axis.plot(recall, precision, color=color, label=label)
        pr_axis.axhline(y[:, index].mean(), color=color, lw=1, ls=":")
    roc_axis.set(xlabel="False positive rate", ylabel="True positive rate")
    roc_axis.set_title("ROC curves, test set")
    pr_axis.set(xlabel="Recall", ylabel="Precision")
    pr_axis.set_title("Precision-recall curves, test set")
    roc_axis.legend(loc="lower right")
    pr_axis.annotate("dotted: prevalence (chance level)", (0.98, 0.98), xycoords="axes fraction",
                     ha="right", va="top", color=MUTED, fontsize=9)
    save(figure, out / "roc_pr_curves.png")


def confusion_figure(scores: np.lib.npyio.NpzFile, names: dict[str, str], out: Path) -> None:
    test = scores["test"]
    y = scores["y"]
    codes = list(scores["diseases"])
    truth = [set(np.flatnonzero(row).tolist()) for row in y]
    matrix = top1_confusion(scores["calibrated"], truth, test, len(codes))
    order = np.argsort(-matrix.sum(axis=1), kind="stable")
    matrix = matrix[np.ix_(order, order)]
    totals = matrix.sum(axis=1, keepdims=True)
    shares = np.divide(matrix, totals, out=np.zeros(matrix.shape), where=totals > 0)
    labels = [short(names[codes[i]], 30) for i in order]
    figure, axis = plt.subplots(figsize=(11, 10))
    image = axis.imshow(shares, cmap=SEQUENTIAL, vmin=0, vmax=1)
    for row in range(len(codes)):
        for column in range(len(codes)):
            if matrix[row, column]:
                axis.text(column, row, matrix[row, column], ha="center", va="center", fontsize=7,
                          color=SURFACE if shares[row, column] > 0.5 else TEXT)
    axis.set_xticks(range(len(codes)), labels, rotation=90)
    axis.set_yticks(range(len(codes)), [f"{label} ({int(totals[i, 0])})"
                                        for i, label in enumerate(labels)])
    axis.set_xlabel("Disease ranked first by the model")
    axis.set_ylabel("True disease (test patients)")
    axis.set_title("Top-1 confusion matrix, test patients with one modelled disease")
    axis.grid(False)
    colorbar = figure.colorbar(image, ax=axis, fraction=0.03, pad=0.02)
    colorbar.set_label("Share of the row", color=TEXT)
    colorbar.outline.set_visible(False)
    save(figure, out / "confusion_top1.png")


def binary_confusion_figure(report: dict, out: Path) -> None:
    diseases = report["metrics"]["test"]["icd10_admissions"]["diseases"]
    codes = sorted(diseases, key=lambda code: -diseases[code]["patients"])[:6]
    figure, axes = plt.subplots(2, 3, figsize=(11, 7.5))
    for axis, code in zip(axes.flat, codes, strict=True):
        m = diseases[code]
        cells = np.array([[m["tn"], m["fp"]], [m["fn"], m["tp"]]])
        shares = cells / cells.sum(axis=1, keepdims=True)
        axis.imshow(shares, cmap=SEQUENTIAL, vmin=0, vmax=1)
        for row in range(2):
            for column in range(2):
                axis.text(column, row, f"{cells[row, column]}", ha="center", va="center",
                          fontsize=12, color=SURFACE if shares[row, column] > 0.5 else TEXT)
        axis.set_xticks([0, 1], ["predicted no", "predicted yes"])
        axis.set_yticks([0, 1], ["actual no", "actual yes"])
        axis.grid(False)
        axis.set_title(f"{short(m['name'], 30)}\nP {m['precision']:.2f} · R {m['recall']:.2f}"
                       f" · F1 {m['f1']:.2f} · t={m['threshold']:.3f}", fontsize=10)
    figure.suptitle("Confusion matrices at the F1-optimal validation threshold, test set, ICD-10 coded admissions",
                    x=0.02, ha="left", fontweight="bold", color=TEXT)
    figure.tight_layout()
    save(figure, out / "confusion_by_disease.png")


def calibration_figure(scores: np.lib.npyio.NpzFile, out: Path, bins: int = 12) -> None:
    test = scores["test"]
    y = scores["y"][test].ravel()
    figure, axis = plt.subplots(figsize=(6, 5.5))
    diagonal = np.logspace(-4, 0, 50)
    axis.plot(diagonal, diagonal, color=MUTED, lw=1, ls="--", label="Perfect calibration")
    highest = 0.0
    for key, label, color in (("scores", "Raw (balanced weights)", ORANGE),
                              ("calibrated", "Platt calibrated", BLUE)):
        predicted = scores[key][test].ravel()
        edges = np.quantile(predicted, np.linspace(0, 1, bins + 1))
        groups = np.clip(np.searchsorted(edges, predicted, side="right") - 1, 0, bins - 1)
        mean_predicted = [predicted[groups == g].mean() for g in range(bins)]
        observed = [y[groups == g].mean() for g in range(bins)]
        highest = max(highest, *observed)
        axis.plot(mean_predicted, observed, color=color, marker="o", markersize=5, label=label)
    axis.set(xscale="log", xlim=(1e-4, 1), ylim=(0, highest * 1.2),
             xlabel="Mean predicted probability (bin)", ylabel="Observed share with the disease")
    axis.set_title("Calibration, test set, all diseases pooled")
    axis.legend(loc="upper left")
    save(figure, out / "calibration.png")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    parser.add_argument("--out", type=Path, default=Path("../docs/figures"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    report = json.loads((args.artifacts / "metrics.json").read_text(encoding="utf-8"))
    names = {code: m["name"] for code, m in report["metrics"]["validation"]["all"]["diseases"].items()}
    with np.load(args.artifacts / "scores.npz") as scores:
        curves_figure(scores, names, args.out)
        confusion_figure(scores, names, args.out)
        calibration_figure(scores, args.out)
    iterations_figure(report, args.out)
    learning_curve_figure(args.artifacts / "learning_curve.json", args.out)
    auc_figure(report, args.out)
    binary_confusion_figure(report, args.out)


if __name__ == "__main__":
    main()
