// Real-browser check of Overseer's opening (#81) on the page's own clock: it goes up only once the case is in, nothing on the
// case changes while it plays, and its covers sit on their screens. The captures #81 was built and reviewed with loaded every
// file before the overlay and stepped a fake clock, so they could not see what comes late in the app: a colour key (the themes
// list comes with the first state, as overseer.js does), a font (on a switch to the look) or the access screen's collar (asked
// for only once the overlay was built). Here each of them is held back on purpose, as the review found them.
//
// Not part of the pytest run (it needs Playwright for node and a Chromium). It starts the dev server itself, on a throwaway
// settings folder (USAGE_MONITOR_DEV_INSTANCE=1, USAGE_MONITOR_APPDATA_DIR in the temp folder, removed at the end: never your
// real settings or data) and with --offline (a made-up supporters list, so it never leaves 127.0.0.1, #121), and drives the
// real dashboard.
//
//   NODE_PATH=<folder with node_modules/playwright> node tests/browser/opening_probe.js [options]
//
//   --repo <dir>        the checkout to run (default: this one)
//   --port <n>          the dev server's port (default 0: a free one)
//   --variants a,b      Overseer's colours for the cases that open the page in the look (default boy,pip)
//   --sizes a,b         the pages, WxH (default 1184x741,1100x700: the default window's page, where the knob group stays in view
//                       while the opening plays, and one where it waits under the access panel)
//   --cases a,b         late,open,switch by default (below)
//   --runs <n>          the runs of each case (default 2)
//   --shots <dir>       per run, the opening's first frame and its frame at 2.10 s, and where the case changed, what changed
//   --out <file.json>   every reading as JSON
//   CHROMIUM_PATH       a Chromium to launch instead of Playwright's own
//
// The cases, each in a browser context of its own (a fresh session: the opening due), motion on:
//   late    the page opened in the look, with the themes list (/api/themes: the colour keys), every font and the access screen's
//           collar (parts/access.webp) answered LATE_MS after the page asks for each, so each comes after overseer.js has
//           started: the order #81's review found the app in, made sure of
//   open    the page opened in the look, nothing held back
//   switch  the page opened in Nostromo (its opening seen), Overseer chosen on Settings' theme card (its own colour, Pip):
//           its sheet, its fonts and the collar come with the switch. Run once a size, whatever --variants says
// An init script reads the page each animation frame until the overlay is in, and when it goes in; a CDP screencast takes every
// frame Chromium paints. Which of them the opening is in is told by the page itself: a 2 px mark in the window's top left corner
// (left out of the case) turns from magenta to green in the task that puts the overlay in, and to blue in the first animation
// frame 2.10 s into the opening, so the frames are the green ones, and the last of them is the one at 2.10 s.
//
// Exit code 1 and "VERDICT: FAIL" when, in any run:
//   - the opening did not play, or the page raised an error;
//   - the overlay went in before the colour keys were drawn (#variants' buttons, the chosen one pressed), while a font was
//     loading (document.fonts.status), or before the collar's picture had come (its resource timing);
//   - (late, open) the curtain showed the case (.nm-content drawn under html[data-fx-boot]) before its keys, its fonts and its
//     header's gauges were in;
//   - the case changed while the opening played: in a frame painted from the overlay's first to 2.10 s, more than CASE_PX of the
//     case's pixels are more than LEVELS from the frame at 2.10 s in a channel. The case is every pixel but the screens' glass
//     (the main screen and each covered screen 4 px inside its box, as the big screen and the covers stand: the 1 px the
//     collars lap onto the glass is case; the access screen inside its rim) and the lamps' lenses (9 px and a px round them);
//   - at 2.10 s a cover is off its screen (4 px inside the box; the LINK lamp's 7.5 px inside its ring), the big screen off the
//     main screen's box or the access panel off DATA HEALTH's, by more than 0.5 px.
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
const SIZES = opt('sizes', '1184x741,1100x700').split(',').map(s => s.split('x').map(Number));
const CASES = opt('cases', 'late,open,switch').split(',');
const RUNS = +opt('runs', '2');
const APPDATA = fs.mkdtempSync(path.join(os.tmpdir(), 'usage-monitor-opening-'));

const LATE_MS = 250;                     // how long the late case holds each answer (inside overseer.js' 600 ms wait)
const LEVELS = 8;                        // a pixel of the case that moves more than this in a channel has changed
const CASE_PX = 0;                       // the case's pixels that may change while the opening plays
const AT = 2100;                         // ms into the opening: its last frame before the hand-over (2150)
const SLACK = 0.5;                       // px a cover, the big screen or the panel may be off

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

