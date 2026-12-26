"use strict";
const $ = id => document.getElementById(id), calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const safe = t => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"), wait = ms => new Promise(r => setTimeout(r, ms));
const AI = { qwen: { name: "Qwen", color: "#d9ff4f" }, glimmer: { name: "Glimmer", color: "#74c7ff" } }, WHO = ["qwen", "glimmer"];      // the Liquidator speaks for Qwen, the Oracle for Glimmer
const L = LOCKS.locks, BUGS = L.filter(l => l.bug).length, T = LOCKS.tests;
const total = a => L.reduce((s, l) => s + l[a].seconds, 0), foundBy = a => L.filter(l => l.bug && l[a].right).length, blamedBy = a => L.filter(l => !l.bug && l[a].wrong.length);
const minutes = s => `${Math.floor(s / 60)} min ${s % 60} s`, hours = s => `${Math.floor(s / 3600)} hours ${Math.round(s % 3600 / 60)} minutes`;

/* ---------- lightning and sparks, on a canvas over one part of the page ---------- */
function bolt(a, b, wild = .2) {
  let p = [a, b];
  for (let size = Math.min(44, Math.hypot(a[0] - b[0], a[1] - b[1]) * wild); size > 3; size *= .54) p = p.flatMap((q, i) => { const r = p[i + 1]; return r ? [q, [(q[0] + r[0]) / 2 + (Math.random() - .5) * size, (q[1] + r[1]) / 2 + (Math.random() - .5) * size]] : [q]; });
  return p;
}
class Fx {
  constructor(canvas) { this.c = canvas; this.g = canvas.getContext("2d"); this.beams = new Map(); this.sparks = []; this.arcs = []; this.on = false; this.last = 0; new ResizeObserver(() => this.size()).observe(canvas.parentElement); this.size(); }
  size() { const r = this.c.parentElement.getBoundingClientRect(), d = Math.min(2, window.devicePixelRatio || 1); this.c.width = Math.round(r.width * d); this.c.height = Math.round(r.height * d); this.g.setTransform(d, 0, 0, d, 0, 0); this.w = r.width; this.h = r.height; }
  at(el) { const a = el.getBoundingClientRect(), b = this.c.getBoundingClientRect(); return [a.x + a.width / 2 - b.x, a.y + a.height / 2 - b.y]; }
  beam(id, from, to, color) { const b = this.beams.get(id); if (b) { b.from = from; b.to = to; } else this.beams.set(id, { from, to, now: to, color, k: 0, paths: [], made: 0 }); this.go(); }      // a living beam that glides to its new place
  off(id) { const b = this.beams.get(id); if (b) b.dying = true; }
  arc(a, b, color) { this.arcs.push({ p: bolt(a, b), color, life: 1 }); this.go(); }
  burst(x, y, color, n = 14) { if (calm) return; for (let i = 0; i < n; i++) { const d = Math.random() * 6.283, v = 40 + Math.random() * 170; this.sparks.push({ x, y, vx: Math.cos(d) * v, vy: Math.sin(d) * v - 60, life: 1, fade: 1.3 + Math.random() * 1.3, color: i % 3 ? color : "#ffffff", r: 1 + Math.random() * 1.7 }); } this.go(); }
  go() { if (!this.on) { this.on = true; this.last = performance.now(); requestAnimationFrame(t => this.draw(t)); } }
  stroke(p, color, k, thick = 1) { const g = this.g; g.beginPath(); p.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); for (const [w, a, c] of [[12, .13, color], [5.5, .3, color], [2.4, .95, color], [.9, 1, "#ffffff"]]) { g.lineWidth = w * thick; g.globalAlpha = a * k; g.strokeStyle = c; g.stroke(); } }
  draw(t) {
    const g = this.g, dt = Math.min(.05, (t - this.last) / 1000); this.last = t; g.clearRect(0, 0, this.w, this.h); g.lineCap = g.lineJoin = "round"; g.globalCompositeOperation = "lighter";
    for (const [id, b] of this.beams) {
      b.k = Math.max(0, Math.min(1, b.k + (b.dying ? -4 : 5) * dt)); if (b.dying && !b.k) { this.beams.delete(id); continue; }
      const e = 1 - Math.exp(-dt * 16); b.now = [b.now[0] + (b.to[0] - b.now[0]) * e, b.now[1] + (b.to[1] - b.now[1]) * e];
      if (!b.paths.length || (!calm && t - b.made > 65)) { b.paths = b.from.map(f => [f, bolt([0, 0], [1, 0].map((_, i) => b.now[i] - f[i]), .16)]); b.made = t; }
      for (const [f, p] of b.paths) this.stroke(p.map(q => [q[0] + f[0], q[1] + f[1]]), b.color, b.k, .8);
      const r = g.createRadialGradient(...b.now, 0, ...b.now, 26); r.addColorStop(0, b.color); r.addColorStop(1, "transparent"); g.globalAlpha = .5 * b.k; g.fillStyle = r; g.fillRect(b.now[0] - 26, b.now[1] - 26, 52, 52);
    }
    this.arcs = this.arcs.filter(a => (a.life -= dt * 2.6) > 0); for (const a of this.arcs) this.stroke(a.p, a.color, a.life, .8);
    this.sparks = this.sparks.filter(s => (s.life -= dt * s.fade) > 0);
    for (const s of this.sparks) { s.vy += 330 * dt; s.x += s.vx * dt; s.y += s.vy * dt; g.globalAlpha = Math.min(1, s.life * 1.6); g.strokeStyle = s.color; g.lineWidth = s.r * 1.6; g.beginPath(); g.moveTo(s.x, s.y); g.lineTo(s.x - s.vx * .03, s.y - s.vy * .03); g.stroke(); }
    g.globalAlpha = 1; if (this.beams.size || this.arcs.length || this.sparks.length) requestAnimationFrame(n => this.draw(n)); else { this.on = false; g.clearRect(0, 0, this.w, this.h); }
  }
}

