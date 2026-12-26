"""Conversation: works out what was asked, updates the journey, and says what happened.

Understanding and answering are separate. Rules (or Gemini, when a key is set and the rules do not
recognise the sentence) only produce a Command. Every fare, time and transfer in a reply comes from the
planner, so a language model can never invent one.
"""
import re
import time
from dataclasses import dataclass, field

from . import llm, places
from .planner import LINES, MODES, NET, STOPS, Journey, Point, only, plan, rank

LINE_NAMES = {l["name"].lower(): l["name"] for l in LINES.values()}


@dataclass
class Command:
    intent: str
    origin: str = ""
    destination: str = ""
    place: str = ""
    preference: str = ""
    line: str = ""
    question: str = ""


@dataclass
class Session:
    origin: Point | None = None
    dest: Point | None = None
    via: list[Point] = field(default_factory=list)
    via_kinds: list[str] = field(default_factory=list)
    preference: str = "fastest"
    blocked: set[str] = field(default_factory=set)
    options: list[Journey] = field(default_factory=list)
    modes: dict[str, Journey | None] = field(default_factory=dict)      # the best trip by metro, and by bus
    journey: Journey | None = None
    step: int = 0
    pending: str = ""
    waiting_stop: str = ""
    last_reply: str = "I haven't said anything yet."
    landmarks: list[dict] = field(default_factory=list)
    seen: float = field(default_factory=time.time)

    def next_ride(self):
        return next((l for l in self.journey.legs[self.step:] if l.kind == "ride"), None) if self.journey else None

    def where(self) -> str:
        if self.journey and self.step < len(self.journey.legs):
            return self.journey.legs[self.step].start
        return self.origin.name if self.origin else ""


# ---------- understanding ----------

VISION = re.compile(
    r"in front of me|around me|ahead of me|what (?:do|can) you see|look around|describe (?:the|this|my|what)|"
    r"\bread\b|what does (?:it|this|that|the sign)|sign ?board|"
    r"\bfind (?:the|my|a|an)\b|\blook for (?:the|my|a|an)\b|\bcan you see\b|\bdo you see\b|\bpoint me to\b|"
    r"where(?:'s| is| are) (?:the |my |a |an )?(?:nearest )?"
    r"(?:entrance|exit|door|crossing|stairs|lift|elevator|escalator|platform|gate|way out|bus|taxi|car|train|toilet|pharmacy|atm|bench|person|obstacle|sign)\b|"
    r"safe(?:ly)?\b|\bsafety\b|\bboard\b|\bget on\b|can i cross|cross the (?:road|street)|pedestrian crossing|is this my bus|which bus is this|"
    r"is (?:it|the (?:way|path|road)) clear", re.I)


BUS, METRO = r"bus(?:es)?\b(?! (?:station|stop|terminal))", r"(?:metro|train)\b(?! station)"


def _preference(t: str) -> str:
    if re.search(r"cheap|lowest (?:fare|price|cost)|less money|save money", t):
        return "cheapest"
    if re.search(r"fewe(?:st|r) (?:changes|transfers)|least (?:changes|transfers)|without chang|direct", t):
        return "fewest changes"
    if re.search(r"(?:least|less|minimum|avoid|without|not much|can't|cannot) walk", t):
        return "least walking"
    if re.search(r"fast|quick|soonest|hurry", t):
        return "fastest"
    if re.search(rf"\b(?:by|using|only|just|prefer|take|on) (?:the |a )?{BUS}|\bbus(?:es)?[- ](?:only|journey|route|option|trip)s?\b|\b(?:without|avoid|no) (?:the )?metro\b", t):
        return "by bus"
    if re.search(rf"\b(?:by|using|only|just|prefer|take|on) (?:the |a )?{METRO}|\b(?:metro|train)[- ](?:only|journey|route|option|trip)s?\b|\b(?:without|avoid|no) (?:the |any )?bus(?:es)?\b", t):
        return "by metro"
    return ""


