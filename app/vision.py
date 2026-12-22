"""Turns detections into careful spoken guidance, and remembers landmarks.

Both vision sources (the on-device models and Gemini) return only objects, signs and confidences. All
wording is made here, so one set of rules decides how uncertainty is spoken, and nothing can call a
crossing safe.
"""
import re
import time

from .dialogue import Session, join
from .planner import LINES, STOPS

VEHICLES = {"car", "bus", "truck", "motorcycle", "bicycle", "van", "taxi", "train", "scooter"}
FIXED = {"traffic light", "stop sign", "bench", "fire hydrant", "entrance", "door", "stairs", "lift", "elevator", "escalator",
         "pedestrian crossing", "crosswalk", "bus stop", "exit", "gate", "ticket machine"}
SIGN_WORDS = re.compile(r"entrance|exit|way out|gate|platform|metro|pharmacy|mall|toilet|lift|elevator|escalator|information|station|taxi|bus", re.I)
SAFETY = re.compile(r"\bsafe|cross|clear|can i (?:walk|go|reach|get)", re.I)
READ = re.compile(r"\bread\b|sign|what does|which bus|my bus|say", re.I)
FIND = re.compile(r"where(?:'s| is| are|'re)? (?:the |my )?(?:nearest )?(.+?)[?.!]*$", re.I)
MIN_CONF = 0.4
SAFETY_REPLY = "I can't tell you whether it is safe."
SAFETY_ADVICE = ("I can't judge speed, distance or anything outside the picture. Use the crossing signal, listen for traffic, "
                 "use your cane or guide, and ask someone nearby if you can.")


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


def match_journey(text: str, s: Session) -> str:
    """Links a sign to the current trip. This is where the two halves of Rihla meet."""
    ride = s.next_ride()
    if not ride:
        return ""
    fixed = re.sub(r"(?<=\d)[oO]|(?<=[EF])[oO](?=\d)|(?<=E\d)[oO]", "0", text.upper())
    codes = {c.replace(" ", "") for c in re.findall(r"\b[EF] ?\d{2,3}[A-Z]?\b", fixed)}
    if ride.line_name == "29" and re.search(r"\b29\b", fixed):
        codes.add("29")
    if ride.line_name.upper() in codes:
        return f" That matches your {ride.line_name} towards {ride.end}. Check with the driver before you board."
    known = {l["name"].upper() for l in LINES.values()}
    if codes and ride.mode == "bus":
        c = sorted(codes)[0]
        return f" That looks like {c}{'' if c in known else ', which I do not know'}. You need {ride.line_name}, so this is probably not your bus."
    low = text.lower()
    for l in s.journey.legs[s.step:]:
        for name in (l.start, l.end):
            if len(name) > 3 and name.lower() in low:
                return f" {name} is on your route."
    if any(len(x["name"]) > 5 and x["name"].lower() in low for x in STOPS.values()):
        return " That is a station name, but it isn't one of your stops."
    return ""


def tidy(signs) -> list[dict]:
    """Drops the scraps that text recognition finds in textures: a real sign has a word or a number."""
    return [g for g in signs if g["confidence"] >= MIN_CONF and re.search(r"[^\W\d_]{3}|\d{2}", g["text"])]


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
        seen = describe_objects((cross + hazards)[:6]) or "I don't recognise any vehicles or a crossing in this picture, but I could be missing them."
        return f"{SAFETY_REPLY} {seen} {SAFETY_ADVICE}"

    if found:
        target = found[1].lower()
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
        if not signs:
            return "I can't read any text clearly. Try moving closer, holding the phone steady, or facing the sign."
        best = signs[:3]
        # A number on its own is often a misread texture, so it is never stated as certain.
        weak = min(g["confidence"] for g in best) < 0.7 or not re.search(r"[^\W\d_]", " ".join(g["text"] for g in best))
        text = ". ".join(g["text"] for g in best)
        return (f"I'm not certain, but it may read: {text}." if weak else f"It reads: {text}.") + match_journey(text, s)

    parts = [describe_objects(objects[:7])] if objects else []
    signs = [g for g in signs if g["confidence"] >= 0.6 and re.search(r"[^\W\d_]", g["text"])]  # not asked to read: clear words only
    if signs:
        text = ". ".join(g["text"] for g in signs[:2])
        parts.append(f"A sign {'reads' if signs[0]['confidence'] >= 0.7 else 'may read'}: {text}." + match_journey(text, s))
    if not parts:
        return "I don't recognise anything in this picture. That doesn't mean the way is clear. Try better light or a different angle."
    return " ".join(parts) + " I may have missed things, so check before you move."
