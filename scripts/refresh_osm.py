"""Refreshes data/pois.json from OpenStreetMap data (ODbL). Run after build_network.py.

Add stop ids to fetch only those and keep the rest: refresh_osm.py ajman rak
Takes about five seconds a stop: Nominatim allows one request a second, so its requests are paced.
"""
import json
import sys
import time
from pathlib import Path

import httpx

DATA = Path(__file__).resolve().parent.parent / "data"
net = json.loads((DATA / "network.json").read_text(encoding="utf-8"))
# Places where people board, change or arrive. Stops outside this list use whatever is near these.
AROUND = ["jubail", "union", "ghubaiba", "dcc", "abuhail", "stadium", "etisalat", "burjuman", "dubaimall", "moe",
          "ajman", "rak", "nakheelrak", "alain", "abudhabi", "fujairah", "nationalpaints", "ibnbattuta"]
ONLY = sys.argv[1:]
KINDS = {"pharmacy": "pharmacy", "atm": "atm", "toilet": "toilets", "supermarket": "supermarket", "cafe": "cafe"}
AGENT = {"User-Agent": "rihla-demo/1.0"}


def places():
    out, failed = {}, 0
    with httpx.Client(timeout=8, headers=AGENT) as c:
        for sid in ONLY or AROUND:
            s = net["stops"][sid]
            la, lo = s["lat"], s["lon"]
            for kind, word in KINDS.items():
                start = time.monotonic()
                try:
                    r = c.get("https://nominatim.openstreetmap.org/search", params={
                        "q": f"[{word}]", "format": "jsonv2", "limit": 8, "bounded": 1, "accept-language": "en",
                        "viewbox": f"{lo - .008},{la + .008},{lo + .008},{la - .008}"})
                    r.raise_for_status()
                    for h in r.json():
                        if h.get("type") == word:
                            out[(h["lat"], h["lon"], kind)] = dict(kind=kind, name=h.get("name") or f"an unnamed {kind}",
                                                                   lat=round(float(h["lat"]), 6), lon=round(float(h["lon"]), 6))
                except (httpx.HTTPError, ValueError) as e:
                    failed += 1
                    print("places", sid, kind, type(e).__name__)
                    if failed > 5:
                        return []
                time.sleep(max(0, 1.05 - (time.monotonic() - start)))
    return list(out.values())


pois = places()
if not pois:
    raise SystemExit("OpenStreetMap is not answering. The existing data is unchanged.")
if ONLY:
    old = json.loads((DATA / "pois.json").read_text(encoding="utf-8"))
    pois = old + [p for p in pois if p not in old]
(DATA / "pois.json").write_text(json.dumps(pois, indent=0, ensure_ascii=False), encoding="utf-8")
print(len(pois), "places saved")