def _line(t: str) -> str:
    for low, name in LINE_NAMES.items():
        if name.isdigit():
            if re.search(rf"\b(?:bus|route|number) {name}\b|\b{name} (?:bus|is|isn't)\b", t):
                return name
        elif re.search(rf"\b{low[0]}\s?{low[1:]}\b" if low[1].isdigit() else rf"\b{low}\b", t):
            return name
    return ""


TAIL = (r"(?:\s*,?\s*(?:and\s+(?:explain|tell|show|say|let|where)\b.*|(?:only )?(?:by|using|on) (?:the |only |just )?(?:bus|buses|metro|train|public transport)\b(?! station).*|"
        r"(?:using|with|via|for) (?:the )?(?:cheap|fast|few|least|lowest|quick).*|instead|please|as (?:fast|cheap|quick).*))?[.?!]*$")
GO = r"(?:reach|get to|go to|going to|travel to|take me to|way to|route to|journey to|bus to|metro to|directions to|head to|to)"


def parse_rules(text: str, s: Session) -> Command | None:
    t = re.sub(r"\s+", " ", text.lower().replace("’", "'")).strip()
    if re.fullmatch(r"(?:please )?(?:repeat|say (?:that|it) again|pardon|sorry|what did you say)[\w ]*[.?!]*", t):
        return Command("repeat")
    if re.search(r"\b(?:start over|new (?:journey|trip)|forget (?:the|this|my) (?:journey|trip)|cancel (?:the|this|my) (?:journey|trip)|reset)\b", t):
        return Command("reset")
    m = re.search(r"\b(?:remember|save|mark) (?:this|that|here|it)(?: place| spot)?(?: as| is)?\s*(?:the |my )?(.*?)[.?!]*$", t)
    if m:
        return Command("remember", place=m[1] or "this place")
    if re.search(r"what (?:have you seen|do you remember|landmarks)|(?:my|list|saved|which) landmarks|where (?:was|did i|did you see)", t):
        return Command("recall", place=t)
    line = _line(t)
    if line and re.search(r"running again|open again|back (?:on|to normal|running)|working again|reopened", t):
        return Command("line_open", line=line)
    if line and re.search(r"cancel|not (?:running|working|coming|available)|isn't|closed|suspend|delay|stopped|disrupt|broken|avoid|full|no longer|skip|don't want", t):
        return Command("line_closed", line=line)
    if re.search(r"\bmissed\b", t):
        return Command("missed")
    if VISION.search(t):
        return Command("look", question=text.strip())
    kind = places.kind_of(t)
    if re.search(r"\b(?:skip|remove|forget|don't need|no longer need|never mind|drop)\b", t) and (kind or "stop" in t) and s.via:
        return Command("remove_stop", place=kind or "")
    m = re.search(r"\b(?:i'm|i am|we're|we are) (?:now |already |currently )?(?:at|in|near) (.+?)(?: now| already)?[.?!]*$|"
                  r"\b(?:arrived at|reached|got off at|i've got to|made it to) (.+?)(?: now)?[.?!]*$", t)
    if m and s.pending != "origin" and not re.search(rf"\b{GO} ", (m[1] or m[2])):
        return Command("progress", place=m[1] or m[2])
    if re.search(r"\b(?:next step|what'?s next|what next|what now|done|i'm on (?:the|it)|i'm off|got on|got off|next)\b", t) and len(t) < 60:
        return Command("next")
    if re.search(r"where (?:do|should|must|will) i (?:need to )?(?:change|transfer|switch|get off)|explain (?:the )?(?:changes|transfers)", t) and " from " not in t and " to reach" not in t:
        return Command("explain")
    pref = _preference(t)
    m = re.search(r"\b(?:stop|stopping|stop off|stop by|pass by|go via|via|pop in(?:to)?|drop by|call in)\b(?: (?:at|by|in|to|for))? (.+?)(?: first| on the way| before.*)?" + TAIL, t)
    if kind and (m or re.search(r"\b(?:add|stop|need|want|buy|get|find|visit|first|nearest|on the way|go|where)\b", t)):
        return Command("add_stop", place=kind)
    if m and " from " not in t:
        return Command("add_stop", place=m[1])
    # Drop trailing requests, so "...from Sharjah, and explain where I need to change" is not read as "from X to Y".
    t = re.sub(r"\s*,?\s*\band (?:then )?(?:explain|tell|show|say|let|where)\b.*$", "", t)
    t = re.sub(r"\s*,?\s*(?:the )?(?:cheapest|fastest|quickest)(?: way| route| option)?(?: possible)?[.?!]*$", "", t) or t
    o = d = ""
    if m := re.search(rf"\bfrom (.+?) {GO} (.+?){TAIL}", t):
        o, d = m[1], m[2]
    elif m := re.search(rf"\b{GO} (.+?) from (.+?){TAIL}", t):
        d, o = m[1], m[2]
    elif m := re.search(rf"\bfrom (.+?){TAIL}", t):
        o = m[1]
    elif m := re.search(rf"\b(?:{GO[3:-4]}) (.+?){TAIL}|^to (.+?){TAIL}", t):
        d = m[1] or m[2]
    d = re.sub(r"^(?:reach|get to|go to|travel to|visit|be at) ", "", d)
    if o or d:
        return Command("plan", origin=re.sub(r"^(?:here in|the) ", "", o), destination=d, preference=pref)
    if pref:
        return Command("preference", preference=pref)
    if re.search(r"\b(?:other|another|alternative|compare|options|different (?:way|route))\b", t):
        return Command("compare")
    if re.search(r"how (?:long|much|far|many)|\bfare\b|\bcost\b|what time|when will|summar|my journey|the plan", t):
        return Command("summary")
    if re.search(r"^(?:help|hi|hello|hey|salam)\b|what can you do", t):
        return Command("help")
    if s.pending in ("origin", "destination") and len(t.split()) <= 8:
        t = re.sub(r"^(?:i'm|i am|we're|it's)?\s*(?:at|in|from|near|to)?\s*", "", t).strip(" .?!")
        return Command("plan", **{s.pending: t})
    if p := places.match_stop(t):
        return Command("plan", destination=p.name)
    return None


