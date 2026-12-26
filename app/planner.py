"""Journey search over the transit network.

A round-based search (one round per vehicle boarded) that keeps every journey no other journey beats
on time, fare, walking and changes. The user's preference then picks from that set, so "cheapest" and
"fastest" are answers from the same search rather than two different ones.
"""
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
NET = json.loads((DATA / "network.json").read_text(encoding="utf-8"))
STOPS, LINES = NET["stops"], {l["id"]: l for l in NET["lines"]}
FARES = NET["fares"]
MAX_RIDES = 4                # normally; two more are tried only if that finds nothing
WALK_M_PER_MIN = 70          # an unhurried pace
DETOUR = 1.3                 # streets are longer than straight lines
MAX_WALK_M = 1500


def metres(a, b) -> float:
    x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371000 * math.hypot(x, math.radians(b[0] - a[0]))


def walk_minutes(m: float) -> int:
    return max(1, math.ceil(m * DETOUR / WALK_M_PER_MIN))


@dataclass
class Point:
    """A place on the map. stop_id is set when it is a stop in the network."""
    name: str
    lat: float
    lon: float
    stop_id: str | None = None

    @property
    def at(self):
        return (self.lat, self.lon)


def stop_point(sid: str) -> Point:
    s = STOPS[sid]
    return Point(s["name"], s["lat"], s["lon"], sid)


@dataclass
class Leg:
    kind: str                # ride | walk | visit
    start: str
    end: str
    minutes: int
    line: str = ""
    line_name: str = ""
    mode: str = ""
    towards: str = ""
    wait: int = 0
    metres: int = 0
    zones: frozenset = frozenset()
    flat_fare: float | None = None
    start_id: str | None = None
    end_id: str | None = None
    note: str = ""


@dataclass
class Journey:
    legs: list[Leg] = field(default_factory=list)

    @property
    def rides(self):
        return [l for l in self.legs if l.kind == "ride"]

    @property
    def minutes(self):
        return sum(l.minutes + l.wait for l in self.legs)

    @property
    def walking(self):
        return sum(l.minutes for l in self.legs if l.kind == "walk")

    @property
    def changes(self):
        return max(0, len(self.rides) - 1)

    @property
    def fare(self) -> float:
        """Intercity buses have a flat fare. City rides share one zone fare while each gap is short enough."""
        total, zones, gap = 0.0, set(), 0
        for l in self.legs:
            if l.kind != "ride":
                gap += l.minutes
                continue
            if l.flat_fare is not None:
                total += l.flat_fare + zone_fare(zones)
                zones = set()
            elif zones and gap + l.wait > FARES["transfer_window_min"]:
                total += zone_fare(zones)
                zones = set(l.zones)
            else:
                zones |= l.zones
            gap = 0
        return total + zone_fare(zones)


def zone_fare(zones) -> float:
    return FARES["zones"][str(min(3, len(zones)))] if zones else 0.0


def line_note(line: dict) -> str:
    """What to check before relying on this service."""
    if line.get("note"):
        return line["note"]
    if line.get("trips"):
        return f"The {line['name']} bus runs only about {line['trips']} times a day, so check the departure times."
    return ""


def ride_leg(line: dict, i: int, j: int) -> Leg:
    seq = line["stops"]
    a, b = seq[i], seq[j]
    span = seq[min(i, j):max(i, j) + 1]
    fare = line["flat_fare"]
    if isinstance(fare, list):                  # some operators charge a different fare each way
        fare = fare[0 if j > i else 1]
    if line.get("times"):
        minutes = max(2, abs(line["times"][j] - line["times"][i]))
    elif line.get("pairs"):
        minutes, fare = line["pairs"][f"{span[0]}|{span[-1]}"]
    elif line["minutes"]:
        minutes = line["minutes"]
    else:
        km = sum(metres(stop_point(p).at, stop_point(q).at) for p, q in zip(span, span[1:])) / 1000 * 1.1
        minutes = max(2, round(km / line["kmh"] * 60))
    return Leg("ride", STOPS[a]["name"], STOPS[b]["name"], minutes, line["id"], line["name"], line["mode"],
               STOPS[seq[-1] if j > i else seq[0]]["name"], line.get("wait") or math.ceil(line["headway"] / 2), 0,
               frozenset(STOPS[s]["zone"] for s in span), fare, a, b, line_note(line))


def walk_leg(a: Point, b: Point) -> Leg:
    m = metres(a.at, b.at)
    return Leg("walk", a.name, b.name, walk_minutes(m), metres=round(m * DETOUR / 10) * 10,
               start_id=a.stop_id, end_id=b.stop_id)


def _score(j: Journey):
    return (j.minutes, j.fare, j.walking, len(j.rides))


def _beats(a, b):
    return all(x <= y for x, y in zip(a, b)) and a != b


def _keep(pool: list, j: Journey) -> bool:
    """Adds j unless it is dominated. Zones still being paid for matter, so they are compared too."""
    s, z = _score(j), _open_zones(j)
    for k, ks, kz in pool:
        if kz <= z and (_beats(ks, s) or ks == s):
            return False
    pool[:] = [p for p in pool if not (z <= p[2] and _beats(s, p[1]))]
    pool.append((j, s, z))
    return True


