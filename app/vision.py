"""Turns detections into careful spoken guidance, and remembers landmarks.

Both vision sources (the on-device models and the optional Gemini layer) return only objects,
signs and confidences. All wording is made here, so one set of rules decides how uncertainty is
spoken, and nothing can call a crossing or a bus boarding safe.
"""
import re
import time

from .dialogue import Session, join
from .planner import LINES, STOPS

VEHICLES = {"car", "bus", "truck", "motorcycle", "bicycle", "van", "taxi", "train", "scooter"}
FIXED = {"traffic light", "stop sign", "bench", "fire hydrant", "entrance", "door", "stairs", "lift", "elevator", "escalator",
         "pedestrian crossing", "crosswalk", "bus stop", "exit", "gate", "ticket machine"}
SIGN_WORDS = re.compile(r"entrance|exit|way out|gate|platform|metro|pharmacy|mall|toilet|lift|elevator|escalator|information|station|taxi|bus", re.I)
SAFETY = re.compile(r"\bsafe(?:ly)?\b|\bsafety\b|\bcross\b|\bclear\b|\bcan i (?:walk|go|reach|get|board|enter|step)\b|\bboard\b|\bget on\b", re.I)
READ = re.compile(r"\bread\b|sign|what does|which bus|my bus|say", re.I)
FIND = re.compile(
    r"\b(?:where(?:'s| is| are|'re)|find|look for|can you see|do you see|point me to|show me)\s+"
    r"(?:the |my |a |an )?(?:nearest )?(.+?)(?:\s+(?:in|on) (?:this|the) (?:picture|photo|image))?[?.!]*$", re.I)
MIN_CONF = 0.4
READ_UNSURE = 0.6
READ_CERTAIN = 0.8
SAFETY_REPLY = "I can't tell you whether it is safe."
SAFETY_ADVICE = ("I can't judge speed, distance, signals or anything outside the picture. Use the crossing signal, listen for traffic, "
                 "use your cane or guide, and ask someone nearby if you can.")
NO_SIGN = "I can't read any text in this photo. Please take another photo, closer and steady, facing the sign."
BLURRY_SIGN = "I can't read this sign clearly enough. Please take another photo, closer and steady, facing the sign."


def side(box) -> str:
    x = box[0] + box[2] / 2
    return "to your left" if x < 0.36 else "to your right" if x > 0.64 else "ahead"


def offset(box) -> float:
    """Rough angle from the centre of the picture, assuming a typical 60 degree phone camera."""
    return (box[0] + box[2] / 2 - 0.5) * 60


def sure(c: float) -> str:
    return "I can see" if c >= 0.75 else "there is probably" if c >= 0.55 else "there may be"


def a(label: str) -> str:
    if label.endswith("s") and label not in ("bus",):
        return label
    return ("an " if label[0] in "aeiou" else "a ") + label


def plural(label: str, n: int) -> str:
    if n == 1:
        return a(label)
    many = {"person": "people", "bus": "buses", "bench": "benches"}.get(label, label if label.endswith("s") else label + "s")
    return f"{n if n < 5 else 'several'} {many}"


def describe_objects(objects) -> str:
    groups: dict = {}
    for o in objects:
        near = " and close" if o["box"][3] > 0.65 else ""
        groups.setdefault((sure(o["confidence"]), side(o["box"]) + near, o["label"]), []).append(o)
    by_phrase: dict = {}
    for (s, where, label), items in groups.items():
        by_phrase.setdefault(s, []).append(f"{plural(label, len(items))} {where}")
    text = " ".join(f"{s[0].upper() + s[1:]} {join(by_phrase[s])}." for s in ("I can see", "there is probably", "there may be") if s in by_phrase)
    return text


def _codes(text: str) -> set[str]:
    """Bus codes on a sign, allowing for the common OCR slips O/0, and spaces such as 'E 303'."""
    fixed = re.sub(r"(?<=\d)[oO]|(?<=[EF])[oO](?=\d)|(?<=E\d)[oO]", "0", text.upper())
    return {c.replace(" ", "") for c in re.findall(r"\b[EFXC] ?\d{2,3}[A-Z]?\b", fixed)}


def _station_note(text: str, s: Session) -> str:
    low = text.lower()
    for l in s.journey.legs[s.step:]:
        for name in (l.start, l.end):
            if len(name) > 3 and name.lower() in low:
                return f"{name} is on your route."
    if any(len(x["name"]) > 5 and x["name"].lower() in low for x in STOPS.values()):
        return "That is a station name, but it isn't one of your stops."
    return ""


