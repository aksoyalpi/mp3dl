from __future__ import annotations

from pathlib import Path

import pytest

from mp3dl.cli import main


def test_no_command_prints_help(capsys):
    assert main([]) == 1
    assert "usage:" in capsys.readouterr().out


def test_help_command(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["help"])
    assert exc.value.code == 0
    assert "usage:" in capsys.readouterr().out


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "mp3dl" in capsys.readouterr().out


def test_doctor(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setenv("MP3DL_HOME", str(tmp_path))

    assert main(["doctor"]) == 0
    output = capsys.readouterr().out
    assert "library:" in output
    assert str(tmp_path / "player") in output


def test_sync_dry_run(tmp_path: Path, capsys):
    destination = tmp_path / "card"
    destination.mkdir()

    assert main(["--home", str(tmp_path / "home"), "sync", "--dry-run", str(destination)]) == 0
    assert "Dry run" in capsys.readouterr().out


def test_missing_subscription_file(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setenv("MP3DL_HOME", str(tmp_path))

    assert main(["feeds"]) == 2
    assert "Error:" in capsys.readouterr().err


def test_unknown_subcommand(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["nope"])
    assert exc.value.code == 2
