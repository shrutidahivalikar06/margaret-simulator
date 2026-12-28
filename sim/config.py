"""Settings, read from the environment or a local .env file."""
import os
from pathlib import Path


def load_env(path: Path = Path(__file__).resolve().parent.parent / ".env") -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


load_env()

API_KEY = os.getenv("GEMINI_API_KEY", "")
TEXT_MODEL = os.getenv("TEXT_MODEL", "gemini-3.1-flash-lite")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_TEXT_MODEL = os.getenv("GROQ_TEXT_MODEL", "openai/gpt-oss-120b")

TTS_MODEL = os.getenv("TTS_MODEL", "gemini-3.8-flash-lite-tts")
TTS_MODEL = os.getenv("TTS_MODEL", "gemini-3.8-flash-lite-tts")
TTS_VOICE = os.getenv("TTS_VOICE", "Gacrux")
TRAINER_CONTACT = os.getenv("TRAINER_CONTACT", "your clinical placement trainer")

MAX_TURNS = 30
MAX_AUDIO_BYTES = 2_000_000  # about 60 seconds of 16 kHz mono WAV

# USD per 1M tokens, paid tier. TTS prices are the ones announced from 1 Jan 2027.
PRICES = {
    "text": {"text_in": 0.25, "audio_in": 0.50, "out": 1.50},
    "tts": {"text_in": 1.00, "audio_in": 1.00, "out": 12.00},
}
