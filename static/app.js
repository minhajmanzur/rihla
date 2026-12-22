import { TransitMap } from "./map.js";
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const newId = () => [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");
const session = newId();
let config = { gemini: false }, muted = false, heading = null, source = null, busy = false, state = null;

// ---------- voice out ----------
function speak(text) {
  if (muted || !window.speechSynthesis) return;
  speechSynthesis.cancel();
  // Short sentences: some browsers cut off long utterances.
  for (const part of text.match(/[^.?!]+[.?!]*\s*/g) || [text]) {
    const u = new SpeechSynthesisUtterance(part);
    u.lang = "en-GB";
    speechSynthesis.speak(u);
  }
}
const hush = () => window.speechSynthesis?.cancel();
$("mute").onclick = () => {
  muted = !muted; hush();
  $("mute").setAttribute("aria-pressed", muted);
  $("mute").textContent = muted ? "Voice off" : "Voice on";
};

// ---------- voice in ----------
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let rec = null;
function micState(on) {
  $("mic").setAttribute("aria-pressed", on);
  $("mic").setAttribute("aria-label", on ? "Stop listening" : "Speak");
  $("text").placeholder = on ? "Listening…" : "Say it or type it";
}
function listen() {
  hush();                                   // speaking over Rihla interrupts it
  if (rec) { rec.stop(); return; }
  if (!SR) return add("it", "This browser can't listen. Use Chrome, Edge or Safari, or type your message below.");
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
    add("it", failed === "not-allowed" ? "The microphone is blocked. Allow it in the browser's site settings, or type your message."
      : failed === "network" ? "Speech recognition isn't reachable from this browser. Type your message, or open Rihla in Chrome or Edge."
      : "I didn't hear anything. Press Speak and try again.", true);
  };
  try { rec.start(); micState(true); } catch { rec = null; micState(false); }
}
$("mic").onclick = listen;
addEventListener("keydown", (e) => {
  if (e.key === "Escape") hush();
  if (e.code === "Space" && !e.repeat && (e.target === document.body || e.target === $("log"))) { e.preventDefault(); listen(); }
});

// ---------- conversation ----------
function add(who, text, aloud = false) {
  // The journey panel lists the steps, so on screen they are folded away. They are still spoken in full.
  const steps = who === "it" && text.match(/First, .*?(?= The fastest option| You could save| I can't confirm|$)/s)?.[0];
  const p = el("div", { className: `msg ${who}` }, el("p", { textContent: steps ? text.replace(steps, "").replace(/\s+/g, " ").trim() : text }));
  if (steps) p.append(el("details", {}, el("summary", { textContent: "Read the steps" }), el("p", { textContent: steps })));
  $("hello").hidden = who === "me" || $("hello").hidden;
  $("log").append(p);
  requestAnimationFrame(() => { $("log").scrollTop = p.offsetTop - (who === "it" ? 70 : 0); });
  if (aloud) speak(text);
  return p;
}
async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ session, ...body }) });
  if (!r.ok) throw new Error(r.status);
  return r.json();
}
async function ask(text) {
  text = text.trim();
  if (!text || busy) return;
  busy = true; hush(); add("me", text);
  const wait = add("it busy", "One moment…");
  try {
    let out = await post("/api/say", { text });
    if (out.action) out = await look(out.action, wait);
    wait.remove();
    if (out.state) render(out.state);
    add("it", out.reply, true);
  } catch (e) {
    wait.remove();
    console.error(e);
    add("it", "I couldn't reach the Rihla server. Check the connection and ask again.", true);
  } finally { busy = false; }
}
$("form").onsubmit = (e) => { e.preventDefault(); const t = $("text").value; $("text").value = ""; ask(t); };
document.addEventListener("click", (e) => { const b = e.target.closest("[data-ask]"); if (b) ask(b.dataset.ask); });

