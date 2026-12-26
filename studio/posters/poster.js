// node studio/posters/poster.js <project> [name ...]  ->  <project>/out/<name>.jpg (1080 x 1350)
// <project>/posters.json holds the texts and colors, <project>/art/<name>.png the picture.
const {chromium} = require('playwright'), fs = require('fs'), path = require('path'), {pathToFileURL} = require('url');
const project = path.resolve(process.argv[2]), P = JSON.parse(fs.readFileSync(path.join(project, 'posters.json'), 'utf8')), fonts = pathToFileURL(path.join(__dirname, '..', 'fonts')).href;
const ext = (n, c, dx = 1, dy = 1) => Array.from({length: n}, (_, i) => `${(i + 1) * dx}px ${(i + 1) * dy}px 0 ${c}`).join(',');
const page = (k, q) => `<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:Anton;src:url(${fonts}/anton.ttf)}@font-face{font-family:Mont;src:url(${fonts}/montserrat.ttf);font-weight:100 900}
*{box-sizing:border-box;margin:0;padding:0}body{width:1080px;height:1350px;position:relative;overflow:hidden;background:#777;font-family:Mont}
.a{position:absolute}.h{font-family:Anton;text-transform:uppercase;line-height:1.04;letter-spacing:.5px;white-space:nowrap}.c{left:0;right:0;text-align:center}</style>
<div class="a" style="left:0;top:${q.dy || 0}px;width:1080px;height:1350px;background:${q.shade} url(${q.art || `art/${k}.png`}) ${q.pos}/cover"></div>
${q.dy ? `<div class="a" style="left:0;top:${q.dy - 1350 + 1}px;width:1080px;height:1350px;transform:scaleY(-1);background:url(${q.art || `art/${k}.png`}) ${q.pos}/cover"></div>` : ''}
<div class="a" style="left:0;right:0;top:0;height:${q.gh || 560}px;background:linear-gradient(${q.shade}e8,${q.shade}99 55%,${q.shade}00)"></div>
<div class="a" style="left:0;right:0;bottom:0;height:420px;background:linear-gradient(${q.shade}00,${q.shade}f2 70%)"></div>
<div class="a c" style="top:44px"><div class="h fit" style="font-size:${q.s[0]}px;color:#fff;text-shadow:${ext(Math.round(q.s[0] / 14), q.ex)}">${q.top[0]}</div><div class="h fit" style="margin-top:${Math.round(q.s[1] * .06)}px;font-size:${q.s[1]}px;color:${q.hi};text-shadow:${ext(Math.round(q.s[1] / 14), q.ex)}">${q.top[1]}</div></div>
${q.tag ? `<div class="a c" style="bottom:${q.phone ? 246 : 246}px;font-weight:800;font-size:36px;color:#fff;text-shadow:0 3px 10px #000a">${q.tag}</div>` : ''}
<div class="a" style="left:48px;right:48px;bottom:64px;height:158px;border-radius:26px;background:${q.bar};display:flex;align-items:center;justify-content:${q.phone ? 'space-between' : 'center'};padding:0 40px;color:#fff;box-shadow:0 12px 0 ${q.ex}"><span class="h" id="n" style="font-size:78px">${q.name}</span>${q.phone ? `<span class="h" id="t" style="font-size:66px;color:#fff">${q.phone}</span>` : ''}</div>
<div class="a c" style="bottom:20px;font-weight:700;font-size:21px;color:#fffc">Sample by ZeekSolutions &nbsp;•&nbsp; Picture made with AI</div>`;
(async () => {
  const names = process.argv.slice(3).length ? process.argv.slice(3) : Object.keys(P), b = await chromium.launch(), g = await b.newPage({viewport: {width: 1080, height: 1350}});
  fs.mkdirSync(path.join(project, 'out'), {recursive: true});
  for (const k of names) {
    const f = path.join(project, `_${k}.html`); fs.writeFileSync(f, page(k, P[k])); let miss = 0; g.removeAllListeners('requestfailed'); g.on('requestfailed', () => miss++);
    await g.goto('file://' + f); await g.evaluate(() => document.fonts.ready);
    const note = await g.evaluate(() => { const out = []; for (const e of document.querySelectorAll('.fit')) { e.style.display = 'inline-block'; const w = e.getBoundingClientRect().width; if (w > 1000) { const z = parseFloat(getComputedStyle(e).fontSize); e.style.fontSize = Math.floor(z * 1000 / w) + 'px'; out.push(Math.floor(z * 1000 / w)); } e.style.display = 'block'; }
      const n = document.getElementById('n'), t = document.getElementById('t'), room = 904 - (t ? 36 : 0); let w = n.offsetWidth + (t ? t.offsetWidth : 0); if (w > room) { const r = room / w; for (const e of [n, t]) if (e) e.style.fontSize = Math.floor(parseFloat(getComputedStyle(e).fontSize) * r) + 'px'; } return out.join(','); });
    await g.waitForTimeout(80); await g.screenshot({path: path.join(project, 'out', k + '.jpg'), type: 'jpeg', quality: 86}); fs.unlinkSync(f);
    console.log(k, miss ? 'PICTURE MISSING' : 'ok', note, Math.round(fs.statSync(path.join(project, 'out', k + '.jpg')).size / 1024) + ' KB');
  }
  await b.close();
})();
