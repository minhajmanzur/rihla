import asyncio
import os
import re
import time

os.environ["RIHLA_OFFLINE"] = "1"
os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"] = ""
import pytest
from fastapi.testclient import TestClient

from app import llm, places, vision
from app.dialogue import Session, handle, parse_rules
from app.main import STATIC, app
from app.planner import LINES, STOPS, Journey, Leg, only, plan, rank, search, stop_point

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


@pytest.mark.parametrize("hub", ["jubail", "muwaileh", "abudhabi"])
def test_every_stop_is_reachable_both_ways_and_fast(hub):
    t = time.time()
    for d in STOPS:
        if d != hub:
            assert search(stop_point(hub), stop_point(d)), f"{hub} to {d}"
            assert search(stop_point(d), stop_point(hub)), f"{d} to {hub}"
    assert time.time() - t < 60


# --- the wider network ---
def ids_in_map(block):
    js = (STATIC / "map.js").read_text(encoding="utf-8")
    body = js.split(f"const {block} = {{")[1].split("\n};")[0]
    return set(re.findall(r'(?:^|[\s,{])"?([\w-]+)"?: \[', body)), body


def test_every_station_can_be_picked_on_the_map_or_in_the_list():
    drawn, _ = ids_in_map("STOPS")
    assert drawn == set(STOPS)
    listed = {s["id"] for s in TestClient(app).get("/api/config").json()["stations"]}
    assert listed == set(STOPS)


def test_every_line_is_drawn_through_its_stops():
    drawn, body = ids_in_map("LINES")
    assert drawn == set(LINES)
    red = re.search(r'const RED = "(.+?)"', (STATIC / "map.js").read_text(encoding="utf-8"))[1].split()
    for lid, l in LINES.items():
        row = re.search(rf'(?:^|[\s,])"?{lid}"?: \[(.+?)\](?:,\s|,?$)(?=\s*(?:"?[\w-]+"?: \[|$|\n))', body, re.M)[1]
        names = [x for x in re.findall(r'"([\w-]+)"', row) if x in STOPS] + (red if "...RED" in row else [])
        assert names in (l["stops"], l["stops"][::-1]), lid


def test_station_names_are_unique():
    seen = {}
    for sid, s in STOPS.items():
        for n in {s["name"].lower(), *map(str.lower, s["aliases"])}:
            assert seen.setdefault(n, sid) == sid, n


@pytest.mark.parametrize("words,stop", [
    ("Ajman", "ajman"), ("RAK", "rak"), ("Ras Al Khaimah", "rak"), ("Abu Dhabi", "abudhabi"), ("Al Ain", "alain"), ("Fujairah", "fujairah"),
    ("Abu Dhabi train station", "adrail"), ("Dubai Etihad Rail station", "dxbrail"), ("the Fujairah railway station", "fujrail"), ("Liwa", "liwarail"),
    ("Al Barsha", "insurancemarket"), ("Onpassive", "garmin"), ("Jebel Ali", "nationalpaints"), ("Al Fahidi", "sharafdg"), ("UAE Exchange", "lifepharmacy"),
])
def test_places_people_say(words, stop):
    assert places.match_stop(words).stop_id == stop


@pytest.mark.parametrize("a,b,line,fare", [
    ("union", "ajman", "E400", 15), ("ibnbattuta", "abudhabi", "E101", 25), ("ghubaiba", "alain", "E201", 30), ("etisalat", "fujairah", "E700", 30),
    ("rak", "union", "RAKTA Dubai", 27), ("union", "rak", "RAKTA Dubai", 30), ("rak", "abudhabi", "RAKTA Abu Dhabi", 50), ("abudhabi", "rak", "RAKTA Abu Dhabi", 35),
    ("adrail", "dxbrail", "Etihad Rail", 39), ("fujrail", "adrail", "Etihad Rail", 55), ("dhaidrail", "fujrail", "Etihad Rail", 19),
])
def test_direct_intercity_rides_and_fares(a, b, line, fare):
    j = rank(search(stop_point(a), stop_point(b)), "fewest changes")[0]
    assert [r.line_name for r in j.rides] == [line] and j.fare == fare


def test_one_way_routes_are_not_used_backwards():
    for a, b, no in (("rak", "jubail", "115"), ("fujairah", "jubail", "116"), ("jubail", "rak", "RAKTA Sharjah")):
        assert all(no not in {r.line_name for r in j.rides} for j in search(stop_point(a), stop_point(b)))


def test_red_line_branches_connect():
    j = rank(search(stop_point("expo"), stop_point("ibnbattuta")), "fastest")[0]
    assert [r.end_id for r in j.rides] == ["nationalpaints", "ibnbattuta"]


def test_metro_connects_to_etihad_rail_on_foot():
    j = rank(search(stop_point("union"), stop_point("adrail")), "fewest changes")[0]
    assert j.rides[-1].line_name == "Etihad Rail" and any(l.kind == "walk" and l.end_id == "dxbrail" for l in j.legs)


def test_rare_services_and_booking_are_said_out_loud():
    r = talk(Session(), "from Dubai train station to Abu Dhabi train station")
    assert "Before you go:" in r and "Book ahead" in r and "lowest Comfort fare" in r
    assert "about 3 times a day" in talk(Session(), "from RAK to Abu Dhabi")
    assert "Before you go" not in talk(Session(), ASK)


def test_stations_that_are_not_open_are_never_a_destination():
    for q in ("from Union to Mirfa", "from Union to University City train station"):
        s = Session()
        assert "was not open when I last checked" in talk(s, q) and not s.journey


