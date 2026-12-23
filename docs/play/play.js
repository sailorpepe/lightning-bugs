"use strict";
(() => {
const N = 2893, BLUE = 280, TAU = Math.PI * 2, $ = id => document.getElementById(id), app = $("app"), calm = matchMedia("(prefers-reduced-motion:reduce)").matches;
const ISSUES = "https://github.com/litecoin-project/litecoin/";
/* Eight flags the free AI really raised, in plain words, with the real lines of code (Litecoin Core v24.0.1-rc2). */
const CARDS = [
 {claim: "The welcome screen tells new users they need 496 GB. That’s Bitcoin’s number, not Litecoin’s.", code: "m_assumed_blockchain_size = 496;", real: true, short: "The welcome screen says 496 GB",
  why: "Litecoin’s chain is about 240 GB, so newcomers are told double. We reported it.", link: "Read the report", url: ISSUES + "issues/1191"},
 {claim: "This grabs the first item without checking that there is one. An empty list would crash it.", code: "out = psbtxs[0]; // Copy the first one", real: false, short: "An empty list would crash it",
  why: "Only one command ever gets here, and it turns empty lists away first.", proof: "if (txs.empty()) {\n    throw JSONRPCError(RPC_INVALID_PARAMETER, \"Parameter 'txs' cannot be empty\");"},
 {claim: "The backup fee jumped from 0 to 200,000. That looks like a mistake.", code: "static const CAmount DEFAULT_FALLBACK_FEE = 200'000;", real: false, short: "The backup fee jumped to 200,000",
  why: "The 0 is Bitcoin’s. 200,000 is Litecoin’s own choice, and its last release had the same number."},
 {claim: "There’s a spelling mistake in a log message. It says “Braodcast”.", code: "LogPrintf(\"ReattemptInitialBraodcast: Removing transaction %s\\n\", …);", real: true, short: "“Braodcast” is misspelled",
  why: "Yes, a typo counts. Most of the real ones were about this small. It’s fixed now.", link: "See the fix", url: ISSUES + "pull/1190"},
 {claim: "This splits the amount by the number of people you’re paying. Pay nobody, and it divides by zero.", code: "recipients.Sum() / recipients.size()", real: false, short: "Paying nobody divides by zero",
  why: "You can’t pay nobody. The wallet stops you before it gets this far.", proof: "if (vecSend.empty()) {\n    return util::Error{_(\"Transaction must have at least one recipient\")};"},
 {claim: "The payments list shows what you sent, but it leaves out the fee.", code: "BitcoinUnits::format(…, wtx->credit + wtx->debit, …)", real: true, short: "The payments list leaves out the fee",
  why: "Send 1 LTC with a 0.0141 fee and the list still says 1.0, so it no longer adds up to your balance. We reported it.", link: "Read the report", url: ISSUES + "issues/1191"},
 {claim: "The Send screen lost its buttons for private (MWEB) payments, so you can’t make them any more.", code: "- connect(ui->pushButtonMWEBPegIn, …);\n- connect(ui->pushButtonMWEBPegOut, …);", real: false, short: "Private payments are gone from the Send screen",
  why: "The buttons are gone, the payments aren’t. The new version can tell from the address. The AI checked its own work on this one and still got it wrong."},
 {claim: "Someone left test code in. With network debugging on, every transaction that arrives is written to the log in full.", code: "LogPrint(BCLog::NET, \"serialized tx: %s\\n\", HexStr(vRecv));", real: true, burn: true, short: "Test code dumps every transaction into the log",
  why: "Litecoin merged our fix on 14 December. That line is gone.", link: "See the fix", url: ISSUES + "pull/1190"}];
const AI = CARDS.filter(c => c.real).length, MANY = CARDS.length;

/* ---- the lights ---- */
let W = 0, H = 0, dpr = 1, T = 0, at = "start", round = 0, picks = [], hero = null, bolts = [], busy = 0;
const F = n => new Float32Array(n), x = F(N), y = F(N), vx = F(N), vy = F(N), hx = F(N), hy = F(N), k = F(N), size = F(N), lum = F(N), ph = F(N), sp = F(N), col = F(N * 3), late = F(N);
let seed = 2726; const rnd = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296, gauss = () => Math.sqrt(-2 * Math.log(rnd() * .999999 + 1e-9)) * Math.cos(TAU * rnd());
for (let i = 0; i < N; i++) { ph[i] = rnd() * TAU; sp[i] = .6 + rnd() * .9; k[i] = 12 + rnd() * 16; const u = rnd() * .6, c = i < BLUE ? [80, 205, 255] : [205 + 50 * u, 255 - 48 * u, 70 + 7 * u]; for (let j = 0; j < 3; j++) col[i * 3 + j] = c[j] / 255; }
const look = {form: 0, glow: 1, size: 1, formTo: 0, glowTo: 1, sizeTo: 1};
const win = () => W / H >= 1 ? [W / 2 - .002 * H, .555 * H] : [W / 2 - .0016 * H, .455 * H];
const pad = document.createElement("canvas"), pc = pad.getContext("2d", {willReadFrequently: true});
function shape(text, cx, cy, mw, mh) {                       // where 2,893 lights go to spell a word
 pad.width = Math.ceil(W); pad.height = Math.ceil(H); pc.font = "700 200px " + getComputedStyle(app).getPropertyValue("--big"); const m = pc.measureText(text), tall = m.actualBoundingBoxAscent + m.actualBoundingBoxDescent, px = 200 * Math.min(mw / m.width, mh / tall);
 pc.font = `700 ${px}px ` + getComputedStyle(app).getPropertyValue("--big"); const q = px / 200; pc.fillStyle = "#fff"; pc.fillText(text, cx - m.width * q / 2, cy + (m.actualBoundingBoxAscent - m.actualBoundingBoxDescent) * q / 2);
 const d = pc.getImageData(0, 0, pad.width, pad.height).data, pts = []; for (let yy = 0; yy < pad.height; yy++) for (let xx = 0; xx < pad.width; xx++) if (d[(yy * pad.width + xx) * 4 + 3] > 140) { let z = 0; for (let b = 0; b < 11; b++) z |= ((xx >> b & 1) << 2 * b) | ((yy >> b & 1) << 2 * b + 1); pts.push([z, xx, yy]); }
 if (pts.length < 200) return false; pts.sort((a, b) => a[0] - b[0]); const P = Array.from({length: N}, (_, i) => pts[Math.floor(i * pts.length / N)]), lane = mw * .12;
 const to = P.map(p => [p[1] + gauss() * lane, p]).sort((a, b) => a[0] - b[0]), me = Array.from({length: N}, (_, i) => [x[i] + gauss() * lane, i]).sort((a, b) => a[0] - b[0]);
 for (let j = 0; j < N; j++) { const i = me[j][1], p = to[j][1]; hx[i] = p[1] + (rnd() - .5) * 1.4; hy[i] = p[2] + (rnd() - .5) * 1.4; late[i] = T + rnd() * .45; } look.formTo = 1; return true;
}
function roam() { for (let i = 0; i < N; i++) { hx[i] = W * (-.04 + 1.08 * rnd()); hy[i] = H * (rnd() < .9 ? -.02 + .70 * Math.pow(rnd(), .85) : .68 + .34 * rnd()); late[i] = T + rnd() * .3; } look.formTo = 0; }
function kick(px, py, power, reach) { for (let i = 0; i < N; i++) { const dx = x[i] - px, dy = y[i] - py, d = Math.hypot(dx, dy) + 1, f = power * Math.exp(-d / reach); if (f > 4) { vx[i] += dx / d * f; vy[i] += dy / d * f; } } }

/* ---- lightning ---- */
function crack(ax, ay, bx, by, rough = .2) { let P = [[ax, ay], [bx, by]]; for (let r = 0; r < 5; r++) { const Q = [P[0]]; for (let i = 1; i < P.length; i++) { const [a, b] = [P[i - 1], P[i]], dx = b[0] - a[0], dy = b[1] - a[1], o = (Math.random() - .5) * 2 * rough; Q.push([(a[0] + b[0]) / 2 - dy * o, (a[1] + b[1]) / 2 + dx * o], b); } P = Q; } return P; }
function zap(ax, ay, bx, by, life = .16, wide = 1, pink = false) { if (!calm && bolts.length < 40) bolts.push({ax, ay, bx, by, life, wide, pink, born: T, P: null, n: 0}); }
function near(px, py, lo, hi) { for (let q = 0; q < 60; q++) { const i = Math.floor(Math.random() * N), d = Math.hypot(x[i] - px, y[i] - py); if (d > lo && d < hi) return i; } return -1; }
function strike(px, py, many, pink) { for (let q = 0; q < many; q++) { const a = Math.random() * TAU, r = Math.max(W, H) * .8; zap(px + r * Math.cos(a), py + r * Math.sin(a), px, py, .22 + Math.random() * .12, 1.5, pink && q % 2 === 0); } }

/* ---- drawing ---- */
const glc = $("gl"), arc = $("arc"), ac = arc.getContext("2d"); let gl = null, buf = null, uni = null, data = F((N + 8) * 7), flat = null, sprite = null, dirty = false;
function setup() {
 gl = glc.getContext("webgl", {alpha: true, premultipliedAlpha: true, antialias: false, depth: false}); if (!gl) { flat = glc.getContext("2d"); sprite = document.createElement("canvas"); return; }
 const mk = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); return o; }, pr = gl.createProgram();
 gl.attachShader(pr, mk(gl.VERTEX_SHADER, "attribute vec2 p;attribute float s;attribute vec4 c;uniform vec3 r;varying vec4 v;void main(){v=c;gl_Position=vec4(p.x/r.x*2.-1.,1.-p.y/r.y*2.,0.,1.);gl_PointSize=s*r.z;}"));
 gl.attachShader(pr, mk(gl.FRAGMENT_SHADER, "precision mediump float;varying vec4 v;void main(){float d=length(gl_PointCoord-.5)*2.;if(d>1.)discard;float g=pow(1.-d,2.6),h=smoothstep(.34,.10,d);vec3 o=v.rgb*g*.62+mix(v.rgb,vec3(1.),.62)*h;o*=v.a;gl_FragColor=vec4(o,max(max(o.r,o.g),o.b));}"));
 gl.linkProgram(pr); gl.useProgram(pr); buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, data.byteLength, gl.DYNAMIC_DRAW);
 [["p", 2, 0], ["s", 1, 2], ["c", 4, 3]].forEach(([n, c, o]) => { const l = gl.getAttribLocation(pr, n); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, c, gl.FLOAT, false, 28, o * 4); });
 uni = gl.getUniformLocation(pr, "r"); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.clearColor(0, 0, 0, 0);
}
function put(n, px, py, s, r, g, b, a) { const o = n * 7; data[o] = px; data[o + 1] = py; data[o + 2] = s; data[o + 3] = r; data[o + 4] = g; data[o + 5] = b; data[o + 6] = a; }
function resize() {
 const r = app.getBoundingClientRect(); if (!r.width || !r.height) return; W = r.width; H = r.height; dpr = Math.min(window.devicePixelRatio || 1, 2.5); for (const c of [glc, arc]) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); } if (gl) gl.viewport(0, 0, glc.width, glc.height); place();
}
function cardTop() { const c = $("card"), b = parseFloat(getComputedStyle(c).bottom) || 0; return H - c.offsetHeight - b; }
function place() {                                          // what the lights do on each screen
 if (at === "start") { const top = 72, low = $("start").getBoundingClientRect().height ? H - $("start").offsetHeight : H * .5, roomy = Math.max(90, low - top - 8), mh = Math.min(roomy * .86, 250); shape("2,893", W / 2, top + roomy * .46, Math.min(W * .9, 680), mh) || roam(); look.glowTo = 1; look.sizeTo = 1; }
 else if (at === "done") { const low = cardTop(), room = low - 66; room > 80 ? shape(`${picks.filter(p => p.ok).length}/${MANY}`, W / 2, 62 + room / 2, W * .8, Math.min(room * .8, 250)) : roam(); look.glowTo = 1; look.sizeTo = 1; }
 else { roam(); look.glowTo = at === "card" ? .5 : .8; look.sizeTo = 1.5; }
}

