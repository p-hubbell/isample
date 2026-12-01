from datetime import timedelta
from pathlib import Path

import pytest

from isample.config import load_config


def test_config_defaults(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text("channel_id = 111\nowner_id = 222\n")
    c = load_config(p)
    assert (c.channel_id, c.owner_id) == (111, 222)
    assert c.samples_dir == Path("~/Music/iSample").expanduser()
    assert c.cookies_browser is None
    assert c.retry_interval == timedelta(hours=3) and c.give_up_after == timedelta(days=7)


def test_config_overrides(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text('channel_id = 1\nowner_id = 2\nsamples_dir = "~/S"\ncookies_browser = "chrome"\n'
                 "retry_interval_hours = 4\ngive_up_after_days = 2\n")
    c = load_config(p)
    assert c.samples_dir == Path("~/S").expanduser() and c.cookies_browser == "chrome"
    assert c.retry_interval == timedelta(hours=4) and c.give_up_after == timedelta(days=2)


def test_missing_key_is_named(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text("channel_id = 1\n")
    with pytest.raises(ValueError, match="owner_id"):
        load_config(p)


def test_ids_must_be_integers(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text('channel_id = "abc"\nowner_id = 2\n')
    with pytest.raises(ValueError, match="channel_id"):
        load_config(p)


def test_missing_file_explains(tmp_path):
    with pytest.raises(ValueError, match="config.example.toml"):
        load_config(tmp_path / "nope.toml")


def test_example_config_loads():
    c = load_config(Path(__file__).parents[1] / "config.example.toml")
    assert c.channel_id > 0 and c.owner_id > 0
