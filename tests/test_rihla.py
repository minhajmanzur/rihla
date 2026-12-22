import asyncio
import os
import time

os.environ["RIHLA_OFFLINE"] = "1"
os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"] = ""
import pytest
from fastapi.testclient import TestClient

from app import llm, places, vision
from app.dialogue import Session, handle, parse_rules
from app.main import app
from app.planner import Journey, Leg, plan, rank, search, stop_point

ASK = "Find me the cheapest way to reach Dubai Mall from Sharjah"
SIGN = "E303 Union"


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


def test_planner_gives_four_distinct_preferences_from_one_plan():
    options = plan([stop_point("jubail"), stop_point("dubaimall")])
    prefs = ("fastest", "cheapest", "fewest changes", "least walking")
    best = {p: rank(options, p)[0] for p in prefs}
    assert len(options) > 1
    assert min(j.fare for j in options) == best["cheapest"].fare == 15
    assert min(j.minutes for j in options) == best["fastest"].minutes
    assert min(j.changes for j in options) == best["fewest changes"].changes
    assert min(j.walking for j in options) == best["least walking"].walking
    for p, j in best.items():
        assert j.legs, p
        assert j.minutes > 0 and j.fare >= 0


def test_demo_cheapest_route_uses_e306_and_a_real_dubai_mall_stop():
    s = Session()
    r = talk(s, ASK)
    assert s.preference == "cheapest" and s.origin.stop_id == "jubail" and s.dest.stop_id == "dubaimall"
    assert s.journey.rides[0].line_name == "E306"
    assert s.journey.fare == 15 and "15 dirhams" in r and "E306" in r


# --- conversation ---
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


def test_repeat_and_next_step():
    s = Session()
    first = talk(s, ASK)
    assert talk(s, "repeat") == first
    nxt = talk(s, "what's next")
    assert s.step == 1 and nxt.startswith("Take the Green Line")


@pytest.mark.parametrize("text,intent", [
    ("What is in front of me?", "look"), ("Can I safely reach the pedestrian crossing?", "look"), ("Read the signboard.", "look"),
    ("Where is the entrance?", "look"), ("Find the bus", "look"), ("Where is the bus?", "look"), ("Look for the exit", "look"),
    ("Can I board this bus?", "look"), ("what's next", "next"), ("I missed my bus", "missed"), ("what are my other options", "compare"),
    ("where do I change?", "explain"), ("how long will it take", "summary"), ("remember this as the north gate", "remember"),
    ("what do you remember", "recall"), ("make it the fastest", "preference"), ("is this my bus?", "look"), ("I need a pharmacy", "add_stop"),
    ("add a pharmacy stop", "add_stop"), ("How do I get to Dubai Mall?", "plan"), ("the red line is closed", "line_closed"),
    ("say that again", "repeat"), ("Actually take me to Mall of the Emirates instead", "plan"),
])
def test_intents(text, intent):
    assert parse_rules(text, Session()).intent == intent


# --- rerouting and sign matching, the full demo ---
def test_five_step_demo_in_order():
    s = Session()

    # 1. Cheapest route uses E306.
    r1 = talk(s, ASK)
    assert s.preference == "cheapest" and s.journey.rides[0].line_name == "E306"
    assert "15 dirhams" in r1 and "E306" in r1

    # 2. A different sign is probably not the bus.
    r2 = vision.look(s, "Is this my bus?", [], [sign(SIGN)])
    assert r2 == "It reads E303. You need E306, so this is probably not your bus."

    # 3. E306 stops running, so the route changes to E303.
    r3 = talk(s, "The E306 is not running")
    lines = {r.line_name for r in s.journey.rides}
    assert "E306" not in lines and "E303" in lines
    assert s.journey.rides[0].line_name == "E303" and "E303" in r3

    # 4. The same sign now matches, and the reply still tells the traveller to check with the driver.
    r4 = vision.look(s, "Is this my bus?", [], [sign(SIGN)])
    assert r4 == "That matches your E303. Check with the driver before you board."

    # 5. A pharmacy is added to the whole trip, with a real nearby place and the extra time.
    before = s.journey.minutes
    r5 = talk(s, "I need to stop at a pharmacy first")
    assert s.dest.stop_id == "dubaimall"
    assert [l.kind for l in s.journey.legs].count("visit") == 1
    assert s.journey.minutes > before and "adds about" in r5
    assert s.via[0].name.startswith("an unnamed") or any(
        p["name"] == s.via[0].name and round(p["lat"], 4) == round(s.via[0].lat, 4) and round(p["lon"], 4) == round(s.via[0].lon, 4)
        for p in places.POIS if p["kind"] == "pharmacy")


