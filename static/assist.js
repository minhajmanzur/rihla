// Leave By, Plan B Ready, Wrong Way Guard, and Point and Translate, then Go.
// The decisions are in static/shared, which comes from the phone app. This file puts them on the page.
import { isStop } from "./shared/planner.js";
import { answerMissed, firstBackup, keepMine, planB, planBReply, planBSummary, worthSwitching } from "./shared/planB.js";
import { clock, dayWord, DEFAULT_SPARE, leaveAt, leaveReply, parseLeaveBy, reminders, settle, SPARE_CHOICES } from "./shared/leaveBy.js";
import { follow, guardMessage, nearestStop, startGuard } from "./shared/guard.js";
import { findPlaces, lookupTries } from "./shared/places.js";

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const button = (textContent, onclick, className = "") => el("button", { type: "button", textContent, onclick, className });
const MISSED = /^(?:(?:oh no|sorry|help)[, ]+)?(?:i(?:'ve| have)?|we(?:'ve| have)?) (?:just )?missed (?:my|the|our|this|that) .+$/i;
const TAKE_ME = /^(?:(?:please )?take me (?:there|here)|go there|(?:please )?(?:translate|read) (?:this|that|it|the \w+) (?:and|then) (?:take me there|go(?: there)?))[?.!]*$/i;
const CANCEL = /^(?:please )?(?:cancel|discard|end|stop|forget) (?:my |the |this )?(?:trip|journey)[?.!]*$/i;
const NOT_FOUND = /^I couldn't find .+ on the map/;
const KEY = "rihla.leave.v1";

