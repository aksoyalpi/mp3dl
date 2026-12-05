from __future__ import annotations

from pathlib import Path

from mp3dl import download
from mp3dl.config import load_config
from mp3dl.download import _clean, ytdlp_base


def test_ytdlp_base_contains_player_friendly_flags(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(download, "require_binary", lambda name: f"/usr/bin/{name}")
    config = load_config(tmp_path)
    command = ytdlp_base(config)

    assert command[0].endswith("yt-dlp")
    assert "--audio-format" in command
    assert "--embed-metadata" in command
    assert "--convert-thumbnails" in command
    assert "--cookies" not in command


def test_ytdlp_base_adds_cookies_when_present(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(download, "require_binary", lambda name: f"/usr/bin/{name}")
    config = load_config(tmp_path)
    config.cookies.write_text("# Netscape HTTP Cookie File\n")

    command = ytdlp_base(config)

    assert "--cookies" in command
    assert str(config.cookies) in command


def test_clean_metadata_value():
    assert _clean("  Some Artist  ", "fallback") == "Some Artist"
    assert _clean("", "fallback") == "fallback"
    assert _clean("NA", "fallback") == "fallback"
    assert _clean('A/B:C', "fallback") == "A-B-C"
