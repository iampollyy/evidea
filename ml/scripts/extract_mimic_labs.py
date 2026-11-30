import argparse
import csv
import gzip
import json
import random
import time
from collections import Counter, defaultdict
from pathlib import Path

from evidea_ml.mimic import read_table, table_path

KEEP = ("subject_id", "hadm_id", "itemid", "charttime", "value", "valuenum", "valueuom",
        "ref_range_lower", "ref_range_upper", "flag")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--hosp", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("data/mimic"))
    parser.add_argument("--controls", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    started = time.monotonic()

    with (args.out / "cohort.csv").open(encoding="utf-8") as handle:
        cases = {row["subject_id"] for row in csv.DictReader(handle)}
    others = sorted({row["subject_id"] for row in read_table(args.hosp, "diagnoses_icd")
                     if row["icd_version"] == "10" and row["subject_id"] not in cases})
    controls = set(random.Random(args.seed).sample(others, min(args.controls, len(others))))
    group = {subject: "case" for subject in cases} | {subject: "control" for subject in controls}

    with (args.out / "controls.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["subject_id"])
        writer.writerows([subject] for subject in sorted(controls))

    rows_total: Counter[str] = Counter()
    rows_kept: Counter[str] = Counter()
    numeric: Counter[str] = Counter()
    subjects: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    with_labs: dict[str, set[str]] = defaultdict(set)
    total = kept = 0

    source = table_path(args.hosp, "labevents")
    opener = gzip.open if source.suffix == ".gz" else open
    with (
        opener(source, "rt", encoding="utf-8", newline="") as src,
        gzip.open(args.out / "labs.csv.gz", "wt", encoding="utf-8", newline="", compresslevel=5) as dst,
    ):
        reader = csv.reader(src)
        header = next(reader)
        index = [header.index(name) for name in KEEP]
        subject_at, item_at, num_at, value_at = (header.index(name) for name in
                                                 ("subject_id", "itemid", "valuenum", "value"))
        writer = csv.writer(dst)
        writer.writerow(KEEP)
        for row in reader:
            total += 1
            item = row[item_at]
            rows_total[item] += 1
            kind = group.get(row[subject_at])
            if kind and (row[num_at] or row[value_at].strip() not in ("", "___")):
                kept += 1
                rows_kept[item] += 1
                if row[num_at]:
                    numeric[item] += 1
                subjects[item][kind].add(row[subject_at])
                with_labs[kind].add(row[subject_at])
                writer.writerow([row[i] for i in index])
            if total % 10_000_000 == 0:
                print(f"{total:,} rows, {kept:,} kept, {round(time.monotonic() - started)}s", flush=True)

    labels = {row["itemid"]: row for row in read_table(args.hosp, "d_labitems")}
    items = sorted(
        rows_total,
        key=lambda item: (-len(subjects[item]["case"]), -rows_total[item]),
    )
    n_cases, n_controls = len(with_labs["case"]), len(with_labs["control"])
    with (args.out / "lab_items.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["itemid", "label", "fluid", "category", "rows_total", "rows_kept",
                         "numeric_share", "case_patients", "case_coverage",
                         "control_patients", "control_coverage"])
        for item in items:
            info = labels.get(item, {})
            cases_n, controls_n = len(subjects[item]["case"]), len(subjects[item]["control"])
            writer.writerow([
                item, info.get("label", ""), info.get("fluid", ""), info.get("category", ""),
                rows_total[item], rows_kept[item],
                round(numeric[item] / rows_kept[item], 3) if rows_kept[item] else 0,
                cases_n, round(cases_n / n_cases, 3) if n_cases else 0,
                controls_n, round(controls_n / n_controls, 3) if n_controls else 0,
            ])

    case_coverage = [len(subjects[item]["case"]) / n_cases for item in items] if n_cases else []
    summary = {
        "rows_total": total,
        "rows_kept": kept,
        "items_total": len(rows_total),
        "case_patients": len(cases),
        "case_patients_with_labs": n_cases,
        "control_patients": len(controls),
        "control_patients_with_labs": n_controls,
        "seed": args.seed,
        "items_by_case_coverage": {
            f">={share}": sum(1 for value in case_coverage if value >= share)
            for share in (0.1, 0.25, 0.5, 0.75, 0.9)
        },
        "seconds": round(time.monotonic() - started),
    }
    (args.out / "labs_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
