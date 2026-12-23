"use strict";
const $ = id => document.getElementById(id), calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const safe = t => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/* ---------- the Oracle and the Liquidator: they look, blink or think, and catch lightning ---------- */
const cast = [...document.querySelectorAll("#cast .one")], looks = document.querySelectorAll("#cast .look"), eyelids = document.querySelectorAll("#cast .lid"), halo = document.querySelector("#cast .halo");
const lids = (left, right = left) => { [left, right].forEach((v, i) => { eyelids[i].style.transform = `translateY(${-86 * v}px)`; }); halo.style.opacity = .4 * (left + right); };      // 1 = open, 0 = shut
const gaze = (x, y) => looks.forEach(e => { e.style.transform = `translate(${x}px,${y}px)`; });
const think = s => { cast[1].dataset.s = s; };                  // the businessman's eyes: loading circles, check marks ("yes") or crosses ("no")
const wait = ms => new Promise(r => setTimeout(r, ms));
const got = []; let who = 0, busy = 0, turns = 0, seen = true, set = 0, round = 0, at = 0, waiting = true;
async function blink() { if (busy || (who && round < 2)) return; lids(0); await wait(140); if (!busy) lids(1); }
if (!calm) (function later() { setTimeout(() => { blink(); later(); }, 2400 + Math.random() * 3000); })();

