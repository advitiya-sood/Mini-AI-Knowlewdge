from __future__ import annotations

import json
import logging
from typing import Any

# Named logger for the knowledge inbox application
logger = logging.getLogger("knowledge_inbox")


def configure_logging() -> None:
    """Configures structured logging to stream directly to standard stdout.
    
    Prevents duplicates by checking existing handlers, disables logging propagation,
    and sets output formatting to message-only (since messages are raw JSON structures).
    """
    if logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def log_event(event: str, **fields: Any) -> None:
    """Writes a structured JSON log entry containing event type and extra fields."""
    logger.info(json.dumps({"event": event, **fields}, default=str))

