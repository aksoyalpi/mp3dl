"""Download commands: album, track, set, book and classic."""

from __future__ import annotations

import datetime as dt
import shutil
import subprocess
from pathlib import Path

from . import tagging
from .config import Config
from .util import (
    die,
    need_url,
    prune_empty_dirs,
    require_binary,
    run,
    sanitize_path,
    warn,
)

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}

ALBUM_ARTIST_FMT = "%(album_artist,artist,creator,uploader|Unknown Artist)s"
ALBUM_FMT = "%(album,playlist_title|Unknown Album)s"
DATE_META = "%(release_year,upload_date>%Y|)s:%(meta_date)s"


def ytdlp_base(config: Config) -> list[str]:
    command = [
        require_binary("yt-dlp"),
        "--no-warnings",
        "--ignore-errors",
        "--windows-filenames",
        "--trim-filenames",
        "150",
        "--write-thumbnail",
        "--convert-thumbnails",
        "jpg",
        "--embed-metadata",
        "--extract-audio",
        "--audio-format",
        "mp3",
    ]
    if config.cookies.exists():
        command += ["--cookies", str(config.cookies)]
    return command


def _metadata(url: str, *print_formats: str, playlist_item: int | None = None) -> list[str]:
    command = [require_binary("yt-dlp"), "--no-warnings", "--skip-download"]
    if playlist_item is not None:
        command += ["--playlist-items", str(playlist_item)]
    for fmt in print_formats:
        command += ["--print", fmt]
    command.append(url)
    result = run(command, capture=True)
    return (result.stdout or "").splitlines()


def _clean(value: str | None, fallback: str) -> str:
    cleaned = sanitize_path(value)
    if not cleaned or cleaned == "NA":
        return fallback
    return cleaned


def _timestamp() -> str:
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S")


def podcast(
    config: Config,
    url: str,
    *,
    latest: int = 0,
    show: str | None = None,
    author: str | None = None,
    book: bool = False,
    quality: int | None = None,
    dry_run: bool = False,
) -> None:
    need_url(url)
    config.ensure_dirs()
    quality = quality if quality is not None else 5

    if "youtube.com" in url or "youtu.be" in url:
        category = "Audiobooks" if book else "Podcasts"
        root = config.library / category
        show_name = show or "%(channel,uploader|Podcast)s"
        template = (
            f"{root}/{show_name}/"
            "%(upload_date>%Y-%m-%d)s - %(title)s.%(ext)s"
        )
        print(f"-> podcast (YouTube): {url}")
        command = ytdlp_base(config)
        if latest and ("list=" in url or "/show/" in url):
            command += ["--playlist-items", f"1-{latest}"]
        command += [
            "--audio-quality",
            str(quality),
            "-o",
            template,
            url,
        ]
        result = subprocess.run(command)
        if result.returncode != 0:
            warn("yt-dlp reported an error.")
        tagging.tag_tree(root, kind="audiobook" if book else "podcast")
        prune_empty_dirs(root)
        return

    from .podcasts import run_feed

    print(f"-> podcast (RSS): {url}")
    try:
        run_feed(
            url,
            root=config.library / ("Audiobooks" if book else "Podcasts"),
            state=config.state / "podcasts",
            latest=latest,
            show=show,
            author=author,
            book=book,
            quality=quality,
            dry_run=dry_run,
        )
    except ValueError as exc:
        die(str(exc))