/* ---- one frame ---- */
const finger = {on: false, x: 0, y: 0, last: 0, reach: 60}; let prev = 0, beat = 0, idle = 0;
function step(dt) {
 T += dt; const e = 1 - Math.exp(-dt * 5); look.form += (look.formTo - look.form) * e; look.glow += (look.glowTo - look.glow) * e; look.size += (look.sizeTo - look.size) * e; const drift = 46 * (1 - look.form) + 2.2, R = 96, R2 = R * R, f = finger.on; beat = music.beat();
 for (let i = 0; i < N; i++) {
  const go = T > late[i] ? 1 : 0, s = sp[i], tx = hx[i] + drift * Math.sin(T * s * .7 + ph[i]), ty = hy[i] + drift * Math.cos(T * s * .9 + ph[i] * 1.7), kk = (look.form > .3 ? k[i] : k[i] * .22) * go, c = 2 * Math.sqrt(kk) * .72 + .6;
  let ax = (tx - x[i]) * kk - vx[i] * c, ay = (ty - y[i]) * kk - vy[i] * c;
  if (f) { const dx = x[i] - finger.x, dy = y[i] - finger.y, d2 = dx * dx + dy * dy; if (d2 < R2) { const d = Math.sqrt(d2) + .5, p = Math.max(0, 1 - d / R) ** 1.5 * 9800; ax += (dx - dy * .45) / d * p; ay += (dy + dx * .45) / d * p; } }
  vx[i] += ax * dt; vy[i] += ay * dt; x[i] += vx[i] * dt; y[i] += vy[i] * dt;
 }
 if (hero) moveHero(dt);
 if (f && !calm && T - finger.last > .055) { finger.last = T; const i = near(finger.x, finger.y, 40, 150); if (i >= 0) zap(finger.x, finger.y, x[i], y[i], .11, .8); }
 if (at === "start" && !calm && T - idle > 5.5) { idle = T; const i = Math.floor(Math.random() * N); kick(hx[i], hy[i], 420, 46); for (let q = 0; q < 3; q++) { const j = near(x[i], y[i], 30, 150); if (j >= 0) zap(x[i], y[i], x[j], y[j], .2); } }
}
function draw() {
 const pulse = 1 + .42 * beat, base = (4.6 + Math.min(W, 700) * .0062) * look.size, g = look.glow;
 for (let i = 0; i < N; i++) { const tw = .62 + .38 * Math.sin(T * (2.2 + sp[i] * 2.6) + ph[i]), v = Math.min(1, Math.hypot(vx[i], vy[i]) / 900), o = i * 3; put(i, x[i], y[i], (base + 5 * v) * (.8 + .4 * sp[i]) * (1 + .22 * beat), col[o], col[o + 1], col[o + 2], g * (tw * pulse + .5 * v) * .92); }
 let n = N;
 if (hero) { const a = hero.a, c = hero.c, b = 1 + .12 * Math.sin(T * 9) + .2 * beat; put(n++, hero.x, hero.y, 210 * hero.z * b, c[0], c[1], c[2], .34 * a); put(n++, hero.x, hero.y, 92 * hero.z * b, c[0], c[1], c[2], .75 * a); put(n++, hero.x, hero.y, 40 * hero.z, 1, 1, 1, 1.1 * a); }
 if (gl) { gl.clear(gl.COLOR_BUFFER_BIT); gl.uniform3f(uni, W, H, dpr); gl.bufferSubData(gl.ARRAY_BUFFER, 0, data); gl.drawArrays(gl.POINTS, 0, n); }
 else { flat.setTransform(dpr, 0, 0, dpr, 0, 0); flat.clearRect(0, 0, W, H); flat.globalCompositeOperation = "lighter"; for (let i = 0; i < n; i++) { const o = i * 7, s = data[o + 2]; flat.globalAlpha = Math.min(1, data[o + 6]); flat.fillStyle = `rgb(${data[o + 3] * 255 | 0},${data[o + 4] * 255 | 0},${data[o + 5] * 255 | 0})`; flat.beginPath(); flat.arc(data[o], data[o + 1], s * (i < N ? .22 : .3), 0, TAU); flat.fill(); } }
 if (bolts.length || dirty) {
  ac.setTransform(dpr, 0, 0, dpr, 0, 0); ac.clearRect(0, 0, W, H); dirty = bolts.length > 0; ac.globalCompositeOperation = "lighter"; ac.lineJoin = ac.lineCap = "round"; bolts = bolts.filter(b => T - b.born < b.life);
  for (const b of bolts) { if (!b.P || b.n++ % 3 === 0) b.P = crack(b.ax, b.ay, b.bx, b.by); const a = 1 - (T - b.born) / b.life; ac.beginPath(); b.P.forEach((p, i) => i ? ac.lineTo(p[0], p[1]) : ac.moveTo(p[0], p[1])); for (const [w, s] of [[11, b.pink ? `rgba(255,45,140,${.16 * a})` : `rgba(60,170,255,${.16 * a})`], [4.5, b.pink ? `rgba(255,90,170,${.4 * a})` : `rgba(80,228,255,${.4 * a})`], [1.6, `rgba(255,255,255,${.95 * a})`]]) { ac.lineWidth = w * b.wide; ac.strokeStyle = s; ac.stroke(); } }
 }
}
function frame(now) { requestAnimationFrame(frame); const dt = Math.min(.034, (now - prev) / 1000 || .016); prev = now; if (W < 2) return; step(dt); draw(); }

