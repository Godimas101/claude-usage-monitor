// Real-browser check of reduce motion under the pointer (#120): with the reduce_motion setting or the system's preference on,
// nothing the pointer is on moves or resizes when it is hovered or pressed, while its look still follows the pointer; with
// motion, the moves are the ones the looks always had.
//
// Not part of the pytest run (it needs Playwright for node and a Chromium). It starts the dev server itself, on a throwaway
// settings folder (USAGE_MONITOR_DEV_INSTANCE=1, USAGE_MONITOR_APPDATA_DIR in the temp folder, removed at the end: never your
// real settings or data) and with --offline (a made-up supporters list, so it never leaves 127.0.0.1, #121), and drives the
// real dashboard.
//
//   NODE_PATH=<folder with node_modules/playwright> node tests/browser/still_probe.js [options]
//
//   --repo <dir>        the checkout to run (default: this one)
//   --port <n>          the dev server's port (default 0: a free one)
//   --looks a,b         theme/variant[/mode]; default nostromo/amber,night_city/blackwall,night_city/edgerun,gates/blue/dark,
//                       gates/blue/light, Starbase's four (#69): starbase/federation, empire, republic and dominion, and
//                       Overseer's Pip (#81): overseer/pip
//   --modes a,b         motion,setting,system by default: motion on; the reduce_motion setting on; the system's preference on
//                       (prefers-reduced-motion emulated, the setting off)
//   --shots <dir>       a picture of the hovered card per look and mode, taken before anything is pressed
//   --out <file.json>   every reading as JSON
//   CHROMIUM_PATH       a Chromium to launch instead of Playwright's own
//
// Per look and mode it reads eight things: a card (Overview), a menu link, Refresh, an accent swatch of the sidebar, a stat tile
// (Cost), a button (History), a switch and an accent tile (Settings). Each at rest, hovered (the pointer at its centre for 800 ms)
// and pressed (the button held 400 ms, then released on the brand, so nothing is clicked): its transform, translate, scale and
// rotate, its box, the switch's knob, its look (shadow, border, background, colour, filter, text shadow, and the accent tile's
// swatch), its transition-duration and data-fx-hot. After each press the selection the press dragged is cleared, and the page,
// the look and the settings must be what they were.
//
// Exit code 1 and "VERDICT: FAIL" when:
//   - under the setting or the system's preference, anything moves or resizes on hover or press, a transition is not 0s, the
//     card's shadow (gates) or brightness (nostromo) does not follow the pointer, or a gates accent swatch or accent tile has
//     no colour of its own on hover and another on press;
//   - with motion, a move is not the one it always was (in gates the card's lift and press, the stat tile's lift, the menu
//     link's nudge and press, the swatch's growth and press, the presses of Refresh, a button and an accent tile, the switch's
//     knob growing to 14 px; in nostromo the menu link's nudge), or a gates swatch or accent tile changes colour;
//   - in any mode, a hover target of motion.js (HOVER_TARGETS: the switch is not one) is hovered and has no data-fx-hot;
//   - a press clicked something (the page, the look or a setting changed), or the page raised an error.
'use strict';
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const args = process.argv.slice(2);
const opt = (name, def) => { const i = args.indexOf('--' + name); return i >= 0 ? args[i + 1] : def; };
const REPO = path.resolve(opt('repo', path.join(__dirname, '..', '..')));
const PORT = +opt('port', '0');
const OUT = opt('out', '');
const SHOTS = opt('shots', '');
const LOOKS = opt('looks', 'nostromo/amber,night_city/blackwall,night_city/edgerun,gates/blue/dark,gates/blue/light,' +
  'starbase/federation,starbase/empire,starbase/republic,starbase/dominion,overseer/pip').split(',');
const MODES = opt('modes', 'motion,setting,system').split(',');
const APPDATA = fs.mkdtempSync(path.join(os.tmpdir(), 'usage-monitor-still-'));

