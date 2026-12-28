"""Review one frozen public candidate in read-only mode."""

import argparse
import csv
import os
import sys
from pathlib import Path

from evaluation.auth import evaluation_token
from reviewbot.errors import GitHubAuthError, GitHubRateLimitError
from reviewbot.main import execute, options


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("number", type=int)
    parser.add_argument("--static-only", action="store_true")
    parser.add_argument("--stage", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    with Path("evaluation/external.csv").open() as stream:
        row = next(r for r in csv.DictReader(stream) if int(r["pr"]) == args.number)
    directory = Path("evaluation/data/external") / row["pr"]
    if args.static_only:
        directory = Path("reports/preflight") / row["pr"]
    elif args.stage:
        directory = args.stage
    if (directory / "review.json").exists():
        raise SystemExit("Existing review preserved")
    os.environ.update(EXPECTED_BASE=row["base"], EXPECTED_HEAD=row["head"])
    sys.argv = [
        "review",
        "--dry-run",
        "--repo",
        row["repository"],
        "--pr",
        row["pr"],
        "--output",
        str(directory),
    ]
    from dotenv import load_dotenv

    load_dotenv(Path(".env"), interpolate=False)
    if args.static_only:
        sys.argv.append("--static-only")
    token = evaluation_token()
    if not args.static_only and (
        not os.getenv("GEMINI_API_KEY") or os.getenv("REVIEWBOT_FREE_TIER") != "confirmed"
    ):
        raise SystemExit("Check GEMINI_API_KEY and confirm free-tier access before starting a live review.")
    try:
        result = execute(options(), github_token=token)
    except GitHubRateLimitError:
        hint = "Check gh api rate_limit and wait for reset." if token else "Run gh auth login first."
        raise SystemExit(f"GitHub rate limit reached. {hint}") from None
    except GitHubAuthError:
        raise SystemExit("GitHub authentication failed. Check gh auth status and token overrides.") from None
    print(result.status, result.counts())


if __name__ == "__main__":
    main()