def test_sign_matching_changes_with_the_route():
    s = Session()
    talk(s, ASK)
    assert vision.look(s, "Is this my bus?", [], [sign("E306 Al Ghubaiba")]) == \
        "That matches your E306. Check with the driver before you board."
    assert vision.look(s, "Is this my bus?", [], [sign(SIGN)]) == \
        "It reads E303. You need E306, so this is probably not your bus."
    talk(s, "The E306 is not running")
    assert vision.look(s, "Is this my bus?", [], [sign(SIGN)]) == \
        "That matches your E303. Check with the driver before you board."


def test_unknown_bus_code_is_probably_not_the_bus():
    s = Session()
    talk(s, ASK)
    r = vision.look(s, "is this my bus?", [], [sign("E999 Somewhere")])
    assert r.startswith("It reads E999.") and "You need E306" in r and "probably not your bus" in r
    assert "do not know that line" in r


def test_sign_reading_handles_ocr_zero_letter_slips():
    s = Session()
    talk(s, ASK)
    assert vision.look(s, "is this my bus?", [], [sign("E3O3 Union")]).startswith("It reads E303. You need E306")


# --- vision and safety wording ---
@pytest.mark.parametrize("q", [
    "Can I safely reach the pedestrian crossing?", "is it safe", "can I cross", "is the way clear?",
    "Is it safe to walk to the entrance?", "Is it safe to board this bus?", "Can I get on the bus?", "Can I board now?",
])
@pytest.mark.parametrize("objects", [[], [obj("pedestrian crossing", .99)], [obj("car", .95)]])
def test_never_says_safe(q, objects):
    r = vision.look(Session(), q, objects, [])
    assert r.startswith(vision.SAFETY_REPLY)
    assert "it is safe to" not in r.lower() and "safe to walk" not in r.lower() and "safe to board" not in r.lower()
    assert "can't judge" in r and "ask someone" in r


def test_safety_reply_says_what_is_visible():
    r = vision.look(Session(), "Is it safe to board this bus?", [obj("bus", .9), obj("car", .6, x=.1)], [])
    assert r.startswith("I can't tell you whether it is safe.")
    assert "I can see a bus ahead" in r and "There is probably a car to your left" in r


def test_uncertainty_is_spoken():
    r = vision.look(Session(), "what is in front of me", [obj("bus", .9), obj("bicycle", .45, x=0)], [])
    assert "I can see a bus ahead" in r and "may be a bicycle to your left" in r
    assert "doesn't mean the way is clear" in vision.look(Session(), "what is in front of me", [], [])


def test_low_confidence_reading_is_hedged_not_guessed():
    s = Session()
    talk(s, ASK)
    r = vision.look(s, "read the sign", [], [sign("E306 Al Ghubaiba", .7)])
    assert "probably reads E306" in r and "not certain" in r
    assert "Check with the driver before you board" in r


def test_unreadable_sign_asks_for_another_photo_without_guessing():
    s = Session()
    talk(s, ASK)
    no_text = vision.look(s, "read the sign", [], [])
    noise = vision.look(s, "read the sign", [], [sign("AA). ll", .9)])
    blurry = vision.look(s, "read the sign", [], [sign("E303 Union", .5)])
    number_only = vision.look(s, "read the sign", [], [sign("10", .95)])
    for r in (no_text, noise, blurry, number_only):
        assert "can't read" in r and "another photo" in r
        assert "E303" not in r and "E306" not in r and "10" not in r


