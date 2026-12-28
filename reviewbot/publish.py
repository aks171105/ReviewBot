"""One comment-only review per commit."""

from reviewbot.errors import StalePullRequestError
from reviewbot.github_client import GitHubClient
from reviewbot.models import ReviewReport
from reviewbot.redaction import redact


def literal(value: str) -> str:
    return "    " + redact(" ".join(value.split())).replace("@", "＠")[:1200]


def publish(client: GitHubClient, r: ReviewReport) -> bool:
    if r.dry_run or not r.live_llm or r.status != "ok" or not r.analysis:
        return False
    args = (*r.repository.split("/"), r.pull_request)
    marker = f"<!-- reviewbot-summary:{r.head_sha} -->"
    if any(marker in (v.get("body") or "") for v in client.list_reviews(*args)):
        return False
    existing = " ".join(
        c["body"] for c in client.list_review_comments(*args) if c.get("commit_id") == r.head_sha
    )
    a = r.analysis
    counts = r.counts()
    body = [
        marker,
        "## ReviewBot",
        (
            f"Files reviewed: {r.files_reviewed} · Suggestions: {counts['total']} · "
            f"Verified: {counts['verified']} · Needs human review: {counts['needs_human_review']} · "
            f"Rejected: {counts['rejected']}"
        ),
        ", ".join(
            f"{run.tool} {run.status} ({len(run.findings)})" for run in [a.ruff, a.bandit, a.ast_analysis]
        ),
        f"pytest {a.pytest.status}, {a.pytest.failed} failures. Tests cannot prove correctness. Only selected files scanned.",
        *r.limitations,
        "### Needs human review",
        "",
    ]
    comments = []
    if not counts["needs_human_review"]:
        body.append("No suggestions queued for manual review.")
    for item in r.suggestions:
        s = item.suggestion
        if item.classification == "NEEDS_HUMAN_REVIEW":
            body.append(literal(f"{s.file_path}:{s.line_number} {s.title} — {s.explanation}"))
        if item.classification == "VERIFIED" and item.publish_inline and item.fingerprint not in existing:
            message = (
                f"**VERIFIED · {s.severity} (model severity)**\n\n"
                + "\n".join(map(literal, [s.title, s.explanation, s.code_evidence, s.remediation]))
                + f"\n\n<!-- reviewbot-fingerprint:{item.fingerprint} -->"
            )
            comments.append(dict(path=s.file_path, line=s.line_number, side="RIGHT", body=message))
    p = client.get_pull_request(*args)
    if (
        p.state != "open"
        or p.head_sha != r.head_sha
        or p.base_sha != r.base_sha
        or p.head_repo_full_name != r.repository
        or p.base_repo_full_name != r.repository
    ):
        raise StalePullRequestError("Changed or external PR")
    client.create_review(*args, commit_id=r.head_sha, body="\n".join(body), comments=comments)
    return True
