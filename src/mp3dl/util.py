"""Small helpers shared by the commands."""

from __future__ import annotations

import contextlib
import re
import shutil
import subprocess
import sys
from pathlib import Path


class Mp3dlError(RuntimeError):
    """A user-facing error."""


def die(message: str) -> None:
    raise Mp3dlError(message)


def sanitize_path(text: str | None) -> str:
    """Make a string safe for a FAT32 filename / directory name."""
    cleaned = re.sub(r'[/:*?"<>|]', "-", text or "")
    cleaned = re.sub(r"^[\s.]+", "", cleaned)
    cleaned = re.sub(r"[\s.]+$", "", cleaned)
    return cleaned


def need_url(url: str | None) -> str:
    if not url:
        die("URL missing. See: mp3dl --help")
    return url


def require_binary(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        die(f"Required tool not found: {name}")
    return path


def run(
    command: list[str],
    *,
    capture: bool = False,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run a command and optionally capture its output."""
    if capture:
        return subprocess.run(command, check=check, capture_output=True, text=True)
    return subprocess.run(command, check=check)


def version_of(command: list[str]) -> str:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return "not found"
    output = (result.stdout or result.stderr).strip().splitlines()
    return output[0].strip() if output else "unknown"


def prune_empty_dirs(root: Path) -> None:
    """Remove empty directories below *root* (yt-dlp leaves stray folders)."""
    if not root.is_dir():
        return
    for path in sorted(root.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if path.is_dir() and not any(path.iterdir()):
            with contextlib.suppress(OSError):
                path.rmdir()


def warn(message: str) -> None:
    print(f"! {message}", file=sys.stderr)


def info(message: str) -> None:
    print(message, flush=True)


__all__ = [
    "Mp3dlError",
    "die",
    "info",
    "need_url",
    "prune_empty_dirs",
    "require_binary",
    "run",
    "sanitize_path",
    "version_of",
    "warn",
]
