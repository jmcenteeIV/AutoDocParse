"""Local VLM leg: Ollama chat API with structured output."""
import logging

import httpx

from app.services.vlm_prompt import FIELDS_SCHEMA, SYSTEM_PROMPT, USER_PROMPT, PageFields, parse_page_payload

logger = logging.getLogger(__name__)


class LocalVLMError(Exception):
    """Ollama call failed (connection, timeout, or HTTP error)."""


def extract_page(
    png_b64: str,
    page_number: int,
    host: str,
    model: str,
    timeout_s: float,
    client: httpx.Client | None = None,
) -> PageFields:
    """
    Extract form fields from one page image via Ollama.
    Raises LocalVLMError on connection/timeout/HTTP errors.
    """
    body = {
        "model": model,
        "stream": False,
        "format": FIELDS_SCHEMA,
        "options": {"temperature": 0},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": USER_PROMPT, "images": [png_b64]},
        ],
    }

    try:
        if client is not None:
            response = client.post(f"{host}/api/chat", json=body, timeout=timeout_s)
        else:
            with httpx.Client(timeout=timeout_s) as own_client:
                response = own_client.post(f"{host}/api/chat", json=body)
        response.raise_for_status()
        content = response.json()["message"]["content"]
    except (httpx.HTTPError, KeyError, ValueError) as e:
        raise LocalVLMError(f"Ollama request failed: {e}") from e

    return parse_page_payload(content, page_number)
