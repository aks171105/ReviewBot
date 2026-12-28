"""Fetch changed files as data and independently reproduce diagnostics."""

import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from reviewbot.config import Settings
from reviewbot.diff_parser import FileDiff, exclusion_reason, parse_unified_diff
from reviewbot.models import AnalysisArtifact, EvidenceScore, PytestReport, ReviewReport, ValidatedSuggestion
from reviewbot.paths import safe_join
from reviewbot.prompt import build_user_prompt
from reviewbot.providers import GeminiLLM, MockLLM
from reviewbot.redaction import redact
from reviewbot.static_analysis import analyze_tree, extract_context, mark_introduced
from reviewbot.validation import classify


def git(*args: str) -> str:
    executable = shutil.which("git")
    if not executable:
        raise FileNotFoundError("git")
    return subprocess.check_output([executable, *args], timeout=30).decode("utf8")


def local_changes(base: str, head: str):
    revisions = [
        git("rev-parse", "--verify", "--end-of-options", rev + "^{commit}").strip() for rev in (base, head)
    ]
    return (
        *revisions,
        parse_unified_diff(git("diff", "--no-ext-diff", "--no-textconv", *revisions, "--", "*.py")),
    )


def eligible(path: str) -> bool:
    return (
        bool(re.fullmatch(r"[\w./ -]+\.py", path))
        and all(
            x
            and x not in {".", ".."}
            and not x.endswith((" ", "."))
            and not re.fullmatch(r"(?i)(aux|nul|prn|con|com\d|lpt\d)(\..*)?", x)
            for x in path.split("/")
        )
        and not re.search(r"(?i)(credentials|secrets?|settings|tokens?|\.env|private_key)", path)
    )


def scan(s: Settings, r: ReviewReport, files: list[FileDiff], fetch) -> tuple[dict, dict]:
    sources = {}
    patches = {}
    with TemporaryDirectory() as tmp:
        base, head = [Path(tmp) / x for x in ("base", "head")]
        base.mkdir()
        head.mkdir()
        for f in files:
            path = f.path
            old = f.old_path or path
            if (
                f.status == "removed"
                or f.binary
                or not eligible(path)
                or not eligible(old)
                or exclusion_reason(path, s.max_file_bytes)
                or exclusion_reason(old, s.max_file_bytes)
            ):
                continue
            if len(sources) >= s.max_files:
                break
            text = fetch(path, r.head_sha)
            previous = "" if f.status == "added" else fetch(old, r.base_sha)
            if (
                text is None
                or previous is None
                or any(
                    len(t.encode()) > s.max_file_bytes
                    or "\x00" in t
                    or "PRIVATE KEY-----" in t
                    or redact(t, [s.github_token, s.gemini_api_key]) != t
                    for t in [text, previous, f.patch or ""]
                )
            ):
                r.limitations.append("Skipped unavailable, oversized or sensitive content.")
                continue
            for root, value in [(head, text), (base, previous)]:
                target = safe_join(root, path)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(value, encoding="utf8")
            lines = text.splitlines()
            if any(
                x.new_line and (x.new_line > len(lines) or lines[x.new_line - 1] != x.text)
                for h in f.hunks
                for x in h.lines
            ):
                f.truncated = True
            if not f.hunks:
                f.truncated = True
            sources[path] = text
            patches[path] = f
        after, before = [analyze_tree(root, timeout=s.tool_timeout_seconds) for root in (head, base)]
        for new, old_run in zip(after, before, strict=True):
            if new.status == old_run.status == "success":
                new.findings = mark_introduced(new.findings, old_run.findings)
        r.analysis = AnalysisArtifact(
            base_sha=r.base_sha,
            head_sha=r.head_sha,
            ruff=after[0],
            bandit=after[1],
            ast_analysis=after[2],
            pytest=PytestReport(status="not_run", source="unavailable"),
            baseline_compared=all(run.status == "success" for run in (*before, *after)),
        )
    r.files_reviewed = len(sources)
    if len(files) > len(sources):
        r.limitations.append("Some changed files excluded or beyond limit.")
    if any(f.truncated for f in patches.values()):
        r.limitations.append("Incomplete patches restricted to human review.")
    return sources, patches


def generate(
    s: Settings, r: ReviewReport, provider: MockLLM | GeminiLLM, sources: dict, patches: dict
) -> None:
    a = r.analysis
    diff = "\n".join(f"{p}\n{f.patch or ''}" for p, f in patches.items())
    context = "\n".join(
        p + "\n" + (extract_context(t, min(patches[p].added_lines(), default=1)) or t)[:3000]
        for p, t in sources.items()
    )
    prompt = build_user_prompt(
        diff_text=diff[:16000],
        file_context=context[:8000],
        analysis=a,
        pr_text="",
        max_chars=s.max_patch_chars,
        secrets=[s.github_token, s.gemini_api_key],
    )
    result = provider.generate(f"At most {s.max_suggestions} suggestions.\n" + prompt)
    r.provider, r.model, r.live_llm, r.model_version = (
        result.provider,
        result.model,
        result.live,
        result.version,
    )
    r.status = "ok"
    seen = set()
    if len(result.suggestions) + len(result.schema_errors) > s.max_suggestions:
        r.status = "over_limit"
    for item in result.suggestions:
        r.suggestions.append(
            classify(item, sources, patches, a, seen, s.verified_min_score, s.low_model_confidence)
        )
    for reason in result.schema_errors:
        r.suggestions.append(
            ValidatedSuggestion(classification="REJECTED", score=EvidenceScore(score=0), reasons=[reason])
        )