# ---------- saying things ----------

def money(x: float) -> str:
    return "no fare" if not x else f"{x:g} dirhams" if x == int(x) else f"{x:.2f} dirhams"


def duration(m: int) -> str:
    h, r = divmod(m, 60)
    parts = ([f"{h} hour" + "s" * (h > 1)] if h else []) + ([f"{r} minute" + "s" * (r != 1)] if r or not h else [])
    return " ".join(parts)


def vehicle(l) -> str:
    return f"the {l.line_name}" + {"bus": " bus", "rail": " train"}.get(l.mode, " metro")


def join(items):
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def say_leg(l) -> str:
    if l.kind == "walk":
        return f"walk about {l.minutes} minute{'s' * (l.minutes != 1)} to {l.end}"
    if l.kind == "visit":
        return f"stop at {l.start}; I've allowed {l.minutes} minutes"
    way = f" towards {l.towards}" if l.mode != "bus" and l.towards != l.end else ""
    return f"take {vehicle(l)}{way} from {l.start}, and get off at {l.end}"


def step_list(legs) -> list[str]:
    out = []
    for i, l in enumerate(legs):
        t = say_leg(l)
        prev = next((p for p in reversed(legs[:i]) if p.kind == "ride"), None)
        if l.kind == "ride" and prev and legs[i - 1].kind == "ride":
            t = f"at {l.start}, change to {vehicle(l)}" + (f" towards {l.towards}" if l.mode != "bus" and l.towards != l.end else "") + f" and get off at {l.end}"
        out.append(("First, " if i == 0 and len(legs) > 1 else "Then " if i else "") + t + ".")
    return out


def sentence_steps(legs) -> list[str]:
    return [s[:1].upper() + s[1:] for s in step_list(legs)]


def say_steps(legs) -> str:
    return " ".join(sentence_steps(legs))