// What the page says each animation frame until the overlay is in, and as it goes in (the MutationObserver's microtask, in the
// task that built it), and the frames' mark (see the header): run before the page's scripts.
const WATCH = (ms) => {
  const log = window.__opening = { frames: [], at: null, done: false };
  const mark = document.createElement('div');
  mark.style.cssText = 'position:fixed;left:0;top:0;width:2px;height:2px;z-index:2147483647;pointer-events:none;background:#f0f';
  document.addEventListener('DOMContentLoaded', () => document.body.appendChild(mark));
  const read = () => {
    const keys = document.getElementById('variants');
    const content = document.querySelector('.nm-content');
    return { t: Math.round(performance.now() * 10) / 10, boot: document.documentElement.getAttribute('data-fx-boot'),
      content: content ? getComputedStyle(content).visibility : null, keys: keys ? keys.querySelectorAll('button').length : -1,
      chosen: !!document.querySelector('#variants button.on'), fonts: document.fonts ? document.fonts.status : null,
      gauges: document.querySelectorAll('.nm-gauge').length };
  };
  new MutationObserver(() => {
    if (log.at || !document.querySelector('.ov-boot')) { return; }
    const now = read();
    const collar = performance.getEntriesByType('resource').filter((e) => /\/parts\/access\.webp/.test(e.name))[0];
    now.collar = collar ? Math.round(collar.responseEnd) : null;
    now.epoch = performance.timeOrigin + performance.now();
    log.at = now;
    mark.style.background = '#0f0';
    const end = () => {
      if (performance.now() >= now.t + ms) {
        mark.style.background = '#00f';
        log.done = true;
      } else {
        requestAnimationFrame(end);
      }
    };
    requestAnimationFrame(end);
  }).observe(document, { childList: true, subtree: true });
  const tick = () => {
    if (!log.at) {
      log.frames.push(read());
      requestAnimationFrame(tick);
    }
  };
  requestAnimationFrame(tick);
};

// At 2.10 s: where the covers, the big screen and the panel stand against what they stand on, and the boxes the case leaves out
const GEOMETRY = () => {
  const screen = document.getElementById('screen').getBoundingClientRect();
  const box = (el, inset) => {
    const r = el.getBoundingClientRect();
    return [r.left - screen.left + inset, r.top - screen.top + inset, r.width - 2 * inset, r.height - 2 * inset];
  };
  const shown = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const ov = document.querySelector('.ov-boot');
  if (!ov) { return null; }
  const want = [];
  [['.nm-gauge, #uplink, #data-age', 4], ['#health .nm-kv b', 4], ['#uplink-dot', 7.5]].forEach(([sel, inset]) => {
    document.querySelectorAll(sel).forEach((el) => { if (shown(el)) { want.push({ what: el.id || el.className, at: box(el, inset) }); } });
  });
  const placed = (el) => ['left', 'top', 'width', 'height'].map((k) => parseFloat(el.style[k]));
  const covers = Array.from(ov.children).filter((c) => c.classList.contains('ov-c')).map(placed);
  const app = document.querySelector('.nm-app');
  const health = document.getElementById('health');
  const big = box(app, 0);
  const band = health && shown(health) ? box(health, 0) : null;
  const off = (a, b) => (a && b ? Math.max(...a.map((v, i) => Math.abs(v - b[i]))) : Infinity);
  return {
    covers: want.map((w, i) => ({ what: w.what, off: +off(covers[i], w.at).toFixed(2) })), count: [covers.length, want.length],
    big: +off(placed(ov.querySelector('.ov-b-big')), big).toFixed(2),
    band: band ? +off(placed(ov.querySelector('.ov-b-band')), [band[0], band[1], big[0] + big[2] - band[0], band[3]]).toFixed(2) : null,
    // the boxes the case leaves out, in the window's px: the screens' glass, the lenses (a px round them)
    glass: [box(app, 4), ...Array.from(document.querySelectorAll('.nm-gauge, #uplink, #data-age')).filter(shown).map((el) => box(el, 4)),
      box(ov.querySelector('.ov-b-log'), 3)],
    lenses: [document.getElementById('uplink-dot'), ...ov.querySelectorAll('.ov-b-lamp')].filter(Boolean).map((el) => box(el, 6.5))
  };
};

const failures = [];
const fail = (msg) => { failures.push(msg); console.log('FAIL', msg); };

// The case's mask: 1 where a pixel is the case's
function caseMask(width, height, geo) {
  const mask = new Uint8Array(width * height).fill(1);
  const cut = ([x, y, w, h]) => {
    for (let j = Math.max(0, Math.floor(y)); j < Math.min(height, Math.ceil(y + h)); j++) {
      for (let i = Math.max(0, Math.floor(x)); i < Math.min(width, Math.ceil(x + w)); i++) { mask[j * width + i] = 0; }
    }
  };
  geo.glass.forEach(cut);
  geo.lenses.forEach(cut);
  cut([0, 0, 2, 2]);                                       // the frames' mark
  return mask;
}

