"""Run only on an isolated runner without credentials or on an approved local fixture."""

import argparse
import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from reviewbot.analysis_io import load_analysis, save_analysis
from reviewbot.models import PytestReport
from reviewbot.pytest_runner import run_pytest


def controlled(source: Path, tests: Path, junit: Path) -> PytestReport:
    if (
        source.parent.is_symlink()
        or not source.is_file()
        or source.is_symlink()
        or source.stat().st_size > 200000
    ):
        return PytestReport(status="not_run")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "pricing.py").write_bytes(source.read_bytes())
        (root / "test_pricing.py").write_bytes(tests.read_bytes())
        result = run_pytest(root, timeout=45, junit_path=junit.resolve())
        result.error_message = None
        return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("artifact", type=Path)
    parser.add_argument("candidate", type=Path)
    opts = parser.parse_args()
    if any(os.getenv(k) for k in ["GEMINI_API_KEY", "GITHUB_TOKEN", "GH_TOKEN"]):
        raise RuntimeError("Remove credentials first")
    a = load_analysis(opts.artifact)
    if opts.candidate.parent.is_symlink() or opts.candidate.is_symlink():
        raise ValueError("Invalid candidate")
    tests = Path("demo/test_pricing.py")
    a.base_tests = controlled(Path("demo/pricing.py"), tests, opts.artifact.parent / "base.xml")
    a.pytest = controlled(opts.candidate, tests, opts.artifact.parent / "head.xml")
    if a.pytest.status in {"passed", "failed"}:
        a.tested_digest = hashlib.sha256(opts.candidate.read_bytes()).hexdigest()
    save_analysis(opts.artifact, a)


if __name__ == "__main__":
    main()
