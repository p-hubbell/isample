"""Config file: ~/Library/Application Support/isample/config.toml."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

APP_DIR = Path("~/Library/Application Support/isample").expanduser()
LOG_PATH = Path("~/Library/Logs/isample.log").expanduser()
DEFAULT_SAMPLES_DIR = "~/Music/iSample"


@dataclass
class Config:
    channel_id: int
    owner_id: int
    samples_dir: Path = Path(DEFAULT_SAMPLES_DIR).expanduser()
    cookies_browser: str | None = None
    retry_interval: timedelta = timedelta(hours=3)
    give_up_after: timedelta = timedelta(days=7)

    @property
    def index_csv(self) -> Path:
        return self.samples_dir / ".isample" / "index.csv"


def _int(data: dict, key: str) -> int:
    if key not in data:
        raise ValueError(f"config is missing required key: {key}")
    v = data[key]
    if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
        raise ValueError(f"config key {key} must be a positive integer (Discord ID without quotes)")
    return v


def load_config(path: Path = APP_DIR / "config.toml") -> Config:
    if not path.exists():
        raise ValueError(f"no config at {path}; copy config.example.toml there and fill in the IDs")
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Config(
        channel_id=_int(data, "channel_id"),
        owner_id=_int(data, "owner_id"),
        samples_dir=Path(data.get("samples_dir", DEFAULT_SAMPLES_DIR)).expanduser(),
        cookies_browser=data.get("cookies_browser") or None,
        retry_interval=timedelta(hours=float(data.get("retry_interval_hours", 3))),
        give_up_after=timedelta(days=float(data.get("give_up_after_days", 7))),
    )