def test_etihad_rail_sign_never_confirms_a_train():
    s = Session()
    talk(s, "from Dubai train station to Abu Dhabi train station")
    r = vision.look(s, "read the sign", [], [sign("Etihad Rail")])
    assert "matches your" not in r and "train number" in r


def test_numbered_bus_sign_matches():
    s = Session()
    talk(s, "from Sharjah to Ajman")
    assert vision.look(s, "Is this my bus?", [], [sign("112 Ajman")]).startswith("That matches your 112.")


def test_picking_stations_by_id():
    c, sid = TestClient(app), "picker-session-0001"
    r = c.post("/api/say", json={"session": sid, "destination_id": "garmin"}).json()
    assert r["state"]["destination"] == "Garmin" and "starting from" in r["reply"]
    r = c.post("/api/say", json={"session": sid, "origin_id": "etisalat"}).json()
    assert r["state"]["origin"] == "e& (Etisalat)" and r["state"]["journey"]
    assert c.post("/api/say", json={"session": sid, "origin_id": "nowhere"}).status_code == 422
    assert c.post("/api/say", json={"session": sid}).status_code == 422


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


# --- metro and bus side by side ---
@pytest.mark.parametrize("a,b", [("union", "dubaimall"), ("ghubaiba", "moe"), ("dcc", "garmin"), ("ghubaiba", "ibnbattuta"), ("t3", "satwabus")])
def test_metro_and_bus_journeys_are_both_offered(a, b):
    s = Session()
    talk(s, f"from {STOPS[a]['name']} to {STOPS[b]['name']}")
    metro, bus = s.modes["by metro"], s.modes["by bus"]
    assert only(bus, "by bus") and all(r.mode == "bus" for r in bus.rides)
    assert metro and any(r.mode == "metro" for r in metro.rides)


def test_choosing_bus_then_metro_changes_the_journey():
    s = Session()
    r = talk(s, "from Union to Mall of the Emirates")
    assert "By bus only, it takes" in r
    r = talk(s, "Show me the bus journey")
    assert r.startswith("The bus journey is") and all(l.mode == "bus" for l in s.journey.rides) and "By metro only" in r
    r = talk(s, "Show me the metro journey")
    assert r.startswith("The metro journey is") and {l.line_name for l in s.journey.rides} == {"Red Line"}
    assert min(j.minutes for j in s.options) <= s.journey.minutes


def test_mode_choice_is_honest_when_it_is_impossible():
    s = Session()
    r = talk(s, "from Sharjah to Dubai Mall by metro")
    assert "There is no metro-only journey" in r and s.dest.stop_id == "dubaimall" and s.journey.rides[0].mode == "bus"
    s = Session()
    assert "I don't know a metro journey" in talk(s, "from RAK to Ajman by metro") and s.modes["by metro"] is None and s.journey


def test_bus_choice_survives_a_closed_line_and_an_added_stop():
    s = Session()
    talk(s, "from Union to Dubai Mall by bus")
    first = s.journey.rides[0].line_name
    talk(s, f"bus {first} is not running")
    assert first not in {r.line_name for r in s.journey.rides} and only(s.journey, "by bus")
    talk(s, "I need to stop at a pharmacy first")
    assert only(s.journey, "by bus") and any(l.kind == "visit" for l in s.journey.legs)


@pytest.mark.parametrize("text,pref", [
    ("take the bus from Union to Dubai Mall", "by bus"), ("from Union to Dubai Mall using the metro", "by metro"), ("bus only", "by bus"),
    ("without the metro", "by bus"), ("take me to Al Ain Bus Station", ""), ("from Union to Ajman bus station", ""), (ASK, "cheapest"),
    ("Find me the cheapest way to reach Dubai Mall from Sharjah, and explain where I need to change buses.", "cheapest"),
])
def test_metro_and_bus_words(text, pref):
    assert parse_rules(text, Session()).preference == pref


def test_api_returns_both_modes():
    st = TestClient(app).post("/api/say", json={"session": "modes-session-0001", "origin_id": "union", "destination_id": "moe"}).json()["state"]
    assert [m["preference"] for m in st["modes"]] == ["by metro", "by bus"] and all(m["found"] and m["only"] and m["steps"] for m in st["modes"])
    assert all(len(o["kinds"]) == len(o["lines"]) and set(o["kinds"]) <= {"bus", "metro", "rail"} for o in st["modes"] + st["options"])


def test_city_bus_numbers_on_signs():
    s = Session()
    talk(s, "from Al Ghubaiba to Business Bay by bus")
    assert s.journey.rides[0].line_name == "9"
    assert vision.look(s, "Is this my bus?", [], [sign("9 Business Bay")]).startswith("That matches your 9.")
    assert "probably not your bus" in vision.look(s, "Is this my bus?", [], [sign("93 Mall of the Emirates")])
    assert "matches" not in vision.look(s, "read the sign", [], [sign("Gate 9 Exit")])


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


def test_browsers_always_check_for_a_new_version():
    c = TestClient(app)
    for path in ("/", "/static/app.js?v=6", "/static/map.js?v=6", "/static/logos.js?v=6", "/static/emirates.js?v=6", "/static/style.css?v=6"):
        r = c.get(path)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
        assert c.get(path, headers={"If-None-Match": r.headers["etag"]}).status_code in (200, 304)


def test_all_seven_emirates_have_a_plate():
    names = set(re.findall(r'name: "([^"]+)"', (STATIC / "emirates.js").read_text(encoding="utf-8")))
    assert names == {"Abu Dhabi", "Dubai", "Sharjah", "Ajman", "Umm Al Quwain", "Ras Al Khaimah", "Fujairah"}
    assert {s["area"] for s in STOPS.values()} <= names
