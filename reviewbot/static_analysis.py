"""Ruff, Bandit, and Python AST analysis."""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from reviewbot.models import StaticFinding, ToolRun
from reviewbot.paths import normalize_repo_path

_RUFF_SELECT = "F,E9,B,S"
_AST_CATEGORY = {
    "eval": "security",
    "exec": "security",
    "subprocess-shell": "security",
    "hardcoded-secret": "security",
    "open-without-context": "resource_management",
    "bare-except": "unhandled_exception",
    "swallowed-exception": "unhandled_exception",
    "mutable-default": "logical_error",
    "syntax-error": "logical_error",
    "decode-error": "logical_error",
}


def category_for_finding(finding: StaticFinding) -> str | None:
    if finding.tool == "ast":
        return _AST_CATEGORY.get(finding.code)
    if finding.tool == "bandit":
        return "security"
    if finding.tool == "ruff":
        if finding.code.startswith("S"):
            return "security"
        if finding.code.startswith("F"):
            return "maintainability"
        if finding.code.startswith("B"):
            return "logical_error"
        if finding.code.startswith("E"):
            return "logical_error"
    return None


def analyze_tree(root: Path, *, timeout: int, max_findings: int = 200) -> tuple[ToolRun, ToolRun, ToolRun]:
    """Run all static analyzers. Tool failures stay separate from code findings."""
    root = root.resolve()
    return (
        run_ruff(root, timeout=timeout, max_findings=max_findings),
        run_bandit(root, timeout=timeout, max_findings=max_findings),
        run_ast(root, max_findings=max_findings),
    )


