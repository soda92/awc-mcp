import json

import pytest

from awc_mcp import config


def test_load_config_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("AWC_MCP_CONFIG", str(tmp_path / "missing.json"))
    monkeypatch.setenv("AWC_BASE_URL", "https://awc.example.com/")
    monkeypatch.setenv("AWC_API_TOKEN", "tok-123")
    monkeypatch.delenv("AWC_API_WRITE_TOKEN", raising=False)
    monkeypatch.delenv("AWC_MCP_WRITE_TOKEN", raising=False)
    monkeypatch.setenv("AWC_MCP_WRITE_TOKEN_FILE", str(tmp_path / "missing-write"))
    cfg = config.load_config()
    assert cfg.base_url == "https://awc.example.com"
    assert cfg.token == "tok-123"
    assert cfg.write_token == ""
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
    monkeypatch.delenv("AWC_API_WRITE_TOKEN", raising=False)
    monkeypatch.delenv("AWC_MCP_WRITE_TOKEN", raising=False)
    monkeypatch.setenv("AWC_MCP_WRITE_TOKEN_FILE", str(tmp_path / "missing-write"))
    cfg = config.load_config()
    assert cfg.base_url == "https://file.example.com"
    assert cfg.token == "file-tok"
    assert cfg.write_token == ""


def test_load_config_missing_token(monkeypatch, tmp_path):
    monkeypatch.setenv("AWC_MCP_CONFIG", str(tmp_path / "missing.json"))
    monkeypatch.delenv("AWC_BASE_URL", raising=False)
    monkeypatch.delenv("AWC_API_TOKEN", raising=False)
    with pytest.raises(config.ConfigError):
        config.load_config()


def test_load_write_token_from_default_file(monkeypatch, tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps({"base_url": "https://file.example.com", "token": "file-tok"}),
        encoding="utf-8",
    )
    write_path = tmp_path / "write-token"
    write_path.write_text("write-tok\n", encoding="utf-8")
    monkeypatch.setenv("AWC_MCP_CONFIG", str(path))
    monkeypatch.delenv("AWC_BASE_URL", raising=False)
    monkeypatch.delenv("AWC_API_TOKEN", raising=False)
    monkeypatch.delenv("AWC_API_WRITE_TOKEN", raising=False)
    monkeypatch.delenv("AWC_MCP_WRITE_TOKEN", raising=False)
    monkeypatch.setenv("AWC_MCP_WRITE_TOKEN_FILE", str(write_path))
    cfg = config.load_config()
    assert cfg.write_token == "write-tok"
    assert cfg.public_dict()["write_token"] == "***"
    assert config.require_write_token(cfg) == "write-tok"


def test_require_write_token_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("AWC_MCP_CONFIG", str(tmp_path / "missing.json"))
    monkeypatch.setenv("AWC_MCP_WRITE_TOKEN_FILE", str(tmp_path / "missing-write"))
    monkeypatch.setenv("AWC_BASE_URL", "https://awc.example.com")
    monkeypatch.setenv("AWC_API_TOKEN", "tok")
    monkeypatch.delenv("AWC_API_WRITE_TOKEN", raising=False)
    monkeypatch.delenv("AWC_MCP_WRITE_TOKEN", raising=False)
    cfg = config.load_config()
    with pytest.raises(config.ConfigError, match="requirements:write"):
        config.require_write_token(cfg)