/** `app` is what app.js shares: the trip on screen, the conversation and the camera. */
export function assist(app) {
  // ---------- the server's copy of the trip ----------
  // Plan B and the guard change the trip in this page first. The server hears about it before the next question.
  // Cancelling swaps the list for a new one, so each round finishes with the list it started with.
  let owed = [], server = null;
  async function catchUp(post) {
    while (owed.length) { const list = owed; server = (await post("/api/say", { text: list[0] })).state; list.shift(); }
    return server;
  }
  const settleState = (before, out) => { server = out.state; return keepMine(app.state(), before, out); };

  function tell(said, reply) {
    if (said) app.add("me", said);
    app.add("it", reply, true);
  }

  // ---------- Plan B Ready ----------
  const plan = el("section", { className: "card" });
  plan.setAttribute("aria-label", "Plan B");
  function switchTo(b, said, reply) {
    owed.push(`I'm at ${b.state.origin}`, `${/^\d/.test(b.missed.line_name) ? "Bus" : "The"} ${b.missed.line_name} is not running`);
    app.render({ ...b.state, landmarks: app.state().landmarks });
    tell(said, reply);
  }
  function missed(said) {
    const { reply, switchTo: b } = answerMissed(app.state());
    if (b) switchTo(b, said, reply); else tell(said, reply);
  }
  function drawPlanB(s) {
    const backup = firstBackup(s), now = planB(s);
    plan.hidden = !backup;
    if (!backup) return;
    plan.replaceChildren(el("h3", { className: "eyebrow", textContent: "Plan B ready" }),
      el("p", { textContent: `If you miss the ${backup.missed.line_name} at ${backup.missed.start}: ${planBSummary(backup)}${worthSwitching(backup) ? "" : " Waiting for the next one is quicker."}` }));
    // It can only be used for the ride the traveller is about to take.
    if (now && now.missed === backup.missed) plan.append(button("Use Plan B now", () => { if (!app.busy()) switchTo(now, "Use Plan B", planBReply(now)); }));
  }

  // ---------- Leave By ----------
  let leave = null, arrival = null, spare = DEFAULT_SPARE, sent = new Set();
  try { const saved = JSON.parse(localStorage.getItem(KEY)); if (saved?.at > Date.now()) { leave = saved; spare = saved.spare; } } catch { /* storage is off or unreadable */ }
  const keep = () => { try { leave ? localStorage.setItem(KEY, JSON.stringify(leave)) : localStorage.removeItem(KEY); } catch { /* storage is off */ } };
  const canNotify = "Notification" in window && "serviceWorker" in navigator;
  const allowed = () => canNotify && Notification.permission === "granted";

  const when = el("input", { type: "datetime-local", id: "leave-at" });
  const slack = el("select", { id: "leave-spare" }, ...SPARE_CHOICES.map((n) => el("option", { value: n, textContent: `${n} min` })));
  slack.value = spare;
  const leaveForm = el("form", { className: "leave-form" }, el("label", { htmlFor: "leave-at", textContent: "Arrive by" }), when, el("label", { htmlFor: "leave-spare", textContent: "Spare time" }), slack, el("button", { type: "submit", textContent: "When should I leave?" }));
  const leaveCard = el("section", { className: "card" }, el("h3", { className: "eyebrow", textContent: "Leave by" }), leaveForm);
  leaveCard.setAttribute("aria-label", "Leave by");
  const local = (at) => new Date(at - new Date(at).getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  leaveForm.onsubmit = (e) => {
    e.preventDefault();
    const at = new Date(when.value).getTime();
    if (!(at > Date.now())) { tell("", "Choose an arrival time that is still to come."); return; }
    arrival = { at, either: false }; spare = Number(slack.value);
    finishLeave(app.state());
  };
  function finishLeave(s) {
    if (!arrival || !s?.journey || !s.origin || !s.destination) return false;
    leave = settle({ origin: s.origin, destination: s.destination, ...arrival, spare, minutes: s.journey.minutes }, Date.now());
    arrival = null; sent = new Set(); keep(); drawLeave();
    when.value = local(leave.at); slack.value = spare;
    const coming = reminders(leave, Date.now()).length;
    tell("", leaveReply(leave, Date.now(), false) + (coming ? " I'll remind you if you keep this page open. You can also add it to your calendar." : ""));
    return true;
  }
  const bar = $("leave");
  function drawLeave() {
    bar.hidden = !leave;
    if (!leave) return;
    const at = leaveAt(leave);
    bar.replaceChildren(el("p", {}, el("b", { textContent: `Leave ${leave.origin} at ${clock(at)} ${dayWord(at, Date.now())}` }), el("span", { textContent: `To be at ${leave.destination} by ${clock(leave.at)}. Keep this page open for the reminder.` })),
      el("div", { className: "leave-acts" }, button("Add to calendar", calendar),
        canNotify && Notification.permission === "default" ? button("Allow alerts", async () => { await Notification.requestPermission(); if (allowed()) ready(); drawLeave(); }) : "",
        button("Remove", () => { leave = null; arrival = null; keep(); drawLeave(); $("text").focus(); })));
  }
  const ready = () => navigator.serviceWorker.register("/static/sw.js").catch(() => {});
  if (allowed()) ready();
  async function alertUser(title, body) {
    if (!allowed()) return;
    try { (await navigator.serviceWorker.getRegistration("/static/"))?.showNotification(title, { body, tag: title, requireInteraction: true }); } catch { /* the page still says it */ }
  }
  /** A calendar reminds the traveller even when this page is closed. */
  function calendar() {
    const stamp = (t) => new Date(t).toISOString().replace(/[-:]|\.\d{3}/g, ""), safe = (t) => t.replace(/[\\;,]/g, "\\$&");
    const at = leaveAt(leave);
    const ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Rihla//Leave By//EN", "BEGIN:VEVENT", `UID:${at}-${leave.minutes}@rihla`, `DTSTAMP:${stamp(Date.now())}`, `DTSTART:${stamp(at)}`, `DTEND:${stamp(leave.at)}`,
      `SUMMARY:${safe(`Leave ${leave.origin} for ${leave.destination}`)}`, `DESCRIPTION:${safe(`Be there by ${clock(leave.at)}. Times are estimates, so check the RTA S'hail app.`)}`,
      ...[10, 0].flatMap((n) => ["BEGIN:VALARM", "ACTION:DISPLAY", `DESCRIPTION:${n ? "Leave in 10 minutes" : "Time to leave"}`, `TRIGGER:-PT${n}M`, "END:VALARM"]), "END:VEVENT", "END:VCALENDAR", ""].join("\r\n");
    const a = el("a", { href: URL.createObjectURL(new Blob([ics], { type: "text/calendar" })), download: "rihla-leave.ics" });
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
  // A background tab may run late, so the clock is compared each time instead of trusting one long timer.
  let last = Date.now();
  function tick() {
    const now = Date.now();
    if (leave) {
      for (const r of reminders(leave, last - 6000)) if (r.at <= now && !sent.has(r.id)) {
        sent.add(r.id);
        if (now - r.at < 10 * 60000) { tell("", `${r.title}. ${r.body}`); alertUser(r.title, r.body); }
      }
      if (leave.at < now) { leave = null; keep(); drawLeave(); }
    }
    last = now;
  }
  setInterval(tick, 5000);

  // ---------- Wrong Way Guard ----------
  let memory = startGuard(), watch = null, lock = null, seenAt = 0, message = "", problem = "", trip = "";
  const guard = el("section", { className: "card" }), guardText = el("p"), guardMore = el("p", { className: "small" });
  const guardTitle = el("h3", { className: "eyebrow" }), guardButton = button("", () => (watch === null ? guardOn() : guardOff()));
  guard.setAttribute("aria-label", "Wrong Way Guard");
  guardText.setAttribute("aria-live", "polite");
  guard.append(guardTitle, guardText, guardMore, guardButton);
  const STATUS = { waiting: "Watching. Rihla speaks up if something looks wrong.", riding: "You're going the right way." };
  function drawGuard() {
    const on = watch !== null, bad = on && (memory.status === "wrong" || memory.status === "missed"), quiet = on && seenAt && Date.now() - seenAt > 75000;
    guard.classList.toggle("bad", bad);
    guardTitle.textContent = `Wrong Way Guard${on ? " · on" : ""}`;
    const text = !on ? "Warns you if you travel the wrong way or are about to miss your stop. Your location stays on this device."
      : !seenAt ? "Finding your location…" : (!quiet && STATUS[memory.status]) || message || STATUS[memory.status];
    if (guardText.textContent !== text) guardText.textContent = text;
    guardMore.textContent = problem || (quiet ? "No new position for a while. You may be underground or standing still, so watch the station names too."
      : on ? `${["riding", "soon"].includes(memory.status) && memory.minutesLeft !== null ? `About ${memory.minutesLeft} min to your stop. ` : ""}Keep this page open with the screen on.` : "");
    guardMore.hidden = !guardMore.textContent;
    guardButton.textContent = on ? "Turn off" : "Turn on";
    guardButton.setAttribute("aria-label", `${guardButton.textContent} Wrong Way Guard`);
  }
  // A locked phone stops the page, so the screen is kept on while the guard is.
  async function stayAwake() {
    if (watch === null || lock || document.visibilityState !== "visible") return;
    try { const l = await navigator.wakeLock?.request("screen"); if (watch === null) { l?.release(); return; } lock = l || null; lock?.addEventListener("release", () => { lock = null; }); } catch { /* not supported, or low battery */ }
  }
  document.addEventListener("visibilitychange", stayAwake);
  function guardOn() {
    if (!navigator.geolocation) { problem = "This browser can't share your location."; drawGuard(); return; }
    memory = startGuard(); seenAt = 0; message = ""; problem = "";
    watch = navigator.geolocation.watchPosition(onFix, (e) => {
      if (e.code !== 1) return;               // a lost signal comes back by itself
      guardOff(); problem = "I can't see your location. Allow it for this site in your browser's settings."; drawGuard();
    }, { enableHighAccuracy: true });
    drawGuard(); stayAwake();
  }
  function guardOff() {
    if (watch !== null) navigator.geolocation.clearWatch(watch);
    watch = null; problem = ""; lock?.release(); drawGuard();
  }
  function onFix({ coords, timestamp }) {
    const s = app.state();
    if (watch === null || !s?.journey) return;
    const fix = { lat: coords.latitude, lon: coords.longitude, accuracy: coords.accuracy, at: timestamp };
    const out = follow(memory, s, fix);
    memory = out.memory;
    if (fix.accuracy <= 250) seenAt = Date.now();
    const leg = s.journey.legs[memory.leg], text = out.event && leg ? guardMessage(out.event, leg) : "";
    if (text) message = text;
    if (out.event && memory.leg > s.step) {
      if (leg.start_id) owed.push(`I'm at ${leg.start}`);
      app.render({ ...s, step: memory.leg });
    }
    drawGuard();
    if (!text) return;
    tell("", text);
    navigator.vibrate?.(out.event === "wrong" || out.event === "missed" ? [200, 100, 200] : 80);
    if (document.visibilityState !== "visible") alertUser(out.event === "wrong" || out.event === "missed" ? "Check your trip" : "Rihla", text);
  }
  setInterval(() => { if (watch !== null) drawGuard(); }, 15000);

  // ---------- nearest station ----------
  const near = $("near");
  const whereAmI = () => new Promise((ok, no) => navigator.geolocation ? navigator.geolocation.getCurrentPosition(({ coords }) => ok({ lat: coords.latitude, lon: coords.longitude }), no, { timeout: 12000, maximumAge: 60000 }) : no({ code: 1 }));
  async function fromNearest() {
    near.disabled = true; near.textContent = "Finding your station…";
    let reply = "";
    try {
      const stop = nearestStop(await whereAmI());
      if (stop.metres > 30000) reply = "You're too far from any station I know. Choose where you start from.";
      else if (app.state()?.destination && !app.state().origin) app.pick(stop.id, "");
    } catch (e) {
      reply = e.code === 1 ? "I can't see your location. Allow it for this site in your browser's settings, or choose where you start from." : "I couldn't find your location. Go outside or choose where you start from.";
    }
    near.disabled = false; near.textContent = "Start from my nearest station";
    if (reply) tell("", reply);
  }
  near.onclick = () => { if (!app.busy()) fromNearest(); };
  const hasLocation = async () => { try { return (await navigator.permissions.query({ name: "geolocation" })).state === "granted"; } catch { return false; } };

  // ---------- Point and Translate, then Go ----------
  const places = $("places");
  function choices(found) {
    const input = el("input", { type: "text", id: "place-text", maxLength: 120, value: found.find((p) => !p.stopId)?.text || found[0]?.text || "", dir: "auto" });
    const form = el("form", {}, el("label", { htmlFor: "place-text", textContent: "Not quite right? Correct it here" }), input, el("button", { type: "submit", textContent: "Take me there" }));
    form.onsubmit = (e) => { e.preventDefault(); if (input.value.trim().length > 2) go({ text: input.value, stopId: null }); };
    places.hidden = false;
    places.replaceChildren(el("h3", { tabIndex: -1, textContent: found.length ? "Where do you want to go?" : "No place found" }), ...found.map((p) => {
      const b = el("button", { type: "button", className: "place", onclick: () => go(p) }, el("b", { textContent: p.meaning || p.text }),
        p.meaning && p.meaning !== p.text ? el("span", { dir: "auto", textContent: p.text }) : "", el("small", { textContent: p.stopId ? "Station" : "Address, looked up online" }));
      b.setAttribute("aria-label", `Take me to ${p.meaning || p.text}`);
      return b;
    }), form, el("p", { className: "note", textContent: "The photo stays on this device. For an address, only the words you choose are sent to Rihla and OpenStreetMap to find it." }));
    places.firstChild.focus({ preventScroll: true });
    places.scrollIntoView({ block: "nearest" });
  }
  async function go({ text, stopId }) {
    if (app.busy()) return;
    places.hidden = true; app.closeLook();
    if (stopId && isStop(stopId)) await app.pick("", stopId);
    else {
      const [first, ...others] = lookupTries(text).map((t) => `Take me to ${t}`);
      if (!first) return;
      await app.ask(first, { tries: others });
    }
    const s = app.state();
    if (s?.destination && !s.origin && (await hasLocation())) fromNearest();
  }
  async function takeMe() {
    places.hidden = true;
    const lines = await app.readPlaces();
    if (!lines) return;
    const found = findPlaces(lines);
    tell("", found.length ? "Choose the place you want to go to." : "I can't find a place in this picture. Fill it with the name or address, hold steady, and try again.");
    choices(found);
  }
  $("place-btn").onclick = () => { if (!app.busy()) takeMe(); };

  // ---------- joining in ----------
  drawLeave(); drawGuard();
  return {
    catchUp, settleState, NOT_FOUND,
    /** Answers here when it can. Otherwise returns the words to send to the server. */
    hear(text) {
      const clean = text.trim();
      if (TAKE_ME.test(clean)) { app.add("me", clean); takeMe(); return null; }
      if (CANCEL.test(clean) && (app.state()?.origin || app.state()?.destination)) { app.cancel(); return null; }
      if (MISSED.test(clean) && app.state()?.journey) { missed(clean); return null; }
      const want = parseLeaveBy(clean, Date.now());
      if (!want || !(want.to || app.state()?.journey)) return clean;
      arrival = want.arrival; spare = DEFAULT_SPARE;
      if (!want.to) { app.add("me", clean); finishLeave(app.state()); return null; }
      return want.from ? `From ${want.from} to ${want.to}` : `Take me to ${want.to}`;
    },
    /** The trip was cancelled on the page. Its reminder goes too, and the server starts over. */
    cancelled(s) {
      owed = ["Start over"]; arrival = null;
      if (leave && s && leave.origin === s.origin && leave.destination === s.destination) { leave = null; keep(); drawLeave(); }
    },
    /** After the reply to a question has been shown. */
    answered() { finishLeave(app.state()); },
    /** Adds the cards to a journey that was just drawn. */
    drawn(box, s) {
      near.hidden = !(s.destination && !s.origin);
      $("drop").hidden = !!s.journey || !(s.destination || s.origin);
      if (!s.destination && !s.origin) arrival = null;
      const j = s.journey, key = j ? JSON.stringify([s.origin, s.destination, j.legs]) : "";
      if (key !== trip) { trip = key; memory = startGuard(); message = ""; if (watch !== null && !j) guardOff(); }
      if (!j) return;
      if (s.step >= j.legs.length && watch !== null) guardOff();
      // Another option for the same trip changes the time to leave.
      if (leave && !s.step && leave.origin === s.origin && leave.destination === s.destination && leave.minutes !== j.minutes) { leave = { ...leave, minutes: j.minutes }; sent = new Set(); keep(); drawLeave(); }
      if (!when.value || new Date(when.value) < Date.now()) when.value = local(Math.ceil((Date.now() + (j.minutes + 60) * 60000) / 900000) * 900000);
      when.min = local(Date.now());
      drawPlanB(s); drawGuard();
      guard.hidden = s.step >= j.legs.length; leaveCard.hidden = s.step > 0;
      box.append(leaveCard, plan, guard);
    },
  };
}
