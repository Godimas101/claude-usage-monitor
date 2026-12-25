// Real-browser check of Overseer's opening (#81) on the page's own clock: it goes up only once the case is in, nothing on the
// case changes while it plays, and its covers sit on their screens. The captures #81 was built and reviewed with loaded every
// file before the overlay and stepped a fake clock, so they could not see what comes late in the app: a colour key (the themes
// list comes with the first state, as overseer.js does), a key's pictures (asked for once its button is drawn), the rest of the
// case's pictures (asked for as the sheet applies, and trusted to come first), a font (on a switch to the look) or the access
// screen's collar (asked for only once the overlay was built). Here each of them is held back on purpose, as the review and
// its rechecks found them.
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
//   --cases a,b         late,faces,parts,open,switch,awayback by default (below)
//   --runs <n>          the runs of each case (default 2)
//   --away-after <ms>   how long the awayback case stays in the look before it leaves (default 100): more stands for a
//                       loaded machine, whose steps take longer; the case must hold its premise however long they take
//   --shots <dir>       per run, the opening's first screencast frame and its frame at 2.10 s, its first trace frame, and where
//                       the case changed, what changed
//   --out <file.json>   every reading as JSON
//   CHROMIUM_PATH       a Chromium to launch instead of Playwright's own
//
// The cases, each in a browser context of its own (a fresh session: the opening due), motion on:
//   late    the page opened in the look, with the themes list (/api/themes: the colour keys), every font and the access screen's
//           collar (parts/access.webp) answered LATE_MS after the page asks for each, so each comes after overseer.js has
//           started: the order #81's review found the app in, made sure of
//   faces   the page opened in the look, with the keys' pictures (parts/key-*.webp: each key's ring, face and pressed face)
//           answered FACES_MS after the page asks for each: #81's recheck saw the opening go up over bare keys, their faces
//           coming in under it
//   parts   the page opened in the look, with every other picture of the case (parts/*.webp but the keys' and the collar: the
//           plate, its edges and screws, the screens' collars, the knob, the lamp, the wear) answered PARTS_MS after the page
//           asks for each: #81's second recheck saw the opening go up over a bare window, the whole case filling in under it
//   open    the page opened in the look, nothing held back
//   switch  the page opened in Nostromo (its opening seen), Overseer chosen on Settings' theme card, which opens it in its default
//           colour (the one its theme file marks "default": Boy, #132): its sheet, its fonts and the collar come with the
//           switch. Run once a size, whatever --variants says. From the
//           frame the look is switched to, the window holds as on a first open: the curtain in every frame, dark until the
//           bare plate is in, the console once the case is (#81, Chris's answer 3 of 2026-12-24: before, the page showed in
//           the look's colours with no case, then in its case, until the opening covered it)
//   awayback the same switch with overseer.js held back until the look has been left: the look chosen, Nostromo chosen again
//           --away-after later, the script answered once the probe has seen Nostromo on <html>, and the look chosen once more
//           after it has come (it came while Nostromo was shown, so it was never started). Run once a size. Every frame with
//           the look on <html>, the first visit's and from the switch back, holds as on a first open (#81, the review of
//           Chris's answer 3: the way back raised no curtain, as the script was loaded, and showed the look with no case, then
//           the page in its case, before the opening). The script waits for the probe, not for a time: held a fixed 400 ms,
//           it came while the look was still shown when a loaded machine took longer over the steps before the switch away,
//           its opening went up and the switch away cut it, so the way back played nothing (#81)
// An init script reads the page each animation frame until the overlay is in, and when it goes in. Two films of the opening are
// taken: a CDP screencast at full size, which takes a frame only once the last one has been acknowledged, so it skips frames and
// its first frame of the opening can come 25 to 150 ms in; and Chromium's trace screenshots, one for every frame the compositor
// draws, the opening's first painted frame among them, at about 0.42 of the size, in JPEG. Which frames the opening is in is
// told by the page itself: an 8 px mark in the window's top left corner (left out of the case) turns from magenta to green in
// the task that puts the overlay in, and to blue in the first animation frame 2.10 s into the opening, so in each film the
// opening's frames are the green ones, and the last of them is the one at 2.10 s.
//
// Exit code 1 and "VERDICT: FAIL" when, in any run:
//   - the opening did not play, or the page raised an error;
//   - in the awayback case, overseer.js came while another look than Nostromo was on <html> (read in the page as it comes: its
//     load event on the way down, before the page's own handler decides whether to start it), never came, or the opening
//     went up before the way back: the case's premise did not hold, and nothing after it is judged;
//   - the overlay went in with the page in another colour than the run's (<html>'s data-variant, and the key pressed): the one
//     --variants set, or on a switch the theme file's default (#132);
//   - the overlay went in before the colour keys were drawn (#variants' buttons, the chosen one pressed), while a font was
//     loading (document.fonts.status), or before the collar's picture had come (its resource timing);
//   - a picture of the case (parts/), the screens' grain (noise-grain.png, which overseer.css names on :root as --ov-grain) or a
//     font that the page asked for before the overlay went in came after it (their resource timing), or one the page asked for
//     was still on its way when the run ended: so the case's pictures, the screens' grain and the print are all in for the
//     opening's first painted frame;
//   - a frame with the look on <html> before the overlay (every frame of a first open; on a switch, from the switch on) had no
//     curtain (html[data-fx-boot]), so the window showed the look's sheet before its opening (#81, Chris's answer 3);
//   - in such a frame the curtain showed the case (.nm-content drawn under html[data-fx-boot]) before its keys, its fonts, its
//     header's gauges and every picture of the case the sheet names on :root but the collar (their resource timing, read in
//     each frame: #81's second recheck) were in;
//   - in such a frame the curtain drew the bare plate (#screen's own ::before or ::after) while any picture they draw had not
//     come (their resource timing, read in each frame: with slow files the plate filled in piece by piece under the curtain,
//     #81's second recheck's F2), or drew one of the two and not the other (the plate comes in whole, in one frame);
//   - the case changed while the opening played. In the screencast: in a frame from its first of the opening to 2.10 s, more
//     than CASE_PX of the case's pixels are more than LEVELS from the frame at 2.10 s in a channel. The case is every pixel but
//     the screens' glass (the main screen and each covered screen 4 px inside its box, as the big screen and the covers stand:
//     the 1 px the collars lap onto the glass is case; the access screen inside its rim), the lamps' lenses (9 px and a px
//     round them) and the anti-aliased rim of the case's rounded corners (RIM px each side of each arc: Chromium draws those
//     px a few levels apart from one raster of the case's layer to the next, #81's second recheck: on a switch at 1184 x 741
//     the px at 1161,0, where the top right arc meets the window's top, went from 80 to 89 as the overlay went up and back
//     about a second later, in nearly half the switches). In the trace: in a frame from the opening's first painted one to
//     2.10 s, more than CASE_PX of the case's pixels are more than TRACE_LEVELS from the trace frame at 2.10 s; there the case
//     leaves out the boxes that change while it plays (the big screen, the access screen, the try lamps), each grown by
//     TRACE_GROW px of the small frame for JPEG's blocks, and the mark;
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
const CASES = opt('cases', 'late,faces,parts,open,switch,awayback').split(',');
const RUNS = +opt('runs', '2');
const AWAY_AFTER = +opt('away-after', '100');    // ms the awayback case stays in the look before it leaves (see the header)
const APPDATA = fs.mkdtempSync(path.join(os.tmpdir(), 'usage-monitor-opening-'));

