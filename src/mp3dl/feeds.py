"""Update all podcast subscriptions from podcasts.list."""

from __future__ import annotations

from .config import Config
from .podcasts import run_feed
from .util import die, warn


def feeds(config: Config, *, latest: int = 0, only: str | None = None, dry_run: bool = False) -> None:
    path = config.podcasts_file
    if not path.is_file():
        die(f"no subscription file found: {path}")

    print(f"-> subscriptions: {path}")
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.split("|")]
        if len(parts) < 2:
            continue
        name, url = parts[0], parts[1]
        count = parts[2] if len(parts) > 2 else ""
        author = parts[3] if len(parts) > 3 else ""
        if not url:
            continue
        if only and only.lower() not in name.lower():
            continue
        try:
            amount = latest or int(count or 3)
        except ValueError:
            amount = 3
        print(f"-- {name} (latest {amount})")
        try:
            run_feed(
                url,
                root=config.library / "Podcasts",
                state=config.state / "podcasts",
                latest=amount,
                show=name,
                author=author or None,
                quality=5,
                dry_run=dry_run,
            )
        except Exception as exc:  # one broken feed must not stop the rest
            warn(f"{name}: {exc}")


__all__ = ["feeds"]