def album(
    config: Config,
    url: str,
    *,
    artist: str | None = None,
    album: str | None = None,
    performer: str | None = None,
    year: str | None = None,
) -> None:
    need_url(url)
    config.ensure_dirs()
    root = config.library / "Music"
    album_artist = ""

    if "list=" in url:
        lines = [] if artist and album and year else _metadata(
            url,
            ALBUM_ARTIST_FMT,
            ALBUM_FMT,
            "%(release_year,upload_date>%Y|)s",
            playlist_item=1,
        )
        album_artist = _clean(artist or (lines[0] if lines else None), "Unknown Artist")
        album_title = _clean(album or (lines[1] if len(lines) > 1 else None), "Unknown Album")
        release_year = year or (lines[2] if len(lines) > 2 else None)
        template = (
            f"{root}/{album_artist}/{album_title}/"
            "%(playlist_index)02d - %(track,title)s.%(ext)s"
        )
    else:
        album_title = ""
        release_year = year
        template = (
            f"{root}/%(album_artist,artist,creator,uploader|Unknown Artist)s/"
            "%(album|Singles)s/%(track,title)s.%(ext)s"
        )

    print(f"-> album/playlist: {url}")
    command = ytdlp_base(config) + [
        "--audio-quality",
        config.music_quality,
        "--parse-metadata",
        f"{ALBUM_ARTIST_FMT}:%(meta_album_artist)s",
        "--parse-metadata",
        DATE_META,
        "-o",
        template,
        url,
    ]
    result = subprocess.run(command)
    if result.returncode != 0:
        warn("yt-dlp reported an error; tagging whatever was downloaded.")

    if album_artist:
        tagging.process_dir(
            root / album_artist / album_title,
            root,
            kind="music",
            artist=performer,
            album=album_title or None,
            albumartist=album_artist,
            date=f"{release_year}-01-01" if release_year else None,
        )
    else:
        tagging.tag_tree(root, kind="music")
    prune_empty_dirs(root)


def track(config: Config, url: str) -> None:
    need_url(url)
    config.ensure_dirs()
    root = config.library / "Music"
    template = (
        f"{root}/%(album_artist,artist,creator,uploader|Unknown Artist)s/"
        "%(album|Singles)s/%(track,title)s.%(ext)s"
    )
    print(f"-> single track: {url}")
    command = ytdlp_base(config) + [
        "--no-playlist",
        "--audio-quality",
        config.music_quality,
        "--parse-metadata",
        f"{ALBUM_ARTIST_FMT}:%(meta_album_artist)s",
        "--parse-metadata",
        DATE_META,
        "-o",
        template,
        url,
    ]
    result = subprocess.run(command)
    if result.returncode != 0:
        warn("yt-dlp reported an error; tagging whatever was downloaded.")
    tagging.tag_tree(root, kind="music")
    prune_empty_dirs(root)


def book(
    config: Config,
    url: str,
    *,
    author: str | None = None,
    title: str | None = None,
    quality: int | None = None,
    limit: int | None = None,
) -> None:
    need_url(url)
    config.ensure_dirs()
    quality = quality if quality is not None else int(config.book_quality)
    root = config.library / "Audiobooks"

    stage = config.inbox / f"book-{_timestamp()}"
    stage.mkdir(parents=True)
    template = str(stage / "%(title)s.%(ext)s")
    if "list=" in url or "archive.org/details/" in url:
        template = str(stage / "%(playlist_index)03d - %(title)s.%(ext)s")

    if not author or not title:
        lines = _metadata(
            url,
            "%(artist,creator,uploader|Unknown Author)s",
            "%(album,playlist_title|)s",
            "%(title)s",
            playlist_item=1,
        )
        line1 = lines[0] if lines else ""
        line2 = lines[1] if len(lines) > 1 else ""
        line3 = lines[2] if len(lines) > 2 else ""
        author = author or line1 or "Unknown Author"
        if not title:
            title = line2
            if not title or title == "NA":
                title = line3 or Path(url.split("?")[0]).name.replace("_", " ").replace("-", " ")
    author = (author or "Unknown Author").replace("/", "-")
    title = (title or "Unknown Book").replace("/", "-")

    print(f"-> audiobook: {author} - {title}")
    command = ytdlp_base(config)
    if limit:
        command += ["--playlist-items", f"1-{limit}"]
    command += ["--audio-quality", str(quality), "-o", template, url]
    result = subprocess.run(command)
    if result.returncode != 0:
        warn("yt-dlp reported an error.")

    files = [
        path
        for path in sorted(stage.iterdir())
        if path.is_file() and (path.suffix.lower() in tagging.AUDIO_EXT | IMAGE_SUFFIXES)
    ]
    if not files:
        die(f"nothing downloaded - staging directory kept: {stage}")

    final = root / author / title
    final.mkdir(parents=True, exist_ok=True)
    for path in files:
        shutil.move(str(path), str(final / path.name))
    shutil.rmtree(stage, ignore_errors=True)

    tagging.process_dir(
        final,
        root,
        kind="audiobook",
        artist=author,
        album=title,
        genre="Audiobook",
    )
    prune_empty_dirs(root)


