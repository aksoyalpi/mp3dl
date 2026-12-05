from __future__ import annotations

import sys
from pathlib import Path

import pytest

from mp3dl.util import Mp3dlError, prune_empty_dirs, require_binary, run, sanitize_path


def test_sanitize_path():
    assert sanitize_path('A/B:C*D?E"F<G>H|I') == "A-B-C-D-E-F-G-H-I"
    assert sanitize_path("  .hidden.  ") == "hidden"
    assert sanitize_path(None) == ""


def test_run_captures_output():
    result = run([sys.executable, "-c", "print('hello')"], capture=True)
    assert result.returncode == 0
    assert result.stdout.strip() == "hello"


def test_require_binary():
    assert require_binary("sh").endswith("sh")
    with pytest.raises(Mp3dlError):
        require_binary("definitely-not-a-real-binary-xyz")


def test_prune_empty_dirs(tmp_path: Path):
    keep = tmp_path / "keep"
    empty = tmp_path / "empty" / "nested"
    keep.mkdir()
    empty.mkdir(parents=True)
    (keep / "file.txt").write_text("x")

    prune_empty_dirs(tmp_path)

    assert keep.is_dir()
    assert not (tmp_path / "empty").exists()
