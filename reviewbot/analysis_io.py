"""Read and write analysis artifacts as data. Never execute their contents."""

from __future__ import annotations

import json
from pathlib import Path

from reviewbot.errors import ConfigurationError
from reviewbot.models import AnalysisArtifact

MAX_ARTIFACT_BYTES = 2_000_000


def save_analysis(path: Path, artifact: AnalysisArtifact) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(artifact.model_dump_json(indent=2), encoding="utf-8")


def load_analysis(path: Path) -> AnalysisArtifact:
    """Validate the artifact schema. The caller must not treat fields as commands."""
    if path.is_symlink() or not path.is_file():
        raise ConfigurationError("Require a regular analysis file")
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_ARTIFACT_BYTES + 1)
    except OSError as exc:
        raise ConfigurationError(f"could not read analysis artifact: {exc}") from exc
    if len(raw) > MAX_ARTIFACT_BYTES:
        raise ConfigurationError("analysis artifact exceeds 2 MB")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ConfigurationError(f"analysis artifact is not JSON: {exc}") from exc
    try:
        artifact = AnalysisArtifact.model_validate(payload)
        artifact.trusted_tests = False
        return artifact
    except Exception as exc:
        raise ConfigurationError(f"analysis artifact failed schema validation: {exc}") from exc
