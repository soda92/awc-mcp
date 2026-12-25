import json

import pytest

from awc_mcp import config


def test_load_config_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("AWC_MCP_CONFIG", str(tmp_path / "missing.json"))
    monkeypatch.setenv("AWC_BASE_URL", "https://awc.example.com/")
    monkeypatch.setenv("AWC_API_TOKEN", "tok-123")
    cfg = config.load_config()
    assert cfg.base_url == "https://awc.example.com"
    assert cfg.token == "tok-123"
    assert cfg.public_dict()["token"] == "***"


def test_load_config_from_file(monkeypatch, tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({"base_url": "https://file.example.com", "token": "file-tok"}),
        encoding="utf-8",
    )
    monkeypatch.setenv("AWC_MCP_CONFIG", str(path))
    monkeypatch.delenv("AWC_BASE_URL", raising=False)
    monkeypatch.delenv("AWC_API_TOKEN", raising=False)
    cfg = config.load_config()
    assert cfg.base_url == "https://file.example.com"
    assert cfg.token == "file-tok"


def test_load_config_missing_token(monkeypatch, tmp_path):
    monkeypatch.setenv("AWC_MCP_CONFIG", str(tmp_path / "missing.json"))
    monkeypatch.delenv("AWC_BASE_URL", raising=False)
    monkeypatch.delenv("AWC_API_TOKEN", raising=False)
    with pytest.raises(config.ConfigError):
        config.load_config()
