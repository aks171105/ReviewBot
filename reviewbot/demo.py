"""Offline controlled smoke run. No Git history, network calls or publishing."""

import difflib
from pathlib import Path
from tempfile import TemporaryDirectory

from reviewbot import PROMPT_VERSION, __version__
from reviewbot.config import Settings
from reviewbot.controlled import controlled
from reviewbot.diff_parser import file_diff_from_github
from reviewbot.models import ReviewReport
from reviewbot.pipeline import generate, scan
from reviewbot.providers import MockLLM


def demo(output: Path) -> ReviewReport:
    path = "demo/pricing.py"
    base = Path(path).read_text(encoding="utf8")
    candidate = "import os\n" + base
    patch = "\n".join(list(difflib.unified_diff(base.splitlines(), candidate.splitlines(), lineterm=""))[2:])
    f = file_diff_from_github({"filename": path, "patch": patch})
    r = ReviewReport(
        reviewbot_version=__version__,
        prompt_version=PROMPT_VERSION,
        provider="mock",
        status="demo",
        base_sha="fixture-base",
        head_sha="fixture-head",
    )
    settings = Settings(verified_min_score=75, low_model_confidence=0.65)
    sources, patches = scan(settings, r, [f], lambda _, sha: candidate if sha == r.head_sha else base)
    a = r.analysis
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        source = root / "pricing.py"
        source.write_text(candidate, encoding="utf8")
        tests = Path("demo/test_pricing.py")
        a.base_tests = controlled(Path(path), tests, root / "base.xml")
        a.pytest = controlled(source, tests, root / "head.xml")
    d = next(d for d in a.ruff.findings if d.code == "F401")
    row = dict(
        suggestion_id="demo",
        file_path=path,
        line_number=1,
        category="maintainability",
        severity="low",
        title="ruff F401",
        explanation=d.message,
        code_evidence="import os",
        remediation=d.remediation or "Inspect and resolve this diagnostic.",
        model_confidence=0.9,
        referenced_static_findings=[d.finding_id],
    )
    generate(
        settings,
        r,
        MockLLM(
            [
                row,
                dict(row, suggestion_id="uncertain", title="Check import dependency", model_confidence=0.1),
                dict(row, suggestion_id="invalid", line_number=999),
            ]
        ),
        sources,
        patches,
    )
    output.mkdir(exist_ok=True, parents=True)
    (output / "mock.json").write_text(r.model_dump_json(indent=2), encoding="utf8")
    return r


if __name__ == "__main__":
    print("OFFLINE MOCK", demo(Path("reports")).counts())
