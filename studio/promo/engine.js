'use strict';
// Small canvas engine for vertical ads. A scene file defines window.scene = {assets, clips, setup?, draw(t)}.
const W = 1080, H = 1920;
const cv = document.getElementById('c'), ctx = cv.getContext('2d', {alpha: false});
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x, lerp = (a, b, k) => a + (b - a) * k;
const ease = {
  lin: k => k, in: k => k * k * k, out: k => 1 - (1 - k) ** 3, io: k => k < .5 ? 4 * k ** 3 : 1 - (2 - 2 * k) ** 3 / 2,
  sine: k => .5 - .5 * Math.cos(Math.PI * k), expo: k => k >= 1 ? 1 : 1 - 2 ** (-10 * k), back: k => 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2,
  elastic: k => k <= 0 ? 0 : k >= 1 ? 1 : 2 ** (-9 * k) * Math.sin((k * 8 - .75) * 2.0944) + 1,
  bounce: k => k < 1 / 2.75 ? 7.5625 * k * k : k < 2 / 2.75 ? 7.5625 * (k -= 1.5 / 2.75) * k + .75 : k < 2.5 / 2.75 ? 7.5625 * (k -= 2.25 / 2.75) * k + .9375 : 7.5625 * (k -= 2.625 / 2.75) * k + .984375,
};
const at = (t, a, d, e = 'out') => ease[e](clamp((t - a) / d));
const rng = seed => () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let x = Math.imul(seed ^ seed >>> 15, 1 | seed); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; };
const wob = (t, seed = 1) => { const f = n => { const s = Math.sin(n * 127.1 + seed * 311.7) * 43758.5453; return (s - Math.floor(s)) * 2 - 1; }; const i = Math.floor(t), k = t - i; return lerp(f(i), f(i + 1), k * k * (3 - 2 * k)); };
const A = {}, CL = {};

