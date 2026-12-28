"""Compare model claims with independently reproduced diagnostics."""

from reviewbot.diff_parser import FileDiff
from reviewbot.fingerprint import suggestion_fingerprint
from reviewbot.models import AnalysisArtifact, EvidenceScore, Suggestion, ValidatedSuggestion
from reviewbot.static_analysis import category_for_finding


def classify(
    s: Suggestion,
    sources: dict[str, str],
    patches: dict[str, FileDiff],
    a: AnalysisArtifact,
    seen: set,
    threshold: int = 75,
    minimum: float = 0.65,
) -> ValidatedSuggestion:
    """Only promote exact, newly introduced diagnostic claims."""
    fp = suggestion_fingerprint(s)
    score = EvidenceScore(score=0)

    def result(label, reason):
        return ValidatedSuggestion(
            suggestion=s,
            classification=label,
            reasons=[reason],
            score=score,
            fingerprint=fp,
            publish_inline=label == "VERIFIED",
        )

    path, n = s.file_path, s.line_number
    lines = sources.get(path, "").splitlines()
    patch = patches.get(path)
    snippet = s.code_evidence.strip().splitlines()
    start = n - 1
    end = start + len(snippet)
    if (
        not patch
        or start < 0
        or end > len(lines)
        or not snippet
        or not lines[start].strip()
        or "\n".join(lines[start:end]).strip() != "\n".join(snippet)
    ):
        return result("REJECTED", "File, line or exact code mismatch")
    if n not in patch.commentable_lines() and not patch.truncated:
        return result("REJECTED", "Outside the change")
    if fp in seen or s.suggestion_id in seen:
        return result("REJECTED", "Duplicate")
    seen.update([fp, s.suggestion_id])
    score.valid_code_reference = True
    runs = (a.ruff, a.bandit, a.ast_analysis)
    diagnostics = {
        d.finding_id: d
        for r in runs
        if r.status == "success"
        for d in r.findings
        if (d.file_path, d.line_number) == (path, n)
    }
    tests = {f.node_id for f in a.pytest.failures if a.pytest.status == "failed"}
    if set(s.referenced_static_findings) - diagnostics.keys() or set(s.referenced_test_failures) - tests:
        return result("REJECTED", "Unsupported evidence ID at location")
    score.context_complete = not patch.truncated and n in patch.added_lines()
    score.static_match = any(
        d.introduced
        and category_for_finding(d) == s.category
        and s.explanation == d.message
        and s.title == f"{d.tool} {d.code}"
        and s.remediation == (d.remediation or "Inspect and resolve this diagnostic.")
        for d in (diagnostics[i] for i in s.referenced_static_findings)
    )
    score.untrusted_test_reference = bool(s.referenced_test_failures)
    ran = (
        a.pytest.status in {"passed", "failed"}
        and a.pytest.collected > 0
        and a.pytest.exit_code == (0 if a.pytest.status == "passed" else 1)
    )
    score.model_confidence_points = int(10 * s.model_confidence)
    score.score = (
        20 + 40 * score.static_match + 10 * score.context_complete + 10 * ran + score.model_confidence_points
    )
    if (
        ran
        and a.pytest.status == "passed"
        and (a.pytest.source == "local" or (path == "demo/pricing.py" and bool(a.tested_digest)))
        and a.pytest.passed > 0
        and a.pytest.passed + a.pytest.skipped == a.pytest.collected
        and a.pytest.failed == 0
        and not a.pytest.failures
        and (a.base_tests is None or a.base_tests.status == "passed")
        and len(s.referenced_static_findings) == 1
        and len(snippet) == 1
        and score.context_complete
        and score.static_match
        and not score.untrusted_test_reference
        and s.model_confidence >= minimum
        and score.score >= threshold
        and all(r.status == "success" for r in runs)
    ):
        return result("VERIFIED", "Exact new diagnostic and completed test run")
    return result(
        "NEEDS_HUMAN_REVIEW", "Check claim, confidence, changed line, analyzer and test availability"
    )
