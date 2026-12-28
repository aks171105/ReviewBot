"""Run pytest and classify the result. The command list is fixed, never model-generated."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

from reviewbot.models import PytestReport, TestFailure


def run_pytest(workspace: Path, *, timeout: int, junit_path: Path | None = None) -> PytestReport:
    """Execute pytest in workspace. A passing suite does not prove the code is correct."""
    junit_path = junit_path or workspace / ".reviewbot-junit.xml"
    if junit_path.exists():
        return PytestReport(status="infrastructure_failure", error_message="Use a new JUnit path")
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "--junitxml",
        str(junit_path.resolve()),
        "--maxfail=20",
    ]
    try:
        completed = subprocess.run(
            command,
            cwd=workspace,
            env={
                k: v
                for k, v in os.environ.items()
                if k.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "WINDIR", "LANG"}
            }
            | {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return PytestReport(
            status="timeout",
            exit_code=None,
            error_message=f"pytest exceeded {timeout} seconds",
            duration_seconds=float(timeout),
        )
    except OSError as exc:
        return PytestReport(status="infrastructure_failure", error_message=str(exc))
    report = _from_junit(junit_path)
    output = f"{completed.stdout}\n{completed.stderr}"
    report.exit_code = completed.returncode
    report.error_message = _tail(output)
    if completed.returncode == 5:
        report.status = "no_tests_collected"
        return report
    if completed.returncode in {2, 4} and ("ModuleNotFoundError" in output or "No module named" in output):
        report.status = "dependency_failure"
        return report
    if completed.returncode == 0:
        if report.collected == 0 or report.failed:
            report.status = "infrastructure_failure"
        return report
    if completed.returncode == 1 and report.failed > 0:
        report.status = "failed"
        return report
    report.status = "infrastructure_failure"
    return report


def parse_junit(xml_text: str) -> PytestReport:
    """Parse a JUnit XML document into counts and failure records."""
    try:
        root = ET.fromstring(xml_text, forbid_dtd=True)
    except (ET.ParseError, DefusedXmlException) as exc:
        return PytestReport(status="infrastructure_failure", error_message=f"invalid junit xml: {exc}")
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    collected = failed = skipped = errors = 0
    duration = 0.0
    failures: list[TestFailure] = []
    for suite in suites:
        collected += int(suite.attrib.get("tests") or 0)
        failed += int(suite.attrib.get("failures") or 0)
        errors += int(suite.attrib.get("errors") or 0)
        skipped += int(suite.attrib.get("skipped") or 0)
        duration += float(suite.attrib.get("time") or 0)
        for case in suite.findall("testcase"):
            failure = case.find("failure")
            error = case.find("error")
            node = failure if failure is not None else error
            if node is None:
                continue
            classname = case.attrib.get("classname") or ""
            name = case.attrib.get("name") or ""
            file_path = case.attrib.get("file")
            failures.append(
                TestFailure(
                    node_id=f"{classname}::{name}" if classname else name,
                    file_path=file_path,
                    message=node.attrib.get("message") or "",
                    traceback=(node.text or "")[:2000],
                )
            )
    failed_total = failed + errors
    passed = max(collected - failed_total - skipped, 0)
    status = "failed" if failed_total else "passed"
    if collected == 0:
        status = "no_tests_collected"
    return PytestReport(
        status=status,
        collected=collected,
        passed=passed,
        failed=failed_total,
        skipped=skipped,
        duration_seconds=duration,
        failures=failures,
    )


def _from_junit(path: Path) -> PytestReport:
    if not path.exists():
        return PytestReport(
            status="infrastructure_failure", error_message="pytest did not write a JUnit report"
        )
    if path.is_symlink() or path.stat().st_size > 2000000:
        return PytestReport(status="infrastructure_failure")
    try:
        return parse_junit(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return PytestReport(status="infrastructure_failure")


def _tail(text: str) -> str:
    compact = text.strip()
    if len(compact) <= 1200:
        return compact
    return compact[-1200:]