const TIPS = [[[[244, 46], [329, 16]], [[363, 25], [471, 52]], [[124, 75], [244, 46]]], [[[116, 150], [331, 92]], [[331, 92], [466, 173]], [[38, 251], [116, 150]]], [[[179, 215], [402, 190]], [[252, 258], [337, 205]], [[448, 174], [524, 193]]]];      // where the lightning jumps: the Oracle, the Liquidator, from one to the other
function bolt([ax, ay], [bx, by]) {
  let p = [[ax, ay], [bx, by]];
  for (let size = Math.min(46, 8 + Math.hypot(ax - bx, ay - by) * .3); size > 5; size *= .55) p = p.flatMap((a, i) => { const b = p[i + 1]; return b ? [a, [(a[0] + b[0]) / 2 + (Math.random() - .5) * size * .5, (a[1] + b[1]) / 2 + (Math.random() - .5) * size]] : [a]; });
  return "M" + p.map(q => q.map(v => v.toFixed(1)).join(" ")).join("L");
}
let zapping = 0;
function zap(strength = 1) {                       // one flash that fades: never more than one a second
  if (zapping && performance.now() - zapping < 1100) return;
  zapping = performance.now();
  const g = $("bolts"), n = strength > .6 ? 3 : 1;
  g.innerHTML = TIPS[round > 1 ? 2 : who].slice(0, n).map((t, i) => { const d = bolt(...t), c = i % 2 ? "#ff5fae" : "#6fc3ff"; return `<path d="${d}" stroke="${c}" stroke-width="13" opacity=".5" filter="url(#hum)"/><path d="${d}" stroke="${c}" stroke-width="5"/><path d="${d}" stroke="#fff" stroke-width="2"/>`; }).join("");
  if (calm) { g.style.opacity = .8; return; }
  g.getAnimations().forEach(a => a.cancel());
  g.animate([{ opacity: strength }, { opacity: strength * .75, offset: .35 }, { opacity: 0 }], { duration: 950, easing: "ease-out", fill: "forwards" });
}
function turn(to) { who = to; cast.forEach((e, i) => e.classList.toggle("on", i === who)); think("think"); lids(1); }
new IntersectionObserver(e => { seen = e[0].isIntersecting; }).observe($("cast"));
if (!calm) { setTimeout(() => zap(1), 700); setInterval(() => { if (document.hidden || !seen || busy) return; if (!round && waiting && ++turns < 7) turn(1 - who); zap(.7); }, 6000); }      // they swap by themselves only while somebody is still choosing, and not forever
$("cast").addEventListener("click", () => { if (!round && waiting && !busy) turn(1 - who); zap(1); });
async function react(right) {
  const me = ++busy; think(right ? "yes" : "no");
  if (right) { zap(1); lids(1, .08); await wait(520); } else { lids(.42); await wait(1100); }
  if (me === busy) { lids(1); busy = 0; }
}
const HAIR = [[[79, 143], [123, 75], [242, 45], [326, 13], [362, 24], [471, 49], [558, 108], [577, 164], [586, 232]], [[36, 247], [117, 148], [270, 105], [396, 99], [454, 157], [518, 247]]];      // where their hair ends
let reached = 0;
function reach(e) {                                 // thin lightning jumps from their hair to your finger or the mouse
  const now = performance.now(), m = $("cast").getScreenCTM(), g = $("reach"); if (now - reached < 75 || !m) return; reached = now;
  const p = [(e.clientX - m.e) / m.a, (e.clientY - m.f) / m.d], small = i => HAIR[i].map(([x, y]) => [x * .54 + (i ? 0 : 270), y * .54 + 165]);
  const near = (round > 1 ? [...small(0), ...small(1)] : HAIR[who]).map(t => [Math.hypot(t[0] - p[0], t[1] - p[1]), t]).filter(t => t[0] < 210).sort((a, b) => a[0] - b[0]).slice(0, 3); if (!near.length) return;
  g.innerHTML = near.map(([, t], i) => { const d = bolt(t, p), c = i % 2 ? "#ff5fae" : "#6fc3ff"; return `<path d="${d}" stroke="${c}" stroke-width="9" opacity=".35"/><path d="${d}" stroke="${c}" stroke-width="4"/><path d="${d}" stroke="#fff" stroke-width="1.7"/>`; }).join("") + `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="7" fill="#fff" stroke="#6fc3ff" stroke-width="5" stroke-opacity=".5"/>`;
  g.getAnimations().forEach(a => a.cancel()); g.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 420, easing: "ease-in", fill: "forwards" });
}
if (!calm) {                                        // their eyes and the lights behind them follow your finger or the mouse
  let last = null; const follow = e => { if (!last) requestAnimationFrame(() => { const r = $("cast").getBoundingClientRect(), x = last.clientX - r.x - r.width / 2, y = last.clientY - r.y - r.height * .8, d = Math.hypot(x, y) || 1, k = Math.min(1, d / 170); last = null;
    gaze(x / d * 11 * k, y / d * 9 * k); $("test").style.setProperty("--mx", (x / innerWidth).toFixed(3)); $("test").style.setProperty("--my", (y / innerHeight).toFixed(3)); }); last = e; };
  ["pointermove", "pointerdown"].forEach(k => $("test").addEventListener(k, e => { follow(e); reach(e); }, { passive: true }));
}
$("sky").innerHTML = Array.from({ length: 16 }, (_, i) => { const r = k => (Math.sin(i * 12.9898 + k * 78.233) * 43758.5453 % 1 + 1) % 1, near = i % 4 === 0, s = near ? 26 + r(1) * 20 : 8 + r(1) * 9; return `<i style="left:${(r(2) * 96).toFixed(1)}%;top:${(31 + r(3) * 62).toFixed(1)}%;width:${s.toFixed(0)}px;height:${s.toFixed(0)}px;--d:${near ? 70 : 24};--o:${near ? .5 : .85};--x:${(r(4) * 90 - 45).toFixed(0)}px;--y:${(r(5) * 80 - 40).toFixed(0)}px;--t:${(7 + r(6) * 9).toFixed(1)}s;--g:${(1.4 + r(7) * 2.6).toFixed(1)}s"></i>`; }).join("");

