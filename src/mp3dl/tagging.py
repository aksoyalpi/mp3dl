"""Player-friendly MP3 tags: ID3v2.3, embedded cover, cover.jpg and .m3u8."""

from __future__ import annotations

import contextlib
import re
import subprocess
import sys
from pathlib import Path

from mutagen.id3 import (
    APIC,
    ID3,
    TALB,
    TCON,
    TIT2,
    TPE1,
    TPE2,
    TRCK,
    TYER,
    ID3NoHeaderError,
)
from mutagen.mp3 import MP3

AUDIO_EXT = {".mp3"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
COVER_SIZE = 600  # small covers work best on the Y1/Rockbox

GENRE_BY_KIND = {
    "music": None,
    "audiobook": "Audiobook",
    "podcast": "Podcast",
}


def load_tags(path: Path) -> ID3:
    try:
        return ID3(path)
    except ID3NoHeaderError:
        return ID3()


def make_cover(src: Path, dst: Path, size: int = COVER_SIZE) -> None:
    """Center-crop to a square; players display square covers best."""
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(src),
            "-vf",
            f"scale={size}:{size}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={size}:{size}",
            "-q:v",
            "3",
            str(dst),
        ],
        check=True,
    )


def image_size(path: Path) -> tuple[int, int] | None:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    try:
        width, height = (int(value) for value in result.stdout.strip().split(","))
        return width, height
    except Exception:
        return None


def needs_square_cover(path: Path, size: int = COVER_SIZE) -> bool:
    dimensions = image_size(path)
    if dimensions is None:
        return False
    width, height = dimensions
    return width != height or width > size


def strip_id3v1(path: Path) -> None:
    """Remove old ID3v1 tags at the end of the file (avoids stale duplicates)."""
    with path.open("r+b") as handle:
        if handle.seek(0, 2) < 128:
            return
        handle.seek(-128, 2)
        if handle.read(3) == b"TAG":
            handle.seek(-128, 2)
            handle.truncate()


def clean_stem(stem: str) -> str:
    """'03 - Some title' -> 'Some title'."""
    cleaned = re.sub(r"^\s*\d{1,4}\s*[-–.]\s*", "", stem).strip()
    return cleaned or stem


def first_text(tags: ID3, key: str) -> str | None:
    frame = tags.get(key)
    if frame is None:
        return None
    text = getattr(frame, "text", None)
    if not text:
        return None
    return str(text[0])


def year_of(value: str | None) -> str | None:
    if not value:
        return None
    match = re.match(r"\s*(\d{4})", str(value))
    return match.group(1) if match else None