// The frames' mark: 'pre' (magenta), 'on' (green: the overlay is in), 'end' (blue: 2.10 s into the opening), or null
function markOf(png) {
  const [r, g, b] = png.data.subarray(0, 3);
  if (r > 200 && g < 60 && b > 200) return 'pre';
  if (r < 60 && g > 200 && b < 60) return 'on';
  if (r < 60 && g < 60 && b > 200) return 'end';
  return null;
}

function changed(a, b, mask) {
  let n = 0;
  let x0 = Infinity, y0 = Infinity, x1 = -1, y1 = -1;
  for (let p = 0; p < mask.length; p++) {
    if (!mask[p]) continue;
    const i = p * a.bpp, k = p * b.bpp;
    if (Math.abs(a.data[i] - b.data[k]) > LEVELS || Math.abs(a.data[i + 1] - b.data[k + 1]) > LEVELS || Math.abs(a.data[i + 2] - b.data[k + 2]) > LEVELS) {
      n++;
      const x = p % a.width, y = (p - x) / a.width;
      x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
    }
  }
  return { n, box: n ? [x0, y0, x1 + 1, y1 + 1] : null };
}

async function settings(browser, url, patch) {
  const context = await browser.newContext({ viewport: { width: 1184, height: 741 }, reducedMotion: 'reduce' });
  const page = await context.newPage();
  try {
    await page.goto(url);
    await page.waitForSelector('meta[name=monitor-token]', { state: 'attached' });
    const status = await page.evaluate(async (s) => {
      const token = document.querySelector('meta[name=monitor-token]').content;
      const res = await fetch('/api/settings', { method: 'POST', headers: { 'X-Monitor-Token': token, 'Content-Type': 'application/json' }, body: JSON.stringify(s) });
      return res.status;
    }, patch);
    if (status !== 200) fail('the settings were not saved (HTTP ' + status + '): ' + JSON.stringify(patch));
  } finally {
    await context.close();
  }
}

