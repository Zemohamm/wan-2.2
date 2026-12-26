'use strict';
let T = {};
window.scene = {
  assets: {main: 'still.png'}, clips: {main: 'clips/main'},
  setup() { T = {a: CUES.a, b: CUES.b, name: CUES.name, end: window.LENGTH}; },
  draw(t) {
    shaken(t, [[T.a, 8, .25], [T.b, 14, .35], [T.name, 18, .4]], () => { stage(t); words(t); bar(t); });
    confetti(t, T.name, {n: 70, x: W / 2, y: 1500, v: 1500, colors: [J.hi, J.bar, '#fff'], size: 22, life: 2, seed: 5});
    grain(t); tag();
  },
};
function stage(t) {
  const im = frameOf('main', t) ?? A.main; if (!im) return;
  const z = 1.0 + .035 * t / T.end + .16 * (1 - ease.expo(clamp(t / .4))) + .05 * Math.exp(-Math.max(0, t - T.b) * 7) * (t > T.b ? 1 : 0), w = W * z, h = w * im.height / im.width, x = (W - w) / 2, y = 330 + (J.dy || 0) - (h - W * im.height / im.width) * .6;
  for (const m of [0, 2 * y + 1, 2 * (y + h) - 1]) { ctx.save(); if (m) { ctx.translate(0, m); ctx.scale(1, -1); } ctx.drawImage(im, x, y, w, h); ctx.restore(); }
  let g = ctx.createLinearGradient(0, 0, 0, 760); g.addColorStop(0, J.shade + 'f0'); g.addColorStop(.62, J.shade + 'b0'); g.addColorStop(1, J.shade + '00'); ctx.fillStyle = g; ctx.fillRect(0, 0, W, 760);
  g = ctx.createLinearGradient(0, 1250, 0, H); g.addColorStop(0, J.shade + '00'); g.addColorStop(.55, J.shade + 'd8'); g.addColorStop(1, J.shade + 'f8'); ctx.fillStyle = g; ctx.fillRect(0, 1250, W, H - 1250);
}
function words(t) {
  const [l1, l2] = J.top.map(s => s.replace(/&nbsp;/g, ' ').toUpperCase()), s1 = Math.min(165, fit(l1, 'Anton', 940, 165)), s2 = Math.min(215, fit(l2, 'Anton', 940, 215)), a = clamp((t + .16) / .24), b = clamp((t - T.b + .04) / .18), y1 = 262 + s1 * .1, y2 = y1 + s1 * .56 + s2 * .62;
  txt(l1, W / 2, y1, {size: s1, fill: '#fff', ext: 12, extc: J.ex, a: a * 3, sc: lerp(1.45, 1, ease.back(a))});
  txt(l2, W / 2, y2, {size: s2, fill: J.hi, ext: 15, extc: J.ex, a: b * 3, sc: lerp(1.6, 1, ease.back(b))});
}
function bar(t) {
  const c = ease.back(clamp((t - T.name + .05) / .3)); if (c <= 0) return;
  const pulse = 1 + .018 * Math.max(0, Math.sin((t - T.name) * 7)), two = !!J.phone, h = two ? 300 : 190, y = 1520; ctx.save(); ctx.translate(W / 2, y); ctx.scale(c * pulse, c * pulse);
  ctx.shadowColor = 'rgba(0,0,0,.5)'; ctx.shadowBlur = 40; ctx.shadowOffsetY = 16; box(-480, -h / 2, 960, h, 34, J.bar); ctx.shadowColor = 'transparent';
  const nm = J.name.toUpperCase(); txt(nm, 0, two ? -58 : 0, {size: Math.min(130, fit(nm, 'Anton', 860, 130)), fill: '#fff'}); if (two) txt(J.phone, 0, 76, {size: Math.min(124, fit(J.phone, 'Anton', 850, 124)), fill: contrast(J.hi, J.bar) < 3 ? '#fff' : J.hi, ls: 3}); ctx.restore();
  const q = clamp((t - T.name - .3) / .25), g = (J.tag || '').replace(/&nbsp;/g, ' '); if (g && q > 0) txt(g, W / 2, y - h / 2 - 48, {size: Math.min(50, fit(g, 'Montserrat', 940, 50)), font: 'Montserrat', weight: '800', fill: '#fff', stroke: J.ex, sw: 10, a: q});
}
function contrast(a, b) { const l = c => { const m = c.replace('#', ''), h = m.length === 3 ? [...m].map(x => x + x).join('') : m, v = [0, 2, 4].map(i => { const q = parseInt(h.slice(i, i + 2), 16) / 255; return q <= .03928 ? q / 12.92 : ((q + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; }, [x, y] = [l(a), l(b)].sort((m, n) => n - m); return (x + .05) / (y + .05); }