def _open_zones(j: Journey) -> frozenset:
    z = frozenset()
    for r in j.rides:
        z = frozenset() if r.flat_fare is not None else z | r.zones
    return z


def walkable(*ids) -> bool:
    """False if a stop's position is only known to the nearest town."""
    return not any(STOPS[i].get("approx") for i in ids if i)


def _nearby(p: Point, limit=MAX_WALK_M):
    if p.stop_id:
        yield p.stop_id, None
    for sid in STOPS:
        if sid != p.stop_id and walkable(p.stop_id, sid):
            q = stop_point(sid)
            if metres(p.at, q.at) * DETOUR <= limit:
                yield sid, walk_leg(p, q)


def search(origin: Point, dest: Point, blocked: frozenset = frozenset(), modes=None) -> list[Journey]:
    """Every sensible journey, undominated on (minutes, fare, walking, rides). modes limits the vehicles used."""
    lines = [l for l in LINES.values() if l["name"] not in blocked and (not modes or l["mode"] in modes)]
    direct = metres(origin.at, dest.at) * DETOUR if walkable(origin.stop_id, dest.stop_id) else math.inf
    results: list = []
    if direct <= MAX_WALK_M:
        _keep(results, Journey([walk_leg(origin, dest)] if direct > 30 else []))
    goal = {sid: leg for sid, leg in _nearby_to(dest)}
    best: dict[str, list] = {}
    frontier = []
    for sid, leg in _nearby(origin):
        frontier.append((sid, Journey([leg] if leg else [])))
    for n in range(MAX_RIDES + 2):
        if n >= MAX_RIDES and results:
            break
        reached = []
        for sid, j in frontier:
            used = {r.line for r in j.rides}     # by route, so the two Red Line branches can connect
            for line in lines:
                if line["id"] in used or sid not in line["stops"]:
                    continue
                i = line["stops"].index(sid)
                for k, other in enumerate(line["stops"]):
                    if k == i or (k < i and line.get("oneway")) or any(other in (l.start_id, l.end_id) for l in j.legs):
                        continue
                    nj = Journey(j.legs + [ride_leg(line, i, k)])
                    if other in goal:
                        end = goal[other]
                        _keep(results, Journey(nj.legs + ([end] if end else [])))
                    if _keep(best.setdefault(other, []), nj):
                        reached.append((other, nj))
        frontier = list(reached)
        for sid, j in reached:
            for other, leg in _nearby(stop_point(sid), 700):
                if leg and not any(other in (l.start_id, l.end_id) for l in j.legs):
                    frontier.append((other, Journey(j.legs + [leg])))
    return [r[0] for r in results]


def _nearby_to(dest: Point):
    if dest.stop_id:
        yield dest.stop_id, None
    for sid in STOPS:
        if sid != dest.stop_id and walkable(sid, dest.stop_id):
            q = stop_point(sid)
            if metres(q.at, dest.at) * DETOUR <= MAX_WALK_M:
                yield sid, walk_leg(q, dest)


ORDER = {
    "cheapest": lambda j: (j.fare, j.minutes, j.changes),
    "fastest": lambda j: (j.minutes, j.fare, j.changes),
    "fewest changes": lambda j: (j.changes, j.minutes, j.fare),
    "least walking": lambda j: (j.walking, j.minutes, j.fare),
    "by metro": lambda j: (_riding(j, {"bus"}), j.minutes, j.fare),
    "by bus": lambda j: (_riding(j, MODES["by metro"]), j.minutes, j.fare),
}
MODES = {"by metro": {"metro", "rail"}, "by bus": {"bus"}}


def _riding(j: Journey, modes) -> int:
    return sum(r.minutes for r in j.rides if r.mode in modes)


def only(j: Journey, preference: str) -> bool:
    """True if every ride is by metro (or train), or every ride is by bus."""
    return bool(j.rides) and all(r.mode in MODES[preference] for r in j.rides)


def rank(journeys: list[Journey], preference: str) -> list[Journey]:
    return sorted(journeys, key=ORDER[preference])


def plan(points: list[Point], preference="fastest", blocked=frozenset(), dwell=10) -> list[Journey]:
    """Plans through each point in turn. Points between the first and last are visits."""
    if preference in MODES:
        # One kind of vehicle if that works, otherwise as much of it as possible.
        pure = [j for j in _plan(points, "fastest", blocked, dwell, MODES[preference]) if j.rides]
        if pure:
            return pure
    return _plan(points, preference, blocked, dwell)


def _plan(points, preference, blocked, dwell, modes=None) -> list[Journey]:
    options = [Journey()]
    for n, (a, b) in enumerate(zip(points, points[1:])):
        found = rank(search(a, b, blocked, modes), preference)[:8]
        grown = []
        for o in options:
            for f in found:
                legs = list(o.legs)
                if n:
                    legs.append(Leg("visit", a.name, a.name, dwell, start_id=a.stop_id, end_id=a.stop_id))
                grown.append(Journey(legs + f.legs))
        options = rank(grown, preference)[:12]
    return options
