"""Shared pytest fixtures for RevitMCP unit tests."""

import sys
import os
import pytest

# Ensure server/ is on the path so `from config import ...` works
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch, tmp_path):
    """Ensure tests don't touch real config files or env vars."""
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.delenv("REVITMCP_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("REVITMCP_CORS_ORIGINS", raising=False)


@pytest.fixture
def mock_revit_api(httpx_mock):
    """Pre-configure httpx_mock with standard Revit API responses."""
    # Status endpoint
    httpx_mock.add_response(
        url="http://localhost:48884/revit_mcp/status/",
        json={"status": "ok", "document": "test.rvt"},
    )
    # List levels
    httpx_mock.add_response(
        url="http://localhost:48884/revit_mcp/list_levels",
        json={"levels": [{"name": "Ground Floor", "elevation": 0.0}]},
    )
    # List wall types
    httpx_mock.add_response(
        url="http://localhost:48884/revit_mcp/list_wall_types",
        json={"wall_types": ["Generic - 8\"", "Exterior - Brick on CMU"]},
    )
    return httpx_mock
