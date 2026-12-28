"""Stable identifiers for review comments."""

from __future__ import annotations

import hashlib

from reviewbot.models import Suggestion

FINGERPRINT_MARKER = "reviewbot-fingerprint:"
SUMMARY_MARKER = "reviewbot-summary:"


def suggestion_fingerprint(suggestion: Suggestion) -> str:
    """Hash the location, category, and title. The same finding keeps the same id."""
    title = " ".join(suggestion.title.lower().split())
    raw = f"{suggestion.file_path}|{suggestion.line_number}|{suggestion.category}|{title}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