/* ---------- the two of them, looking over the wall ---------- */
const cast = [...document.querySelectorAll("#cast .one")], faces = [$("face-glimmer"), $("face-qwen")];      // [0] = the Oracle, [1] = the Liquidator
faces.forEach((f, i) => { f.innerHTML = cast[i].innerHTML; }); faces[1].dataset.s = "think";
const eyelids = document.querySelectorAll(".lid"), halos = document.querySelectorAll(".halo");
const lids = v => { eyelids.forEach(e => { e.style.transform = `translateY(${-86 * v}px)`; }); halos.forEach(e => { e.style.opacity = .8 * v; }); };                       // 1 = open, 0 = shut
const look = (i, x, y, who = cast) => { who[i].querySelector(".look").style.transform = `translate(${x}px,${y}px)`; }, think = s => { cast[1].dataset.s = s; };      // his eyes: loading circles, check marks or crosses
const small = (i, [x, y]) => [x * .54 + (i ? 0 : 270), y * .54 + 165], EYES = [[[212.9, 382], [367.8, 382]], [[282.6, 370], [443.3, 370]]];
const HAIR = [[[79, 143], [123, 75], [242, 45], [326, 13], [362, 24], [471, 49], [558, 108], [577, 164], [586, 232]], [[36, 247], [117, 148], [270, 105], [396, 99], [454, 157], [518, 247]]];
const spot = (svg, over, [x, y]) => { const m = svg.getScreenCTM(), b = over.c.getBoundingClientRect(); return [x * m.a + m.e - b.x, y * m.d + m.f - b.y]; };
const fx = new Fx($("fx")), onStage = (i, p) => spot($("cast"), fx, small(i, p));
function gaze(i, [x, y], who = cast, at = p => onStage(i, p)) { const [a, b] = at([(EYES[i][0][0] + EYES[i][1][0]) / 2, 375]), d = Math.hypot(x - a, y - b) || 1, k = Math.min(1, d / 120); look(i, (x - a) / d * 11 * k, (y - b) / d * 9 * k, who); }
if (!calm) (function later() { setTimeout(async () => { lids(0); await wait(130); lids(1); later(); }, 2600 + Math.random() * 3200); })();

