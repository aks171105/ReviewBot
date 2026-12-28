import os
from pathlib import Path

import pytest

from reviewbot.controlled import controlled
from reviewbot.github_client import GitHubClient
from reviewbot.pytest_runner import run_pytest


def test_execution(tmp_path):
    assert run_pytest(tmp_path, timeout=30).status == "no_tests_collected"
    tests = Path("demo/test_pricing.py")
    src = Path("demo/pricing.py")
    assert controlled(src, tests, tmp_path / "base.xml").passed == 4
    bad = tmp_path / "bad.py"
    # Exercise a known regression independently of how the baseline spells its threshold.
    bad.write_text(
        "def discount(age):\n"
        "    if age < 0:\n"
        "        raise ValueError('negative age')\n"
        "    return 10 if age > 65 else 0\n",
        encoding="utf8",
    )
    failed = controlled(bad, tests, tmp_path / "head.xml")
    assert failed.failed == 1 and failed.failures[0].traceback


@pytest.mark.skipif(os.getenv("LIVE_GITHUB") != "yes", reason="public read opt in")
def test_public():
    assert GitHubClient(None).get_pull_request("psf", "requests", 7671).number == 7671


def test_smoke(tmp_path):
    from reviewbot.demo import demo

    report = demo(tmp_path)
    assert not report.live_llm and report.counts()["inline"] == 1
    assert report.analysis.base_tests.passed == report.analysis.pytest.passed == 4


def test_unsafe_xml():
    from reviewbot.pytest_runner import parse_junit

    assert parse_junit("<!DOCTYPE testsuite><testsuite/>").status == "infrastructure_failure"
