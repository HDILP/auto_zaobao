"""配置加载：缺项必须直接失败，不静默兜底。"""

import json

import pytest

from zaobao.config import DEFAULT_TARGET_URL, ConfigError, load_settings


def _env(**extra):
    env = {
        "CONFIG": json.dumps({"api_key": "K", "openid": "O"}),
        "API_SALT": "s",
        "API_KEY_FRAGMENT": "f",
    }
    env.update(extra)
    return env


def test_load_settings_ok():
    s = load_settings(_env())
    assert s.api_key == "K"
    assert s.target_url == DEFAULT_TARGET_URL
    assert s.allow_republish is True
    assert s.dry_run is False


def test_missing_config_raises():
    env = _env()
    env.pop("CONFIG")
    with pytest.raises(ConfigError):
        load_settings(env)


def test_bad_json_raises():
    with pytest.raises(ConfigError):
        load_settings(_env(CONFIG="{oops"))


def test_config_must_be_object():
    with pytest.raises(ConfigError):
        load_settings(_env(CONFIG="[1,2]"))


def test_missing_salt_raises():
    env = _env()
    env.pop("API_SALT")
    with pytest.raises(ConfigError):
        load_settings(env)


def test_missing_fragment_raises():
    env = _env()
    env.pop("API_KEY_FRAGMENT")
    with pytest.raises(ConfigError):
        load_settings(env)


def test_overrides_win():
    s = load_settings(_env(TARGET_URL="https://x"), target_url="https://y", dry_run=True)
    assert s.target_url == "https://y"
    assert s.dry_run is True
