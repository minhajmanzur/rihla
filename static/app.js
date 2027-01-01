import { TransitMap } from "./map.js?v=9";
import { logo } from "./logos.js?v=9";
import { EMIRATES, plate } from "./emirates.js?v=9";
import { assist } from "./assist.js?v=9";
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const newId = () => [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");
const session = newId();
let config = { gemini: false }, muted = false, heading = null, source = null, busy = false, state = null, turn = 0;

// ---------- voice out ----------
const synth = window.speechSynthesis;
const TTS = !!synth && typeof window.SpeechSynthesisUtterance === "function";
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
if (!TTS) muted = true;

function speak(text) {
  if (muted || !TTS) return;
  synth.cancel();
  // Short sentences: some browsers cut off long utterances.
  for (const part of text.match(/[^.?!]+[.?!]*\s*/g) || [text]) {
    const u = new SpeechSynthesisUtterance(part);
    u.lang = "en-GB";
    synth.speak(u);
  }
}
const hush = () => { if (TTS) synth.cancel(); };
$("mute").onclick = () => {
  muted = !muted; hush();
  $("mute").setAttribute("aria-pressed", String(!muted));
  $("mute").textContent = muted ? "Voice off" : "Voice on";
};
if (!TTS) {
  $("mute").disabled = true;
  $("mute").textContent = "Voice off";
  $("mute").setAttribute("aria-pressed", "false");
  $("mute").setAttribute("aria-label", "Spoken replies are not supported in this browser");
}

// ---------- voice in ----------
function setNote(text) {
  const note = $("voice-note");
  note.textContent = text || "";
  note.hidden = !text;
}
const unsupported = [];
if (!SR) unsupported.push("Voice input is not supported in this browser. Type your message instead. Typing does everything speaking does.");
if (!TTS) unsupported.push("Spoken replies are not supported in this browser. Replies show as text.");
if (unsupported.length) setNote(unsupported.join(" "));
if (!SR) {
  $("mic").disabled = true;
  $("mic").setAttribute("aria-label", "Voice input is not supported in this browser");
}

let rec = null;
function micState(on) {
  $("mic").setAttribute("aria-pressed", String(on));
  $("mic").setAttribute("aria-label", on ? "Stop listening" : "Speak your message");
  $("text").placeholder = on ? "Listening…" : "Say it or type it";
}
function micMessage(error) {
  if (error === "not-allowed" || error === "service-not-allowed")
    return "The microphone is blocked. Allow microphone access in your browser's site settings, or type your message below.";
  if (error === "audio-capture") return "I couldn't find a microphone. Check that one is connected, or type your message below.";
  if (error === "network") return "Speech recognition isn't reachable from this browser. Type your message, or open Rihla in Chrome or Edge.";
  return "I didn't hear anything. Press Speak and try again, or type your message below.";
}
function listen() {
  hush();                                   // speaking over Rihla interrupts it
  if (rec) { try { rec.stop(); } catch { /* already stopping */ } return; }
  if (!SR) {
    const text = "Voice input is not supported in this browser. Type your message instead.";
    setNote(text); add("it", text, true); return;
  }
  rec = new SR();
  rec.lang = "en-GB"; rec.interimResults = true;
  let final = "", failed = "";
  rec.onresult = (e) => {
    const all = [...e.results].map((r) => r[0].transcript).join(" ");
    $("text").value = all;
    if (e.results[e.results.length - 1].isFinal) final = all;
  };
  rec.onerror = (e) => { failed = e.error; };
  rec.onend = () => {
    rec = null; micState(false);
    $("text").value = "";
    if (final) return ask(final);
    if (failed === "aborted") return;
    add("it", micMessage(failed), true);
  };
  try { rec.start(); micState(true); }
  catch {
    rec = null; micState(false);
    add("it", "I couldn't start listening. Check microphone access, or type your message below.", true);
  }
}
$("mic").onclick = listen;
addEventListener("keydown", (e) => {
  if (e.key === "Escape") hush();
  if (e.key === "Escape" && !$("look").hidden && e.target.closest?.("#look")) closeLook();
  if (e.code === "Space" && !e.repeat && !SR) return;
  if (e.code === "Space" && !e.repeat && (e.target === document.body || e.target === $("log"))) { e.preventDefault(); listen(); }
});

// ---------- conversation ----------
function add(who, text, aloud = false) {
  // The journey panel lists the steps, so on screen they are folded away. They are still spoken in full.
  const steps = who === "it" && text.match(/First, .*?(?= The fastest option| You could save| By [a-z ]+ only, it takes| Before you go:| I can't confirm|$)/s)?.[0];
  const p = el("div", { className: `msg ${who}` }, el("p", { textContent: steps ? text.replace(steps, "").replace(/\s+/g, " ").trim() : text }));
  if (steps) p.append(el("details", {}, el("summary", { textContent: "Read the steps" }), el("p", { textContent: steps })));
  $("hello").hidden = who === "me" || $("hello").hidden;
  $("log").append(p);
  requestAnimationFrame(() => { $("log").scrollTop = Math.max(0, p.offsetTop - (who === "it" ? 70 : 0)); });
  if (aloud) speak(text);
  return p;
}
async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ session, ...body }) });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}
async function ask(text, picked = {}, tries = []) {
  text = (text || "").trim();
  if (!text || busy) return;
  hush();
  // Leave By, Plan B and "take me there" are answered in the page. Everything else goes to the server.
  const words = picked.origin_id === undefined ? extras.hear(text) : text;
  if (words === null) return;
  const mine = ++turn;
  busy = true; add("me", text);
  const wait = add("it busy", "One moment…");
  try {
    const before = await extras.catchUp(post);
    let out = await post("/api/say", { text: words, ...picked });
    for (const t of tries) {
      if (!extras.NOT_FOUND.test(out.reply)) break;
      out = await post("/api/say", { text: t });
      if (!extras.NOT_FOUND.test(out.reply)) out.reply += " This is the closest match I found, so check that it is the right place.";
    }
    if (out.action) out = { ...out, ...(await look(out.action, wait)) };
    if (mine !== turn) return;             // the trip was cancelled while this was on its way
    wait.remove();
    if (out.state) { out = extras.settleState(before, out); render(out.state); }
    add("it", out.reply, true);
    extras.answered();
  } catch (e) {
    if (mine !== turn) return;
    wait.remove();
    console.warn("Rihla request failed:", e);
    add("it", "I couldn't reach the Rihla server. Check the connection and ask again.", true);
  } finally { if (mine === turn) busy = false; }
}
/** Clears the trip at once, also when the server is slow. The server is told before the next question. */
function cancelTrip() {
  const done = state?.journey && state.step >= state.journey.legs.length, planned = !!state?.journey;
  turn++; busy = false; hush();
  extras.cancelled(state);
  $("log").replaceChildren(); $("hello").hidden = false;
  $("from").value = $("to").value = "";
  render({ ...state, origin: null, destination: null, journey: null, step: 0, options: [], modes: [], blocked: [] });
  add("it", done ? "Trip finished. Where to next?" : planned ? "Trip cancelled. Where are you going?" : "Cleared. Where are you going?", true);
  if (matchMedia("(max-width: 900px)").matches) scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  $("hello").querySelector("h2").focus({ preventScroll: true });
}
$("drop").onclick = cancelTrip;
$("form").onsubmit = (e) => {
  e.preventDefault();
  if (busy) return;
  const t = $("text").value; $("text").value = ""; ask(t);
};
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-ask]");
  if (b) ask(b.dataset.ask);
});