// ---------- journey ----------
const dh = (x) => (x ? `AED ${Number.isInteger(x) ? x : x.toFixed(2)}` : "Free");
const time = (m) => (m >= 60 ? `${Math.floor(m / 60)} h ${m % 60 ? `${m % 60} min` : ""}`.trim() : `${m} min`);
const colour = (l) => (l.line_name === "Red Line" ? "var(--red)" : l.line_name === "Green Line" ? "var(--green)" : l.kind === "ride" ? "var(--bus)" : "var(--ink)");
function render(s) {
  state = s;
  const box = $("trip"), j = s.journey; box.replaceChildren();
  document.body.classList.toggle("going", !!j);
  map.show(j, s.step);
  if (j) {
    box.append(el("p", { className: "big", textContent: time(j.minutes) }),
      el("p", { className: "sum" }, `${s.origin} to ${s.destination}. `, el("b", { textContent: dh(j.fare) }), `, ${j.changes ? `${j.changes} change${j.changes === 1 ? "" : "s"}` : "no changes"}.`));
    const pick = el("div", { className: "pick", role: "group" }); pick.setAttribute("aria-label", "Ways to travel");
    const words = { fastest: ["Fastest", "Show me the fastest route"], cheapest: ["Cheapest", "Show me the cheapest route"], "fewest changes": ["Fewest changes", "Show me the route with the fewest changes"], "least walking": ["Least walking", "Show me the route with the least walking"] };
    for (const o of s.options) {
      const b = el("button", { type: "button" }, words[o.preference][0], el("span", { textContent: time(o.minutes) }), el("span", { textContent: dh(o.fare) }));
      b.dataset.ask = words[o.preference][1]; b.setAttribute("aria-pressed", o.preference === s.preference); pick.append(b);
    }
    const ol = el("ol", { className: "legs" });
    j.legs.forEach((l, i) => {
      const main = l.kind === "walk" ? `Walk to ${l.end}` : l.start;
      const sub = l.kind === "ride" ? `${l.mode === "metro" && l.towards !== l.end ? `Towards ${l.towards}. ` : ""}Off at ${l.end}. ${l.minutes} min, plus ${l.wait} min wait`
        : l.kind === "walk" ? `${l.metres} m, ${l.minutes} min` : `${l.minutes} min allowed`;
      const li = el("li", { className: `${l.kind} ${i < s.step ? "done" : i === s.step ? "now" : ""}` },
        el("div", {}, l.kind === "ride" ? el("span", { className: "line", textContent: l.line_name }) : "", el("b", { textContent: main }), el("small", { textContent: sub })));
      li.style.setProperty("--c", colour(l));
      if (i === s.step) li.setAttribute("aria-current", "step");
      ol.append(li);
    });
    ol.append(el("li", { className: `end ${s.step >= j.legs.length ? "now" : ""}` }, el("div", {}, el("b", { textContent: s.destination }))));
    const next = el("button", { type: "button", className: "next", textContent: "Next step", hidden: s.step >= j.legs.length }); next.dataset.ask = "What's next?";
    box.append(pick, ol);
    if (s.blocked.length) box.append(el("p", { className: "off", textContent: `Avoiding ${s.blocked.join(", ")}` }));
    box.append(el("p", { className: "note", textContent: "Times and fares are estimates. Check the RTA S'hail app before you travel." }), next);
  }
  $("marks").replaceChildren(...(s.landmarks.length ? [el("h3", { textContent: "Remembered nearby" }), el("ul", {}, ...s.landmarks.slice(-5).reverse().map((m) => el("li", { textContent: m.name + (m.place ? `, near ${m.place}` : "") })))] : []));
  suggest();
}
function suggest() {
  const s = state;
  const list = !s?.journey ? ["Find me the cheapest way to reach Dubai Mall from Sharjah, and explain where I need to change buses.", "Take me from Deira City Centre to Mall of the Emirates", "What is in front of me?"]
    : [s.journey.legs.some((l) => l.kind === "visit") ? "Skip the extra stop" : "Actually, I need to stop at a pharmacy first", `The ${s.journey.legs.find((l) => l.kind === "ride")?.line_name || "Red Line"} is not running`, "Can I safely reach the pedestrian crossing?"];
  $("tries").replaceChildren(...list.map((t) => { const b = el("button", { type: "button", textContent: t }); b.dataset.ask = t; return b; }));
}

const map = new TransitMap($("map"), (name) => ask(!state?.origin && !state?.journey && state?.destination ? `from ${name}` : `Take me to ${name}`));

