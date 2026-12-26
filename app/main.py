import asyncio
import time
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from . import dialogue, llm, vision
from .planner import NET, STOPS, only, rank

STATIC = Path(__file__).resolve().parent.parent / "static"
app = FastAPI(title="Rihla")
sessions: dict[str, dialogue.Session] = {}
locks: dict[str, asyncio.Lock] = {}
SESSION_HOURS, MAX_SESSIONS = 6, 500


def session(sid: str) -> dialogue.Session:
    now = time.time()
    old = [k for k, v in sessions.items() if now - v.seen > SESSION_HOURS * 3600]
    if len(sessions) >= MAX_SESSIONS and sid not in sessions:
        old.append(min(sessions, key=lambda k: sessions[k].seen))
    for k in old:
        sessions.pop(k, None)
        locks.pop(k, None)
    s = sessions.setdefault(sid, dialogue.Session())
    s.seen = now
    return s


Sid = Field(min_length=16, max_length=64, pattern=r"^[\w-]+$")


class Say(BaseModel):
    session: str = Sid
    text: str = Field("", max_length=400)
    origin_id: str = Field("", max_length=30)          # set when a station is picked instead of spoken
    destination_id: str = Field("", max_length=30)

    @model_validator(mode="after")
    def something_asked(self):
        if not (self.text.strip() or self.origin_id or self.destination_id):
            raise ValueError("Say something, or pick a station")
        if any(i and i not in STOPS for i in (self.origin_id, self.destination_id)):
            raise ValueError("Unknown station")
        return self


class Found(BaseModel):
    label: str = Field("", max_length=60)
    text: str = Field("", max_length=300)
    confidence: float = Field(ge=0, le=1)
    box: list[float] = Field(min_length=4, max_length=4)

    @field_validator("box")
    @classmethod
    def clamp(cls, v):
        return [min(1.0, max(0.0, x)) for x in v]


class Look(BaseModel):
    session: str = Sid
    question: str = Field("", max_length=400)
    remember: str = Field("", max_length=60)
    objects: list[Found] = Field([], max_length=60)
    signs: list[Found] = Field([], max_length=40)
    heading: float | None = Field(None, ge=0, le=360)
    image: str = Field("", max_length=3_000_000)
    consent: bool = False          # the traveller agreed to send this photo to the optional cloud reader


def leg(l):
    return {k: getattr(l, k) for k in ("kind", "start", "end", "minutes", "line_name", "mode", "towards", "wait", "metres", "line", "start_id", "end_id", "note")}


def option(p, j) -> dict:
    return {"preference": p, "minutes": j.minutes, "fare": j.fare, "changes": j.changes, "walking": j.walking,
            "lines": [r.line_name for r in j.rides], "kinds": [r.mode for r in j.rides], "steps": dialogue.sentence_steps(j.legs)}


def state(s: dialogue.Session) -> dict:
    alts = []
    if s.journey:
        for p in ("fastest", "cheapest", "fewest changes", "least walking"):
            j = rank(s.options, p)[0]
            alts.append(option(p, j))
    return {
        "origin": s.origin and s.origin.name, "destination": s.dest and s.dest.name, "preference": s.preference,
        "blocked": sorted(s.blocked), "step": s.step, "options": alts,
        # A metro and a bus journey for the same trip. "only" is false when it needs a ride on the other kind.
        "modes": [{**(option(m, j) if j else {"preference": m}), "found": bool(j), "only": bool(j) and only(j, m)}
                  for m, j in s.modes.items()] if s.journey else [],
        "journey": s.journey and {"legs": [leg(l) for l in s.journey.legs], "minutes": s.journey.minutes, "fare": s.journey.fare,
                                  "changes": s.journey.changes, "walking": s.journey.walking,
                                  "steps": dialogue.sentence_steps(s.journey.legs)},
        "landmarks": [{k: m[k] for k in ("name", "side", "place", "time", "bearing")} for m in s.landmarks],
    }


@app.get("/api/config")
def config():
    return {"gemini": llm.enabled(), "notice": NET["notice"],
            "stations": [{"id": k, **{f: v[f] for f in ("name", "area", "kind")}} for k, v in STOPS.items()]}


@app.post("/api/say")
async def say(body: Say):
    s = session(body.session)
    async with locks.setdefault(body.session, asyncio.Lock()):
        if body.origin_id or body.destination_id:
            out = await dialogue.pick(s, body.origin_id, body.destination_id)
        else:
            out = await dialogue.handle(body.text, s)
        return {**out, "state": state(s)}


@app.post("/api/look")
async def look(body: Look):
    s = session(body.session)
    async with locks.setdefault(body.session, asyncio.Lock()):
        objects, signs, source = [o.model_dump() for o in body.objects], [g.model_dump() for g in body.signs], "device"
        if body.image and body.consent and llm.enabled() and not body.remember:
            scene = await llm.see(body.image)
            if scene:
                source = "gemini"
                ok = lambda x: len(x.box) == 4
                objects = [Found(label=o.label.lower()[:60], confidence=min(1, max(0, o.confidence)), box=o.box).model_dump() for o in scene.objects if ok(o) and o.label]
                signs = [Found(text=g.text[:300], confidence=min(1, max(0, g.confidence)), box=g.box).model_dump() for g in scene.signs if ok(g)]
        reply = vision.look(s, body.question, objects, signs, body.heading, body.remember, source)
        s.last_reply = reply
        return {"reply": reply, "source": source, "objects": objects, "signs": vision.tidy(signs), "state": state(s)}


@app.middleware("http")
async def always_current(request, call_next):
    """Browsers keep their copy but check it is still current, so an update shows on the next visit."""
    response = await call_next(request)
    response.headers.setdefault("Cache-Control", "no-cache")
    return response


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
