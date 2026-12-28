"""Redact credential-shaped strings before logging or sending text to an LLM."""

from __future__ import annotations

import re

_PATTERNS = (
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"gho_[A-Za-z0-9]{20,}"),
    re.compile(r"ghu_[A-Za-z0-9]{20,}"),
    re.compile(r"ghs_[A-Za-z0-9]{20,}"),
    re.compile(r"ghr_[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9\-._~+/]+=*"),
    re.compile(
        r"(?i)\b(api[_-]?key|secret|token|password|passwd|authorization)\b"
        r"(\s*[=:]\s*)(['\"][^'\"]+['\"]|\S+)"
    ),
)


def redact(text: str, extra_secrets: list[str] | None = None) -> str:
    """Replace likely secrets with a fixed placeholder."""
    if not text:
        return text
    redacted = text
    for secret in extra_secrets or []:
        if secret and len(secret) >= 6:
            redacted = redacted.replace(secret, "[REDACTED]")
    for pattern in _PATTERNS[:-1]:
        redacted = pattern.sub("[REDACTED]", redacted)
    redacted = _PATTERNS[-1].sub(r"\1\2[REDACTED]", redacted)
    return redacted