async function run(browser, url, kase, variant, [width, height], n, result) {
  const tag = kase + '-' + variant + '-' + width + 'x' + height + '-' + n;
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, reducedMotion: 'no-preference' });
  if (kase === 'switch') {
    await context.addInitScript(() => { try { sessionStorage.setItem('nm-boot-session', '1'); } catch (e) { /* a fresh session */ } });
  }
  await context.addInitScript(WATCH, AT);
  const page = await context.newPage();
  page.on('pageerror', e => fail(tag + ': the page raised an error: ' + e.message));
  if (kase === 'late') {
    const late = async (route) => { await new Promise((r) => setTimeout(r, LATE_MS)); await route.continue(); };
    await page.route('**/api/themes*', late);
    await page.route('**/static/fonts/**', late);
    await page.route('**/parts/access.webp', late);
  }
  const cdp = await context.newCDPSession(page);
  const frames = [];
  cdp.on('Page.screencastFrame', (f) => {
    frames.push({ ts: f.metadata.timestamp * 1000, data: f.data });
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  });
  const row = { case: kase, variant, size: width + 'x' + height, run: n };
  result.rows.push(row);
  try {
    if (kase === 'switch') {
      await page.goto(url + '#settings');
      await page.waitForSelector('[data-theme-id="overseer"]', { timeout: 20000 });
      await page.waitForTimeout(1500);
      await cdp.send('Page.startScreencast', { format: 'png', everyNthFrame: 1 });
      await page.click('[data-theme-id="overseer"]');
    } else {
      await cdp.send('Page.startScreencast', { format: 'png', everyNthFrame: 1 });
      await page.goto(url);
    }
    try {
      await page.waitForFunction(() => window.__opening && window.__opening.done, null, { polling: 'raf', timeout: 20000 });
    } catch (e) {
      fail(tag + ': the opening did not play');
      return;
    }
    const geo = await page.evaluate(GEOMETRY);
    await page.waitForTimeout(80);
    await cdp.send('Page.stopScreencast');
    const log = await page.evaluate(() => window.__opening);
    const at = log.at;
    Object.assign(row, { at, geometry: geo });
    console.log([tag.padEnd(28), 'up at ' + at.t + ' ms', 'keys ' + at.keys + (at.chosen ? ' (one pressed)' : ''), 'fonts ' + at.fonts,
      'collar ' + (at.collar === null ? 'not in' : 'in at ' + at.collar + ' ms')].join(' | '));
    if (at.keys !== 5 || !at.chosen) fail(tag + ': the overlay went in with ' + at.keys + ' colour keys drawn' + (at.chosen ? '' : ', none pressed'));
    if (at.fonts === 'loading') fail(tag + ': the overlay went in while a font was loading');
    if (at.collar === null || at.collar > at.t) fail(tag + ': the overlay went in before the access screen\'s collar had come');
    if (kase !== 'switch') {
      const early = log.frames.filter((f) => f.boot && f.content === 'visible' &&
        (f.keys !== 5 || !f.chosen || f.fonts === 'loading' || (width > 1000 && f.gauges !== 3)));
      row.curtain = { frames: log.frames.length, shown: log.frames.filter((f) => f.boot && f.content === 'visible').length, early: early.length };
      if (early.length) fail(tag + ': the curtain showed the case before it was in, first at ' + early[0].t + ' ms: ' + JSON.stringify(early[0]));
    }
    if (!geo) {
      fail(tag + ': the overlay was gone by 2.10 s');
      return;
    }
    const worst = Math.max(...geo.covers.map((c) => c.off));
    if (geo.count[0] !== geo.count[1]) fail(tag + ': ' + geo.count[0] + ' covers for ' + geo.count[1] + ' screens and lamps');
    geo.covers.filter((c) => c.off > SLACK).forEach((c) => fail(tag + ': the cover of ' + c.what + ' is ' + c.off + ' px off it at 2.10 s'));
    if (geo.big > SLACK) fail(tag + ': the big screen is ' + geo.big + ' px off the main screen\'s box at 2.10 s');
    if (geo.band !== null && geo.band > SLACK) fail(tag + ': the access panel is ' + geo.band + ' px off DATA HEALTH\'s box at 2.10 s');
    // the case, frame by frame, from the first frame painted with the overlay (the mark green) to the one at 2.10 s (the last
    // green one), against that one
    const png = (f) => decodePng(Buffer.from(f.data, 'base64'));
    const playing = frames.filter((f) => f.ts > at.epoch - 1000 && markOf(png(f)) === 'on');
    if (playing.length < 10) {
      fail(tag + ': only ' + playing.length + ' frames were painted while the opening played');
      return;
    }
    const last = png(playing[playing.length - 1]);
    const mask = caseMask(last.width, last.height, geo);
    const cases = mask.reduce((s, v) => s + v, 0);
    let moved = 0, most = { n: 0 };
    playing.slice(0, -1).forEach((f) => {
      const c = changed(png(f), last, mask);
      if (c.n > CASE_PX) {
        moved++;
        if (c.n > most.n) { most = Object.assign({ ms: Math.round(f.ts - at.epoch), frame: f }, c); }
      }
    });
    Object.assign(row, { frames: playing.length, casePx: cases, moved, most: most.n ? { ms: most.ms, n: most.n, box: most.box } : null, coversOff: worst });
    console.log([' '.repeat(28), playing.length + ' frames from ' + Math.round(playing[0].ts - at.epoch) + ' ms', 'case ' + cases + ' px',
      moved ? moved + ' changed (most ' + most.n + ' px at ' + most.ms + ' ms in ' + most.box.join(',') + ')' : 'none changed',
      'covers off ' + worst + ' px'].join(' | '));
    if (moved) fail(tag + ': the case changed in ' + moved + ' frames while the opening played (at most ' + most.n + ' px, at ' + most.ms + ' ms, in ' + most.box.join(',') + ')');
    if (SHOTS) {
      fs.mkdirSync(SHOTS, { recursive: true });
      fs.writeFileSync(path.join(SHOTS, tag + '-first.png'), Buffer.from(playing[0].data, 'base64'));
      fs.writeFileSync(path.join(SHOTS, tag + '-2100.png'), Buffer.from(playing[playing.length - 1].data, 'base64'));
      if (most.n) fs.writeFileSync(path.join(SHOTS, tag + '-changed-' + most.ms + '.png'), Buffer.from(most.frame.data, 'base64'));
    }
  } finally {
    await context.close();
  }
}

(async () => {
  const { child, url } = await startServer();
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const result = { variants: VARIANTS, sizes: SIZES.map(s => s.join('x')), cases: CASES, runs: RUNS, rows: [] };
  try {
    for (const kase of CASES.filter((c) => c !== 'switch')) {
      for (const variant of VARIANTS) {
        await settings(browser, url, { theme_id: 'overseer', theme_variant: variant, reduce_motion: false });
        for (const size of SIZES) {
          for (let n = 1; n <= RUNS; n++) await run(browser, url, kase, variant, size, n, result);
        }
      }
    }
    if (CASES.includes('switch')) {
      for (const size of SIZES) {
        for (let n = 1; n <= RUNS; n++) {
          await settings(browser, url, { theme_id: 'nostromo', reduce_motion: false });
          await run(browser, url, 'switch', 'pip', size, n, result);
        }
      }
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
