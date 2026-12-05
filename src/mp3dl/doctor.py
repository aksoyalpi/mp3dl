"""Environment check: required tools, paths and detected players."""

from __future__ import annotations

import platform
import shutil
from importlib.metadata import PackageNotFoundError, version

from .config import Config, find_players
from .util import version_of


def _package_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "not installed"


def doctor(config: Config) -> None:
    print(f"python:    {platform.python_version()}")
    print(f"mutagen:   {_package_version('mutagen')}")
    print(f"feedparser: {_package_version('feedparser')}")
    print(f"yt-dlp:    {version_of(['yt-dlp', '--version'])}")
    print(f"ffmpeg:    {version_of(['ffmpeg', '-version'])}")
    print(f"rsync:     {shutil.which('rsync') or 'not found'}")
    print()
    print(f"home:      {config.home}")
    print(f"library:   {config.library}")
    print(f"inbox:     {config.inbox}")
    print(f"state:     {config.state}")
    print(f"podcasts:  {config.podcasts_file}")
    print(f"cookies:   {config.cookies if config.cookies.exists() else 'none'}")
    print()
    players = find_players()
    if players:
        for player in players:
            print(f"player:    {player}")
    else:
        print("player:    none detected (connect the player or pass a target to sync)")


__all__ = ["doctor"]
