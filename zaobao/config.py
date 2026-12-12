"""运行配置：全部来自环境变量，缺项立即失败。

需要的环境变量：
    CONFIG            App 公共参数的 JSON（api_key / openid 等）
    API_SALT          签名盐值
    API_KEY_FRAGMENT  签名密钥片段
可选：
    TARGET_URL        海报页地址
    STATE_FILE        状态文件路径
    SCREENSHOT        海报图输出路径
    ALLOW_REPUBLISH   当天已发过时是否仍然发布（true/false）
    DRY_RUN           只抓图不发布（true/false）
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

DEFAULT_TARGET_URL = "https://zaobao.hdilp.top/poster.html"
DEFAULT_STATE_FILE = "publish_state.json"
DEFAULT_SCREENSHOT = "screenshots/zaobao.png"


class ConfigError(RuntimeError):
    """配置缺失或格式不对。"""


@dataclass(frozen=True)
class Settings:
    """一次运行所需的全部配置。"""

    common: dict[str, Any]
    api_salt: str
    api_key_fragment: str
    target_url: str
    state_file: str
    screenshot: str
    allow_republish: bool
    dry_run: bool

    @property
    def api_key(self) -> str:
        return str(self.common.get("api_key", ""))


def _as_bool(value: Any, default: bool) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def load_settings(
    env: Mapping[str, str] | None = None,
    *,
    target_url: str | None = None,
    state_file: str | None = None,
    screenshot: str | None = None,
    allow_republish: bool | None = None,
    dry_run: bool | None = None,
) -> Settings:
    """从环境变量装配配置；任何缺失都直接抛 ConfigError，不静默兜底。"""

    env = os.environ if env is None else env

    raw = env.get("CONFIG")
    if not raw:
        raise ConfigError("缺少环境变量 CONFIG（App 公共参数）")
    try:
        common = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"CONFIG 不是合法 JSON：{exc}") from exc
    if not isinstance(common, dict):
        raise ConfigError("CONFIG 必须是 JSON 对象")

    salt = (env.get("API_SALT") or "").strip()
    if not salt:
        raise ConfigError("缺少环境变量 API_SALT（签名盐值）")
    fragment = (env.get("API_KEY_FRAGMENT") or "").strip()
    if not fragment:
        raise ConfigError("缺少环境变量 API_KEY_FRAGMENT（签名密钥片段）")

    return Settings(
        common=common,
        api_salt=salt,
        api_key_fragment=fragment,
        target_url=target_url or env.get("TARGET_URL") or DEFAULT_TARGET_URL,
        state_file=state_file or env.get("STATE_FILE") or DEFAULT_STATE_FILE,
        screenshot=screenshot or env.get("SCREENSHOT") or DEFAULT_SCREENSHOT,
        allow_republish=_as_bool(
            allow_republish if allow_republish is not None else env.get("ALLOW_REPUBLISH"), True
        ),
        dry_run=_as_bool(dry_run if dry_run is not None else env.get("DRY_RUN"), False),
    )
