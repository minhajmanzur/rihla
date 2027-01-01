# Rihla (رحلة)

A voice guide for getting around by public transport. *Rihla* is Arabic for "journey", and the name of Ibn Battuta's travel book.

**Try it live: [rihla-3eph.onrender.com](https://rihla-3eph.onrender.com)** (the first visit can take about a minute while the free server wakes up)

It covers the full Dubai Metro, 21 Dubai city bus routes, the RTA buses to Sharjah, Ajman, Abu Dhabi, Al Ain and Fujairah, the RAKTA buses to Ras Al Khaimah, and the open Etihad Rail stations.

It plans a journey, keeps up when plans change, and uses the camera to read signs and describe what is nearby. The two halves share one memory: when you read a bus sign, Rihla checks it against the journey you are on.

## The five-step demo

Each line works in this order, by voice or by typing:

1. **You:** Find me the cheapest way to reach Dubai Mall from Sharjah.
   **Rihla:** Plans the cheapest route and shows it on the map. It starts with the E306, takes about 1 h 35 min, and costs 15 dirhams.
2. Show or choose a photo of a sign that reads **E303 Union**, then ask **"Is this my bus?"**
   **Rihla:** "It reads E303. You need E306, so this is probably not your bus."
3. **You:** The E306 is not running.
   **Rihla:** Finds a new route that starts with the E303.
4. Ask **"Is this my bus?"** again with the same E303 sign.
   **Rihla:** "That matches your E303. Check with the driver before you board."
5. **You:** I need to stop at a pharmacy first.
   **Rihla:** Replans the whole journey around a real nearby pharmacy from OpenStreetMap, and says how many minutes it adds.

## Run it

```powershell
.\start.ps1
```

No key is needed. Open http://localhost:8050 in Chrome or Edge for the microphone and spoken replies. Typing always does everything speaking does. The first vision question downloads the on-device models from a public CDN, so it takes longer and needs a connection once.

To add Gemini, copy `.env.example` to `.env` and set `GOOGLE_API_KEY`. Rihla then understands freer phrasing and can describe a scene in more detail. Photos are still read on your device first. Rihla asks before it sends a copy of one photo to Google Gemini; if you choose Cancel, the photo stays on your device. The server also refuses to send an image unless the request says you agreed.

## Host it

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/minhajmanzur/rihla)

`render.yaml` sets up one free web service from the Dockerfile. No key is needed. The free plan sleeps when idle, so the first visit can take about a minute.

## What you can say

| | Examples |
|---|---|
| Plan | "Cheapest way from Sharjah to Dubai Mall", "make it the least walking", "fewest changes" |
| Between emirates | "From RAK to Abu Dhabi", "Cheapest way from Ajman to Dubai Mall", "From Dubai train station to Abu Dhabi train station" |
| Options | "What are my other options", "show me the fastest route", "where do I change?" |
| Interrupt | "I need a pharmacy first", "skip the pharmacy", "take me to Dubai Frame instead" |
| Metro or bus | "Show me the bus journey", "from Union to Dubai Mall by metro", "bus only" |
| Arrive on time | "I must be at Union by 9 from DMCC", "I must be there by 9" |
| Disruption | "The Red Line is closed", "E306 is running again", "I missed my bus" |
| Progress | "What's next?", "repeat", "I'm at Union" |
| Look | "What is in front of me?", "Read the sign", "Is this my bus?", "Find the bus", "Where is the entrance?" |
| Remember | "Remember this as the north gate", "Where was the north gate?" |