// ---------- journey ----------
const dh = (x) => (x ? `AED ${Number.isInteger(x) ? x : x.toFixed(2)}` : "Free");
const time = (m) => (m >= 60 ? `${Math.floor(m / 60)} h ${m % 60 ? `${m % 60} min` : ""}`.trim() : `${m} min`);
const changes = (n) => (n ? `${n} change${n === 1 ? "" : "s"}` : "no changes");
const colour = (l) => (l.line_name === "Red Line" ? "var(--red)" : l.line_name === "Green Line" ? "var(--green)" : l.mode === "rail" ? "var(--rail)" : l.kind === "ride" ? "var(--bus)" : "var(--ink)");
// A line's logo, tinted red or green for the two metro lines, with its name beside it.
const badge = (kind, name = "") => { const n = logo(kind); if (name === "Green Line") n.classList.add("green"); return n; };
const named = (o) => o.lines.map((name, i) => el("span", { className: "ride" }, badge(o.kinds[i], name), name + (i < o.lines.length - 1 ? "," : "")));
$("kinds").append(...[["bus", "Bus"], ["metro", "Metro"], ["rail", "Etihad Rail"]].map(([k, name]) => el("li", {}, badge(k), name)));
const credit = () => el("p", { className: "credit" }, "Place data © ", el("a", { href: "https://www.openstreetmap.org/copyright", target: "_blank", rel: "noopener", textContent: "OpenStreetMap contributors" }), " (ODbL).");

