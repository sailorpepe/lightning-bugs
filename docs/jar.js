/* The jar. Every lead from two of our test scans is one firefly.
   Step 0: the catch, all in one jar, coloured by the AI that flagged it.
   Step 1: Claude has checked them. What was not a bug goes dark and drops; the genuine ones leave the jar.
   Step 2: two jars, what Claude reads and what a rule skips. The dial moves lights between them.
   Every word and number is HTML; this file fills the counts in from data.js and draws the picture. */
{
"use strict";
const N = window.NIGHT;
const $ = id => document.getElementById(id);
const scene = $("scene"), cv = $("sky"), ctx = cv.getContext("2d");
const still = matchMedia("(prefers-reduced-motion: reduce)").matches || /[?&]still=1/.test(location.search);
const TAU = Math.PI * 2;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const mix = (a, b, t) => a + (b - a) * t;
const ease = t => t < 0.5 ? 4 * t * t * t : 1 - ((2 - 2 * t) ** 3) / 2;
let seed = 20261221;
const rnd = () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };

/* ---------- the leads and the rules (the same logic as the run's own scoring) ---------- */
const REALV = new Set(["CONFIRMED", "LIKELY"]);
const vote = v => REALV.has(v) ? "R" : v === "FALSE ALARM" ? "F" : "C";
const cellOf = (q, g) => REALV.has(q) ? "R" : q === "NO ANSWER" ? "U" : vote(q) + vote(g);
const RULES = {
  R0: ["R", "U"],
  R1: ["R", "CR", "FR", "U"],
  R2: ["R", "CR", "CC", "CF", "U"],
  R3: ["R", "CR", "CC", "FR", "U"],
  R4: ["R", "CR", "CC", "CF", "FR", "FC", "U"]
};
const KEYS = Object.keys(RULES);
const RULE_SAY = {
  R0: "Claude reads only what Qwen calls real.",
  R1: "Claude reads what at least one AI calls real.",
  R2: "Claude reads what Qwen calls real or can’t decide.",
  R3: "Claude reads what either AI calls real, and what neither can decide. This is the rule we tested.",
  R4: "Claude reads everything except what both AIs call a false alarm."
};
const SAY = {"CONFIRMED": "real", "LIKELY": "probably real", "CAN'T TELL": "can’t tell", "FALSE ALARM": "false alarm", "NO ANSWER": "no answer"};
const KIND = {"REAL": 0, "MINOR": 1, "ALREADY KNOWN": 2};
const NAME = ["New bug", "Minor bug", "Already found"];
const GOT = {"UPSTREAM": "Same in Bitcoin Core", "NOT A BUG": "Not a bug"};
const HUE = {A: "#d9ff4f", B: "#74c7ff", 0: "#ff6685", 1: "#ffbe45", 2: "#b8a1ff"};
const CORE = {A: "#fbffe0", B: "#eef8ff", 0: "#ffe9ee", 1: "#fff4d9", 2: "#f3eeff"};

const bugs = [];
for (const [set, kind, label, q, g, n] of N.rows) for (let i = 0; i < n; i++)
  bugs.push({set, kind, label, q, g, cell: cellOf(q, g), gen: KIND[label] ?? -1});
for (let i = bugs.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [bugs[i], bugs[j]] = [bugs[j], bugs[i]]; }
const slot = [0, 0, 0];
for (const p of bugs) Object.assign(p, {s: rnd(), s2: rnd(), f: 0.24 + rnd() * 0.2, x: 0, y: 0, ox: 0, oy: 0, vx: 0, vy: 0, a: rnd() * TAU, r: 6,
  jar: 0, mode: "fly", big: 1, lit: 1, litTo: 1, hue: 0, hueTo: 0, flare: 0, flareIn: -1, wait: 0, plan: null, hop: null, n: p.gen >= 0 ? slot[p.gen]++ : 0});
const sent = (p, rule) => RULES[rule].includes(p.cell);

/* ---------- where things stand at each step ---------- */
let W = 0, H = 0, D = 1, wide = false, T = 0, step = 0, rule = "R3", R = 6, shown = true, sunk = 0;
const J = [{x: 0, b: 0, w: 1, h: 1, a: 1, lid: 0, shake: 0}, {x: 0, b: 0, w: 1, h: 1, a: 0, lid: 1, shake: 0}];
const area = () => wide ? {x: W * 0.465, w: W * 0.5} : {x: 0, w: W};   // the right-hand part of the picture; the words are on the left
function goal(st) {
  const A = area(), cx = A.x + A.w / 2, b = H - clamp(H * 0.115, 40, 104), room = b - (wide ? H * 0.1 : 12);
  const h0 = Math.min(room, (A.w - 2 * (wide ? clamp(W * 0.082, 78, 128) : 62)) / 0.66), w0 = h0 * 0.66;   // room beside it for the hint and the paper tag
  const off = {x: W + w0, b, w: w0 * 0.7, h: h0 * 0.7, a: 0, lid: 1};
  if (st === 0) return {r: clamp(w0 / 38, 5, 11), jars: [{x: cx, b, w: w0, h: h0, a: 1, lid: 0}, off]};
  if (st === 1) {   // the jar shrinks until the groups fit beside it; the twelve stand three abreast, or two where it is tight
    const most = room * (wide ? 0.6 : 0.62), fit = c => (A.w / 2 - (wide ? 4 : 8)) / (0.364 + 0.0197 * ((c - 1) * 5.7 + 5.4)), cols = fit(3) > most * 0.9 ? 3 : 2, words = (A.w / 2 - (wide ? 126 - W * 0.035 : 98)) / 0.364, h = Math.min(most, fit(cols), words), w = h * 0.7;
    return {r: Math.sqrt(w * h * 0.36 * 0.84 / (174 * Math.PI)), cols, jars: [{x: cx, b, w, h, a: 1, lid: 1}, {...off, w, h}]};
  }
  const w = Math.min(A.w * 0.43, room * 0.8 * 0.66), h = w / 0.66, gap = Math.min(A.w * 0.485, w * 1.16);
  return {r: Math.sqrt(w * h * 0.6 * 0.84 / (193 * Math.PI)), jars: [{x: cx - gap / 2, b, w, h, a: 1, lid: 1.6}, {x: cx + gap / 2, b, w, h, a: 1, lid: 1.6}]};
}
let G = null;
const mouth = j => ({x: j.x, y: j.b - j.h * 0.93});
const inner = j => { const t = j.w * 0.03; return {l: j.x - j.w / 2 + t, r: j.x + j.w / 2 - t, b: j.b - t * 1.6, t: j.b - j.h * 0.755}; };
// Step 1: the genuine lights stand outside the jar in three groups. [centre x, centre y, columns, spacing] by group.
function spots() {
  const A = area(), g = G.jars[0], top = g.b - g.h, side = (A.w - g.w) / 2, u = R * (wide ? 6 : 6.2);
  return [
    {x: A.x + A.w / 2, y: wide ? Math.max(H * 0.1, top - R * 17) : Math.max(30, top * 0.24), cols: 2, u: u * 1.5},
    {x: A.x + side * 0.5, y: mix(top, g.b, 0.16), cols: 2, u},
    {x: A.x + A.w - side * 0.5, y: mix(top, g.b, 0.02), cols: G.cols || 3, u: u * 0.92}
  ];
}
function star(p) {
  const g = spots()[p.gen], row = Math.floor(p.n / g.cols), last = Math.ceil(slot[p.gen] / g.cols) - 1;
  const inRow = row === last ? slot[p.gen] - row * g.cols : g.cols, col = p.n % g.cols;
  return {x: g.x + (col - (inRow - 1) / 2) * g.u + Math.sin(T * 0.8 + p.s * 9) * 1.6, y: g.y + row * g.u * 0.84 + Math.sin(T * 1.1 + p.s2 * 9) * 2.2, under: g.y + (last + 0.95) * g.u * 0.84, gx: g.x};
}
const goesTo = p => step === 0 ? {jar: 0, mode: "fly", lit: 1, hue: 0} : step === 1
  ? (p.gen >= 0 ? {jar: -1, mode: "star", lit: 1, hue: 1} : {jar: 0, mode: "heap", lit: 0, hue: 1})
  : {jar: sent(p, rule) ? 0 : 1, mode: p.gen >= 0 ? "fly" : "heap", lit: p.gen >= 0 ? 1 : 0, hue: 1};

