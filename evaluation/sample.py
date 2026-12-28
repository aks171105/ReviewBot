"""Freeze reproducible public PR candidates without running code or calling an LLM."""

import csv
from pathlib import Path

from reviewbot.diff_parser import exclusion_reason
from reviewbot.errors import GitHubRateLimitError
from reviewbot.github_client import GitHubClient
from reviewbot.models import ReviewReport
from reviewbot.pipeline import eligible


def freeze(path: Path):
    from evaluation.auth import evaluation_token

    client = GitHubClient(evaluation_token(), max_retries=1)
    repo = "psf/requests"
    res = client.session.get(
        f"https://api.github.com/repos/{repo}/pulls",
        params={"state": "closed", "per_page": 100, "sort": "created", "direction": "desc"},
        timeout=20,
    )
    res.raise_for_status()
    existing = []
    if path.exists():
        with path.open(encoding="utf8") as stream:
            existing = [int(row["pr"]) for row in csv.DictReader(stream)]
    excluded = 0
    for number in existing:
        file = path.parent / "data" / "external" / str(number) / "review.json"
        if file.exists():
            report = ReviewReport.model_validate_json(file.read_bytes())
            if (
                report.status == "static_only"
                and not report.live_llm
                and not report.files_reviewed
                and not report.suggestions
            ):
                excluded += 1
    target = 12 + excluded
    with path.open("a", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        if not existing:
            writer.writerow(["repository", "pr", "url", "base", "head"])
        count = len(existing)
        for p in res.json():
            n = p["number"]
            if count >= target:
                break
            if n >= min(existing, default=7672) or not p["head"]["repo"] or p["head"]["repo"]["private"]:
                continue
            try:
                files = client.get_changed_files("psf", "requests", n)
            except GitHubRateLimitError:
                print("GitHub limit reached. Resume later.")
                break
            if not any(
                f.patch
                and f.status != "removed"
                and eligible(f.path)
                and not exclusion_reason(f.path, 200000)
                for f in files
            ):
                continue
            writer.writerow([repo, n, p["html_url"], p["base"]["sha"], p["head"]["sha"]])
            count += 1
            if count >= target:
                break
    print(count, "external candidates")


if __name__ == "__main__":
    freeze(Path("evaluation/external.csv"))
