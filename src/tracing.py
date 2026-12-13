import logging
import os
import threading

from src.config import get_settings
from src.guards.validators import EMAIL_PATTERN, PHONE_PATTERN, SECRET_PATTERN

logger = logging.getLogger(__name__)
MAX_ITEMS = 3
MAX_TEXT = 1500


def mask(*, data, **kwargs):
    if isinstance(data, str):
        for pattern, label in (
            (EMAIL_PATTERN, "[email]"),
            (PHONE_PATTERN, "[phone]"),
            (SECRET_PATTERN, "[secret]"),
        ):
            data = pattern.sub(label, data)
        return data if len(data) <= MAX_TEXT else f"{data[:MAX_TEXT]}… ({len(data)} characters)"
    if isinstance(data, dict):
        return {key: mask(data=value) for key, value in data.items()}
    if isinstance(data, (list, tuple)):
        kept = [mask(data=value) for value in data[:MAX_ITEMS]]
        if len(data) > MAX_ITEMS:
            kept.append(f"… {len(data) - MAX_ITEMS} more")
        return kept
    return data


class Tracer:
    def __init__(self):
        get_settings()
        self.client = None
        public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
        secret_key = os.getenv("LANGFUSE_SECRET_KEY", "").strip()
        if not (public_key and secret_key):
            return
        try:
            from langfuse import Langfuse

            host = os.getenv("LANGFUSE_BASE_URL") or os.getenv("LANGFUSE_HOST")
            self.client = Langfuse(
                public_key=public_key,
                secret_key=secret_key,
                base_url=host or "https://cloud.langfuse.com",
                mask=mask,
            )
        except Exception as error:
            logger.warning("Tracing is off: %s", type(error).__name__)

    def invoke(self, graph, value, config):
        if self.client is None:
            return graph.invoke(value, config)
        from langfuse import propagate_attributes
        from langfuse.langchain import CallbackHandler

        session_id = config["configurable"]["thread_id"]
        try:
            with propagate_attributes(session_id=session_id, trace_name="market-brief"):
                return graph.invoke(value, {**config, "callbacks": [CallbackHandler()]})
        finally:
            threading.Thread(target=self.client.flush, daemon=True).start()