function plan(spread) {
  G = goal(step); place();
  for (const p of bugs) {
    const to = goesTo(p), at = p.hop ? {jar: p.hop.to, mode: p.hop.mode} : {jar: p.jar, mode: p.mode};
    if (at.jar === to.jar && at.mode === to.mode && p.litTo === to.lit && p.hueTo === to.hue && !p.plan) continue;
    p.plan = to; p.wait = still ? 0 : (p.gen >= 0 ? 0.35 : 0) + p.s2 * spread;
  }
}
function carryOut(p) {
  const to = p.plan; p.plan = null; p.litTo = to.lit; p.hueTo = to.hue;
  const from = p.mode === "star" || p.mode === "hop" ? -1 : p.jar;
  if (from === to.jar && p.mode !== "hop") { p.mode = to.mode; return; }
  p.hop = {t: 0, d: 0.75 + p.s * 0.45, x: p.x, y: p.y, from, to: to.jar, mode: to.mode}; p.mode = "hop";
}
function hopAt(p) {
  const h = p.hop, u = ease(clamp(h.t / h.d, 0, 1)), v = 1 - u, lift = H * 0.1 + p.s * 26;
  const m = h.from >= 0 ? mouth(J[h.from]) : {x: h.x, y: h.y - lift * 0.4};
  const e = h.to >= 0 ? {x: J[h.to].x + (p.s - 0.5) * J[h.to].w * 0.4, y: J[h.to].b - J[h.to].h * 0.74} : star(p);
  const n = h.to >= 0 ? {x: J[h.to].x, y: mouth(J[h.to]).y - lift} : {x: e.x, y: e.y - lift * 0.5};
  return {x: v * v * v * h.x + 3 * v * v * u * m.x + 3 * v * u * u * n.x + u * u * u * e.x,
    y: v * v * v * h.y + 3 * v * v * u * (m.y - lift) + 3 * v * u * u * n.y + u * u * u * e.y};
}

