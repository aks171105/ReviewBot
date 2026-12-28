from unittest.mock import Mock

from evaluation.auth import evaluation_token


def test_cli_fallback(monkeypatch, capsys):
    for key in ("GITHUB_TOKEN", "GH_TOKEN", "GITHUB_ACTIONS"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr("evaluation.auth.shutil.which", lambda _: "gh")
    command = Mock(return_value=Mock(returncode=0, stdout="dummy-token\n"))
    monkeypatch.setattr("evaluation.auth.subprocess.run", command)
    assert evaluation_token() == "dummy-token"
    assert command.call_args.kwargs["capture_output"]
    assert capsys.readouterr() == ("", "")
    command.return_value.returncode = 1
    assert evaluation_token() is None
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert evaluation_token() is None
    monkeypatch.setenv("GITHUB_TOKEN", "explicit")
    assert evaluation_token() == "explicit"
    assert command.call_count == 2
