// Real-browser check that Overseer's big screens fade to black at their edges (#133): the dashboard's big screen and the
// opening's screen, which stands in its place, in Boy and Pip, in the default window and a bigger one.
//
// Not part of the pytest run (it needs Playwright for node and a Chromium). It starts the dev server itself, on a throwaway
// settings folder (USAGE_MONITOR_DEV_INSTANCE=1, USAGE_MONITOR_APPDATA_DIR in the temp folder, removed at the end: never your
// real settings or data) and with --offline (a made-up supporters list, so it never leaves 127.0.0.1, #121), and drives the
// real dashboard. tests/test_webui.py holds what the sheet gives each screen (its fade, its corners, its pitch) through a
// cascade; this holds what a browser draws from it.
//
//   NODE_PATH=<folder with node_modules/playwright> node tests/browser/screen_fade_probe.js [options]
//
//   --repo <dir>        the checkout to run (default: this one)
//   --port <n>          the dev server's port (default 0: a free one)
//   --variants a,b      Overseer's colours (default boy,pip)
//   --sizes a,b         the windows, WxH (default 1184x741,1440x900: the default window and a bigger one)
//   --shots <dir>       per colour and window, a picture of each screen as drawn and with what it shows hidden
//   --out <file.json>   every reading as JSON
//   CHROMIUM_PATH       a Chromium to launch instead of Playwright's own
//
// Per colour and window it loads the page with the opening due (a fresh session, motion on), stops the page's clock 0.7 s into
// the opening and reads the opening's big screen (.ov-b-big > .ov-b-scr) with its words hidden; then lets it end and reads the
// dashboard's big screen (.nm-app's padding box: its 3 px border is the collar's) with everything in it hidden, so what is left
// is the texture and the collar's metal. How it reads a screen (the guide's measure, recipe T3: the fade covers 0.11 of a
// screen's height): a screenshot at 1x; each pixel's luminance (Rec. 709); its four 14 px corners left out; d, a pixel's
// distance from the box's nearest edge. The centre is the median over d >= a quarter of the box's height, the outer ring the
// median over d < a tenth of it, and 12 px in the median of the columns 12 px in from the left and the right edges, over the
// middle half of the rows; the ring and 12 px in are shares of the centre.
//
// Exit code 1 and "VERDICT: FAIL" when, on either screen:
//   - the outer 10 % ring is not between 0.38 and 0.47 of the centre (the approved figure has 0.40; a screen with no fade
//     reads about 0.9);
//   - 12 px in from its edge it is not under 0.25 of the centre;
//   - the screen is not there (the opening did not play, or the page has no big screen), or the page raised an error.
'use strict';
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const zlib = require('zlib');

const args = process.argv.slice(2);
const opt = (name, def) => { const i = args.indexOf('--' + name); return i >= 0 ? args[i + 1] : def; };
const REPO = path.resolve(opt('repo', path.join(__dirname, '..', '..')));
const PORT = +opt('port', '0');
const OUT = opt('out', '');
const SHOTS = opt('shots', '');
const VARIANTS = opt('variants', 'boy,pip').split(',');
const SIZES = opt('sizes', '1184x741,1440x900').split(',').map(s => s.split('x').map(Number));
const APPDATA = fs.mkdtempSync(path.join(os.tmpdir(), 'usage-monitor-fade-'));

const RING = [0.38, 0.47];               // the outer 10 % ring, a share of the centre
const IN12 = 0.25;                       // 12 px in, under this share of the centre
const CORNER = 14;                       // the big screens' corners, left out of every reading
const OPENING_AT = 700;                  // ms into the opening: its screen is on (200 ms), the hand-over is at 2150

// What the screens show, hidden: the texture and the collar's metal are what is left
const HIDE_PAGE = '.nm-app * { visibility: hidden !important; } .nm-app { color: transparent !important; text-shadow: none !important; }';
const HIDE_OPENING = '.ov-h { visibility: hidden !important; }';