/* ---------- physics: small discs with gravity, glass walls and a finger ---------- */
const ptr = {on: false, x: 0, y: 0, vx: 0, vy: 0, hold: false, at: 0};
function wall(p, j) {
  const q = inner(j), cx = (q.l + q.r) / 2, cy = (q.t + q.b) / 2, hx = (q.r - q.l) / 2, hy = (q.b - q.t) / 2;
  const dx = p.x - cx, dy = p.y - cy, rad = j.w * (dy > 0 ? 0.13 : 0.3), ax = Math.abs(dx) - hx + rad, ay = Math.abs(dy) - hy + rad;
  const sx = Math.sign(dx) || 1, sy = Math.sign(dy) || 1;
  let d, nx, ny;
  if (ax > 0 && ay > 0) { const l = Math.hypot(ax, ay) || 1; d = l - rad; nx = sx * ax / l; ny = sy * ay / l; }
  else if (ax > ay) { d = ax - rad; nx = sx; ny = 0; } else { d = ay - rad; nx = 0; ny = sy; }
  const over = d + p.r * 0.95;
  if (over > 0) { p.x -= nx * over; p.y -= ny * over; p.hit = 1; }
}
const crowd = [[], []], BIG = [1, 2, 1.45];
function tick(dt) {
  T += dt;
  const k = 1 - Math.exp(-dt * 5);
  for (let i = 0; i < 2; i++) {
    const j = J[i], g = G.jars[i], ox = j.x, ob = j.b, ow = j.w, oh = j.h;
    j.x += (g.x - j.x) * k; j.b += (g.b - j.b) * k; j.w += (g.w - j.w) * k; j.h += (g.h - j.h) * k; j.a += (g.a - j.a) * k;
    const wantLid = g.lid === 0 && bugs.some(p => p.mode === "hop" || p.plan) ? 1 : g.lid;
    j.lid += (wantLid - j.lid) * (1 - Math.exp(-dt * 4)); j.shake *= Math.exp(-dt * 5);
    if (Math.abs(j.w - ow) + Math.abs(j.x - ox) + Math.abs(j.b - ob) > 0.01) for (const p of bugs) if (p.jar === i && (p.mode === "fly" || p.mode === "heap")) { p.x = j.x + (p.x - ox) / ow * j.w; p.y = j.b + (p.y - ob) / oh * j.h; }
  }
  R += (G.r - R) * k;
  sunk += ((step === 0 ? 0 : step === 1 ? 1 : 2) - sunk) * (1 - Math.exp(-dt * 1.8));
  if (T - ptr.at > 0.09) { ptr.vx *= 0.8; ptr.vy *= 0.8; }
  crowd[0].length = crowd[1].length = 0;
  for (const p of bugs) {
    p.big += ((p.gen >= 0 ? BIG[step] : 1) - p.big) * (1 - Math.exp(-dt * 3)); p.r = R * p.big;
    if (p.plan && (p.wait -= dt) <= 0 && p.mode !== "held") carryOut(p);
    p.lit += (p.litTo - p.lit) * (1 - Math.exp(-dt * 4)); p.hue += (p.hueTo - p.hue) * (1 - Math.exp(-dt * 4));
    if (p.flareIn >= 0 && (p.flareIn -= dt) < 0) p.flare = 1;
    p.flare *= Math.exp(-dt * 2.2);
    if (p.mode === "hop") {
      p.hop.t += dt; const q = hopAt(p); p.vx = (q.x - p.x) / dt; p.vy = (q.y - p.y) / dt; p.x = q.x; p.y = q.y;
      if (p.hop.t >= p.hop.d) { p.jar = p.hop.to; p.mode = p.hop.mode; p.hop = null; p.vx = (p.s - 0.5) * 60; p.vy = 40; }
    } else if (p.mode === "held") follows(p, dt);
    else if (p.mode === "star") {
      const q = star(p); let gx = q.x, gy = q.y;
      if (ptr.on && ptr.hold) { gx = mix(gx, ptr.x, 0.25); gy = mix(gy, ptr.y, 0.25); }
      p.vx += (gx - p.x) * 60 * dt; p.vy += (gy - p.y) * 60 * dt; const m = Math.exp(-dt * 7); p.vx *= m; p.vy *= m; p.x += p.vx * dt; p.y += p.vy * dt;
    } else crowd[p.jar].push(p);
    const v = Math.hypot(p.vx, p.vy);
    if (p.mode === "heap") p.a += clamp(p.vx, -400, 400) * dt / p.r * 0.8;
    else if (v > 5) { let d = Math.atan2(p.vy, p.vx) - p.a; d = Math.atan2(Math.sin(d), Math.cos(d)); p.a += d * (1 - Math.exp(-dt * 6)); }
  }
  for (let i = 0; i < 2; i++) if (crowd[i].length) solve(crowd[i], J[i], dt);
}
const held = [], reach = () => Math.max(wide ? 26 : 32, R * 3), full = () => wide ? 44 : 26;
function take(x, y, far, most) {
  const near = [];
  for (const p of bugs) if (p.mode !== "held" && p.mode !== "hop") { const d = Math.hypot(p.x - x, p.y - y); if (d < far) near.push([d, p]); }
  near.sort((a, b) => a[0] - b[0]);
  for (const [, p] of near) { if (held.length >= most) break; p.home = p.mode; p.mode = "held"; p.k = held.length; p.flare = 1; held.push(p); }
}
function follows(p, dt) {   // each one trails a little further behind the finger than the one before it
  const far = p.r * 1.55 * Math.sqrt(p.k + 0.35), th = p.k * 2.4 + T * 0.8, q = 1 - Math.exp(-dt * 26 / (1 + p.k * 0.09)), x = p.x, y = p.y, m = R * (2 + 1.55 * Math.sqrt(held.length));   // the swarm stays inside the picture
  p.x += (clamp(ptr.x, m, W - m) + Math.cos(th) * far - x) * q; p.y += (clamp(ptr.y, m, H - m) + Math.sin(th) * far - y) * q; p.vx = (p.x - x) / dt; p.vy = (p.y - y) / dt;
}
function letGo() {
  for (const p of held) {
    const q = p.jar >= 0 ? inner(J[p.jar]) : null, home = !q || p.x > q.l + p.r && p.x < q.r - p.r && p.y > q.t + p.r && p.y < q.b - p.r;
    p.flare = 1; if (home) { p.mode = p.home; p.vx *= 0.5; p.vy *= 0.5; } else { p.hop = {t: 0, d: 0.8 + p.s * 0.5, x: p.x, y: p.y, from: -1, to: p.jar, mode: p.home}; p.mode = "hop"; }
  }
  held.length = 0; cv.style.cursor = "";
}
function solve(list, j, full) {
  const dt = full / 2, q = inner(j), size = j.w / 230, cx = (q.l + q.r) / 2, midY = mix(q.t, q.b, 0.48), band = mix(q.t, q.b, 0.13);
  for (let sub = 0; sub < 2; sub++) {
    for (const p of list) {
      p.ox = p.x; p.oy = p.y; p.hit = 0;
      const heap = p.mode === "heap";
      if (ptr.on && ptr.hold) {
        const dx = ptr.x - p.x, dy = ptr.y - p.y, d = Math.hypot(dx, dy) || 1, pull = Math.min(d * 26, 2600);
        p.vx += dx / d * pull * dt; p.vy += dy / d * pull * dt; const m = Math.exp(-dt * 5); p.vx *= m; p.vy *= m;
      } else if (heap) p.vy += 1150 * size * dt;
      else {
        const th = p.s * TAU + Math.sin(T * 0.7 + p.s * 40) * 2.2 + Math.sin(T * 1.25 + p.s2 * 40) * 1.5, pow = 95 * size;
        p.vx += (Math.cos(th) * pow + (cx - p.x) * 0.25) * dt; p.vy += (Math.sin(th) * pow + ((step === 2 ? band : midY) - p.y) * (step === 2 ? 5 : 0.18)) * dt;
        const gap = p.r * 4.5, L = p.x - q.l, Q = q.r - p.x, U = p.y - q.t, V = q.b - p.y, k = 520 * size * dt;
        if (L < gap) p.vx += k * (1 - L / gap); if (Q < gap) p.vx -= k * (1 - Q / gap); if (U < gap) p.vy += k * (1 - U / gap); if (V < gap) p.vy -= k * (1 - V / gap);
        const m = Math.exp(-dt * 1.5); p.vx *= m; p.vy *= m;
      }
      const v = Math.hypot(p.vx, p.vy), cap = 950 * Math.max(1, size); if (v > cap) { p.vx *= cap / v; p.vy *= cap / v; }
      p.x += p.vx * dt; p.y += p.vy * dt;
    }
    for (let it = 0; it < 4; it++) {
      for (let a = 0; a < list.length; a++) {
        const p = list[a], pf = p.mode === "fly";
        for (let b = a + 1; b < list.length; b++) {
          const o = list[b], of = o.mode === "fly";
          if (pf !== of && !ptr.hold) continue;
          const m = (p.r + o.r) * (pf && of ? (step === 2 ? 1.45 : 0.98) : 0.93), dx = o.x - p.x; if (dx > m || dx < -m) continue;
          const dy = o.y - p.y; if (dy > m || dy < -m) continue;
          const d2 = dx * dx + dy * dy; if (d2 >= m * m) continue;
          const d = Math.sqrt(d2) || 0.01, c = (m - d) / d * (pf && of ? 0.12 : 0.5);
          p.x -= dx * c; p.y -= dy * c; o.x += dx * c; o.y += dy * c; p.hit = o.hit = 1;
        }
      }
      for (const p of list) wall(p, j);
    }
    for (const p of list) {
      p.vx = (p.x - p.ox) / dt; p.vy = (p.y - p.oy) / dt;
      if (p.mode === "heap" && !ptr.hold) { const m = p.hit ? 0.93 : 0.999; p.vx *= m; p.vy *= m; if (p.hit && Math.hypot(p.vx, p.vy) < 26) { p.vx *= 0.5; p.vy *= 0.5; } }
    }
  }
}
function knock(x, y) {
  for (let i = 0; i < 2; i++) if (J[i].a > 0.5 && Math.abs(x - J[i].x) < J[i].w * 0.62 && y > J[i].b - J[i].h) J[i].shake = 1;
  const all = !J.some(j => j.shake > 0.99);
  for (const p of bugs) {
    if (p.mode === "hop" || p.mode === "held") continue;
    const d = Math.hypot(p.x - x, p.y - y); p.flareIn = d / 700;
    if (p.mode !== "star" && !all && J[p.jar].shake < 0.99) continue;
    const s = J[Math.max(0, p.jar)].w / 230, near = Math.exp(-d / (150 * s));
    if (p.mode === "heap") { p.vx += (rnd() - 0.5) * 300 * s; p.vy -= (150 + 420 * near) * s * (0.6 + rnd() * 0.6); }
    else { p.vx += (p.x - x) / (d || 1) * (90 + 420 * near) * s; p.vy += (p.y - y) / (d || 1) * (90 + 420 * near) * s; }
  }
  hint(1);
}

