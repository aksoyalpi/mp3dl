"""Copy the local library to a Rockbox / Better-Y player."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .config import Config, find_players
from .util import die

CATEGORIES = ("Music", "Audiobooks", "Podcasts", "Playlists")


def filesystem_type(path: Path) -> str:
    result = subprocess.run(
        ["stat", "-f", "-c", "%T", str(path)],
        capture_output=True,
        text=True,
    )
    return (result.stdout or "?").strip() or "?"


def sync(config: Config, destination: str | Path | None = None, *, dry_run: bool = False) -> None:
    if destination is None:
        players = find_players()
        if not players:
            die(
                "No Rockbox player found. Connect the player or pass a target: "
                "mp3dl sync /run/media/$USER/PLAYER"
            )
        destination = players[0]
        if len(players) > 1:
            print(f"Multiple players found, using: {destination}")

    dest = Path(destination).expanduser()
    if not dest.is_dir():
        die(f"target does not exist: {dest}")

    fstype = filesystem_type(dest)
    if fstype not in {"vfat", "msdos", "exfat", "fuseblk"}:
        print(f"! filesystem '{fstype}' - Rockbox works best with FAT32/exFAT.")

    if shutil.which("rsync") is None:
        die("rsync is required for sync")

    print(f"-> syncing to {dest} ({fstype})")
    for category in CATEGORIES:
        source = config.library / category
        target = dest / category
        if not source.is_dir():
            continue
        target.mkdir(parents=True, exist_ok=True)
        command = [
            "rsync",
            "-rlt",
            "--info=progress2",
            "--human-readable",
            "--exclude",
            ".cover.src",
            "--exclude",
            ".state",
        ]
        if dry_run:
            command.append("--dry-run")
        command += [f"{source}/", f"{target}/"]
        result = subprocess.run(command)
        if result.returncode != 0:
            die(f"rsync failed for {category}")

    if dry_run:
        print("Dry run: nothing was copied.")
        return

    subprocess.run(["sync"], check=False)
    print("Done. On the player: Settings -> Update database.")
    mount = subprocess.run(
        ["findmnt", "-n", "-o", "SOURCE", "-T", str(dest)],
        capture_output=True,
        text=True,
    )
    source = (mount.stdout or "").strip()
    if source:
        print(f'Eject with: udisksctl unmount -b "{source}"')


__all__ = ["CATEGORIES", "filesystem_type", "sync"]