def say_changes(j: Journey) -> str:
    r = j.rides
    if not r:
        return "There is nothing to change: you can walk."
    if len(r) == 1:
        return f"No changes. Stay on {vehicle(r[0])} until {r[0].end}."
    parts = []
    for a, b in zip(r, r[1:]):
        if a.end_id == b.start_id:
            parts.append(f"get off {vehicle(a)} at {a.end} and change there to {vehicle(b)}")
        else:
            parts.append(f"get off {vehicle(a)} at {a.end}, make your way to {b.start}, and board {vehicle(b)}")
    return f"You change {'once' if len(parts) == 1 else str(len(parts)) + ' times'}: " + "; then ".join(parts) + "."


def headline(j: Journey) -> str:
    n = j.changes
    return f"about {duration(j.minutes)}, {money(j.fare)}, {'no changes' if not n else str(n) + ' change' + 's' * (n > 1)}"


def compare_line(s: Session) -> str:
    """One sentence on what the listener gives up by taking this option."""
    j, other = s.journey, None
    if s.preference != "fastest":
        other = rank(s.options, "fastest")[0]
        if other.minutes < j.minutes:
            extra = other.fare - j.fare
            cost = f"costs {money(extra)} more" if extra > 0 else "costs the same" if not extra else f"costs {money(-extra)} less"
            return f" The fastest option saves {duration(j.minutes - other.minutes)} and {cost}."
    else:
        other = rank(s.options, "cheapest")[0]
        if other.fare < j.fare:
            return f" You could save {money(j.fare - other.fare)} if you accept {duration(other.minutes - j.minutes)} more."
    return ""


HELP = ("Tell me where you want to go, for example: find me the cheapest way to Dubai Mall from Sharjah. "
        "You can interrupt at any time: add a pharmacy stop, say a line is closed, or tell me where you are. "
        "Turn on the camera and ask what is in front of you, or ask me to read a sign.")


# ---------- acting ----------

def replan(s: Session) -> bool:
    """Plans again. A stop asked for by kind ("a pharmacy") is chosen afresh, since another one may now be closer."""
    kinds = [k for k in s.via_kinds if k]
    old = (s.via, s.via_kinds)
    s.via, s.via_kinds = [v for v, k in zip(*old) if not k], [k for k in s.via_kinds if not k]
    _plan(s)
    for k in kinds:
        if s.journey and not fit(s, places.near(k, anchors(s))[:5], k):
            s.via, s.via_kinds = old               # nothing near the new route: keep the stop we had
            _plan(s)
            break
    return bool(s.journey)


def _plan(s: Session):
    points, blocked = [s.origin, *s.via, s.dest], frozenset(s.blocked)
    s.options = plan(points, "fastest" if s.preference in MODES else s.preference, blocked)
    s.modes = {}
    for m in MODES:
        found = plan(points, m, blocked)
        s.modes[m] = found[0] if found and any(r.mode in MODES[m] for r in found[0].rides) else None
    s.journey = s.modes.get(s.preference) or (s.options[0] if s.options else None)
    s.step = 0


def anchors(s: Session) -> list[Point]:
    """Where a detour costs least: the places on this journey where the traveller is already on foot."""
    ids = [x for l in s.journey.legs[s.step:] if l.kind == "ride" for x in (l.start_id, l.end_id)]
    return [Point("", STOPS[i]["lat"], STOPS[i]["lon"]) for i in ids] or [s.origin, s.dest]


def fit(s: Session, found: list[Point], kind: str) -> Point | None:
    """Tries each candidate at each position in the trip, keeps the best whole journey, and returns the stop used."""
    tries = []
    for p in found:
        for at in range(len(s.via) + 1) if kind else [len(s.via)]:
            via = [*s.via[:at], p, *s.via[at:]]
            if opts := plan([s.origin, *via, s.dest], s.preference, frozenset(s.blocked)):
                tries.append((opts, via, at, p))
    if not tries:
        return None
    best = rank([t[0][0] for t in tries], s.preference)[0]
    _, s.via, at, p = next(t for t in tries if t[0][0] is best)
    s.via_kinds.insert(at, kind)
    _plan(s)
    return p


NO_ROUTE = "I couldn't find a public transport journey for that in the network I know"