/* ---------- drawing: the landscape ---------- */
const layer = (w, h) => { const c = document.createElement("canvas"); c.width = Math.max(1, Math.round(w * D)); c.height = Math.max(1, Math.round(h * D)); const g = c.getContext("2d"); g.scale(D, D); return [c, g]; };
const MOOD = [
  {sky: ["#0d1938", "#173560", "#3a6c86", "#eeb27c", "#f58f5f"], far: "#35506b", mid: "#1d3450", near: "#11233a", star: 0.35, win: "#ffd98c"},
  {sky: ["#060b1e", "#0b1838", "#122a52", "#1d3c66", "#2a4d76"], far: "#16294a", mid: "#0f1f3a", near: "#0a162b", star: 1, win: "#ffd98c"},
  {sky: ["#0a1531", "#163259", "#3a6f8b", "#a9c4ae", "#ffd79a"], far: "#3d6076", mid: "#21405a", near: "#122a41", star: 0.25, win: "#ffe3a8"}
];
const SOIL = "#0b1719", stars = Array.from({length: 90}, () => [rnd(), rnd() * 0.58, rnd(), rnd()]);
const blades = Array.from({length: 260}, () => [rnd(), rnd(), rnd(), rnd()]);
let bg = [], grass = null, wash = null;
function hill(c, y, amp, len, ph, col) { c.beginPath(); c.moveTo(0, H); for (let x = 0; x <= W + 8; x += 8) c.lineTo(x, y + Math.sin(x / len + ph) * amp + Math.sin(x / len * 2.3 + ph * 2) * amp * 0.35); c.lineTo(W, H); c.closePath(); c.fillStyle = col; c.fill(); }
const hillY = (x, y, amp, len, ph) => y + Math.sin(x / len + ph) * amp + Math.sin(x / len * 2.3 + ph * 2) * amp * 0.35;
function paint(m) {
  const M = MOOD[m], [c, g] = layer(W, H), hz = H * 0.7, L = Math.max(W, 700);
  const s = g.createLinearGradient(0, 0, 0, hz); [0, 0.42, 0.74, 0.93, 1].forEach((o, i) => s.addColorStop(o, M.sky[i])); g.fillStyle = s; g.fillRect(0, 0, W, H);
  for (const [x, y, z, w] of stars) { g.globalAlpha = M.star * (0.35 + 0.65 * w); g.fillStyle = "#fff"; const r = z > 0.92 ? 1.5 : z > 0.6 ? 1 : 0.65; g.beginPath(); g.arc(x * W, y * H, r, 0, TAU); g.fill(); }
  g.globalAlpha = 1;
  const mr = clamp(H * 0.036, 13, 30), mx = wide ? W * 0.93 : W - mr - 20, my = wide ? H * 0.13 : mr + 18;   // a crescent moon
  g.fillStyle = "#fff3cf"; g.beginPath(); g.arc(mx, my, mr, 0.35 * Math.PI, 1.45 * Math.PI, false); g.arc(mx + mr * 0.52, my - mr * 0.16, mr * 0.86, 1.36 * Math.PI, 0.47 * Math.PI, true); g.closePath(); g.fill();
  hill(g, hz - H * 0.02, H * 0.03, L * 0.21, 0.6, M.far); hill(g, hz + H * 0.05, H * 0.032, L * 0.16, 2.2, M.mid);
  const hx = wide ? W * 0.436 : W * 0.105, hy = hillY(hx, hz + H * 0.05, H * 0.032, L * 0.16, 2.2), u = clamp(H * 0.05, 17, 40);   // the house, one window lit
  const tree = (x, z) => { const y = hillY(x, hz + H * 0.05, H * 0.032, L * 0.16, 2.2); g.fillStyle = M.near; g.fillRect(x - z * 0.05, y - z * 0.5, z * 0.1, z * 0.55); g.beginPath(); g.ellipse(x, y - z * 0.72, z * 0.3, z * 0.42, 0, 0, TAU); g.fill(); };
  if (wide) { tree(hx + u * 1.5, u * 1.9); tree(hx + u * 2.3, u * 1.4); } else { tree(hx - u * 1.5, u * 1.9); tree(hx - u * 2.3, u * 1.4); } if (wide) { tree(W * 0.955, u * 2.1); tree(W * 0.985, u * 1.5); } else tree(W * 0.95, u * 1.7);
  g.fillStyle = M.near; g.fillRect(hx - u * 0.75, hy - u * 0.85, u * 1.5, u * 1.1); g.fillRect(hx + u * 0.34, hy - u * 1.62, u * 0.2, u * 0.5);
  g.beginPath(); g.moveTo(hx - u * 0.95, hy - u * 0.82); g.lineTo(hx, hy - u * 1.55); g.lineTo(hx + u * 0.95, hy - u * 0.82); g.closePath(); g.fill();
  const lamp = g.createRadialGradient(hx, hy - u * 0.42, 0, hx, hy - u * 0.42, u * 1.7); lamp.addColorStop(0, "rgba(255,210,130,.5)"); lamp.addColorStop(1, "rgba(255,210,130,0)"); g.fillStyle = lamp; g.fillRect(hx - u * 2, hy - u * 2.3, u * 4, u * 4);
  g.fillStyle = M.win; g.fillRect(hx - u * 0.24, hy - u * 0.62, u * 0.48, u * 0.42); g.fillStyle = M.near; g.fillRect(hx - u * 0.03, hy - u * 0.62, u * 0.06, u * 0.42); g.fillRect(hx - u * 0.24, hy - u * 0.43, u * 0.48, u * 0.05);
  hill(g, H - clamp(H * 0.155, 52, 140), H * 0.012, L * 0.3, 1.1, M.near);
  const e = g.createLinearGradient(0, H * 0.84, 0, H); e.addColorStop(0, "rgba(11,23,25,0)"); e.addColorStop(1, SOIL); g.fillStyle = e; g.fillRect(0, H * 0.84, W, H * 0.16 + 1);
  if (wide) { const d = g.createLinearGradient(0, 0, W * 0.56, 0); d.addColorStop(0, "rgba(6,11,30,.82)"); d.addColorStop(0.6, "rgba(6,11,30,.55)"); d.addColorStop(1, "rgba(6,11,30,0)"); g.fillStyle = d; g.fillRect(0, 0, W * 0.56, H); }
  return c;
}
function paintGrass() {
  const h = clamp(H * 0.155, 54, 130), [c, g] = layer(W, h), n = Math.round(clamp(W / 5, 70, 260));
  for (let i = 0; i < n; i++) { const [a, b, d, e] = blades[i], x = a * W, t = h * (0.3 + 0.5 * b), lean = (d - 0.5) * t * 0.7, w = 1.6 + e * 2.4;
    g.fillStyle = ["#0f2124", "#15302d", "#1d4136", "#0b1a1c"][i % 4]; g.beginPath(); g.moveTo(x - w, h); g.quadraticCurveTo(x + lean * 0.25 - w * 0.5, h - t * 0.6, x + lean, h - t); g.quadraticCurveTo(x + lean * 0.25 + w * 0.5, h - t * 0.55, x + w, h); g.fill(); }
  return [c, h];
}

