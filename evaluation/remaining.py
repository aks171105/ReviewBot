"""Run pending frozen public reviews serially, stopping on any API failure."""

import csv
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluation.evaluate import evaluate
from reviewbot.models import ReviewReport


def remaining() -> None:
    root = Path("evaluation/data")
    root.mkdir(exist_ok=True, parents=True)
    with Path("evaluation/external.csv").open(encoding="utf8") as stream:
        numbers = [row["pr"] for row in csv.DictReader(stream)]
    for number in numbers:
        if not re.fullmatch("[1-9][0-9]*", number):
            raise SystemExit("Invalid PR number")
        destination = root / "external" / number
        if (destination / "review.json").exists():
            continue
        print(f"Reviewing #{number}", flush=True)
        with TemporaryDirectory(dir=root, prefix="attempt-") as temp:
            attempt = Path(temp)
            subprocess.run(
                [sys.executable, "-m", "evaluation.review", number, "--stage", temp],
                check=True,
            )
            report = ReviewReport.model_validate_json((attempt / "review.json").read_bytes())
            if report.status not in {"ok", "static_only"} or (report.live_llm and not report.model_version):
                archive = root / "failures" / number / attempt.name
                archive.parent.mkdir(parents=True, exist_ok=True)
                attempt.rename(archive)
                raise SystemExit(f"Stopped on #{number} ({report.status}). See {archive}")
            destination.parent.mkdir(exist_ok=True)
            attempt.rename(destination)
        evaluate(root)
    print(evaluate(root)["all"])


if __name__ == "__main__":
    remaining()
