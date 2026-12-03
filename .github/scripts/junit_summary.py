import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def totals(path: Path) -> dict[str, float]:
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    result = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0, "time": 0.0}
    for suite in suites:
        for key in ("tests", "failures", "errors", "skipped"):
            result[key] += int(suite.get(key, 0))
        result["time"] += float(suite.get("time", 0))
    return result


def main() -> None:
    title, report = sys.argv[1], Path(sys.argv[2])
    lines = [f"### {title}", ""]
    if not report.exists():
        lines.append(f"No test report found at `{report}`.")
    else:
        t = totals(report)
        failed = int(t["failures"] + t["errors"])
        passed = int(t["tests"]) - failed - int(t["skipped"])
        status = "failed" if failed else "passed"
        lines += [
            "| Status | Total | Passed | Failed | Skipped | Time |",
            "| :-- | --: | --: | --: | --: | --: |",
            f"| {status} | {int(t['tests'])} | {passed} | {failed} | {int(t['skipped'])} "
            f"| {t['time']:.1f}s |",
        ]
    lines.append("")
    text = "\n".join(lines) + "\n"
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(text)
    print(text)


if __name__ == "__main__":
    main()