function render(s) {
  state = s;
  const box = $("trip"), j = s.journey; box.replaceChildren();
  document.body.classList.toggle("going", !!j);
  $("map-summary").textContent = j
    ? `Map of your route from ${s.origin} to ${s.destination}. ${(j.steps || []).join(" ")}`
    : "Map of the sample network. No route is selected yet. Every station can be chosen here or from the station list. Use the arrow keys to move between stations.";
  map.show(j, s.step);
  if (j) {
    const atEnd = s.step >= j.legs.length, leaveTrip = (className) => el("button", { type: "button", className, textContent: atEnd ? "Finish trip" : "Cancel", ariaLabel: atEnd ? "Finish this trip" : "Cancel this trip", onclick: cancelTrip });
    box.append(el("div", { className: "trip-top" }, el("p", { className: "eyebrow", textContent: "Your trip" }), leaveTrip("drop")),
      el("h2", { className: "big", textContent: time(j.minutes) }),
      el("p", { className: "sum" }, `${s.origin} to ${s.destination}. `, el("b", { textContent: dh(j.fare) }), ` fare, ${changes(j.changes)}.`));
    // Metro and bus side by side. Each says so if it needs a ride on the other kind.
    const both = el("div", { className: "pick modes", role: "group" });
    both.setAttribute("aria-label", "Metro or bus");
    for (const o of s.modes) {
      const bus = o.preference === "by bus", name = bus ? "Bus" : !o.kinds?.includes("rail") ? "Metro" : o.kinds.includes("metro") ? "Metro and train" : "Train", current = o.found && o.preference === s.preference;
      const b = el("button", { type: "button", disabled: !o.found },
        el("span", { className: "opt-name" }, el("span", { className: "ride" }, ...(bus ? ["bus"] : ["metro", "rail"].filter((k) => (o.kinds || ["metro"]).includes(k))).map((k) => badge(k)), name + (o.found && o.only ? " only" : "")), current ? el("span", { className: "opt-now", textContent: "Current" }) : ""),
        el("span", { className: "opt-metric", textContent: o.found ? `${time(o.minutes)} · ${dh(o.fare)} · ${changes(o.changes)}` : `No ${bus ? "bus" : "metro"} journey found` }),
        el("span", { className: "opt-lines" }, ...(o.found ? named(o) : []), o.found && !o.only ? el("span", { className: "needs", textContent: bus ? "Needs a metro ride" : "Needs a bus ride" }) : ""));
      b.dataset.ask = `Show me the ${bus ? "bus" : "metro"} journey`;
      b.setAttribute("aria-pressed", String(current));
      both.append(b);
    }
    const pick = el("div", { className: "pick", role: "group" });
    pick.setAttribute("aria-label", "Ways to travel");
    const words = { fastest: ["Fastest", "fastest route"], cheapest: ["Cheapest", "cheapest route"], "fewest changes": ["Fewest changes", "route with the fewest changes"], "least walking": ["Least walking", "route with the least walking"] };
    for (const o of s.options) {
      const current = o.preference === s.preference;
      const b = el("button", { type: "button" },
        el("span", { className: "opt-name" }, el("span", { textContent: words[o.preference][0] }), current ? el("span", { className: "opt-now", textContent: "Current" }) : ""),
        el("span", { className: "opt-metric", textContent: `${time(o.minutes)} · ${dh(o.fare)} · ${changes(o.changes)}` }),
        el("span", { className: "opt-lines" }, ...(o.lines.length ? named(o) : ["Walking"])));
      b.dataset.ask = `Show me the ${words[o.preference][1]}`;
      b.setAttribute("aria-pressed", String(current));
      pick.append(b);
    }
    const ol = el("ol", { className: "legs" });
    j.legs.forEach((l, i) => {
      const main = l.kind === "walk" ? `Walk to ${l.end}` : l.start;
      const sub = l.kind === "ride" ? `${l.mode !== "bus" && l.towards !== l.end ? `Towards ${l.towards}. ` : ""}Off at ${l.end}. ${l.minutes} min, plus ${l.wait} min wait`
        : l.kind === "walk" ? `${l.metres} m, about ${l.minutes} min` : `${l.minutes} min allowed. Check it is open before you go`;
      const head = el("div");
      if (i === s.step) head.append(el("span", { className: "tag", textContent: "Now" }));
      if (l.kind === "ride") head.append(el("span", { className: "line" }, logo(l.mode, "mark"), l.line_name));
      head.append(el("b", { textContent: main }), el("small", { textContent: sub }));
      if (l.note) head.append(el("small", { className: "heed", textContent: l.note }));
      const li = el("li", { className: `${l.kind} ${i < s.step ? "done" : i === s.step ? "now" : ""}` }, head);
      li.style.setProperty("--c", colour(l));
      if (i === s.step) li.setAttribute("aria-current", "step");
      ol.append(li);
    });
    const end = el("li", { className: `end ${atEnd ? "now" : ""}` }, el("div", {}, atEnd ? el("span", { className: "tag", textContent: "Now" }) : "", el("b", { textContent: s.destination })));
    if (atEnd) end.setAttribute("aria-current", "step");
    ol.append(end);
    box.append(el("h3", { className: "ways", textContent: "Metro or bus" }), both, el("h3", { className: "ways", textContent: "Best of both" }), pick, ol);
    if (s.blocked.length) box.append(el("p", { className: "off", textContent: `Avoiding ${s.blocked.join(", ")}.` }));
    box.append(el("p", { className: "note", textContent: "Sample network. Times and fares are estimates, not live times. Check the RTA S'hail app before you travel." }), credit());
    const next = el("button", { type: "button", className: "next", textContent: "Next step", hidden: atEnd }); next.dataset.ask = "What's next?";
    box.append(el("div", { className: "acts" }, leaveTrip("drop"), next));
  }
  extras.drawn(box, s);
  if (j) box.append(box.querySelector(".acts"));
  $("marks").replaceChildren(...(s.landmarks.length ? [el("h3", { textContent: "Remembered nearby" }), el("ul", {}, ...s.landmarks.slice(-5).reverse().map((m) => el("li", { textContent: m.name + (m.place ? `, near ${m.place}` : "") })))] : []));
  suggest();
}
function suggest() {
  const s = state;
  const list = !s?.journey ? ["Find me the cheapest way to reach Dubai Mall from Sharjah, and explain where I need to change buses.", "I must be at Mall of the Emirates by 9 from Deira City Centre", "What is in front of me?"]
    : [s.journey.legs.some((l) => l.kind === "visit") ? "Skip the extra stop" : "Actually, I need to stop at a pharmacy first", `I missed my ${s.journey.legs.slice(s.step).find((l) => l.kind === "ride")?.mode === "bus" ? "bus" : "train"}`, "Can I safely reach the pedestrian crossing?"];
  $("tries").replaceChildren(...list.map((t) => { const b = el("button", { type: "button", textContent: t }); b.dataset.ask = t; return b; }));
}

