# Margaret: voice practice for care students

A student talks with **Margaret**, a fictional 82-year-old aged care resident with mild memory
loss who doesn't want a shower. She replies by voice, remembers the conversation, reacts to how
she is treated, and the session ends with feedback on communication, consent and dignity.

## Run it

Needs Python 3.10+, a current browser with a microphone, and a free
[Gemini API key](https://aistudio.google.com/apikey).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env  (then paste your key)
python scripts/check_setup.py      # confirms text, audio and voice calls work
uvicorn app:app --reload           # open http://localhost:8000
```

## How a turn works

```
Mic -> browser (16 kHz WAV) -> server
   1. Observer (Gemini): transcript + what the student did + real distress?
   2. Safety: keyword screen OR observer flags distress -> leave role, point to trainer
   3. Rules (sim/state.py): update trust, decide Margaret's mood and what she may reveal
   4. Margaret (Gemini): reply in character, given mood and full conversation
   5. Voice (Gemini TTS, or the browser's voice if that fails)
```

| File | What it holds |
| --- | --- |
| `sim/state.py` | Trust, stages and reveal rules. No model calls. |
| `sim/persona.py` | Margaret's character and the observer's instructions |
| `sim/safety.py` | Distress screen and step-out message |
| `sim/session.py` | The turn pipeline |
| `sim/feedback.py` | Rule-based ratings with quotes, model-written tips |
| `sim/gemini.py` | API client, timing and cost estimate |

## Test it

```bash
python -m pytest            # rules, safety, memory, web flow (no key needed)
python evals/run_eval.py    # the real model against 36 labelled lines (key needed)
```

The automated tests use a stand-in for the model, so they check the app's logic, not the model's
judgement. `run_eval.py` checks the judgement, on typed text only: tone of voice needs a manual test.

## Privacy

Use no real student or resident data. Sessions live in server memory and are not written to disk.
Audio and text go to the Gemini API; on the free tier Google may use them to improve its products.

Built with the help of an AI coding assistant.