function startServer() {
  return new Promise((resolve, reject) => {
    const env = Object.assign({}, process.env, { USAGE_MONITOR_DEV_INSTANCE: '1', USAGE_MONITOR_APPDATA_DIR: APPDATA, PYTHONUNBUFFERED: '1' });
    delete env.USAGE_MONITOR_OFFER;                      // #115: a shell's dev offer would add Settings' Language row
    const child = spawn(process.env.PYTHON || 'python', ['-m', 'usage_monitor.ui.devserver', '--port', String(PORT), '--scenario', 'normal', '--offline'],
      { cwd: REPO, env, windowsHide: true });
    let buf = '';
    const timer = setTimeout(() => { child.kill(); reject(new Error('dev server did not print its address: ' + buf)); }, 60000);
    child.stdout.on('data', d => {
      buf += d.toString();
      const m = /url=(\S+)/.exec(buf);
      if (m) { clearTimeout(timer); resolve({ child, url: m[1] }); }
    });
    child.stderr.on('data', d => { buf += d.toString(); });
    child.on('exit', code => { clearTimeout(timer); reject(new Error('dev server exited early (' + code + '): ' + buf)); });
  });
}

// A screenshot's pixels: Chromium writes 8-bit RGB or RGBA, not interlaced. { width, height, bpp, data } with no filter left.
function decodePng(buf) {
  if (buf.readUInt32BE(0) !== 0x89504e47) throw new Error('not a PNG');
  let at = 8, width = 0, height = 0, bpp = 0;
  const parts = [];
  while (at < buf.length) {
    const size = buf.readUInt32BE(at);
    const type = buf.toString('latin1', at + 4, at + 8);
    const body = buf.subarray(at + 8, at + 8 + size);
    if (type === 'IHDR') {
      width = body.readUInt32BE(0);
      height = body.readUInt32BE(4);
      if (body[8] !== 8 || (body[9] !== 2 && body[9] !== 6) || body[12] !== 0) {
        throw new Error('a PNG this cannot read: depth ' + body[8] + ', colour type ' + body[9] + ', interlace ' + body[12]);
      }
      bpp = body[9] === 6 ? 4 : 3;
    } else if (type === 'IDAT') {
      parts.push(body);
    } else if (type === 'IEND') {
      break;
    }
    at += 12 + size;
  }
  const raw = zlib.inflateSync(Buffer.concat(parts));
  const stride = width * bpp;
  const data = Buffer.alloc(height * stride);
  for (let y = 0; y < height; y++) {
    const filter = raw[y * (stride + 1)];
    const src = y * (stride + 1) + 1;
    const row = y * stride;
    for (let x = 0; x < stride; x++) {
      const a = x >= bpp ? data[row + x - bpp] : 0;
      const b = y ? data[row - stride + x] : 0;
      const c = x >= bpp && y ? data[row - stride + x - bpp] : 0;
      let v = raw[src + x];
      if (filter === 1) v += a;
      else if (filter === 2) v += b;
      else if (filter === 3) v += (a + b) >> 1;
      else if (filter === 4) {
        const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
        v += pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
      }
      data[row + x] = v & 255;
    }
  }
  return { width, height, bpp, data };
}

function median(values) {
  const s = Float64Array.from(values).sort();
  const n = s.length;
  return n ? (n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2) : NaN;
}

// One screen's reading, from a picture of exactly its box (see the header).
function read(png) {
  const { width: w, height: h, bpp, data } = png;
  const edge = [], ring = [], centre = [], in12 = [];
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const cx = Math.min(x, w - 1 - x), cy = Math.min(y, h - 1 - y);
      if (cx < CORNER && cy < CORNER) continue;
      const i = (y * w + x) * bpp;
      const lum = 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2];
      const d = Math.min(x + 0.5, w - x - 0.5, y + 0.5, h - y - 0.5);
      if (d < 1) edge.push(lum);
      if (d < 0.1 * h) ring.push(lum);
      if (d >= 0.25 * h) centre.push(lum);
      if (cx === 12 && y >= h / 4 && y < 3 * h / 4) in12.push(lum);
    }
  }
  const c = median(centre);
  const round = v => Math.round(v * 1000) / 1000;
  return { centre: round(c), edge: round(median(edge) / c), ring: round(median(ring) / c), in12: round(median(in12) / c) };
}