// Stations are sent by id, so a picked station is never misheard.
let stations = {};
const label = (id) => stations[id]?.name || id;
function plan(from, to) {
  const words = from && to ? `From ${label(from)} to ${label(to)}` : from ? `From ${label(from)}` : `Take me to ${label(to)}`;
  return ask(words, { origin_id: from || "", destination_id: to || "" });
}
const map = new TransitMap($("map"), (id) => (!state?.origin && !state?.journey && state?.destination ? plan(id, "") : plan("", id)));
for (const [id, e] of Object.entries(EMIRATES)) {
  const b = el("button", { type: "button" }, plate(id)); b.setAttribute("aria-label", `Show ${e.name} on the map`);
  b.onclick = () => map.visit(id);
  $("emirates").append(b);
}
map.onVisit = (id) => {
  const n = Object.values(stations).filter((s) => s.area === EMIRATES[id].name).length;
  $("status").textContent = `${EMIRATES[id].name}: ${n ? `${n} station${n === 1 ? "" : "s"} on the map.` : "no stations in Rihla yet."}`;
};
$("zoom-in").onclick = () => map.step(1.6);
$("zoom-out").onclick = () => map.step(1 / 1.6);
$("zoom-all").onclick = () => map.whole();
function fillStations(list) {
  stations = Object.fromEntries(list.map((s) => [s.id, s]));
  const kinds = { metro: "metro", bus: "buses", train: "Etihad Rail" }, groups = new Map();
  const dubaiFirst = [...list].sort((a, b) => (b.area === "Dubai") - (a.area === "Dubai"));
  for (const s of dubaiFirst) {
    const g = `${s.area}, ${kinds[s.kind]}`;
    groups.set(g, [...(groups.get(g) || []), s]);
  }
  for (const box of [$("from"), $("to")])
    for (const [g, all] of groups) box.append(el("optgroup", { label: g }, ...all.sort((a, b) => a.name.localeCompare(b.name)).map((s) => el("option", { value: s.id, textContent: s.name }))));
}
$("pick-form").onsubmit = (e) => {
  e.preventDefault();
  const from = $("from").value, to = $("to").value;
  if (!from && !to) { $("from").focus(); return; }
  if (busy) return;
  $("stations").open = false;
  plan(from, to);
};