/* ---------- the wall ---------- */
const wall = $("locks");
wall.innerHTML = L.map(l => `<button type="button" class="lock" data-n="${l.n}" tabindex="${l.n === 1 ? 0 : -1}" aria-label="Lock ${l.n}"><svg viewBox="0 0 40 46" aria-hidden="true"><path class="sh" d="M11 23V14a9 9 0 0 1 18 0v9"/><rect class="bd" x="4" y="20" width="32" height="24" rx="6"/><text x="20" y="37.6">${l.n}</text></svg><i class="q"></i><i class="g"></i></button>`).join("");
const lock = [...wall.children]; let phase = "before", picked = 0, taps = 0;
const tell = (say, why, more = "") => { $("say").textContent = say; $("why").textContent = why; $("more").innerHTML = more; };
const rattle = e => { if (calm) return; e.classList.remove("rattle"); void e.offsetWidth; e.classList.add("rattle"); };

/* the race: both AIs read the 40 copies again, with the real time each answer took */
const SPEED = 1200, race = { t: 0, at: [0, 0], found: [0, 0], last: 0 }, ends = WHO.map(a => { let s = 0; return L.map(l => (s += l[a].seconds)); });
function board() { WHO.forEach((a, k) => { $("n-" + a).textContent = race.found[k]; }); const m = Math.floor(Math.min(race.t, Math.max(...WHO.map(total))) / 60); $("clock").textContent = `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")} min`; }
function verdict(k, i) {                             // one AI is through with one lock
  const a = WHO[k], l = L[i], e = lock[i], x = l[a];
  if (l.bug && x.right) { race.found[k]++; e.classList.add(a); if (!e.classList.contains("open")) { e.classList.add("open"); fx.burst(...fx.at(e), "#ff5fae", 12); } else fx.burst(...fx.at(e), AI[a].color, 4); }
  else if (x.wrong.length) { e.classList.add(a, "blamed"); rattle(e); }
}
function start() {
  if (phase === "race") return; phase = "race"; picked = 0; race.t = 0; race.at = [0, 0]; race.found = [0, 0]; race.told = false; lock.forEach(e => { e.className = "lock"; }); $("send").hidden = true; $("arena").classList.add("busy"); think("think"); board();
  tell("They read every line, one lock at a time.", `These are the real minutes they took, ${SPEED.toLocaleString("en-US")} times faster. When one of them finds the mistake, the lock springs open.`, '<div class="two"><button type="button" class="hint" data-do="skip">Skip to the end</button></div>');
  if (calm) return finish(); race.last = performance.now(); requestAnimationFrame(step);
}
function step(now) {
  if (phase !== "race") return; race.t += Math.min(.1, (now - race.last) / 1000) * SPEED; race.last = now;
  WHO.forEach((a, k) => {
    while (race.at[k] < L.length && ends[k][race.at[k]] <= race.t) verdict(k, race.at[k]++);
    const who = 1 - k; if (race.at[k] < L.length) { const p = fx.at(lock[race.at[k]]); fx.beam(a, EYES[who].map(e => onStage(who, e)), p, AI[a].color); gaze(who, p); } else { fx.off(a); if (!k) think("yes"); look(who, 0, 0); if (!race.told) { race.told = true; const other = AI[WHO[1 - k]].name; $("say").textContent = `${AI[a].name} is through: ${race.found[k]} of ${BUGS}.`; $("why").textContent = `It took ${hours(total(a))}. ${other} is still reading.`; } }
  });
  board(); if (race.at.every(n => n >= L.length)) finish(); else requestAnimationFrame(step);
}
function finish() {
  WHO.forEach((a, k) => { while (race.at[k] < L.length) { const i = race.at[k]++, l = L[i], e = lock[i]; if (l.bug && l[a].right) { race.found[k]++; e.classList.add(a, "open"); } else if (l[a].wrong.length) e.classList.add(a, "blamed"); } fx.off(a); look(1 - k, 0, 0); });
  race.t = Infinity; board(); phase = "after"; think("yes"); $("arena").classList.remove("busy"); $("arena").classList.add("done");
  L.forEach((l, i) => { if (!l.bug) setTimeout(() => lock[i].classList.add("fine"), calm ? 0 : 90 * (i % 8)); lock[i].setAttribute("aria-label", `Lock ${l.n}, ${l.bug ? "broken: " + l.title : "good"}`); });
  L.filter(l => l.bug && WHO.some(a => !l[a].right) || !l.bug && WHO.some(a => l[a].wrong.length)).forEach(l => lock[l.n - 1].classList.add("odd")); summary();
}
function summary() {
  picked = 0; lock.forEach(e => e.classList.remove("on")); const missed = L.find(l => l.bug && !l.qwen.right), blamed = blamedBy("qwen")[0];
  tell(`Glimmer found all ${foundBy("glimmer")}. Qwen found ${foundBy("qwen")}.`, `Glimmer blamed none of the six good locks, and Qwen blamed one. All of it ran on one Mac, for free: ${hours(total("glimmer"))} for Glimmer, ${hours(total("qwen"))} for Qwen.`,
    `<p class="try">Tap any lock to see what was wrong with it.</p><div class="two"><button type="button" class="go" data-n="${missed.n}">The one Qwen missed</button><button type="button" class="go plain" data-n="${blamed.n}">The good one it blamed</button><button type="button" class="hint" data-do="again">Run it again</button></div>`); reveal();
}
const marked = t => safe(t).replace(/\[\[/g, "<mark>").replace(/\]\]/g, "</mark>");
function change(l) {                                 // the line as it should be, and as it is in this copy
  const row = (c, name, t) => `<p class="${c}"><span>${name}</span><code>${marked(t)}</code></p>`;
  return `<div class="diff">${l.was ? row(l.now ? "was" : "was cut", l.now ? "Right" : "Missing here", l.was) : ""}${l.now ? row("now", l.was ? "This copy" : "Added in this copy", l.now) : ""}</div>`;
}
function show(n) {
  const l = L[n - 1]; picked = n; lock.forEach((e, i) => { e.classList.toggle("on", i === n - 1); e.tabIndex = i === n - 1 ? 0 : -1; }); if (!calm) { WHO.forEach((a, k) => { if (l[a].right || l[a].wrong.length) fx.arc(onStage(1 - k, EYES[1 - k][k]), fx.at(lock[n - 1]), AI[a].color); }); [0, 1].forEach(i => gaze(i, fx.at(lock[n - 1]))); }
  const said = WHO.slice().reverse().map(a => { const x = l[a], name = AI[a].name, t = minutes(x.seconds), q = w => `<q>${safe(w)}</q>`;
    return `<p class="ai ${a}">${l.bug ? (x.right ? `<b>${name} found it</b> in ${t}: ${q(x.right)}${x.wrong.length ? ` It also flagged a line that was fine.` : ""}` : `<b>${name} missed it.</b> It read for ${t} and said nothing was wrong.`) : x.wrong.length ? `<b>${name} blamed it anyway</b> after ${t}: ${q(x.wrong[0])} That line is right, just as it is.` : `<b>${name} left it alone</b> after ${t}.`}</p>`; }).join("");
  const effect = !l.bug ? "" : `We tried ${T.good + T.bad} test signatures on it. It ${[l.fakes ? `lets in ${l.fakes} of the ${T.bad} bad ones` : "", l.owners ? `refuses ${l.owners} of the ${T.good} good ones` : ""].filter(Boolean).join(" and ")}.`;
  tell(l.bug ? l.title : "Nothing is wrong with this one", l.bug ? l.why : `It gets all ${T.good + T.bad} test signatures right. We mixed in six good copies to see whether the AIs would blame them.`,
    `${l.bug ? change(l) + `<p class="effect">${effect}</p>` : ""}${said}<div class="two step"><button type="button" class="hint" data-n="${n > 1 ? n - 1 : L.length}">Lock ${n > 1 ? n - 1 : L.length}</button><button type="button" class="hint" data-do="back">The result</button><button type="button" class="hint" data-n="${n < L.length ? n + 1 : 1}">Lock ${n < L.length ? n + 1 : 1}</button></div>`);
  $("tag").textContent = `Lock ${n}`; $("tag").className = l.bug ? "bad" : "ok"; $("tag").hidden = false; reveal();
}
function reveal() { if (phase !== "after") return; $("tag").hidden = !picked; const c = $("card").getBoundingClientRect(); if (innerWidth < 900 && c.bottom > innerHeight - 8) { const top = $("wall").getBoundingClientRect().top; if (top > 12 || c.top > innerHeight * .8) $("wall").scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" }); } }
const LOOKS = ["Looks fine from here, doesn’t it?", "This one looks fine too.", "You can’t tell from the outside. You have to read the code."];
function touch(e) { const n = +e.dataset.n; if (phase === "after") return n !== picked && show(n); if (phase === "before") { rattle(e); $("say").textContent = LOOKS[Math.min(taps++, 2)]; } }
wall.addEventListener("click", e => { const b = e.target.closest(".lock"); if (b) touch(b); });
wall.addEventListener("keydown", e => { const cols = getComputedStyle(wall).gridTemplateColumns.split(" ").length, d = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols, ArrowUp: -cols }[e.key], i = lock.indexOf(document.activeElement); if (!d || i < 0) return; e.preventDefault(); const to = lock[(i + d + L.length) % L.length]; lock.forEach(x => { x.tabIndex = -1; }); to.tabIndex = 0; to.focus(); if (phase === "after") touch(to); });
$("card").addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; if (b.dataset.n) show(+b.dataset.n); else if (b.dataset.do === "skip") finish(); else if (b.dataset.do === "again") start(); else if (b.dataset.do === "back") { summary(); $("tag").hidden = true; } });
$("send").addEventListener("click", start);

