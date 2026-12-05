"""Download podcast/audiobook RSS feeds as MP3s with tags, covers and progress."""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

import feedparser
from mutagen.id3 import APIC, ID3, TALB, TCON, TDRC, TIT2, TPE1, TPE2, TRCK, TYER

from . import tagging

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
)
AUDIO_EXT = {".mp3", ".m4a", ".m4b", ".aac", ".ogg", ".oga", ".opus", ".wav", ".flac"}


def sanitize(text: str, maxlen: int = 120) -> str:
    text = str(text)
    text = re.sub(r"[\\/]", "-", text)
    text = re.sub(r"\s*\|\s*", " - ", text)
    text = re.sub(r"\s*:\s*", " - ", text)
    text = re.sub(r'[?*"<>\x00-\x1f]', "", text)
    text = re.sub(r"\s+", " ", text).strip(" .")
    text = re.sub(r"(\s*-\s*)+$", "", text)
    return text[:maxlen].rstrip(" .-") or "untitled"


def slug(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")[:80] or "feed"


def fetch(url: str, dest: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(request, timeout=60) as response, dest.open("wb") as out:
        while True:
            chunk = response.read(1 << 16)
            if not chunk:
                break
            out.write(chunk)


def fetch_bytes(url: str) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".img") as tmp:
        fetch(url, Path(tmp.name))
        tmp.seek(0)
        return tmp.read()


def to_jpeg(src: Path, dst: Path, size: int = 600) -> bool:
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(src),
                "-vf",
                f"scale={size}:{size}:force_original_aspect_ratio=decrease",
                "-q:v",
                "3",
                str(dst),
            ],
            check=True,
        )
        return True
    except subprocess.CalledProcessError:
        return False


def to_mp3(src: Path, dst: Path, quality: int = 5) -> bool:
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(src),
                "-vn",
                "-codec:a",
                "libmp3lame",
                "-q:a",
                str(quality),
                str(dst),
            ],
            check=True,
        )
        return True
    except subprocess.CalledProcessError:
        return False


def entry_date(entry) -> dt.date:
    for key in ("published_parsed", "updated_parsed"):
        value = entry.get(key)
        if value:
            return dt.date(value.tm_year, value.tm_mon, value.tm_mday)
    return dt.date.today()


def entry_enclosure(entry) -> str | None:
    for enclosure in entry.get("enclosures", []) or []:
        href = enclosure.get("href")
        if not href:
            continue
        kind = (enclosure.get("type") or "").lower()
        suffix = Path(urllib.parse.urlparse(href).path).suffix.lower()
        if kind.startswith("audio") or suffix in AUDIO_EXT:
            return href
    return None


def load_state(path: Path) -> set[str]:
    try:
        return set(json.loads(path.read_text(encoding="utf-8")).get("done", []))
    except Exception:
        return set()


def save_state(path: Path, done: set[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"done": sorted(done)}, ensure_ascii=False, indent=1), encoding="utf-8"
    )


def write_tags(
    path: Path,
    *,
    title: str,
    show: str,
    author: str,
    date: str,
    track: int | None,
    cover: Path | None,
    genre: str,
) -> None:
    tags = ID3()
    tags.add(TIT2(encoding=3, text=title))
    tags.add(TPE1(encoding=3, text=author or show))
    tags.add(TPE2(encoding=3, text=show))
    tags.add(TALB(encoding=3, text=show))
    tags.add(TDRC(encoding=3, text=date))
    tags.add(TYER(encoding=3, text=date[:4]))
    tags.add(TCON(encoding=3, text=genre))
    if track:
        tags.add(TRCK(encoding=3, text=str(track)))
    if cover and cover.exists():
        tags.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=cover.read_bytes()))
    tags.save(path, v1=0, v2_version=3)


