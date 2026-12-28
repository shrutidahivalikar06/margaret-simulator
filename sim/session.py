
"""One practice session: the turn pipeline."""
import uuid
from dataclasses import dataclass, field

from . import config, gemini, groq_client, persona, safety
from .state import Mood

OPENING = "Oh. Hello, dear. I'm just having a sit. Did you want something?"


@dataclass
class Session:
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    mood: Mood = field(default_factory=Mood)
    history: list = field(
        default_factory=lambda: [{"who": "margaret", "text": OPENING}]
    )
    log: list = field(default_factory=list)
    ended: bool = False
    stepped_out: bool = False
    usd: float = 0.0

    @property
    def turns(self) -> int:
        return len(self.log)

    def trainer_view(self) -> dict:
        return {
            "trust": self.mood.trust,
            "stage": self.mood.stage,
            "usd": round(self.usd, 5),
            "fear_shared": self.mood.fear_shared,
        }

    def _step_out(self, heard: str) -> dict:
        self.stepped_out = self.ended = True
        return {
            "heard": heard,
            "stepped_out": True,
            "reply": safety.step_out_message(),
            "trainer": self.trainer_view(),
        }

    async def turn(
        self,
        audio_b64: str | None = None,
        text: str | None = None,
    ) -> dict:

        context = persona.transcript_text(self.history[-6:])

        parts = [{
            "text": (
                f"Earlier turns:\n{context}\n\n"
                "The student's latest turn follows."
            )
        }]

        # -------------------------------------------------
        # STEP 1: Analyse the student's latest message
        # -------------------------------------------------

        if audio_b64:
            # Gemini handles audio understanding.
            parts.append({
                "inlineData": {
                    "mimeType": "audio/wav",
                    "data": audio_b64,
                }
            })

            seen, meta1 = await gemini.generate(
                persona.analyst_prompt(),
                parts,
                schema=persona.ANALYSIS_SCHEMA,
                temperature=0.0,
            )

            heard = (seen.get("transcript") or "").strip()

        else:
            # Check typed text for distress before API calls.
            heard = (text or "").strip()

            if safety.keyword_distress(heard):
                self.history.append({
                    "who": "student",
                    "text": heard,
                })
                return self._step_out(heard)

            # Groq handles typed-text analysis.
            parts.append({"text": heard})

            seen, meta1 = await groq_client.generate(
                persona.analyst_prompt(),
                parts,
                schema=persona.ANALYSIS_SCHEMA,
                temperature=0.0,
            )

        self.usd += meta1["usd"]

        # -------------------------------------------------
        # STEP 2: Student distress and safety check
        # -------------------------------------------------

        if (
            safety.keyword_distress(heard)
            or seen.get("distress") == "distress"
        ):
            self.history.append({
                "who": "student",
                "text": heard or "(no words)",
            })
            return self._step_out(heard)

        if not heard:
            return {
                "heard": "",
                "reply": None,
                "trainer": self.trainer_view(),
            }

        # -------------------------------------------------
        # STEP 3: Update Margaret's trust and behaviour
        # -------------------------------------------------

        mood = Mood(
            self.mood.trust,
            dict(self.mood.seen),
            self.mood.fear_shared,
        )

        behaviours = seen.get("behaviours", [])
        change = mood.update(behaviours)

        revealed = (
            mood.fear_shared
            and not self.mood.fear_shared
        )

        history = self.history + [{
            "who": "student",
            "text": heard,
        }]

        # -------------------------------------------------
        # STEP 4: Generate Margaret's response using Groq
        # -------------------------------------------------

        reply, meta2 = await groq_client.generate(
            persona.margaret_prompt(mood, revealed),
            [{
                "text": (
                    f"Conversation so far:\n"
                    f"{persona.transcript_text(history)}\n\n"
                    "Margaret:"
                )
            }],
            temperature=0.8,
        )

        reply = (
            reply.removeprefix("Margaret:")
            .strip()
            .strip('"')
        )

        # Check if trainer intervention happened while waiting.
        if self.ended:
            return {
                "heard": heard,
                "reply": None,
                "trainer": self.trainer_view(),
            }

        # -------------------------------------------------
        # STEP 5: Save conversation state
        # -------------------------------------------------

        self.mood = mood

        self.history = history + [{
            "who": "margaret",
            "text": reply,
        }]

        self.usd += meta2["usd"]

        self.log.append({
            "said": heard,
            "behaviours": behaviours,
            "change": change,
            "distress": seen.get("distress"),
            "ms": meta1["ms"] + meta2["ms"],
        })

        if self.turns >= config.MAX_TURNS:
            self.ended = True

        # -------------------------------------------------
        # STEP 6: Return response to the application
        # -------------------------------------------------

        return {
            "heard": heard,
            "reply": reply,
            "style": persona.VOICE_STYLES[mood.stage],
            "behaviours": behaviours,
            "change": change,
            "ms": self.log[-1]["ms"],
            "limit_reached": self.ended,
            "trainer": self.trainer_view(),
        }
