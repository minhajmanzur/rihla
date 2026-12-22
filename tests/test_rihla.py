import asyncio
import os
import time

os.environ["RIHLA_OFFLINE"] = "1"
os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"] = ""
import pytest
from fastapi.testclient import TestClient

from app import places, vision
from app.dialogue import Session, handle, parse_rules
from app.main import app
from app.planner import Journey, Leg, plan, rank, search, stop_point

ASK = "Find me the cheapest way to reach Dubai Mall from Sharjah, and explain where I need to change buses."


def talk(s, *lines):
    for t in lines:
        out = asyncio.run(handle(t, s))
    return out["reply"]


def box(x=.45, h=.3):
    return [x, .2, .1, h]


def obj(label, c=.9, **k):
    return {"label": label, "confidence": c, "box": box(**k)}


def sign(text, c=.9, **k):
    return {"text": text, "confidence": c, "box": box(**k)}


# --- planner ---
def test_cheapest_and_fastest_differ_and_are_consistent():
    o = search(stop_point("jubail"), stop_point("dubaimall"))
    cheap, fast = rank(o, "cheapest")[0], rank(o, "fastest")[0]
    assert cheap.fare == 15 and fast.fare >= cheap.fare and fast.minutes <= cheap.minutes
    for j in o:
        for a, b in zip(j.legs, j.legs[1:]):
            assert a.end == b.start


def test_every_pair_of_stops_is_fast_and_reachable():
    from app.planner import STOPS
    t = time.time()
    for d in STOPS:
        if d != "jubail":
            assert search(stop_point("jubail"), stop_point(d)), d
    assert time.time() - t < 30


def test_transfer_window():
    ride = lambda z: Leg("ride", "a", "b", 5, zones=frozenset(z))
    assert Journey([ride({5}), ride({6})]).fare == 5
    assert Journey([ride({5}), Leg("visit", "b", "b", 40), ride({6})]).fare == 6
    assert Journey([Leg("ride", "a", "b", 5, flat_fare=12), ride({5, 6, 2})]).fare == 19.5


def test_blocked_line_is_never_used():
    for j in plan([stop_point("jubail"), stop_point("dubaimall")], "cheapest", frozenset({"E306"})):
        assert "E306" not in {r.line_name for r in j.rides}


# --- conversation ---
def test_brief_sentence():
    s = Session()
    r = talk(s, ASK)
    assert s.origin.stop_id == "jubail" and s.dest.stop_id == "dubaimall" and s.preference == "cheapest"
    assert "15 dirhams" in r and "change" in r.lower()


def test_pharmacy_interruption_keeps_the_journey():
    s = Session()
    talk(s, ASK)
    before = s.journey.minutes
    r = talk(s, "Actually, I need to stop at a pharmacy first.")
    assert s.dest.stop_id == "dubaimall" and s.preference == "cheapest"
    assert [l.kind for l in s.journey.legs].count("visit") == 1 and s.journey.minutes > before
    assert "check before you go" in r
    talk(s, "skip the pharmacy")
    assert not s.via and s.journey.minutes == before


def test_line_closure_and_reopening():
    s = Session()
    talk(s, ASK, "The E306 is not running")
    assert "E306" not in {r.line_name for r in s.journey.rides}
    talk(s, "E306 is running again")
    assert not s.blocked and s.journey.fare == 15


def test_replan_midway_starts_from_current_place():
    s = Session()
    talk(s, "from Sharjah to Dubai Mall cheapest", "I'm at Al Ghubaiba", "the green line is closed")
    assert s.origin.stop_id == "ghubaiba" and "E306" not in {r.line_name for r in s.journey.rides}


def test_pharmacy_moves_with_the_route():
    s = Session()
    talk(s, ASK, "I need to stop at a pharmacy first")
    first = s.via[0]
    talk(s, "E306 is cancelled")
    assert s.via_kinds == ["pharmacy"] and s.via[0].name != first.name
    kept = plan([s.origin, first, s.dest], "cheapest", frozenset({"E306"}))[0]
    assert (s.journey.fare, s.journey.minutes) < (kept.fare, kept.minutes)


def test_midway_after_pharmacy_does_not_go_back():
    s = Session()
    talk(s, ASK, "Actually, I need to stop at a pharmacy first.")
    n = next(i for i, l in enumerate(s.journey.legs) if l.kind == "visit")
    here = s.journey.legs[n]
    for _ in range(n + 1):
        talk(s, "next step")
    talk(s, "make it the fastest")
    assert not s.via and s.journey.legs[0].start == here.end