def mode_name(j: Journey, m: str) -> str:
    if m == "by bus":
        return "bus"
    kinds = {r.mode for r in j.rides}
    return "metro and train" if {"metro", "rail"} <= kinds else "train" if "rail" in kinds else "metro"


def mode_line(s: Session) -> str:
    """The metro-only and bus-only journeys, when they differ from the one just described."""
    out = ""
    for m, j in s.modes.items():
        if j and only(j, m) and not only(s.journey, m):
            out += f" By {mode_name(j, m)} only, it takes {headline(j)}."
    return out


def way(s: Session, there: str = "") -> str:
    """How a reply opens: "The cheapest way to Union is", or what happened to a request for metro or bus."""
    if s.preference not in MODES:
        return f"The {s.preference} {'way' if there else 'journey'}{there} is"
    word, j = s.preference[3:], s.modes[s.preference]
    if j and only(j, s.preference):
        return f"The {mode_name(j, s.preference)} journey{there} is"
    if j:
        return f"There is no {word}-only journey{there}. The one with the most {word} travel is"
    return f"I don't know a {word} journey{there}. The fastest way is"


def warnings(j: Journey) -> str:
    """Services with few departures, or that need booking, are said out loud once each."""
    notes = list(dict.fromkeys(r.note for r in j.rides if r.note))
    return f" Before you go: {' '.join(notes)}" if notes else ""


def not_open(text: str) -> str:
    """A reply if this names an Etihad Rail station that is announced but not open."""
    t, plans = text.lower(), NET["planned"]
    for p in plans["stations"]:
        if re.search(p["match"], t) and (p["match"] != "university city" or re.search(r"rail|train|station", t)):
            when = ("on " if p["due"][0].isdigit() else "in ") + p["due"]
            return f"The Etihad Rail station at {p['name']} was not open when I last checked, in {plans['checked']}. It was due to open {when}."
    return ""


def describe(s: Session, lead: str) -> str:
    if not s.journey.legs:
        return f"You're already at {s.dest.name}."
    return f"{lead} {headline(s.journey)}. {say_steps(s.journey.legs)}{compare_line(s)}{mode_line(s)}{warnings(s.journey)}"


async def handle(text: str, s: Session) -> dict:
    cmd = parse_rules(text, s)
    source = "rules"
    if cmd is None and llm.enabled():
        cmd, source = await llm.understand(text, s), "gemini"
    if cmd is None:
        return {"reply": "Sorry, I didn't follow that. Try naming a place, or say help to hear what I can do.", "intent": "unknown", "source": source}
    reply = await execute(cmd, s)
    out = {"reply": reply, "intent": cmd.intent, "source": source}
    if cmd.intent in ("look", "remember"):
        out["action"] = {"type": cmd.intent, "question": cmd.question, "name": cmd.place}
    elif cmd.intent != "repeat":
        s.last_reply = reply
    return out


async def pick(s: Session, origin_id: str, destination_id: str) -> dict:
    """Stations chosen on the map or from the list. Ids are exact, so nothing is guessed from a name."""
    name = lambda i: STOPS[i]["name"] if i else ""
    reply = await execute(Command("plan", origin=name(origin_id), destination=name(destination_id)), s)
    s.last_reply = reply
    return {"reply": reply, "intent": "plan", "source": "picked"}