function put(im, x, y, {w = null, h = null, sc = 1, sx = 1, sy = 1, r = 0, a = 1, ax = .5, ay = .5, shadow = null} = {}) {
  if (!im || a <= 0) return;
  const iw = w ?? (h ? im.width * h / im.height : im.width), ih = h ?? im.height * iw / im.width;
  ctx.save(); ctx.globalAlpha *= clamp(a); ctx.translate(x, y); ctx.rotate(r); ctx.scale(sc * sx, sc * sy);
  if (shadow) { ctx.shadowColor = shadow.c ?? 'rgba(0,0,0,.4)'; ctx.shadowBlur = shadow.b ?? 40; ctx.shadowOffsetX = shadow.x ?? 0; ctx.shadowOffsetY = shadow.y ?? 24; }
  ctx.drawImage(im, -iw * ax, -ih * ay, iw, ih); ctx.restore();
}
// Fill the frame. (x, y) is the point of the picture, 0 to 1, kept at the centre of the screen.
function cover(im, {z = 1, x = .5, y = .5, r = 0, a = 1, dx = 0, dy = 0, flip = false, filter = null} = {}) {
  if (!im || a <= 0) return;
  const s = Math.max(W / im.width, H / im.height) * z * (1 + Math.abs(r) * 1.6), w = im.width * s, h = im.height * s;
  ctx.save(); ctx.globalAlpha *= clamp(a); ctx.translate(W / 2 + dx, H / 2 + dy); ctx.rotate(r); if (flip) ctx.scale(-1, 1);
  if (filter) ctx.filter = filter;
  ctx.drawImage(im, -clamp(x * w, W / 2, w - W / 2), -clamp(y * h, H / 2, h - H / 2), w, h); ctx.restore();
}
const frameOf = (name, sec, speed = 1, from = 0) => { const c = CL[name]; if (!c) return null; const n = c.length; let i = Math.floor((from + sec * speed) * 24); i = ((i % (2 * n - 2)) + 2 * n - 2) % (2 * n - 2); return c[i < n ? i : 2 * n - 2 - i]; };
const FALL = ', Montserrat, sans-serif';
function setfont(size, font, ls = 0, weight = '') { ctx.font = `${weight} ${size}px "${font}"${FALL}`; ctx.letterSpacing = ls + 'px'; }
function measure(s, size, font, ls = 0, weight = '') { ctx.save(); setfont(size, font, ls, weight); const w = ctx.measureText(s).width; ctx.restore(); return w; }
function fit(s, font, maxw, max = 400, ls = 0, weight = '') { const w = measure(s, 100, font, ls * 100 / max, weight); return Math.min(max, 100 * maxw / w); }
// Block-shadow type: ext = depth in pixels, extc = its colour.
function txt(s, x, y, {size = 120, font = 'Anton', fill = '#fff', stroke = null, sw = 0, align = 'center', r = 0, sc = 1, sx = 1, sy = 1, a = 1, ext = 0, extc = '#000', exa = [.62, 1], glow = null, ls = 0, base = 'middle', weight = ''} = {}) {
  if (a <= 0 || sc <= 0) return;
  ctx.save(); ctx.globalAlpha *= clamp(a); ctx.translate(x, y); ctx.rotate(r); ctx.scale(sc * sx, sc * sy);
  setfont(size, font, ls, weight); ctx.textAlign = align; ctx.textBaseline = base; ctx.lineJoin = 'round'; ctx.miterLimit = 2;
  if (glow) { ctx.shadowColor = glow.c; ctx.shadowBlur = glow.b; }
  if (ext) { ctx.fillStyle = extc; ctx.strokeStyle = extc; ctx.lineWidth = sw * 2; for (let i = ext; i > 0; i -= 2) { if (sw) ctx.strokeText(s, i * exa[0], i * exa[1]); ctx.fillText(s, i * exa[0], i * exa[1]); } }
  if (stroke && sw) { ctx.strokeStyle = stroke; ctx.lineWidth = sw * 2; ctx.strokeText(s, 0, 0); }
  ctx.fillStyle = fill; ctx.fillText(s, 0, 0); if (glow) ctx.fillText(s, 0, 0);
  ctx.restore();
}
// Letters arrive one after another.
function letters(s, x, y, t, t0, {gap = .035, d = .38, from = 'pop', size = 120, font = 'Anton', ls = 0, weight = '', ...o} = {}) {
  const total = measure(s, size, font, ls, weight); let cx = x - total / 2;
  [...s].forEach((ch, i) => {
    const cw = measure(ch, size, font, ls, weight), k = clamp((t - t0 - i * gap) / d);
    if (k > 0 && ch !== ' ') {
      const q = {size, font, ls: 0, weight, ...o};
      if (from === 'pop') txt(ch, cx + cw / 2, y, {...q, sc: ease.back(k)});
      if (from === 'rise') txt(ch, cx + cw / 2, y + (1 - ease.expo(k)) * size * .9, {...q, a: clamp(k * 3)});
      if (from === 'drop') txt(ch, cx + cw / 2, y - (1 - ease.bounce(k)) * size * 2.2, {...q, a: clamp(k * 6)});
    }
    cx += cw;
  });
}
function box(x, y, w, h, rad, fill, {a = 1, stroke = null, sw = 0} = {}) { ctx.save(); ctx.globalAlpha *= clamp(a); ctx.beginPath(); ctx.roundRect(x, y, w, h, rad); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = sw; ctx.stroke(); } ctx.restore(); }
function pill(s, x, y, {size = 54, font = 'Montserrat', weight = '900', pad = [44, 24], bg = '#111', fill = '#fff', sc = 1, r = 0, a = 1, rad = null, ls = 0, stroke = null, sw = 0} = {}) {
  const w = measure(s, size, font, ls, weight) + pad[0] * 2, h = size + pad[1] * 2;
  ctx.save(); ctx.translate(x, y); ctx.rotate(r); ctx.scale(sc, sc); ctx.globalAlpha *= clamp(a);
  box(-w / 2, -h / 2, w, h, rad ?? h / 2, bg, {stroke, sw}); txt(s, 0, size * .04, {size, font, weight, fill, ls}); ctx.restore(); return w;
}
function shade(top = .55, bottom = .65, c = '0,0,0', th = 620, bh = 860) {
  let g; if (top) { g = ctx.createLinearGradient(0, 0, 0, th); g.addColorStop(0, `rgba(${c},${top})`); g.addColorStop(1, `rgba(${c},0)`); ctx.fillStyle = g; ctx.fillRect(0, 0, W, th); }
  if (bottom) { g = ctx.createLinearGradient(0, H - bh, 0, H); g.addColorStop(0, `rgba(${c},0)`); g.addColorStop(1, `rgba(${c},${bottom})`); ctx.fillStyle = g; ctx.fillRect(0, H - bh, W, bh); }
}
const flood = (c, a = 1) => { ctx.save(); ctx.globalAlpha *= clamp(a); ctx.fillStyle = c; ctx.fillRect(0, 0, W, H); ctx.restore(); };
function rays(x, y, n, c, rot = 0, a = 1, R = 2400) { ctx.save(); ctx.globalAlpha *= a; ctx.translate(x, y); ctx.rotate(rot); ctx.fillStyle = c; for (let i = 0; i < n; i++) { ctx.rotate(2 * Math.PI / n); ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(R, -R * Math.PI / n / 2); ctx.lineTo(R, R * Math.PI / n / 2); ctx.fill(); } ctx.restore(); }
function dots(c, a = .12, step = 34, max = 13, dir = 1) { ctx.save(); ctx.globalAlpha *= a; ctx.fillStyle = c; for (let y = 0; y < H + step; y += step) for (let x = (y / step % 2) * step / 2; x < W + step; x += step) { const r = max * clamp(dir > 0 ? y / H : 1 - y / H) ** 1.4; if (r > .6) { ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fill(); } } ctx.restore(); }
function confetti(t, t0, {n = 90, seed = 1, x = W / 2, y = 800, colors = ['#fff'], v = 1500, g = 1700, life = 2.6, spread = 1, size = 22, up = 1} = {}) {
  const k = t - t0; if (k < 0 || k > life) return; const R = rng(seed);
  for (let i = 0; i < n; i++) {
    const ang = -Math.PI / 2 + (R() - .5) * Math.PI * 1.25 * spread, sp = v * (.35 + .8 * R()) * up, dr = 1.4 + R(), e = (1 - Math.exp(-dr * k)) / dr;
    const px = x + Math.cos(ang) * sp * e + Math.sin(k * (3 + 4 * R()) + i) * 26, py = y + Math.sin(ang) * sp * e + g * .32 * k * k, s = size * (.6 + .9 * R());
    ctx.save(); ctx.globalAlpha *= clamp((life - k) * 2.2); ctx.translate(px, py); ctx.rotate(k * (4 + 9 * R()) + i); ctx.scale(1, Math.cos(k * (6 + 9 * R()) + i)); ctx.fillStyle = colors[i % colors.length];
    if (i % 3) ctx.fillRect(-s / 2, -s / 3.4, s, s / 1.7); else { ctx.beginPath(); ctx.arc(0, 0, s / 2.4, 0, 7); ctx.fill(); } ctx.restore();
  }
}
function star(x, y, R, a = 1, c = '#fff', rot = 0, thin = .13) { if (R <= 0) return; ctx.save(); ctx.globalAlpha *= clamp(a); ctx.translate(x, y); ctx.rotate(rot); ctx.fillStyle = c; ctx.beginPath(); for (let i = 0; i < 8; i++) { const q = i % 2 ? R * thin : R; ctx.lineTo(Math.cos(i * Math.PI / 4) * q, Math.sin(i * Math.PI / 4) * q); } ctx.fill(); ctx.restore(); }
const twinkle = (x, y, R, t, t0, d = .6, c = '#fff') => { const k = clamp((t - t0) / d); if (k > 0 && k < 1) star(x, y, R * Math.sin(Math.PI * k), 1, c, k * 1.2); };
function lines(t, {n = 46, c = 'rgba(255,255,255,.5)', x = W / 2, y = H / 2, inner = 620, seed = 3, fps = 12} = {}) { const R = rng(seed + Math.floor(t * fps)); ctx.save(); ctx.translate(x, y); ctx.fillStyle = c; for (let i = 0; i < n; i++) { const an = R() * 6.283, w = .006 + .018 * R(), q = inner * (.85 + .5 * R()); ctx.beginPath(); ctx.moveTo(Math.cos(an) * q, Math.sin(an) * q); ctx.lineTo(Math.cos(an - w) * 1700, Math.sin(an - w) * 1700); ctx.lineTo(Math.cos(an + w) * 1700, Math.sin(an + w) * 1700); ctx.fill(); } ctx.restore(); }
// Slanted colour bars sweep across; what is under changes at the middle of the sweep.
function bars(t, t0, d, colors, dir = 1, slant = 420) {
  const k = clamp((t - t0) / d); if (k <= 0 || k >= 1) return; const n = colors.length, bw = (W + slant) / 1.15, pos = lerp(-bw * 1.5 - slant, W + slant + bw * .5, ease.io(k));
  ctx.save(); if (dir < 0) { ctx.translate(W, 0); ctx.scale(-1, 1); }
  for (let i = 0; i < n; i++) { const x = pos - (i - (n - 1) / 2) * bw / n * 1.6 + bw / 2, w = bw / n * 1.75; ctx.fillStyle = colors[i]; ctx.beginPath(); ctx.moveTo(x - w / 2 + slant / 2, -10); ctx.lineTo(x + w / 2 + slant / 2, -10); ctx.lineTo(x + w / 2 - slant / 2, H + 10); ctx.lineTo(x - w / 2 - slant / 2, H + 10); ctx.fill(); }
  ctx.restore();
}
function iris(k, x, y, draw) { if (k <= 0) return; ctx.save(); if (k < 1) { ctx.beginPath(); ctx.arc(x, y, k * Math.hypot(Math.max(x, W - x), Math.max(y, H - y)), 0, 7); ctx.clip(); } draw(); ctx.restore(); }
function slice(k, draw, {slant = 260, dir = 1} = {}) { if (k <= 0) return; ctx.save(); if (k < 1) { const e = k * (W + slant * 2) - slant; ctx.beginPath(); if (dir > 0) { ctx.moveTo(-10, -10); ctx.lineTo(e + slant / 2, -10); ctx.lineTo(e - slant / 2, H + 10); ctx.lineTo(-10, H + 10); } else { ctx.moveTo(W + 10, -10); ctx.lineTo(W - e - slant / 2, -10); ctx.lineTo(W - e + slant / 2, H + 10); ctx.lineTo(W + 10, H + 10); } ctx.clip(); } draw(); ctx.restore(); }
const flash = (t, t0, d = .22, c = '#fff', a = .9) => { const k = (t - t0) / d; if (k >= 0 && k < 1) flood(c, a * (1 - k) ** 2); };
function shaken(t, hits, draw) { let x = 0, y = 0, r = 0; for (const [t0, amp, d = .45] of hits) { const k = (t - t0) / d; if (k >= 0 && k < 1) { const q = amp * (1 - k) ** 2; x += q * wob(t * 34, 1 + t0); y += q * wob(t * 34, 7 + t0); r += q * .0006 * wob(t * 30, 13 + t0); } } ctx.save(); ctx.translate(W / 2 + x, H / 2 + y); ctx.rotate(r); const s = 1 + (Math.abs(x) + Math.abs(y)) / 700; ctx.scale(s, s); ctx.translate(-W / 2, -H / 2); draw(); ctx.restore(); }
let grains = null;
function grain(t, a = .02) { if (!grains) { const R = rng(9); grains = [0, 1, 2, 3].map(() => { const g = new OffscreenCanvas(270, 480), q = g.getContext('2d'), d = q.createImageData(270, 480); for (let i = 0; i < d.data.length; i += 4) { const v = 128 + (R() + R() + R() - 1.5) * 150; d.data[i] = d.data[i + 1] = d.data[i + 2] = v; d.data[i + 3] = 255; } q.putImageData(d, 0, 0); return g; }); } ctx.save(); ctx.globalCompositeOperation = 'overlay'; ctx.globalAlpha = a * 4; ctx.imageSmoothingEnabled = true; ctx.drawImage(grains[Math.floor(t * 15) % 4], 0, 0, W, H); ctx.restore(); }