def test_off_route_and_new_destination():
    s = Session()
    talk(s, ASK, "I'm at Union")
    assert s.origin.stop_id == "union"
    talk(s, "Actually take me to Mall of the Emirates instead")
    assert s.dest.stop_id == "moe" and s.origin.stop_id == "union"


def test_asks_for_what_is_missing():
    s = Session()
    assert "starting from" in talk(s, "take me to Dubai Mall")
    talk(s, "Deira City Centre")
    assert s.origin.stop_id == "dcc" and s.journey


def test_unknown_place_leaves_journey_alone():
    s = Session()
    talk(s, ASK)
    legs = s.journey.legs
    assert "couldn't find" in talk(s, "stop at Zzyzx Emporium first")
    assert s.journey.legs == legs


@pytest.mark.parametrize("text,intent", [
    ("What is in front of me?", "look"), ("Can I safely reach the pedestrian crossing?", "look"), ("Read the signboard.", "look"),
    ("Where is the entrance?", "look"), ("what's next", "next"), ("I missed my bus", "missed"), ("what are my other options", "compare"),
    ("where do I change?", "explain"), ("how long will it take", "summary"), ("remember this as the north gate", "remember"),
    ("what do you remember", "recall"), ("make it the fastest", "preference"), ("is this my bus?", "look"), ("I need a pharmacy", "add_stop"), ("add a pharmacy stop", "add_stop"),
    ("How do I get to Dubai Mall?", "plan"), ("the red line is closed", "line_closed"), ("say that again", "repeat"),
])
def test_intents(text, intent):
    assert parse_rules(text, Session()).intent == intent


# --- vision ---
@pytest.mark.parametrize("q", ["Can I safely reach the pedestrian crossing?", "is it safe", "can I cross", "is the way clear?", "Is it safe to walk to the entrance?"])
@pytest.mark.parametrize("objects", [[], [obj("pedestrian crossing", .99)], [obj("car", .95)]])
def test_never_says_safe(q, objects):
    r = vision.look(Session(), q, objects, [])
    assert r.startswith(vision.SAFETY_REPLY) and "it is safe to" not in r.lower() and "ask someone" in r


def test_uncertainty_is_spoken():
    r = vision.look(Session(), "what is in front of me", [obj("bus", .9), obj("bicycle", .45, x=0)], [])
    assert "I can see a bus ahead" in r and "may be a bicycle to your left" in r
    assert "doesn't mean the way is clear" in vision.look(Session(), "what is in front of me", [], [])


def test_sign_is_checked_against_the_journey():
    s = Session()
    talk(s, ASK)
    assert "matches your E306" in vision.look(s, "read the sign", [], [sign("E306 Al Ghubaiba")])
    assert "probably not your bus" in vision.look(s, "is this my bus?", [], [sign("E303 Union")])


def test_text_noise_is_ignored():
    assert "read" not in vision.look(Session(), "what is ahead", [obj("bus")], [sign("AA). ll", .6), sign("Exit", .5)])
    assert "can't read" in vision.look(Session(), "read the sign", [], [sign("AA). ll", .9)])
    assert "not certain" in vision.look(Session(), "read the sign", [], [sign("10", .95)])


def test_landmark_memory():
    s = Session()
    vision.look(s, "what is around me", [], [sign("ENTRANCE", x=.0)], heading=0)
    r = vision.look(s, "Where is the entrance?", [], [], heading=180)
    assert "don't see" in r and "to your right" in r
    assert "north gate" in vision.look(s, "", [], [], remember="north gate")
    assert "north gate" in talk(s, "where was the north gate")


# --- web ---
def test_api():
    c = TestClient(app)
    sid = "test-session-000001"
    r = c.post("/api/say", json={"session": sid, "text": ASK}).json()
    assert r["state"]["journey"]["fare"] == 15 and len(r["state"]["options"]) == 4
    r = c.post("/api/say", json={"session": sid, "text": "read the sign"}).json()
    assert r["action"]["type"] == "look"
    r = c.post("/api/look", json={"session": sid, "question": "read the sign", "signs": [sign("E306")]}).json()
    assert "matches" in r["reply"]
    assert c.post("/api/say", json={"session": "x", "text": "hi"}).status_code == 422
    assert c.get("/").status_code == 200