def check_journey(text: str, s: Session) -> dict:
    """Compares a sign with the next ride on the current journey.

    This is where the camera and the planner meet. It returns a verdict, never a new route.
    """
    ride = s.next_ride()
    if not ride:
        if s.journey is None:
            return {"verdict": "none", "note": "Plan a trip first, and I can check the sign against your route."}
        return {"verdict": "none", "note": "You have no more rides on this journey."}

    codes = _codes(text)
    low = text.lower()
    known = {l["name"].upper() for l in LINES.values()}

    if ride.mode == "bus":
        # A bare number may be a gate or a platform, so it only counts first on the sign or after "bus" or "route".
        before = r"(?:^\s*|\b(?:bus|route|no\.?|number) ?)" if ride.line_name[0].isdigit() else r"\b"
        if not codes and (n := re.match(r"\s*(\d{1,3}[A-Z]?)\b", text.upper())) and n[1] in known:
            codes = {n[1]}
        if ride.line_name.upper() in codes or re.search(rf"{before}{re.escape(ride.line_name)}\b", text, re.I):
            return {"verdict": "match", "line": ride.line_name}
        if codes:
            return {"verdict": "mismatch", "line": sorted(codes)[0], "need": ride.line_name, "noun": "bus",
                    "unknown": sorted(codes)[0] not in known}
    elif ride.mode == "rail" and not codes:
        # The operator's name is on every train, so it can never confirm that this is the right one.
        if "etihad rail" in low:
            return {"verdict": "other", "note": "Your next ride is with Etihad Rail. Check the train number and platform on your ticket."}
    else:
        if ride.line_name.lower() in low:
            return {"verdict": "match", "line": ride.line_name}
        metro = sorted({l["name"] for l in LINES.values() if l["mode"] == "metro" and l["name"].lower() in low})
        others = [m for m in metro if m != ride.line_name]
        if others or codes:
            line = others[0] if others else sorted(codes)[0]
            return {"verdict": "mismatch", "line": line, "need": ride.line_name, "noun": "bus" if codes else "train", "unknown": False}
    return {"verdict": "other", "note": _station_note(text, s)}


def match_journey(text: str, s: Session) -> str:
    """A sentence to add after a sign reading, or an empty string when there is nothing to add."""
    v = check_journey(text, s)
    if v["verdict"] == "match":
        return f" That matches your {v['line']}. Check with the driver before you board."
    if v["verdict"] == "mismatch":
        return f" You need {v['need']}, so this is probably not your {v['noun']}."
    return f" {v['note']}" if v.get("note") else ""


def tidy(signs) -> list[dict]:
    """Drops the scraps that text recognition finds in textures: a real sign has a word or a number."""
    return [g for g in signs if g["confidence"] >= MIN_CONF and re.search(r"[^\W\d_]{3}|\d{2}", g["text"])]


def _sign_text(g: dict) -> str:
    return re.sub(r"\s+", " ", g["text"]).strip(" .,;:-")


def describe_signs(s: Session, signs: list[dict]) -> str:
    """Reads a sign aloud without guessing. Low confidence or no letters means 'take another photo'."""
    best = tidy(signs)[:3]
    if not best:
        return NO_SIGN
    texts = [_sign_text(g) for g in best if _sign_text(g)]
    if not texts or not any(re.search(r"[A-Za-z]{2,}", t) for t in texts):
        return BLURRY_SIGN
    confidence = min(g["confidence"] for g in best)
    if confidence < READ_UNSURE:
        return BLURRY_SIGN
    combined = ". ".join(texts)
    certain = confidence >= READ_CERTAIN
    v = check_journey(combined, s)
    if v["verdict"] == "match":
        if certain:
            return f"That matches your {v['line']}. Check with the driver before you board."
        return f"It probably reads {v['line']}. That looks like a match for your {v['line']}, but I am not certain. Check with the driver before you board."
    if v["verdict"] == "mismatch":
        lead = f"It reads {v['line']}." if certain else f"It probably reads {v['line']}."
        unknown = " I do not know that line." if v.get("unknown") else ""
        return f"{lead} You need {v['need']}, so this is probably not your {v['noun']}.{unknown}"
    lead = f"It reads {combined}." if certain else f"It probably reads {combined}."
    return lead + (f" {v['note']}" if v.get("note") else "")


def store(s: Session, name: str, kind: str, box, heading, confidence: float, now=None):
    name = re.sub(r"\s+", " ", name).strip()[:60]
    s.landmarks[:] = [m for m in s.landmarks if m["name"].lower() != name.lower()]
    s.landmarks.append({"name": name, "kind": kind, "side": side(box), "time": now or time.time(), "place": s.where(),
                        "confidence": round(confidence, 2),
                        "bearing": None if heading is None else (heading + offset(box)) % 360})
    del s.landmarks[:-30]


def relative(bearing: float, heading: float) -> str:
    d = (bearing - heading + 540) % 360 - 180
    if abs(d) < 25:
        return "roughly ahead of you"
    if abs(d) > 155:
        return "roughly behind you"
    return f"roughly {'half ' if abs(d) < 60 else ''}to your {'right' if d > 0 else 'left'}"


