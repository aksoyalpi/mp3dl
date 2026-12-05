from __future__ import annotations

from pathlib import Path

from mutagen.id3 import ID3

from mp3dl import tagging


def test_process_dir_writes_tags_cover_and_playlist(tmp_path: Path, silent_mp3_factory, image_factory):
    root = tmp_path / "Music"
    folder = root / "Artist" / "Album"
    for index, title in enumerate(["First", "Second", "Third"], 1):
        silent_mp3_factory(folder / f"{index:02d} - {title}.mp3")
    image_factory(folder / "cover.jpg")

    count = tagging.process_dir(
        folder,
        root,
        kind="music",
        artist="Artist",
        album="Album",
        albumartist="Artist",
        genre="Test",
    )

    assert count == 3
    assert (folder / "Album.m3u8").exists()
    playlist = (folder / "Album.m3u8").read_text(encoding="utf-8").splitlines()
    assert playlist[0] == "#EXTM3U"
    assert len([line for line in playlist if line.endswith(".mp3")]) == 3
    assert tagging.image_size(folder / "cover.jpg") == (600, 600)

    cover_data = (folder / "cover.jpg").read_bytes()
    for index, title in enumerate(["First", "Second", "Third"], 1):
        path = folder / f"{index:02d} - {title}.mp3"
        tags = ID3(path)
        assert tags.version == (2, 3, 0)
        assert str(tags["TIT2"].text[0]) == title
        assert str(tags["TPE1"].text[0]) == "Artist"
        assert str(tags["TPE2"].text[0]) == "Artist"
        assert str(tags["TALB"].text[0]) == "Album"
        assert str(tags["TRCK"].text[0]) == f"{index}/3"
        assert str(tags["TCON"].text[0]) == "Test"
        apic = [key for key in tags if key.startswith("APIC")]
        assert len(apic) == 1
        assert tags[apic[0]].data == cover_data

        with path.open("rb") as handle:
            handle.seek(-128, 2)
            assert handle.read(3) != b"TAG"


def test_process_dir_is_idempotent(tmp_path: Path, silent_mp3_factory, image_factory):
    root = tmp_path / "Music"
    folder = root / "Artist" / "Album"
    silent_mp3_factory(folder / "01 - First.mp3")
    image_factory(folder / "cover.jpg")

    tagging.process_dir(folder, root, kind="music", artist="Artist", album="Album")
    first = ID3(folder / "01 - First.mp3")
    tagging.process_dir(folder, root, kind="music", artist="Artist", album="Album")
    second = ID3(folder / "01 - First.mp3")

    assert len([key for key in second if key.startswith("APIC")]) == 1
    assert str(second["TIT2"].text[0]) == "First"
    assert str(first["TIT2"].text[0]) == str(second["TIT2"].text[0])


def test_retag_chapter_titles(tmp_path: Path, silent_mp3_factory):
    folder = tmp_path / "Music" / "Bach" / "Goldberg"
    path = silent_mp3_factory(folder / "01 - Aria.mp3")

    tagging.retag_chapter_titles(folder)

    tags = ID3(path)
    assert str(tags["TIT2"].text[0]) == "Aria"


def test_clean_stem_and_year():
    assert tagging.clean_stem("03 - Some title") == "Some title"
    assert tagging.clean_stem("001. Intro") == "Intro"
    assert tagging.year_of("2024-05-01") == "2024"
    assert tagging.year_of(None) is None