// ---------- camera ----------
function eye(open) {
  $("look").hidden = !open; $("eye").setAttribute("aria-expanded", String(open)); document.body.classList.toggle("looking", open);
  if (open && matchMedia("(max-width: 900px)").matches) {
    requestAnimationFrame(() => $("look").scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }));
  }
}
function closeLook() { if (stream) stopCamera(); eye(false); $("eye").focus(); }
$("eye").onclick = () => eye($("look").hidden);
$("look-x").onclick = closeLook;
let stream = null;
function camNote(text) { const n = $("cam-msg"); n.textContent = text || ""; n.hidden = !text; }
function show(which) {
  source = which;
  $("video").hidden = which !== $("video"); $("photo").hidden = which !== $("photo"); $("cam-empty").hidden = !!which;
  draw([], []);
}
const noCamera = (e) => {
  if (e?.name === "NotAllowedError" || e?.name === "PermissionDeniedError" || e?.name === "SecurityError")
    return "The camera is blocked. Allow camera access in your browser's site settings, or choose a photo instead.";
  if (e?.name === "NotFoundError" || e?.name === "DevicesNotFoundError") return "I can't find a camera on this device. You can choose a photo instead.";
  if (e?.name === "NotReadableError") return "The camera is busy in another app. Close it and try again, or choose a photo instead.";
  if (e?.name === "NotSupportedError" || !navigator.mediaDevices?.getUserMedia) return "The camera is not available here. Open Rihla on HTTPS in a modern browser, or choose a photo instead.";
  return "I can't start the camera. Allow camera access in your browser's site settings, or choose a photo instead.";
};
async function startCamera() {
  if (!navigator.mediaDevices?.getUserMedia) { const e = new Error("Camera API not available"); e.name = "NotSupportedError"; throw e; }
  // iPhones ask before sharing the compass, and only in response to a tap.
  try { await window.DeviceOrientationEvent?.requestPermission?.(); } catch { /* the compass is optional */ }
  stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 1280 } } });
  $("video").srcObject = stream;
  await $("video").play();
  $("cam-btn").textContent = "Turn off camera";
  camNote(""); show($("video"));
  loadModels().catch(() => {});
}
function stopCamera() {
  stream?.getTracks().forEach((t) => t.stop()); stream = null; $("video").srcObject = null;
  $("cam-btn").textContent = "Turn on camera"; camNote(""); show(null);
}
$("cam-btn").onclick = async () => {
  if (stream) return stopCamera();
  try { await startCamera(); }
  catch (e) { const text = noCamera(e); camNote(text); add("it", text, true); }
};
$("file-btn").onclick = () => $("file").click();
$("file").onchange = () => {
  const f = $("file").files[0]; $("file").value = "";
  if (!f) return;
  if (stream) stopCamera();
  camNote("");
  const img = $("photo"); URL.revokeObjectURL(img.src); img.src = URL.createObjectURL(f);
  img.onload = () => { show(img); camNote("Photo ready. The photo stays on this device. Ask me to read the sign, describe what is ahead, or find something."); };
  img.onerror = () => { show(null); camNote("I can't open that photo. Try a JPEG or PNG."); };
};
function compass(e) {
  if (e.webkitCompassHeading != null) heading = e.webkitCompassHeading;
  else if (e.absolute && e.alpha != null) heading = (360 - e.alpha) % 360;
}
addEventListener("deviceorientationabsolute", compass);
addEventListener("deviceorientation", compass);

