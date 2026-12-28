
"""Async Groq client for text generation and structured analysis."""
import json
import time

from groq import AsyncGroq
from . import config


class GroqError(RuntimeError):
    pass


def _client():
    if not config.GROQ_API_KEY:
        raise GroqError("GROQ_API_KEY is missing. Add it to your .env file.")
    return AsyncGroq(
        api_key=config.GROQ_API_KEY,
        timeout=60.0,
        max_retries=2,
    )


async def generate(
    system: str,
    parts: list,
    schema: dict | None = None,
    temperature: float = 0.7,
) -> tuple[str | dict, dict]:
    """Return generated text or structured JSON, plus timing metadata."""

    if any("inlineData" in part for part in parts):
        raise GroqError("Groq text client cannot process audio input.")

    user_text = "\n".join(
        part.get("text", "") for part in parts
    )

    if schema:
        system += (
            "\n\nReturn ONLY valid JSON matching this schema. "
            "Do not include markdown or explanations:\n"
            + json.dumps(schema)
        )

    started = time.perf_counter()

    try:
        async with _client() as client:
            response = await client.chat.completions.create(
                model=config.GROQ_TEXT_MODEL,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user_text},
                ],
                temperature=temperature,
                response_format=(
                    {"type": "json_object"} if schema else None
                ),
            )

        result = response.choices[0].message.content or ""
        ms = int((time.perf_counter() - started) * 1000)

        meta = {
            "ms": ms,
            "usd": 0.0,
        }

        if not schema:
            return result.strip(), meta

        try:
            parsed = json.loads(result)
        except json.JSONDecodeError as error:
            raise GroqError(
                f"Groq returned invalid JSON: {result[:300]}"
            ) from error

        required = schema.get("required", [])
        missing = [key for key in required if key not in parsed]

        if missing:
            raise GroqError(
                f"Groq response is missing required fields: {missing}"
            )

        return parsed, meta

    except GroqError:
        raise
    except Exception as error:
        raise GroqError(
            f"Groq API error: {type(error).__name__}: {error}"
        ) from error
