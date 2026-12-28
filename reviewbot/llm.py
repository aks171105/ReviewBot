"""Backward-compatible prompt exports. The Gemini client lives in providers.py."""

from reviewbot.prompt import SYSTEM_PROMPT, build_user_prompt

__all__ = ["SYSTEM_PROMPT", "build_user_prompt"]
