"""Path configuration and player detection."""

from __future__ import annotations

import getpass
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_HOME = "~/Music"


@dataclass(frozen=True)
class Config:
    """All paths used by mp3dl.

    The defaults mirror the original layout so an existing library keeps
    working without any migration:

        ~/Music/player/          library that is copied to the player
        ~/Music/inbox/           staging area for downloads
        ~/Music/state/           podcast progress
        ~/Music/podcasts.list    subscriptions
        ~/Music/cookies.txt      optional yt-dlp cookies
    """

    home: Path
    library: Path
    state: Path
    inbox: Path
    podcasts_file: Path
    cookies: Path
    music_quality: str = "0"
    book_quality: str = "5"
    classical_quality: str = "0"

    def ensure_dirs(self) -> None:
        for path in (
            self.library / "Music",
            self.library / "Audiobooks",
            self.library / "Podcasts",
            self.library / "Playlists",
            self.inbox,
            self.state / "podcasts",
        ):
            path.mkdir(parents=True, exist_ok=True)

    def with_home(self, home: str | Path) -> Config:
        return load_config(home)


def load_config(home: str | Path | None = None) -> Config:
    raw = home or os.environ.get("MP3DL_HOME") or DEFAULT_HOME
    base = Path(raw).expanduser()
    if not base.is_absolute():
        base = base.resolve()
    return Config(
        home=base,
        library=base / "player",
        state=base / "state",
        inbox=base / "inbox",
        podcasts_file=base / "podcasts.list",
        cookies=base / "cookies.txt",
        music_quality=os.environ.get("MP3DL_MUSIC_QUALITY", "0"),
        book_quality=os.environ.get("MP3DL_BOOK_QUALITY", "5"),
        classical_quality=os.environ.get("MP3DL_CLASSICAL_QUALITY", "0"),
    )


def media_roots() -> list[Path]:
    """Directories where removable media is mounted on Linux."""
    user = os.environ.get("USER") or getpass.getuser()
    return [Path("/run/media") / user, Path("/media") / user]


def find_players(roots: list[Path] | None = None) -> list[Path]:
    """Return mount points that contain a Rockbox ``.rockbox`` directory."""
    found: list[Path] = []
    for root in roots if roots is not None else media_roots():
        if not root.is_dir():
            continue
        for marker in root.glob("**/.rockbox"):
            try:
                depth = len(marker.relative_to(root).parts)
            except ValueError:
                continue
            if depth <= 4 and marker.is_dir():
                found.append(marker.parent)
    return sorted(set(found))


def detect_player(roots: list[Path] | None = None) -> Path | None:
    players = find_players(roots)
    return players[0] if players else None


def describe(config: Config) -> str:
    return "\n".join(
        [
            f"home:      {config.home}",
            f"library:   {config.library}",
            f"inbox:     {config.inbox}",
            f"state:     {config.state}",
            f"podcasts:  {config.podcasts_file}",
            f"cookies:   {config.cookies}",
        ]
    )


__all__ = [
    "Config",
    "DEFAULT_HOME",
    "describe",
    "detect_player",
    "find_players",
    "load_config",
    "media_roots",
]
