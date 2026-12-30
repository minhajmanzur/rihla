import { glyph } from "./logos.js?v=7";
import { EMIRATES, PLATE_H, plate, plateWidth } from "./emirates.js?v=7";
// A schematic poster map. Positions are drawn for clarity, not to scale.
const NS = "http://www.w3.org/2000/svg";
const S = (tag, attrs = {}, ...kids) => { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); n.append(...kids); return n; };
// id: [x, y, label, side the label sits on, shown when zoomed out on a phone]
const STOPS = {
  abudhabi: [-200, 880, "Abu Dhabi", "t", 1], ibnbattuta: [80, 740, "Ibn Battuta", "l"], energy: [50, 770, "Energy", "l"], danube: [20, 800, "Danube", "l"], lifepharmacy: [-10, 830, "Life Pharmacy", "l"],
  gardens: [140, 740, "The Gardens", "r"], discovery: [170, 770, "Discovery Gardens", "r"], furjan: [200, 800, "Al Furjan", "r"], jge: [230, 830, "Jumeirah Golf Estates", "r"], dip: [260, 860, "Investment Park", "r"], expo: [290, 890, "Expo 2020", "r"],
  nationalpaints: [110, 710, "National Paints", "l"], dmcc: [140, 680, "DMCC", "l"], sobha: [170, 650, "Sobha Realty", "l"], fardan: [200, 620, "Al Fardan Exchange", "l"], internetcity: [230, 590, "Internet City", "l"], insurancemarket: [260, 560, "InsuranceMarket", "l"],
  moe: [290, 530, "Mall of the Emirates", "l"], equiti: [320, 500, "Equiti", "l"], garmin: [350, 470, "Garmin", "l"], businessbay: [380, 440, "Business Bay", "l"],
  burjkhalifa: [410, 410, "Burj Khalifa", "l"], difc: [440, 380, "Financial Centre", "l"], towers: [470, 350, "Emirates Towers", "l"], wtc: [500, 320, "Trade Centre", "l"],
  max: [530, 290, "Max", "l"], adcb: [560, 260, "ADCB", "l"], burjuman: [590, 230, "BurJuman", "br"], union: [730, 230, "Union", "r", 1],
  rigga: [760, 260, "Al Rigga", "r"], dcc: [790, 290, "Deira City Centre", "r"], ggico: [820, 320, "Al Garhoud", "r"], t1: [850, 350, "Airport T1", "r"], t3: [880, 380, "Airport T3", "r"],
  emirates: [910, 410, "Emirates", "r"], centrepoint: [940, 440, "Centrepoint", "r", 1], sharafdg: [590, 190, "Sharaf DG", "r"], ghubaiba: [590, 150, "Al Ghubaiba", "l", 1],
  alras: [630, 110, "Al Ras", "tl"], goldsouq: [700, 110, "Gold Souq", "t"], baniyas: [730, 140, "Baniyas", "r"], salahdin: [765, 195, "Salah Al Din", "r"],
  abubaker: [795, 165, "Abu Baker", "r"], abuhail: [825, 135, "Abu Hail", "r"], qiyadah: [855, 105, "Al Qiyadah", "r"], stadium: [885, 75, "Stadium", "tr"],
  nahda: [980, 110, "Al Nahda", "r"], freezone: [980, 145, "Airport Free Zone", "r"], qusais: [980, 180, "Al Qusais", "r"], etisalat: [980, 215, "e&", "b"],
  oudmetha: [590, 290, "Oud Metha", "r"], healthcare: [620, 330, "Healthcare City", "r"], jadaf: [650, 360, "Al Jadaf", "r"], creek: [680, 390, "Creek", "r"],
  satwabus: [400, 265, "Satwa Bus Station", "l"], jafiliyabus: [450, 235, "Jafiliya Bus Station", "l"], karamabus: [500, 205, "Karama Bus Station", "l"], oudmethabus: [555, 335, "Oud Metha Bus", "b"],
  dubaimall: [470, 470, "Dubai Mall", "b", 1], jubail: [815, -20, "Sharjah, Al Jubail", "t", 1], muwaileh: [1060, 215, "Muwaileh", "b"],
  ajman: [920, -140, "Ajman", "t", 1], rak: [1180, -260, "Ras Al Khaimah", "l", 1], nakheelrak: [1240, -320, "Al Nakheel, RAK", "t"], fujairah: [1340, 20, "Fujairah", "t", 1], alain: [740, 840, "Al Ain", "r", 1],
  dxbrail: [150, 870, "Dubai Etihad Rail", "b"], adrail: [-40, 930, "Abu Dhabi Etihad Rail", "b"], mzayedrail: [-180, 930, "Madinat Zayed", "t"], liwarail: [-270, 930, "Liwa", "b"],
  dhaidrail: [1230, 330, "Al Dhaid Etihad Rail", "l"], fujrail: [1340, 220, "Fujairah Etihad Rail", "b"],
};
const RED = "nationalpaints dmcc sobha fardan internetcity insurancemarket moe equiti garmin businessbay burjkhalifa difc towers wtc max adcb burjuman union rigga dcc ggico t1 t3 emirates centrepoint".split(" ");
// Stops by id, bends as points.
const LINES = {
  E306: ["bus", "jubail", [600, -20], [590, -10], "ghubaiba"], E303: ["bus", "jubail", [750, -20], [745, -15], [745, 215], "union"],
  E307: ["bus", "jubail", [790, -20], "dcc"], E307A: ["bus", "jubail", [825, -20], "abuhail"], E308: ["bus", "jubail", [885, -20], "stadium"],
  E315: ["bus", "muwaileh", "etisalat"], F13: ["bus", "burjkhalifa", "dubaimall"],
  // Dubai city buses run beside the metro, so they are only drawn when a journey uses them.
  8: ["city", "ghubaiba", [500, 150], [30, 620], [30, 690], "ibnbattuta"], 9: ["city", "ghubaiba", [520, 150], [350, 320], "businessbay"], 22: ["city", "dcc", "stadium"],
  "21B": ["city", "ghubaiba", "sharafdg", "burjuman", "adcb", "max", "wtc", "towers"], 27: ["city", "union", "dcc", [790, 470], "dubaimall"], 28: ["city", "oudmethabus", "adcb", [540, 420], "dubaimall"],
  29: ["city", "ghubaiba", "sharafdg", "burjuman", "adcb", "towers", [510, 430], "dubaimall"], "32C": ["city", "jafiliyabus", [700, 440], "emirates"], 33: ["city", "karamabus", "dcc", "emirates"],
  81: ["city", "moe", "insurancemarket", [330, 610], "dubaimall"], 83: ["city", "fardan", "max", "sharafdg", "ghubaiba"], 88: ["city", "dcc", "adcb", "max", "garmin"], 91: ["city", "ghubaiba", "sharafdg", [500, 280], "businessbay"],
  93: ["city", "moe", "satwabus", "ghubaiba"], C01: ["city", "t3", "union", "sharafdg", "satwabus"], C03: ["city", "abuhail", "sharafdg", "burjuman", "karamabus"], C09: ["city", "satwabus", "ghubaiba", "alras", "union", "rigga", "abuhail", "qiyadah"],
  C18: ["city", "oudmethabus", "oudmetha", "burjuman", "sharafdg", "stadium"], X02: ["city", "union", "sharafdg", "satwabus"], X23: ["city", "ghubaiba", "sharafdg", "burjuman", "oudmetha"], X92: ["city", "ghubaiba", [470, 230], "max"],
  E101: ["bus", "ibnbattuta", [-10, 740], [-150, 880], "abudhabi"], E100: ["bus", "ghubaiba", [500, 150], [-110, 760], [-200, 850], "abudhabi"],
  E201: ["bus", "ghubaiba", [540, 200], [540, 640], "alain"], CX90: ["bus", "abudhabi", [-120, 985], [595, 985], "alain"], MR1: ["bus", "abudhabi", "adrail"],
  E400: ["bus", "union", [752, 208], [752, -2], [890, -140], "ajman"], E411: ["bus", "etisalat", [1040, 155], [1040, -20], "ajman"], 112: ["bus", "jubail", [840, -60], "ajman"],
  E700: ["bus", "etisalat", [1015, 250], [1110, 250], "fujairah"], 116: ["bus", "jubail", [1300, -20], "fujairah"],
  115: ["bus", "jubail", [865, -70], [990, -70], "rak"], "RAK-SHJ": ["bus", "rak", [990, -70], [865, -70], "jubail"], "RAK-AJM": ["bus", "rak", [1060, -140], "ajman"],
  "RAK-DXB": ["bus", "rak", [1090, -170], [905, -170], [743, -8], [743, 217], "union"], "RAK-ORANGE": ["bus", "rak", "nakheelrak"],
  117: ["bus", "jubail", [840, -20], [1150, 20], [1150, 560], [750, 960], [-120, 960], "abudhabi"], "AJM-AUH": ["bus", "ajman", [1150, -100], [1150, 560], [750, 960], [-120, 960], "abudhabi"],
  "RAK-AUH": ["bus", "rak", [1160, -230], [1160, 565], [760, 965], [-125, 965], "abudhabi"],
  "RED-I": ["red", "lifepharmacy", "danube", "energy", "ibnbattuta", ...RED], "RED-E": ["red", "expo", "dip", "jge", "furjan", "discovery", "gardens", ...RED],
  GREEN: ["green", "etisalat", "qusais", "freezone", "nahda", [945, 75], "stadium", "qiyadah", "abuhail", "abubaker", "salahdin", "union", "baniyas", "goldsouq", "alras", "ghubaiba", "sharafdg", "burjuman", "oudmetha", "healthcare", "jadaf", "creek"],
  "ER-LIW": ["rail", "liwarail", "mzayedrail", "adrail"], "ER-DXB": ["rail", "adrail", [90, 930], "dxbrail"], "ER-FUJ": ["rail", "adrail", [830, 930], [1230, 530], "dhaidrail", "fujrail"],
};
const STILL = matchMedia("(prefers-reduced-motion: reduce)");
const WORLD = [-330, -355, 1410, 1000], MAX_ZOOM = 3;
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
<path class="shoal" d="M2990-2450 12000-11460V12000H2990z"/>
<path class="shoal" d="M-3000 3500 -110 610 380 120 540 0 700-160 3000-2460 3000 4000-3000 4000z"/>
<path class="land" d="M-3000 3580 -60 640 60 520 130 455 430 155Q480 105 535 88L560 78 600 78 770-90 3000-2320 3000 4000-3000 4000z"/>
<path class="land" d="M2990-2310 12000-11320V12000H2990z"/>
<path class="dune1" d="M2990 200H12000V12000H2990z"/><path class="dune2" d="M2990 400H12000V12000H2990z"/><path class="dune3" d="M2990 600H12000V12000H-9000V3990H2990z"/>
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
    this.svg = svg; this.route = null; this.view = null; this.onPick = onPick;      // view: set once the traveller zooms or drags
    this.world = S("g", { id: "world" });
    const scene = S("g", { class: "scene", "aria-hidden": "true" }); scene.innerHTML = SCENE;       // fixed drawing, no user text
    this.lines = S("g", { class: "lines", "aria-hidden": "true" }); this.trip = S("g", { class: "trip", "aria-hidden": "true" });
    this.stops = S("g", { class: "stops" }); this.pins = S("g", { "aria-hidden": "true" });
    for (const [id, [kind, ...pts]] of Object.entries(LINES)) if (kind !== "city") this.lines.append(S("path", { d: route(pts), class: kind }));
    this.areas = S("g", { class: "areas", "aria-hidden": "true" }); this.plates = S("g", { class: "plates" });
    for (const [id, e] of Object.entries(EMIRATES)) {
      this.areas.append(S("path", { class: `area ${id}`, d: e.area }));
      const g = S("g", { role: "button", tabindex: "0", "aria-label": `Show ${e.name} on the map` }, plate(id)); g.dataset.emirate = id;
      g.addEventListener("keydown", (k) => { if (k.key === "Enter" || k.key === " ") { k.preventDefault(); this.visit(id); } });
      g.addEventListener("click", (c) => { if (!c.detail) { c.stopPropagation(); this.visit(id); } });
      this.plates.append(g);
    }
    this.nodes = {};
    for (const [id, [x, y, name, side, major]] of Object.entries(STOPS)) {
      const dx = { l: -1, r: 1, tl: -1, tr: 0.9, br: 0.7 }[side] || 0, dy = { t: -1, b: 1, tl: -0.8, tr: -0.7, br: 0.9 }[side] || 0;
      const label = S("text", { "text-anchor": dx < 0 ? "end" : dx ? "start" : "middle" }); label.textContent = name;
      const g = S("g", { class: `stop pick${major ? " major" : ""}`, role: "button", tabindex: "-1", "aria-label": `Set ${name.replace("Sharjah, ", "")} as a station` }, S("circle", { class: "dot", r: 5 }), label);
      g.dataset.dx = dx; g.dataset.dy = dy; g.setAttribute("transform", `translate(${x} ${y})`);
      g.onclick = (e) => { if (!e.detail) { e.stopPropagation(); onPick(id); } };        // screen readers click without a position
      this.stops.append(this.nodes[id] = g);
    }
    this.world.append(scene, this.areas, this.plates, this.lines, this.trip, this.stops, this.pins); svg.append(this.world);
    this.keys(); this.gestures();
    let size = [0, 0];
    new ResizeObserver(([e]) => {
      const { width: w, height: h } = e.contentRect, same = w === size[0] && Math.abs(h - size[1]) < 120;
      this.box = null;
      if (same && this.view) return;             // a phone's address bar sliding away must not undo a zoom
      size = [w, h]; this.view = null; this.sized = 0; this.frame(false); this.settle();
    }).observe(svg);
    this.seen = true;
    new IntersectionObserver(([e]) => { this.seen = e.isIntersecting; }).observe(svg);
  }
  // One Tab stop for the whole map. The arrow keys then move to the nearest station in that direction.
  keys() {
    this.nodes.union.setAttribute("tabindex", "0");
    this.stops.addEventListener("keydown", (e) => {
      const id = Object.keys(this.nodes).find((k) => this.nodes[k] === e.target); if (!id) return;
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); return this.onPick(id); }
      const dir = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]; if (!dir) return;
      e.preventDefault();
      const [x, y] = at(id); let best = null, score = Infinity;
      for (const k in this.nodes) {
        const dx = at(k)[0] - x, dy = at(k)[1] - y, along = dx * dir[0] + dy * dir[1], off = Math.abs(dx * dir[1]) + Math.abs(dy * dir[0]);
        if (along > 0 && off <= along * 1.01 && along + off * 1.5 < score) { score = along + off * 1.5; best = k; }
      }
      if (!best) return;
      e.target.setAttribute("tabindex", "-1"); this.nodes[best].setAttribute("tabindex", "0"); this.nodes[best].focus({ preventScroll: true });
      const [sx, sy] = this.toScreen(at(best)), b = this.free();
      if (sx < b.L || sx > b.R || sy < b.T || sy > b.B) this.zoom(1, (b.L + b.R) / 2, (b.T + b.B) / 2, (b.L + b.R) / 2 - sx, (b.T + b.B) / 2 - sy);
    });
  }
  toScreen([x, y]) { return [this.now.x + this.now.k * x, this.now.y + this.now.k * y]; }
  free() {                                     // the part of the map no panel covers, in pixels
    if (!this.box) {                           // measured once per size, not on every finger movement
      const { width: W, height: H } = this.svg.getBoundingClientRect(), c = getComputedStyle(this.svg), v = (n) => parseFloat(c.getPropertyValue(n)) || 0;
      this.box = { W, H, l: v("--l"), r: v("--r"), r0: v("--r0"), t: v("--t"), b: v("--b") };
    }
    const { W, H, l, r, r0, t, b } = this.box;
    return { W, H, L: l, R: W - (this.route ? r : r0), T: t, B: H - b };
  }
  // Scales around a point on screen, then shifts. Keeps some of the network in sight.
  zoom(by, px, py, dx = 0, dy = 0, smooth = true) {
    const o = smooth ? this.goal : this.now, k = Math.min(MAX_ZOOM, Math.max(Math.min(this.least, o.k), o.k * by)), b = this.free();
    const keep = (t, lo, hi, a, z) => Math.min(z - 60 - k * lo, Math.max(a + 60 - k * hi, t));
    this.view = { k, x: keep(px - (px - o.x) * k / o.k + dx, WORLD[0], WORLD[2], b.L, b.R), y: keep(py - (py - o.y) * k / o.k + dy, WORLD[1], WORLD[3], b.T, b.B) };
    this.frame(smooth);
  }
  // Fills the free space with one emirate.
  visit(id) {
    const [x0, y0, x1, y1] = EMIRATES[id].box, { L, R, T, B } = this.free(), mx = Math.min(90, (R - L) * 0.16), my = 34;
    const k = Math.min(MAX_ZOOM * 0.8, (R - L - 2 * mx) / (x1 - x0), (B - T - 2 * my) / (y1 - y0));
    this.view = { k, x: (L + R) / 2 - k * (x0 + x1) / 2, y: (T + B) / 2 - k * (y0 + y1) / 2 };
    this.frame(); this.onVisit?.(id);
  }
  step(by) { const b = this.free(); this.zoom(by, (b.L + b.R) / 2, (b.T + b.B) / 2); }
  whole() { this.view = null; const r = this.route; this.route = null; this.frame(); this.route = r; if (r) this.view = { ...this.goal }; }
  // The stations nearest a point on screen, closest first, as [distance in pixels, id].
  nearest(px, py) {
    return Object.keys(this.nodes).map((id) => { const [x, y] = this.toScreen(at(id)); return [Math.hypot(x - px, y - py), id]; }).sort((a, b) => a[0] - b[0]);
  }
  tap(px, py) {
    const [a, b] = this.nearest(px, py);
    if (a[0] > 30) return;
    // Two stations equally close to a fingertip: come closer rather than guess.
    if (b[0] - a[0] < 9 && this.now.k < MAX_ZOOM * 0.9) return this.zoom(Math.max(2.2, 0.95 / this.now.k), px, py);
    this.onPick(a[1]);
  }
  gestures() {
    const svg = this.svg; let moved = 0, held = null, drag = [0, 0], speed = [0, 0], when = 0, two = null, next = null, due = 0;
    const spot = (e) => { const b = svg.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
    // Fingers report more often than the screen refreshes, so movements are gathered and drawn once per frame.
    const draw = () => {
      due = 0;
      if (next && two) {
        this.zoom(next.gap / two.gap, two.x, two.y, next.x - two.x, next.y - two.y, false); two = next; next = null;
      } else if (drag[0] || drag[1]) { this.zoom(1, 0, 0, ...drag, false); drag = [0, 0]; }
    };
    const soon = () => { due ||= requestAnimationFrame(draw); };
    const flush = () => { if (due) { cancelAnimationFrame(due); draw(); } };
    svg.addEventListener("pointerdown", (e) => {
      if (!e.isPrimary) return;
      moved = 0; speed = [0, 0]; held = { id: e.pointerId, at: spot(e) }; when = e.timeStamp;
      if (this.glide) { cancelAnimationFrame(this.glide); this.glide = 0; this.settle(); moved = 8; }      // a touch stops the map
    });
    svg.addEventListener("pointermove", (e) => {
      const q = spot(e);
      if (!held) {
        if (e.pointerType === "touch") return;
        const [d, id] = this.nearest(...q)[0], over = d <= 30 ? this.nodes[id] : null;
        if (over !== this.over) { this.over?.classList.remove("near"); over?.classList.add("near"); this.over = over; svg.style.cursor = over ? "pointer" : ""; }
        return;
      }
      if (e.pointerId !== held.id) return;
      const dx = q[0] - held.at[0], dy = q[1] - held.at[1], ms = Math.max(1, e.timeStamp - when);
      held.at = q; when = e.timeStamp; moved += Math.hypot(dx, dy);
      if (two || moved < 8) return;
      if (!svg.hasPointerCapture(e.pointerId)) svg.setPointerCapture(e.pointerId);
      drag[0] += dx; drag[1] += dy; speed = [speed[0] * 0.6 + dx / ms * 0.4, speed[1] * 0.6 + dy / ms * 0.4];
      soon();
    });
    for (const n of ["pointerup", "pointercancel"]) svg.addEventListener(n, (e) => {
      if (e.pointerId !== held?.id) return;
      held = null; flush();
      const fast = Math.hypot(...speed) > 0.25 && e.timeStamp - when < 60;
      if (n === "pointerup" && e.pointerType === "touch" && fast && !two && !STILL.matches) this.coast(speed); else if (moved >= 8) this.settle();
    });
    // Pinching uses touch events: only they can stop the browser from taking the fingers for page scrolling.
    const pair = (e) => {
      const b = svg.getBoundingClientRect(), [f, g] = e.touches;
      return { x: (f.clientX + g.clientX) / 2 - b.left, y: (f.clientY + g.clientY) / 2 - b.top, gap: Math.max(12, Math.hypot(f.clientX - g.clientX, f.clientY - g.clientY)) };
    };
    svg.addEventListener("touchstart", (e) => {
      if (e.touches.length !== 2) return;
      if (e.cancelable) e.preventDefault();
      flush(); moved = 8; speed = [0, 0]; two = pair(e); next = null;
    }, { passive: false });
    svg.addEventListener("touchmove", (e) => {
      if (!two || e.touches.length < 2) return;
      if (e.cancelable) e.preventDefault();
      next = pair(e); soon();
    }, { passive: false });
    for (const n of ["touchend", "touchcancel"]) svg.addEventListener(n, (e) => {
      if (!two || e.touches.length > 1) return;
      flush(); two = next = null; drag = [0, 0]; speed = [0, 0]; this.settle();
    });
    svg.addEventListener("gesturestart", (e) => e.preventDefault());            // Safari's own page zoom
    svg.addEventListener("click", (e) => {
      if (moved >= 8 || !e.detail) return;
      const sign = e.target.closest?.("[data-emirate]");
      if (sign) this.visit(sign.dataset.emirate); else this.tap(...spot(e));
    });
    svg.addEventListener("wheel", (e) => { e.preventDefault(); this.zoom(Math.exp(-Math.max(-60, Math.min(60, e.deltaY)) / 240), ...spot(e), 0, 0, false); }, { passive: false });
  }
  // Fits the interesting part into the space that no panel covers.
  frame(smooth = true) {
    const { W, L, R, T, B } = this.free(); if (!W) return;
    const [x0, y0, x1, y1] = this.route || WORLD;
    const [mx, my] = this.route ? [x1 - x0 > 900 ? 64 : Math.min(120, Math.max(84, W * 0.28)), 38] : [0, 0];      // room for labels, in pixels
    let k = Math.min((R - L - 2 * mx) / (x1 - x0), (B - T - 2 * my) / (y1 - y0), 1.8), x = (L + R) / 2 - k * (x0 + x1) / 2, y = (T + B) / 2 - k * (y0 + y1) / 2;
    this.least = Math.min((R - L) / (WORLD[2] - WORLD[0]), (B - T) / (WORLD[3] - WORLD[1]));
    if (this.view) ({ k, x, y } = this.view);
    this.goal = { k, x, y };
    cancelAnimationFrame(this.tween); cancelAnimationFrame(this.glide); this.tween = this.glide = 0;
    if (!this.now || !smooth || STILL.matches) return this.draw(this.goal, smooth || !this.now);
    // Glide there. The zoom changes by equal ratios, so it feels even all the way.
    const from = this.now, to = this.goal, ms = W < 900 ? 420 : 750, t0 = performance.now(), focus = (a, b, t) => a + (b - a) * t;
    const far = Math.abs(to.k / from.k - 1) > 0.01, px = far ? (to.x - from.x * to.k / from.k) / (1 - to.k / from.k) : 0, py = far ? (to.y - from.y * to.k / from.k) / (1 - to.k / from.k) : 0;
    const go = (now) => {
      const t = Math.min(1, Math.max(0, (now - t0) / ms)), e = 1 - (1 - t) ** 3;
      if (t >= 1) { this.tween = 0; return this.draw(to, true); }
      const k = from.k * (to.k / from.k) ** e;
      this.draw(far ? { k, x: px - (px - from.x) * k / from.k, y: py - (py - from.y) * k / from.k } : { k: focus(from.k, to.k, e), x: focus(from.x, to.x, e), y: focus(from.y, to.y, e) });
      this.tween = requestAnimationFrame(go);
    };
    this.tween = requestAnimationFrame(go);
  }
  // Moving the map is cheap and happens every frame. Resizing the labels is not, so it follows a few times a second.
  draw(v, done = false) {
    this.now = v;
    this.world.setAttribute("transform", `translate(${v.x} ${v.y}) scale(${v.k})`);
    const t = performance.now();
    if (done || (v.k !== this.sized && t - (this.sizedAt || 0) > 110)) { this.sizedAt = t; this.labels(v.k); }
    if (!done && v.k !== this.sized) { clearTimeout(this.later); this.later = setTimeout(() => this.settle(), 140); }
  }
  settle() { if (this.now && this.sized !== this.now.k) this.labels(this.now.k); }
  // Lets the map run on a little after a quick swipe.
  coast([vx, vy]) {
    let last = performance.now();
    const go = (now) => {
      const ms = Math.min(40, now - last), slow = 0.996 ** ms; last = now; vx *= slow; vy *= slow;
      if (Math.hypot(vx, vy) < 0.03) { this.glide = 0; return this.settle(); }
      this.zoom(1, 0, 0, vx * ms, vy * ms, false);
      this.glide = requestAnimationFrame(go);
    };
    this.glide = requestAnimationFrame(go);
  }
  labels(k) {
    if (k === this.sized) return;
    this.sized = k;
    this.svg.classList.toggle("tiny", k < 0.5);
    this.svg.classList.toggle("zoomed", k > this.least * 1.05);
    this.svg.style.setProperty("--k", k);
    for (const g of this.plates.children) {          // plates keep their size on screen, but shrink before they would touch
      const id = g.dataset.emirate, [x, y, right] = EMIRATES[id].plate;
      g.setAttribute("transform", `translate(${x} ${y}) scale(${Math.min(1 / k, 2.05)}) translate(${right ? -plateWidth(id) : 0} ${-PLATE_H / 2})`);
    }
    const px = Math.min(1.25, Math.max(1, 1 / k * 0.8));
    if (px === this.gap) return;
    this.gap = px;
    for (const g of Object.values(this.nodes)) {
      const t = g.lastChild, off = 11 * px;
      t.setAttribute("x", g.dataset.dx * off); t.setAttribute("y", g.dataset.dy * (g.dataset.dy > 0 ? 24 * px : 13) + (+g.dataset.dy ? 0 : 5));
    }
  }
  show(journey, step) {
    const key = JSON.stringify(journey?.legs || null), fresh = key !== this.key;
    this.key = key;
    this.svg.classList.toggle("on", !!journey);
    if (!fresh) { if (journey && this.train) this.mark(step); return; }
    cancelAnimationFrame(this.raf);              // the old train stops with the old route
    this.trip.replaceChildren(); this.pins.replaceChildren(); this.parts = []; this.train = null;
    for (const g of Object.values(this.nodes)) g.classList.remove("used", "end");
    this.route = null; this.view = null;
    if (!journey) return this.frame();
    const pts = []; let last = null, wait = 0;
    const use = (id) => { if (this.nodes[id]) this.nodes[id].classList.add("used"); pts.push(at(id)); last = id; };
    journey.legs.forEach((l, i) => {
      if (l.kind === "ride") {
        const [kind, ...all] = LINES[l.line]; let a = all.indexOf(l.start_id), b = all.indexOf(l.end_id), part = all.slice(Math.min(a, b), Math.max(a, b) + 1);
        if (a > b) part.reverse();
        const d = route(part), case_ = S("path", { d, class: "case" }), p = S("path", { d, class: kind === "city" ? "bus" : kind });
        p.dataset.mode = l.mode;
        this.trip.append(case_, p);
        const len = p.getTotalLength(), dur = Math.min(1.4, 0.35 + len / 500);
        for (const n of [case_, p]) { n.style.cssText = `--len:${len};animation:draw ${dur}s ${wait}s cubic-bezier(.5,0,.3,1) backwards`; }
        wait += dur * 0.85; this.parts[i] = p; part.map(at).forEach((q) => pts.push(q));
        use(l.start_id); use(l.end_id);
      } else if (l.kind === "visit") this.pin(last || journey.legs.find((x) => x.start_id)?.start_id, l.start, pts);
      else if (l.kind === "walk" && this.nodes[l.start_id] && this.nodes[l.end_id]) {
        this.trip.append(S("path", { d: `M${at(l.start_id)}L${at(l.end_id)}`, class: "walk" })); use(l.start_id); use(l.end_id);
      } else if (l.kind === "walk" && i === journey.legs.length - 1) this.pin(this.nodes[l.start_id] ? l.start_id : last, l.end, pts);
    });
    const ends = journey.legs.filter((l) => l.kind === "ride");
    if (ends.length) {
      if (this.nodes[ends[0].start_id]) this.nodes[ends[0].start_id].classList.add("end");
      if (this.nodes[ends.at(-1).end_id]) this.nodes[ends.at(-1).end_id].classList.add("end");
    }
    this.train = S("g", { class: "train" }); this.trip.append(this.train);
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
    // The moving marker carries the logo of whatever you are riding.
    const kind = ["metro", "rail"].find((k) => p.dataset.mode === k) || "bus", face = glyph(kind);
    face.setAttribute("transform", "translate(-8.4 -8.4) scale(.7)");
    this.train.replaceChildren(S("g", { class: `logo ${kind}${p.classList.contains("green") ? " green" : ""}` }, S("circle", { r: 13 }), face));
    const len = p.getTotalLength(), still = STILL.matches, t0 = performance.now();
    const N = 160, path = Array.from({ length: still ? 1 : N + 1 }, (_, i) => { const q = p.getPointAtLength(len * i / N); return [q.x, q.y]; });
    const go = (t) => {
      if (!still) this.raf = requestAnimationFrame(go);
      if (t !== t0 && (!this.seen || this.tween)) return;
      const f = still ? 0 : N * Math.min(1, Math.max(0, ((t - t0) % 5200) / 4400)), i = Math.floor(f), a = path[i], b = path[Math.min(i + 1, path.length - 1)];
      this.train.setAttribute("transform", `translate(${a[0] + (b[0] - a[0]) * (f - i)} ${a[1] + (b[1] - a[1]) * (f - i)})`);
    };
    go(t0);
  }
}
