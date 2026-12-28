"""Path checks used when writing fetched pull-request files."""

from __future__ import annotations

from pathlib import Path


def safe_join(root: Path, relative: str) -> Path:
    """Join a repository-relative path and reject traversal."""
    if not relative or "\x00" in relative:
        raise ValueError("empty or invalid path")
    parts = Path(relative.replace("\\", "/")).parts
    if relative.startswith(("/", "\\")) or ".." in parts or Path(relative).is_absolute():
        raise ValueError(f"unsafe path: {relative}")
    root_resolved = root.resolve()
    candidate = (root_resolved / Path(*parts)).resolve()
    if not candidate.is_relative_to(root_resolved):
        raise ValueError(f"unsafe path: {relative}")
    return candidate


def normalize_repo_path(path: str, root: Path | None = None) -> str:
    """Return a forward-slash path relative to root when possible."""
    raw = path.replace("\\", "/")
    if root is None:
        return raw.lstrip("./")
    try:
        relative = Path(path).resolve().relative_to(root.resolve())
    except (ValueError, OSError):
        return raw.lstrip("./")
    return relative.as_posix()