def test_text_noise_is_ignored_in_ahead_description():
    r = vision.look(Session(), "what is ahead", [obj("bus")], [sign("AA). ll", .6), sign("Exit", .5)])
    assert "read" not in r.lower() and "Exit" not in r


def test_find_an_object_and_read_a_related_sign():
    r = vision.look(Session(), "Find the bus", [obj("bus", .9)], [])
    assert "I can see a bus ahead" in r and "safe" not in r.lower()
    r = vision.look(Session(), "Where is my bag?", [obj("bus", .9)], [])
    assert "I don't see the bag in this picture" in r
    r = vision.look(Session(), "where is the exit?", [], [sign("EXIT", x=.0)])
    assert 'sign saying "EXIT" to your left' in r


def test_landmark_memory():
    s = Session()
    vision.look(s, "what is around me", [], [sign("ENTRANCE", x=.0)], heading=0)
    r = vision.look(s, "Where is the entrance?", [], [], heading=180)
    assert "don't see" in r and "to your right" in r
    assert "north gate" in vision.look(s, "", [], [], remember="north gate")
    assert "north gate" in talk(s, "where was the north gate")


# --- web and privacy ---
def test_api_five_step_demo():
    c = TestClient(app)
    sid = "api-demo-session-0001"
    r = c.post("/api/say", json={"session": sid, "text": ASK}).json()
    st = r["state"]
    assert st["journey"]["fare"] == 15 and st["journey"]["legs"][0]["line_name"] == "E306"
    assert {o["preference"] for o in st["options"]} == {"fastest", "cheapest", "fewest changes", "least walking"}
    for o in st["options"]:
        assert {"minutes", "fare", "changes", "walking", "lines", "steps"} <= set(o)
        assert o["steps"] and all(isinstance(x, str) and x for x in o["steps"])
    assert st["journey"]["steps"] and len(st["journey"]["steps"]) == len(st["journey"]["legs"])

    r = c.post("/api/look", json={"session": sid, "question": "Is this my bus?", "signs": [sign(SIGN)]}).json()
    assert r["reply"] == "It reads E303. You need E306, so this is probably not your bus."
    assert r["state"]["journey"]["legs"][0]["line_name"] == "E306"

    r = c.post("/api/say", json={"session": sid, "text": "The E306 is not running"}).json()
    assert r["state"]["journey"]["legs"][0]["line_name"] == "E303"

    r = c.post("/api/look", json={"session": sid, "question": "Is this my bus?", "signs": [sign(SIGN)]}).json()
    assert r["reply"] == "That matches your E303. Check with the driver before you board."

    before = r["state"]["journey"]["minutes"]
    r = c.post("/api/say", json={"session": sid, "text": "I need to stop at a pharmacy first"}).json()
    assert r["state"]["journey"]["minutes"] > before and "adds about" in r["reply"]
    assert any(l["kind"] == "visit" for l in r["state"]["journey"]["legs"])


def test_api_validation_and_home():
    c = TestClient(app)
    assert c.post("/api/say", json={"session": "x", "text": "hi"}).status_code == 422
    assert c.post("/api/look", json={"session": "api-look-session-001", "consent": "not-a-bool"}).status_code == 422
    assert c.get("/").status_code == 200
    assert c.get("/api/config").json()["notice"]


def test_photo_is_not_sent_to_cloud_without_explicit_consent(monkeypatch):
    from app import main as main_mod
    calls = []

    async def fake_see(image):
        calls.append(image)
        return None

    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(main_mod.llm, "see", fake_see)
    c = TestClient(app)
    sid = "consent-test-session-001"
    payload = {"session": sid, "question": "read the sign", "image": "aGVsbG8=", "signs": [sign(SIGN)]}

    r = c.post("/api/look", json={**payload, "consent": False}).json()
    assert r["source"] == "device" and calls == []
    r = c.post("/api/look", json={**payload}).json()
    assert r["source"] == "device" and calls == []
    r = c.post("/api/look", json={**payload, "consent": True}).json()
    assert calls == ["aGVsbG8="] and r["source"] == "device"