const LATE_MS = 250;                     // how long the late case holds each answer (inside overseer.js' 600 ms wait)
// how long the faces case holds each key's picture, and the parts case each of the rest of the case's pictures: each comes
// past half the wait's 600 ms (#81's second recheck, F1: held only about 300 ms into it, a wait that stopped waiting for them
// after 300 ms passed), and well before its end
const FACES_MS = 450;
const PARTS_MS = 450;
const LEVELS = 8;                        // a pixel of the case that moves more than this in a channel has changed
const TRACE_LEVELS = 24;                 // the same in a trace frame (JPEG)
const TRACE_GROW = 16;                   // px of a trace frame round each box that changes while the opening plays (JPEG's blocks)
const CASE_PX = 0;                       // the case's pixels that may change while the opening plays
const AT = 2100;                         // ms into the opening: its last frame before the hand-over (2150)
const SLACK = 0.5;                       // px a cover, the big screen or the panel may be off
const MARK = 8;                          // px: the frames' mark in the window's top left corner
const RIM = 1.5;                         // px each side of the arc of the case's rounded corners left out of the screencast's case
const ASKED = /\/static\/(themes\/overseer\/parts\/|themes\/overseer\/noise-grain\.png|fonts\/)/;   // the case's pictures, the grain, the fonts
// Every picture of the case the sheet names on :root (the block build_css.py writes) but the access screen's collar, which no
// rule shows before the overlay: the curtain may show the case only once all of them are in (the screens' grain, --ov-grain, is
// not among them: the curtain keeps every screen dark, so only the overlay waits for it, as for the collar)
const CASE_PICTURES = (() => {
  const sheet = fs.readFileSync(path.join(REPO, 'usage_monitor', 'webui', 'themes', 'overseer.css'), 'utf8');
  const named = [...sheet.matchAll(/--os-[\w-]+: url\("\/static\/(themes\/overseer\/parts\/[\w-]+\.webp)"\);/g)].map((m) => m[1]);
  return named.filter((p) => !p.endsWith('/access.webp'));
})();
// The look's default colour, the variant its theme file marks "default" (the theme's default_variant): Settings' theme card
// opens the look in it, so the switch cases must open in it (#132: Boy)
const DEFAULT_VARIANT = (() => {
  const theme = JSON.parse(fs.readFileSync(path.join(REPO, 'usage_monitor', 'themes', 'overseer.json'), 'utf8'));
  const marked = theme.variants.find((v) => v.default === true);
  if (!marked) throw new Error('overseer.json marks no variant "default"');
  return marked.id;
})();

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
// task that built it), and the frames' mark (see the header): run before the page's scripts. Every resource's timing is kept
// (the buffer made room for), to be read once the run is over; in each frame, how many of the case's pictures (CASE_PICTURES)
// have not come yet (no resource timing: one is written when its answer has come) and the first of them. And as each theme
// script comes, the look on <html>: its load event, caught on the way down, before the page's own handler decides whether
// to start it (the awayback case's premise: overseer.js comes while Nostromo is shown).
const WATCH = ([ms, size, pictures]) => {
  const log = window.__opening = { frames: [], at: null, done: false, scripts: [] };
  try { performance.setResourceTimingBufferSize(5000); } catch (e) { /* the default buffer */ }
  document.addEventListener('load', (e) => {
    const el = e.target;
    if (el && el.tagName === 'SCRIPT' && /\/static\/themes\/[\w-]+\.js$/.test(el.src || '')) {
      log.scripts.push({ src: el.src.replace(/^.*\/static\//, ''), t: Math.round(performance.now() * 10) / 10,
        theme: document.documentElement.getAttribute('data-theme') });
    }
  }, true);
  const mark = document.createElement('div');
  mark.style.cssText = 'position:fixed;left:0;top:0;width:' + size + 'px;height:' + size + 'px;z-index:2147483647;pointer-events:none;background:#f0f';
  document.addEventListener('DOMContentLoaded', () => document.body.appendChild(mark));
  const read = () => {
    const keys = document.getElementById('variants');
    const content = document.querySelector('.nm-content');
    const come = new Set(performance.getEntriesByType('resource').map((e) => e.name.replace(/^.*?\/static\//, '')));
    const missing = pictures.filter((p) => !come.has(p));
    // the bare plate: what #screen's ::before and ::after draw, whether it is drawn and which of its pictures have not come
    const screen = document.getElementById('screen');
    const plate = [];
    let plateDrawn = false;
    let plateHalf = false;
    if (screen) {
      ['::before', '::after'].forEach((p) => String(getComputedStyle(screen, p).backgroundImage).replace(/url\("?([^")]+)/g, (m, u) => {
        if (!plate.includes(u)) plate.push(u);
        return m;
      }));
      const drawn = ['::before', '::after'].map((p) => getComputedStyle(screen, p).visibility !== 'hidden');
      plateDrawn = drawn[0] || drawn[1];
      plateHalf = drawn[0] !== drawn[1];
    }
    const named = new Set(performance.getEntriesByType('resource').map((e) => e.name));
    const plateOut = plate.filter((u) => !named.has(u));
    const on = document.querySelector('#variants button.on');
    return { t: Math.round(performance.now() * 10) / 10, theme: document.documentElement.getAttribute('data-theme'),
      variant: document.documentElement.getAttribute('data-variant'), pressed: on ? on.getAttribute('data-accent') : null,
      boot: document.documentElement.getAttribute('data-fx-boot'),
      content: content ? getComputedStyle(content).visibility : null, keys: keys ? keys.querySelectorAll('button').length : -1,
      chosen: !!on, fonts: document.fonts ? document.fonts.status : null,
      gauges: document.querySelectorAll('.nm-gauge').length, missing: missing.length, first: missing[0] || null,
      plate: plate.length, plateDrawn, plateHalf, plateOut: plateOut.length, plateFirst: plateOut[0] ? plateOut[0].replace(/^.*\/static\//, '') : null };
  };
  new MutationObserver(() => {
    if (log.at || !document.querySelector('.ov-boot')) { return; }
    const now = read();
    const collar = performance.getEntriesByType('resource').filter((e) => /\/parts\/access\.webp/.test(e.name))[0];
    now.collar = collar ? Math.round(collar.responseEnd) : null;
    now.epoch = performance.timeOrigin + performance.now();
    log.at = now;
    mark.style.background = '#0f0';
    performance.mark('opening-up');                          // the overlay's task on the trace's clock
    const end = () => {
      if (performance.now() >= now.t + ms) {
        mark.style.background = '#00f';
        log.done = true;
        log.end = Math.round(performance.now() * 10) / 10;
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
    lenses: [document.getElementById('uplink-dot'), ...ov.querySelectorAll('.ov-b-lamp')].filter(Boolean).map((el) => box(el, 6.5)),
    // and in a trace frame, the boxes that change while it plays, whole: the big screen, the access screen, the try lamps
    moving: [box(app, 0), box(ov.querySelector('.ov-b-log'), 0), box(ov.querySelector('.ov-b-lamps'), 0)],
    // the case's rounded corners (#screen's ::before and ::after): its box and each corner's radius, top left first
    rim: { box: [0, 0, screen.width, screen.height], radii: ['TopLeft', 'TopRight', 'BottomRight', 'BottomLeft'].map((c) =>
      Math.max(...['::before', '::after'].map((p) => parseFloat(getComputedStyle(document.getElementById('screen'), p)['border' + c + 'Radius']) || 0))) }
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
  cut([0, 0, MARK, MARK]);                                 // the frames' mark
  // the rounded corners' anti-aliased rim (see the header): in each corner's square, the px whose middle is within RIM of the arc
  const [bx, by, bw, bh] = geo.rim.box;
  geo.rim.radii.forEach((r, k) => {
    if (!r) return;
    const cx = k === 0 || k === 3 ? bx + r : bx + bw - r, cy = k < 2 ? by + r : by + bh - r;
    const x0 = k === 0 || k === 3 ? bx : cx, y0 = k < 2 ? by : cy;
    for (let j = Math.max(0, Math.floor(y0)); j < Math.min(height, Math.ceil(y0 + r)); j++) {
      for (let i = Math.max(0, Math.floor(x0)); i < Math.min(width, Math.ceil(x0 + r)); i++) {
        if (Math.abs(Math.hypot(i + 0.5 - cx, j + 0.5 - cy) - r) <= RIM) mask[j * width + i] = 0;
      }
    }
  });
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

// The trace's film (#81's recheck): every frame the compositor drew while the opening played, by its mark (read at the small
// frame's px 1,1, inside the mark, more loosely for JPEG), each against the last green one, the frame at 2.10 s, on the case
// less the boxes that change while it plays and the mark (each grown by TRACE_GROW px). Decoded and compared in a page of the
// browser (no JPEG decoder here). { frames, size, worst: { n, at (ms after the first), box (window px) }, first: its index in
// shots, firstMs: ms after the overlay's task (its performance.mark), beforeMark: the mark of the frame drawn before it }
async function traceFilm(judge, events, geo, [width, height]) {
  const shots = events.filter((e) => e.name === 'Screenshot' && e.args && e.args.snapshot).sort((a, b) => a.ts - b.ts)
    .map((e) => ({ ts: e.ts, data: e.args.snapshot }));
  const up = events.filter((e) => e.name === 'opening-up')[0];
  const film = await judge.evaluate(async ({ shots, boxes, width, height, levels, grow }) => {
    const load = async (b64) => {
      const bitmap = await createImageBitmap(await (await fetch('data:image/jpeg;base64,' + b64)).blob());
      const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
      const g = canvas.getContext('2d', { willReadFrequently: true });
      g.drawImage(bitmap, 0, 0);
      return g.getImageData(0, 0, bitmap.width, bitmap.height);
    };
    const markOf = (img) => {
      const i = (img.width + 1) * 4;
      const [r, g, b] = [img.data[i], img.data[i + 1], img.data[i + 2]];
      if (r > 150 && b > 150 && g < 100) return 'pre';
      if (g > 150 && r < 100 && b < 100) return 'on';
      if (b > 150 && r < 100 && g < 100) return 'end';
      return null;
    };
    const films = [];
    for (const s of shots) {
      const img = await load(s.data);
      films.push({ ts: s.ts, img, mark: markOf(img) });
    }
    const on = films.filter((f) => f.mark === 'on');
    if (!on.length) { return { frames: 0, marks: films.map((f) => f.mark) }; }
    const last = on[on.length - 1].img;
    const W = last.width, H = last.height, sx = W / width, sy = H / height;
    const mask = new Uint8Array(W * H).fill(1);
    boxes.forEach(([x, y, w, h]) => {
      for (let j = Math.max(0, Math.floor(y * sy) - grow); j < Math.min(H, Math.ceil((y + h) * sy) + grow); j++) {
        for (let i = Math.max(0, Math.floor(x * sx) - grow); i < Math.min(W, Math.ceil((x + w) * sx) + grow); i++) { mask[j * W + i] = 0; }
      }
    });
    const firstTs = on[0].ts;
    let worst = { n: 0 };
    on.slice(0, -1).forEach((f) => {
      let n = 0, x0 = Infinity, y0 = Infinity, x1 = -1, y1 = -1;
      for (let p = 0; p < W * H; p++) {
        if (!mask[p]) continue;
        const i = p * 4;
        if (Math.abs(f.img.data[i] - last.data[i]) > levels || Math.abs(f.img.data[i + 1] - last.data[i + 1]) > levels ||
            Math.abs(f.img.data[i + 2] - last.data[i + 2]) > levels) {
          n++;
          const x = p % W, y = (p - x) / W;
          x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
        }
      }
      if (n > worst.n) {
        worst = { n, at: (f.ts - firstTs) / 1000, box: [Math.round(x0 / sx), Math.round(y0 / sy), Math.round((x1 + 1) / sx), Math.round((y1 + 1) / sy)] };
      }
    });
    const first = films.indexOf(on[0]);
    return { frames: on.length, size: [W, H], worst, first, firstTs, beforeMark: first > 0 ? films[first - 1].mark : null };
  }, { shots, boxes: [...geo.moving, [0, 0, MARK, MARK]], width, height, levels: TRACE_LEVELS, grow: TRACE_GROW });
  film.firstMs = film.frames && up ? Math.round((film.firstTs - up.ts) / 100) / 10 : null;
  film.firstShot = film.frames ? shots[film.first].data : null;
  return film;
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

async function run(browser, judge, url, kase, variant, [width, height], n, result) {
  const tag = kase + '-' + variant + '-' + width + 'x' + height + '-' + n;
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, reducedMotion: 'no-preference' });
  const switching = kase === 'switch' || kase === 'awayback';
  if (switching) {
    await context.addInitScript(() => { try { sessionStorage.setItem('nm-boot-session', '1'); } catch (e) { /* a fresh session */ } });
  }
  await context.addInitScript(WATCH, [AT, MARK, CASE_PICTURES]);
  const page = await context.newPage();
  page.on('pageerror', e => fail(tag + ': the page raised an error: ' + e.message));
  // the case's pictures and the fonts the page asks for, and whether each has come (or failed)
  const asked = new Map();
  page.on('request', (r) => { if (ASKED.test(r.url())) asked.set(r, false); });
  page.on('requestfinished', (r) => { if (asked.has(r)) asked.set(r, true); });
  page.on('requestfailed', (r) => { if (asked.has(r)) asked.set(r, true); });
  const hold = (ms) => async (route) => { await new Promise((r) => setTimeout(r, ms)); await route.continue(); };
  if (kase === 'late') {
    await page.route('**/api/themes*', hold(LATE_MS));
    await page.route('**/static/fonts/**', hold(LATE_MS));
    await page.route('**/parts/access.webp', hold(LATE_MS));
  }
  if (kase === 'faces') {
    await page.route('**/parts/key-*.webp', hold(FACES_MS));
  }
  if (kase === 'parts') {
    await page.route(/\/themes\/overseer\/parts\/(?!key-|access\.)[\w-]+\.webp$/, hold(PARTS_MS));
  }
  // the awayback case holds overseer.js until the probe has seen Nostromo on <html> again (below), however long that takes
  let letScriptCome = () => {};
  if (kase === 'awayback') {
    const left = new Promise((resolve) => { letScriptCome = resolve; });
    await page.route('**/static/themes/overseer.js', async (route) => { await left; await route.continue().catch(() => {}); });
  }
  const cdp = await context.newCDPSession(page);
  const frames = [];
  cdp.on('Page.screencastFrame', (f) => {
    frames.push({ ts: f.metadata.timestamp * 1000, data: f.data });
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  });
  const row = { case: kase, variant, size: width + 'x' + height, run: n };
  result.rows.push(row);
  const film = async () => {
    await browser.startTracing(page, { screenshots: true, categories: ['blink.user_timing', 'disabled-by-default-devtools.screenshot'] });
    await cdp.send('Page.startScreencast', { format: 'png', everyNthFrame: 1 });
  };
  let tracing = false;
  try {
    if (switching) {
      await page.goto(url + '#settings');
      await page.waitForSelector('[data-theme-id="overseer"]', { timeout: 20000 });
      await page.waitForTimeout(1500);
      await film();
      tracing = true;
      await page.click('[data-theme-id="overseer"]');
    }
    if (kase === 'awayback') {
      // away once the look is on <html> (its script still held back), the script let come once Nostromo is shown, back once it
      // has come; the cards are clicked in the page, as the look's curtain hides them from the pointer
      const choose = (id) => page.evaluate((theme) => document.querySelector('[data-theme-id="' + theme + '"]').click(), id);
      const shown = (id) => page.waitForFunction((theme) => document.documentElement.getAttribute('data-theme') === theme, id, { timeout: 10000 });
      await shown('overseer');
      await page.waitForTimeout(AWAY_AFTER);
      await choose('nostromo');
      await shown('nostromo');
      letScriptCome();
      // the premise, as the page saw it when the script came: Nostromo on <html>, and no opening gone up on the first visit
      const came = () => (window.__opening.scripts.filter((s) => s.src === 'themes/overseer.js')[0] || null);
      try {
        await page.waitForFunction(came, null, { timeout: 10000 });
      } catch (e) {
        fail(tag + ': overseer.js never came (no load event in 10 s): the case\'s premise was not made');
        return;
      }
      const script = await page.evaluate(came);
      const first = await page.evaluate(() => window.__opening.at);
      if (script.theme !== 'nostromo' || first) {
        fail(tag + ': the case\'s premise did not hold: overseer.js came at ' + script.t + ' ms while ' + script.theme + ' was shown, not Nostromo' +
          (first ? ', and the opening went up at ' + first.t + ' ms, before the way back' : ''));
        return;
      }
      await page.waitForTimeout(150);
      await choose('overseer');
    } else if (!switching) {
      await film();
      tracing = true;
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
    const trace = JSON.parse((await browser.stopTracing()).toString('utf8'));
    tracing = false;
    const log = await page.evaluate(() => window.__opening);
    const at = log.at;
    Object.assign(row, { at, geometry: geo });
    console.log([tag.padEnd(28), 'up at ' + at.t + ' ms', 'in ' + at.variant,
      'keys ' + at.keys + (at.chosen ? ' (' + at.pressed + ' pressed)' : ''), 'fonts ' + at.fonts,
      'collar ' + (at.collar === null ? 'not in' : 'in at ' + at.collar + ' ms')].join(' | '));
    // the page is in the run's colour as the opening goes up: the one chosen, or on a switch the look's default (#132)
    if (at.variant !== variant || at.pressed !== variant) {
      fail(tag + ': the overlay went in with the page in ' + at.variant + ' and ' + at.pressed + ' pressed, not ' + variant);
    }
    if (at.keys !== 5 || !at.chosen) fail(tag + ': the overlay went in with ' + at.keys + ' colour keys drawn' + (at.chosen ? '' : ', none pressed'));
    if (at.fonts === 'loading') fail(tag + ': the overlay went in while a font was loading');
    if (at.collar === null || at.collar > at.t) fail(tag + ': the overlay went in before the access screen\'s collar had come');
    // every picture of the case and every font the page asked for before the overlay had come by then (#81's recheck: the keys'
    // faces came in under the opening, after the frames the screencast saw), and none is still on its way
    const timings = await page.evaluate((source) => performance.getEntriesByType('resource').filter((e) => new RegExp(source).test(e.name))
      .map((e) => ({ name: e.name.replace(/^.*\/static\//, ''), start: Math.round(e.startTime * 10) / 10, end: Math.round(e.responseEnd * 10) / 10 })), ASKED.source);
    const after = timings.filter((r) => r.start < at.t && r.end > at.t);
    const open = Array.from(asked).filter(([, done]) => !done).map(([r]) => r.url().replace(/^.*\/static\//, ''));
    row.asked = { before: timings.filter((r) => r.start < at.t).length, after: after.map((r) => r.name + ' ' + r.start + '-' + r.end), open };
    if (after.length) fail(tag + ': ' + after.length + ' of the case\'s pictures and fonts asked for before the overlay came after it: ' + row.asked.after.slice(0, 6).join(', '));
    if (open.length) fail(tag + ': ' + open.length + ' of the case\'s pictures and fonts were still on their way when the run ended: ' + open.slice(0, 6).join(', '));
    // the frames with the look on <html> before the overlay: every frame of a first open, a switch's from the switch on
    const own = log.frames.filter((f) => f.theme === 'overseer');
    const bare = own.filter((f) => !f.boot);
    const early = own.filter((f) => f.boot && f.content === 'visible' &&
      (f.keys !== 5 || !f.chosen || f.fonts === 'loading' || (width > 1000 && f.gauges !== 3) || f.missing));
    const plated = own.filter((f) => f.boot && f.plateDrawn && f.plateOut);
    const halved = own.filter((f) => f.boot && f.plateHalf);
    row.curtain = { frames: own.length, bare: bare.length, shown: own.filter((f) => f.boot && f.content === 'visible').length, early: early.length,
      plate: own.filter((f) => f.boot && f.plateDrawn).length, platedEarly: plated.length, plateHalf: halved.length };
    if (!own.length) fail(tag + ': no frame was read with the look on <html> before the overlay');
    if (bare.length) {
      fail(tag + ': the window showed the look with no curtain before its opening, in ' + bare.length + ' of ' + own.length + ' frames, first at ' +
        bare[0].t + ' ms: ' + JSON.stringify(bare[0]));
    }
    if (early.length) fail(tag + ': the curtain showed the case before it was in, first at ' + early[0].t + ' ms: ' + JSON.stringify(early[0]));
    if (plated.length) {
      fail(tag + ': the curtain drew the bare plate before its pictures were in, in ' + plated.length + ' frames, first at ' + plated[0].t + ' ms: ' +
        plated[0].plateOut + ' of ' + plated[0].plate + ' missing, first ' + plated[0].plateFirst);
    }
    if (halved.length) {
      fail(tag + ': the curtain drew one of the bare plate\'s two layers without the other, in ' + halved.length + ' frames, first at ' + halved[0].t + ' ms');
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
    // the trace's film, from the opening's first painted frame (#81's recheck)
    const traced = await traceFilm(judge, trace.traceEvents || trace, geo, [width, height]);
    row.trace = { frames: traced.frames, size: traced.size, firstMs: traced.firstMs, beforeMark: traced.beforeMark, worst: traced.worst };
    if (traced.frames < 10) {
      fail(tag + ': only ' + traced.frames + ' trace frames were drawn while the opening played');
    } else {
      console.log([' '.repeat(28), 'trace: ' + traced.frames + ' frames from ' + traced.firstMs + ' ms (' + traced.size.join(' x ') + ')',
        traced.worst.n ? 'the case changed: ' + traced.worst.n + ' px at ' + traced.worst.at + ' ms in ' + traced.worst.box.join(',') : 'none changed'].join(' | '));
      if (traced.worst.n > CASE_PX) {
        fail(tag + ': in the trace the case changed while the opening played (' + traced.worst.n + ' px of the small frame, ' + traced.worst.at +
          ' ms after its first frame, in ' + traced.worst.box.join(',') + ')');
      }
    }
    if (SHOTS) {
      fs.mkdirSync(SHOTS, { recursive: true });
      fs.writeFileSync(path.join(SHOTS, tag + '-first.png'), Buffer.from(playing[0].data, 'base64'));
      fs.writeFileSync(path.join(SHOTS, tag + '-2100.png'), Buffer.from(playing[playing.length - 1].data, 'base64'));
      if (most.n) fs.writeFileSync(path.join(SHOTS, tag + '-changed-' + most.ms + '.png'), Buffer.from(most.frame.data, 'base64'));
      if (traced.firstShot) fs.writeFileSync(path.join(SHOTS, tag + '-trace-first.jpg'), Buffer.from(traced.firstShot, 'base64'));
    }
  } finally {
    letScriptCome();                                       // a script still held back goes before its page does
    if (tracing) await browser.stopTracing().catch(() => {});
    await context.close();
  }
}

(async () => {
  const { child, url } = await startServer();
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const result = { variants: VARIANTS, sizes: SIZES.map(s => s.join('x')), cases: CASES, runs: RUNS, rows: [] };
  try {
    const judge = await (await browser.newContext()).newPage();          // decodes the trace's JPEG frames
    for (const kase of CASES.filter((c) => c !== 'switch' && c !== 'awayback')) {
      for (const variant of VARIANTS) {
        await settings(browser, url, { theme_id: 'overseer', theme_variant: variant, reduce_motion: false });
        for (const size of SIZES) {
          for (let n = 1; n <= RUNS; n++) await run(browser, judge, url, kase, variant, size, n, result);
        }
      }
    }
    for (const kase of CASES.filter((c) => c === 'switch' || c === 'awayback')) {
      for (const size of SIZES) {
        for (let n = 1; n <= RUNS; n++) {
          await settings(browser, url, { theme_id: 'nostromo', reduce_motion: false });
          await run(browser, judge, url, kase, DEFAULT_VARIANT, size, n, result);    // the card opens the look in its default (#132)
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
