"""Run once after adding your key: checks the text, audio-understanding and voice calls."""
import asyncio
import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sim import config, gemini, persona  # noqa: E402


async def main():
    print(f"Text model: {config.TEXT_MODEL}\nVoice model: {config.TTS_MODEL} ({config.TTS_VOICE})")
    failed = False
    audio = None
    try:
        audio, meta = await gemini.speak("Would you like your shower now, or after a cup of tea?",
                                         "a calm, friendly young carer")
        print(f"OK   voice output ({meta['ms']} ms)")
    except gemini.GeminiError as error:
        failed = True
        print("FAIL voice output:", error)
    try:
        part = ({"inlineData": {"mimeType": "audio/wav", "data": audio}} if audio
                else {"text": "Would you like your shower now, or after a cup of tea?"})
        seen, meta = await gemini.generate(persona.analyst_prompt(), [part],
                                           schema=persona.ANALYSIS_SCHEMA, temperature=0)
        print(f"OK   understanding ({meta['ms']} ms): {seen}")
    except gemini.GeminiError as error:
        failed = True
        print("FAIL understanding:", error)
    try:
        reply, meta = await gemini.generate("Reply as a friendly older woman in one sentence.",
                                            [{"text": "Good morning!"}])
        print(f"OK   reply ({meta['ms']} ms): {reply}")
    except gemini.GeminiError as error:
        failed = True
        print("FAIL reply:", error)
    if audio:
        Path("voice_check.wav").write_bytes(base64.b64decode(audio))
        print("Saved voice_check.wav: play it to hear the voice.")
    sys.exit(1 if failed else 0)


asyncio.run(main())
