"""Turns spoken place names into points, and finds pharmacies and the like near a journey."""
import asyncio
import difflib
import json
import os
import re
import time

import httpx

from .planner import DATA, STOPS, Point, metres, stop_point

POIS = json.loads((DATA / "pois.json").read_text(encoding="utf-8")) if (DATA / "pois.json").exists() else []
KINDS = {
    "pharmacy": r"pharmac(?:y|ies)|chemist|drug ?store|medicine",
    "atm": r"\batm\b|cash machine|withdraw cash",
    "toilet": r"toilet|restroom|bathroom|washroom",
    "supermarket": r"supermarket|grocer(?:y|ies)|baqala",
    "cafe": r"\bcaf[eé]\b|coffee",
}
NAMES = {n.lower(): sid for sid, s in STOPS.items() for n in [s["name"], *s["aliases"]]}
_cache: dict[str, Point | None] = {}
_lock = asyncio.Lock()
_last = 0.0


def clean(text: str) -> str:
    t = re.sub(r"[^\w\s&']", " ", text.lower())
    t = re.sub(r"^\s*(?:the|my|a|an|near|at|in)\s+", "", t.strip())
    t = re.sub(r"\s+(?:please|now|today|tonight|instead|metro station|bus station|station|metro)\s*$", "", t)
    return re.sub(r"\s+", " ", t).strip()


def match_stop(text: str) -> Point | None:
    raw = re.sub(r"\s+", " ", text.lower().strip(" .?!,"))
    for t in (raw, clean(raw)):
        if t in NAMES:
            return stop_point(NAMES[t])
    # Speech recognition misspells local names, so allow a near miss on longer names only.
    t = clean(raw)
    near = difflib.get_close_matches(t, [n for n in NAMES if len(n) > 4], 1, 0.84) if len(t) > 4 else []
    return stop_point(NAMES[near[0]]) if near else None


def kind_of(text: str) -> str | None:
    return next((k for k, rx in KINDS.items() if re.search(rx, text.lower())), None)


async def resolve(text: str) -> Point | None:
    """A known stop, or an address looked up live on OpenStreetMap."""
    return match_stop(text) or await geocode(clean(text))


async def geocode(q: str) -> Point | None:
    global _last
    if not q or os.getenv("RIHLA_OFFLINE") == "1":
        return None
    if q in _cache:
        return _cache[q]
    async with _lock:                       # the public service allows one request a second
        await asyncio.sleep(max(0, 1.1 - (time.monotonic() - _last)))
        _last = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=5, headers={"User-Agent": "rihla-demo/1.0"}) as c:
                r = await c.get("https://nominatim.openstreetmap.org/search", params={
                    "q": q, "format": "json", "limit": 1, "countrycodes": "ae",
                    "viewbox": "54.2,25.5,55.7,24.3", "bounded": 1, "accept-language": "en"})
                r.raise_for_status()
                hits = r.json()
        except (httpx.HTTPError, ValueError):
            return None                     # not cached: the next try may work
    p = Point(hits[0]["display_name"].split(",")[0], float(hits[0]["lat"]), float(hits[0]["lon"])) if hits else None
    if len(_cache) > 500:
        _cache.clear()
    _cache[q] = p
    return p


def near(kind: str, points: list[Point], limit=900) -> list[Point]:
    """Places of one kind near any of the points, closest first."""
    best = {}
    for poi in POIS:
        if poi["kind"] == kind:
            d = min(metres(p.at, (poi["lat"], poi["lon"])) for p in points)
            if d <= limit:
                best[(poi["lat"], poi["lon"])] = (d, poi["name"].startswith("an unnamed"), poi)
    ranked = sorted(best.values(), key=lambda x: (x[0] + 60 * x[1]))
    return [Point(p["name"], p["lat"], p["lon"]) for _, _, p in ranked]