/* ---- the one you have to catch ---- */
const GREEN = [.8, 1, .28], GOLDEN = [1, .8, .3], ROSE = [1, .18, .55];
function release() { const i = Math.floor(Math.random() * N); hero = {x: x[i], y: y[i], a: 0, z: .4, c: GREEN.slice(), mode: "fly", t: 0, p: Math.random() * TAU, q: Math.random() * TAU, to: null}; }
function moveHero(dt) {
 const h = hero; h.t += dt; let tx = h.x, ty = h.y, e = 1 - Math.exp(-dt * 6);
 if (h.mode === "fly") { const rx = Math.min(W * .36, 420), ry = Math.min(H * .22, 230), cy = H * .37, s = calm ? 0 : 1; tx = W / 2 + s * (rx * Math.sin(h.t * .83 + h.p) + rx * .22 * Math.sin(h.t * 2.3)); ty = cy + s * (ry * Math.sin(h.t * 1.21 + h.q) + 16 * Math.sin(h.t * 3.1)); h.a += (1 - h.a) * e; h.z += (.92 - h.z) * e; e = 1 - Math.exp(-dt * 4); if (!calm && Math.random() < dt * 5) { const i = near(h.x, h.y, 30, 110); if (i >= 0) zap(h.x, h.y, x[i], y[i], .14, .7); } }
 else if (h.mode === "wait") { tx = W / 2; ty = Math.max(104, cardTop() - 46) + (calm ? 0 : 5 * Math.sin(h.t * 2.2)); h.z += (1 - h.z) * e; }
 else if (h.mode === "real") { const s = $("slots").children[round].getBoundingClientRect(), o = app.getBoundingClientRect(), u = Math.max(0, h.t - .7); h.c = h.t < .35 ? ROSE : GOLDEN; if (h.t < .7) h.z = 1 + .8 * Math.exp(-h.t * 5); else { tx = s.left - o.left + 8; ty = s.top - o.top + 8; h.z += (.2 - h.z) * e; e = 1 - Math.exp(-dt * 7); if (u > .55) { light(round); hero = null; return; } } }
 else if (h.mode === "dud") { h.a = h.t < .5 ? (Math.sin(h.t * 60) > 0 ? .9 : .25) : Math.max(0, h.a - dt * 1.6); h.vy = (h.vy || 0) + 260 * dt * (h.t > .5); h.y += (h.vy || 0) * dt; if (h.t > .55) light(round); if (h.a <= 0) hero = null; return; }
 h.x += (tx - h.x) * e; h.y += (ty - h.y) * e;
}
function light(i) { const li = $("slots").children[i], c = CARDS[i]; if (!li.dataset.done) { li.dataset.done = 1; li.className = c.real ? "real" : "no"; li.setAttribute("aria-label", c.real ? "real" : "false alarm"); } }