/* a finger or the mouse on the wall: lightning jumps to it, and the locks it passes rattle or show what's inside */
let under = null, reached = 0;
function drag(e) {
  if (phase === "race") return; const b = $("fx").getBoundingClientRect(), p = [e.clientX - b.x, e.clientY - b.y], now = performance.now(), over = document.elementFromPoint(e.clientX, e.clientY), k = over && over.closest(".lock");
  if (!calm) { [0, 1].forEach(i => gaze(i, p)); if (now - reached > 80) { reached = now; const near = [0, 1].flatMap(i => HAIR[i].map(h => [onStage(i, h), i])).map(([h, i]) => [Math.hypot(h[0] - p[0], h[1] - p[1]), h, i]).sort((x, y) => x[0] - y[0])[0]; if (near[0] < 230) fx.arc(near[1], p, near[2] ? AI.qwen.color : AI.glimmer.color); } }
  if (k === under) return; under = k; if (!k) return; if (phase === "before") rattle(k); else if (e.pointerType !== "mouse" || e.buttons) show(+k.dataset.n);
}
$("arena").addEventListener("pointermove", drag, { passive: true });
$("sky").innerHTML = Array.from({ length: 16 }, (_, i) => { const r = k => (Math.sin(i * 12.9898 + k * 78.233) * 43758.5453 % 1 + 1) % 1, near = i % 4 === 0, s = near ? 26 + r(1) * 20 : 8 + r(1) * 9; return `<i style="left:${(r(2) * 96).toFixed(1)}%;top:${(8 + r(3) * 84).toFixed(1)}%;width:${s.toFixed(0)}px;height:${s.toFixed(0)}px;--o:${near ? .4 : .8};--x:${(r(4) * 90 - 45).toFixed(0)}px;--y:${(r(5) * 80 - 40).toFixed(0)}px;--t:${(7 + r(6) * 9).toFixed(1)}s;--g:${(1.4 + r(7) * 2.6).toFixed(1)}s"></i>`; }).join("");
tell(`From out here, all ${L.length} look fine.`, `Each lock is a copy of one small program. It checks signatures, so that only the owner can spend the coins. In ${BUGS} copies one little thing is broken. The other six are good.`); board();