const script = (src) => new Promise((ok, no) => document.head.append(el("script", { src, onload: ok, onerror: () => no(new Error(src)) })));
let engine = null;
const readers = {};
/** Reads text in one language on this device: "eng" or "ara". */
function reader(lang) {
  engine ??= script("https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js").catch((e) => { engine = null; throw e; });
  return readers[lang] ??= engine.then(() => Tesseract.createWorker(lang)).then(async (w) => {
    await w.setParameters({ tessedit_pageseg_mode: "11" });      // scattered text, as on street signs
    return w;
  }).catch((e) => { delete readers[lang]; throw e; });
}
let models = null;
function loadModels() {
  models ??= (async () => {
    const text = reader("eng");
    await script("https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.22.0/dist/tf.min.js");
    await script("https://cdn.jsdelivr.net/npm/@tensorflow-models/coco-ssd@2.2.3/dist/coco-ssd.min.js");
    const [finder, ocr] = await Promise.all([cocoSsd.load(), text]);
    return { finder, ocr };
  })().catch((e) => { models = null; throw e; });
  return models;
}
function frame(max) {
  const w = source.videoWidth || source.naturalWidth, h = source.videoHeight || source.naturalHeight, k = Math.min(1, max / Math.max(w, h));
  const c = el("canvas", { width: Math.round(w * k), height: Math.round(h * k) });
  c.getContext("2d").drawImage(source, 0, 0, c.width, c.height);
  return c;
}
// Erases connected shapes too large to be a letter, such as the edge of the sign, which make the reader see a picture.
function dropFrames(ink, w, h) {
  const seen = new Uint8Array(w * h), stack = new Int32Array(w * h);
  for (let start = 0; start < w * h; start++) {
    if (!ink[start] || seen[start]) continue;
    let n = 0, end = 1, x0 = w, x1 = 0, y0 = h, y1 = 0;
    stack[0] = start; seen[start] = 1;
    while (n < end) {
      const i = stack[n++], x = i % w, y = (i / w) | 0;
      x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
      for (const j of [x && i - 1, x < w - 1 && i + 1, i - w, i + w]) if (j > 0 && j < w * h && ink[j] && !seen[j]) { seen[j] = 1; stack[end++] = j; }
    }
    if (x1 - x0 > w * 0.4 || y1 - y0 > h * 0.6) for (let k = 0; k < end; k++) ink[stack[k]] = 0;
  }
}
// Compares each pixel with its surroundings, giving dark text on white whatever the colour of the sign.
function flatten(c, light) {
  const { width: w, height: h } = c, out = el("canvas", { width: w, height: h }), g = out.getContext("2d");
  const img = c.getContext("2d").getImageData(0, 0, w, h), d = img.data, sum = new Float64Array((w + 1) * (h + 1)), lum = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0, row = 0; x < w; x++) {
    const i = y * w + x; row += lum[i] = 0.3 * d[4 * i] + 0.59 * d[4 * i + 1] + 0.11 * d[4 * i + 2];
    sum[(y + 1) * (w + 1) + x + 1] = sum[y * (w + 1) + x + 1] + row;
  }
  const r = Math.round(Math.max(w, h) / 16), ink = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const x0 = Math.max(0, x - r), x1 = Math.min(w, x + r), y0 = Math.max(0, y - r), y1 = Math.min(h, y + r), i = y * w + x;
    const mean = (sum[y1 * (w + 1) + x1] - sum[y0 * (w + 1) + x1] - sum[y1 * (w + 1) + x0] + sum[y0 * (w + 1) + x0]) / ((x1 - x0) * (y1 - y0));
    ink[i] = light ? lum[i] > mean + 25 : lum[i] < mean - 25;
  }
  dropFrames(ink, w, h);
  for (let i = 0; i < w * h; i++) d[4 * i] = d[4 * i + 1] = d[4 * i + 2] = ink[i] ? 0 : 255;
  g.putImageData(img, 0, 0);
  return out;
}
async function readSigns(ocr, c, thorough, letters = /[a-z]{3}|E\s?\d{2,3}|\d{2}/i) {
  // Plain first. If nothing is found, look for light text on dark, then dark on light.
  for (const make of thorough ? [() => c, () => flatten(c, true), () => flatten(c, false)] : [() => c]) {
    const lines = (await ocr.recognize(make())).data.lines.filter((l) => l.confidence > 50 && letters.test(l.text));
    if (lines.length) return lines;
  }
  return [];
}
async function detect(c, thorough) {
  const { finder, ocr } = await loadModels();
  const [found, lines] = await Promise.all([finder.detect(c, 20, 0.4), readSigns(ocr, c, thorough)]);
  const rel = (x, y, w, h) => [x / c.width, y / c.height, w / c.width, h / c.height];
  return {
    objects: found.map((o) => ({ label: o.class, confidence: o.score, box: rel(...o.bbox) })),
    signs: lines.map((l) => ({ text: l.words.filter((w) => w.confidence > 45).map((w) => w.text).join(" ").slice(0, 300), confidence: l.confidence / 100, box: rel(l.bbox.x0, l.bbox.y0, l.bbox.x1 - l.bbox.x0, l.bbox.y1 - l.bbox.y0) }))
      .filter((s) => s.confidence > 0.4 && s.text.replace(/\W/g, "").length > 1).slice(0, 40),
  };
}
/** The text of a hotel card, ticket or address, in English and Arabic. Null when there is no picture yet. */
async function readPlaces() {
  eye(true);
  if (!source) {
    try { await startCamera(); add("it", "Fill the picture with the name or address, then press Take me there.", true); }
    catch (e) { const text = noCamera(e); camNote(text); add("it", text, true); }
    return null;
  }
  busy = true; camNote("");
  const wait = add("it busy", readers.ara ? "Reading the picture…" : "Loading the English and Arabic readers for the first time…");
  try {
    const c = frame(1600), rel = (b) => [b.x0 / c.width, b.y0 / c.height, (b.x1 - b.x0) / c.width, (b.y1 - b.y0) / c.height];
    const [eng, ara] = await Promise.all([reader("eng"), reader("ara")]);
    const [latin, arabic] = await Promise.all([readSigns(eng, c, true), readSigns(ara, c, true, /[\u0600-\u06FF]{3}/)]);
    const lines = (all, more) => all.map((l) => ({ text: l.words.filter((w) => w.confidence > 45).map((w) => w.text).join(" "), box: rel(l.bbox), ...more })).filter((l) => l.text);
    return [...lines(latin, {}), ...lines(arabic, { arabic: true })];
  } catch (e) {
    console.warn("Rihla could not load the text readers:", e);
    add("it", "I couldn't load the text readers. Check the connection and try again, or type the address.", true);
    return null;
  } finally { wait.remove(); busy = false; }
}
async function look(action, wait) {
  eye(true);
  let problem = "";
  if (!source) {
    try { await startCamera(); }
    catch (e) { problem = noCamera(e); camNote(problem); }
  }
  if (action.type === "remember") return post("/api/look", { remember: (action.name || "this place").slice(0, 60), heading });
  let c = null, seen = { objects: [], signs: [] };
  if (source) {
    camNote("");
    c = frame(1280);
    if (!models) wait.textContent = "Loading on-device vision for the first time…";
    try { seen = await detect(c, /read|sign|where|which|my bus|find|look for|see|say/i.test(action.question)); }
    catch (e) {
      console.warn("Rihla on-device vision could not load:", e);
      const reply = "I couldn't load on-device vision. Check the connection and ask again, or type your message.";
      return { reply: problem ? `${reply} ${problem}` : reply, source: "device", objects: [], signs: [] };
    }
  }
  // On-device by default. A photo only goes to an optional cloud reader after a clear yes for this photo.
  let image = "";
  if (c && config.gemini) {
    const send = window.confirm("This photo was read on your device. Send a copy to Google Gemini for a fuller description? Choose Cancel to keep it on your device.");
    if (send) image = c.toDataURL("image/jpeg", 0.8).split(",")[1];
  }
  const out = await post("/api/look", { question: action.question, heading, image, consent: !!image, ...seen });
  if (problem) out.reply += " " + problem;
  draw(out.objects, out.signs);
  return out;
}
function draw(objects, signs) {
  const c = $("boxes"), r = c.getBoundingClientRect(), g = c.getContext("2d");
  c.width = r.width; c.height = r.height;
  g.font = "700 14px 'Atkinson Hyperlegible Next', sans-serif";
  for (const o of [...objects, ...signs]) {
    const [x, y, w, h] = [o.box[0] * c.width, o.box[1] * c.height, o.box[2] * c.width, o.box[3] * c.height];
    g.strokeStyle = o.text ? "#fff" : "#6fd0d0"; g.lineWidth = 3; g.strokeRect(x, y, w, h);
    if (o.text) continue;
    const t = `${o.label} ${Math.round(o.confidence * 100)}%`, tw = g.measureText(t).width + 10, top = Math.max(0, y - 20), left = Math.min(x, Math.max(0, c.width - tw));
    g.fillStyle = "#6fd0d0"; g.fillRect(left, top, tw, 20);
    g.fillStyle = "#2d1233"; g.fillText(t, left + 5, top + 15);
  }
}

// ---------- start ----------
const extras = assist({
  add, render, cancel: cancelTrip, closeLook, readPlaces, pick: plan, busy: () => busy, state: () => state,
  ask: (text, { tries = [] } = {}) => ask(text, { origin_id: "", destination_id: "" }, tries),
});
$("map-summary").textContent = "Map of the sample network. No route is selected yet. Every station can be chosen here or from the station list. Use the arrow keys to move between stations.";
suggest();
fetch("/api/config").then((r) => r.json()).then((c) => {
  config = c; fillStations(c.stations || []);
  $("mode").textContent = c.gemini
    ? "Photos are read on this device first. Rihla asks before sending a copy to Google Gemini."
    : "Photos stay on this device and are never uploaded to Rihla.";
}).catch(() => { $("mode").textContent = "Server not reachable. Start the Rihla server and reload."; });
