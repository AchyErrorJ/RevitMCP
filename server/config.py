"""Configuration management for Revit MCP Server"""

import os
import json
import logging
from typing import Dict, Any

# Load .env file if python-dotenv is available (optional dependency)
try:
    from dotenv import load_dotenv
    load_dotenv()  # loads .env from cwd or parent dirs
except ImportError:
    pass

logger = logging.getLogger("revitmcp.config")

# Use AppData path - same as C# Settings window
DEFAULT_CONFIG_PATH = os.path.join(
    os.getenv('APPDATA', ''),
    'RevitMCP',
    'llm_config.json'
)

# ---------------------------------------------------------------------------
# Centralized URL configuration - override via environment variables
# ---------------------------------------------------------------------------
REVIT_PORT = int(os.environ.get("REVITMCP_REVIT_PORT", "48884"))
SERVER_PORT = int(os.environ.get("REVITMCP_SERVER_PORT", "8001"))
LM_STUDIO_PORT = int(os.environ.get("REVITMCP_LM_STUDIO_PORT", "1234"))
ENHANCER_PORT = int(os.environ.get("REVITMCP_ENHANCER_PORT", "5000"))
HOST = os.environ.get("REVITMCP_HOST", "localhost")

REVIT_API_URL = f"http://{HOST}:{REVIT_PORT}/revit_mcp"
REVIT_DIRECT_URL = f"http://{HOST}:{REVIT_PORT}"
SERVER_URL = f"http://{HOST}:{SERVER_PORT}"
LM_STUDIO_URL = f"http://{HOST}:{LM_STUDIO_PORT}/v1"
ENHANCER_URL = f"http://{HOST}:{ENHANCER_PORT}"

# ---------------------------------------------------------------------------
# CORS - allowed origins (localhost only by default)
# ---------------------------------------------------------------------------
ALLOWED_ORIGINS = [
    f"http://localhost:{SERVER_PORT}",
    f"http://localhost:{REVIT_PORT}",
    f"http://localhost:{ENHANCER_PORT}",
    f"http://localhost:8080",  # UI dev server
    f"http://127.0.0.1:{SERVER_PORT}",
    f"http://127.0.0.1:{REVIT_PORT}",
    f"http://127.0.0.1:{ENHANCER_PORT}",
    f"http://127.0.0.1:8080",  # UI dev server
    "http://localhost",
    "http://127.0.0.1",
]
# Extend with custom origins from env (comma-separated)
_extra_origins = os.environ.get("REVITMCP_CORS_ORIGINS", "")
if _extra_origins:
    ALLOWED_ORIGINS.extend(o.strip() for o in _extra_origins.split(",") if o.strip())

# ---------------------------------------------------------------------------
# Auth token - optional shared secret for server<->Revit communication
# ---------------------------------------------------------------------------
AUTH_TOKEN = os.environ.get("REVITMCP_AUTH_TOKEN", "")

def _get_lmstudio_model():
    """Get LM Studio model from multi_model_config if available"""
    model_config_path = os.path.join(os.getenv('APPDATA', ''), 'RevitMCP', 'models', 'multi_model_config.json')
    if os.path.exists(model_config_path):
        try:
            with open(model_config_path, 'r') as f:
                config = json.load(f)
            return config.get("text_aligner", {}).get("model_id", "qwen2.5-0.5b-instruct")
        except:
            pass
    return "qwen2.5-0.5b-instruct"

DEFAULT_CONFIG = {
    "llm_provider": "huggingface",
    "huggingface": {
        "api_key_env": "HF_TOKEN",
        "model": "Qwen/Qwen2.5-72B-Instruct",
        "provider": "nebius",
        "fallback_models": [
            "Qwen/Qwen3-30B-A3B",
            "mistralai/Mistral-Small-3.1-24B-Instruct-2503",
            "Qwen/Qwen2.5-32B-Instruct"
        ]
    },
    "claude": {
        "api_key_env": "ANTHROPIC_API_KEY",
        "model_sonnet": "claude-sonnet-4-20250514",
        "model_haiku": "claude-haiku-4-5-20251001"
    },
    "lmstudio": {
        "base_url": "http://localhost:1234/v1",
        "model": _get_lmstudio_model()
    },
    "gemini": {
        "api_key_env": "GOOGLE_API_KEY",
        "model": "gemini-2.0-flash-exp",
        "base_url": "https://generativelanguage.googleapis.com/v1beta"
    },
    "glm": {
        "api_key_env": "GLM_API_KEY",
        "model": "glm-4.6v",
        "base_url": "https://open.bigmodel.cn/api/paas/v4"
    },
    "server": {
        "host": "0.0.0.0",
        "port": 8000,
        "revit_port": 48884
    },
    "vector_matching": {
        "enabled": True,
        "threshold": 0.4,
        "threshold_min": 0.1,
        "threshold_max": 0.8,
        "description": "Lower = more matches (may include false positives), Higher = fewer matches (more strict)"
    }
}

def load_config(config_path: str = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    """Load configuration from JSON file"""
    logger.info("Loading config from: %s", config_path)

    try:
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                user_config = json.load(f)
                logger.info("Config loaded. Provider: %s", user_config.get('llm_provider', 'NOT SET'))
                # Merge with defaults
                for key in DEFAULT_CONFIG:
                    if key not in user_config:
                        user_config[key] = DEFAULT_CONFIG[key]
                return user_config
        else:
            # Create default config
            os.makedirs(os.path.dirname(config_path), exist_ok=True)
            with open(config_path, 'w') as f:
                json.dump(DEFAULT_CONFIG, f, indent=4)
            logger.info("Created default config: %s", config_path)
            return DEFAULT_CONFIG
    except Exception as e:
        logger.warning("Error loading config: %s — using defaults", e)
        return DEFAULT_CONFIG