def run_ruff(root: Path, *, timeout: int, max_findings: int) -> ToolRun:
    executable = shutil.which("ruff", path=str(Path(sys.executable).parent)) or shutil.which("ruff")
    if executable is None:
        return ToolRun(tool="ruff", status="failed", error_message="ruff is not installed")
    try:
        completed = subprocess.run(
            [
                executable,
                "check",
                "--output-format",
                "json",
                "--select",
                _RUFF_SELECT,
                "--no-cache",
                "--isolated",
                "--exclude",
                ".venv,venv,.git,__pycache__,.ruff_cache",
                ".",
            ],
            cwd=root,
            env={
                k: v
                for k, v in os.environ.items()
                if k.upper() in {"SYSTEMROOT", "TEMP", "TMP", "PATH", "WINDIR", "LANG", "HOME"}
            }
            | {"PYTHONUTF8": "1", "PYTHONSAFEPATH": "1"},
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return ToolRun(tool="ruff", status="failed", error_message="ruff timed out")
    except OSError as exc:
        return ToolRun(tool="ruff", status="failed", error_message=f"ruff could not start: {exc}")
    if completed.returncode not in {0, 1}:
        return ToolRun(
            tool="ruff",
            status="failed",
            exit_code=completed.returncode,
            error_message=(completed.stderr or completed.stdout or "ruff failed")[:500],
        )
    try:
        findings = parse_ruff_json(completed.stdout, root)[:max_findings]
    except json.JSONDecodeError as exc:
        return ToolRun(
            tool="ruff",
            status="failed",
            exit_code=completed.returncode,
            error_message=f"invalid ruff JSON: {exc}",
        )
    return ToolRun(tool="ruff", status="success", exit_code=completed.returncode, findings=findings)


def parse_ruff_json(payload: str, root: Path | None = None) -> list[StaticFinding]:
    data = json.loads(payload)
    if isinstance(data, dict):
        data = data.get("diagnostics") or []
    findings: list[StaticFinding] = []
    for item in data:
        location = item.get("location") or {}
        path = normalize_repo_path(str(item.get("filename") or item.get("path") or ""), root)
        line = int(location.get("row") or item.get("line") or 1)
        code = str(item.get("code") or "UNKNOWN")
        fix = item.get("fix") if isinstance(item.get("fix"), dict) else None
        remediation = fix.get("message") if fix else None
        findings.append(
            StaticFinding(
                finding_id=f"ruff:{code}:{path}:{line}",
                tool="ruff",
                code=code,
                file_path=path,
                line_number=line,
                message=str(item.get("message") or ""),
                severity=str(item.get("severity") or "unknown"),
                remediation=str(remediation) if remediation else None,
            )
        )
    return findings


def run_bandit(root: Path, *, timeout: int, max_findings: int) -> ToolRun:
    executable = shutil.which("bandit", path=str(Path(sys.executable).parent)) or shutil.which("bandit")
    if executable is None:
        return ToolRun(tool="bandit", status="failed", error_message="bandit is not installed")
    try:
        completed = subprocess.run(
            [
                executable,
                "-r",
                ".",
                "-f",
                "json",
                "-q",
                "--exclude",
                ".venv,venv,.git,__pycache__,.ruff_cache",
            ],
            cwd=root,
            env={
                k: v
                for k, v in os.environ.items()
                if k.upper() in {"SYSTEMROOT", "TEMP", "TMP", "PATH", "WINDIR", "LANG", "HOME"}
            }
            | {"PYTHONUTF8": "1", "PYTHONSAFEPATH": "1"},
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return ToolRun(tool="bandit", status="failed", error_message="bandit timed out")
    except OSError as exc:
        return ToolRun(tool="bandit", status="failed", error_message=f"bandit could not start: {exc}")
    try:
        findings, errors = parse_bandit_json(completed.stdout, root)
    except json.JSONDecodeError as exc:
        return ToolRun(
            tool="bandit",
            status="failed",
            exit_code=completed.returncode,
            error_message=f"invalid bandit JSON: {exc}",
        )
    if completed.returncode not in {0, 1} and not findings:
        return ToolRun(
            tool="bandit",
            status="failed",
            exit_code=completed.returncode,
            error_message=(completed.stderr or "bandit failed")[:500],
        )
    error_message = "; ".join(errors)[:500] if errors else None
    status = "failed" if errors or completed.returncode not in {0, 1} else "success"
    return ToolRun(
        tool="bandit",
        status=status,
        exit_code=completed.returncode,
        findings=findings[:max_findings],
        error_message=error_message,
    )


def parse_bandit_json(payload: str, root: Path | None = None) -> tuple[list[StaticFinding], list[str]]:
    data = json.loads(payload)
    findings: list[StaticFinding] = []
    for item in data.get("results") or []:
        path = normalize_repo_path(str(item.get("filename") or ""), root)
        line = int(item.get("line_number") or 1)
        code = str(item.get("test_id") or "B000")
        findings.append(
            StaticFinding(
                finding_id=f"bandit:{code}:{path}:{line}",
                tool="bandit",
                code=code,
                file_path=path,
                line_number=line,
                message=str(item.get("issue_text") or ""),
                severity=str(item.get("issue_severity") or "unknown"),
                confidence=str(item.get("issue_confidence") or "unknown"),
            )
        )
    errors = []
    for error in data.get("errors") or []:
        if isinstance(error, dict):
            errors.append(str(error.get("reason") or error))
        else:
            errors.append(str(error))
    return findings, errors


def run_ast(root: Path, *, max_findings: int) -> ToolRun:
    """Walk Python files. Syntax problems are findings. A crash is a tool failure."""
    findings: list[StaticFinding] = []
    try:
        paths = list(_python_files(root))
    except OSError as exc:
        return ToolRun(tool="ast", status="failed", error_message=f"ast walk failed: {exc}")
    for path in paths:
        relative = normalize_repo_path(str(path), root)
        try:
            source = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            findings.append(_simple_finding(relative, 1, "decode-error", "file is not valid UTF-8"))
            continue
        except OSError as exc:
            return ToolRun(tool="ast", status="failed", error_message=f"could not read {relative}: {exc}")
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            findings.append(
                _simple_finding(relative, exc.lineno or 1, "syntax-error", exc.msg or "syntax error")
            )
            continue
        visitor = _AstVisitor(relative)
        visitor.visit(tree)
        findings.extend(visitor.findings)
    return ToolRun(tool="ast", status="success", findings=findings[:max_findings])


def _python_files(root: Path) -> list[Path]:
    skip = {".venv", "venv", ".git", "__pycache__", ".ruff_cache", "node_modules", "htmlcov"}
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in skip and not name.startswith(".")]
        for name in filenames:
            if name.endswith(".py"):
                found.append(Path(dirpath) / name)
    return sorted(found)


def _simple_finding(path: str, line: int, code: str, message: str) -> StaticFinding:
    return StaticFinding(
        finding_id=f"ast:{code}:{path}:{line}",
        tool="ast",
        code=code,
        file_path=path,
        line_number=line,
        message=message,
        severity="high",
        confidence="high",
    )


def _call_name(node: ast.Call) -> str | None:
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


class _AstVisitor(ast.NodeVisitor):
    def __init__(self, path: str) -> None:
        self.path = path
        self.findings: list[StaticFinding] = []
        self.symbols: list[dict[str, int | str]] = []
        self._with_depth = 0

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._record_symbol("function", node)
        self._mutable_default(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._record_symbol("function", node)
        self._mutable_default(node)
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._record_symbol("class", node)
        self.generic_visit(node)

    def visit_With(self, node: ast.With) -> None:
        self._with_depth += 1
        self.generic_visit(node)
        self._with_depth -= 1

    def visit_AsyncWith(self, node: ast.AsyncWith) -> None:
        self._with_depth += 1
        self.generic_visit(node)
        self._with_depth -= 1

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type is None:
            self._add(
                "bare-except", node.lineno, "Bare except hides every exception, including KeyboardInterrupt"
            )
        if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
            self._add("swallowed-exception", node.lineno, "Exception handler discards the error with pass")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        name = _call_name(node)
        if name in {"eval", "exec"}:
            self._add(name, node.lineno, f"Call to {name} executes dynamic code")
        if name == "open" and self._with_depth == 0:
            self._add("open-without-context", node.lineno, "open() is not used as a context manager")
        for keyword in node.keywords:
            if (
                keyword.arg == "shell"
                and isinstance(keyword.value, ast.Constant)
                and keyword.value.value is True
            ):
                self._add("subprocess-shell", node.lineno, "shell=True passes a command through the shell")
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str) and node.value.value:
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.lower() in {
                    "password",
                    "secret",
                    "api_key",
                    "token",
                }:
                    self._add("hardcoded-secret", node.lineno, f"{target.id} is assigned a string literal")
        self.generic_visit(node)

    def _mutable_default(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        for default in node.args.defaults + node.args.kw_defaults:
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self._add("mutable-default", node.lineno, f"{node.name} uses a mutable default argument")
                break

    def _record_symbol(self, kind: str, node: ast.AST) -> None:
        self.symbols.append(
            {
                "kind": kind,
                "name": getattr(node, "name", ""),
                "start": getattr(node, "lineno", 1),
                "end": getattr(node, "end_lineno", getattr(node, "lineno", 1)),
            }
        )

    def _add(self, code: str, line: int, message: str) -> None:
        self.findings.append(
            StaticFinding(
                finding_id=f"ast:{code}:{self.path}:{line}",
                tool="ast",
                code=code,
                file_path=self.path,
                line_number=line,
                message=message,
                severity="high"
                if code in {"eval", "exec", "subprocess-shell", "hardcoded-secret"}
                else "medium",
                confidence="high",
            )
        )


def extract_context(source: str, line_number: int) -> str | None:
    """Return the function or class that contains line_number, when one exists."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    best: ast.AST | None = None
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        start = getattr(node, "lineno", 0)
        end = getattr(node, "end_lineno", start)
        if start <= line_number <= end and (best is None or start >= getattr(best, "lineno", 0)):
            best = node
    if best is None:
        return None
    segment = ast.get_source_segment(source, best)
    return segment


def mark_introduced(head: list[StaticFinding], base: list[StaticFinding]) -> list[StaticFinding]:
    """Mark findings whose tool, path, code, and message were absent on the base."""
    existing = {(item.tool, item.file_path, item.code, item.message) for item in base}
    marked: list[StaticFinding] = []
    for item in head:
        updated = item.model_copy(
            update={"introduced": (item.tool, item.file_path, item.code, item.message) not in existing}
        )
        marked.append(updated)
    return marked


def python_executable() -> str:
    return sys.executable