def process_dir(
    folder: Path,
    root: Path,
    kind: str = "music",
    artist: str | None = None,
    album: str | None = None,
    albumartist: str | None = None,
    date: str | None = None,
    genre: str | None = None,
) -> int:
    folder = Path(folder)
    mp3s = sorted(
        path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in AUDIO_EXT
    )
    if not mp3s:
        return 0

    # Fallback from the folder tree: <Root>/<Artist>/<Album>/...
    try:
        rel = folder.relative_to(root)
    except ValueError:
        rel = Path(folder.name)
    parts = rel.parts
    if len(parts) >= 2:
        dir_artist, dir_album = parts[-2], parts[-1]
    else:
        dir_artist, dir_album = None, parts[-1]

    given_artist, given_album, given_genre = artist, album, genre
    artist = artist or dir_artist or "Unknown Artist"
    album = album or dir_album or folder.name
    genre = genre or GENRE_BY_KIND.get(kind)

    # Cover: reuse an existing cover.jpg, otherwise the first image (yt-dlp thumbnail)
    cover = folder / "cover.jpg"
    images = [path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXT]
    src: Path | None = None
    if cover.exists():
        if needs_square_cover(cover):
            src = cover
    elif images:
        src = sorted(images, key=lambda path: path.stat().st_size, reverse=True)[0]
    if src is not None:
        tmp = folder / ".cover.tmp.jpg"
        try:
            make_cover(src, tmp)
            tmp.replace(cover)
        except subprocess.CalledProcessError:
            if src != cover:
                src.replace(cover)
        finally:
            if tmp.exists():
                tmp.unlink()
    # Remove single yt-dlp thumbnails
    for path in images:
        if path != cover and path.exists():
            path.unlink()
    if not cover.exists():
        cover = None

    total = len(mp3s)
    for index, path in enumerate(mp3s, 1):
        tags = load_tags(path)

        if "TIT2" not in tags:
            tags.add(TIT2(encoding=3, text=clean_stem(path.stem)))
        if kind == "audiobook":
            current = first_text(tags, "TIT2")
            if current:
                stripped = re.sub(r"^\s*\d{1,3}\s*-\s*", "", current)
                if stripped and stripped != current:
                    tags.delall("TIT2")
                    tags.add(TIT2(encoding=3, text=stripped))

        if given_artist:
            tags.delall("TPE1")
            tags.add(TPE1(encoding=3, text=given_artist))
        elif "TPE1" not in tags:
            tags.add(TPE1(encoding=3, text=artist))
        if given_album:
            tags.delall("TALB")
            tags.add(TALB(encoding=3, text=given_album))
        elif "TALB" not in tags:
            tags.add(TALB(encoding=3, text=album))
        if "TPE2" not in tags or albumartist:
            tags.delall("TPE2")
            tags.add(TPE2(encoding=3, text=albumartist or first_text(tags, "TPE1") or artist))

        year = year_of(date) or year_of(first_text(tags, "TDRC")) or year_of(first_text(tags, "TYER"))
        for key in ("TDRC", "TYER", "TDAT", "TIME"):
            if key in tags:
                del tags[key]
        if year:
            tags.add(TYER(encoding=3, text=year))

        if given_genre:
            tags.delall("TCON")
            tags.add(TCON(encoding=3, text=given_genre))
        elif genre and "TCON" not in tags:
            tags.add(TCON(encoding=3, text=genre))
        if kind in ("music", "audiobook"):
            tags.add(TRCK(encoding=3, text=f"{index}/{total}"))

        if cover is not None:
            cover_data = cover.read_bytes()
            existing = [key for key in tags if key.startswith("APIC")]
            if not any(tags[key].data == cover_data for key in existing):
                for key in existing:
                    del tags[key]
                tags.add(
                    APIC(
                        encoding=3,
                        mime="image/jpeg",
                        type=3,
                        desc="Cover",
                        data=cover_data,
                    )
                )

        # Drop YouTube descriptions and source URLs; the player does not need them
        for key in [key for key in tags if key.startswith("COMM")]:
            del tags[key]
        for key in [key for key in tags if key.startswith("TXXX:")]:
            desc = getattr(tags[key], "desc", "").lower()
            if desc in {"synopsis", "description", "purl"}:
                del tags[key]

        with contextlib.suppress(Exception):
            tags.update_to_v23()
        tags.save(path, v1=0, v2_version=3)
        strip_id3v1(path)

    write_playlist(folder, mp3s, artist)
    return total


def write_playlist(folder: Path, mp3s: list[Path], fallback_artist: str) -> None:
    lines = ["#EXTM3U"]
    for path in mp3s:
        duration = 0
        artist, title = fallback_artist, path.stem
        try:
            audio = MP3(path)
            duration = int(audio.info.length)
            if audio.tags is not None:
                artist = first_text(audio.tags, "TPE1") or artist
                title = first_text(audio.tags, "TIT2") or title
        except Exception:
            pass
        lines.append(f"#EXTINF:{duration},{artist} - {title}")
        lines.append(path.name)
    (folder / f"{folder.name}.m3u8").write_text("\n".join(lines) + "\n", encoding="utf-8")


def tag_tree(root: Path, kind: str = "music") -> int:
    """Tag every directory below *root* that contains MP3 files."""
    dirs = sorted(
        {
            path.parent
            for path in root.rglob("*")
            if path.is_file() and path.suffix.lower() in AUDIO_EXT
        }
    )
    files = 0
    for folder in dirs:
        try:
            files += process_dir(folder, root, kind=kind)
        except Exception as exc:  # one broken file must not stop the whole run
            print(f"! {folder}: {exc}", file=sys.stderr)
    return files


def retag_chapter_titles(folder: Path) -> None:
    """Use the chapter filename as TIT2 after yt-dlp split a long video."""
    for path in sorted(Path(folder).glob("*.mp3")):
        title = re.sub(r"^\d{2,3}\s*-\s*", "", path.stem).strip()
        if not title:
            continue
        try:
            tags = ID3(path)
        except ID3NoHeaderError:
            tags = ID3()
        tags.delall("TIT2")
        tags.add(TIT2(encoding=3, text=title))
        tags.save(path, v1=0, v2_version=3)


__all__ = [
    "AUDIO_EXT",
    "COVER_SIZE",
    "IMAGE_EXT",
    "clean_stem",
    "first_text",
    "image_size",
    "load_tags",
    "make_cover",
    "needs_square_cover",
    "process_dir",
    "retag_chapter_titles",
    "strip_id3v1",
    "tag_tree",
    "write_playlist",
    "year_of",
]