// Slanted moving stripes inside a rounded box, like a barber pole or a ribbon.
function stripes(x, y, w, h, t, colors, {step = 64, slant = 1, speed = 90, rad = 0} = {}) { ctx.save(); ctx.beginPath(); ctx.roundRect(x, y, w, h, rad); ctx.clip(); const n = colors.length, off = (t * speed) % (step * n), sl = Math.min(w, h) * slant; for (let i = -n - Math.ceil(sl / step); i * step < w + h + sl + step * n; i++) { ctx.fillStyle = colors[((i % n) + n) % n]; const q = x + i * step + off - step * n; ctx.beginPath(); ctx.moveTo(q, y + h); ctx.lineTo(q + step + 1, y + h); ctx.lineTo(q + step + 1 + sl, y); ctx.lineTo(q + sl, y); ctx.fill(); } ctx.restore(); }
// Glass-tube lettering. on is 0 to 1.
function neon(s, x, y, {size = 160, font = 'Anton', c = '#ff3b4e', on = 1, ls = 4, sw = 6} = {}) { txt(s, x + 5, y + 9, {size, font, ls, fill: 'rgba(0,0,0,0)', stroke: 'rgba(0,0,0,.55)', sw}); if (on > .02) { ctx.save(); ctx.globalAlpha *= on; ctx.globalCompositeOperation = 'lighter'; txt(s, x, y, {size, font, ls, fill: 'rgba(0,0,0,0)', stroke: c, sw: sw + 2, glow: {c, b: 70}}); ctx.restore(); } txt(s, x, y, {size, font, ls, fill: 'rgba(0,0,0,0)', stroke: on > .02 ? '#fff6f0' : 'rgba(255,255,255,.16)', sw: sw * .45}); }
const flick = (t, t0) => { const k = t - t0; return k < 0 ? 0 : k > .46 ? 1 - .05 * Math.abs(wob(t * 22, 5)) : [1, .1, .9, 0, 0, 1, .2, 1, .6, 1][Math.floor(k * 21) % 10]; };

