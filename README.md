# Rihla (رحلة)

A voice guide for getting around by public transport. *Rihla* is Arabic for "journey", and the name of Ibn Battuta's travel book.

**Try it live: [rihla-3eph.onrender.com](https://rihla-3eph.onrender.com)** (the first visit can take about a minute while the free server wakes up)

It plans a journey, keeps up when plans change, and uses the camera to describe what is nearby and read signs. The two halves share one memory: when you read a bus sign, Rihla checks it against the journey you are on.

> **You:** Find me the cheapest way to reach Dubai Mall from Sharjah, and explain where I need to change buses.
> **You:** Actually, I need to stop at a pharmacy first.
> **You:** The E306 is not running.
> **You:** Is this my bus? *(camera)*
> **Rihla:** It reads: E303. You need E306, so this is probably not your bus.

## Run it

```powershell
.\start.ps1
```

No key is needed. Open http://localhost:8050 in Chrome or Edge for the microphone. The first vision question downloads the on-device models, so it takes longer.

To add Gemini, copy `.env.example` to `.env` and set `GOOGLE_API_KEY`. Rihla then understands freer phrasing and recognises doors, stairs and crossings. Pictures you ask about are sent to Google in that mode.

## Host it

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/minhajmanzur/rihla)

`render.yaml` sets up one free web service from the Dockerfile. No key is needed. The free plan sleeps when idle, so the first visit can take about a minute.

## What you can say

| | Examples |
|---|---|
| Plan | "Cheapest way from Sharjah to Dubai Mall", "make it the least walking" |
| Interrupt | "I need a pharmacy first", "skip the pharmacy", "take me to Dubai Frame instead" |
| Disruption | "The Red Line is closed", "E306 is running again", "I missed my bus" |
| Progress | "What's next?", "I'm at Union" |
| Look | "What is in front of me?", "Read the sign", "Where is the entrance?" |
| Remember | "Remember this as the north gate", "Where was the north gate?" |

Press Speak, or the space bar, to talk over Rihla. Escape stops it speaking.

## How it works

```
speech -> command (rules, then Gemini if needed) -> planner or camera -> reply -> speech
```

- **Planner** (`app/planner.py`): a round-based search that keeps every journey not beaten on time, fare, walking and changes. City rides share one zone fare if each gap is 30 minutes or less, so a long stop can cost a second fare.
- **Conversation** (`app/dialogue.py`): a language model may only choose a command. Fares, times and transfers always come from the planner.
- **Stops on the way**: each nearby pharmacy is tried at each point in the trip, and the best whole journey wins. It is chosen again if the route changes.
- **Vision** (`static/app.js`): COCO-SSD finds objects and Tesseract reads text, both in the browser.
- **Spoken guidance** (`app/vision.py`): one place writes all wording. Confidence becomes "I can see", "there is probably" or "there may be". Questions about safety always start with "I can't tell you whether it is safe", and tests check this.
- **Map** (`static/map.js`): a hand-drawn schematic. Your route is drawn across it, and tapping a station sets the destination.
- **Landmarks**: signs and fixed objects are remembered with a compass bearing if the phone provides one, so Rihla can say which way they are after you turn.

## Limits

- **Not a safety device.** It misses things. Do not use it to decide whether to move or cross.
- **The network is a hand-made sample**: Dubai Metro main stations and 9 bus routes. Stop positions, running times, fares and zones are estimates and may be out of date. RTA's official feed needs approval, and there are no live departures.
- Without Gemini, vision cannot recognise doors, stairs or painted crossings, and reads English only.
- Speech recognition uses the browser's own service, which may send audio to the browser's maker.
- Journeys and landmarks are kept in server memory for up to six hours and lost on restart. Pictures are never stored by Rihla.
- Unknown place names are looked up on OpenStreetMap. Set `RIHLA_OFFLINE=1` to stop this.

## Develop

```powershell
.\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest
```

`scripts/build_network.py` writes the network. `scripts/refresh_osm.py` refreshes pharmacies, ATMs, toilets, supermarkets and cafes.

Place data © OpenStreetMap contributors, ODbL.
