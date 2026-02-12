"""
Centralized logging configuration for RevitMCP.

Usage in any module:
    import logging
    logger = logging.getLogger(__name__)
    logger.info("message")

Call setup_logging() once at server startup (server.py) to configure all loggers.
"""

import os
import logging
import logging.handlers
import uuid
from contextvars import ContextVar

# Per-request ID for tracing across modules
request_id: ContextVar[str] = ContextVar("request_id", default="-")

LOG_DIR = os.path.join(os.getenv("APPDATA", "."), "RevitMCP", "logs")
LOG_LEVEL = os.environ.get("REVITMCP_LOG_LEVEL", "INFO").upper()


class RequestIdFilter(logging.Filter):
    """Injects the current request_id into every log record."""
    def filter(self, record):
        record.request_id = request_id.get("-")
        return True


def setup_logging():
    """Configure root logger with console + rotating file handlers.

    Call this once at startup. All modules using logging.getLogger(__name__)
    will inherit this configuration automatically.
    """
    os.makedirs(LOG_DIR, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))

    # Don't add handlers twice if called again
    if root.handlers:
        return

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)-5s] [%(request_id)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler (INFO+)
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(fmt)
    console.addFilter(RequestIdFilter())
    root.addHandler(console)

    # Rotating file handler (DEBUG+, 10 MB, 5 backups)
    log_file = os.path.join(LOG_DIR, "revitmcp.log")
    file_handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(fmt)
    file_handler.addFilter(RequestIdFilter())
    root.addHandler(file_handler)

    # Quiet noisy third-party loggers
    for name in ("httpx", "httpcore", "uvicorn.access", "urllib3"):
        logging.getLogger(name).setLevel(logging.WARNING)

    logging.getLogger("revitmcp").info(
        "Logging initialized  level=%s  file=%s", LOG_LEVEL, log_file
    )


def new_request_id() -> str:
    """Generate and set a short request ID for the current context."""
    rid = uuid.uuid4().hex[:8]
    request_id.set(rid)
    return rid