async def execute(c: Command, s: Session) -> str:
    if c.intent == "repeat":
        return s.last_reply
    if c.intent == "help":
        return HELP
    if c.intent in ("look", "remember"):
        return ""                                  # the browser takes a picture and calls /api/look
    if c.intent == "recall":
        from .vision import recall
        return recall(s, c.place)
    if c.intent == "reset":
        s.origin = s.dest = s.journey = None
        s.via, s.via_kinds, s.options, s.blocked, s.modes = [], [], [], set(), {}
        s.pending = s.waiting_stop = ""
        s.step, s.preference = 0, "fastest"
        return "Journey cleared. Where would you like to go?"
    if c.intent == "plan":
        return await do_plan(c, s)
    if c.intent == "line_closed" and c.line:
        s.blocked.add(c.line)
        if not s.journey:
            return f"Noted. I'll avoid {c.line}."
        if c.line not in {r.line_name for r in s.journey.legs[s.step:] if r.kind == "ride"}:
            return f"Noted, I'll avoid {c.line}. Your journey doesn't use it, so nothing changes."
        rebase(s)
        if not replan(s):
            return f"{NO_ROUTE} without {join(sorted(s.blocked))}. Say when a line is running again and I'll try once more."
        return describe(s, f"OK, avoiding {join(sorted(s.blocked))}. The new journey takes")
    if c.intent == "line_open" and c.line:
        s.blocked.discard(c.line)
        if not (s.origin and s.dest):
            return f"Good, {c.line} is back in use."
        rebase(s)
        return describe(s, f"Good, {c.line} is available again. Your journey is") if replan(s) else NO_ROUTE + "."
    if c.intent == "add_stop":
        return await do_add_stop(c, s)

    if not s.journey:
        if c.intent == "preference":
            s.preference = c.preference
            return f"OK, I'll look for the {c.preference.removeprefix('by ')} journey. Where would you like to go?"
        s.pending = "destination"
        return "We don't have a journey yet. Where would you like to go?"

    if c.intent == "remove_stop":
        rebase(s)
        keep = [i for i, k in enumerate(s.via_kinds) if c.place and k != c.place]
        s.via, s.via_kinds = [s.via[i] for i in keep], [s.via_kinds[i] for i in keep]
        return describe(s, "Stop removed. Your journey is") if replan(s) else NO_ROUTE + "."
    if c.intent == "preference":
        rebase(s)
        s.preference = c.preference
        return describe(s, way(s)) if replan(s) else NO_ROUTE + "."
    if c.intent == "explain":
        return say_changes(Journey(s.journey.legs[s.step:]))
    if c.intent == "summary":
        left = Journey(s.journey.legs[s.step:])
        return f"To {s.dest.name}: {headline(left)}. These are estimates, not live times."
    if c.intent == "compare":
        lines, seen = [], set()
        for pref in ("fastest", "cheapest", "fewest changes", "least walking"):
            j = rank(s.options, pref)[0]
            key = tuple((l.line_name, l.end) for l in j.legs)
            if key not in seen:
                seen.add(key)
                used = join([r.line_name for r in j.rides]) if j.rides else "walking"
                lines.append(f"{pref.capitalize()}: {used}, {headline(j)}.")
        for m, j in s.modes.items():
            if j and only(j, m):
                lines.append(f"By {mode_name(j, m)} only: {join([r.line_name for r in j.rides])}, {headline(j)}.")
        return ("There is one sensible option. " if len(lines) == 1 else "") + " ".join(lines) + " Say which you prefer."
    if c.intent == "missed":
        r = s.next_ride()
        if not r:
            return "There are no more rides on this journey, so you haven't missed anything."
        if LINES[r.line].get("trips"):
            return (f"{vehicle(r).replace('the ', 'The ', 1)} runs only about {LINES[r.line]['trips']} times a day, so the next one may be a long wait. "
                    f"Check the departure times at {r.start}. To find another way, say {r.line_name} is not running.")
        return (f"No problem. {vehicle(r).replace('the ', 'The ', 1)} usually runs about every {LINES[r.line]['headway']} minutes, so wait at {r.start}. "
                f"I don't have live departures. If it isn't coming, say {r.line_name} is not running and I'll find another way.")
    if c.intent == "next":
        s.step = min(s.step + 1, len(s.journey.legs))
        if s.step >= len(s.journey.legs):
            return f"That was the last step. You should be at {s.dest.name}. I can read signs or help you find the entrance if you turn on the camera."
        t = say_leg(s.journey.legs[s.step])
        return t[0].upper() + t[1:] + "."
    if c.intent == "progress":
        p = await places.resolve(c.place)
        if not p:
            return f"I couldn't find {c.place} on the map. Try the name of a station or a landmark."
        for i, l in enumerate(s.journey.legs):          # on the planned route: move along it
            if p.stop_id and p.stop_id == l.start_id and l.kind != "visit":
                s.step = i
                t = say_leg(l)
                return f"Good, you're at {p.name}. Next, {t}."
        if p.stop_id and p.stop_id == s.dest.stop_id:
            s.step = len(s.journey.legs)
            return f"You've arrived at {p.name}. Turn on the camera if you'd like help finding the entrance."
        rebase(s)
        s.origin = p
        return describe(s, f"You're at {p.name}, so I've updated the route. It takes") if replan(s) else f"{NO_ROUTE} from {p.name}."
    return HELP


