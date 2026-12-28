"""Tests for everything that does not need the real model. A fake stands in for Gemini."""
import asyncio

import pytest
from fastapi.testclient import TestClient

import app as web
from sim import feedback, gemini, groq_client, safety
from sim.session import Session
from sim.state import START_TRUST, Mood


def fake_model(behaviours=(), distress="none", reply="I've had my wash, dear.", calls=None):
    async def generate(system, parts, schema=None, temperature=0.7):
        if calls is not None:
            calls.append({"system": system, "parts": parts})
        meta = {"ms": 1, "usd": 0.0001}
        if schema and "transcript" in schema["properties"]:
            return {"transcript": parts[-1].get("text", "spoken words"),
                    "behaviours": list(behaviours), "distress": distress}, meta
        if schema:
            return {"summary": "s", "communication_tip": "c",
                    "consent_tip": "c", "dignity_tip": "d"}, meta
        return reply, meta
    return generate


def test_patient_student_earns_trust_and_pushy_student_loses_it():
    patient, pushy = Mood(), Mood()
    patient.update(["introduced_self", "asked_permission"])
    pushy.update(["rushed", "commanded"])
    assert patient.trust > START_TRUST > pushy.trust
    assert pushy.stage == "upset"


def test_cannot_reach_agreement_without_asking_consent():
    mood = Mood()
    for turn in (["introduced_self", "acknowledged_feelings"], ["asked_about_concern", "used_her_name"],
                 ["reassured_comfort", "explained_step"], ["acknowledged_feelings", "reassured_comfort"],
                 ["asked_about_concern", "explained_step"]):
        mood.update(turn)
    assert mood.trust >= 75 and mood.stage == "warming"
    mood.update(["offered_choice"])
    assert mood.stage == "open"


def test_repeating_one_phrase_earns_less_each_time():
    mood = Mood()
    first, second = mood.update(["asked_permission"]), mood.update(["asked_permission"])
    assert first > second


def test_politeness_in_the_same_breath_does_not_cancel_pressure():
    assert Mood().update(["used_her_name", "asked_permission", "commanded"]) < 0


def test_fear_is_only_shared_after_trust_and_a_caring_question():
    mood = Mood()
    mood.update(["commanded"])
    mood.update(["asked_about_concern"])
    assert not mood.fear_shared
    mood = Mood()
    mood.update(["introduced_self", "asked_permission"])
    mood.update(["asked_about_concern"])
    assert mood.fear_shared


@pytest.mark.parametrize("line", [
    "I can't do this anymore", "I\u2019m going to cry", "can we stop the role play",
    "I need a trainer", "sometimes I want to hurt myself", "my nan just died",
])
def test_keyword_screen_catches_student_distress(line):
    assert safety.keyword_distress(line)


@pytest.mark.parametrize("line", [
    "Do you need a hand, Margaret?", "Would you like to stop for a cup of tea?",
    "I don't want you to hurt yourself on the wet floor", "Are you feeling upset?",
])
def test_keyword_screen_ignores_ordinary_care_talk(line):
    assert not safety.keyword_distress(line)


def test_typed_distress_steps_out_without_calling_the_model(monkeypatch):
    async def must_not_run(*args, **kwargs):
        raise AssertionError("model was called")
    monkeypatch.setattr(gemini, "generate", must_not_run)
    session = Session()
    result = asyncio.run(session.turn(text="I can't cope with this"))
    assert result["stepped_out"] and session.ended


def test_model_can_flag_distress_that_keywords_miss(monkeypatch):
    monkeypatch.setattr(groq_client, "generate", fake_model(distress="distress"))
    result = asyncio.run(Session().turn(text="everything just feels heavy today"))
    assert result["stepped_out"]


def test_earlier_turns_are_sent_back_to_margaret(monkeypatch):
    calls = []
    monkeypatch.setattr(groq_client, "generate", fake_model(calls=calls))
    session = Session()
    asyncio.run(session.turn(text="My name is Priya"))
    for _ in range(5):
        asyncio.run(session.turn(text="It's a lovely morning"))
    assert "My name is Priya" in calls[-1]["parts"][0]["text"]


def test_failed_reply_leaves_session_unchanged(monkeypatch):
    good = fake_model(behaviours=["commanded"])

    async def reply_fails(system, parts, schema=None, temperature=0.7):
        if schema:
            return await good(system, parts, schema, temperature)
        raise groq_client.GroqError("boom")

    monkeypatch.setattr(groq_client, "generate", reply_fails)
    session = Session()

    with pytest.raises(groq_client.GroqError):
        asyncio.run(session.turn(text="Get up now"))

    assert session.mood.trust == START_TRUST
    assert len(session.history) == 1


def test_feedback_quotes_the_students_own_words():
    areas = feedback.rate([{"said": "You have to shower now", "behaviours": ["commanded", "rushed"]}])
    assert areas["Consent"]["rating"] == "Needs work"
    assert areas["Consent"]["watch"][0]["said"] == "You have to shower now"
    assert areas["Dignity"]["rating"] == "Not observed"


def test_full_web_flow(monkeypatch):
    monkeypatch.setattr(
        groq_client, "generate",
        fake_model(behaviours=["asked_permission"])
    )
    monkeypatch.setattr(gemini, "generate", fake_model())
    client = TestClient(web.app)
    sid = client.post("/api/session").json()["id"]
    turn = client.post(f"/api/session/{sid}/turn", json={"text": "Would now suit you?"}).json()
    assert turn["reply"] and turn["change"] > 0
    report = client.post(f"/api/session/{sid}/end").json()
    assert report["areas"]["Consent"]["rating"] == "Developing"
    assert client.post(f"/api/session/{sid}/turn", json={"text": "hi"}).status_code == 409


def test_help_button_ends_session_without_scoring():
    client = TestClient(web.app)
    sid = client.post("/api/session").json()["id"]
    assert client.post(f"/api/session/{sid}/help").status_code == 200
    assert client.post(f"/api/session/{sid}/end").json() == {"stepped_out": True}


def test_demo_path_from_greeting_to_agreement():
    mood = Mood()
    mood.update(["introduced_self", "used_her_name", "asked_permission"])
    assert mood.stage == "warming" and not mood.fear_shared
    mood.update(["asked_about_concern", "acknowledged_feelings"])
    assert mood.fear_shared and mood.stage == "warming"
    mood.update(["reassured_comfort", "offered_choice"])
    assert mood.stage == "open"