/* ---------- drawing: the jar ---------- */
function outline(c, j, i) {
  const w = j.w / 2 - i, n = j.w * 0.385 - i, x = j.x, b = j.b - i, top = j.b - j.h * 0.915, nk = j.b - j.h * 0.845, sh = j.b - j.h * 0.7, rc = j.w * 0.14;
  c.beginPath(); c.moveTo(x - n, top); c.lineTo(x - n, nk); c.bezierCurveTo(x - n, mix(nk, sh, 0.6), x - w, mix(nk, sh, 0.35), x - w, sh); c.lineTo(x - w, b - rc); c.quadraticCurveTo(x - w, b, x - w + rc, b);
  c.lineTo(x + w - rc, b); c.quadraticCurveTo(x + w, b, x + w, b - rc); c.lineTo(x + w, sh); c.bezierCurveTo(x + w, mix(nk, sh, 0.35), x + n, mix(nk, sh, 0.6), x + n, nk); c.lineTo(x + n, top);
}
function bar(c, x, y, w, h) { c.beginPath(); c.roundRect(x, y, w, h, Math.min(w, h) / 2); c.fill(); }
function glassBack(c, j) {
  outline(c, j, 0); c.closePath(); c.fillStyle = "rgba(6,13,34,.5)"; c.fill();
  const g = c.createLinearGradient(j.x - j.w / 2, 0, j.x + j.w / 2, 0); g.addColorStop(0, "rgba(180,212,255,.2)"); g.addColorStop(0.2, "rgba(180,212,255,.04)"); g.addColorStop(0.8, "rgba(180,212,255,.03)"); g.addColorStop(1, "rgba(180,212,255,.15)"); c.fillStyle = g; c.fill();
}
function glassFront(c, j) {
  const w = j.w, h = j.h, x = j.x, b = j.b, ln = clamp(w / 120, 1.1, 3);
  const g = c.createLinearGradient(x - w / 2, 0, x + w / 2, 0); g.addColorStop(0, "rgba(230,241,255,.95)"); g.addColorStop(0.5, "rgba(214,232,255,.55)"); g.addColorStop(1, "rgba(214,232,255,.5)");
  c.lineJoin = c.lineCap = "round"; c.strokeStyle = g; c.lineWidth = ln; outline(c, j, 0); c.stroke();
  c.strokeStyle = "rgba(214,232,255,.17)"; c.lineWidth = ln * 0.8; outline(c, j, w * 0.028); c.stroke();
  c.strokeStyle = "rgba(214,232,255,.5)"; c.lineWidth = ln * 0.9; c.beginPath(); c.ellipse(x, b - h * 0.022, w * 0.4, h * 0.014, 0, 0, Math.PI); c.stroke();
  c.strokeStyle = "rgba(214,232,255,.38)"; for (const f of [0.872, 0.893]) { c.beginPath(); c.ellipse(x, b - h * f, w * 0.385, h * 0.01, 0, 0.06 * Math.PI, 0.94 * Math.PI); c.stroke(); }
  c.fillStyle = "rgba(236,245,255,.4)"; bar(c, x - w * 0.425, b - h * 0.655, w * 0.05, h * 0.34); bar(c, x - w * 0.425, b - h * 0.285, w * 0.05, h * 0.055);
  c.fillStyle = "rgba(236,245,255,.2)"; bar(c, x + w * 0.415, b - h * 0.62, w * 0.02, h * 0.47);
  c.strokeStyle = "rgba(236,245,255,.45)"; c.lineWidth = ln * 1.4; c.beginPath(); c.arc(x - w * 0.27, b - h * 0.69, w * 0.12, 1.05 * Math.PI, 1.42 * Math.PI); c.stroke();
}
function lid(c, j) {
  if (j.lid > 1.5 || j.a < 0.02) return;
  const w = j.w * 0.84, h = j.h * 0.088, o = clamp(j.lid, 0, 1), arc = Math.sin(o * Math.PI);
  const x = mix(j.x, Math.min(j.x + j.w * 0.5 + w * 0.42, W - w * 0.43 - 10), o), y = mix(j.b - j.h * 0.925, j.b - h * 0.15, o) - arc * j.h * 0.22;
  c.save(); c.globalAlpha = j.a * clamp((1.5 - j.lid) * 4, 0, 1); c.translate(x, y); c.rotate(o * 0.09 + arc * 0.7); if (o > 0.5) c.scale(0.86, 0.86);
  const g = c.createLinearGradient(-w / 2, 0, w / 2, 0); [["#6d7690", 0], ["#e9eef9", 0.2], ["#9aa3bb", 0.45], ["#d3dae9", 0.72], ["#5b647c", 1]].forEach(([k, s]) => g.addColorStop(s, k));
  c.fillStyle = g; c.beginPath(); c.roundRect(-w / 2, -h / 2, w, h, h * 0.18); c.fill(); c.fillStyle = "rgba(20,28,52,.34)"; c.fillRect(-w / 2, h * 0.2, w, h * 0.09);
  c.strokeStyle = "rgba(20,28,52,.2)"; c.lineWidth = Math.max(0.8, w / 260); for (let i = 1; i < 22; i++) { const px = -w / 2 + w * i / 22; c.beginPath(); c.moveTo(px, -h * 0.28); c.lineTo(px, h * 0.14); c.stroke(); }
  c.fillStyle = "rgba(255,255,255,.65)"; c.fillRect(-w / 2 + h * 0.2, -h / 2 + h * 0.06, w - h * 0.4, Math.max(1, h * 0.05)); c.restore();
}

