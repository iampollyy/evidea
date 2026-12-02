import argparse
import csv
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

from evidea_ml.mimic import read_table


def icd_prefixes(value: str) -> list[str]:
    return [code.split(":")[0].replace(".", "") for code in value.split("|") if code]


def match(code: str, prefixes: dict[str, list[str]]) -> set[str]:
    return {orpha for size in range(3, len(code) + 1) for orpha in prefixes.get(code[:size], [])}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--hosp", type=Path, required=True)
    parser.add_argument("--selected", type=Path, default=Path("data/processed/selected_diseases.csv"))
    parser.add_argument("--out", type=Path, default=Path("data/mimic"))
    parser.add_argument("--min-patients", type=int, default=10)
    args = parser.parse_args()
    started = time.monotonic()

    with args.selected.open(encoding="utf-8") as handle:
        selected = list(csv.DictReader(handle))
    names = {row["orpha_code"]: row["name"] for row in selected}
    exact: dict[str, list[str]] = defaultdict(list)
    broad: dict[str, list[str]] = defaultdict(list)
    for row in selected:
        for prefix in icd_prefixes(row["icd10_exact"]):
            exact[prefix].append(row["orpha_code"])
        for prefix in icd_prefixes(row["icd10_all"]):
            broad[prefix].append(row["orpha_code"])

    labels: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    broad_subjects: dict[str, set[str]] = defaultdict(set)
    versions: dict[str, set[str]] = defaultdict(set)
    for row in read_table(args.hosp, "diagnoses_icd"):
        versions[row["hadm_id"]].add(row["icd_version"])
        if row["icd_version"] != "10":
            continue
        code = row["icd_code"].strip()
        for orpha in match(code, exact):
            labels[(row["subject_id"], row["hadm_id"], orpha)].add("icd_exact")
        for orpha in match(code, broad):
            broad_subjects[orpha].add(row["subject_id"])

    note_path = args.out / "note_matches.csv"
    if note_path.exists():
        with note_path.open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                if row["ambiguous"] == "False":
                    labels[(row["subject_id"], row["hadm_id"], row["orpha_code"])].add("note")

    patients = {row["subject_id"]: row for row in read_table(args.hosp, "patients")}

    with (args.out / "cohort.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["subject_id", "hadm_id", "orpha_code", "sources", "gender", "anchor_age"])
        for (subject, hadm, orpha), sources in sorted(labels.items()):
            person = patients.get(subject, {})
            writer.writerow(
                [subject, hadm, orpha, "|".join(sorted(sources)), person.get("gender", ""), person.get("anchor_age", "")]
            )

    by_source: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for (subject, _, orpha), sources in labels.items():
        by_source[orpha]["any"].add(subject)
        for source in sources:
            by_source[orpha][source].add(subject)
        if len(sources) == 2:
            by_source[orpha]["both"].add(subject)

    counts = sorted(
        (
            (
                orpha,
                names[orpha],
                len(by_source[orpha]["icd_exact"]),
                len(by_source[orpha]["note"]),
                len(by_source[orpha]["both"]),
                len(by_source[orpha]["any"]),
                len(broad_subjects[orpha]),
            )
            for orpha in names
        ),
        key=lambda item: (-item[5], -item[6]),
    )
    with (args.out / "icd_counts.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["orpha_code", "name", "icd_exact", "note", "both", "any", "icd_broad"])
        writer.writerows(counts)

    admission_versions = Counter("+".join(sorted(v)) for v in versions.values())
    cohort_subjects = {subject for subject, _, _ in labels}
    genders = Counter(patients.get(s, {}).get("gender", "?") for s in cohort_subjects)
    summary = {
        "admissions_by_icd_version": dict(admission_versions),
        "patients_labelled": len(cohort_subjects),
        "patients_by_source": {
            source: len({s for (s, _, _), src in labels.items() if source in src})
            for source in ("icd_exact", "note")
        },
        "diseases_with_patients": {
            f">={n}": sum(1 for item in counts if item[5] >= n) for n in (1, 5, 10, 30, 100)
        },
        "validation_diseases": [item[0] for item in counts if item[5] >= args.min_patients],
        "cohort_gender": dict(genders),
        "seconds": round(time.monotonic() - started),
    }
    (args.out / "icd_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "validation_diseases"}, indent=2))
    print(f"{'exact':>6} {'note':>5} {'both':>5} {'any':>5} {'broad':>6}")
    for orpha, name, icd, note, both, total, wide in counts:
        if total or wide:
            print(f"{icd:6d} {note:5d} {both:5d} {total:5d} {wide:6d}  {orpha:12s} {name}")


if __name__ == "__main__":
    main()
