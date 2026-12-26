// node capture.js <project folder> [--fps 30] [--times 0.5,1,2 | --to seconds] [--out folder] [--pages 4] [--loose]
const http = require('http'), fs = require('fs'), path = require('path'), {chromium} = require('playwright');
const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a[i + 1]; };
const project = path.resolve(a[0]), name = path.basename(project), root = path.dirname(project), here = __dirname;
const fps = +opt('fps', 30), out = path.resolve(opt('out', path.join(project, 'frames'))), pages = +opt('pages', 4), loose = a.includes('--loose');
fs.mkdirSync(out, {recursive: true});
const type = {'.js': 'text/javascript', '.json': 'application/json', '.jpg': 'image/jpeg', '.png': 'image/png', '.ttf': 'font/ttf', '.svg': 'image/svg+xml', '.webp': 'image/webp'};
const server = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  if (q.method === 'POST') { const b = []; q.on('data', d => b.push(d)).on('end', () => { fs.writeFileSync(path.join(out, path.basename(u)), Buffer.concat(b)); r.end('ok'); }); return; }
  if (u === '/') { r.setHeader('content-type', 'text/html'); return r.end(`<!doctype html><meta charset=utf-8><body style="margin:0;background:#000"><canvas id=c width=1080 height=1920></canvas><script src="/engine.js"></script><script src="/p/${name}/scene.js"></script>`.replace('<script src="/engine.js"></script>', `<script src="/p/${name}/scene.js"></script><script src="/engine.js"></script>`).replace(/(<script src="\/engine.js"><\/script>).*$/, '$1')); }
  const f = u.startsWith('/p/') ? path.join(root, u.slice(3)) : u.startsWith('/fonts/') ? path.join(here, '../fonts', u.slice(7)) : path.join(here, u.slice(1));
  fs.readFile(f, (e, d) => { if (e) { r.statusCode = 404; return r.end(); } r.setHeader('content-type', type[path.extname(f)] || 'application/octet-stream'); r.end(d); });
}).listen(0, '127.0.0.1', async () => {
  const at = `http://127.0.0.1:${server.address().port}`, began = Date.now();
  const browser = await chromium.launch({args: ['--disable-gpu', '--force-color-profile=srgb']});
  let fail = null; const open = async () => { const p = await browser.newPage({viewport: {width: 1080, height: 1920}}); p.on('pageerror', e => { fail = fail || e; console.error('page error:', e.message); }); await p.goto(`${at}/?p=${name}${loose ? '&loose=1' : ''}`); await p.evaluate(() => window.ready); return p; };
  try {
    const first = await open(), length = +opt('to', await first.evaluate(() => window.LENGTH || 10));
    const times = opt('times') ? opt('times').split(',').map(Number) : [...Array(Math.round(length * fps)).keys()].map(i => i / fps);
    const all = [first, ...await Promise.all([...Array(Math.min(pages, times.length) - 1)].map(open))]; let next = 0;
    await Promise.all(all.map(async p => { while (next < times.length && !fail) { const i = next++; await p.evaluate(([t, u]) => window.shoot(t, u), [times[i], `${at}/f_${String(i + 1).padStart(5, '0')}.jpg`]); } }));
    console.log(`${times.length} frames in ${((Date.now() - began) / 1000).toFixed(1)}s`);
  } catch (e) { fail = e; console.error(e.message.slice(0, 900)); }
  await browser.close(); server.close(); process.exit(fail ? 1 : 0);
});
