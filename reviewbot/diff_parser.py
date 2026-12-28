"""Unified diff parsing and review-file selection."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_LOCKFILES = {
    "poetry.lock",
    "uv.lock",
    "pipfile.lock",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "cargo.lock",
    "composer.lock",
    "gemfile.lock",
}
_SECRET_NAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "credentials.json",
    "secrets.json",
    "id_rsa",
    "id_ed25519",
}
_SECRET_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".kdbx"}
_BINARY_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".pdf",
    ".zip",
    ".whl",
    ".gz",
    ".ico",
    ".woff",
    ".woff2",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
}
_SKIP_PARTS = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build"}


@dataclass
class DiffLine:
    kind: str
    text: str
    old_line: int | None
    new_line: int | None


@dataclass
class Hunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    lines: list[DiffLine] = field(default_factory=list)


@dataclass
class FileDiff:
    path: str
    old_path: str | None
    status: str
    patch: str | None
    truncated: bool = False
    binary: bool = False
    excluded: bool = False
    exclude_reason: str | None = None
    hunks: list[Hunk] = field(default_factory=list)

    def commentable_lines(self) -> set[int]:
        """New-file line numbers GitHub accepts on the RIGHT side of a hunk."""
        lines: set[int] = set()
        for hunk in self.hunks:
            for line in hunk.lines:
                if line.kind in {"add", "context"} and line.new_line is not None:
                    lines.add(line.new_line)
        return lines

    def added_lines(self) -> set[int]:
        return {
            line.new_line
            for hunk in self.hunks
            for line in hunk.lines
            if line.kind == "add" and line.new_line is not None
        }


def exclusion_reason(path: str, max_file_bytes: int, content_size: int | None = None) -> str | None:
    """Return why a path should be skipped, or None if it may be reviewed."""
    normalized = path.replace("\\", "/")
    name = normalized.rsplit("/", 1)[-1]
    lower = name.lower()
    parts = set(normalized.split("/"))
    if parts & _SKIP_PARTS:
        return "generated or dependency directory"
    if lower in _LOCKFILES or lower.endswith(".lock"):
        return "lockfile"
    if (
        lower in _SECRET_NAMES
        or lower.startswith(".env")
        or any(lower.endswith(suffix) for suffix in _SECRET_SUFFIXES)
    ):
        return "possible secret or credential file"
    if any(lower.endswith(suffix) for suffix in _BINARY_SUFFIXES):
        return "binary file"
    if not lower.endswith(".py"):
        return "not a Python source file"
    if lower.endswith("_pb2.py") or normalized.endswith(".min.py"):
        return "generated file"
    if content_size is not None and content_size > max_file_bytes:
        return f"file exceeds {max_file_bytes} bytes"
    return None


def parse_unified_diff(diff_text: str) -> list[FileDiff]:
    """Parse a git unified diff or a GitHub file patch into file hunks."""
    if not diff_text or not diff_text.strip():
        return []
    files: list[FileDiff] = []
    current: FileDiff | None = None
    hunk: Hunk | None = None
    old_line = 0
    new_line = 0
    pending_old: str | None = None
    pending_new: str | None = None
    rename_from: str | None = None
    rename_to: str | None = None
    saw_file_header = False

    def start_file(path: str, old_path: str | None, status: str) -> FileDiff:
        nonlocal current, hunk
        current = FileDiff(path=path, old_path=old_path, status=status, patch="")
        files.append(current)
        hunk = None
        return current

    for raw_line in diff_text.splitlines():
        line = raw_line.rstrip("\r")
        if line.startswith("diff --git "):
            saw_file_header = True
            rename_from = None
            rename_to = None
            pending_old = None
            pending_new = None
            current = None
            hunk = None
            continue
        if line.startswith("rename from "):
            rename_from = line[len("rename from ") :]
            continue
        if line.startswith("rename to "):
            rename_to = line[len("rename to ") :]
            continue
        if line.startswith("new file mode"):
            continue
        if line.startswith("deleted file mode"):
            continue
        if line.startswith(("index ", "similarity index ", "dissimilarity index ")):
            continue
        if line.startswith(("Binary files ", "GIT binary patch")):
            path = rename_to or pending_new or "unknown"
            item = start_file(path, rename_from or pending_old, "modified")
            item.binary = True
            item.patch = None
            continue
        if (
            hunk
            and old_line >= hunk.old_start + hunk.old_count
            and new_line >= hunk.new_start + hunk.new_count
        ):
            hunk = None
        if not hunk and line.startswith("--- "):
            pending_old = _path_from_header(line[4:])
            continue
        if not hunk and line.startswith("+++ "):
            pending_new = _path_from_header(line[4:])
            old_path = rename_from or pending_old
            new_path = rename_to or pending_new
            if new_path == "/dev/null":
                status = "removed"
                path = old_path or "unknown"
            elif old_path == "/dev/null":
                status = "added"
                path = new_path
            elif rename_from and rename_to:
                status = "renamed"
                path = new_path
            else:
                status = "modified"
                path = new_path
            current = start_file(path, None if old_path in {None, "/dev/null"} else old_path, status)
            current.patch = ""
            continue
        if current is None and line.startswith("@@"):
            current = start_file(pending_new or "unknown", pending_old, "modified")
            current.patch = ""
        if current is None:
            continue
        if current.patch is not None:
            current.patch += line + "\n"
        match = _HUNK.match(line)
        if match:
            old_start = int(match.group(1))
            old_count = int(match.group(2) or "1")
            new_start = int(match.group(3))
            new_count = int(match.group(4) or "1")
            hunk = Hunk(old_start, old_count, new_start, new_count)
            current.hunks.append(hunk)
            old_line = old_start
            new_line = new_start
            continue
        if hunk is None or line.startswith("\\"):
            continue
        if line.startswith("+"):
            hunk.lines.append(DiffLine("add", line[1:], None, new_line))
            new_line += 1
        elif line.startswith("-"):
            hunk.lines.append(DiffLine("del", line[1:], old_line, None))
            old_line += 1
        else:
            text = line.removeprefix(" ")
            hunk.lines.append(DiffLine("context", text, old_line, new_line))
            old_line += 1
            new_line += 1
    if not saw_file_header and len(files) == 1 and files[0].path == "unknown":
        files[0].path = pending_new or files[0].path
    return files


def file_diff_from_github(item: dict) -> FileDiff:
    """Build a FileDiff from one GitHub pull-request file object."""
    path = str(item.get("filename") or "")
    previous = item.get("previous_filename")
    status = str(item.get("status") or "modified")
    patch = item.get("patch")
    binary = bool(item.get("binary")) or _looks_binary(path)
    truncated = patch is None and not binary and status != "removed"
    parsed = parse_unified_diff(patch) if isinstance(patch, str) else []
    hunks = parsed[0].hunks if parsed else []
    return FileDiff(
        path=path,
        old_path=str(previous) if previous else None,
        status=status,
        patch=patch if isinstance(patch, str) else None,
        truncated=truncated
        or any(
            sum(x.old_line is not None for x in h.lines) != h.old_count
            or sum(x.new_line is not None for x in h.lines) != h.new_count
            for h in hunks
        ),
        binary=binary,
        hunks=hunks,
    )


def apply_exclusions(
    files: list[FileDiff], max_file_bytes: int, sizes: dict[str, int] | None = None
) -> list[FileDiff]:
    sizes = sizes or {}
    for item in files:
        if item.binary:
            item.excluded = True
            item.exclude_reason = "binary file"
            continue
        reason = exclusion_reason(item.path, max_file_bytes, sizes.get(item.path))
        if reason:
            item.excluded = True
            item.exclude_reason = reason
        elif item.truncated:
            item.excluded = True
            item.exclude_reason = "GitHub omitted the patch"
    return files


def _path_from_header(value: str) -> str:
    text = value.strip()
    if text.startswith(("a/", "b/")) and text not in {"a/dev/null", "b/dev/null"}:
        return text[2:]
    if text in {"a/dev/null", "b/dev/null", "/dev/null"}:
        return "/dev/null"
    return text


def _looks_binary(path: str) -> bool:
    lower = path.lower()
    return any(lower.endswith(suffix) for suffix in _BINARY_SUFFIXES)
