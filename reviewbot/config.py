"""Runtime settings and the free-tier model allowlist."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field

from reviewbot.errors import ConfigurationError

_PACKAGE_ROOT = Path(__file__).resolve().parents[1]
_MODEL_FILE = _PACKAGE_ROOT / "config" / "free_tier_models.json"


class ModelCatalog(BaseModel):
    source: str
    retrieved_on: str
    default: str
    free_text_models: list[str]
    paid_only_models: list[str] = Field(default_factory=list)


def load_model_catalog(path: Path | None = None) -> ModelCatalog:
    catalog_path = path or _MODEL_FILE
    data = json.loads(catalog_path.read_text(encoding="utf-8"))
    return ModelCatalog.model_validate(data)


def resolve_model(requested: str | None, catalog: ModelCatalog | None = None) -> str:
    """Select a free-tier model or refuse. Unknown and paid models are not called."""
    catalog = catalog or load_model_catalog()
    model = (requested or catalog.default).strip()
    if model in catalog.paid_only_models:
        raise ConfigurationError(
            f"{model} is listed as paid-only in config/free_tier_models.json "
            f"(source {catalog.source}, retrieved {catalog.retrieved_on}). "
            "ReviewBot will not call it and will not enable billing."
        )
    if model not in catalog.free_text_models:
        raise ConfigurationError(
            f"{model} is not in the free-tier allowlist ({', '.join(catalog.free_text_models)}). "
            "Confirm the current price on the Gemini pricing page, then add it to "
            "config/free_tier_models.json if it is free. ReviewBot does not guess."
        )
    return model


class Settings(BaseModel):
    """Resolved CLI and environment settings."""

    command: str = "review"
    repo: str | None = None
    pr_number: int | None = None
    base: str = "main"
    head: str = "HEAD"
    local_diff: bool = False
    dry_run: bool = True
    publish: bool = False
    workspace: Path | None = None
    analysis_path: Path | None = None
    output_dir: Path = Path("reports")
    model: str | None = None
    provider: str = "auto"
    max_files: int = 20
    max_suggestions: int = 30
    max_patch_chars: int = 40_000
    max_file_bytes: int = 200_000
    max_output_tokens: int = 4096
    max_llm_calls: int = 1
    llm_timeout_ms: int = 60_000
    tool_timeout_seconds: int = 60
    pytest_timeout_seconds: int = 120
    verified_min_score: int = 75
    human_review_min_score: int = 20
    low_model_confidence: float = 0.65
    line_window: int = 5
    allow_private_llm: bool = False
    run_pytest: bool = True
    github_token: str | None = Field(default=None, repr=False)
    gemini_api_key: str | None = Field(default=None, repr=False)
    expected_head_sha: str | None = None
    mock_suggestions_path: Path | None = None
    diff_file: Path | None = None
    base_workspace: Path | None = None
    trusted_tests: bool = False
    reanalyze: bool = False
    automatic: bool = False
    metadata_path: Path | None = None