/* ---- the song, and small sounds in its key ---- */
const music = (() => {
 let ctx = null, out = null, clip = null, src = null, vol = null, zero = 0, on = false, ready = null, want = "calm";
 const load = () => ready ||= (async () => { if (navigator.audioSession) try { navigator.audioSession.type = "playback"; } catch {} ctx = new (window.AudioContext || window.webkitAudioContext)(); ctx.resume(); { const q = ctx.createBufferSource(); q.buffer = ctx.createBuffer(1, 1, 22050); q.connect(ctx.destination); q.start(0); } out = ctx.createGain(); out.gain.value = .85; out.connect(ctx.destination); const raw = atob(window.SONG.data), b = new Uint8Array(raw.length); for (let i = 0; i < raw.length; i++) b[i] = raw.charCodeAt(i); clip = await new Promise((ok, no) => ctx.decodeAudioData(b.buffer, ok, no)); })();
 const loop = name => { if (!clip) return; const now = ctx.currentTime, t = src ? zero + Math.ceil((now + .06 - zero) * 2) / 2 : now + .05, [a, b] = window.SONG[name]; if (src) { vol.gain.setValueAtTime(vol.gain.value, t - .02); vol.gain.linearRampToValueAtTime(0, t + .03); src.stop(t + .05); } src = ctx.createBufferSource(); vol = ctx.createGain(); src.buffer = clip; src.loop = true; src.loopStart = a; src.loopEnd = b; src.connect(vol).connect(out); vol.gain.setValueAtTime(0, t); vol.gain.linearRampToValueAtTime(name === "drop" ? .9 : .8, t + .02); src.start(t, a); zero = t; };
 const tone = (f, d, g, when = 0, type = "sine", to = f) => { if (!on || !ctx) return; const t = ctx.currentTime + when, o = ctx.createOscillator(), v = ctx.createGain(); o.type = type; o.frequency.setValueAtTime(f, t); o.frequency.exponentialRampToValueAtTime(to, t + d); v.gain.setValueAtTime(0, t); v.gain.linearRampToValueAtTime(g, t + .006); v.gain.exponentialRampToValueAtTime(.0001, t + d); o.connect(v).connect(out); o.start(t); o.stop(t + d + .02); };
 const bell = (n, g = .12, when = 0) => { const f = 440 * 2 ** (n / 12); tone(f, 1.5, g, when); tone(f * 2.004, .8, g * .4, when); tone(f * 3.01, .4, g * .18, when); };
 return {
  async set(v) { on = v; $("snd").setAttribute("aria-pressed", v); $("snd").classList.toggle("quiet", !v); if (v) { try { if (ctx) ctx.resume(); await load(); await ctx.resume(); if (!src) loop(want); } catch { on = false; $("snd").classList.add("quiet"); $("snd").setAttribute("aria-pressed", false); } } else if (ctx) ctx.suspend(); },
  away(gone) { if (ctx && on) gone ? ctx.suspend() : ctx.resume(); }, get on() { return on; }, part(name) { if (want === name) return; want = name; if (on && clip) loop(name); },
  beat() { if (!on || !src || !ctx || ctx.state !== "running") return 0; const p = ((ctx.currentTime - zero) * 2) % 1; return p < 0 ? 0 : Math.exp(-p * 4.5); },
  caught() { bell(12, .13); bell(17, .10, .07); }, right() { [12, 17, 21, 24].forEach((n, i) => bell(n, .11, i * .07)); }, wrong() { tone(196, .5, .16, 0, "triangle", 110); }, dud() { tone(300, .35, .10, .45, "sine", 70); }, boom() { tone(110, 1.1, .5, 0, "sine", 38); }
 };
})();

