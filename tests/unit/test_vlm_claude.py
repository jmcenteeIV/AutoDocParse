import json
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from app.services import vlm_claude
from app.services.vlm_claude import (
    ClaudeRefusalError,
    ClaudeUnavailableError,
    ClaudeVLMError,
    extract_page,
)
from app.services.vlm_prompt import FIELDS_SCHEMA

VALID_CONTENT = json.dumps({
    "fields": [{
        "name": "PatientName",
        "value": "Sylvia Johnson",
        "bbox": {"left": 0.1, "top": 0.1, "right": 0.4, "bottom": 0.15},
        "confidence": 0.9,
    }]
})


class _StubClient:
    def __init__(self, response=None, error=None):
        self._response = response
        self._error = error
        self.captured = {}
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.captured.update(kwargs)
        if self._error is not None:
            raise self._error
        return self._response


def _text_response(text: str, stop_reason: str = "end_turn"):
    return SimpleNamespace(
        stop_reason=stop_reason,
        stop_details=None,
        content=[SimpleNamespace(type="text", text=text)],
    )


def _install(monkeypatch, stub: _StubClient) -> None:
    monkeypatch.setattr(
        vlm_claude.anthropic, "AnthropicBedrockMantle", lambda aws_region: stub
    )


def test_missing_region_raises_unavailable():
    with pytest.raises(ClaudeUnavailableError):
        extract_page("IMG", 1, model="anthropic.claude-sonnet-4-6", region=None)


def test_success_and_request_shape(monkeypatch):
    stub = _StubClient(response=_text_response(VALID_CONTENT))
    _install(monkeypatch, stub)

    result = extract_page("IMGB64", 2, model="anthropic.claude-sonnet-4-6", region="us-east-1")

    assert stub.captured["model"] == "anthropic.claude-sonnet-4-6"
    assert stub.captured["output_config"] == {
        "format": {"type": "json_schema", "schema": FIELDS_SCHEMA}
    }
    image_block = stub.captured["messages"][0]["content"][0]
    assert image_block["source"]["data"] == "IMGB64"
    assert image_block["source"]["media_type"] == "image/png"
    assert len(result.fields) == 1
    assert result.fields[0].page == 2


def test_refusal_raises(monkeypatch):
    stub = _StubClient(response=_text_response("", stop_reason="refusal"))
    _install(monkeypatch, stub)

    with pytest.raises(ClaudeRefusalError):
        extract_page("IMG", 1, model="m", region="us-east-1")


def test_api_status_error_wrapped(monkeypatch):
    request = httpx.Request("POST", "http://test")
    error = anthropic.APIStatusError(
        "server error",
        response=httpx.Response(500, request=request),
        body=None,
    )
    stub = _StubClient(error=error)
    _install(monkeypatch, stub)

    with pytest.raises(ClaudeVLMError):
        extract_page("IMG", 1, model="m", region="us-east-1")


def test_connection_error_wrapped(monkeypatch):
    error = anthropic.APIConnectionError(request=httpx.Request("POST", "http://test"))
    stub = _StubClient(error=error)
    _install(monkeypatch, stub)

    with pytest.raises(ClaudeVLMError):
        extract_page("IMG", 1, model="m", region="us-east-1")