/* ---------- three short rounds: spot it, break it, check it ---------- */
const WORDS = /\b(def|return|if|not|for|let|const|await|async|function|require|external|onlyOwner|export|throw|new|try|except|raise|is|None|True|False|uint256|address|bool)\b/g;
function paint(code, mark) {                        // strings and keywords in colour; the marked part gets its own box
  const hue = t => t.split(/("[^"\n]*"|'[^'\n]*')/).map((s, i) => i % 2 ? `<span class="s">${safe(s)}</span>` : safe(s).replace(WORDS, '<span class="k">$1</span>')).join("");
  return code.split("\n").map(line => {
    const pad = line.match(/^ */)[0].length, body = line.slice(pad), i = mark ? body.indexOf(mark.trim()) : -1, m = mark && mark.trim();
    const text = i < 0 ? hue(body) : safe(body.slice(0, i)) + `<span class="hit">${safe(m)}</span>` + safe(body.slice(i + m.length));
    return `<span class="ln" style="margin-left:${pad * .6}em">${text || " "}</span>`;
  }).join("");
}
const SETS = [[0, 9, 7, 5, 8], [2, 1, 4, 6, 3]];           // five of the ten pairs from the practice test; whoever plays again gets the other five
const TITLES = [["Can you spot the bug?", "Three short rounds. Free AIs take a test like this too, and you can put one on your own computer."], ["Can you break his shop?", "Some bugs you can’t see. You have to try things."],
  ["Who do you believe?", "Most flags an AI raises are false alarms. Somebody has to decide."], ["That’s bug hunting", "Spot it. Try it on your own copy. Check it. Then tell the makers first."]];
const tell = (say, why) => { $("say").textContent = say; $("why").textContent = why; };
let go = null;
const next = (text, fn) => { $("next").hidden = !text; if (!text) return; $("next").textContent = text; go = fn; $("next").focus({ preventScroll: true }); const top = document.querySelector(".bubble").getBoundingClientRect().top; if (top < 0) document.querySelector(".bubble").scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" }); };
function dots() {
  $("count").textContent = round > 2 ? "Your score" : `Round ${round + 1} of 3: ${["spot it", "break it", "check it"][round]}`;
  $("pips").innerHTML = Array.from({ length: 9 }, (_, i) => `<i class="${i < got.length ? (got[i] ? "y" : "n") : i === got.length ? "now" : ""}${i === 5 || i === 6 ? " gap" : ""}"></i>`).join("");
}
function score(right, from) {                       // a right answer sends a little light up to its dot
  got.push(right); waiting = false; const dot = $("pips").children[got.length - 1], lit = () => { dot.classList.remove("now"); dot.classList.add(right ? "y" : "n"); };
  if (calm || !right) return lit();
  const s = document.createElement("span"), a = from.getBoundingClientRect(), x = a.x + a.width / 2, y = a.y + Math.min(a.height / 2, 60), t0 = performance.now(); s.className = "fly"; document.body.append(s);
  (function step(now) { const u = Math.min(1, Math.max(0, (now - t0) / 720)), e = u * u * (3 - 2 * u), b = dot.getBoundingClientRect(), up = Math.sin(u * Math.PI);
    s.style.transform = `translate(${x + (b.x + b.width / 2 - x) * e + up * 46}px,${y + (b.y + b.height / 2 - y) * e - up * 70}px) scale(${1.5 - .9 * u})`; if (u < 1) requestAnimationFrame(step); else { s.remove(); lit(); } })(t0);
}
function start(r) {
  round = r; at = 0; busy = 0; clearTimeout(timer); $("title").textContent = TITLES[r][0]; $("sub").textContent = TITLES[r][1]; $("cast").classList.toggle("duel", r > 1); $("cast").setAttribute("viewBox", r > 1 ? "0 150 600 324" : "0 0 600 474");
  $("shop").hidden = r !== 1; $("cards").hidden = r === 1 || r === 3; $("done").hidden = $("ai").hidden = r !== 3; $("hint").hidden = true; next(""); turn(r === 1 ? 1 : 0); [pair, open, claim, finish][r]();
  if (got.length) { zap(1); $("title").scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" }); }
}

/* round 1: which one is the bug? */
function pair() {
  const p = START.pairs[SETS[set][at]]; waiting = true; dots(); next(""); tell(at ? "Which one is the bug?" : "One of these two is a bug. Tap it.", p.ask); $("cards").className = "cards";
  $("cards").innerHTML = ["A", "B"].map((name, i) => { const bug = p.a === !i; return `<button type="button" class="code" data-bug="${bug ? 1 : ""}" aria-label="Piece ${name}"><span class="bar"><b>${name}</b><span class="tag">${p.file}</span></span><pre>${paint(bug ? p.bug : p.fine)}</pre></button>`; }).join("");
  if (at) { turn(1 - who); zap(.8); }
}
function choose(card) {
  const p = START.pairs[SETS[set][at]], right = !!card.dataset.bug;
  for (const c of $("cards").children) {
    c.disabled = true; c.classList.add(c.dataset.bug ? "bug" : "fine"); c.querySelector(".tag").textContent = c.dataset.bug ? "This is the bug" : "This one is fine";
    if (c.dataset.bug) c.querySelector("pre").innerHTML = paint(p.bug, p.mark);      // lit up only now, so nothing gives it away before
  }
  score(right, card); tell(right ? "That’s the bug." : "No, that one is fine.", `${p.why} ${p.good}`); react(right); next(at < 4 ? "Next pair" : "Round 2: break his shop", () => { if (at < 4) { at++; pair(); } else start(1); });
}

/* round 2: the businessman's shop has a bug, and the visitor gets to use it */
const num = n => String(n).replace("-", "−"), dollars = n => (n < 0 ? "−$" : "$") + Math.abs(n);
let count = 1, money = 5, fixed = false, tries = 0, helped = false, timer = 0;
function till(up) {
  const t = 4 * count, no = fixed && count < 1, had = up ? money + t : money; $("many").textContent = num(count); $("total").textContent = dollars(t); $("total").className = t < 0 ? "odd" : ""; $("money").textContent = dollars(money); $("money").className = up ? "up" : "";
  const rows = [["total = 4 * count", `4 × ${num(count)} = ${num(t)}`, no ? "off" : ""], ["money = money - total", `${had} − ${t < 0 ? `(${num(t)})` : t} = ${num(had - t)}`, no ? "off" : ""]]; if (fixed) rows.unshift(["if count < 1: refuse()", no ? "refused" : "fine", "new"]);
  $("run").innerHTML = rows.map(([code, now, c]) => `<p class="${c}">${code}<span>${no && c === "off" ? "never runs" : now}</span></p>`).join("");
}
function open() { waiting = true; dots(); count = 1; money = 5; fixed = helped = false; tries = 0; till(); tell("My shop is perfect. Try to leave with more money than you came with.", "You have $5, and a sticker costs $4."); timer = setTimeout(() => { if (round === 1 && waiting) $("hint").hidden = false; }, 16000); }
function buy() {
  const t = 4 * count, no = () => { $("shop").classList.remove("no"); void $("shop").offsetWidth; $("shop").classList.add("no"); };
  if (fixed) { if (count < 1) { no(); zap(.6); tell("Refused.", "One line of code, and the trick is dead."); } else tell("That still works.", "A good fix stops the trick and nothing else."); return; }
  if (!waiting) { if (t < 0 && money < 90) { money -= t; till(true); no(); zap(.7); tell("Hey! Stop that!", `Now you have ${dollars(money)}. That’s why a bug like this has to be fixed fast.`); } return; }      // go on, take some more
  if (t < 0) {
    money -= t; till(true); $("hint").hidden = true; clearTimeout(timer); think("no"); zap(1); score(!helped, $("money")); const n = -count;
    tell("Hey! My shop just paid you.", `You bought minus ${n === 1 ? "one sticker" : n + " stickers"}, so the total was ${dollars(t)}. Take that away from your money, and you get ${dollars(-t)} on top. Nobody checked the number.`);
    next("Fix his shop", () => { fixed = true; till(); think("yes"); zap(1); tell("Fixed, with one line.", "Now the shop refuses anything below one. Press Buy again and see. Only ever do this to your own code, or where you have permission."); next("Round 3: check a flag", () => start(2)); }); return;
  }
  if (++tries > 1) $("hint").hidden = false;
  if (t > money) { no(); tell("You can’t afford that.", "You have $5. Think smaller. A lot smaller."); } else if (!t) tell("Nothing for nothing.", "Zero stickers, zero dollars. You’re getting warmer."); else tell("Thank you!", "One sticker, $4. That’s how it should work, so here’s your money back. Now try a number nobody expects.");
}
$("less").addEventListener("click", () => { count = Math.max(count - 1, -9); till(); }); $("more").addEventListener("click", () => { count = Math.min(count + 1, 9); till(); }); $("buy").addEventListener("click", buy);
$("hint").addEventListener("click", () => { helped = true; count = -1; till(); $("hint").hidden = true; tell("Buy minus one sticker.", "No real customer would do that. That’s why nobody thought of it. Now press Buy."); $("buy").focus({ preventScroll: true }); });

/* round 3: an AI raised a flag. The two of them disagree about it, and the visitor decides */
const CLAIMS = [
  { file: "shop.py", flag: "A visitor could read the whole database here.", code: 'rows = query("SELECT title, price FROM products WHERE title = ?", (words,))', mark: "(words,)", real: false, win: 0,
    left: "The question mark keeps the visitor’s words apart from the command.", right: "A visitor types the words, and they go to the database.", why: "The database gets the words separately and never runs them. The AI saw a visitor next to a database, and jumped." },
  { file: "shop.py", flag: "The same order can be refunded twice.", code: 'def refund(order):\n    pay(order.customer, order.total)\n    return "Refunded"', mark: "pay(order.customer, order.total)", real: true, win: 1,
    left: "It pays back exactly what the customer paid. No more.", right: "Nothing writes down that this order was already paid back.", why: "Ask twice, get paid twice. The fix is to mark the order as refunded, and to do it before paying." },
  { file: "names.c", flag: "Nobody checks the length here. A long name writes past the end.", code: "static char name[64];\n\nstatic void save(const char *data, size_t len) {\n    memcpy(name, data, len);\n}\n\nvoid read_name(const char *data, size_t len) {\n    if (len >= 64) return;\n    save(data, len);\n}", mark: "memcpy(name, data, len);", real: false, win: 1,
    left: "There’s no check in that function at all. Look at it.", right: "Look further down. Longer names never get that far.", why: "The check is in the other function. Free AIs fall for this too, so our tools look things up before they decide." }];
function claim() {
  const c = CLAIMS[at], word = side => ((side === c.win) === c.real ? "It’s real" : "False alarm"), says = (side, name, text) => `<button type="button" class="says" data-win="${side === c.win ? 1 : ""}"><span>${name}</span><b>${word(side)}</b>${text}</button>`;
  waiting = true; busy = 0; dots(); next(""); think("think"); lids(1); tell("An AI flagged this. Is it real?", `“${c.flag}”`); $("cards").className = "cards duel";
  $("cards").innerHTML = `<div class="code"><span class="bar"><b>${c.file}</b><span class="tag">flagged</span></span><pre>${paint(c.code, c.mark)}</pre></div>` + says(0, "The businessman", c.left) + says(1, "The Oracle", c.right);
}
async function judge(b) {
  const c = CLAIMS[at], right = !!b.dataset.win; for (const e of $("cards").querySelectorAll(".says")) { e.disabled = true; e.classList.add(e.dataset.win ? "won" : "lost"); }
  score(right, b); tell(`${right ? "Right." : "No."} ${c.real ? "This one is real." : "It’s a false alarm."}`, c.why); busy = 1; think(c.win ? "no" : "yes"); lids(c.win ? 1 : .42, c.win ? .08 : .42); zap(1);
  next(at < 2 ? "Next flag" : "See my score", () => { if (at < 2) { at++; claim(); zap(.7); } else start(3); }); if (c.win) { await wait(560); if (!waiting && round === 2) lids(1); }
}

/* the end */
const span = v => { const a = Math.min(...v), b = Math.max(...v); return a === b ? `${a}` : `${a} ${b - a === 1 ? "or" : "to"} ${b}`; };
function finish() {
  const n = got.filter(Boolean).length; dots(); waiting = false; think(n > 6 ? "yes" : "think");
  tell(`You got ${n} of 9.`, n === 9 ? "All nine. You don’t need us." : n > 6 ? "Good eye. Now imagine doing that for ten hours. That’s what the AI is for." : n > 4 ? "Not bad. Free AIs miss some too." : "Everyone starts somewhere, and now you know how it works.");
  const m = [...new Set([START.sizes[64][0], START.sizes[16][0]])].map(t => START.models.find(x => x.tag === t)).filter(x => x && x.score), r = START.record;      // our pick for a big computer, and for a laptop
  $("ai").textContent = `Free AIs get ten pairs like these in one go, and nobody tells them where to look. ${m.map(x => `${x.name} found ${span(x.score.found)} of 10`).join(", and ")}. Then comes the hard part: of ${r.read.toLocaleString("en-US")} flags we checked, ${r.real} were real.`;
}
$("cards").addEventListener("click", e => { const c = e.target.closest("button"); if (c && waiting) (round ? judge : choose)(c); });
$("next").addEventListener("click", () => go && go());
$("again").addEventListener("click", () => { got.length = 0; set = 1 - set; start(0); });
start(0);

/* ---------- which AI, which commands ---------- */
const command = (el, text) => { el.innerHTML = text.split(" ").map(w => `<span>${safe(w)}</span>`).join(" "); };      // breaks between words, never inside one
document.querySelectorAll(".cmd code").forEach(el => command(el, el.textContent));
const lights = (kind, v) => `<span class="row ${kind}" aria-hidden="true">${Array.from({ length: 10 }, (_, i) => `<i class="${i < v ? "on" : ""}"></i>`).join("")}</span>`;
const middle = v => [...v].sort((a, b) => a - b)[v.length >> 1];
let room = 16;
const about = s => (s.minutes < 1.5 ? "a minute" : `${Math.round(s.minutes)} minutes`);
const long = h => (h ? `<span class="facts long">A whole hunt: kept <b>${h.kept} of 10</b> bugs${h.lost.length ? `, threw out <b>${h.lost.length === 1 ? "a real one" : `${h.lost.length} real ones`}</b>` : ""}, blamed ${h.blamed ? `<b>${h.blamed}</b> good piece${h.blamed > 1 ? "s" : ""}` : "nothing good"}, ${h.over ? "over " : ""}${h.minutes} minutes</span>` : "");
function card(m, on, best) {
  const s = m.score;
  return `<button type="button" class="m" data-tag="${m.tag}" aria-pressed="${on}"><span class="top"><b>${m.name}</b>${best ? '<em>Our pick</em>' : ""}</span>
<span class="facts">${m.download} GB download, free${s && s.holds ? `, uses ${s.holds} of memory while it works` : ""}</span>${s
    ? `<span class="lights"><span>Found <b>${span(s.found)} of 10</b> bugs</span>${lights("f", middle(s.found))}<span>Blamed <b>${span(s.blamed)} of 10</b> good pieces</span>${lights("w", middle(s.blamed))}</span>${long(m.hunt)}`
    : '<span class="facts">It’s taking the test now. Its score goes here.</span>'}</button>`;
}
function fit(gb, tag) {
  room = gb;
  document.querySelectorAll(".pick button").forEach(b => b.setAttribute("aria-pressed", String(+b.dataset.gb === gb)));
  const list = START.sizes[gb].map(t => START.models.find(m => m.tag === t)), m = list.find(x => x.tag === tag) || list[0], s = m && m.score, worst = s ? Math.min(...s.found) : 10;
  $("model").innerHTML = m ? list.map((x, i) => card(x, x === m, i === 0 && list.length > 1 && x.score)).join("") + (s ? `<p class="fine-print">We gave each one the test ${s.runs} times on a Mac with 64 GB. The lights show the middle run. ${m.hunt ? "The whole hunt reads the same code as one little project and takes a second look at every flag. Each did that once. " : ""}${m.name} took about ${about(s)} per test. A laptop can take several times as long, and we haven’t tested Windows or Linux.${worst >= 8 ? "" : ` <b>Don’t trust ${m.name} on its own.</b> Its worst run found only ${worst}, so check every flag it raises and expect it to miss things.`}</p>` : "")
    : '<div class="m"><span class="top"><b>Not tested yet</b></span><span class="facts">Small ones do fit in 16 GB, but we don’t know yet how many bugs they catch. If you try one, run the test in step 4 before you trust it.</span></div>';
  const name = m ? m.tag : "NAME";
  command($("pull"), `ollama pull ${name}`); command($("practice"), `python3 $HOME/lightning-bugs/glitch.py --practice --model ${name}`);
  $("size").textContent = m ? `This is ${m.name}, a ${m.download} GB download, so it can take a while.${m.pc ? ` On Windows, use the name ${m.pc} here and in step 4.` : ""}` : "Put the model’s name in place of NAME. The list is on ollama.com/library.";
}
$("model").addEventListener("click", e => { const b = e.target.closest("button.m"); if (b) { fit(room, b.dataset.tag); document.querySelector(`.m[data-tag="${b.dataset.tag}"]`).focus({ preventScroll: true }); } });
document.querySelector(".pick").addEventListener("click", e => { if (e.target.dataset.gb) fit(+e.target.dataset.gb); });
fit(room);
document.addEventListener("click", async e => {
  const b = e.target.closest(".cmd button"); if (!b) return;
  const code = b.previousElementSibling;
  try { await navigator.clipboard.writeText(code.textContent); b.textContent = "Copied"; }
  catch { getSelection().selectAllChildren(code); b.textContent = "Selected"; }
  setTimeout(() => { b.textContent = "Copy"; }, 1600);
});
