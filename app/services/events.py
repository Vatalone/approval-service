"""
Event emission stub.

In production this would publish to a message broker (Kafka, RabbitMQ, etc.).
For now it just logs the event so the rest of the service is integration-ready
without any real infrastructure dependency.

The payload intentionally contains only internal IDs – no secrets, tokens,
email addresses, storage keys, signed URLs, or provider payloads.
"""

import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def emit_event(event_type: str, payload: Dict[str, Any]) -> None:
    logger.info("EVENT %s: %s", event_type, payload)