// ---------- camera ----------
function eye(open) { $("look").hidden = !open; $("eye").setAttribute("aria-expanded", open); document.body.classList.toggle("looking", open); }
$("eye").onclick = () => eye($("look").hidden);
$("look-x").onclick = () => { if (stream) stopCamera(); eye(false); $("eye").focus(); };
let stream = null;
function show(which) {
  source = which;
  $("video").hidden = which !== $("video"); $("photo").hidden = which !== $("photo"); $("cam-empty").hidden = !!which;
  draw([], []);
}
async function startCamera() {
  // iPhones ask before sharing the compass, and only in response to a tap.
  try { await window.DeviceOrientationEvent?.requestPermission?.(); } catch { /* the compass is optional */ }
  stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 1280 } } });
  $("video").srcObject = stream;
  await $("video").play();
  $("cam-btn").textContent = "Turn off camera";
  show($("video"));
  loadModels().catch(() => {});
}
function stopCamera() {
  stream?.getTracks().forEach((t) => t.stop()); stream = null;
  $("cam-btn").textContent = "Turn on camera"; show(null);
}
$("cam-btn").onclick = async () => {
  if (stream) return stopCamera();
  try { await startCamera(); } catch (e) { add("it", noCamera(e), true); }
};
const noCamera = (e) => (e?.name === "NotAllowedError" ? "The camera is blocked. Allow it in the browser's site settings, or choose a photo." : "I can't find a camera here. You can choose a photo instead.");
$("file-btn").onclick = () => $("file").click();
$("file").onchange = () => {
  const f = $("file").files[0]; $("file").value = "";
  if (!f) return;
  if (stream) stopCamera();
  const img = $("photo"); URL.revokeObjectURL(img.src); img.src = URL.createObjectURL(f);
  img.onload = () => { show(img); $("status").textContent = "Photo ready. Ask about it."; };
  img.onerror = () => { show(null); add("it", "I can't open that photo. Try a JPEG or PNG.", true); };
};
function compass(e) {
  if (e.webkitCompassHeading != null) heading = e.webkitCompassHeading;
  else if (e.absolute && e.alpha != null) heading = (360 - e.alpha) % 360;
}
addEventListener("deviceorientationabsolute", compass);
addEventListener("deviceorientation", compass);

const script = (src) => new Promise((ok, no) => document.head.append(el("script", { src, onload: ok, onerror: () => no(new Error(src)) })));
let models = null;
function loadModels() {
  models ??= (async () => {
    const reader = script("https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js").then(() => Tesseract.createWorker("eng"));
    await script("https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.22.0/dist/tf.min.js");
    await script("https://cdn.jsdelivr.net/npm/@tensorflow-models/coco-ssd@2.2.3/dist/coco-ssd.min.js");
    const [finder, ocr] = await Promise.all([cocoSsd.load(), reader]);
    await ocr.setParameters({ tessedit_pageseg_mode: "11" });      // scattered text, as on street signs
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
async function readSigns(ocr, c, thorough) {
  // Plain first. If nothing is found, look for light text on dark, then dark on light.
  for (const make of thorough ? [() => c, () => flatten(c, true), () => flatten(c, false)] : [() => c]) {
    const lines = (await ocr.recognize(make())).data.lines.filter((l) => l.confidence > 50 && /[a-z]{3}|\d{2}/i.test(l.text));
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
async function look(action, wait) {
  eye(true);
  if (!source) {
    try { await startCamera(); } catch (e) { return { reply: noCamera(e) }; }
  }
  if (action.type === "remember") return post("/api/look", { remember: (action.name || "this place").slice(0, 60), heading });
  const c = frame(1280);
  let seen = { objects: [], signs: [] }, image = "";
  if (config.gemini) image = c.toDataURL("image/jpeg", 0.8).split(",")[1];
  else {
    if (!models) wait.firstChild.textContent = "Loading on-device vision for the first time…";
    try { seen = await detect(c, /read|sign|where|which|my bus|say/i.test(action.question)); } catch (e) { console.error(e); return { reply: "I couldn't load on-device vision. Check the connection and ask again." }; }
  }
  const out = await post("/api/look", { question: action.question, heading, image, ...seen });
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
    const t = `${o.label} ${Math.round(o.confidence * 100)}%`, top = Math.max(0, y - 20);
    g.fillStyle = "#6fd0d0"; g.fillRect(x, top, g.measureText(t).width + 10, 20);
    g.fillStyle = "#2d1233"; g.fillText(t, x + 5, top + 15);
  }
}

// ---------- start ----------
suggest();
fetch("/api/config").then((r) => r.json()).then((c) => {
  config = c;
  $("mode").textContent = c.gemini ? "Photos you ask about are sent to Google Gemini." : "Photos stay on this device.";
}).catch(() => { $("mode").textContent = "Server not reachable"; });