/* ---------- now you: cut a fake key that still opens the lock ---------- */
const KEYS = [      // three of the 34, as a toy: a tooth is a 1, a gap is a 0, and the check works exactly like the broken line does
  { n: 14, real: "1101110110110111", rule: "half", say: "Here’s the owner’s key. Cut a fake that still opens the lock.", why: "Tap a tooth to cut it off, tap a gap to fill it. Then try your key.", hint: "Watch the little lights. It only looks at one side.", won: "It’s open, and it never looked at the bottom side.", because: "All 16 have to match. This copy stops after 8.", life: "In real life a faker still has to hit 8 numbers by luck. That’s hard, but 18 quintillion times easier than 16." },
  { n: 30, real: "1111011001101101", rule: "text", say: "This one looks at both sides. Fool it anyway.", why: "Watch where the little lights stop.", hint: "It stops at the first gap. Change something after that.", won: "It’s open. It gave up at the first gap.", because: "A gap is a zero. This copy compares like text, and in this language a text ends at the first zero.", life: "In real life about 1 key in 256 starts with a zero. For that one, 1 random try in 256 gets in." },
  { n: 23, real: "1011011111011011", rule: "mix", say: "This one checks every single tooth. There’s still a way in.", why: "It looks at the top and the bottom together.", hint: "Make the same mistake twice: once on top, and once right below it.", won: "It’s open. Your two mistakes cancelled each other out.", because: "This copy mixes both sides together before it compares them, and two equal mistakes disappear.", life: "In real life that makes faking 18 quintillion times easier. It’s still hard, but nowhere near as hard as it should be." }];