/* ---- the game ---- */
const show = (id, v) => { $(id).hidden = !v; };
function go(to) { at = to; app.dataset.at = to; show("start", to === "start"); show("catch", to === "catch"); show("slots", to !== "start"); }
function rings() { $("slots").innerHTML = CARDS.map((_, i) => `<li aria-label="bug ${i + 1}"></li>`).join(""); }
function begin(sound) { if (sound) music.set(true); round = 0; picks = []; music.part("calm"); rings(); kick(W / 2, H * .3, 1500, 300); strike(W / 2, H * .3, 5); chase(); }
function chase() { hero = null; go("catch"); $("prompt").textContent = round ? (round === MANY - 1 ? "Last one" : "Catch the next one") : "Catch the bright one"; [...$("slots").children].forEach((l, i) => l.classList.toggle("now", i === round)); place(); release(); }
function open(px, py) {
 if (at !== "catch" || !hero) return; const c = CARDS[round]; music.caught(); if (px !== undefined) for (let q = 0; q < 4; q++) zap(px, py, hero.x, hero.y, .3, 1.4); kick(hero.x, hero.y, 900, 120);
 $("claim").textContent = c.claim; $("code").textContent = c.code; $("code").className = ""; $("code").style.cssText = ""; show("ask", true); show("pick", true); show("code", true); show("told", false); show("after", false); show("end", false); $("card").style.maxHeight = ""; $("card").scrollTop = 0; go("card"); hero.mode = "wait"; hero.t = 0; look.glowTo = .5; $("card").focus({preventScroll: true}); busy = T + .35;
}
function pick(real) {
 if (at !== "card" || $("pick").hidden || T < busy) return; const c = CARDS[round], ok = real === c.real; picks[round] = {real, ok}; const h = hero || {x: W / 2, y: 120};
 $("verdict").textContent = c.real ? "Real bug." : "False alarm."; $("verdict").className = c.real ? "real" : ""; $("you").textContent = ok ? (c.real ? "You got it." : "You got it. It fooled the AI.") : (c.real ? "It got past you." : "It fooled you and the AI."); $("why").textContent = c.why;
 $("more").innerHTML = c.url ? `<a href="${c.url}" target="_blank" rel="noopener">${c.link}</a>` : ""; show("more", !!c.url); $("next").textContent = round === MANY - 1 ? "See your score" : "Next bug";
 show("ask", false); show("pick", false); show("told", true); show("after", true); if (c.proof) { $("code").textContent = c.proof; $("code").className = "gone"; }
 if (hero) { hero.mode = c.real ? "real" : "dud"; hero.t = 0; } else light(round);
 ok ? music.right() : music.wrong(); if (c.real) { strike(h.x, h.y, c.burn ? 12 : 7, true); kick(h.x, h.y, 1400, 170); } else music.dud();
 if (c.burn) { music.boom(); music.part("drop"); burn(); } $("next").focus({preventScroll: true});
}
function burn() {                                           // lightning runs along the line and takes it out
 const el = $("code"), t0 = T + .3, d = 1.5, end = () => { el.style.cssText = ""; el.className = "gone"; el.textContent = "// line removed"; }; if (calm) return end();
 (function run() { if (at !== "card" || !el.isConnected) return; const p = (T - t0) / d; if (p >= 1) return end(); if (p > 0) { const r = el.getBoundingClientRect(), o = app.getBoundingClientRect(), bx = r.left - o.left + 14 + p * (r.width - 28), by = r.top - o.top + r.height / 2, m = `linear-gradient(90deg,#0002 ${p * 100}%,#000 ${p * 100 + 3}%)`; el.style.webkitMaskImage = el.style.maskImage = m; if (Math.random() < .55) zap(bx + (Math.random() - .5) * 260, -10, bx, by, .10, 1.5, Math.random() < .3); for (let q = 0; q < 5; q++) { const i = Math.floor(Math.random() * N); x[i] = bx; y[i] = by; vx[i] = (Math.random() - .3) * 900; vy[i] = -Math.random() * 900; } } requestAnimationFrame(run); })();
}
function next() { if (at !== "card" || $("after").hidden) return; if (hero) { light(round); hero = null; } if (++round < MANY) return chase(); finish(); }
function finish() {
 const you = picks.filter(p => p.ok).length; $("score").textContent = you > AI ? `You beat the AI, ${you} to ${AI}` : you === AI ? `A tie with the AI, ${you} to ${AI}` : `The AI wins, ${AI} to ${you}`;
 $("sum").textContent = `It called all ${MANY} a bug, and ${AI} were. In the whole hunt, 136 of the 1,607 flags we checked were real, so nothing gets reported before it’s checked.`;
 $("list").innerHTML = CARDS.map((c, i) => `<li class="${c.real ? "real" : ""}"><i></i><span>${c.short}<b>${c.real ? "Real" : "False alarm"}. ${picks[i].ok ? "You got it." : "You missed it."}</b></span></li>`).join("");
 for (const id of ["ask", "code", "pick", "told", "after"]) show(id, false); show("end", true); $("card").style.maxHeight = "60%"; $("card").scrollTop = 0; go("done"); place(); strike(W / 2, H * .2, 8, true); kick(W / 2, H * .3, 1300, 260); music.part("drop"); setTimeout(() => at === "done" && music.part("calm"), 15500); $("card").focus({preventScroll: true});
}