// motion.js's own list of what it marks data-fx-hot: the mark is judged only on these
const HOVER_TARGETS = /var HOVER_TARGETS = "([^"]+)";/.exec(fs.readFileSync(path.join(REPO, 'usage_monitor', 'webui', 'motion.js'), 'utf8'))[1];

// [kind, page, selector]
const TARGETS = [
  ['card', 'overview', '#main .nm-card'],
  ['menu link', 'overview', '#menu a:not(.on)'],
  ['refresh', 'overview', '.nm-refresh'],
  ['swatch', 'overview', '.nm-sw button:not(.on)'],
  ['stat tile', 'cost', '#main .nm-stat'],
  ['button', 'history', '#main .nm-btn'],
  ['switch', 'settings', '#main .nm-toggle'],
  ['accent tile', 'settings', '#main .nm-variants .nm-btn:not([aria-pressed="true"])'],
];

// With motion: the moves each look always had (the computed transform, hovered and pressed), and the gates switch's knob.
const MOVES = {
  gates: {
    card: { hover: 'matrix(1, 0, 0, 1, 0, -2)', press: 'matrix(0.992, 0, 0, 0.992, 0, -1)' },
    'stat tile': { hover: 'matrix(1, 0, 0, 1, 0, -1)' },
    'menu link': { hover: 'matrix(1, 0, 0, 1, 2, 0)', press: 'matrix(0.985, 0, 0, 0.985, 0, 0)' },
    swatch: { hover: 'matrix(1.12, 0, 0, 1.12, 0, 0)', press: 'matrix(0.94, 0, 0, 0.94, 0, 0)' },
    refresh: { hover: 'none', press: 'matrix(0.97, 0, 0, 0.97, 0, 0)' },
    button: { press: 'matrix(0.97, 0, 0, 0.97, 0, 0)' },
    'accent tile': { hover: 'none', press: 'matrix(0.97, 0, 0, 0.97, 0, 0)' },
  },
  nostromo: {
    'menu link': { hover: 'matrix(1, 0, 0, 1, 1, 0)', press: 'matrix(1, 0, 0, 1, 1, 0)' },
  },
};

function parseLook(spec) {
  const [theme_id, theme_variant, theme_mode] = spec.split('/');
  const settings = { theme_id, theme_variant };
  if (theme_mode) settings.theme_mode = theme_mode;
  return settings;
}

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

// One reading of the element: what moves it, its box, its look, its transition and its hover mark.
const READ = ([sel, targets]) => {
  const el = document.querySelector(sel);
  if (!el) return null;
  const round = v => Math.round(v * 100) / 100;
  const cs = getComputedStyle(el);
  const r = el.getBoundingClientRect();
  const before = getComputedStyle(el, '::before');
  const o = {
    transform: cs.transform, translate: cs.translate, scale: cs.scale, rotate: cs.rotate,
    rect: [r.x, r.y, r.width, r.height].map(round),
    look: { shadow: cs.boxShadow, border: cs.borderTopColor, bg: cs.backgroundColor, color: cs.color, filter: cs.filter,
      textShadow: cs.textShadow, swatch: before.backgroundColor },
    td: cs.transitionDuration, hot: el.hasAttribute('data-fx-hot'), target: el.matches(targets),
  };
  const box = el.querySelector('.box');
  if (box) {
    const k = getComputedStyle(box, '::after');
    o.knob = { top: k.top, left: k.left, width: k.width, height: k.height, transform: k.transform };
  }
  return o;
};

// What a press must leave as it was: the page, the look and the settings.
const STATE = async (token) => {
  const res = await fetch('/api/state', { headers: { 'X-Monitor-Token': token }, cache: 'no-store' });
  const body = res.ok ? await res.json() : null;
  return { hash: location.hash, variant: document.documentElement.getAttribute('data-variant'),
    settings: JSON.stringify(body && body.settings) };
};

const failures = [];
const fail = (msg) => { failures.push(msg); console.log('FAIL', msg); };
const moved = (a, b) => a.transform !== b.transform || a.translate !== b.translate || a.scale !== b.scale || a.rotate !== b.rotate ||
  a.rect.join() !== b.rect.join() || JSON.stringify(a.knob) !== JSON.stringify(b.knob);
