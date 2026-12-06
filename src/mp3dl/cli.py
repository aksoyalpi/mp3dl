"""Command line interface for mp3dl."""

from __future__ import annotations

import argparse
import sys

from . import __version__, download
from .config import load_config
from .doctor import doctor
from .feeds import feeds
from .sync import sync
from .util import Mp3dlError

DESCRIPTION = """\
Download music, audiobooks and podcasts as player-ready MP3s.

Every album/book/show folder gets ID3v2.3 tags, a square cover and an .m3u8
playlist. The default library is ~/Music/player, which is copied 1:1 to the
player's microSD card.
"""

EPILOG = """\
examples:
  mp3dl album "https://music.youtube.com/playlist?list=..."
  mp3dl track "https://www.youtube.com/watch?v=..."
  mp3dl set --artist "Artist" --album "Album" "URL|Title" "URL|Title"
  mp3dl classic "URL" --composer "Bach" --work "Goldberg Variations"
  mp3dl book "https://archive.org/details/..." --limit 3
  mp3dl podcast "https://example.com/feed.xml" --latest 5
  mp3dl feeds --latest 3
  mp3dl sync

Only download content you have the rights to use (public domain, Creative
Commons, your own uploads or purchases).
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mp3dl",
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--home",
        metavar="DIR",
        help="library home (default: $MP3DL_HOME or ~/Music)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    p = sub.add_parser("album", aliases=["playlist"], help="download a YouTube Music album/playlist")
    p.add_argument("url")
    p.add_argument("--artist", help="album artist (overrides metadata)")
    p.add_argument("--album", help="album title (overrides metadata)")
    p.add_argument("--performer", help="track artist for every track")
    p.add_argument("--year", help="release year")

    p = sub.add_parser("track", aliases=["song"], help="download a single track")
    p.add_argument("url")

    p = sub.add_parser("set", aliases=["collection", "videos"], help="combine videos into one album")
    p.add_argument("--artist", required=True)
    p.add_argument("--album", required=True)
    p.add_argument("--genre")
    p.add_argument("--quality", help="LAME VBR quality (0-9)")
    p.add_argument("pairs", nargs="+", metavar="URL|TITLE")

    p = sub.add_parser("book", aliases=["audiobook", "abook"], help="download an audiobook")
    p.add_argument("url")
    p.add_argument("--author")
    p.add_argument("--title")
    p.add_argument("--limit", type=int, help="only the first N chapters")
    p.add_argument("--quality", type=int, help="LAME VBR quality (0-9)")

    p = sub.add_parser("classic", aliases=["klassik"], help="download a classical work")
    p.add_argument("url")
    p.add_argument("--composer", required=True)
    p.add_argument("--work", required=True)
    p.add_argument("--artist", help="performer (defaults to composer)")
    p.add_argument("--split-chapters", action="store_true")
    p.add_argument("--quality", help="LAME VBR quality (0-9)")

    p = sub.add_parser("podcast", aliases=["feed"], help="download a podcast (RSS or YouTube)")
    p.add_argument("url")
    p.add_argument("--latest", type=int, default=0, help="RSS: N newest episodes; playlist: first N items")
    p.add_argument("--show", help="override the show/book title")
    p.add_argument("--author", help="override the author")
    p.add_argument("--book", action="store_true", help="store as audiobook")
    p.add_argument("--quality", type=int, help="LAME VBR quality (0-9)")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("feeds", aliases=["abos"], help="update all subscriptions")
    p.add_argument("--latest", type=int, default=0, help="override episode count for every feed")
    p.add_argument("--only", help="only feeds whose name contains this text")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("sync", aliases=["copy"], help="copy the library to the player")
    p.add_argument("target", nargs="?", help="mount point (auto-detected by default)")
    p.add_argument("--dry-run", action="store_true")

    sub.add_parser("doctor", help="check tools, paths and players")

    return parser


def dispatch(args: argparse.Namespace, config) -> None:
    command = args.command

    if command in {"album", "playlist"}:
        download.album(
            config,
            args.url,
            artist=args.artist,
            album=args.album,
            performer=args.performer,
            year=args.year,
        )
    elif command in {"track", "song"}:
        download.track(config, args.url)
    elif command in {"set", "collection", "videos"}:
        download.set_collection(
            config,
            artist=args.artist,
            album=args.album,
            pairs=args.pairs,
            genre=args.genre,
            quality=args.quality,
        )
    elif command in {"book", "audiobook", "abook"}:
        download.book(
            config,
            args.url,
            author=args.author,
            title=args.title,
            quality=args.quality,
            limit=args.limit,
        )
    elif command in {"classic", "klassik"}:
        download.classic(
            config,
            args.url,
            composer=args.composer,
            work=args.work,
            artist=args.artist,
            split_chapters=args.split_chapters,
            quality=args.quality,
        )
    elif command in {"podcast", "feed"}:
        download.podcast(
            config,
            args.url,
            latest=args.latest,
            show=args.show,
            author=args.author,
            book=args.book,
            quality=args.quality,
            dry_run=args.dry_run,
        )
    elif command in {"feeds", "abos"}:
        feeds(
            config,
            latest=args.latest,
            only=args.only,
            dry_run=args.dry_run,
        )
    elif command in {"sync", "copy"}:
        sync(config, args.target, dry_run=args.dry_run)
    elif command == "doctor":
        doctor(config)
    else:  # pragma: no cover - argparse rejects unknown commands
        raise Mp3dlError(f"unknown command: {command}")


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0] == "help":
        arguments[0] = "--help"

    parser = build_parser()
    args = parser.parse_args(arguments)
    if not getattr(args, "command", None):
        parser.print_help()
        return 1

    config = load_config(args.home)
    try:
        dispatch(args, config)
    except Mp3dlError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nAborted.", file=sys.stderr)
        return 130
    return 0


__all__ = ["build_parser", "dispatch", "main"]
