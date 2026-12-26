// Rihla's own symbols for each way to travel. They are not the operators' trademarks.
const NS = "http://www.w3.org/2000/svg";
const DRAW = {
  // A bus from the front, with mirrors and wheels.
  bus: "M7 3h10a2.5 2.5 0 0 1 2.5 2.5V17a1.5 1.5 0 0 1-1.5 1.5V20a1 1 0 0 1-1 1h-1a1 1 0 0 1-1-1v-1.5H9V20a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1v-1.5A1.5 1.5 0 0 1 4.5 17V5.5A2.5 2.5 0 0 1 7 3zM6.7 7v5.2h10.6V7zM9 4.5v1.1h6V4.5zM6.7 14.4v1.7h2.6v-1.7zM14.7 14.4v1.7h2.6v-1.7zM2 8h1.5v4H2zM20.5 8H22v4h-1.5z",
  // A metro train from the front, on its track.
  metro: "M12 2c4.2 0 7 2.4 7 6v6.5a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3V8c0-3.6 2.8-6 7-6zM12 4.5C9.2 4.5 7.3 5.8 7.3 8v2.8h9.4V8c0-2.2-1.9-3.5-4.7-3.5zM7.4 13v1.9h2.3V13zM14.3 13v1.9h2.3V13zM7.7 18.7h2.2L8.3 22H6zM14.1 18.7h2.2L18 22h-2.3z",
  // A long-distance train from the side, with a pointed nose.
  rail: "M1.5 7H11c5.2 0 9.5 3.3 11.2 6.8.6 1.3-.2 2.7-1.7 2.7h-19zM3 9v2.6h2.8V9zM7.3 9v2.6h2.8V9zM11.6 9v2.6h6.2C16.3 10.1 14.1 9.1 11.6 9zM1.5 18.3h21v1.7h-21z",
};
export function glyph(kind) {
  const p = document.createElementNS(NS, "path");
  p.setAttribute("d", DRAW[kind] || DRAW.bus); p.setAttribute("fill-rule", "evenodd");
  return p;
}
export function logo(kind, className = "logo") {
  const s = document.createElementNS(NS, "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", `${className} ${kind}`); s.setAttribute("aria-hidden", "true");
  s.append(glyph(kind));
  return s;
}