const still = (td) => td.split(',').every(t => parseFloat(t) === 0);

function judge(look, mode, kind, rest, hover, press) {
  const theme = look.split('/')[0];
  const label = look + ' ' + mode + ' ' + kind;
  const reduced = mode !== 'motion';
  if (hover.target && !hover.hot) fail(label + ': hovered, but motion.js did not mark it data-fx-hot');
  if (reduced) {
    if (moved(rest, hover)) fail(label + ': moved or resized on hover (' + JSON.stringify([rest.transform, rest.rect, rest.knob]) + ' -> ' + JSON.stringify([hover.transform, hover.rect, hover.knob]) + ')');
    if (moved(rest, press)) fail(label + ': moved or resized on press (' + JSON.stringify([rest.transform, rest.rect, rest.knob]) + ' -> ' + JSON.stringify([press.transform, press.rect, press.knob]) + ')');
    if (!still(hover.td) || !still(press.td)) fail(label + ': a transition is not 0s (' + hover.td + ' / ' + press.td + ')');
    if (theme === 'gates' && kind === 'card' && hover.look.shadow === rest.look.shadow) fail(label + ': the card\'s shadow did not follow the pointer');
    if (theme === 'nostromo' && kind === 'card' && hover.look.filter === rest.look.filter) fail(label + ': the card did not brighten under the pointer');
    if (theme === 'gates' && (kind === 'swatch' || kind === 'accent tile')) {
      const key = kind === 'swatch' ? 'bg' : 'swatch';
      if (hover.look[key] === rest.look[key]) fail(label + ': no colour of its own on hover (' + rest.look[key] + ')');
      if (press.look[key] === rest.look[key] || press.look[key] === hover.look[key]) fail(label + ': no colour of its own on press (' + press.look[key] + ')');
    }
    return;
  }
  const want = (MOVES[theme] || {})[kind] || {};
  if (want.hover && hover.transform !== want.hover) fail(label + ': hovered, the transform is ' + hover.transform + ', not ' + want.hover);
  if (want.press && press.transform !== want.press) fail(label + ': pressed, the transform is ' + press.transform + ', not ' + want.press);
  if (theme === 'gates' && kind === 'switch' && !(hover.knob && hover.knob.width === '14px' && hover.knob.height === '14px')) {
    fail(label + ': the knob did not grow to 14 px on hover (' + JSON.stringify(hover.knob) + ')');
  }
  if (theme === 'gates' && (kind === 'swatch' || kind === 'accent tile')) {
    const key = kind === 'swatch' ? 'bg' : 'swatch';
    if (hover.look[key] !== rest.look[key] || press.look[key] !== rest.look[key]) {
      fail(label + ': changed colour with motion (' + [rest.look[key], hover.look[key], press.look[key]].join(' / ') + ')');
    }
  }
}

async function gotoPage(page, name) {
  await page.evaluate((h) => { location.hash = h; }, '#' + name);
  await page.waitForFunction(() => {
    const main = document.getElementById('main');
    return main && !main.classList.contains('fx-run') && main.querySelector('.nm-card');
  }, null, { timeout: 30000 });
  await page.waitForTimeout(1500);
}