def ago(t: float) -> str:
    m = round((time.time() - t) / 60)
    return "a moment ago" if m < 1 else f"{m} minute{'s' * (m != 1)} ago"


def say_landmark(m: dict, heading=None) -> str:
    where = f" near {m['place']}" if m["place"] else ""
    if m["bearing"] is not None and heading is not None:
        return f"I noted {m['name']} {ago(m['time'])}{where}. If you haven't moved, it is {relative(m['bearing'], heading)}."
    return f"I noted {m['name']} {ago(m['time'])}{where}. It was {m['side']} then, but you may have moved or turned."


def recall(s: Session, query: str = "", heading=None) -> str:
    words = set(re.findall(r"\w{4,}", query.lower())) - {"what", "have", "seen", "remember", "landmarks", "where", "that", "nearest", "list", "saved"}
    hits = [m for m in reversed(s.landmarks) if words & set(re.findall(r"\w{4,}", m["name"].lower()))] if words else []
    if hits:
        return say_landmark(hits[0], heading)
    if not s.landmarks:
        return "I haven't noted any landmarks yet. Turn on the camera and ask me what is around you."
    return "I remember " + join([m["name"] for m in s.landmarks[-6:]]) + ". Ask where any of them is."


def look(s: Session, question: str, objects: list[dict], signs: list[dict], heading=None, remember="", source="device") -> str:
    objects = sorted((o for o in objects if o["confidence"] >= MIN_CONF), key=lambda o: -o["box"][3])
    signs = tidy(signs)
    if remember:
        extra = f" The sign there reads: {signs[0]['text']}." if signs else ""
        store(s, remember, "named", [0.4, 0, 0.2, 1], heading, 1.0)
        return f"Saved {remember}.{extra} Ask me where it is any time in this session."

    found = FIND.search(question)
    earlier = [dict(m) for m in s.landmarks]               # memory from before this picture
    for g in signs:
        if SIGN_WORDS.search(g["text"]) and g["confidence"] >= 0.6:
            store(s, f"the sign \"{g['text']}\"", "sign", g["box"], heading, g["confidence"])
    for o in objects:
        if o["label"] in FIXED and o["confidence"] >= 0.6:
            store(s, f"the {o['label']}", "object", o["box"], heading, o["confidence"])

    if SAFETY.search(question) and not (found and not re.search(r"safe", question, re.I)):
        hazards = [o for o in objects if o["label"] in VEHICLES or o["label"] in ("person", "stairs", "kerb", "obstacle")]
        cross = [o for o in objects if o["label"] in ("pedestrian crossing", "crosswalk", "traffic light")]
        seen = describe_objects((cross + hazards)[:6]) or "I don't recognise any vehicles, people or a crossing in this picture, but I could be missing them."
        return f"{SAFETY_REPLY} {seen} {SAFETY_ADVICE}"

    if found:
        target = found[1].lower().strip()
        words = set(re.findall(r"\w{4,}", target)) or {target}
        alike = {"entrance": {"entrance", "entry", "door"}, "exit": {"exit", "way out"}, "crossing": {"crossing", "crosswalk"},
                 "lift": {"lift", "elevator"}, "elevator": {"lift", "elevator"}}
        terms = set().union(*(alike.get(w, {w}) for w in words))
        for g in signs:
            if any(t in g["text"].lower() for t in terms):
                hedge = "I can read" if g["confidence"] >= 0.75 else "I may be able to read"
                return f"{hedge} a sign saying \"{g['text']}\" {side(g['box'])}. The {target} may be close to it, but follow the sign's arrow if there is one."
        hit = [o for o in objects if any(t in o["label"] for t in terms)]
        if hit:
            return describe_objects(hit[:3]) + " Move slowly and check as you go."
        s2 = Session(landmarks=earlier)
        old = recall(s2, " ".join(terms), heading)
        if old.startswith("I noted"):
            return f"I don't see the {target} in this picture. {old}"
        limit = " On this device I can only find entrances and exits by their signs." if source == "device" else ""
        return f"I don't see the {target} in this picture.{limit} Turn slowly and ask me again."

    if READ.search(question):
        return describe_signs(s, signs)

    parts = [describe_objects(objects[:7])] if objects else []
    clear = [g for g in signs if g["confidence"] >= 0.6 and re.search(r"[^\W\d_]", g["text"])]  # not asked to read: clear words only
    if clear:
        text = ". ".join(_sign_text(g) for g in clear[:2])
        suffix = match_journey(text, s)
        parts.append(f"A sign {'reads' if clear[0]['confidence'] >= 0.7 else 'may read'}: {text}.{suffix}")
    if not parts:
        return "I don't recognise anything in this picture. That doesn't mean the way is clear. Try better light or a different angle."
    return " ".join(parts) + " I may have missed things, so check before you move."
