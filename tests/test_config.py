from __future__ import annotations

from pathlib import Path

from mp3dl.config import describe, detect_player, find_players, load_config


def test_load_config_uses_home_argument(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("MP3DL_HOME", raising=False)
    config = load_config(tmp_path)

    assert config.home == tmp_path
    assert config.library == tmp_path / "player"
    assert config.state == tmp_path / "state"
    assert config.inbox == tmp_path / "inbox"
    assert config.podcasts_file == tmp_path / "podcasts.list"
    assert config.cookies == tmp_path / "cookies.txt"


def test_load_config_uses_environment(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("MP3DL_HOME", str(tmp_path / "audio"))
    monkeypatch.setenv("MP3DL_MUSIC_QUALITY", "2")

    config = load_config()

    assert config.home == tmp_path / "audio"
    assert config.music_quality == "2"


def test_ensure_dirs(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("MP3DL_HOME", raising=False)
    config = load_config(tmp_path)

    config.ensure_dirs()

    for path in (
        tmp_path / "player" / "Music",
        tmp_path / "player" / "Audiobooks",
        tmp_path / "player" / "Podcasts",
        tmp_path / "player" / "Playlists",
        tmp_path / "inbox",
        tmp_path / "state" / "podcasts",
    ):
        assert path.is_dir()


def test_find_players(tmp_path: Path):
    card = tmp_path / "card"
    (card / ".rockbox").mkdir(parents=True)
    unrelated = tmp_path / "unrelated"
    unrelated.mkdir()

    assert find_players([tmp_path]) == [card]
    assert detect_player([tmp_path]) == card
    assert find_players([tmp_path / "missing"]) == []


def test_describe_contains_paths(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("MP3DL_HOME", raising=False)
    config = load_config(tmp_path)

    text = describe(config)

    assert str(tmp_path) in text
    assert "library:" in text
