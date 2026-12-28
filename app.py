"""Web server. Run: uvicorn app:app --reload  then open http://localhost:8000"""
import base64
import binascii
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from sim import config, feedback, gemini, groq_client, persona, safety
from sim.session import OPENING, Session

app = FastAPI(title="Margaret practice simulator")
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# In memory only: nothing about a student is written to disk.
SESSIONS: dict[str, Session] = {}
MAX_SESSIONS = 200


class TurnIn(BaseModel):
    audio: str | None = Field(default=None, max_length=config.MAX_AUDIO_BYTES * 4 // 3 + 4)
    text: str | None = Field(default=None, max_length=600)


class SpeakIn(BaseModel):
    text: str = Field(max_length=600)
    style: str = Field(default=persona.VOICE_STYLES["guarded"], max_length=200)


def get_session(session_id: str) -> Session:
    if session_id not in SESSIONS:
        raise HTTPException(404, "Session not found. Start a new one.")
    return SESSIONS[session_id]


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/session")
def new_session():
    while len(SESSIONS) >= MAX_SESSIONS:
        SESSIONS.pop(next(iter(SESSIONS)))
    session = Session()
    SESSIONS[session.id] = session
    return {"id": session.id, "opening": OPENING, "style": persona.VOICE_STYLES["guarded"],
            "trainer": session.trainer_view(), "help_message": safety.step_out_message()}


@app.post("/api/session/{session_id}/turn")
async def turn(session_id: str, body: TurnIn):
    session = get_session(session_id)
    if session.ended:
        raise HTTPException(409, "This session has ended.")
    if not body.audio and not (body.text or "").strip():
        raise HTTPException(422, "Send audio or text.")
    if body.audio:
        try:
            base64.b64decode(body.audio, validate=True)
        except binascii.Error:
            raise HTTPException(422, "Audio is not valid base64.")
    try:
        return await session.turn(audio_b64=body.audio, text=body.text)
    except (gemini.GeminiError, groq_client.GroqError) as error:
        raise HTTPException(502, str(error))


@app.post("/api/session/{session_id}/help")
def ask_for_trainer(session_id: str):
    session = get_session(session_id)
    session.stepped_out = session.ended = True
    return {"ok": True}


@app.post("/api/session/{session_id}/speak")
async def speak(session_id: str, body: SpeakIn):
    session = get_session(session_id)
    try:
        audio, meta = await gemini.speak(body.text, body.style)
    except (gemini.GeminiError, groq_client.GroqError) as error:
        raise HTTPException(502, str(error))  # the browser falls back to its own voice
    session.usd += meta["usd"]
    return {"audio": audio, "ms": meta["ms"], "usd": round(session.usd, 5)}


@app.post("/api/session/{session_id}/end")
async def end(session_id: str):
    session = get_session(session_id)
    session.ended = True
    if session.stepped_out:
        return {"stepped_out": True}  # no scoring for someone who was distressed
    result = await feedback.build(session)
    result["usd"] = round(session.usd, 5)
    return result