/* ---- fingers, keys, size ---- */
const pad2 = $("touch"), pos = e => { const r = app.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
const grab = e => { if (at === "catch" && hero && hero.mode === "fly" && hero.t > .25 && Math.hypot(hero.x - finger.x, hero.y - finger.y) < (e.pointerType === "mouse" ? 48 : 66)) open(finger.x, finger.y); };
pad2.addEventListener("pointerdown", e => { [finger.x, finger.y] = pos(e); finger.on = true; try { pad2.setPointerCapture(e.pointerId); } catch {} idle = T; kick(finger.x, finger.y, 780, 90); for (let q = 0; q < 3; q++) { const i = near(finger.x, finger.y, 40, 170); if (i >= 0) zap(finger.x, finger.y, x[i], y[i], .18); } grab(e); });
pad2.addEventListener("pointermove", e => { if (!finger.on && e.pointerType !== "mouse") return; [finger.x, finger.y] = pos(e); idle = T; if (e.pointerType === "mouse") finger.on = true; if (finger.on && e.buttons) grab(e); });
for (const n of ["pointerup", "pointercancel", "pointerleave"]) pad2.addEventListener(n, e => { if (n !== "pointerup" || e.pointerType !== "mouse") finger.on = false; });
$("play").onclick = () => begin(true); $("mute").onclick = () => { music.set(false); begin(false); }; $("open").onclick = () => open(); $("yes").onclick = () => pick(true); $("no").onclick = () => pick(false); $("next").onclick = next; $("again").onclick = () => begin(false); $("snd").onclick = () => music.set(!music.on); $("snd").classList.add("quiet");
document.addEventListener("visibilitychange", () => { prev = performance.now(); music.away(document.hidden); });
let rs = 0; addEventListener("resize", () => { clearTimeout(rs); rs = setTimeout(resize, 120); });

/* ---- start: they pour out of the lit window ---- */
setup(); resize(); { const [wx, wy] = win(); for (let i = 0; i < N; i++) { x[i] = wx + (rnd() - .5) * 26; y[i] = wy + (rnd() - .5) * 18; vx[i] = gauss() * 260; vy[i] = -Math.abs(gauss()) * 300; } }
const fonts = document.fonts && document.fonts.load ? Promise.race([Promise.all([document.fonts.load("700 40px 'Barlow Condensed'"), document.fonts.ready]), new Promise(r => setTimeout(r, 1500))]).catch(() => {}) : Promise.resolve();
place(); if (calm) for (let i = 0; i < N; i++) { x[i] = hx[i]; y[i] = hy[i]; } else for (let i = 0; i < N; i++) late[i] = T + .15 + rnd() * 1.5; fonts.then(() => { if (at === "start") place(); });
let ran = false; const still = () => { if (!ran) { for (let q = 0; q < 260; q++) step(1 / 60); draw(); } }; requestAnimationFrame(t => { ran = true; prev = t; frame(t); }); setTimeout(still, 400); fonts.then(() => setTimeout(still, 500));
/* if the page is updated while someone is playing, carry on from the same bug */
{ const hot = window.claude && window.claude.hot, back = d => { if (!d || !Array.isArray(d.picks) || !(d.round >= 0) || !d.at || d.at === "start") return; picks = d.picks.slice(0, MANY); round = picks.filter(Boolean).length; rings(); picks.forEach((_, i) => light(i)); round < MANY ? chase() : finish(); };
 if (hot) try { hot.snapshot(() => ({at, round, picks})); hot.ready ? hot.ready(back) : back(hot.data); } catch {} }
window.Game = {get at() { return at; }, get round() { return round; }, get hero() { return hero; }, get picks() { return picks; }, cards: CARDS, music, look, spread() { let s = 0; for (let i = 0; i < N; i++) s += Math.hypot(x[i] - hx[i], y[i] - hy[i]); return s / N; }};
})();