// The screen's box in CSS px (its padding box: a border is the collar's) and what its texture was given
const BOX = (sel) => {
  const el = document.querySelector(sel);
  if (!el) return null;
  const r = el.getBoundingClientRect();
  const cs = getComputedStyle(el);
  const side = (name) => parseFloat(cs.getPropertyValue('border-' + name + '-width')) || 0;
  return { x: r.left + side('left'), y: r.top + side('top'), w: r.width - side('left') - side('right'),
    h: r.height - side('top') - side('bottom'), fade: cs.getPropertyValue('--ov-fade').trim(),
    pictures: (cs.backgroundImage.match(/(?:^|[\s,(])(?:radial-gradient|linear-gradient|repeating-linear-gradient|url)\(/g) || []).length };
};

async function addStyle(page, css) {
  await page.evaluate((text) => { const s = document.createElement('style'); s.textContent = text; document.head.appendChild(s); }, css);
  await page.waitForTimeout(150);
}

async function shoot(page, box, name, margin) {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  const vp = page.viewportSize();
  const x = Math.max(0, Math.round(box.x) - margin), y = Math.max(0, Math.round(box.y) - margin);
  await page.screenshot({ path: path.join(SHOTS, name + '.png'),
    clip: { x, y, width: Math.min(vp.width - x, Math.round(box.w) + 2 * margin), height: Math.min(vp.height - y, Math.round(box.h) + 2 * margin) } });
}

async function measure(page, box) {
  const clip = { x: Math.round(box.x), y: Math.round(box.y), width: Math.round(box.w), height: Math.round(box.h) };
  return read(decodePng(await page.screenshot({ clip })));
}

const failures = [];
const fail = (msg) => { failures.push(msg); console.log('FAIL', msg); };

function judge(label, m) {
  if (!(m.ring >= RING[0] && m.ring <= RING[1])) fail(label + ': the outer 10 % ring is ' + m.ring + ' of the centre, not between ' + RING.join(' and '));
  if (!(m.in12 < IN12)) fail(label + ': 12 px in from its edge it is ' + m.in12 + ' of the centre, not under ' + IN12);
}

async function run(browser, url, variant, [width, height], result) {
  const tag = variant + '-' + width + 'x' + height;
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, reducedMotion: 'no-preference' });
  const page = await context.newPage();
  page.on('pageerror', e => fail(tag + ': the page raised an error: ' + e.message));
  try {
    await page.clock.install();
    await page.goto(url);
    // the opening: its screen stands where the big screen is; the clock stops 0.7 s in, its fade-on (CSS, real time) ends
    let opening = null;
    try {
      await page.waitForSelector('.ov-b-big > .ov-b-scr', { timeout: 20000 });
      const now = await page.evaluate(() => Date.now());
      await page.clock.pauseAt(now + OPENING_AT);
      await page.waitForTimeout(500);
      opening = await page.evaluate(BOX, '.ov-b-big > .ov-b-scr');
    } catch (e) {
      fail(tag + ': the opening did not play (' + e.message.split('\n')[0] + ')');
    }
    if (opening) {
      await shoot(page, opening, tag + '-opening', 8);
      await addStyle(page, HIDE_OPENING);
      await shoot(page, opening, tag + '-opening-bare', 8);
      const m = Object.assign({ variant, size: tag.slice(variant.length + 1), screen: 'opening', box: [opening.w, opening.h], fade: opening.fade,
        pictures: opening.pictures }, await measure(page, opening));
      result.rows.push(m);
      console.log([tag.padEnd(14), 'opening   ', 'box ' + Math.round(opening.w) + 'x' + Math.round(opening.h), 'ring ' + m.ring, '12 px in ' + m.in12,
        'edge ' + m.edge, 'fade ' + opening.fade].join(' | '));
      judge(tag + ' the opening\'s screen', m);
      await page.clock.resume();
    }
    // the dashboard, once the opening has gone and the page's entrance has played
    await page.waitForSelector('.ov-boot', { state: 'detached', timeout: 20000 }).catch(() => fail(tag + ': the opening did not end'));
    await page.waitForFunction(() => document.documentElement.getAttribute('data-theme') === 'overseer' && document.querySelector('#main .nm-card'),
      null, { timeout: 20000 });
    await page.waitForTimeout(1500);
    const variantNow = await page.evaluate(() => document.documentElement.getAttribute('data-variant'));
    if (variantNow !== variant) fail(tag + ': the page is in ' + variantNow + ', not ' + variant);
    const big = await page.evaluate(BOX, '.nm-app');
    if (!big) {
      fail(tag + ': no big screen (.nm-app)');
      return;
    }
    await shoot(page, big, tag + '-big-screen', 16);
    await addStyle(page, HIDE_PAGE);
    await shoot(page, big, tag + '-big-screen-bare', 16);
    const m = Object.assign({ variant, size: tag.slice(variant.length + 1), screen: 'big screen', box: [big.w, big.h], fade: big.fade,
      pictures: big.pictures }, await measure(page, big));
    result.rows.push(m);
    console.log([tag.padEnd(14), 'big screen', 'box ' + Math.round(big.w) + 'x' + Math.round(big.h), 'ring ' + m.ring, '12 px in ' + m.in12,
      'edge ' + m.edge, 'fade ' + big.fade, big.pictures + ' pictures'].join(' | '));
    judge(tag + ' the big screen', m);
  } finally {
    await context.close();
  }
}

