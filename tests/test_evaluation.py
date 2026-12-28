import csv

import pytest

from evaluation.evaluate import evaluate, write
from reviewbot.models import (
    AnalysisArtifact,
    EvidenceScore,
    PytestReport,
    ReviewReport,
    ToolRun,
    ValidatedSuggestion,
)


def test_static_only_excluded(tmp_path):
    folder = tmp_path / "external" / "skipped"
    folder.mkdir(parents=True)
    report = ReviewReport(
        reviewbot_version="unit",
        prompt_version="unit",
        provider="none",
        status="static_only",
        pr_url="https://example.invalid/skipped",
    )
    (folder / "review.json").write_text(report.model_dump_json())
    assert evaluate(tmp_path)["all"]["unique_prs"] == 0
    assert report.pr_url in (tmp_path / "excluded.csv").read_text()


def test_approval(tmp_path):
    path = tmp_path / "external" / "unit" / "review.json"
    path.parent.mkdir(parents=True)
    tool = ToolRun(tool="unit", status="not_run")
    a = AnalysisArtifact(ruff=tool, bandit=tool, ast_analysis=tool, pytest=PytestReport(status="not_run"))
    r = ReviewReport(
        reviewbot_version="unit",
        prompt_version="unit",
        provider="mock",
        repository="unit/test",
        pull_request=1,
        head_sha="head",
        base_sha="base",
        status="ok",
        analysis=a,
        review_date="unit",
        model_version="unit",
        pr_url="https://example.invalid",
        suggestions=[
            ValidatedSuggestion(
                classification="REJECTED", reasons=["schema error"], score=EvidenceScore(score=0)
            )
        ],
    )
    path.write_text(r.model_dump_json())
    with pytest.raises(ValueError):
        evaluate(tmp_path)
    r.provider = "gemini"
    r.live_llm = True
    path.write_text(r.model_dump_json())
    assert evaluate(tmp_path)["all"]["evaluated"] == 0
    annotations = tmp_path / "annotations.csv"
    with annotations.open() as stream:
        row = next(csv.DictReader(stream))
    assert "classification" not in row
    row.update(label="INCORRECT", approved="YES")
    write(annotations, list(row), [row])
    with pytest.raises(ValueError):
        evaluate(tmp_path)
    row.update(explanation="unit test", reviewer="unit")
    write(annotations, list(row), [row])
    assert evaluate(tmp_path)["external"]["rejected"]["numerator"] == 1
    path.write_text(r.model_dump_json(indent=2))
    with pytest.raises(ValueError):
        evaluate(tmp_path)
