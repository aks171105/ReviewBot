import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from evaluation import remaining, sample


def test_resume_and_stop(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("evaluation").mkdir()
    Path("evaluation/external.csv").write_text("pr\n1\n2\n3\n", encoding="utf8")
    calls = []

    def fake_run(args, check):
        number = args[3]
        calls.append(number)
        status = "static_only" if number == "1" else "quota_exhausted"
        report = dict(provider="none", status=status, reviewbot_version="unit", prompt_version="unit")
        (Path(args[-1]) / "review.json").write_text(json.dumps(report), encoding="utf8")

    monkeypatch.setattr(remaining.subprocess, "run", fake_run)
    for _ in range(2):
        with pytest.raises(SystemExit, match="quota_exhausted"):
            remaining.remaining()
    assert calls == ["1", "2", "2"]
    assert len(list(Path("evaluation/data/failures/2").glob("*/review.json"))) == 2
    assert not Path("evaluation/data/external/2").exists()


def test_fill_only_exclusions(tmp_path, monkeypatch):
    manifest = tmp_path / "external.csv"
    manifest.write_text("pr\n" + "".join(f"{n}\n" for n in range(20, 8, -1)))
    for number, status in [(20, "static_only"), (19, "ok")]:
        folder = tmp_path / "data" / "external" / str(number)
        folder.mkdir(parents=True)
        report = dict(
            provider="none",
            status=status,
            reviewbot_version="unit",
            prompt_version="unit",
            live_llm=status == "ok",
        )
        (folder / "review.json").write_text(json.dumps(report))
    client = Mock()
    client.session.get.return_value.json.return_value = [
        dict(
            number=n,
            base=dict(sha="base"),
            head=dict(sha="head", repo=dict(private=False)),
            html_url="https://example.invalid",
        )
        for n in (8, 7)
    ]
    client.get_changed_files.return_value = [Mock(path="a.py", status="modified", patch="+line")]
    monkeypatch.setattr(sample, "GitHubClient", lambda *args, **kwargs: client)
    monkeypatch.setattr("evaluation.auth.evaluation_token", lambda: None)
    sample.freeze(manifest)
    assert len(manifest.read_text().splitlines()) == 14
    client.get_changed_files.assert_called_once_with("psf", "requests", 8)