// The colour, saved as the app saves it, before the page that is read is loaded
async function choose(browser, url, variant) {
  const context = await browser.newContext({ viewport: { width: 1184, height: 741 }, reducedMotion: 'reduce' });
  const page = await context.newPage();
  try {
    await page.goto(url);
    await page.waitForSelector('meta[name=monitor-token]', { state: 'attached' });
    const token = await page.evaluate(() => document.querySelector('meta[name=monitor-token]').content);
    const status = await page.evaluate(async ([s, t]) => {
      const res = await fetch('/api/settings', { method: 'POST', headers: { 'X-Monitor-Token': t, 'Content-Type': 'application/json' }, body: JSON.stringify(s) });
      return res.status;
    }, [{ theme_id: 'overseer', theme_variant: variant, reduce_motion: false }, token]);
    if (status !== 200) fail(variant + ': the settings were not saved (HTTP ' + status + ')');
  } finally {
    await context.close();
  }
}

(async () => {
  const { child, url } = await startServer();
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const result = { variants: VARIANTS, sizes: SIZES.map(s => s.join('x')), rows: [] };
  try {
    for (const variant of VARIANTS) {
      await choose(browser, url, variant);
      for (const size of SIZES) await run(browser, url, variant, size, result);
    }
  } finally {
    await browser.close();
    child.kill();
    if (OUT) fs.writeFileSync(OUT, JSON.stringify(Object.assign({ failures }, result), null, 2));
    try { fs.rmSync(APPDATA, { recursive: true, force: true }); } catch (e) { /* the server may still hold a file; the OS cleans the temp folder */ }
  }
  console.log(failures.length ? 'VERDICT: FAIL (' + failures.length + ')' : 'VERDICT: PASS');
  if (failures.length) process.exitCode = 1;
})().catch(e => { console.error(e); process.exit(1); });
