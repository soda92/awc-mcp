"""配置读取：环境变量优先，其次 ~/.config/awc-mcp/config.json。"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CONFIG_PATH = "~/.config/awc-mcp/config.json"


class ConfigError(RuntimeError):
    """配置缺失或格式错误。"""


@dataclass(frozen=True)
class Config:
    base_url: str
    token: str

    def public_dict(self) -> dict:
        return {"base_url": self.base_url, "token": "***" if self.token else ""}


def config_path() -> Path:
    raw = os.environ.get("AWC_MCP_CONFIG") or DEFAULT_CONFIG_PATH
    return Path(raw).expanduser()


def load_config() -> Config:
    data = {}
    path = config_path()
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ConfigError(f"无法读取配置文件 {path}: {exc}") from exc
        if not isinstance(data, dict):
            raise ConfigError(f"配置文件格式错误 {path}: 顶层必须是对象")

    base_url = str(
        os.environ.get("AWC_BASE_URL") or data.get("base_url") or ""
    ).strip()
    token = str(
        os.environ.get("AWC_API_TOKEN") or data.get("token") or ""
    ).strip()
    if not base_url:
        raise ConfigError(
            "缺少 AWC base_url：请设置环境变量 AWC_BASE_URL，或写入 "
            f"{path} 的 base_url 字段"
        )
    if not token:
        raise ConfigError(
            "缺少 AWC API token：请设置环境变量 AWC_API_TOKEN，或写入 "
            f"{path} 的 token 字段"
        )
    return Config(base_url=base_url.rstrip("/"), token=token)
