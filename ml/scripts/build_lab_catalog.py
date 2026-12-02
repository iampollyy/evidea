import argparse
import csv
import sys
from pathlib import Path

from evidea_ml.lab_mapping import load_mapping, load_panels, validate


def sql_text(value: str) -> str:
    return "NULL" if not value else "'" + value.replace("'", "''") + "'"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--feature-items", type=Path, default=Path("data/mimic/feature_items.csv"))
    parser.add_argument("--out", type=Path, default=Path("../backend/db/seeds/lab_catalog.sql"))
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    panels = load_panels()
    mapping = load_mapping()
    errors = validate(mapping, panels)

    if args.feature_items.exists():
        with args.feature_items.open(encoding="utf-8") as handle:
            features = {row["itemid"]: row["label"] for row in csv.DictReader(handle)}
        mapped = {m.itemid for m in mapping}
        errors += [f"feature item {i} ({label}) is not mapped"
                   for i, label in features.items() if i not in mapped]
        print(f"{len(features)} feature items, {len(mapped & features.keys())} mapped, "
              f"{len(mapped - features.keys())} mapped but not used by the model")
    else:
        print(f"{args.feature_items} not found, skipped the feature item check")

    if errors:
        print("\n".join(errors))
        sys.exit(1)

    categories = {p.category: p.category_name for p in panels.values()}
    used_panels = [p for p in panels.values() if any(m.panel == p.code for m in mapping)]
    lines = ["BEGIN;", "", "INSERT INTO lab_categories (code, name) VALUES"]
    lines.append(",\n".join(f"    ({sql_text(c)}, {sql_text(n)})" for c, n in categories.items()))
    lines += ["ON CONFLICT (code) DO NOTHING;", "",
              "INSERT INTO lab_panels (category_id, code, name)",
              "SELECT c.category_id, p.code, p.name",
              "FROM (VALUES"]
    lines.append(",\n".join(f"    ({sql_text(p.category)}, {sql_text(p.code)}, {sql_text(p.name)})"
                            for p in used_panels))
    lines += [") AS p (category, code, name)",
              "JOIN lab_categories c ON c.code = p.category",
              "ON CONFLICT (code) DO NOTHING;", "",
              "INSERT INTO lab_analytes (panel_id, code, name, unit, data_type)",
              "SELECT lp.panel_id, a.code, a.name, a.unit, 'numeric'",
              "FROM (VALUES"]
    lines.append(",\n".join(
        f"    ({sql_text(m.panel)}, {sql_text(m.code)}, {sql_text(m.name)}, {sql_text(m.unit)})"
        for m in mapping))
    lines += [") AS a (panel, code, name, unit)",
              "JOIN lab_panels lp ON lp.code = a.panel",
              "ON CONFLICT (code) DO NOTHING;", "", "COMMIT;", ""]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(mapping)} analytes in {len(used_panels)} panels written to {args.out}")


if __name__ == "__main__":
    main()
