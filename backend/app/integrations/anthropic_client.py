"""Anthropic Claude Haiku integration for VidSafe.

Cost-optimized toxicity classification for transcribed audio.
Haiku is chosen for speed and low cost (~$0.001 per classification call).
"""

from __future__ import annotations

import json
import time

import structlog
from anthropic import AsyncAnthropic

from app.core.config import get_settings

logger = structlog.get_logger(__name__)

_client: AsyncAnthropic | None = None

# Claude Haiku pricing (input / output per million tokens)
_HAIKU_INPUT_COST_PER_M = 0.25
_HAIKU_OUTPUT_COST_PER_M = 1.25
_HAIKU_MODEL = "claude-3-haiku-20240307"

_TOXICITY_SYSTEM_PROMPT = """\
You are a content moderation classifier. Analyze the provided text and return a JSON object with exactly this structure — no additional text or explanation:

{
  "overall_toxicity": <float 0.0-1.0>,
  "categories": {
    "hate_speech": <float 0.0-1.0>,
    "harassment": <float 0.0-1.0>,
    "sexual_content": <float 0.0-1.0>,
    "violence": <float 0.0-1.0>,
    "self_harm": <float 0.0-1.0>,
    "profanity": <float 0.0-1.0>,
    "misinformation": <float 0.0-1.0>,
    "spam": <float 0.0-1.0>
  },
  "flagged_segments": [
    {
      "text": "<exact problematic excerpt>",
      "category": "<primary category>",
      "severity": <float 0.0-1.0>
    }
  ]
}

Rules:
- Score 0.0 = no concern, 1.0 = extreme.
- overall_toxicity = weighted max across categories.
- Only include flagged_segments for scores >= 0.3.
- If the text is benign, return overall_toxicity near 0 and an empty flagged_segments list.
- Return ONLY valid JSON. No markdown, no commentary."""


def _get_client() -> AsyncAnthropic:
    """Return a cached async Anthropic client."""
    global _client  # noqa: PLW0603
    if _client is None:
        settings = get_settings()
        if not settings.anthropic_api_key:
            raise RuntimeError("ANTHROPIC_API_KEY must be set")
        _client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        logger.info("anthropic_client_initialized")
    return _client


def _calculate_cost(input_tokens: int, output_tokens: int) -> float:
    """Calculate USD cost from token counts."""
    return (
        input_tokens * _HAIKU_INPUT_COST_PER_M / 1_000_000
        + output_tokens * _HAIKU_OUTPUT_COST_PER_M / 1_000_000
    )


async def classify_toxicity(text: str) -> dict:
    """Classify the toxicity of *text* using Claude Haiku.

    Parameters
    ----------
    text:
        The transcript or text segment to classify.

    Returns
    -------
    dict with keys:
        - overall_toxicity (float): 0.0 to 1.0.
        - categories (dict[str, float]): Per-category scores.
        - flagged_segments (list[dict]): Problematic excerpts.
        - cost_usd (float): Estimated API cost.
        - input_tokens (int): Tokens consumed (input).
        - output_tokens (int): Tokens consumed (output).
    """
    if not text or not text.strip():
        logger.debug("toxicity_classification_skipped", reason="empty_text")
        return {
            "overall_toxicity": 0.0,
            "categories": {
                "hate_speech": 0.0,
                "harassment": 0.0,
                "sexual_content": 0.0,
                "violence": 0.0,
                "self_harm": 0.0,
                "profanity": 0.0,
                "misinformation": 0.0,
                "spam": 0.0,
            },
            "flagged_segments": [],
            "cost_usd": 0.0,
            "input_tokens": 0,
            "output_tokens": 0,
        }

    client = _get_client()
    start = time.monotonic()

    try:
        response = await client.messages.create(
            model=_HAIKU_MODEL,
            max_tokens=1024,
            system=_TOXICITY_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": text}],
        )

        elapsed = time.monotonic() - start
        input_tokens = response.usage.input_tokens
        output_tokens = response.usage.output_tokens
        cost_usd = _calculate_cost(input_tokens, output_tokens)

        raw_text = response.content[0].text
        result = json.loads(raw_text)

        # Ensure expected keys exist with defaults
        overall_toxicity: float = float(result.get("overall_toxicity", 0.0))
        categories: dict = result.get("categories", {})
        flagged_segments: list = result.get("flagged_segments", [])

        logger.info(
            "toxicity_classification_complete",
            overall_toxicity=overall_toxicity,
            flagged_count=len(flagged_segments),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=round(cost_usd, 6),
            latency_s=round(elapsed, 2),
        )

        return {
            "overall_toxicity": overall_toxicity,
            "categories": categories,
            "flagged_segments": flagged_segments,
            "cost_usd": cost_usd,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
        }

    except json.JSONDecodeError:
        logger.exception(
            "toxicity_classification_json_error",
            raw_response=raw_text[:500] if "raw_text" in dir() else "N/A",
        )
        raise ValueError("Haiku returned invalid JSON for toxicity classification")
    except Exception:
        logger.exception("toxicity_classification_failed")
        raise
