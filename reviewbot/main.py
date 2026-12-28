"""CLI defaults to read-only analysis."""

import argparse
import hashlib
import json
import logging
import os
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

from reviewbot import PROMPT_VERSION, __version__
from reviewbot.analysis_io import load_analysis, save_analysis
from reviewbot.config import Settings, resolve_model
from reviewbot.errors import ConfigurationError, LLMResponseError, QuotaExhaustedError
from reviewbot.github_client import GitHubClient
from reviewbot.logging_config import configure_logging
from reviewbot.models import ReviewReport
from reviewbot.pipeline import generate, git, local_changes, scan
from reviewbot.providers import GeminiLLM, MockLLM
from reviewbot.publish import publish
from reviewbot.redaction import redact


def options() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo")
    parser.add_argument("--pr", type=int)
    parser.add_argument("--local-diff", action="store_true")
    parser.add_argument("--base", default="main")
    parser.add_argument("--head", default="HEAD")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--publish", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    parser.add_argument("--analysis", type=Path)
    parser.add_argument("--output", type=Path, default=Path("reports"))
    parser.add_argument("--mock", type=Path)
    parser.add_argument("--static-only", action="store_true")
    parser.add_argument("--max-files", type=int, default=10, choices=range(1, 51))
    parser.add_argument("--max-bytes", type=int, default=200000)
    parser.add_argument("--max-suggestions", type=int, choices=range(1, 31), default=10)
    parser.add_argument("--threshold", type=int, choices=range(101), default=75)
    parser.add_argument("--min-confidence", type=float, default=0.65)
    parser.add_argument("--model", default=os.getenv("GEMINI_MODEL"))
    return parser.parse_args()


def execute(args: argparse.Namespace, *, github_token: str | None = None) -> ReviewReport:
    import re

    if not 0 <= args.min_confidence <= 1 or not 0 < args.max_bytes <= 500000:
        raise ConfigurationError("Invalid limits")
    s = Settings(
        repo=args.repo,
        pr_number=args.pr,
        dry_run=not args.publish,
        max_file_bytes=args.max_bytes,
        max_files=args.max_files,
        max_suggestions=args.max_suggestions,
        verified_min_score=args.threshold,
        low_model_confidence=args.min_confidence,
        github_token=github_token or os.getenv("GITHUB_TOKEN"),
        gemini_api_key=os.getenv("GEMINI_API_KEY"),
    )
    r = ReviewReport(
        review_date=datetime.now(UTC).isoformat(),
        reviewbot_version=__version__,
        prompt_version=PROMPT_VERSION,
        provider="none",
        status="static_only",
        dry_run=s.dry_run,
        repository=args.repo,
        pull_request=args.pr,
    )
    if args.local_diff:
        if args.publish or args.repo or args.pr:
            raise ConfigurationError("Local mode is read only")
        r.base_sha, r.head_sha, files = local_changes(args.base, args.head)
        private = True

        def fetch(path, sha):
            return git("show", sha + ":" + path)
    else:
        if not re.fullmatch(r"[\w-]+/[\w-][\w.-]*", args.repo or "") or not args.pr or args.pr < 1:
            raise ConfigurationError("Supply --repo OWNER/REPO --pr NUMBER")
        c = GitHubClient(s.github_token)
        target = (*args.repo.split("/"), args.pr)
        pr = c.get_pull_request(*target)
        r.base_sha, r.head_sha, r.pr_url = pr.base_sha, pr.head_sha, pr.html_url
        private = pr.private
        if args.publish and (
            args.mock
            or os.getenv("REVIEWBOT_PUBLISH_REPO") != args.repo
            or pr.head_repo_full_name != args.repo
            or not s.github_token
        ):
            raise ConfigurationError("Publishing disabled")
        if any(
            os.getenv(k) and os.getenv(k) != v
            for k, v in [("EXPECTED_HEAD", r.head_sha), ("EXPECTED_BASE", r.base_sha)]
        ):
            raise ConfigurationError("Stale request")
        files = c.get_changed_files(*target)

        def fetch(path, sha):
            return c.get_file_text(*target[:2], path, sha)

    sources, patches = scan(s, r, files, fetch)
    if args.analysis:
        a = load_analysis(args.analysis)
        if (a.head_sha, a.base_sha) != (r.head_sha, r.base_sha):
            raise ConfigurationError("Artifact revision mismatch")
        if a.pytest.status in {"passed", "failed"}:
            if (
                "demo/pricing.py" not in sources
                or not a.base_tests
                or a.tested_digest != hashlib.sha256(sources["demo/pricing.py"].encode()).hexdigest()
            ):
                r.limitations.append("Tested demo source missing or different from reviewed content.")
                a.pytest.status = "not_run"
                a.pytest.failures = []
            else:
                r.analysis.tested_digest = a.tested_digest
        r.analysis.pytest = a.pytest
        r.analysis.pytest.source = "analysis_artifact"
        r.analysis.base_tests = a.base_tests
    args.output.mkdir(parents=True, exist_ok=True)
    if sources and not args.static_only:
        try:
            if args.mock:
                generate(s, r, MockLLM(raw=args.mock.read_text(encoding="utf8")), sources, patches)
            elif not s.gemini_api_key:
                r.status = "missing_key"
            elif os.getenv("REVIEWBOT_FREE_TIER") != "confirmed" or (
                private and os.getenv("REVIEWBOT_ALLOW_PRIVATE") != "yes"
            ):
                r.status = "consent_required"
            else:
                generate(
                    s,
                    r,
                    GeminiLLM(
                        s.gemini_api_key,
                        resolve_model(args.model),
                        timeout_ms=s.llm_timeout_ms,
                        max_output_tokens=s.max_output_tokens,
                        max_attempts=1,
                    ),
                    sources,
                    patches,
                )
        except QuotaExhaustedError:
            r.status = "quota_exhausted"
        except LLMResponseError as exc:
            r.status = "provider_error"
            r.message = str(exc)

    def clean(value):
        if isinstance(value, str):
            return redact(value, [s.gemini_api_key, s.github_token])
        if isinstance(value, list):
            return list(map(clean, value))
        if isinstance(value, dict):
            return {k: clean(v) for k, v in value.items()}
        return value

    r = ReviewReport.model_validate(clean(r.model_dump()))
    save_analysis(args.output / "analysis.json", r.analysis)
    (args.output / "review.json").write_text(r.model_dump_json(indent=2), encoding="utf8")
    if args.publish and publish(c, r):
        print("Submitted COMMENT review")
    return r


def main() -> int:
    configure_logging()
    if not os.getenv("GITHUB_ACTIONS"):
        load_dotenv(Path(".env"), interpolate=False)
    try:
        r = execute(options())
        print(
            json.dumps(dict(status=r.status, provider=r.provider, files=r.files_reviewed, counts=r.counts()))
        )
        return int(r.status in {"provider_error", "over_limit"})
    except Exception as exc:
        logging.getLogger("reviewbot").error("Review stopped (%s)", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
