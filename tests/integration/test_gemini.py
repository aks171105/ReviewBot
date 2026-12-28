"""Optional live generation sends a constant toy example only."""

import os
from pathlib import Path

import pytest
from dotenv import dotenv_values

from reviewbot.config import resolve_model
from reviewbot.providers import GeminiLLM


@pytest.mark.skipif(os.getenv("LIVE_GEMINI") != "yes", reason="requires explicit opt-in")
def test_live():
    cfg = {**dotenv_values(Path(".env"), interpolate=False), **os.environ}
    if cfg.get("REVIEWBOT_FREE_TIER") != "confirmed" or not cfg.get("GEMINI_API_KEY"):
        pytest.skip("Free account confirmation and key required")
    g = GeminiLLM(
        cfg["GEMINI_API_KEY"],
        resolve_model(cfg.get("GEMINI_MODEL")),
        timeout_ms=30000,
        max_output_tokens=1500,
        max_attempts=1,
    )
    result = g.generate(
        "Review example.py line 1: import os. Diagnostic ruff:F401:example.py:1 says os imported but unused."
    )
    assert result.live and not result.schema_errors
