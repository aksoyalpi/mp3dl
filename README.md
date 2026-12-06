# mp3dl

[![CI](https://github.com/aksoyalpi/mp3dl/actions/workflows/ci.yml/badge.svg)](https://github.com/aksoyalpi/mp3dl/actions/workflows/ci.yml)

`mp3dl` downloads music, audiobooks and podcasts and turns them into a tidy,
player-ready MP3 library: ID3v2.3 tags, square cover art, numbered tracks and
`.m3u8` playlists. The default target is a Rockbox/Better-Y player such as the
Innioasis Y1, but any player that reads MP3s from a FAT32 microSD card works.

## Features

- **Albums and playlists** from YouTube / YouTube Music, with one folder per album.
- **Single tracks**, hand-curated **sets** and full **audiobooks**.
- **Classical works** with composer, work and performer mapped to the right tags.
- **Podcasts** via RSS or YouTube, with per-feed progress so old episodes are skipped.
- **Player-friendly output**: ID3v2.3, `TPE1`/`TPE2`/`TALB`/`TRCK`/`TYER`, 600×600
  `cover.jpg` plus embedded cover, and an `.m3u8` per folder.
- **One-command sync** to a detected Rockbox player using `rsync`.

## Requirements

- Linux (paths for removable media are auto-detected under `/run/media` and `/media`)
- Python 3.11+
- [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) and `ffmpeg` on `PATH`
- `rsync` for `mp3dl sync` (optional)

On Arch Linux:

```bash
sudo pacman -S ffmpeg yt-dlp rsync
```

## Installation

With [uv](https://docs.astral.sh/uv/):

```bash
uv tool install "git+https://github.com/aksoyalpi/mp3dl"
```

Or from a local checkout:

```bash
git clone https://github.com/aksoyalpi/mp3dl
cd mp3dl
uv tool install --editable .
```

With pipx:

```bash
pipx install .
```

The `mp3dl` executable is placed in `~/.local/bin`.

## Quick start

```bash
# One album from YouTube Music
mp3dl album "https://music.youtube.com/playlist?list=OLAK5uy_..."

# Fix or override the album metadata while downloading
mp3dl album "URL" --artist "Artist" --album "Album" --performer "Artist" --year 1979

# A single track
mp3dl track "https://www.youtube.com/watch?v=..."

# Several videos as one album, in the given order
mp3dl set --artist "Artist" --album "Album" \
  "https://www.youtube.com/watch?v=...|First track" \
  "https://www.youtube.com/watch?v=...|Second track"

# An audiobook (only the first three chapters)
mp3dl book "https://archive.org/details/art_of_war_librivox" --limit 3

# A classical work
mp3dl classic "https://www.youtube.com/watch?v=..." \
  --composer "Johann Sebastian Bach" --work "Goldberg Variations"

# A podcast, newest five episodes
mp3dl podcast "https://example.com/feed.xml" --latest 5

# Copy everything to the connected player
mp3dl sync
```

## Commands

| Command | Purpose |
|---|---|
| `mp3dl album <URL> [--artist X] [--album Y] [--performer Z] [--year YYYY]` | Download a YouTube Music album or playlist |
| `mp3dl track <URL>` | Download one track and ignore playlist parameters |
| `mp3dl set --artist X --album Y "URL\|Title" ...` | Combine videos into one album |
| `mp3dl book <URL> [--author X] [--title Y] [--limit N]` | Download an audiobook |
| `mp3dl classic <URL> --composer X --work Y [--artist Z]` | Download a classical work |
| `mp3dl podcast <URL> [--latest N] [--show X] [--book]` | Download an RSS feed or YouTube channel |
| `mp3dl feeds [--latest N] [--only NAME]` | Update every subscription in `podcasts.list` |
| `mp3dl sync [TARGET]` | Copy the library to the player |
| `mp3dl doctor` | Check tools, paths and detected players |

Aliases are available for the common cases: `playlist`, `song`, `collection`,
`videos`, `audiobook`, `abook`, `klassik`, `feed`, `abos`, `copy`.

## Library layout

The default home is `~/Music`:

```text
~/Music/
├── player/                         # exactly what is copied to the player
│   ├── Music/<Artist>/<Album>/01 - Title.mp3
│   ├── Audiobooks/<Author>/<Book>/001 - Chapter.mp3
│   ├── Podcasts/<Show>/2026-12-05 - Episode.mp3
│   └── Playlists/
├── podcasts.list                   # subscriptions
├── cookies.txt                     # optional yt-dlp cookies
├── inbox/                          # staging for audiobooks and classical works
└── state/podcasts/                 # podcast progress
```

Every album, book and show folder gets:

- `<Folder>.m3u8` with `#EXTINF` entries
- `cover.jpg` (600×600, center-cropped)
- an embedded cover in every MP3

## Configuration

All paths can be changed with environment variables or the global `--home`
option:

```bash
MP3DL_HOME=/mnt/music mp3dl album "URL"
mp3dl --home /mnt/music doctor
```

| Variable | Default | Meaning |
|---|---|---|
| `MP3DL_HOME` | `~/Music` | Base directory for the library, state and subscriptions |
| `MP3DL_MUSIC_QUALITY` | `0` | LAME VBR quality for music/albums |
| `MP3DL_BOOK_QUALITY` | `5` | LAME VBR quality for audiobooks |
| `MP3DL_CLASSICAL_QUALITY` | `0` | LAME VBR quality for classical works |

Existing `~/Music/player` libraries from older versions keep working without
migration.

## Podcast subscriptions

Create `~/Music/podcasts.list` (see `examples/podcasts.list.example`):

```text
# Name|RSS feed|number of newest episodes|author (optional)
The Daily|https://feeds.simplecast.com/54nAGcIl|3|The New York Times
My Show|https://example.com/feed.xml|5|Host Name
```

Then run:

```bash
mp3dl feeds              # use the count from the file
mp3dl feeds --latest 2   # override the count once
mp3dl feeds --only daily # only matching names
```

Progress is stored in `~/Music/state/podcasts/`, so only new episodes are
downloaded. `--dry-run` shows what would be downloaded.

## Player sync

1. Connect the player in USB storage mode.
2. Run `mp3dl sync`. The player is detected by its `.rockbox` directory, or pass
   the mount point explicitly.
3. On the player, refresh the media database (Rockbox: *Settings → Update
   database*; Better-Y: *Update library*).
4. Eject safely.

`sync` copies `Music`, `Audiobooks`, `Podcasts` and `Playlists` without
`--delete`, so files that only exist on the card are left alone. Use
`mp3dl sync --dry-run` to preview. The card should be FAT32 or exFAT.

## Tags and covers

- ID3v2.3 tags via [mutagen](https://mutagen.readthedocs.io/); ID3v1 remnants are removed.
- `TPE1` artist, `TPE2` album artist, `TALB` album, `TRCK` track number, `TYER` year.
- Existing titles are preserved; a missing title is derived from the filename.
- The largest image in the folder becomes `cover.jpg`; it is center-cropped to
  600×600 and embedded as `APIC`.
- YouTube descriptions and source URLs are stripped.

Classical downloads use the layout `Music/<Composer>/<Work>` with
`TPE1=<performer>`, `TPE2=<composer>`, `TALB=<work>` and
`TCON=Classical`. Audiobooks use `Audiobooks/<Author>/<Book>` and numbered
chapters.

## Troubleshooting

**“Sign in to confirm you're not a bot” / age restrictions**

Export cookies from your browser and save them as `~/Music/cookies.txt`.
`mp3dl` passes the file to `yt-dlp` automatically.

**`yt-dlp` is out of date**

Update it through your package manager (for example `sudo pacman -Syu yt-dlp`)
rather than `yt-dlp -U`.

**A track is missing**

Run the same command again. Existing files are kept and only missing tracks are
downloaded.

**No player found**

Pass the mount point directly:

```bash
mp3dl sync /run/media/$USER/YOUR-CARD
```

## Development

```bash
git clone https://github.com/aksoyalpi/mp3dl
cd mp3dl
uv sync --extra dev
uv run pytest
uv run ruff check .
```

The test suite generates tiny silent MP3s with `ffmpeg` and does not touch the
network.

## Legal

`mp3dl` is a wrapper around `yt-dlp` and `ffmpeg`. Use it only for content you
have the right to download: public domain works, Creative Commons material,
your own uploads, or content you have purchased. Downloading from YouTube may
violate its terms of service, and redistributing copyrighted media is not
permitted. You are responsible for how you use this tool.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
