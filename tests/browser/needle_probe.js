// Real-browser check of Overseer's header needles while they move (#148): nothing outside their gauges' screens changes, at any
// display scale, while they rise with the entrance that opens the dashboard and while a new reading turns them; they keep
// #127's timing, and under reduced motion they stand at their readings. Before #148 a needle moved by its transform, which is
// the compositor's: while it moved, the page drew what is painted after it (the next gauges' collars, LINK's and DATA AGE's
// words) on a layer of its own, otherwise rounded, and put it back when the needle stopped. At 125 % display scaling 1,867 px
// of the case round the gauges changed, by up to 61 levels, and at every scale the words lost their subpixel edges. The needle
// now turns by its own angle (--ov-n, overseer.css), which only draws the needle again.
//
// Not part of the pytest run (it needs Playwright for node and a Chromium). It starts the dev server itself, on a throwaway
// settings folder (USAGE_MONITOR_DEV_INSTANCE=1, USAGE_MONITOR_APPDATA_DIR in the temp folder, removed at the end: never your
// real settings or data) and with --offline (a made-up supporters list, so it never leaves 127.0.0.1, #121), and drives the
// real dashboard. tests/test_motion.py holds what the sheets say about the needle through a cascade; this holds what a browser
// draws from it.
//
//   NODE_PATH=<folder with node_modules/playwright> node tests/browser/needle_probe.js [options]
//
//   --repo <dir>        the checkout to run (default: this one)
//   --port <n>          the dev server's port (default 0: a free one)
//   --variants a,b      Overseer's colours (default boy,pip)
//   --scales a,b        the display scales, in % (default 100,125,150,175): the page at the default window's size, 1184 x 741,
//                       at that device pixel ratio, as WebView2 lays it out at that scaling
//   --shots <dir>       per colour, scale and move, the rest frame, the frame that differs most from it and the difference
//                       (each channel's difference, 8 x brighter, in the page's px)
//   --out <file.json>   every reading as JSON
//   CHROMIUM_PATH       a Chromium to launch instead of Playwright's own
//
// Per colour and scale, each in a browser context of its own, motion on (but in reduced), the opening's session flag set (no
// opening: the needles rise with the entrance itself, as they do at the opening's hand-over):
//   timing  the page opened with its clock paused 1 s in, so no reading comes and app.js's 440 ms timer that ends the rise
//           (.fx-rise) waits: once the rise has run, the needle's transition is 240 ms, ease-out (a new reading's turn), and a
//           gauge marked .fx-rise gives its needle ovx-rise, 300 ms, ease-out, backwards (#127).
//   rise    the same page opened afresh with a rule that stretches ovx-rise to 100 s: each needle's rise set by the Web
//           Animations API to each of POINTS along its path while it runs, a frame at each; then the clock run on (the timer
//           takes .fx-rise off) and the frame at rest. Each frame against the rest frame: no pixel outside the three gauges'
//           screens (each one's padding box, 1 px more each side) differs by more than LEVELS in a channel; at each point a
//           needle stands elsewhere than at rest (the rise moved it: a gauge at 0 % has nothing to rise). And the frame at rest
//           against the same page once its gauges are drawn afresh (each gauge's box another colour for a frame, then its own):
//           no pixel anywhere differs by more than REST_LEVELS. At 100 % the parts of a screen drawn while a needle moved kept a
//           faint seam and brighter tick edges after it stopped (after the rise 30 px, after a turn 107 px, by up to 36 levels)
//           until something drew the gauge again; app.js draws it again when a move ends (fx-redraw, #148).
//   sweep   then each gauge's --ov-a turned 120 deg (as app.js turns it in place for a new reading), the turn stretched to
//           100 s the same way and set to each of POINTS: each frame against the frame once the turn has ended, the same way;
//           at each point every needle stands elsewhere than at the end; and the frame at the end against the gauges drawn
//           afresh, as after the rise.
//   reduced the page opened with the reduce_motion setting on: from the first frame a needle is drawn in, none has an
//           animation or a transition running, none is marked .fx-rise, and each stands at its reading (its transform is the
//           rotation its gauge's --ov-a names, to 0.001).
// Exit code 1 and "VERDICT: FAIL" when a check fails, a gauge or its needle is missing, or the page raised an error.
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
const SCALES = opt('scales', '100,125,150,175').split(',').map(Number);
const APPDATA = fs.mkdtempSync(path.join(os.tmpdir(), 'usage-monitor-needle-'));