Each emirate has its own tinted area and a number-plate style badge with its real outline; press a badge to zoom to that emirate. The symbols and lettering are Rihla's own, not the emirates' official logos. Outlines come from [Natural Earth](https://www.naturalearthdata.com/) (public domain). Umm Al Quwain is shown but has no stations yet.

You can also press any station on the map, or open **Choose stations from a list** and pick From and To.

Press Speak, or the space bar, to talk over Rihla. Escape stops it speaking.

For each plan, Rihla offers four ways to travel: fastest, cheapest, fewest changes and least walking. Each shows the time, the fare in AED, the number of changes and step-by-step directions.

## Travel helpers

- **Point and Translate, then Go:** open the camera, point it at a hotel card, ticket or address in English or Arabic, and press **Take me there**. The picture is read on your device. Only the words you choose are sent to find an address.
- **Leave By:** works back from your arrival time, adds spare time and says when to leave. The reminder needs the page to stay open, so you can also add it to your calendar.
- **Plan B Ready:** a backup route is worked out in the page for each trip. Say "I missed my bus" and it switches at once, even without a connection.
- **Wrong Way Guard:** uses your location to warn you if you travel the wrong way or are about to miss your stop. Keep the page open with the screen on. Your location is not sent.

The rules for these are shared with the phone app. `node scripts/build_shared.mjs ../mobile` copies them to `static/shared`.

## Safety and honesty

- Rihla never tells you it is safe to cross, walk or board. Any question about safety starts with **"I can't tell you whether it is safe."**, then says what is visible and what it cannot judge.
- Replies use plain uncertainty words: "I can see", "there is probably", "there may be".
- If a sign is unreadable, blurry or cut off, Rihla says it cannot read it and asks for another photo. It does not guess.
- Routes, times and fares come only from the planner. A language model may choose what a command means, but it never invents a route, time or fare.
- All network data is a **sample**. Times, fares and zones are estimates, not live departures. Check the RTA S'hail app before you travel.
- Place data © OpenStreetMap contributors, ODbL. The map and the home screen show this credit.

## Accessibility

Rihla targets WCAG 2.2 AA.

- Everything works by keyboard and by screen reader. There are skip links to the message box and the journey.
- Replies are announced through a live region (`role="log"`, `aria-live="polite"`).
- The map has a text description of the route, and every station is a button with a name. The map is one Tab stop, and the arrow keys move between stations. A press picks the closest station; if two are equally close, the map zooms in instead of guessing. The same stations, plus four bus stations beside the metro, are in a plain From and To list.
- Every control has a touch target of at least 48 px. Focus outlines are clear.
- Colours meet at least 4.5:1 contrast. Information is never shown by colour alone: lines have text names, and the current step has a "Now" tag.
- Text reflows at 200% zoom and at 320 px width without sideways scrolling.
- Animation reduces or stops when the system asks for reduced motion.
- Clear messages appear when the microphone or camera is blocked, and when speech input or spoken replies are not supported. Typing still works.

## How it works

```
speech or typing -> command (rules, then Gemini if needed) -> planner or vision -> reply -> speech
```

- **Planner** (`app/planner.py`): a round-based search that keeps every journey not beaten on time, fare, walking and changes. City rides share one zone fare if each gap is 30 minutes or less, so a long stop can cost a second fare.
- **Conversation** (`app/dialogue.py`): a language model may only choose a command. Fares, times and transfers always come from the planner.
- **Stops on the way**: each nearby pharmacy is tried at each point in the trip, and the best whole journey wins. It is chosen again if the route changes.
- **Vision in the browser** (`static/app.js`): TensorFlow.js COCO-SSD finds objects and Tesseract.js reads text on the device. To read signs it also tries light-on-dark and dark-on-light contrast.
- **Wording** (`app/vision.py`): one place writes all spoken replies. Confidence becomes "I can see", "there is probably" or "there may be". Sign checks compare the bus code on the sign with the lines in your current journey.
- **Map** (`static/map.js`): a hand-drawn schematic of the coast, creek and skyline. Your route is drawn across it, and pressing a station sets your destination or start. Drag, scroll, pinch or use the buttons to zoom.
- **Landmarks**: signs and fixed objects are remembered with a compass bearing if the phone provides one, so Rihla can say which way they are after you turn.

## Limits

- **Not a safety device.** Rihla can be wrong or miss things. Never rely on it to decide whether it is safe to move, cross or board.
- **The network is a hand-made sample**: every Dubai Metro station, the main intercity buses, 21 of Dubai's many city bus routes and six Etihad Rail stations. City bus times come from one timetabled departure per route, read on 26 December 2026; the same time is assumed in both directions, and only stops at stations in the network are included. It does not include other city buses, the Dubai Tram or Umm Al Quwain. Intercity fares and trip counts were read from published timetables in November and December 2026. Zones, waits, some running times and the MR1 fare are estimates (marked in `scripts/build_network.py`), and anything may be out of date.
- **Few departures**: some services run only a few times a day, and Etihad Rail must be booked. Rihla warns about this, but its journey times do not include a long wait for the next departure. RTA's official feed needs approval, and there are no live departures.
- Without Gemini, vision cannot recognise doors, stairs or painted crossings in words, and reads English only.
- The on-device vision models load from a CDN, so the first photo question needs a connection.
- Speech recognition and spoken replies use the browser's Web Speech API. Recognition may send audio to the browser's maker. Some browsers do not support either, and Rihla then says so and keeps typing available.
- Journeys and landmarks are kept in server memory for up to six hours and are lost on restart. Rihla does not store photos. A photo goes to Gemini only when Gemini is configured, you choose OK for that photo, and the request includes your consent.
- Unknown place names are looked up on OpenStreetMap. Set `RIHLA_OFFLINE=1` to stop this.

## Tests

```powershell
.\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
```

The 135 automated tests cover the planner and the four preferences, metro and bus journeys side by side, every station being selectable and reachable, intercity fares, stations that are not open yet, command understanding, the five-step demo in order, rerouting when a line stops, exact sign matching (match, mismatch, unknown code, OCR slips), unreadable and low-confidence signs, safety wording, object finding, landmarks, the HTTP API, input validation, and the rule that a photo is never sent to a cloud reader without explicit consent.

## Develop

`scripts/build_network.py` writes the network. `scripts/refresh_osm.py` (optionally followed by stop ids) refreshes pharmacies, ATMs, toilets, supermarkets and cafes.

Key files: `app/main.py` (HTTP API), `app/dialogue.py` (commands and replies), `app/planner.py` (routes, times, fares), `app/vision.py` (wording for what the camera sees), `app/llm.py` (optional Gemini layer), `static/` (page, styles, app and map).

Place data © OpenStreetMap contributors, ODbL.