def run_feed(
    url: str,
    *,
    root: Path,
    state: Path,
    latest: int = 0,
    show: str | None = None,
    author: str | None = None,
    book: bool = False,
    quality: int = 5,
    dry_run: bool = False,
) -> int:
    """Download new episodes of one feed. Returns the number of new files."""
    feed = feedparser.parse(url)
    if not feed.entries:
        raise ValueError(f"No entries in feed: {url}")

    meta = feed.feed
    show = show or meta.get("title") or "Podcast"
    author = author or meta.get("author") or meta.get("itunes_author") or show
    genre = "Audiobook" if book else "Podcast"

    root = Path(root).expanduser()
    show_dir = root / sanitize(show)
    show_dir.mkdir(parents=True, exist_ok=True)
    state_file = Path(state).expanduser() / f"{slug(show)}.json"
    done = load_state(state_file)

    entries = [entry for entry in feed.entries if entry_enclosure(entry)]
    entries.sort(key=entry_date)
    if latest:
        entries = entries[-latest:]

    # Cover once per show
    cover = show_dir / "cover.jpg"
    if not cover.exists():
        image = None
        for candidate in (
            (meta.get("image") or {}).get("href"),
            (meta.get("itunes_image") or {}).get("href")
            if isinstance(meta.get("itunes_image"), dict)
            else None,
            (entries[-1].get("image") or {}).get("href") if entries else None,
        ):
            if candidate:
                image = candidate
                break
        if image:
            raw = show_dir / ".cover.src"
            try:
                fetch(image, raw)
                if not to_jpeg(raw, cover):
                    raw.replace(cover)
            except Exception as exc:
                print(f"! Cover: {exc}")
            finally:
                if raw.exists():
                    raw.unlink()

    downloaded = 0
    for entry in entries:
        guid = entry.get("id") or entry.get("link") or entry.get("title", "")
        if guid in done:
            continue
        url = entry_enclosure(entry)
        if not url:
            continue
        date = entry_date(entry).isoformat()
        title = sanitize(entry.get("title") or "Episode")
        if book:
            number = next((i for i, item in enumerate(feed.entries, 1) if item is entry), None)
            name = f"{number:03d} - {title}.mp3" if number else f"{title}.mp3"
        else:
            name = f"{date} - {title}.mp3"
        dest = show_dir / name
        if dest.exists():
            done.add(guid)
            continue
        if dry_run:
            print(f"[dry] {name}")
            continue

        suffix = Path(urllib.parse.urlparse(url).path).suffix.lower() or ".mp3"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False, dir=show_dir) as tmp:
            tmp_path = Path(tmp.name)
        try:
            print(f"downloading {name}", flush=True)
            fetch(url, tmp_path)
            if tmp_path.stat().st_size < 1024:
                raise RuntimeError("download too small")
            if suffix == ".mp3":
                tmp_path.replace(dest)
            elif not to_mp3(tmp_path, dest, quality):
                tmp_path.replace(dest.with_suffix(suffix))
                dest = dest.with_suffix(suffix)
            track = entry.get("itunes_episode")
            try:
                track = int(track) if track else None
            except (TypeError, ValueError):
                track = None
            write_tags(
                dest,
                title=entry.get("title") or title,
                show=show,
                author=author,
                date=date,
                track=track,
                cover=cover if cover.exists() else None,
                genre=genre,
            )
            done.add(guid)
            save_state(state_file, done)
            downloaded += 1
        except Exception as exc:
            print(f"! {title}: {exc}")
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

    print(f"{downloaded} new episode(s) in {show_dir}")
    if downloaded:
        tagging.process_dir(show_dir, root, kind="audiobook" if book else "podcast")
    return downloaded


__all__ = [
    "AUDIO_EXT",
    "entry_date",
    "entry_enclosure",
    "fetch",
    "fetch_bytes",
    "load_state",
    "run_feed",
    "sanitize",
    "save_state",
    "slug",
    "to_jpeg",
    "to_mp3",
    "write_tags",
]
