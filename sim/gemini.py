"""Thin client for the Gemini REST API: JSON calls, text replies, speech."""
import json
import time

import httpx

from . import config

BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiError(RuntimeError):
    pass


def estimate_cost(kind: str, usage: dict) -> float:
    """Cost of one call at paid-tier prices, from the API's own token counts."""
    price = config.PRICES[kind]
    audio_in = sum(
        d.get("tokenCount", 0)
        for d in usage.get("promptTokensDetails", [])
        if d.get("modality") == "AUDIO"
    )
    text_in = max(usage.get("promptTokenCount", 0) - audio_in, 0)
    out = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
    return (text_in * price["text_in"] + audio_in * price["audio_in"] + out * price["out"]) / 1e6


async def _post(model: str, body: dict) -> tuple[dict, int]:
    if not config.API_KEY:
        raise GeminiError("GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.")
    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                f"{BASE}/{model}:generateContent",
                headers={"x-goog-api-key": config.API_KEY},
                json=body,
            )
    except httpx.HTTPError as error:
        raise GeminiError(f"Could not reach the Gemini API: {type(error).__name__}") from error
    if response.status_code != 200:
        raise GeminiError(f"Gemini API {response.status_code} for {model}: {response.text[:300]}")
    return response.json(), int((time.perf_counter() - started) * 1000)


def _first_part(data: dict) -> dict:
    try:
        parts = data["candidates"][0]["content"]["parts"]
        return next(p for p in parts if not p.get("thought"))
    except (KeyError, IndexError, StopIteration) as error:
        raise GeminiError(f"Empty response from model: {json.dumps(data)[:300]}") from error


async def generate(system: str, parts: list, schema: dict | None = None,
                   temperature: float = 0.7) -> tuple[str | dict, dict]:
    """Return (text, meta), or (parsed JSON, meta) when a schema is given."""
    generation = {"temperature": temperature, "thinkingConfig": {"thinkingLevel": "MINIMAL"}}
    if schema:
        generation |= {"responseMimeType": "application/json", "responseSchema": schema}
    data, ms = await _post(config.TEXT_MODEL, {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": generation,
    })
    text = _first_part(data).get("text", "")
    meta = {"ms": ms, "usd": estimate_cost("text", data.get("usageMetadata", {}))}
    if not schema:
        return text.strip(), meta
    try:
        return json.loads(text), meta
    except json.JSONDecodeError as error:
        raise GeminiError(f"Model did not return valid JSON: {text[:200]}") from error


async def speak(text: str, style: str) -> tuple[str, dict]:
    """Return (base64 WAV, meta)."""
    data, ms = await _post(config.TTS_MODEL, {
        "contents": [{"role": "user", "parts": [
            {"text": text, "speech_metadata": {"style": style}},
        ]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"voice": config.TTS_VOICE}},
        },
    })
    try:
        audio = _first_part(data)["inlineData"]["data"]
    except KeyError as error:
        raise GeminiError("No audio in TTS response") from error
    return audio, {"ms": ms, "usd": estimate_cost("tts", data.get("usageMetadata", {}))}
