// A schematic poster map. Positions are drawn for clarity, not to scale.
const NS = "http://www.w3.org/2000/svg";
const S = (tag, attrs = {}, ...kids) => { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); n.append(...kids); return n; };
// id: [x, y, label, side the label sits on, shown when zoomed out on a phone]
const STOPS = {
  abudhabi: [30, 790, "Abu Dhabi", "r", 1], ibnbattuta: [90, 730, "Ibn Battuta", "l"], jabalali: [140, 680, "Jabal Ali", "l"], expo: [200, 740, "Expo 2020", "r", 1],
  dmcc: [170, 650, "DMCC", "l"], sobha: [200, 620, "Sobha Realty", "l"], internetcity: [230, 590, "Internet City", "l"], mashreq: [260, 560, "Mashreq", "l"],
  moe: [290, 530, "Mall of the Emirates", "l"], equiti: [320, 500, "Equiti", "l"], onpassive: [350, 470, "Onpassive", "l"], businessbay: [380, 440, "Business Bay", "l"],
  burjkhalifa: [410, 410, "Burj Khalifa", "l"], difc: [440, 380, "Financial Centre", "l"], towers: [470, 350, "Emirates Towers", "l"], wtc: [500, 320, "Trade Centre", "l"],
  max: [530, 290, "Max", "l"], adcb: [560, 260, "ADCB", "l"], burjuman: [590, 230, "BurJuman", "br"], union: [730, 230, "Union", "r", 1],
  rigga: [760, 260, "Al Rigga", "r"], dcc: [790, 290, "Deira City Centre", "r"], ggico: [820, 320, "GGICO", "r"], t1: [850, 350, "Airport T1", "r"], t3: [880, 380, "Airport T3", "r", 1],
  emirates: [910, 410, "Emirates", "r"], centrepoint: [940, 440, "Centrepoint", "r", 1], fahidi: [590, 190, "Al Fahidi", "r"], ghubaiba: [590, 150, "Al Ghubaiba", "l", 1],
  alras: [630, 110, "Al Ras", "tl"], goldsouq: [700, 110, "Gold Souq", "t"], baniyas: [730, 140, "Baniyas", "r"], salahdin: [765, 195, "Salah Al Din", "r"],
  abubaker: [795, 165, "Abu Baker", "r"], abuhail: [825, 135, "Abu Hail", "r"], qiyadah: [855, 105, "Al Qiyadah", "r"], stadium: [885, 75, "Stadium", "tr"],
  nahda: [950, 110, "Al Nahda", "r"], freezone: [950, 145, "Airport Free Zone", "r"], qusais: [950, 180, "Al Qusais", "r"], etisalat: [950, 215, "e&", "b"],
  oudmetha: [590, 290, "Oud Metha", "r"], healthcare: [620, 330, "Healthcare City", "r"], jadaf: [650, 360, "Al Jadaf", "r"], creek: [680, 390, "Creek", "r"],
  dubaimall: [470, 470, "Dubai Mall", "b", 1], jubail: [815, -20, "Sharjah, Al Jubail", "t", 1], muwaileh: [1060, 215, "Muwaileh", "b"],
};
// Stations that can be chosen by touch or keyboard. They are spaced for 48 px targets.
const PICKABLE = new Set(["jubail", "muwaileh", "etisalat", "abuhail", "dcc", "union", "burjuman", "ghubaiba", "dubaimall", "moe", "ibnbattuta", "expo", "t3", "abudhabi", "creek"]);
const RED = "expo jabalali dmcc sobha internetcity mashreq moe equiti onpassive businessbay burjkhalifa difc towers wtc max adcb burjuman union rigga dcc ggico t1 t3 emirates centrepoint";
// Stops by id, bends as points.
const LINES = {
  E306: ["bus", "jubail", [600, -20], [590, -10], "ghubaiba"], E303: ["bus", "jubail", [750, -20], [745, -15], [745, 215], "union"],
  E307: ["bus", "jubail", [790, -20], "dcc"], E307A: ["bus", "jubail", [825, -20], "abuhail"], E308: ["bus", "jubail", [885, -20], "stadium"],
  E315: ["bus", "muwaileh", "etisalat"], E101: ["bus", "ibnbattuta", "abudhabi"], 29: ["bus", "ghubaiba", [540, 200], [540, 400], "dubaimall"], F13: ["bus", "burjkhalifa", "dubaimall"],
  "RED-I": ["red", "ibnbattuta", ...RED.split(" ").slice(1)], "RED-E": ["red", ...RED.split(" ")],
  GREEN: ["green", "etisalat", "qusais", "freezone", "nahda", [915, 75], "stadium", "qiyadah", "abuhail", "abubaker", "salahdin", "union", "baniyas", "goldsouq", "alras", "ghubaiba", "fahidi", "burjuman", "oudmetha", "healthcare", "jadaf", "creek"],
};
const at = (p) => (typeof p === "string" ? STOPS[p].slice(0, 2) : p);
function route(points) {                      // a line with softened corners
  const p = points.map(at);
  let d = `M${p[0]}`;
  for (let i = 1; i < p.length - 1; i++) {
    const [a, b, c] = [p[i - 1], p[i], p[i + 1]], la = Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, lc = Math.hypot(c[0] - b[0], c[1] - b[1]) || 1;
    const r = Math.min(12, la / 2, lc / 2), q = (z, l) => [b[0] + (z[0] - b[0]) / l * r, b[1] + (z[1] - b[1]) / l * r];
    d += `L${q(a, la)}Q${b} ${q(c, lc)}`;
  }
  return d + `L${p[p.length - 1]}`;
}
const SCENE = `
<path class="shoal" d="M-3000 3500 -110 610 380 120 540 0 700-160 3000-2460 3000 4000-3000 4000z"/>
<path class="land" d="M-3000 3580 -60 640 60 520 130 455 430 155Q480 105 535 88L560 78 600 78 770-90 3000-2320 3000 4000-3000 4000z"/>
<path class="dune1" d="M-3000 1000C-900 960-100 900 250 800S620 610 860 600 1250 520 1500 380 2400 240 3000 200V4000H-3000z"/>
<path class="dune2" d="M-3000 1200C-600 1120 150 960 480 850S800 740 960 740 1240 660 1500 520 2400 420 3000 400V4000H-3000z"/>
<path class="dune3" d="M-3000 1400C-300 1240 400 1060 720 930S1040 820 1200 810 1500 700 1800 640 2600 600 3000 600V4000H-3000z"/>
<path class="creek" d="M500 10Q650 70 660 150V245Q662 275 700 305L770 375Q800 405 800 440"/><ellipse class="water" cx="802" cy="452" rx="40" ry="24"/>
<g class="palm" transform="translate(48 420) rotate(-45)"><path d="M0 95V-32M0 40Q-14 18-34 24M0 40Q14 18 34 24M0 22Q-16-2-42 4M0 22Q16-2 42 4M0 2Q-14-22-38-18M0 2Q14-22 38-18M0-16Q-10-38-26-38M0-16Q10-38 26-38"/><path d="M-56 40A60 60 0 1 1 56 40"/></g>
<g class="isles"><circle cx="205" cy="190" r="6"/><circle cx="222" cy="180" r="4"/><circle cx="216" cy="202" r="5"/><circle cx="234" cy="195" r="6"/><circle cx="196" cy="174" r="4"/><circle cx="244" cy="178" r="4"/><circle cx="230" cy="212" r="4"/><circle cx="212" cy="164" r="4"/></g>
<g transform="translate(330 60)"><path class="wake" d="M-60 33H64M-30 43H44"/><path class="sail" d="M-3-52Q34-24 32 14L-3 18z"/><path class="sail2" d="M-7-34Q-30-8-30 14L-7 17z"/><path class="hull" d="M-44 20Q0 30 48 14L36 34H-30z"/></g>
<g transform="translate(150 470)"><path class="lit" d="M0 0V-58Q26-30 28 0z"/><path class="shade" d="M0 0V-58Q7-30 6 0z"/></g>
<g transform="translate(596 620)"><path class="far" d="M-92 0V-52H-74V0M-68 0V-74L-52-84V0M44 0V-66H62V0M68 0V-48L86-58V0M92 0V-34H108V0"/><path class="lit" d="M-22 0V-62H-14V-104H-7V-146H-2L0-196 2-146H7V-118H14V-78H22V0z"/><path class="shade" d="M0-196 2-146H7V-118H14V-78H22V0H4z"/></g>
<g transform="translate(975 -14)"><path class="lit" d="M-34 0V-22H-26Q-28-44 0-58 28-44 26-22H34V0z"/><path class="shade" d="M0-58Q28-44 26-22H34V0H8z"/><path class="lit" d="M46 0V-62L50-74 54-62V0z"/></g>`;

