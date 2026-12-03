import argparse
import csv
import gzip
import json
import re
import time
from collections import defaultdict
from pathlib import Path

from evidea_ml.orphadata import read_synonyms

SECTION = re.compile(
    r"discharge diagnos[ie]s\s*:(.*?)(?=\n\s*discharge (?:condition|instructions|disposition)\s*:|\Z)",
    re.IGNORECASE | re.DOTALL,
)
TYPE_SUFFIX = re.compile(r"\s+(?:type|form)\s+\w+$")
EPONYM = re.compile(r"^(\w+) (disease|syndrome)\b")
MIN_TERM_LENGTH = 6


def normalize(text: str) -> str:
    text = text.lower().replace("’", "'").replace("-", " ").replace(",", " ")
    return re.sub(r"\s+", " ", text).strip()


def variants(term: str) -> set[str]:
    if term.isupper() and " " not in term:
        return set()
    base = normalize(term)
    result = {base}
    stem = TYPE_SUFFIX.sub("", base)
    if stem != base:
        result.add(stem)
    for value in result.copy():
        match = EPONYM.match(value)
        if match and not match.group(1).endswith("s"):
            result.add(f"{match.group(1)}'s {value[len(match.group(1)) + 1:]}")
    return {value for value in result if len(value) >= MIN_TERM_LENGTH}


def build_terms(codes: list[str], synonyms: dict[str, list[str]]) -> dict[str, set[str]]:
    terms: dict[str, set[str]] = defaultdict(set)
    for code in codes:
        for name in synonyms.get(code, []):
            for value in variants(name):
                terms[value].add(code)
    return terms


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--notes", type=Path, required=True)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--selected", type=Path, default=Path("data/processed/selected_diseases.csv"))
    parser.add_argument("--out", type=Path, default=Path("data/mimic"))
    args = parser.parse_args()

    with args.selected.open(encoding="utf-8") as handle:
        selected = {row["orpha_code"]: row["name"] for row in csv.DictReader(handle)}
    synonyms = read_synonyms(args.raw / "en_product1.xml")
    terms = build_terms([code.removeprefix("ORPHA:") for code in selected], synonyms)
    pattern = re.compile(
        r"(?<![a-z])(" + "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True)) + r")(?![a-z])"
    )

    csv.field_size_limit(2**31 - 1)
    args.out.mkdir(parents=True, exist_ok=True)
    notes_total = notes_with_section = 0
    subjects: dict[str, set[str]] = defaultdict(set)
    admissions: dict[str, set[str]] = defaultdict(set)
    started = time.monotonic()

    with gzip.open(args.notes / "discharge.csv.gz", "rt", encoding="utf-8", newline="") as source, (
        args.out / "note_matches.csv"
    ).open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["note_id", "subject_id", "hadm_id", "orpha_code", "term", "ambiguous"])
        for row in csv.DictReader(source):
            notes_total += 1
            section = SECTION.search(row["text"])
            if not section:
                continue
            notes_with_section += 1
            for term in set(pattern.findall(normalize(section.group(1)))):
                codes = terms[term]
                for code in codes:
                    orpha = f"ORPHA:{code}"
                    if len(codes) == 1:
                        subjects[orpha].add(row["subject_id"])
                        admissions[orpha].add(row["hadm_id"])
                    writer.writerow(
                        [row["note_id"], row["subject_id"], row["hadm_id"], orpha, term, len(codes) > 1]
                    )

    counts = sorted(
        ((code, name, len(subjects[code]), len(admissions[code])) for code, name in selected.items()),
        key=lambda item: -item[2],
    )
    with (args.out / "note_counts.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["orpha_code", "name", "patients", "admissions"])
        writer.writerows(counts)

    summary = {
        "notes_total": notes_total,
        "notes_with_diagnosis_section": notes_with_section,
        "search_terms": len(terms),
        "diseases_with_patients": {
            f">={n}": sum(1 for item in counts if item[2] >= n) for n in (1, 5, 10, 30, 100)
        },
        "patients_with_any_selected_disease": len(set().union(*subjects.values())) if subjects else 0,
        "seconds": round(time.monotonic() - started),
    }
    (args.out / "note_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    for code, name, patients, hadm in counts:
        if patients:
            print(f"{patients:6d} {hadm:6d}  {code:12s} {name}")


if __name__ == "__main__":
    main()