// ---- words -------------------------------------------------------------------------------------
let WORDS = [], GROUPS = [], CUES = {};
const low = s => s.toLowerCase().replace(/[^a-z0-9']/g, '');
const when = (word, nth = 0) => { const f = WORDS.filter(w => low(w.word) === low(word)); if (!f[nth]) throw new Error('no word ' + word + ' #' + nth); return f[nth].start; };
const endOf = (word, nth = 0) => WORDS.filter(w => low(w.word) === low(word))[nth].end;
const lineAt = n => WORDS.find(w => w.line === n).start, lineEnd = n => WORDS.filter(w => w.line === n).at(-1).end;
function group(max = 3, longest = 17) { GROUPS = []; let g = []; const Q = WORDS.filter(w => w.show !== ''); Q.forEach((w, i) => { g.push(w); const nx = Q[i + 1], len = g.map(q => q.show ?? q.word).join(' ').length; if (!nx || nx.line !== w.line || g.length >= max || /[.!?]$/.test(w.word) || /,$/.test(w.word) && g.length > 1 || len + 1 + (nx.show ?? nx.word).length > longest || nx.start - w.end > .3) { GROUPS.push(g); g = []; } }); GROUPS.forEach((q, i) => { q.t0 = q[0].start; q.t1 = Math.min(GROUPS[i + 1]?.[0].start ?? 1e9, q.at(-1).end + .5); }); }
function captions(t, {y = 1420, size = 92, font = 'Montserrat', weight = '900', fill = '#fff', hi = '#ffd23f', stroke = '#111', sw = 11, upper = true, hide = [], maxw = 940} = {}) {
  const g = GROUPS.find(q => t >= q.t0 - .04 && t < q.t1); if (!g || hide.some(([a, b]) => t >= a && t < b)) return;
  const ws = g.map(w => { let s = w.show ?? w.word; s = s.replace(/\.\.\./g, '').replace(/[,.]$/, ''); return upper ? s.toUpperCase() : s; }), full = ws.join(' '), s = Math.min(size, size * maxw / (measure(full, size, font, 0, weight) + .45 * (ws.length - 1) * measure(' ', size, font, 0, weight)));
  const sp = measure(' ', s, font, 0, weight) * 1.45, wd = ws.map(q => measure(q, s, font, 0, weight)); let x = W / 2 - (wd.reduce((a, b) => a + b, 0) + sp * (ws.length - 1)) / 2; const k = ease.back(clamp((t - g.t0 + .04) / .16));
  ctx.save(); ctx.translate(W / 2, y); ctx.scale(lerp(.82, 1, k), lerp(.82, 1, k)); ctx.translate(-W / 2, -y);
  g.forEach((w, i) => { const on = t >= w.start - .02 && t < (g[i + 1]?.start ?? w.end + .15) - .02; txt(ws[i], x + wd[i] / 2, y + (on ? -5 : 0), {size: s, font, weight, fill: on ? hi : fill, stroke, sw, sc: on ? 1.07 : 1}); x += wd[i] + sp; }); ctx.restore();
}
// Who made it, and that it is made with AI (New York has asked ads to say so since June 2026).
const FINAL = location.search.includes('final'); // the paid version drops the sample line and keeps the AI line
const tag = (s = 'SAMPLE AD BY ZEEKSOLUTIONS', y = 1796, a = .92) => { ctx.save(); ctx.globalAlpha = a; const o = {size: 29, font: 'Montserrat', weight: '800', fill: '#fff', ls: 4, stroke: 'rgba(0,0,0,.6)', sw: 5}; if (!FINAL) txt(s, W / 2, y, o); txt('CHARACTERS AND VOICE MADE WITH AI', W / 2, y + 46, o); ctx.restore(); };

// ---- loading and output --------------------------------------------------------------------------
// Clip frames stay packed in memory and are unpacked when drawn, so a long ad fits beside the video model.
const picture = u => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error('missing ' + u)); i.src = u; });
const bitmap = async u => { const r = await fetch(u); if (!r.ok) throw new Error('missing ' + u); return createImageBitmap(await r.blob()); };
// Layout previews before the art exists: a labelled grey card in the right shape.
const blank = (n, f) => { const tall = f.startsWith('art/'), g = new OffscreenCanvas(tall ? 768 : 640, tall ? 1344 : /site/.test(f) ? 1380 : /flyer|menu/.test(f) ? 828 : 420), q = g.getContext('2d'); q.fillStyle = `hsl(${[...n].reduce((a, c) => a * 31 + c.charCodeAt(0) | 0, 7) % 360} 35% 55%)`; q.fillRect(0, 0, g.width, g.height); q.fillStyle = '#fff'; q.font = '90px Anton'; q.textAlign = 'center'; q.fillText(n, g.width / 2, g.height / 2); return g; };
window.ready = (async () => {
  const q = new URLSearchParams(location.search), base = '/p/' + q.get('p') + '/'; const s = window.scene;
  const fonts = {Anton: 'anton', Bangers: 'bangers', Montserrat: 'montserrat', 'Permanent Marker': 'permanent-marker', 'Caveat Brush': 'caveat-brush', ...(s.fonts ?? {})};
  await Promise.all(Object.entries(fonts).map(async ([n, f]) => { const face = new FontFace(n, `url(/fonts/${f}.ttf)`, {weight: '100 900'}); document.fonts.add(await face.load()); }));
  const w = await fetch(base + 'words.json'); if (w.ok) { const d = await w.json(); WORDS = d.words; CUES = d.cues ?? {}; window.LENGTH = d.length; } if (s.show) s.show.forEach(([a, b]) => WORDS.forEach(q => { if (low(q.word) === low(a)) q.show = b + (/[.!?,]+$/.exec(q.word)?.[0] ?? ''); }));
  await Promise.all(Object.entries(s.assets ?? {}).map(async ([n, f]) => { try { A[n] = await bitmap(base + f); } catch (e) { if (!q.get('loose')) throw e; A[n] = blank(n, f); } }));
  await Promise.all(Object.entries(s.clips ?? {}).map(async ([n, d]) => { const m = await fetch(base + d + '/count.json').then(r => r.json()).catch(() => ({count: 0})); CL[n] = await Promise.all([...Array(m.count).keys()].map(i => picture(`${base}${d}/${String(i + 1).padStart(4, '0')}.${m.ext ?? 'jpg'}`))); if (!m.count) delete CL[n]; }));
  group(...(s.group ?? [])); s.setup?.(); return true;
})();
window.shoot = async (t, url) => { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; ctx.filter = 'none'; window.scene.draw(t); const b = await new Promise(r => cv.toBlob(r, 'image/jpeg', .95)); await fetch(url, {method: 'POST', body: b}); };