def rebase(s: Session):
    """Before replanning mid-journey, start from where the traveller has got to and drop visits already made."""
    if not s.journey or not s.step:
        return
    done = s.journey.legs[:s.step]
    known = [*s.via, s.dest]
    visited = sum(l.kind == "visit" for l in done)
    s.via, s.via_kinds = s.via[visited:], s.via_kinds[visited:]
    last = done[-1]
    if last.end_id:
        s.origin = Point(STOPS[last.end_id]["name"], STOPS[last.end_id]["lat"], STOPS[last.end_id]["lon"], last.end_id)
    else:
        s.origin = next((p for p in known if p.name == last.end), s.origin)


async def do_plan(c: Command, s: Session) -> str:
    if c.preference:
        s.preference = c.preference
    for slot, value in (("origin", c.origin), ("dest", c.destination)):
        if value:
            if closed := not_open(value):
                return closed
            p = await places.resolve(value)
            if not p:
                s.pending = "origin" if slot == "origin" else "destination"
                return f"I couldn't find {value} on the map. Could you say it another way, or name a nearby station?"
            if slot == "dest" and s.dest and s.journey and not c.origin:
                rebase(s)
            setattr(s, slot, p)
    if not s.dest:
        s.pending = "destination"
        return f"Starting from {s.origin.name}. Where would you like to go?"
    if not s.origin:
        s.pending = "origin"
        return f"I can take you to {s.dest.name}. Where are you starting from?"
    s.pending = ""
    if c.origin and c.destination:                      # a whole new trip
        s.via, s.via_kinds = [], []
    if not replan(s):
        return f"{NO_ROUTE}, from {s.origin.name} to {s.dest.name}. It covers Dubai Metro, Etihad Rail and the main buses between the emirates."
    if s.waiting_stop:
        kind, s.waiting_stop = s.waiting_stop, ""
        return await do_add_stop(Command("add_stop", place=kind), s)
    lead = way(s, f" to {s.dest.name}")
    if c.origin and s.origin.stop_id == "jubail" and "jubail" not in c.origin:
        lead = f"I'll start you at {s.origin.name} in Sharjah. " + lead
    return describe(s, lead)


async def do_add_stop(c: Command, s: Session) -> str:
    kind = places.kind_of(c.place)
    if not (s.journey and s.dest):
        s.waiting_stop = c.place
        s.pending = "origin" if s.dest else "destination"
        return f"I'll add that stop. {'Where are you starting from?' if s.dest else 'Where are you travelling to?'}"
    rebase(s)
    before = s.journey.minutes - sum(l.minutes + l.wait for l in s.journey.legs[:s.step])
    if kind:
        found = places.near(kind, anchors(s))[:5]
        if not found:
            return f"I couldn't find a {kind} close to this route. Name one, or a place near it, and I'll go that way."
    else:
        p = await places.resolve(c.place)
        if not p:
            return f"I couldn't find {c.place} on the map. Your journey is unchanged."
        found = [p]
    if kind and kind in s.via_kinds:
        i = s.via_kinds.index(kind)
        s.via.pop(i), s.via_kinds.pop(i)
    p = fit(s, found, kind or "")
    if not p:
        return "I couldn't fit that stop into the journey, so it is unchanged."
    j = s.journey
    extra = j.minutes - before
    what = f"a {kind}: {p.name}" if kind and not p.name.startswith("an unnamed") else p.name
    text = f"OK, I've added {what}. " + (f"It adds about {duration(extra)}. " if extra > 0 else "")
    text += describe(s, "The journey is now")
    return text + (" I can't confirm it is open, so check before you go." if kind in ("pharmacy", "supermarket", "cafe") else "")