/* ---------- drawing: the lightning bugs (small sprites, redrawn for each size so they stay sharp) ---------- */
const cache = new Map();
function sprite(kind, col, size) {
  const r = Math.max(2, Math.round(size * 2) / 2), key = kind + col + r; let c = cache.get(key); if (c) return c;
  if (cache.size > 420) cache.clear();
  const half = r * (kind === "halo" ? 3 : 1.75), [e, g] = layer(half * 2, half * 2); g.translate(half, half);
  if (kind === "halo") { const h = g.createRadialGradient(-r * 0.5, 0, 0, -r * 0.5, 0, r * 2.45); h.addColorStop(0, col + "e0"); h.addColorStop(0.28, col + "5c"); h.addColorStop(0.6, col + "1c"); h.addColorStop(1, col + "00"); g.fillStyle = h; g.fillRect(-half, -half, half * 2, half * 2); }
  if (kind === "wing0" || kind === "wing1") { g.fillStyle = "rgba(226,238,255,.38)"; const a = kind === "wing0" ? 0.95 : 0.5; for (const s of [-1, 1]) { g.save(); g.translate(r * 0.42, s * r * 0.24); g.rotate(s * a + Math.PI); g.scale(1, 1); g.beginPath(); g.ellipse(r * 0.62, 0, r * 0.72, r * 0.25, 0, 0, TAU); g.fill(); g.restore(); } }
  if (kind === "body") { g.fillStyle = "#141a30"; g.beginPath(); g.ellipse(r * 0.18, 0, r * 0.82, r * 0.47, 0, 0, TAU); g.fill(); g.strokeStyle = "rgba(196,212,245,.55)"; g.lineWidth = Math.max(0.5, r * 0.08); g.stroke(); g.beginPath(); g.moveTo(-r * 0.5, 0); g.lineTo(r * 0.7, 0); g.stroke(); g.fillStyle = "#e0745c"; g.beginPath(); g.ellipse(r * 0.94, 0, r * 0.26, r * 0.34, 0, 0, TAU); g.fill(); }
  if (kind === "tail") { g.fillStyle = col; g.beginPath(); g.ellipse(-r * 0.62, 0, r * 0.56, r * 0.46, 0, 0, TAU); g.fill(); g.fillStyle = CORE[Object.keys(HUE).find(k => HUE[k] === col)]; g.beginPath(); g.ellipse(-r * 0.66, 0, r * 0.33, r * 0.26, 0, 0, TAU); g.fill(); }
  if (kind === "dark") {
    const s = g.createRadialGradient(-r * 0.2, -r * 0.4, 0, 0, 0, r * 1.15); s.addColorStop(0, "#7084a8"); s.addColorStop(0.55, "#46557a"); s.addColorStop(1, "#2d3957"); g.fillStyle = s; g.beginPath(); g.ellipse(-r * 0.06, 0, r * 0.95, r * 0.72, 0, 0, TAU); g.fill();
    g.strokeStyle = "rgba(10,16,34,.75)"; g.lineWidth = Math.max(0.5, r * 0.1); g.beginPath(); g.moveTo(-r * 0.95, 0); g.lineTo(r * 0.5, 0); g.moveTo(r * 0.5, -r * 0.6); g.quadraticCurveTo(r * 0.28, 0, r * 0.5, r * 0.6); g.stroke();
    g.fillStyle = "#28324d"; g.beginPath(); g.ellipse(r * 0.86, 0, r * 0.24, r * 0.32, 0, 0, TAU); g.fill();
  }
  c = {e, half, r}; cache.set(key, c); return c;
}
function glow(p) {
  if (p.set === "A" && p.hue < 0.5) { const c = (T * p.f + p.s) % 1; return Math.max(c < 0.1 ? c / 0.1 : c < 0.55 ? 1 - (c - 0.1) / 0.45 : 0, p.flare) * 0.68 + 0.32; }
  return Math.min(1, 0.84 + 0.16 * Math.sin(T * 1.5 + p.s * 20) + p.flare * 0.2);
}
const put = (s, r) => { const h = s.half * r / s.r; ctx.drawImage(s.e, -h, -h, h * 2, h * 2); };
function drawBug(p) {
  const r = p.r, L = p.lit * glow(p), on = p.lit > 0.03, hot = p.gen >= 0 ? HUE[p.gen] : HUE[p.set];
  ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.a);
  if (on) { ctx.globalCompositeOperation = "lighter"; if (p.hue < 0.98) { ctx.globalAlpha = L * (1 - p.hue); put(sprite("halo", HUE[p.set], r), r * (1 + p.flare * 0.5)); } if (p.hue > 0.02 && p.gen >= 0) { ctx.globalAlpha = L * p.hue; put(sprite("halo", hot, r), r * (1 + p.flare * 0.5)); } ctx.globalCompositeOperation = "source-over"; }
  if (p.lit < 0.97) { ctx.globalAlpha = 1 - p.lit; put(sprite("dark", "", r), r); }
  if (on) {
    ctx.globalAlpha = p.lit; if (p.mode !== "heap") put(sprite((T * 13 + p.s * 7) % 1 < 0.5 ? "wing0" : "wing1", "", r), r); put(sprite("body", "", r), r);
    ctx.globalAlpha = p.lit * (0.45 + 0.55 * glow(p)); put(sprite("tail", p.hue < 0.5 ? HUE[p.set] : hot, r), r);
  }
  ctx.restore();
}
function draw() {
  tags();
  ctx.setTransform(D, 0, 0, D, 0, 0); ctx.globalAlpha = 1;
  const a = Math.floor(clamp(sunk, 0, 1.999)), f = sunk - a; for (const m of [a, a + 1]) if (m < 3 && !bg[m] && (m === a || f > 0.004)) bg[m] = paint(m);
  ctx.drawImage(bg[a], 0, 0, W, H); if (f > 0.004 && bg[a + 1]) { ctx.globalAlpha = f; ctx.drawImage(bg[a + 1], 0, 0, W, H); ctx.globalAlpha = 1; }
  const inside = [[], []], out = []; let lamp = [0, 0];
  for (const p of bugs) (p.mode === "hop" || p.mode === "star" || p.mode === "held" ? out : (lamp[p.jar] += p.lit * glow(p), inside[p.jar])).push(p);
  for (let i = 0; i < 2; i++) {
    const j = J[i]; if (j.a < 0.02) continue;
    const s = Math.sin(T * 62) * 3.2 * j.shake, hum = clamp(lamp[i] / 90, 0, 1), k = {...j, x: j.x + s};
    ctx.save(); ctx.globalAlpha = j.a;
    if (hum > 0.02) { ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = j.a * hum * 0.5; ctx.drawImage(wash, k.x - j.w * 1.15, j.b - j.h * 1.05, j.w * 2.3, j.h * 1.35); ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = j.a; }
    glassBack(ctx, k); ctx.translate(s, 0);
    inside[i].sort((p, q) => p.lit - q.lit); for (const p of inside[i]) drawBug(p);
    ctx.translate(-s, 0); ctx.globalAlpha = j.a; glassFront(ctx, k); ctx.restore(); lid(ctx, k);
  }
  ctx.drawImage(grass[0], 0, H - grass[1], W, grass[1]);
  if (step === 0) { const j = J[0], x = j.x + j.w * 0.385, y = j.b - j.h * 0.85; ctx.strokeStyle = "#e9d9a4"; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.moveTo(x, y); ctx.quadraticCurveTo(x + j.w * 0.05, y + j.h * 0.05, hang.x + 13, hang.y + 15); ctx.stroke(); }
  for (const p of out) drawBug(p);
  if (step === 2) for (const p of inside[1]) if (p.gen >= 0) { const w = 0.5 + 0.5 * Math.sin(T * 4 + p.s * 6); ctx.strokeStyle = HUE[p.gen]; ctx.globalAlpha = 0.55 + 0.45 * w; ctx.lineWidth = 1.8; ctx.beginPath(); ctx.arc(p.x, p.y, p.r * (1.35 + 0.12 * w), 0, TAU); ctx.stroke(); ctx.globalAlpha = 1; }
}