const toy = new Fx($("toyfx")), half = 8; let round = 0, fake = [], tries = 0, solved = false, busy = false, good = false; const done = [];
const speak = (say, why) => { $("tsay").textContent = say; $("twhy").textContent = why; };
const tell2 = (n, life) => { const l = L[n - 1]; $("tcard").innerHTML = `<p class="effect first">On the wall, this is lock ${n}: “${l.title}”</p>${change(l)}<p class="why">${life}</p><p class="ai">The AIs only got the code and one page of rules. ${WHO.slice().reverse().map(a => (l[a].right ? `${AI[a].name} found it in ${minutes(l[a].seconds)}` : `${AI[a].name} missed it`)).join(", ")}.</p>`; $("tcard").hidden = false; };
function bench() {
  const K = KEYS[round]; $("tooth").innerHTML = Array.from({ length: 16 }, (_, i) => { const has = fake[i] === "1", same = fake[i] === K.real[i]; return `<button type="button" class="tooth ${i < half ? "up" : "down"}${has ? " has" : ""}${same ? "" : " new"}" data-i="${i}" aria-pressed="${has}" aria-label="${i < half ? "Top" : "Bottom"} ${i % half + 1}: ${has ? "tooth" : "gap"}${same ? "" : ", changed"}"><i></i><u></u></button>`; }).join("");
}
function dots() { $("tcount").textContent = round > 3 ? "You broke four of them" : `Lock ${round + 1} of 4`; $("tpips").innerHTML = [0, 1, 2, 3].map(i => `<i class="${done[i] ? "y" : i === round ? "now" : ""}"></i>`).join(""); }
function lay(r) {
  round = r; tries = 0; solved = busy = good = false; $("big").classList.remove("open", "no"); dots(); $("key").hidden = $("try").hidden = r > 2; $("box").hidden = r !== 3; $("tcard").hidden = $("tnext").hidden = $("tgood").hidden = $("tdone").hidden = true; $("try").classList.remove("plain"); if (r < 3) { fake = [...KEYS[r].real]; bench(); speak(KEYS[r].say, KEYS[r].why); }
  if (r === 3) { $("num").value = 120; bulbs(); speak("The last one has to remember a number that can reach 480.", "It keeps it in one byte: eight lights. Drag the number up and watch them."); }
}
const plan = { half: K => Array.from({ length: half }, (_, i) => [i]), text: K => Array.from({ length: 16 }, (_, i) => [i]), mix: K => Array.from({ length: half }, (_, i) => [i, i + half]), all: K => Array.from({ length: 16 }, (_, i) => [i]) };
async function attempt() {
  const K = KEYS[round], cells = [...$("tooth").children], wrong = i => fake[i] !== K.real[i], rule = good ? "all" : K.rule; if (busy) return; cells.forEach(c => c.classList.remove("ok", "bad")); $("big").classList.remove("open", "no");
  if (!fake.some((_, i) => wrong(i))) return speak("That’s still the owner’s key.", "Of course it opens. Change at least one tooth.");
  busy = true; let stop = null;
  for (const group of plan[rule](K)) {
    const bad = group.filter(wrong).length % 2 === 1; group.forEach(i => cells[i].classList.add(bad ? "bad" : "ok")); if (!calm) await wait(rule === "mix" ? 150 : 95);
    if (bad) { stop = group; break; } if (rule === "text" && K.real[group[0]] === "0") break;
  }
  busy = false;
  if (stop) {
    $("big").classList.add("no"); const at = stop[0], where = rule === "mix" ? `Something is off at number ${at + 1}.` : `Tooth ${at % half + 1} ${at < half ? "on top" : "at the bottom"} is wrong.`;
    if (good) return speak("The good lock says no.", `${where} It compares all 16, and one wrong tooth is enough.`);
    tries++; return speak(`Refused. ${where}`, tries > 1 ? K.hint : "Put that one back and try another.");
  }
  $("big").classList.add("open"); toy.burst(...toy.at($("big")), "#ff5fae", 26); if (solved) return; solved = true; done[round] = true; dots();
  speak(K.won, K.because); tell2(K.n, K.life); $("try").classList.add("plain"); $("tnext").textContent = round < 2 ? "Next lock" : "The last one"; $("tnext").hidden = $("tgood").hidden = false;
}
function bulbs() {
  const n = +$("num").value, b = n & 255; $("real").textContent = n; $("kept").textContent = b; $("kept").className = n === b ? "" : "off";
  $("bits").innerHTML = [256, 128, 64, 32, 16, 8, 4, 2, 1].map(v => `<span class="${v === 256 ? "none" : ""}${n & v ? " on" : ""}"><i></i>${v}</span>`).join("");
  if (n > 255 && !solved) { solved = true; done[3] = true; dots(); toy.burst(...toy.at($("bits").firstChild), "#ff5fae", 20);
    speak("There. It would need a ninth light.", "256 looks like 0 to this lock. It counts wrong and refuses the real owner."); tell2(9, `This is the one Qwen read right past. In our test the lock refused ${L[8].owners} of the ${T.good} good signatures.`); $("tdone").hidden = false; }
}
$("tooth").addEventListener("click", e => { const b = e.target.closest(".tooth"); if (!b || busy) return; const i = +b.dataset.i; fake[i] = fake[i] === "1" ? "0" : "1"; $("big").classList.remove("open", "no"); bench(); $("tooth").children[i].focus({ preventScroll: true }); if (!calm) toy.burst(...toy.at($("tooth").children[i]), "#ffd45e", 5); });
$("try").addEventListener("click", attempt); $("num").addEventListener("input", bulbs);
$("toy").addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; const d = b.dataset.do; if (d === "next") { lay(round + 1); $("toy").scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" }); } if (d === "over") { done.length = 0; lay(0); } if (d === "good") { good = true; attempt().then(() => { good = false; }); } });
lay(0);

/* ---------- do they catch their own mistakes? 69 flags, looked at again ---------- */
const again = new Fx($("checkfx")), C = LOCKS.checks, line = { qwen: "", glimmer: "" }; let turn = 0;
const order = rows => [...rows].sort((a, b) => a.lock - b.lock || b.real - a.real), mine = (mode, a) => order(C[mode].filter(f => f.by === a));
WHO.forEach(a => { $("f-" + a).innerHTML = mine("own", a).map(f => `<i title="Lock ${f.lock}"></i>`).join(""); $("c-" + a).textContent = `${mine("own", a).length} flags`; });
const WORDS = {
  own: ["67 of 69 right. But two real bugs are gone.", "Both wrong flags are out. But Qwen also threw out lock 8, and Glimmer threw out lock 11. Each of them saw the mistake and let it go, because it couldn’t think of a way to use it. But there is one: lock 8 lets in 6 of the 90 bad signatures, and lock 11 lets in one.", '<p class="ai qwen"><b>Qwen on lock 8:</b> <q>The textual deviation is real … But falling through changes nothing observable</q></p><p class="ai glimmer"><b>Glimmer on lock 11:</b> <q>The dispatch quirk is real … But passing that length check does not accept the signature</q></p>'],
  other: ["All 69 right.", "When they swap, both wrong flags are out and all 67 real ones stay. What one of them lets go, the other one keeps.", ""],
  sentence: ["All 69 right, and each on its own.", "We told them one thing more: if there are rules and the code breaks one, that’s a bug, even if you can’t see a way to use it. That was all it took.", ""] };
async function judge(mode) {
  const me = ++turn; document.querySelectorAll("#modes button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.mode === mode))); let right = 0; const all = C[mode].length, put = (e, f) => { e.className = `${f.kept ? "kept" : "out"}${f.kept === f.real ? "" : " lost"}`; e.title = `Lock ${f.lock}: ${f.kept ? "kept" : "thrown out"}${f.kept === f.real ? "" : ", but it was a real bug"}`; right += f.kept === f.real; $("calls").textContent = right; };
  WHO.forEach(a => { [...$("f-" + a).children].forEach(e => { e.className = ""; }); }); $("calls").textContent = 0; faces[1].dataset.s = "think"; $("legend").hidden = true; $("of").textContent = `of ${all} right`; $("csay").textContent = "They’re looking …"; $("cwhy").textContent = ""; $("cmore").innerHTML = "";
  await Promise.all(WHO.map(async a => { const looker = mode === "other" ? WHO.find(x => x !== a) : a, who = looker === "qwen" ? 1 : 0, at = p => spot(faces[who], again, p), rows = mine(mode, a), cells = $("f-" + a).children;
    for (let i = 0; i < rows.length; i++) { if (me !== turn) return; if (!calm) { const p = again.at(cells[i]); again.beam(looker, EYES[who].map(at), p, AI[looker].color); gaze(who, p, faces, at); await wait(70); } put(cells[i], rows[i]); } again.off(looker); look(who, 0, 0, faces); if (who) faces[1].dataset.s = "yes"; }));
  if (me !== turn) return; const n = C[mode].filter(f => f.kept === f.real).length, lost = C[mode].filter(f => f.real && !f.kept).length; if (n !== right) return; $("csay").textContent = WORDS[mode][0]; $("cwhy").textContent = WORDS[mode][1]; $("cmore").innerHTML = WORDS[mode][2]; $("legend").hidden = !lost; $("cbubble").scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
}
$("modes").addEventListener("click", e => { if (e.target.dataset.mode) judge(e.target.dataset.mode); });

/* ---------- copy buttons ---------- */
document.querySelectorAll(".cmd code").forEach(el => { el.innerHTML = el.textContent.split(" ").map(w => `<span>${safe(w)}</span>`).join(" "); });
document.addEventListener("click", async e => {
  const b = e.target.closest(".cmd button"); if (!b) return; const code = b.previousElementSibling;
  try { await navigator.clipboard.writeText(code.textContent); b.textContent = "Copied"; } catch { getSelection().selectAllChildren(code); b.textContent = "Selected"; }
  setTimeout(() => { b.textContent = "Copy"; }, 1600);
});
$("r-read").textContent = LOCKS.record.read.toLocaleString("en-US"); $("r-real").textContent = LOCKS.record.real;