export class TransitMap {
  constructor(svg, onPick) {
    this.svg = svg; this.route = null;
    this.world = S("g", { id: "world" });
    const scene = S("g", { class: "scene", "aria-hidden": "true" }); scene.innerHTML = SCENE;       // fixed drawing, no user text
    this.lines = S("g", { class: "lines", "aria-hidden": "true" }); this.trip = S("g", { class: "trip", "aria-hidden": "true" });
    this.stops = S("g", { class: "stops" }); this.pins = S("g", { "aria-hidden": "true" });
    for (const [id, [kind, ...pts]] of Object.entries(LINES)) this.lines.append(S("path", { d: route(pts), class: kind }));
    this.nodes = {};
    for (const [id, [x, y, name, side, major]] of Object.entries(STOPS)) {
      const dx = { l: -1, r: 1, tl: -1, tr: 0.9, br: 0.7 }[side] || 0, dy = { t: -1, b: 1, tl: -0.8, tr: -0.7, br: 0.9 }[side] || 0;
      const label = S("text", { "text-anchor": dx < 0 ? "end" : dx ? "start" : "middle" }); label.textContent = name;
      const pick = PICKABLE.has(id);
      const g = S("g", { class: `stop${major ? " major" : ""}${pick ? " pick" : ""}` }, S("circle", { class: "hit", r: pick ? 24 : 10 }), S("circle", { class: "dot", r: 5 }), label);
      g.dataset.dx = dx; g.dataset.dy = dy; g.setAttribute("transform", `translate(${x} ${y})`);
      const choose = () => onPick(name.replace("Sharjah, ", ""), id);
      if (pick) {
        g.setAttribute("role", "button"); g.setAttribute("tabindex", "0");
        g.setAttribute("aria-label", `Set ${name.replace("Sharjah, ", "")} as a station`);
        g.onclick = choose;
        g.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(); } };
      } else {
        g.setAttribute("aria-hidden", "true");
      }
      this.stops.append(this.nodes[id] = g);
    }
    this.world.append(scene, this.lines, this.trip, this.stops, this.pins); svg.append(this.world);
    new ResizeObserver(() => this.frame()).observe(svg);
  }
  // Fits the interesting part into the space that no panel covers.
  frame() {
    const { width: W, height: H } = this.svg.getBoundingClientRect(); if (!W) return;
    const c = getComputedStyle(this.svg), v = (n) => parseFloat(c.getPropertyValue(n)) || 0;
    const L = v("--l"), R = W - v(this.route ? "--r" : "--r0"), T = v("--t"), B = H - v("--b");
    const [x0, y0, x1, y1] = this.route || [-10, -70, 1200, 810];
    const [mx, my] = this.route ? [Math.min(120, Math.max(84, W * 0.28)), 38] : [0, 0];      // room for labels, in pixels
    const k = Math.min((R - L - 2 * mx) / (x1 - x0), (B - T - 2 * my) / (y1 - y0), 1.8);
    const x = (L + R) / 2 - k * (x0 + x1) / 2, y = (T + B) / 2 - k * (y0 + y1) / 2;
    if (!this.ready) { this.ready = true; this.world.style.transition = "none"; setTimeout(() => (this.world.style.transition = ""), 100); }
    const transform = `translate(${x}px,${y}px) scale(${k})`;
    if (this.lastTransform && this.lastTransform !== transform) {
      // Station taps pause for the move, so every active target is always at least 48 px.
      this.svg.classList.add("moving");
      clearTimeout(this.moveTimer);
      this.moveTimer = setTimeout(() => this.svg.classList.remove("moving"), matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 1150);
    }
    this.lastTransform = transform;
    this.world.style.transform = transform;
    this.svg.classList.toggle("tiny", k < 0.62);
    this.svg.style.setProperty("--k", k);
    const px = Math.min(1.25, Math.max(1, 1 / k * 0.8));
    const hit = Math.max(24, 24 / k);                       // 24 px radius on screen, at every zoom
    for (const g of Object.values(this.nodes)) {
      const t = g.lastChild, off = 11 * px;
      t.setAttribute("x", g.dataset.dx * off); t.setAttribute("y", g.dataset.dy * (g.dataset.dy > 0 ? 24 * px : 13) + (+g.dataset.dy ? 0 : 5));
      if (g.classList.contains("pick")) g.firstChild.setAttribute("r", hit);
    }
  }
  show(journey, step) {
    const key = JSON.stringify(journey?.legs || null), fresh = key !== this.key;
    this.key = key;
    this.svg.classList.toggle("on", !!journey);
    if (!fresh) { if (journey && this.train) this.mark(step); return; }
    this.trip.replaceChildren(); this.pins.replaceChildren(); this.parts = []; this.train = null;
    for (const g of Object.values(this.nodes)) g.classList.remove("used", "end");
    this.route = null;
    if (!journey) return this.frame();
    const pts = []; let last = null, wait = 0;
    const use = (id) => { if (this.nodes[id]) this.nodes[id].classList.add("used"); pts.push(at(id)); last = id; };
    journey.legs.forEach((l, i) => {
      if (l.kind === "ride") {
        const [kind, ...all] = LINES[l.line]; let a = all.indexOf(l.start_id), b = all.indexOf(l.end_id), part = all.slice(Math.min(a, b), Math.max(a, b) + 1);
        if (a > b) part.reverse();
        const d = route(part), case_ = S("path", { d, class: "case" }), p = S("path", { d, class: kind });
        this.trip.append(case_, p);
        const len = p.getTotalLength(), dur = Math.min(1.4, 0.35 + len / 500);
        for (const n of [case_, p]) { n.style.cssText = `--len:${len};animation:draw ${dur}s ${wait}s cubic-bezier(.5,0,.3,1) backwards`; }
        wait += dur * 0.85; this.parts[i] = p; part.map(at).forEach((q) => pts.push(q));
        use(l.start_id); use(l.end_id);
      } else if (l.kind === "visit") this.pin(last || journey.legs.find((x) => x.start_id)?.start_id, l.start, pts);
      else if (l.kind === "walk" && l.start_id && l.end_id) {
        this.trip.append(S("path", { d: `M${at(l.start_id)}L${at(l.end_id)}`, class: "walk" })); use(l.start_id); use(l.end_id);
      } else if (l.kind === "walk" && i === journey.legs.length - 1) this.pin(l.start_id || last, l.end, pts);
    });
    const ends = journey.legs.filter((l) => l.kind === "ride");
    if (ends.length) {
      if (this.nodes[ends[0].start_id]) this.nodes[ends[0].start_id].classList.add("end");
      if (this.nodes[ends.at(-1).end_id]) this.nodes[ends.at(-1).end_id].classList.add("end");
    }
    this.train = S("circle", { class: "train", r: 8 }); this.trip.append(this.train);
    if (pts.length) {
      const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
      this.route = [Math.min(...xs), Math.min(...ys), Math.max(...xs) + 1, Math.max(...ys) + 1];
    }
    this.frame(); this.mark(step);
  }
  pin(id, name, pts) {
    if (!id || !this.nodes[id]) return;
    const [x, y] = at(id), t = S("text", { x: -34, y: -29, "text-anchor": "end" }); t.textContent = name;
    this.pins.append(S("g", { class: "pin", transform: `translate(${x} ${y})` }, S("path", { class: "stem", d: "M-5-5-22-24" }), S("circle", { cx: -22, cy: -34, r: 9 }), t));
    pts.push([x - 60, y - 50]);
  }
  mark(step) {
    cancelAnimationFrame(this.raf);
    this.parts.forEach((p, i) => p?.classList.toggle("past", i < step));
    const p = this.parts.slice(step).find(Boolean);
    if (this.train) this.train.style.display = p ? "" : "none";
    if (!p) return;
    const len = p.getTotalLength(), still = matchMedia("(prefers-reduced-motion: reduce)").matches, t0 = performance.now();
    const go = (t) => {
      const q = p.getPointAtLength(still ? 0 : len * Math.min(1, ((t - t0) % 5200) / 4400));
      this.train.setAttribute("cx", q.x); this.train.setAttribute("cy", q.y);
      if (!still) this.raf = requestAnimationFrame(go);
    };
    go(t0);
  }
}
