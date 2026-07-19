import json

import httpx
import pytest

from app.services.vlm_local import LocalVLMError, extract_page
from app.services.vlm_prompt import FIELDS_SCHEMA

VALID_CONTENT = json.dumps({
    "fields": [{
        "name": "PatientName",
        "value": "Sylvia Johnson",
        "bbox": {"left": 0.1, "top": 0.1, "right": 0.4, "bottom": 0.15},
        "confidence": 0.9,
    }]
})


def _client_returning(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_success_and_request_body():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"content": VALID_CONTENT}})

    result = extract_page(
        "IMGB64", 3,
        host="http://ollama:11434", model="qwen2.5vl:3b", timeout_s=5,
        client=_client_returning(handler),
    )

    assert captured["url"] == "http://ollama:11434/api/chat"
    body = captured["body"]
    assert body["model"] == "qwen2.5vl:3b"
    assert body["format"] == FIELDS_SCHEMA
    assert body["stream"] is False
    assert body["messages"][1]["images"] == ["IMGB64"]
    assert len(result.fields) == 1
    assert result.fields[0].page == 3


def test_http_error_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    with pytest.raises(LocalVLMError):
        extract_page("IMG", 1, host="http://x", model="m", timeout_s=5,
                     client=_client_returning(handler))


def test_connect_error_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    with pytest.raises(LocalVLMError):
        extract_page("IMG", 1, host="http://x", model="m", timeout_s=5,
                     client=_client_returning(handler))


def test_malformed_response_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": "shape"})

    with pytest.raises(LocalVLMError):
        extract_page("IMG", 1, host="http://x", model="m", timeout_s=5,
                     client=_client_returning(handler))


def test_unparseable_model_output_scores_zero():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"content": "not json"}})

    result = extract_page("IMG", 1, host="http://x", model="m", timeout_s=5,
                          client=_client_returning(handler))
    assert result.fields == []
    assert result.page_score == 0.0