/* ---------- the words over the picture ---------- */
const tag = {jar: $("t-jar"), g: [$("t-real"), $("t-minor"), $("t-known")], heap: $("t-heap"), a: $("t-read"), b: $("t-skip")}, tip = $("tip");
const hang = {x: 0, y: 0, w: 150};
const at = (el, x, y) => { el.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`; };
function tags() {
  const j = J[0]; hang.x = Math.min(j.x + j.w * 0.34, W - hang.w - (wide ? Math.max(26, W * 0.03) : 20)); hang.y = j.b - j.h * 0.735; at(tag.jar, hang.x, hang.y);
  if (step === 1) { for (const p of bugs) if (p.gen >= 0 && p.n === 0) { const q = star(p), e = tag.g[p.gen], half = e.half || 50, edge = j.w * 0.52 + half + 4; at(e, p.gen === 1 ? Math.min(q.gx, j.x - edge) : p.gen === 2 ? Math.min(Math.max(q.gx, j.x + edge), W - half - 6) : q.gx, q.under); } at(tag.heap, j.x, j.b); }
  if (step === 2) { at(tag.a, J[0].x, J[0].b); at(tag.b, J[1].x, J[1].b); }
}
function place() {   // the hint: left of the jar, or above the two jars
  const j = G.jars[0], two = step === 2, x = two ? (j.x + G.jars[1].x) / 2 - 52 : j.x - j.w / 2 - 114, y = two ? H - j.b + j.h + 26 : H - j.b + j.h * 0.14;
  scene.style.setProperty("--tx", x.toFixed(0) + "px"); scene.style.setProperty("--ty", y.toFixed(0) + "px");
}
function measure() { if (step === 0) hang.w = tag.jar.offsetWidth || hang.w; if (step === 1) for (const e of tag.g) e.half = e.offsetWidth / 2; }   // widths of the labels, taken again once the fonts are in
function names() {
  scene.dataset.s = step; tag.jar.hidden = step !== 0; for (const e of tag.g) e.hidden = step !== 1; tag.heap.hidden = step !== 1; tag.a.hidden = tag.b.hidden = step !== 2; $("tap").hidden = step === 1; measure(); tip.hidden = true;
  const n = bugs.filter(p => sent(p, rule)).length;
  cv.setAttribute("aria-label", step === 0 ? `A glass jar at dusk with ${bugs.length} glowing lightning bugs, one for each possible bug the free AIs flagged.` : step === 1
    ? `The same jar at night. ${bugs.length - 19} bugs have gone dark and lie at the bottom; ${slot[0]} new, ${slot[1]} minor and ${slot[2]} already found ones still glow outside it.`
    : `Two jars before dawn. Claude reads the ${n} in the left one; the ${bugs.length - n} in the right one are skipped.`);
}
function numbers() {
  const go = bugs.filter(p => sent(p, rule)), kept = [0, 1, 2].map(k => go.filter(p => p.gen === k).length), pct = Math.round(100 * go.length / bugs.length), i = KEYS.indexOf(rule);
  $("n-read").textContent = go.length; $("n-skip").textContent = bugs.length - go.length;
  $("d-pct").textContent = pct + "%"; $("d-say").textContent = RULE_SAY[rule];
  ["d-real", "d-minor", "d-known"].forEach((id, k) => { $(id).textContent = `${kept[k]} of ${slot[k]}`; $(id).parentNode.classList.toggle("lost", kept[k] < slot[k]); });
  const d = $("dial"); d.value = i; d.style.setProperty("--at", i / (KEYS.length - 1)); d.setAttribute("aria-valuetext", `${RULE_SAY[rule]} Claude reads ${pct}% of the leads.`);
}
function setStep(s) { if (s === step && G) return; letGo(); step = s; plan(s === 1 ? 1.1 : 0.8); names(); if (still) settle(130, 1 / 30); }
function setRule(k) { if (!RULES[k]) return; letGo(); rule = k; numbers(); if (step === 2) { plan(0.5); names(); } if (still) settle(110, 1 / 30); }

/* ---------- size, frames and the scroll ---------- */
function size() {
  const b = scene.getBoundingClientRect(); if (b.width < 160 || b.height < 100) return;   // too small to hold a jar: keep the last picture
  const w = Math.round(b.width), h = Math.round(b.height), d = Math.min(window.devicePixelRatio || 1, w > 900 ? 2 : 3); if (w === W && h === H && d === D) return;
  letGo(); const first = !W; W = w; H = h; D = d; wide = getComputedStyle(scene).getPropertyValue("--wide").trim() === "1";
  cv.width = Math.round(W * D); cv.height = Math.round(H * D); bg = []; cache.clear(); grass = paintGrass();
  const [e, g] = layer(120, 120), r = g.createRadialGradient(60, 60, 0, 60, 60, 60); r.addColorStop(0, "rgba(190,240,90,.5)"); r.addColorStop(0.5, "rgba(150,210,110,.16)"); r.addColorStop(1, "rgba(150,210,110,0)"); g.fillStyle = r; g.fillRect(0, 0, 120, 120); wash = e;
  measure();
  G = goal(step); place(); R = G.r;
  for (let i = 0; i < 2; i++) { const j = J[i], o = {...j}; Object.assign(j, G.jars[i]); if (!first) for (const p of bugs) if (p.jar === i && p.mode !== "star") { p.x = j.x + (p.x - o.x) / o.w * j.w; p.y = j.b + (p.y - o.b) / o.h * j.h; } }
  if (first) { const q = inner(J[0]); for (const p of bugs) { p.x = mix(q.l + 12, q.r - 12, rnd()); p.y = mix(q.t + 16, q.b - 10, rnd()); } settle(90); }
  for (const p of bugs) if (p.mode === "star") { const q = star(p); p.x = q.x; p.y = q.y; }
  draw();
}
function settle(n, dt = 1 / 60) { for (let i = 0; i < n; i++) tick(dt); if (W) draw(); }
let last = 0, frame = 0;
function loop(now) {
  frame = 0; if (!shown || document.hidden) { last = 0; return; }
  const dt = last ? Math.min((now - last) / 1000, 0.05) : 1 / 60; last = now;
  const n = dt > 0.024 ? 2 : 1; for (let i = 0; i < n; i++) tick(dt / n);
  draw(); frame = requestAnimationFrame(loop);
}
const run = () => { if (!still && !frame && shown && !document.hidden) frame = requestAnimationFrame(loop); };
const onView = new IntersectionObserver(e => { shown = e[e.length - 1].isIntersecting; if (shown) { last = 0; run(); } });
onView.observe(scene);
document.addEventListener("visibilitychange", () => { last = 0; run(); });
const resized = new ResizeObserver(size); resized.observe(scene);

const cards = [...document.querySelectorAll("[data-step]")];
function follow() { const line = innerHeight * (wide ? 0.68 : 0.86); let s = 0; for (const c of cards) if (c.getBoundingClientRect().top < line) s = +c.dataset.step; if (s !== step) setStep(s); }
addEventListener("scroll", follow, {passive: true});

/* ---------- fingers and mouse ---------- */
const spot = e => { const b = cv.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
let holdT = 0, start = null, told = 0;
const SAYS = ["Tap the glass", "Now drag some out", ""];
function hint(n) { if (n <= told) return; told = n; const t = $("tap"); if (SAYS[n]) t.firstElementChild.textContent = SAYS[n]; else t.classList.add("used"); }
function move(x, y) { const t = Math.max(T - ptr.at, 0.008); if (ptr.on) { ptr.vx = mix(ptr.vx, (x - ptr.x) / t, 0.6); ptr.vy = mix(ptr.vy, (y - ptr.y) / t, 0.6); } ptr.x = x; ptr.y = y; ptr.on = true; ptr.at = T; }
const nearOne = (x, y, far) => bugs.some(p => p.mode !== "hop" && Math.hypot(p.x - x, p.y - y) < far);
function down(x, y) {
  letGo(); ptr.on = false; move(x, y); ptr.vx = ptr.vy = 0; start = {x, y, t: performance.now(), moved: false, own: false, near: nearOne(x, y, reach())}; clearTimeout(holdT);
  holdT = setTimeout(() => { if (start && !start.moved) ptr.hold = start.own = true; }, 260);
}
function drag(x, y) {   // picks up what the pointer passes, also between two events of a fast move
  const wasX = ptr.x, wasY = ptr.y, n = Math.min(12, Math.ceil(Math.hypot(x - wasX, y - wasY) / (reach() * 0.7)) || 1);
  if (ptr.hold) { ptr.hold = false; take(x, y, reach() * 4, full()); }
  if (start && !start.first) { start.first = true; if (start.near) take(start.x, start.y, reach() * 1.7, full()); }   // a proper handful to begin with
  for (let i = 1; i <= n; i++) take(mix(wasX, x, i / n), mix(wasY, y, i / n), reach(), full());
  move(x, y); if (held.length) cv.style.cursor = "grabbing"; if (still) settle(4);
}
function up(isTouch) {
  clearTimeout(holdT); const tap = start && !start.moved && !ptr.hold, x = ptr.x, y = ptr.y;
  if (held.length) { letGo(); hint(2); }
  if (ptr.hold) for (const p of bugs) if (p.mode !== "hop") { const d = Math.hypot(p.x - x, p.y - y) || 1, a = Math.atan2(p.y - y, p.x - x), v = (260 + rnd() * 240) * Math.exp(-d / 260); p.vx += Math.cos(a) * v; p.vy += Math.sin(a) * v - 80; p.flare = 1; }
  ptr.hold = false; if (isTouch) ptr.on = false; start = null;
  if (tap) { if (!peek(x, y)) knock(x, y); }
  if (still) settle(100, 1 / 30);
}
function peek(x, y) {
  let best = null, bd = 22; if (step > 0) for (const p of bugs) if (p.gen >= 0) { const d = Math.hypot(p.x - x, p.y - y); if (d < bd) { bd = d; best = p; } }
  tip.hidden = !best; if (!best) return false;
  best.flare = 1; tip.querySelector("b").textContent = NAME[best.gen]; tip.querySelector("b").style.color = HUE[best.gen];
  const by = best.set === "A" ? "Qwen" : "Glimmer";
  tip.querySelector("span").textContent = `Flagged by ${by}. On a second look Qwen said “${SAY[best.q]}”` + (best.g === "-" ? "." : `, Glimmer said “${SAY[best.g]}”.`);
  const w = 212; at(tip, clamp(x - w / 2, 8, W - w - 8), y > H * 0.45 ? y - 104 : y + 22); return true;
}
cv.addEventListener("pointerdown", e => { if (e.pointerType === "touch") return; cv.setPointerCapture(e.pointerId); down(...spot(e)); });
cv.addEventListener("pointermove", e => {
  if (e.pointerType === "touch") return; const [x, y] = spot(e);
  if (start) { if (!start.moved && Math.hypot(x - start.x, y - start.y) > 5) { start.moved = true; clearTimeout(holdT); tip.hidden = true; } if (start.moved) drag(x, y); else move(x, y); return; }
  move(x, y); for (const p of bugs) if (Math.hypot(p.x - x, p.y - y) < reach()) p.flare = Math.max(p.flare, 0.6);   // a mouse passing over them lights them up
});
cv.addEventListener("pointerup", e => { if (e.pointerType !== "touch") up(false); });
cv.addEventListener("pointerleave", e => { if (e.pointerType !== "touch" && !start) ptr.on = false; });
cv.addEventListener("pointercancel", e => { if (e.pointerType !== "touch") { letGo(); start = null; ptr.hold = ptr.on = false; clearTimeout(holdT); } });
// A finger that starts on a bug, moves sideways or was held still carries them. A quick swipe up or down always scrolls the page.
cv.addEventListener("touchstart", e => { if (e.touches.length === 1) down(...spot(e.touches[0])); else if (start) up(true); }, {passive: true});
cv.addEventListener("touchmove", e => {
  if (e.touches.length !== 1 || !start) return; const [x, y] = spot(e.touches[0]), dx = Math.abs(x - start.x), dy = Math.abs(y - start.y), d = Math.hypot(dx, dy);
  if (!start.moved && d > 6) { start.moved = true; clearTimeout(holdT); tip.hidden = true; const quick = d / Math.max(1, performance.now() - start.t) > 0.22; start.own ||= dx > dy || start.near && !quick; }
  if (!start.own) return; if (e.cancelable) e.preventDefault(); if (start.moved) drag(x, y);
}, {passive: false});
for (const n of ["touchend", "touchcancel"]) cv.addEventListener(n, () => up(true));
cv.addEventListener("contextmenu", e => e.preventDefault());
$("tap").addEventListener("click", () => { const j = J[0]; knock(j.x + j.w * 0.2, j.b - j.h * 0.4); if (still) settle(100, 1 / 30); });
$("dial").addEventListener("input", e => setRule(KEYS[+e.target.value]));

numbers(); names(); size(); follow(); run();
document.fonts?.ready.then(() => { measure(); if (still) draw(); });
window.Jar = {settle, setStep, setRule, knock, bugs, J, held, lab: () => ({hang: {...hang}, spots: step === 1 ? spots() : null, cols: G.cols}), peek: () => ({step, rule, W, H, D, wide, R: +R.toFixed(2), modes: bugs.reduce((o, p) => (o[p.mode + p.jar] = (o[p.mode + p.jar] || 0) + 1, o), {}), hold: ptr.hold, on: ptr.on}), touch: {down, drag, up}};
}