async function run(browser, url, look, mode, result) {
  const settings = Object.assign({ reduce_motion: mode === 'setting' }, parseLook(look));
  const context = await browser.newContext({ viewport: { width: 1184, height: 741 }, deviceScaleFactor: 1,
    reducedMotion: mode === 'system' ? 'reduce' : 'no-preference' });
  // the boots play once per session: mark them played, so that the page is there at once
  await context.addInitScript(() => { try { ['nm-boot-session', 'nc-boot-session', 'g-boot-session', 'sb-boot-session', 'ov-boot-session'].forEach(k => sessionStorage.setItem(k, '1')); } catch (e) {} });
  const page = await context.newPage();
  page.on('pageerror', e => fail(look + ' ' + mode + ': the page raised an error: ' + e.message));
  try {
    await page.goto(url + '#overview');
    await page.waitForSelector('meta[name=monitor-token]', { state: 'attached' });
    const token = await page.evaluate(() => document.querySelector('meta[name=monitor-token]').content);
    await page.evaluate(async ([s, t]) => {
      await fetch('/api/settings', { method: 'POST', headers: { 'X-Monitor-Token': t, 'Content-Type': 'application/json' }, body: JSON.stringify(s) });
    }, [settings, token]);
    await page.reload();
    await page.waitForFunction(([id, rm]) => document.documentElement.getAttribute('data-theme') === id &&
      document.documentElement.getAttribute('data-reduce-motion') === rm, [settings.theme_id, mode === 'setting' ? '1' : '0'], { timeout: 20000 });
    if (settings.theme_id === 'gates') {
      await page.waitForFunction(() => document.documentElement.hasAttribute('data-g-swatches'), null, { timeout: 15000 });
    }
    await page.waitForTimeout(2500);
    const system = await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches);
    if (system !== (mode === 'system')) fail(look + ' ' + mode + ': the system preference is ' + (system ? 'on' : 'off'));
    let current = '';
    for (const [kind, name, sel] of TARGETS) {
      if (name !== current) { await gotoPage(page, name); current = name; }
      const el = await page.$(sel);
      if (!el) { fail(look + ' ' + mode + ' ' + kind + ': not found (' + sel + ')'); continue; }
      await el.scrollIntoViewIfNeeded();
      const brand = await (await page.$('.nm-brand')).boundingBox();
      const away = { x: brand.x + 4, y: brand.y + brand.height / 2 };
      await page.mouse.move(away.x, away.y, { steps: 2 });
      await page.waitForTimeout(800);
      const rest = await page.evaluate(READ, [sel, HOVER_TARGETS]);
      const before = await page.evaluate(STATE, token);
      const box = await (await page.$(sel)).boundingBox();             // afresh: a data refresh may have redrawn the page
      const at = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
      await page.mouse.move(at.x, at.y, { steps: 3 });
      await page.waitForTimeout(800);
      const hover = await page.evaluate(READ, [sel, HOVER_TARGETS]);
      if (SHOTS && kind === 'card') {
        fs.mkdirSync(SHOTS, { recursive: true });
        await page.screenshot({ path: path.join(SHOTS, look.replace(/\//g, '-') + '-' + mode + '-card-hover.png'),
          clip: { x: Math.max(0, box.x - 20), y: Math.max(0, box.y - 20), width: Math.min(box.width + 40, 1184), height: Math.min(box.height + 40, 700) } });
      }
      await page.mouse.down();
      await page.waitForTimeout(400);
      const press = await page.evaluate(READ, [sel, HOVER_TARGETS]);
      await page.mouse.move(away.x, away.y, { steps: 2 });
      await page.mouse.up();
      await page.waitForTimeout(300);
      await page.evaluate(() => { const s = window.getSelection(); if (s) s.removeAllRanges(); });
      const after = await page.evaluate(STATE, token);
      for (const key of ['hash', 'variant', 'settings']) {
        if (before[key] !== after[key]) fail(look + ' ' + mode + ' ' + kind + ': the press changed the ' + key + ' (' + before[key] + ' -> ' + after[key] + ')');
      }
      result.rows.push({ look, mode, kind, rest, hover, press });
      const s = (o) => o.transform + (o.knob ? ' knob ' + o.knob.width + '@' + o.knob.left + ',' + o.knob.top : '');
      console.log([look.padEnd(20), mode.padEnd(7), kind.padEnd(11), 'hot=' + hover.hot, 'REST ' + s(rest), 'HOVER ' + s(hover),
        'PRESS ' + s(press), 'td ' + hover.td].join(' | '));
      judge(look, mode, kind, rest, hover, press);
    }
  } finally {
    await context.close();
  }
}

(async () => {
  const { child, url } = await startServer();
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const result = { looks: LOOKS, modes: MODES, rows: [] };
  try {
    for (const look of LOOKS) {
      for (const mode of MODES) await run(browser, url, look, mode, result);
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