const VIEW = { width: 1184, height: 741 };          // the default window's page
const LEVELS = 8;                                   // a pixel that moves more than this in a channel has changed (as opening_probe's)
const REST_LEVELS = 3;                              // the same page and state captured twice: a pixel moves by 3 at most
const POINTS = [0.01, 0.05, 0.1, 0.2, 0.35, 0.5, 0.7, 0.9];   // where along a move its frames are taken, as shares of its time
const STRETCH = 100000;                             // ms: a move held in flight
const TURN = 120;                                   // deg: the sweep's new reading, from the one shown
const RISE = { name: 'ovx-rise', duration: '0.3s', easing: 'ease-out', fill: 'backwards' };
const TURNING = { duration: '0.24s', easing: 'ease-out' };
const PAUSE_AT = 1000;                              // ms after the page's clock starts: where it stops

const failures = [];
const fail = (msg) => { failures.push(msg); console.log('FAIL', msg); };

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

// A grey picture as a PNG (the difference, for --shots)
function encodeGrey(width, height, grey) {
  const crcTable = Array.from({ length: 256 }, (_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
  const crc = (buf) => { let c = 0xffffffff; for (const b of buf) c = crcTable[(c ^ b) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  const chunk = (type, body) => {
    const head = Buffer.alloc(8); head.writeUInt32BE(body.length, 0); head.write(type, 4, 'latin1');
    const tail = Buffer.alloc(4); tail.writeUInt32BE(crc(Buffer.concat([head.subarray(4), body])), 0);
    return Buffer.concat([head, body, tail]);
  };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(width, 0); ihdr.writeUInt32BE(height, 4); ihdr[8] = 8; ihdr[9] = 0;
  const raw = Buffer.alloc((width + 1) * height);
  for (let y = 0; y < height; y++) grey.copy(raw, y * (width + 1) + 1, y * width, (y + 1) * width);
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]);
}

// The three gauges, each one's box and padding box (its screen: the 3 px border is the collar's) in CSS px, and its needle
const GAUGES = () => [...document.querySelectorAll('.nm-bar .nm-gauge')].map((g) => {
  const r = g.getBoundingClientRect();
  const cs = getComputedStyle(g);
  const needle = g.querySelector('.ov-g-needle');
  return {
    pad: [r.left + parseFloat(cs.borderLeftWidth), r.top + parseFloat(cs.borderTopWidth), r.right - parseFloat(cs.borderRightWidth),
      r.bottom - parseFloat(cs.borderBottomWidth)],
    turn: g.style.getPropertyValue('--ov-a').trim(), rising: g.classList.contains('fx-rise'),
    transform: needle ? getComputedStyle(needle).transform : null,
  };
});

// How two frames differ outside the gauges' screens: the pixels past LEVELS, the largest difference, and the difference itself
function compare(a, b, gauges, dpr, levels = LEVELS) {
  if (a.width !== b.width || a.height !== b.height) return { changed: a.width * a.height, max: 255, size: true };
  const masked = new Uint8Array(a.width * a.height);
  for (const g of gauges) {
    const [x0, y0, x1, y1] = g.pad;
    for (let y = Math.max(0, Math.floor((y0 - 1) * dpr)); y < Math.min(a.height, Math.ceil((y1 + 1) * dpr)); y++) {
      for (let x = Math.max(0, Math.floor((x0 - 1) * dpr)); x < Math.min(a.width, Math.ceil((x1 + 1) * dpr)); x++) masked[y * a.width + x] = 1;
    }
  }
  let changed = 0, max = 0;
  const grey = Buffer.alloc(a.width * a.height);
  for (let i = 0; i < a.width * a.height; i++) {
    if (masked[i]) continue;
    let d = 0;
    for (let k = 0; k < 3; k++) d = Math.max(d, Math.abs(a.data[i * a.bpp + k] - b.data[i * b.bpp + k]));
    grey[i] = Math.min(255, d * 8);
    if (d > max) max = d;
    if (d > levels) changed++;
  }
  return { changed, max, grey };
}

const NEEDLE_ANIMATIONS = () => document.getAnimations().filter((x) => x.effect && x.effect.target && x.effect.target.classList &&
  x.effect.target.classList.contains('ov-g-needle'));

async function openLook(browser, url, variant, dpr, opts) {
  const context = await browser.newContext({ viewport: VIEW, deviceScaleFactor: dpr, reducedMotion: 'no-preference', locale: 'en-US' });
  await context.addInitScript(() => { try { sessionStorage.setItem('ov-boot-session', '1'); } catch (e) { /* no storage: the opening plays, and the checks say so */ } });
  if (opts.stretch) {
    await context.addInitScript((ms) => { document.addEventListener('DOMContentLoaded', () => { const s = document.createElement('style');
      s.textContent = 'html[data-theme="overseer"] .nm-gauge.fx-rise .ov-g-needle { animation-duration: ' + ms + 'ms !important; }';
      document.head.appendChild(s); }); }, STRETCH);
  }
  if (opts.firstFrame) {
    // reduced: each animation frame until a needle is drawn, then that frame's needles and anything moving them
    await context.addInitScript(() => {
      window.__needles = null;
      const look = () => {
        const gauges = [...document.querySelectorAll('.nm-bar .nm-gauge')].filter((g) => g.querySelector('.ov-g-needle'));
        if (!gauges.length) { requestAnimationFrame(look); return; }
        window.__needles = gauges.map((g) => ({ turn: g.style.getPropertyValue('--ov-a').trim(), rising: g.classList.contains('fx-rise'),
          transform: getComputedStyle(g.querySelector('.ov-g-needle')).transform }));
        window.__moving = document.getAnimations().filter((x) => x.effect && x.effect.target && x.effect.target.classList &&
          x.effect.target.classList.contains('ov-g-needle')).length;
      };
      requestAnimationFrame(look);
    });
  }
  const token = decodeURIComponent((/[?&]k=([^&#]+)/.exec(url) || [])[1] || '');
  const base = url.replace(/\/\?.*$/, '');
  const set = await context.request.post(base + '/api/settings', { headers: { 'X-Monitor-Token': token, 'Content-Type': 'application/json' },
    data: { theme_id: 'overseer', theme_variant: variant, reduce_motion: !!opts.reduced } });
  if (!set.ok()) throw new Error('settings: ' + set.status());
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  if (!opts.reduced) {
    const start = new Date();
    await page.clock.install({ time: start });
    await page.clock.pauseAt(new Date(start.getTime() + PAUSE_AT));
  }
  await page.goto(url.replace(/#.*$/, '') + '#overview', { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.waitForFunction(() => document.documentElement.getAttribute('data-theme') === 'overseer' &&
    document.querySelectorAll('.nm-bar .ov-g-needle').length > 0, null, { timeout: 30000 });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(2500);                         // the entrance's own moves end (they run on the page's real time)
  return { context, page, errors };
}

// a few frames drawn: the page's clock is stopped, and its requestAnimationFrame with it, so the wait is the probe's own
const frames2 = (page) => page.waitForTimeout(150);
const shot = async (page) => decodePng(await page.screenshot());

function save(where, name, png) { if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); fs.writeFileSync(path.join(SHOTS, where + '-' + name + '.png'), png); } }

// A move's frame at rest against the same page once its gauges are drawn afresh (#148): each gauge's box another colour for a
// frame, then its own again, so the whole box is drawn anew
async function judgeRest(page, where, move, restPng) {
  await page.evaluate(() => document.querySelectorAll('.nm-bar .nm-gauge').forEach((g) => { g.style.backgroundColor = 'rgb(255 0 255)'; }));
  await frames2(page);
  await page.screenshot();
  await page.evaluate(() => document.querySelectorAll('.nm-bar .nm-gauge').forEach((g) => { g.style.backgroundColor = ''; }));
  await frames2(page);
  const freshPng = await page.screenshot();
  const fresh = decodePng(freshPng);
  const got = compare(decodePng(restPng), fresh, [], 1, REST_LEVELS);
  if (got.changed) {
    fail(`${where} ${move}: at rest ${got.changed} px differ from the gauges drawn afresh by more than ${REST_LEVELS} levels (at most ${got.max})`);
    save(where, move + '-fresh', freshPng);
    if (got.grey) save(where, move + '-rest-difference', encodeGrey(fresh.width, fresh.height, got.grey));
  }
  return { changed: got.changed, max: got.max };
}

// One move held in flight: its frames at POINTS against the frame at its end
async function judgeMove(page, where, move, setPoint, finish, dpr, everyNeedle) {
  const frames = [];
  for (const k of POINTS) {
    const playing = await page.evaluate(setPoint, k * STRETCH);
    await frames2(page);
    await page.waitForTimeout(120);
    const png = await page.screenshot();
    frames.push({ k, png, playing, needles: (await page.evaluate(GAUGES)).map((g) => g.transform) });
  }
  await finish();
  const restPng = await page.screenshot();
  const rest = decodePng(restPng);
  const gauges = await page.evaluate(GAUGES);
  const out = { move, points: [], rest: await judgeRest(page, where, move, restPng) };
  let worst = null;
  for (const f of frames) {
    const got = compare(decodePng(f.png), rest, gauges, dpr);
    const moved = f.needles.map((t, i) => t !== gauges[i].transform);
    out.points.push({ k: f.k, playing: f.playing, changed: got.changed, max: got.max, moved });
    if (!f.playing) fail(`${where} ${move} at ${f.k}: no move of a needle was playing`);
    if (got.changed) fail(`${where} ${move} at ${f.k}: ${got.changed} px outside the gauges' screens differ from the end by more than ${LEVELS} levels (at most ${got.max})`);
    if (everyNeedle ? !moved.every(Boolean) : !moved.some(Boolean)) fail(`${where} ${move} at ${f.k}: the needles stand where they end (${moved.join(',')})`);
    if (!worst || got.max > worst.max) worst = { k: f.k, max: got.max, png: f.png, grey: got.grey, width: rest.width, height: rest.height };
  }
  out.max = Math.max(...out.points.map((p) => p.max));
  out.changed = Math.max(...out.points.map((p) => p.changed));
  if (worst) {
    save(where, move + '-rest', restPng);
    save(where, move + '-worst-' + worst.k, worst.png);
    if (worst.grey) save(where, move + '-difference', encodeGrey(worst.width, worst.height, worst.grey));
  }
  console.log(`${where.padEnd(10)} ${move.padEnd(6)} frames ${POINTS.length} | px past ${LEVELS} levels outside the screens: ${out.changed} | largest difference ${out.max}` +
    ` | at rest against the gauges drawn afresh: ${out.rest.changed} px past ${REST_LEVELS}, largest ${out.rest.max}`);
  return out;
}

async function run(browser, url, variant, scale, result) {
  const dpr = scale / 100;
  const where = `${variant} ${scale}%`;
  const rec = result[`${variant}/${scale}`] = {};
  // timing: the rise run as it is, its mark kept by the stopped clock
  {
    const { context, page, errors } = await openLook(browser, url, variant, dpr, {});
    try {
      rec.timing = await page.evaluate(() => {
        const g = document.querySelector('.nm-bar .nm-gauge .ov-g-needle').closest('.nm-gauge');
        const n = g.querySelector('.ov-g-needle');
        const cs = getComputedStyle(n);
        const out = { rising: g.classList.contains('fx-rise'), transition: { duration: cs.transitionDuration, easing: cs.transitionTimingFunction } };
        out.animation = { name: cs.animationName, duration: cs.animationDuration, easing: cs.animationTimingFunction, fill: cs.animationFillMode };
        return out;
      });
      const t = rec.timing;
      if (!t.rising) fail(`${where} timing: the entrance that opened the dashboard marked no gauge .fx-rise`);
      if (t.transition.duration !== TURNING.duration || t.transition.easing !== TURNING.easing) fail(`${where} timing: the turn is ${JSON.stringify(t.transition)}, not ${JSON.stringify(TURNING)}`);
      if (JSON.stringify(t.animation) !== JSON.stringify(RISE)) fail(`${where} timing: the rise is ${JSON.stringify(t.animation)}, not ${JSON.stringify(RISE)}`);
      if (errors.length) fail(`${where} timing: the page raised ${errors.join(' | ')}`);
    } finally { await context.close(); }
  }
  // rise, then sweep, on one page
  {
    const { context, page, errors } = await openLook(browser, url, variant, dpr, { stretch: true });
    try {
      const gauges = await page.evaluate(GAUGES);
      if (gauges.length !== 3 || gauges.some((g) => !g.transform)) fail(`${where}: ${gauges.length} gauges, not 3 with a needle each`);
      if (!gauges.some((g) => g.rising)) fail(`${where} rise: no gauge is marked .fx-rise`);
      rec.rise = await judgeMove(page, where, 'rise', (t) => {
        const anims = document.getAnimations().filter((x) => x.animationName === 'ovx-rise');
        anims.forEach((x) => { x.currentTime = t; });
        return anims.length > 0 && anims.every((x) => x.playState === 'running');
      }, async () => { await page.clock.runFor(700); await page.waitForTimeout(800); }, dpr, false);
      const after = await page.evaluate(GAUGES);
      if (after.some((g) => g.rising)) fail(`${where} rise: a gauge is still marked .fx-rise once the clock ran on`);
      await page.addStyleTag({ content: 'html[data-theme="overseer"] .ov-g-needle { transition-duration: ' + STRETCH + 'ms !important; }' });
      rec.turns = await page.evaluate((turn) => [...document.querySelectorAll('.nm-bar .nm-gauge')].map((g) => {
        const was = parseFloat(g.style.getPropertyValue('--ov-a')) || 0;
        const now = was > 0 ? was - turn : was + turn;
        g.style.setProperty('--ov-a', now.toFixed(1) + 'deg');
        return [was, now];
      }), TURN);
      await frames2(page);
      rec.sweep = await judgeMove(page, where, 'sweep', (t) => {
        const anims = document.getAnimations().filter((x) => x.transitionProperty && x.effect && x.effect.target.classList.contains('ov-g-needle'));
        anims.forEach((x) => { x.currentTime = t; });
        return anims.length === 3 && anims.every((x) => x.playState === 'running');
      }, async () => {
        await page.evaluate(() => document.getAnimations().filter((x) => x.transitionProperty && x.effect && x.effect.target.classList.contains('ov-g-needle')).forEach((x) => x.finish()));
        await frames2(page);
        await page.waitForTimeout(500);
      }, dpr, true);
      if (errors.length) fail(`${where} rise and sweep: the page raised ${errors.join(' | ')}`);
    } finally { await context.close(); }
  }
  // reduced: the needles stand at their readings from the first frame they are drawn in
  {
    const { context, page, errors } = await openLook(browser, url, variant, dpr, { reduced: true, firstFrame: true });
    try {
      rec.reduced = await page.evaluate(() => ({ first: window.__needles, moving: window.__moving,
        now: document.getAnimations().filter((x) => x.effect && x.effect.target && x.effect.target.classList &&
          x.effect.target.classList.contains('ov-g-needle')).length }));
      const r = rec.reduced;
      if (!r.first || !r.first.length) fail(`${where} reduced: no needle was drawn`);
      for (const [i, n] of (r.first || []).entries()) {
        const a = parseFloat(n.turn) * Math.PI / 180;
        const m = /matrix\(([^)]+)\)/.exec(n.transform || '');
        const v = m ? m[1].split(',').map(Number) : null;
        const at = v && Math.abs(v[0] - Math.cos(a)) < 0.001 && Math.abs(v[1] - Math.sin(a)) < 0.001;
        if (!at) fail(`${where} reduced: needle ${i + 1} first drawn at ${n.transform}, not at its reading ${n.turn}`);
        if (n.rising) fail(`${where} reduced: gauge ${i + 1} marked .fx-rise`);
      }
      if (r.moving || r.now) fail(`${where} reduced: ${r.moving || r.now} animations or transitions on a needle`);
      if (errors.length) fail(`${where} reduced: the page raised ${errors.join(' | ')}`);
      console.log(`${where.padEnd(10)} reduced first frame: ${(r.first || []).map((n) => n.turn).join(', ')} | moving ${r.moving || 0}`);
    } finally { await context.close(); }
  }
}

(async () => {
  const { child, url } = await startServer();
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const result = {};
  try {
    for (const variant of VARIANTS) {
      for (const scale of SCALES) await run(browser, url, variant, scale, result);
    }
  } finally {
    await browser.close();
    child.kill();
    if (OUT) fs.writeFileSync(OUT, JSON.stringify({ failures, result }, null, 2));
    try { fs.rmSync(APPDATA, { recursive: true, force: true }); } catch (e) { /* the server may still hold a file; the OS cleans the temp folder */ }
  }
  console.log(failures.length ? 'VERDICT: FAIL (' + failures.length + ')' : 'VERDICT: PASS');
  if (failures.length) process.exitCode = 1;
})().catch(e => { console.error(e); process.exit(1); });