def set_collection(
    config: Config,
    *,
    artist: str,
    album: str,
    pairs: list[str],
    genre: str | None = None,
    quality: str | None = None,
) -> None:
    if not artist or not album:
        die("set requires --artist and --album")
    if not pairs:
        die("no URLs given")
    config.ensure_dirs()
    root = config.library / "Music"
    artist = sanitize_path(artist)
    album = sanitize_path(album)
    folder = root / artist / album
    folder.mkdir(parents=True, exist_ok=True)
    quality = quality or config.music_quality

    for number, pair in enumerate(pairs, 1):
        url, _, title = pair.partition("|")
        url = url.strip()
        title = title.strip()
        if not url:
            die("empty URL in set")
        if not title:
            lines = _metadata(url, "%(title)s")
            title = lines[0] if lines else ""
        name = f"{number:02d} - {sanitize_path(title)}"
        if (folder / f"{name}.mp3").exists():
            print(f"= {name} (already present)")
            continue
        print(f"-> {name}")
        command = ytdlp_base(config) + [
            "--no-playlist",
            "--audio-quality",
            quality,
            "--parse-metadata",
            DATE_META,
            "-o",
            str(folder / f"{name}.%(ext)s"),
            url,
        ]
        result = subprocess.run(command)
        if result.returncode != 0:
            warn(f"failed: {url}")

    tagging.process_dir(
        folder,
        root,
        kind="music",
        artist=artist,
        album=album,
        albumartist=artist,
        genre=genre,
    )
    prune_empty_dirs(root)


def classic(
    config: Config,
    url: str,
    *,
    composer: str,
    work: str,
    artist: str | None = None,
    split_chapters: bool = False,
    quality: str | None = None,
) -> None:
    need_url(url)
    if not composer or not work:
        die("classic requires --composer and --work")
    config.ensure_dirs()
    composer = sanitize_path(composer)
    work = sanitize_path(work)
    artist = artist or composer
    quality = quality or config.classical_quality
    root = config.library / "Music"

    stage = config.inbox / f"classic-{_timestamp()}"
    stage.mkdir(parents=True)
    command = ytdlp_base(config)
    if split_chapters:
        template = str(stage / "source.%(ext)s")
        command += [
            "-o",
            f"chapter:{stage}/%(section_number)02d - %(section_title)s.%(ext)s",
            "--split-chapters",
        ]
    else:
        template = str(stage / "%(playlist_index)02d - %(track,title)s.%(ext)s")

    print(f"-> classical: {composer} - {work}")
    command += ["--audio-quality", quality, "-o", template, url]
    result = subprocess.run(command)
    if result.returncode != 0:
        warn("yt-dlp reported an error.")

    if split_chapters:
        for suffix in (".mp3", ".webm", ".m4a", ".opus"):
            (stage / f"source{suffix}").unlink(missing_ok=True)

    files = [
        path
        for path in sorted(stage.iterdir())
        if path.is_file() and (path.suffix.lower() in tagging.AUDIO_EXT | IMAGE_SUFFIXES)
    ]
    if not files:
        die(f"nothing downloaded - staging directory: {stage}")

    final = root / composer / work
    final.mkdir(parents=True, exist_ok=True)
    for path in files:
        destination = final / path.name
        if destination.exists():
            destination.unlink()
        shutil.move(str(path), str(destination))
    shutil.rmtree(stage, ignore_errors=True)

    if split_chapters:
        tagging.retag_chapter_titles(final)

    tagging.process_dir(
        final,
        root,
        kind="music",
        artist=artist,
        albumartist=composer,
        album=work,
        genre="Classical",
    )
    prune_empty_dirs(root)


__all__ = ["album", "book", "classic", "podcast", "set_collection", "track", "ytdlp_base"]
