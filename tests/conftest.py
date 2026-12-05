from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


def make_mp3(path: Path, seconds: float = 1.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=22050:cl=mono",
            "-t",
            str(seconds),
            "-q:a",
            "9",
            str(path),
        ],
        check=True,
    )
    return path


def make_image(path: Path, size: str = "800x600", color: str = "red") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s={size}",
            "-frames:v",
            "1",
            "-f",
            "image2",
            str(path),
        ],
        check=True,
    )
    return path


@pytest.fixture(scope="session")
def ffmpeg_available() -> None:
    import shutil

    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg is required for the test suite")


@pytest.fixture
def silent_mp3_factory(ffmpeg_available):
    return make_mp3


@pytest.fixture
def image_factory(ffmpeg_available):
    return make_image


@pytest.fixture
def feed_fixture() -> bytes:
    return (Path(__file__).parent / "data" / "feed.xml").read_bytes()


def pytest_configure(config) -> None:
    # Make `mp3dl` importable when tests run without an editable install.
    src = str(Path(__file__).resolve().parents[1] / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
