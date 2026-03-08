"""Unit tests for server/config.py — URL construction and env var overrides."""

import os
import sys
import json
import importlib
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestURLConstruction:
    """Verify config URLs are built correctly from defaults."""

    def test_default_revit_api_url(self):
        import config
        assert config.REVIT_API_URL == "http://localhost:48884/revit_mcp"

    def test_default_server_url(self):
        import config
        assert config.SERVER_URL == "http://localhost:8001"

    def test_default_lm_studio_url(self):
        import config
        assert config.LM_STUDIO_URL == "http://localhost:1234/v1"

    def test_default_enhancer_url(self):
        import config
        assert config.ENHANCER_URL == "http://localhost:5000"


class TestEnvVarOverrides:
    """Verify environment variable overrides work correctly."""

    def test_custom_revit_port(self, monkeypatch):
        monkeypatch.setenv("REVITMCP_REVIT_PORT", "9999")
        monkeypatch.setenv("REVITMCP_HOST", "localhost")
        import config
        importlib.reload(config)
        assert config.REVIT_PORT == 9999
        assert config.REVIT_API_URL == "http://localhost:9999/revit_mcp"
        # Restore
        monkeypatch.delenv("REVITMCP_REVIT_PORT", raising=False)
        importlib.reload(config)

    def test_custom_host(self, monkeypatch):
        monkeypatch.setenv("REVITMCP_HOST", "192.168.1.100")
        import config
        importlib.reload(config)
        assert "192.168.1.100" in config.REVIT_API_URL
        # Restore
        monkeypatch.delenv("REVITMCP_HOST", raising=False)
        importlib.reload(config)

    def test_auth_token_empty_by_default(self):
        import config
        assert config.AUTH_TOKEN == ""

    def test_auth_token_from_env(self, monkeypatch):
        monkeypatch.setenv("REVITMCP_AUTH_TOKEN", "test-secret")
        import config
        importlib.reload(config)
        assert config.AUTH_TOKEN == "test-secret"
        monkeypatch.delenv("REVITMCP_AUTH_TOKEN", raising=False)
        importlib.reload(config)


class TestCORSOrigins:
    """Verify CORS origin list construction."""

    def test_default_origins_are_localhost(self):
        import config
        for origin in config.ALLOWED_ORIGINS:
            assert "localhost" in origin or "127.0.0.1" in origin

    def test_extra_origins_from_env(self, monkeypatch):
        monkeypatch.setenv("REVITMCP_CORS_ORIGINS", "http://foo:3000,http://bar:8080")
        import config
        importlib.reload(config)
        assert "http://foo:3000" in config.ALLOWED_ORIGINS
        assert "http://bar:8080" in config.ALLOWED_ORIGINS
        monkeypatch.delenv("REVITMCP_CORS_ORIGINS", raising=False)
        importlib.reload(config)


class TestLoadConfig:
    """Verify config file loading and defaults."""

    def test_creates_default_config_if_missing(self, tmp_path, monkeypatch):
        monkeypatch.setenv("APPDATA", str(tmp_path))
        import config
        importlib.reload(config)
        cfg = config.load_config(str(tmp_path / "RevitMCP" / "llm_config.json"))
        assert cfg["llm_provider"] == "huggingface"
        assert (tmp_path / "RevitMCP" / "llm_config.json").exists()

    def test_loads_existing_config(self, tmp_path, monkeypatch):
        config_dir = tmp_path / "RevitMCP"
        config_dir.mkdir()
        config_file = config_dir / "llm_config.json"
        config_file.write_text(json.dumps({"llm_provider": "claude"}))
        import config
        cfg = config.load_config(str(config_file))
        assert cfg["llm_provider"] == "claude"
        # Should merge defaults for missing keys
        assert "huggingface" in cfg

    def test_handles_corrupt_json(self, tmp_path, monkeypatch):
        config_dir = tmp_path / "RevitMCP"
        config_dir.mkdir()
        config_file = config_dir / "llm_config.json"
        config_file.write_text("NOT VALID JSON {{{")
        import config
        cfg = config.load_config(str(config_file))
        # Should fall back to defaults
        assert cfg["llm_provider"] == "huggingface"
