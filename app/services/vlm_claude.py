"""Cloud fallback leg: Claude on AWS Bedrock (HIPAA-eligible under the AWS BAA)."""
import logging

import anthropic

from app.services.vlm_prompt import FIELDS_SCHEMA, SYSTEM_PROMPT, USER_PROMPT, PageFields, parse_page_payload

logger = logging.getLogger(__name__)


class ClaudeUnavailableError(Exception):
    """Fallback not configured (no Bedrock region set)."""


class ClaudeRefusalError(Exception):
    """Claude declined the request (stop_reason == 'refusal')."""


class ClaudeVLMError(Exception):
    """Bedrock call failed (API or connection error)."""


def extract_page(
    png_b64: str,
    page_number: int,
    model: str,
    region: str | None,
) -> PageFields:
    """
    Extract form fields from one page image via Claude on Bedrock.
    Raises ClaudeUnavailableError if no region is configured,
    ClaudeRefusalError on refusal, ClaudeVLMError on API failure.
    """
    if not region:
        raise ClaudeUnavailableError("bedrock_region not configured")

    client = anthropic.AnthropicBedrockMantle(aws_region=region)
    try:
        response = client.messages.create(
            model=model,
            max_tokens=8192,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": png_b64,
                            },
                        },
                        {"type": "text", "text": USER_PROMPT},
                    ],
                }
            ],
            output_config={"format": {"type": "json_schema", "schema": FIELDS_SCHEMA}},
        )
    except anthropic.APIConnectionError as e:
        raise ClaudeVLMError(f"Bedrock connection failed: {e}") from e
    except anthropic.APIStatusError as e:
        raise ClaudeVLMError(f"Bedrock API error ({e.status_code}): {e.message}") from e

    if response.stop_reason == "refusal":
        detail = getattr(response, "stop_details", None)
        raise ClaudeRefusalError(f"Claude refused extraction: {detail}")

    text = next((b.text for b in response.content if b.type == "text"), "")
    return parse_page_payload(text, page_number)
