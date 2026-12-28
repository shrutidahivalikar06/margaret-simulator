"""End-of-session feedback. Ratings come from rules; the model only writes advice."""
from . import gemini, persona
from .session import Session

AREAS = {
    "Communication": {
        "good": ["introduced_self", "used_her_name", "explained_step", "acknowledged_feelings",
                 "asked_about_concern"],
        "bad": ["rushed", "dismissed_feelings", "argued_memory"],
    },
    "Consent": {
        "good": ["asked_permission", "offered_choice", "respected_no"],
        "bad": ["commanded", "deceived"],
    },
    "Dignity": {
        "good": ["reassured_comfort", "used_her_name", "acknowledged_feelings"],
        "bad": ["talked_down", "threatened_or_shamed"],
    },
}


def quotes(found: list[tuple], limit: int = 2) -> list[dict]:
    """One entry per thing the student said, listing everything it showed."""
    by_line: dict[str, list[str]] = {}
    for said, behaviour in found:
        by_line.setdefault(said, []).append(behaviour.replace("_", " "))
    return [{"said": s, "what": ", ".join(dict.fromkeys(b))} for s, b in by_line.items()][:limit]


def rate(log: list[dict]) -> dict:
    """Rate each area from what was observed, with the student's own words as evidence."""
    out = {}
    for area, rule in AREAS.items():
        good = [(t["said"], b) for t in log for b in t["behaviours"] if b in rule["good"]]
        bad = [(t["said"], b) for t in log for b in t["behaviours"] if b in rule["bad"]]
        kinds = {b for _, b in good}
        if not good and not bad:
            rating = "Not observed"
        elif len(bad) >= 2 or (bad and len(kinds) < 2) or not good:
            rating = "Needs work"
        elif not bad and len(kinds) >= 2:
            rating = "Strong"
        else:
            rating = "Developing"
        out[area] = {
            "rating": rating,
            "did_well": quotes(good),
            "watch": quotes(bad),
        }
    return out


SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "STRING"},
        "communication_tip": {"type": "STRING"},
        "consent_tip": {"type": "STRING"},
        "dignity_tip": {"type": "STRING"},
    },
    "required": ["summary", "communication_tip", "consent_tip", "dignity_tip"],
}

COACH = """You are a kind, direct aged care educator. A student has just practised talking with a
simulated resident with mild memory loss who did not want a shower. Using the transcript and the
ratings, write a 2-sentence summary and one practical tip (under 30 words, with example wording)
for each area. A resident may refuse: success is respecting her choice and finding a safe option,
NOT getting her showered. Do not invent things that were not said. Address the student as "you"."""


async def build(session: Session) -> dict:
    areas = rate(session.log)
    result = {"areas": areas, "turns": session.turns, "coach": None,
              "final_stage": session.mood.stage, "fear_found": session.mood.fear_shared}
    if not session.log:
        return result
    ratings = ", ".join(f"{a}: {v['rating']}" for a, v in areas.items())
    try:
        coach, meta = await gemini.generate(
            COACH,
            [{"text": f"Ratings: {ratings}\n\n{persona.transcript_text(session.history)}"}],
            schema=SCHEMA, temperature=0.3)
        session.usd += meta["usd"]
        result["coach"] = coach
    except gemini.GeminiError:
        pass  # the rule-based ratings and quotes are still shown
    return result
