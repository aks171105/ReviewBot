"""Exercise the workflow handoff with real subprocesses and no remote access."""

import json
import sys
from pathlib import Path
from unittest.mock import Mock

from reviewbot import controlled, main
from reviewbot.analysis_io import load_analysis, save_analysis
from reviewbot.diff_parser import file_diff_from_github


def test_workflow(tmp_path, monkeypatch):
    for key in ("GITHUB_TOKEN", "GH_TOKEN", "GEMINI_API_KEY", "EXPECTED_HEAD", "EXPECTED_BASE"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    base = Path("demo/pricing.py").read_text(encoding="utf8")
    head = "import os\n" + base
    candidate = tmp_path / "pricing.py"
    candidate.write_bytes(head.encode())
    artifact = tmp_path / "analysis.json"
    client = Mock()
    client.get_pull_request.return_value = Mock(
        base_sha="a", head_sha="b", private=False, html_url="https://example.invalid"
    )
    client.get_file_text.side_effect = lambda owner, repo, path, ref: head if ref == "b" else base
    client.get_changed_files.return_value = [
        file_diff_from_github({"filename": "demo/pricing.py", "patch": "@@ -0,0 +1 @@\n+import os"})
    ]
    monkeypatch.setattr(main, "GitHubClient", lambda *_: client)
    argv = ["test", "--repo", "unit/test", "--pr", "1", "--output", str(tmp_path)]
    monkeypatch.setattr(sys, "argv", argv + ["--static-only"])
    first = main.execute(main.options())
    diagnostic = first.analysis.ruff.findings[0]
    monkeypatch.setattr(sys, "argv", ["test", str(artifact), str(candidate)])
    controlled.main()
    evidence = load_analysis(artifact)
    assert evidence.base_tests.passed == evidence.pytest.passed == 4
    mock = tmp_path / "suggestions.json"
    mock.write_text(
        json.dumps(
            {
                "suggestions": [
                    dict(
                        suggestion_id="1",
                        file_path="demo/pricing.py",
                        line_number=1,
                        title="ruff F401",
                        category="maintainability",
                        severity="low",
                        explanation=diagnostic.message,
                        code_evidence="import os",
                        model_confidence=0.9,
                        referenced_static_findings=[diagnostic.finding_id],
                        remediation=diagnostic.remediation or "Inspect and resolve this diagnostic.",
                    )
                ]
            }
        )
    )
    monkeypatch.setattr(sys, "argv", argv + ["--analysis", str(artifact), "--mock", str(mock)])
    assert main.execute(main.options()).counts()["verified"] == 1
    evidence.tested_digest = "changed"
    save_analysis(artifact, evidence)
    assert main.execute(main.options()).counts()["needs_human_review"] == 1
    client.create_review.assert_not_called()
