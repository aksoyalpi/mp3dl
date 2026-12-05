from __future__ import annotations

import json
from pathlib import Path

import feedparser
import pytest

from mp3dl import podcasts


@pytest.fixture
def feed(feed_fixture):
    return feedparser.parse(feed_fixture)


def test_feed_helpers(feed):
    assert feed.feed.title == "Test Show"
    entry = feed.entries[0]
    assert podcasts.entry_enclosure(entry) == "https://example.com/ep1.mp3"
    assert podcasts.entry_date(entry).isoformat() == "2025-12-01"
    assert podcasts.entry_enclosure(feed.entries[1]) == "https://example.com/ep2.mp3"


def test_sanitize_and_slug():
    assert podcasts.sanitize('A/B: "C"?') == "A-B - C"
    assert podcasts.slug("Test Show!") == "test-show"
    assert podcasts.sanitize("") == "untitled"


def test_state_roundtrip(tmp_path: Path):
    state = tmp_path / "state" / "show.json"
    assert podcasts.load_state(state) == set()
    podcasts.save_state(state, {"a", "b"})
    assert podcasts.load_state(state) == {"a", "b"}
    assert json.loads(state.read_text(encoding="utf-8"))["done"] == ["a", "b"]


def test_run_feed_downloads_and_skips_known_episodes(
    tmp_path: Path,
    feed_fixture,
    silent_mp3_factory,
    image_factory,
    monkeypatch,
):
    feed = feedparser.parse(feed_fixture)
    monkeypatch.setattr(podcasts.feedparser, "parse", lambda url: feed)

    def fake_fetch(url: str, dest: Path) -> None:
        if url.endswith(".jpg"):
            image_factory(Path(dest))
        else:
            silent_mp3_factory(Path(dest))

    monkeypatch.setattr(podcasts, "fetch", fake_fetch)

    root = tmp_path / "Podcasts"
    state = tmp_path / "state"
    downloaded = podcasts.run_feed(
        "https://example.com/feed.xml",
        root=root,
        state=state,
        quality=9,
    )

    assert downloaded == 2
    show = root / "Test Show"
    episodes = sorted(show.glob("*.mp3"))
    assert len(episodes) == 2
    assert (show / "cover.jpg").exists()
    assert (show / "Test Show.m3u8").exists()
    saved = json.loads((state / "test-show.json").read_text(encoding="utf-8"))
    assert saved["done"] == ["ep-1", "ep-2"]

    again = podcasts.run_feed(
        "https://example.com/feed.xml",
        root=root,
        state=state,
        quality=9,
    )
    assert again == 0


def test_run_feed_dry_run(
    tmp_path: Path,
    feed_fixture,
    monkeypatch,
):
    feed = feedparser.parse(feed_fixture)
    monkeypatch.setattr(podcasts.feedparser, "parse", lambda url: feed)
    monkeypatch.setattr(podcasts, "fetch", lambda url, dest: None)

    downloaded = podcasts.run_feed(
        "https://example.com/feed.xml",
        root=tmp_path / "Podcasts",
        state=tmp_path / "state",
        dry_run=True,
    )

    assert downloaded == 0
    assert not list((tmp_path / "Podcasts").rglob("*.mp3"))
