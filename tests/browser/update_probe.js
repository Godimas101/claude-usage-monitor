// Real-browser check of a running update on Settings (#58): the block's steps, bar, sizes and status line in every look the
// owner checks, with and without reduced motion, and a screenshot of the System card in every state of a run. Since #97 it
// also checks what each update button says (step 5), and since #114 the same run in the update banner (step 6).
//
// Not part of the pytest run (it needs Playwright for node and a Chromium). It starts the dev server itself with its update
// demo (--update-demo: a made-up release 9.9.9 and a made-up run; it never calls the updater, the network or an exit), on a
// throwaway settings folder (USAGE_MONITOR_DEV_INSTANCE=1, USAGE_MONITOR_APPDATA_DIR under --data: never your real settings or
// data), and with --offline (a made-up supporters list, #121). Every request the page makes goes to that server on 127.0.0.1,
// and the server makes none of its own.
//
//   NODE_PATH=<folder with node_modules/playwright> node tests/browser/update_probe.js [options]
//
//   --repo <dir>        the checkout to run (default: this one)
//   --out <dir>         where the screenshots and update_probe.json go (default: a new temp folder)
//   --data <dir>        where the dev servers keep their settings (default: a new temp folder)
//   --looks a,b         nostromo,night_city,edgerun,gates-dark,gates-light, Starbase's four (starbase-federation,
//                       starbase-empire, starbase-republic, starbase-dominion) and overseer by default ("none": no routed
//                       or live run); overseer is Overseer in Boy, its default colour since #132, and overseer-pip its Pip
//                       (#151, as the page probe's since #145). An unknown name is refused before any page opens, with the
//                       names the probe knows (#151)
//   --states a,b        the states to show (default: all of STATES below; "none": none)
//   --langs a,b         the languages shot at a narrow width as well (default fr,es,tr,pseudo; "none" skips them)
//   --narrow <px>       that width (default 640)
//   --skip-live         leave out the live runs of the demo
//   --skip-variants     leave out the pass over every variant (step 4)
//   --variants a,b      only these of step 4's variants (their names in VARIANTS)
//   --skip-said         leave out step 5
//   --said-only         step 5 alone (no routed states, no variants, no narrow pass of steps 1 to 3, no live runs)
//   --skip-banner       leave out step 6
//   --banner-only       step 6 alone, with all of step 4 (its banner half included) unless --skip-variants
//   --port <n>          the dev servers listen on n, n+1, ... n+9 in turn (one at a time; default: any free port)
//   --hold <ms>         steps 2 and 3 take each answer when the page asks and give it <ms> later, as a busy machine does
//                       (default 0): an ask on its way when the probe moves on still gets the last state. It shows #146's
//                       race on demand: with --hold 600 --states stalled,stalled-unknown,stalled,stalled-unknown a probe
//                       that reads a state by its steps and tone alone fails, and this one must pass
//   CHROMIUM_PATH       a Chromium to launch instead of Playwright's own
//
// What it does, per look, without and with reduced motion:
//   1. Live: a dev server of its own runs the demo. Install update; the cells light as the demo moves (never fewer than the
//      ask before), the steps go on to Restart and Install update is busy all the while; once the size is in, the bar is no
//      longer the pending one. Then the server stops, as the monitor does when it closes for the installer, and the block says
//      so ("gone").
//   2. Every state of a run, one after the other: GET /api/update/status is answered by the probe with that state (lost and
//      gone: a running state, then no answer), and the System card is shot once the block shows the state's own record (#146:
//      its steps and tone, its bar's pending mark and value, and a drawing other than the last state's, so two states that look
//      alike are never read one for the other; every step reads a state so). For each it checks the steps; the case (chips and
//      status line in capitals in Nostromo, Night City and Starbase, as written in Gates; the sizes line as written everywhere, owner
//      question 3); that the three steps look different (now, next and done: their colour and opacity); the pending bar and
//      the bar's figure for a screen reader (aria-valuenow exactly when the bar is not pending); the hot bar of a failure or a
//      lost link; that nothing runs in the block under reduced motion, nor in a stalled bar of unknown size with motion on;
//      that a failure or a lost link before the first byte leaves the block as high as "connecting"; and that nothing in it
//      is wider than the card.
//   3. The same states (a few) in French and in the pseudo-locale at a narrow width, where the chips must wrap, not overflow.
//   4. Every variant of every theme (VARIANTS): the next step's contrast, measured from a screenshot as a disabled control's
//      is, stays within NEXT_TOLERANCE of the disabled Install update button beside it; and in Nostromo and Starbase a stalled
//      download and a failed one differ by more than their fill (in a monochrome variant the two tones are one colour; #66
//      asked it of Starbase too).
//   5. Said (#97): every answer the monitor gives each update button (Check for updates now, Install update and Skip this
//      version in Settings; Update now and Skip this version in the banner) is routed and the button clicked; the line under
//      the buttons is read as shown (innerText, which applies text-transform) and as stored (textContent). In English the
//      line is the catalog's natural-case text, shown in capitals in Nostromo, Night City and Edgerun (the line before #97,
//      tests/fixtures/update_lines_english.json's "today") and as stored in Gates (its "gates"); the six buttons, the toggle
//      row's title and the banner's heading in capitals or as stored likewise, the banner's sentence in capitals in Nostromo
//      only, the row's help as written. In French and the pseudo-locale at the narrow width, nothing of the System card or
//      the banner is wider than its card. A screenshot of the card or the banner for each line. The installer's answer is
//      not read off the banner's line (#114: it hides under the run, as on Settings since #58): the banner shows the run's
//      start instead, its line hidden and Update now busy.
//   6. The banner (#114), on Overview: every state of step 2, answered on Settings and Overview alike. The banner's block is
//      judged as step 2 judges Settings' (against the banner), with its line hidden while the run is its own, Update now
//      aria-disabled exactly while a run goes, and the block on a row of its own (below the banner's other parts, the
//      banner's content width); its chips, sizes and status line computed as Settings' (font, size, case, colour, minimum
//      height, opacity). Step 4 measures the next step's contrast in the banner too, against Settings'. At the three window
//      sizes (1200 x 780, 1060 x 640, 720 x 480, framed as WebView2 frames them) nothing is wider than the banner and the chips
//      keep one row; the banner's heights are recorded. In French and the pseudo-locale at the narrow width and at 704 px the
//      chips wrap, never overflow. Live: Update now on the demo; the cells never go back, the steps reach Restart, Update now
//      busy throughout; then the server stops and the banner says the monitor is closing. One state on About. A refused Skip
//      during a run (#114's critic 5): its line shows above the block, the block unchanged. The accessibility tree (CDP, which
//      marks only a live region's root): the block's status line is a polite live region, the slot and the sizes line none
//      of their own; whether a screen reader keeps the sizes quiet inside the banner's status region is Narrator's to show.
// Exit code 1 and "VERDICT: FAIL" when any check fails.
'use strict';
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const args = process.argv.slice(2);
const opt = (name, def) => { const i = args.indexOf('--' + name); return i >= 0 ? args[i + 1] : def; };
const REPO = path.resolve(opt('repo', path.join(__dirname, '..', '..')));
const LOOKS = opt('looks', 'nostromo,night_city,edgerun,gates-dark,gates-light,starbase-federation,starbase-empire,starbase-republic,' +
  'starbase-dominion,overseer').split(',').filter((l) => l && l !== 'none');
const LANGS = opt('langs', 'fr,es,tr,pseudo').split(',').filter((l) => l && l !== 'none');
const NARROW = +opt('narrow', '640');
const SKIP_LIVE = args.includes('--skip-live');
const SAID_ONLY = args.includes('--said-only');
const SKIP_VARIANTS = args.includes('--skip-variants') || SAID_ONLY;
const SKIP_SAID = args.includes('--skip-said');
const BANNER_ONLY = args.includes('--banner-only');
const SKIP_BANNER = args.includes('--skip-banner') || SAID_ONLY;
const PORT = +opt('port', '0');
const HOLD = +opt('hold', '0');
if (!(HOLD >= 0)) { console.error(`update_probe: --hold takes a number of ms, not ${opt('hold')}`); process.exit(2); }

const LOOK = {
  nostromo: { settings: { theme_id: 'nostromo', theme_variant: 'amber' }, caps: true },
  night_city: { settings: { theme_id: 'night_city', theme_variant: 'blackwall' }, caps: true },
  edgerun: { settings: { theme_id: 'night_city', theme_variant: 'edgerun' }, caps: true },
  'gates-dark': { settings: { theme_id: 'gates', theme_variant: 'blue', theme_mode: 'dark' }, caps: false },
  'gates-light': { settings: { theme_id: 'gates', theme_variant: 'blue', theme_mode: 'light' }, caps: false },
  // Starbase (#73): the run's chips and status line in capitals (starbase.css sets them so), a variant each
  ...Object.fromEntries(['federation', 'empire', 'republic', 'dominion'].map((v) => ['starbase-' + v,
    { settings: { theme_id: 'starbase', theme_variant: v }, caps: true }])),
  // #80: one look in five colours; since #151 in Boy, its default since #132, and Pip by its own name (as the page probe's)
  overseer: { settings: { theme_id: 'overseer', theme_variant: 'boy' }, caps: true },
  'overseer-pip': { settings: { theme_id: 'overseer', theme_variant: 'pip' }, caps: true },
};
// #151: an unknown look name (an old short name such as federation, whose look is starbase-federation since #73) is refused
// before any page opens, with the names the probe knows; before, the probe started and stopped with a TypeError at that name
const UNKNOWN_LOOKS = LOOKS.filter((look) => !Object.prototype.hasOwnProperty.call(LOOK, look));
if (UNKNOWN_LOOKS.length) {
  console.error(`update_probe: unknown look ${UNKNOWN_LOOKS.join(', ')}; the looks: ${Object.keys(LOOK).join(', ')}`);
  process.exit(2);
}
// its output and throwaway data folders, made once the looks are known (a refused run leaves no folder behind)
const OUT = path.resolve(opt('out', '') || fs.mkdtempSync(path.join(os.tmpdir(), 'usage-monitor-update-probe-')));
const DATA = path.resolve(opt('data', '') || fs.mkdtempSync(path.join(os.tmpdir(), 'usage-monitor-update-data-')));
fs.mkdirSync(OUT, { recursive: true });
fs.mkdirSync(DATA, { recursive: true });

// The records the probe answers, shaped as GET /api/update/status answers them; all made up. 4.2 of 21.0 MB of 9.9.9.
const RUN = { phase: 'downloading', version: '9.9.9', done: 4404020, total: 22020096, age_s: 3, idle_s: 0, stalled: false,
  reason: null, failed_in: null, http_status: null, limit_mb: 512, timeout_s: 60 };
const IDLE = { ...RUN, phase: 'idle', version: null, done: 0, total: null, age_s: 0 };
const CODES = ['timeout', 'network', 'http', 'redirect', 'too_large', 'cut_short', 'digest', 'rejected', 'helper', 'local', 'error'];
const FAILED_IN = { digest: 'checking', helper: 'starting' };
const STATES = {
  downloading: { record: {}, steps: ['now', 'next', 'next'] },
  unknown: { record: { total: null }, steps: ['now', 'next', 'next'], pending: true },
  connecting: { record: { done: 0, total: null }, steps: ['now', 'next', 'next'], pending: true },
  checking: { record: { phase: 'checking', done: 22020096 }, steps: ['done', 'now', 'next'] },
  starting: { record: { phase: 'starting', done: 22020096 }, steps: ['done', 'done', 'now'] },
  restarting: { record: { phase: 'restarting', done: 22020096 }, steps: ['done', 'done', 'now'] },
  stalled: { record: { done: 7759462, stalled: true, idle_s: 16 }, steps: ['stalled', 'next', 'next'], tone: 'is-warn' },
  // no size and nothing arriving: the pending bar holds still, motion or not
  'stalled-unknown': { record: { done: 4404020, total: null, stalled: true, idle_s: 16 }, steps: ['stalled', 'next', 'next'], tone: 'is-warn',
    pending: true, still: true },
};
for (const code of CODES) {
  const failedIn = FAILED_IN[code] || 'downloading';
  STATES['failed-' + code] = {
    record: { phase: 'failed', reason: code, failed_in: failedIn, done: failedIn === 'downloading' ? 7759462 : 22020096,
      http_status: code === 'http' ? 404 : code === 'redirect' ? 302 : null, version: code === 'rejected' ? null : '9.9.9' },
    steps: failedIn === 'checking' ? ['done', 'failed', 'next'] : failedIn === 'starting' ? ['done', 'done', 'failed'] : ['failed', 'next', 'next'],
    tone: 'is-crit',
  };
}
// a failure before the first byte (offline, an HTTP error, a refused redirect): the record keeps 0 bytes of no known size
STATES['failed-early'] = { record: { phase: 'failed', reason: 'network', failed_in: 'downloading', done: 0, total: null },
  steps: ['failed', 'next', 'next'], tone: 'is-crit', high: 'connecting' };
STATES.lost = { record: {}, then: 'lost', steps: ['failed', 'next', 'next'], tone: 'is-crit' };
STATES['lost-early'] = { record: { done: 0, total: null }, then: 'lost', steps: ['failed', 'next', 'next'], tone: 'is-crit', high: 'connecting' };
STATES.gone = { record: { phase: 'restarting', done: 22020096 }, then: 'lost', steps: ['done', 'done', 'now'] };
const ALL_STATES = Object.keys(STATES);
// Step 4's variants, and how far the next step's contrast may stray from the disabled button's (as a share of it)
const VARIANTS = [
  ...['amber', 'green', 'white', 'red', 'blue', 'purple'].map((v) => ({ name: 'nostromo-' + v, settings: { theme_id: 'nostromo', theme_variant: v } })),
  ...['blackwall', 'relic', 'edgerun', 'mox'].map((v) => ({ name: 'night_city-' + v, settings: { theme_id: 'night_city', theme_variant: v } })),
  ...['dark', 'light'].map((m) => ({ name: 'gates-blue-' + m, settings: { theme_id: 'gates', theme_variant: 'blue', theme_mode: m } })),
  ...['federation', 'empire', 'republic', 'dominion'].map((v) => ({ name: 'starbase-' + v, settings: { theme_id: 'starbase', theme_variant: v } })),
  ...['boy', 'pip', 'rocket', 'hotrod', 'tesla'].map((v) => ({ name: 'overseer-' + v, settings: { theme_id: 'overseer', theme_variant: v } })),
];
const NEXT_TOLERANCE = 0.15;
const SHOWN = opt('states', '') ? opt('states', '').split(',').filter((s) => s && s !== 'none') : ALL_STATES;
const NARROW_STATES = ['downloading', 'stalled', 'failed-redirect', 'failed-local', 'gone'];

const failures = [];
const fail = (msg) => { failures.push(msg); console.log('FAIL', msg); };

let serial = 0;
function startServer(extra) {
  return new Promise((resolve, reject) => {
    const data = path.join(DATA, 'server-' + (++serial));
    fs.mkdirSync(data, { recursive: true });
    const env = Object.assign({}, process.env, { USAGE_MONITOR_DEV_INSTANCE: '1', USAGE_MONITOR_APPDATA_DIR: data, PYTHONUNBUFFERED: '1' });
    delete env.USAGE_MONITOR_OFFER;                      // #115: a shell's dev offer would add Settings' Language row
    const port = PORT ? String(PORT + (serial - 1) % 10) : '0';
    const child = spawn(process.env.PYTHON || 'python', ['-m', 'usage_monitor.ui.devserver', '--port', port, '--scenario', 'normal', '--offline', ...extra],
      { cwd: REPO, env, windowsHide: true });
    let buf = '';
    const timer = setTimeout(() => { child.kill(); reject(new Error('dev server did not print its address: ' + buf)); }, 60000);
    child.stdout.on('data', (d) => {
      buf += d.toString();
      const m = /url=(\S+)/.exec(buf);
      if (m) { clearTimeout(timer); resolve({ child, url: m[1].replace(/#.*$/, '') }); }
    });
    child.stderr.on('data', (d) => { buf += d.toString(); });
    child.on('exit', (code) => { clearTimeout(timer); reject(new Error('dev server exited early (' + code + '): ' + buf)); });
  });
}

function stopServer(server) {
  return new Promise((resolve) => {
    if (server.child.exitCode !== null || server.child.signalCode !== null) { resolve(); return; }   // gone already (killed: signalCode)
    server.child.removeAllListeners('exit');
    server.child.once('exit', () => resolve());
    server.child.kill();
  });
}

async function openSettings(browser, server, look, opts) {
  const context = await browser.newContext({ viewport: { width: opts.width || 1280, height: opts.height || 1000 }, deviceScaleFactor: 1,
    reducedMotion: opts.reduced ? 'reduce' : 'no-preference' });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource|ERR_FAILED|ERR_CONNECTION_REFUSED/.test(m.text())) errors.push(m.text()); });
  if (opts.route) {
    await page.route('**/api/update/status', opts.route);
  }
  await page.goto(server.url + '#settings', { waitUntil: 'load', timeout: 30000 });
  await page.waitForSelector('section[data-card="system"]', { timeout: 30000 });
  const token = await page.evaluate(() => document.querySelector('meta[name=monitor-token]').content);
  const settings = opts.settings || LOOK[look].settings;
  await page.evaluate(async ([s, tok]) => {
    await fetch('/api/settings', { method: 'POST', headers: { 'X-Monitor-Token': tok, 'Content-Type': 'application/json' },
      body: JSON.stringify(s) });
  }, [settings, token]);
  await page.waitForFunction((id) => document.documentElement.getAttribute('data-theme') === id, settings.theme_id, { timeout: 15000 });
  if (settings.theme_id === 'starbase') {                      // a Starbase variant changes only data-variant
    await page.waitForFunction((v) => document.documentElement.getAttribute('data-variant') === v, settings.theme_variant, { timeout: 15000 });
  }
  await page.waitForSelector('[data-action="install-update"]:not([hidden])', { timeout: 30000 });
  if (opts.hash) {                                             // another page than Settings (#114: the banner's)
    await page.evaluate((h) => { location.hash = '#' + h; }, opts.hash);
    await page.waitForSelector('#update-banner-progress', { state: 'attached', timeout: 30000 });
  }
  await page.waitForTimeout(opts.reduced ? 1500 : 4500);       // the next state, the page redrawn, a boot and an entrance finished
  return { context, page, errors };
}

// Where each place shows the run: Settings' System card, and the update banner (#114). frame: what the block must not be wider
// than; line and button: the line under the buttons and the button that starts a run.
const SETTINGS_AT = { box: '#set-update-progress', line: '#set-update-status', button: '[data-action="install-update"]', frame: '.nm-card' };
const BANNER_AT = { box: '#update-banner-progress', line: '.nm-update > .nm-status', button: '.nm-update [data-action="update-now"]',
  frame: '.nm-update' };

// What the block shows, read from the page: Settings' by default, or the place `at` names (SETTINGS_AT, BANNER_AT).
const READ = (at) => {
  at = at || { box: '#set-update-progress', line: '#set-update-status', button: '[data-action="install-update"]', frame: '.nm-card' };
  const box = document.querySelector(at.box);
  const cs = (el, pseudo) => getComputedStyle(el, pseudo || null);
  const chips = [...box.querySelectorAll('.nm-chip')];
  const cells = box.querySelector('.nm-cells');
  const story = box.querySelector('.nm-story');
  const line = box.querySelector('[data-part="line"]');
  const verdict = box.querySelector('.nm-verdict');
  const card = box.closest(at.frame);
  const cardRight = card ? card.getBoundingClientRect().right : Infinity;
  const styleOf = (el) => { if (!el) { return null; } const s = cs(el); return [s.fontFamily, s.fontSize, s.textTransform, s.color, s.minHeight, s.opacity].join(' | '); };
  // the block on a row of its own: below every other shown part of its frame, across the frame's content width (#114)
  const place = (() => {
    if (!card) { return null; }
    const f = card.getBoundingClientRect(), b = box.getBoundingClientRect(), s = cs(card);
    const left = f.left + parseFloat(s.borderLeftWidth) + parseFloat(s.paddingLeft);
    const right = f.right - parseFloat(s.borderRightWidth) - parseFloat(s.paddingRight);
    const others = [...card.children].filter((el) => el !== box && !el.hidden && cs(el).display !== 'none');
    return { below: others.every((el) => b.top >= el.getBoundingClientRect().bottom - 0.5), left: b.left - left, right: right - b.right,
      frameHeight: f.height };
  })();
  const bar = box.querySelector('[role="progressbar"]');
  const running = box.getAnimations ? box.getAnimations({ subtree: true }).filter((a) => a.playState === 'running')
    .map((a) => a.animationName || a.transitionProperty || 'animation') : [];
  const lit = cells ? cells.querySelector('i.on') || cells.querySelector('i.part') : null;
  return {
    hidden: box.hidden, cls: box.className, height: box.getBoundingClientRect().height,
    steps: chips.map((c) => c.getAttribute('data-step')),
    chipText: chips.map((c) => c.innerText.trim()),
    // a look may paint a chip's plate on a pseudo-element (Starbase's Republic, a slanted plate in ::before): its fill counts
    chipLook: chips.map((c) => { const s = cs(c); return { color: s.color, bg: s.backgroundColor, border: s.borderTopColor, opacity: s.opacity, oc: s.getPropertyValue('--oc').trim(),
      plate: [cs(c, '::before').backgroundColor, cs(c, '::after').backgroundColor].join(' ') }; }),
    // what tells a stalled step from a failed one besides the fill: its mark (a pseudo-element's words or its drawn shape: Republic's
    // "!" in ::after, Dominion's bar in ::before), its border, the bar's pattern
    chipMark: chips.map((c) => { const s = cs(c), b = cs(c, '::before'), a = cs(c, '::after');
      const drawn = (p) => (p.content === 'none' || p.content === 'normal' ? 'none' : [p.content, p.width, p.height, p.backgroundColor].join(' '));
      return [drawn(b), drawn(a), s.borderTopStyle].join('|'); }),
    barPattern: lit ? cs(lit).backgroundImage : null,
    story: story ? story.innerText.trim() : null, storyTransform: story ? cs(story).textTransform : null,
    line: line ? line.innerText.trim() : null, lineErr: line ? line.classList.contains('is-err') : null,
    pending: cells ? cells.hasAttribute('data-pending') : null, fxPend: cells ? cells.getAttribute('data-fx-pend') : null,
    hot: cells ? cells.classList.contains('hot') : null,
    valueNow: bar ? bar.getAttribute('aria-valuenow') : null, valueText: bar ? bar.getAttribute('aria-valuetext') : null,
    afterAnimation: cells ? cs(cells, '::after').animationName : null,
    lit: cells ? cells.querySelectorAll('i.on').length : null,
    cellOn: cells && cells.querySelector('i.on') ? cs(cells.querySelector('i.on')).backgroundColor : null,
    statusHidden: document.querySelector(at.line).hidden,
    install: document.querySelector(at.button).getAttribute('aria-disabled'),
    styles: chips.concat([story, line]).map(styleOf), place,
    chipRows: new Set(chips.map((c) => Math.round(c.getBoundingClientRect().top))).size,
    running,
    overflow: !!(verdict && (verdict.scrollWidth > verdict.clientWidth + 1 || chips.some((c) => c.getBoundingClientRect().right > cardRight + 1))) ||
      box.scrollWidth > box.clientWidth + 1,
  };
};

const upper = (text) => text === text.toUpperCase() && /[A-ZÀ-ɏ]/.test(text);

function judge(where, look, state, info, reduced) {
  const want = STATES[state];
  if (info.hidden) { fail(`${where}: the block is hidden`); return; }
  if (JSON.stringify(info.steps) !== JSON.stringify(want.steps)) fail(`${where}: steps ${info.steps} (want ${want.steps})`);
  const tone = info.cls.replace('nm-uprog', '').trim();
  if (tone !== (want.tone || '')) fail(`${where}: tone "${tone}" (want "${want.tone || ''}")`);
  if (LOOK[look].caps) {
    if (!info.chipText.every(upper)) fail(`${where}: chips not in capitals: ${info.chipText}`);
    if (!upper(info.line)) fail(`${where}: status line not in capitals: ${info.line}`);
  } else if (info.chipText.some(upper) || upper(info.line)) {
    fail(`${where}: Gates shows capitals: ${info.chipText} / ${info.line}`);
  }
  if (info.storyTransform !== 'none') fail(`${where}: the sizes line is transformed (${info.storyTransform})`);
  if (!!want.pending !== info.pending) fail(`${where}: pending ${info.pending}`);
  if ((info.valueNow !== null) === info.pending) fail(`${where}: aria-valuenow ${info.valueNow} on a bar that is ${info.pending ? '' : 'not '}pending`);
  const crit = (want.tone || '') === 'is-crit';
  if (info.hot !== crit) fail(`${where}: the bar is ${info.hot ? '' : 'not '}hot`);
  if (reduced && (info.running.length || (info.afterAnimation && info.afterAnimation !== 'none'))) {
    fail(`${where}: moves under reduced motion: ${info.running} ${info.afterAnimation}`);
  }
  if (want.still && (info.running.length || (info.afterAnimation && info.afterAnimation !== 'none'))) {
    fail(`${where}: the bar moves while nothing arrives: ${info.running} ${info.afterAnimation}`);
  }
  if (info.overflow) fail(`${where}: something in the block is wider than its card`);
  if (crit && !info.lineErr) fail(`${where}: a failure's line is not in the error tone`);
  if (!info.statusHidden) fail(`${where}: the line under the buttons shows beside the block`);
}

// The three steps told apart: the computed look (colour with opacity, fill, outline) of a done, a current and a next chip
// all differ (critic 1 on #58). A next step dimmed only by its opacity, as a disabled control is, counts.
function judgeColours(where, info) {
  const by = {};
  info.steps.forEach((s, i) => { by[s] = info.chipLook[i]; });
  const look = (l) => [l.color, l.opacity, l.bg, l.oc, l.plate].join(' / ');
  const pairs = [['now', 'next'], ['now', 'done'], ['next', 'done']];
  for (const [a, b] of pairs) {
    if (!by[a] || !by[b]) { fail(`${where}: no ${a} or ${b} chip to compare`); continue; }
    if (look(by[a]) === look(by[b])) fail(`${where}: ${a} and ${b} chips look the same: ${look(by[a])}`);
  }
}

// The contrast of an element as it is drawn, from a screenshot (as tests' pix tools measure it): the most common colour is
// its background, its text the mean of the 3% of pixels farthest from it; WCAG's ratio of the two.
async function drawnContrast(page, locator) {
  const png = await locator.screenshot();
  return page.evaluate(async (b64) => {
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const bmp = await createImageBitmap(new Blob([bytes], { type: 'image/png' }));
    const canvas = new OffscreenCanvas(bmp.width, bmp.height);
    const g = canvas.getContext('2d');
    g.drawImage(bmp, 0, 0);
    const d = g.getImageData(0, 0, bmp.width, bmp.height).data;
    const counts = new Map();
    const px = [];
    for (let i = 0; i < d.length; i += 4) {
      const key = (d[i] << 16) | (d[i + 1] << 8) | d[i + 2];
      counts.set(key, (counts.get(key) || 0) + 1);
      px.push([d[i], d[i + 1], d[i + 2]]);
    }
    let bgKey = 0, most = -1;
    for (const [key, n] of counts) if (n > most) { most = n; bgKey = key; }
    const bg = [(bgKey >> 16) & 255, (bgKey >> 8) & 255, bgKey & 255];
    const far = (c) => (c[0] - bg[0]) ** 2 + (c[1] - bg[1]) ** 2 + (c[2] - bg[2]) ** 2;
    px.sort((a, b) => far(b) - far(a));
    const n = Math.max(3, Math.floor(px.length * 3 / 100));
    const text = [0, 1, 2].map((j) => px.slice(0, n).reduce((s, c) => s + c[j], 0) / n);
    const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
    const x = lum(bg), y = lum(text);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
  }, png.toString('base64'));
}

// The block's steps, tone and status line, for waiting on a change.
const SHOWS = (sel) => {
  const box = document.querySelector(sel || '#set-update-progress');
  const line = box.querySelector('[data-part="line"]');
  return { hidden: box.hidden, tone: box.className.replace('nm-uprog', '').trim(), line: line ? line.getAttribute('data-sig') : '',
    steps: [...box.querySelectorAll('.nm-chip')].map((c) => c.getAttribute('data-step')) };
};

// The bar's own record (#146): its pending mark and the share a screen reader is told (aria-valuenow), as the page works them
// out from the record it was answered (app.js: updateViewOf, updateBar). lost: no answer came after the record (the lost and
// gone views, never pending). Two states with the same steps and tone differ here: stalled and stalled-unknown.
function barOf(record, lost) {
  const at = record.phase === 'failed' ? record.failed_in : record.phase;
  const full = ['checking', 'starting', 'restarting'].includes(at);           // past the download: the whole file is in
  const pending = !lost && record.phase !== 'failed' && !full && record.total === null;
  const pct = full ? 100 : record.total ? Math.min(100, Math.max(0, record.done / record.total * 100)) : 0;
  return { pending, now: pending ? null : String(Math.floor(pct)) };
}

// The block against a state (#146): w its steps, t its tone, mark its bar's own record (barOf), and where given a drawing other
// than the one it had for the last state (left) and a status line other than the one it had (notLine). With no steps: the
// block as drawn, every part (tone, steps, bar, sizes, status line), to tell one state's drawing from another's.
const SHOWN_AS = ([sel, w, t, mark, left, notLine]) => {
  const box = document.querySelector(sel);
  if (!box) { return w ? false : null; }
  const sig = (part) => { const el = box.querySelector(`[data-part="${part}"]`); return el ? el.getAttribute('data-sig') : null; };
  const bar = box.querySelector('[role="progressbar"]');
  const cells = box.querySelector('.nm-cells');
  const pending = cells ? cells.hasAttribute('data-pending') : null;
  const now = bar ? bar.getAttribute('aria-valuenow') : null;
  const drawn = JSON.stringify([box.hidden, box.className, sig('steps'), now, cells && cells.getAttribute('data-sig'), pending, sig('size'), sig('line')]);
  if (!w) { return drawn; }
  const steps = [...box.querySelectorAll('.nm-chip')].map((c) => c.getAttribute('data-step'));
  return !box.hidden && JSON.stringify(steps) === JSON.stringify(w) && box.className.replace('nm-uprog', '').trim() === t &&
    pending === mark.pending && now === mark.now && (left === null || drawn !== left) && (notLine === null || sig('line') !== notLine);
};

async function showState(page, setAnswer, state, reduced, at) {
  const want = STATES[state];
  const sel = (at || SETTINGS_AT).box;
  const record = { ...RUN, ...want.record };
  // #146: the steps and tone alone can be the last state's (stalled, then stalled-unknown), and the page may not have asked
  // since the answer changed (an ask already on its way when it did). So the block must show the state's own record: its bar's
  // pending mark and value, and, for a state with another record than the last one the probe showed in this place of this
  // page (window.__updateProbeLast, which a reload clears), a drawing other than that state's (failed-timeout and
  // failed-network differ in their status line alone)
  const key = JSON.stringify(want.record);
  const last = await page.evaluate((s) => (window.__updateProbeLast || {})[s] || null, sel);
  const left = last && last.record !== key ? last.drawn : null;
  // until the block shows these steps in this tone and this bar, and (after "no answer") a status line other than the one it had
  const until = async (steps, tone, mark, notLine, what) => {
    try {
      await page.waitForFunction(SHOWN_AS, [sel, steps, tone, mark, left, notLine], { timeout: 12000 });
    } catch (e) {
      throw new Error(`the block did not show ${what} in 12 s (steps ${steps}, tone "${tone}", pending ${mark.pending}, value ${mark.now}` +
        `${left === null ? '' : ', a drawing other than the last state\'s'}): it shows ${await page.evaluate(SHOWN_AS, [sel]).catch(() => '?')}`);
    }
  };
  setAnswer(record);
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));   // the page asks at once
  let before = null;
  if (want.then === 'lost') {
    await until(want.record.phase === 'restarting' ? ['done', 'done', 'now'] : ['now', 'next', 'next'], '', barOf(record, false), null,
      'the run before its link is lost');
    before = (await page.evaluate(SHOWS, sel)).line;
    setAnswer('lost');                                        // three asks with no answer
  }
  await until(want.steps, want.tone || '', barOf(record, want.then === 'lost'), before, state);
  // the theme's re-tone of a new chip (Gates), and with motion the bar's arrival (a bar that stops being pending) played out
  await page.waitForTimeout(reduced ? 350 : 1100);
  const drawn = await page.evaluate(SHOWN_AS, [sel]);
  await page.evaluate(([s, r, d]) => { (window.__updateProbeLast = window.__updateProbeLast || {})[s] = { record: r, drawn: d }; }, [sel, key, drawn]);
}

async function routedLook(browser, server, look, reduced, states, prefix, width) {
  let answer = IDLE;
  // the answer as it stands when the page asks; --hold gives it HOLD ms later, when the page may be gone (a reload after lost)
  const route = (r) => {
    const a = answer;
    const give = () => (a === 'lost' ? r.abort() : r.fulfill({ status: 200, contentType: 'application/json',
      headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify(a) }));
    return HOLD ? new Promise((done) => setTimeout(done, HOLD)).then(give).catch(() => {}) : give();
  };
  const { context, page, errors } = await openSettings(browser, server, look, { reduced, width, route });
  const card = page.locator('section[data-card="system"]');
  const result = {};
  for (const state of states) {
    const where = `${prefix}${look}${reduced ? '-reduced' : ''}/${state}`;
    try {
      await showState(page, (a) => { answer = a; }, state, reduced);
      const info = await page.evaluate(READ);
      result[state] = info;
      judge(where, look, state, info, reduced);
      if (state === 'checking') judgeColours(where, info);
      await card.screenshot({ path: path.join(OUT, `${prefix}${look}${reduced ? '-reduced' : ''}-${state}.png`) });
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (STATES[state].then === 'lost') {
      answer = IDLE;                                          // a fresh page for what follows: lost and gone change what is asked
      await page.reload({ waitUntil: 'load' });
      await page.waitForSelector('[data-action="install-update"]:not([hidden])', { timeout: 30000 });
      await page.waitForTimeout(reduced ? 800 : 2500);
    }
  }
  // a failure or a lost link before the first byte keeps the block as high as it was while connecting (its sizes line stays)
  for (const state of states) {
    const as = STATES[state].high;
    if (as && result[state] && result[as] && Math.abs(result[state].height - result[as].height) > 0.5) {
      fail(`${prefix}${look}${reduced ? '-reduced' : ''}/${state}: the block is ${result[state].height} px high, ${as} ${result[as].height} px`);
    }
  }
  if (errors.length) fail(`${prefix}${look}${reduced ? '-reduced' : ''}: page errors: ${errors.slice(0, 3).join(' | ')}`);
  await context.close();
  return result;
}

async function liveLook(browser, look, reduced) {
  const where = `live/${look}${reduced ? '-reduced' : ''}`;
  const server = await startServer(['--update-demo', 'ok']);
  const out = { samples: [] };
  let context = null;
  try {
    const opened = await openSettings(browser, server, look, { reduced });
    context = opened.context;
    const page = opened.page;
    await page.click('[data-action="install-update"]');
    const t0 = Date.now();
    for (;;) {
      await page.waitForTimeout(400);
      const info = await page.evaluate(READ);
      out.samples.push({ t: Date.now() - t0, steps: info.steps, lit: info.lit, story: info.story, install: info.install, pending: info.pending,
        now: info.valueNow });
      if (JSON.stringify(info.steps) === JSON.stringify(['done', 'done', 'now']) || Date.now() - t0 > 25000) break;
    }
    await page.waitForTimeout(1000);
    const card = page.locator('section[data-card="system"]');
    out.restarting = await page.evaluate(READ);
    await card.screenshot({ path: path.join(OUT, `live-${look}${reduced ? '-reduced' : ''}-restarting.png`) });
    const lits = out.samples.map((s) => s.lit || 0);
    if (!lits.every((n, i) => i === 0 || n >= lits[i - 1])) fail(`${where}: the cells went back: ${lits}`);
    if (!lits.some((n) => n > 0 && n < 32)) fail(`${where}: no sample between empty and full: ${lits}`);
    if (out.restarting.lit !== 32) fail(`${where}: the bar is not full at the restart`);
    if (JSON.stringify(out.restarting.steps) !== JSON.stringify(['done', 'done', 'now'])) fail(`${where}: the restart was not reached: ${out.restarting.steps}`);
    if (out.samples.some((s) => s.steps.length && s.install !== 'true')) fail(`${where}: Install update was not busy during the run`);
    const sized = out.samples.findIndex((s) => s.now !== null);  // the block is drawn once and patched: the size ends the pending bar
    if (sized < 0 || out.samples.slice(sized).some((s) => s.pending)) fail(`${where}: the bar stayed pending after the size came`);
    if (reduced && out.restarting.running.length) fail(`${where}: moves under reduced motion: ${out.restarting.running}`);
    if (LOOK[look].caps ? !out.restarting.chipText.every(upper) : out.restarting.chipText.some(upper)) fail(`${where}: chip case ${out.restarting.chipText}`);
    await stopServer(server);                                 // the monitor closes for the installer
    await page.waitForFunction(() => /tray/i.test((document.querySelector('#set-update-progress [data-part="line"]') || {}).textContent || ''), null, { timeout: 15000 })
      .catch(() => fail(`${where}: the block did not say the monitor is closing`));
    out.gone = await page.evaluate(READ);
    await card.screenshot({ path: path.join(OUT, `live-${look}${reduced ? '-reduced' : ''}-gone.png`) });
    if (opened.errors.length) fail(`${where}: page errors: ${opened.errors.slice(0, 3).join(' | ')}`);
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  } finally {
    if (context) await context.close();
    await stopServer(server);
  }
  return out;
}

// Step 4, one variant: the next step against the disabled Install update button (both shown while the download is checked),
// and in Nostromo the stalled Download step against a failed one by what is not their fill.
async function variantPass(browser, server, variant) {
  let answer = IDLE;
  const route = (r) => r.fulfill({ status: 200, contentType: 'application/json', headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify(answer) });
  const { context, page, errors } = await openSettings(browser, server, null, { reduced: true, route, settings: variant.settings });
  const where = `variants/${variant.name}`;
  const out = {};
  try {
    await showState(page, (a) => { answer = a; }, 'checking', true);
    const install = page.locator('[data-action="install-update"]');
    if ((await install.getAttribute('aria-disabled')) !== 'true') fail(`${where}: Install update is not disabled while the download is checked`);
    out.next = await drawnContrast(page, page.locator('#set-update-progress .nm-chip[data-step="next"]'));
    out.disabled = await drawnContrast(page, install);
    await page.locator('#set-update-progress').screenshot({ path: path.join(OUT, `variant-${variant.name}-checking.png`) });
    if (Math.abs(out.next / out.disabled - 1) > NEXT_TOLERANCE) {
      fail(`${where}: the next step's contrast ${out.next.toFixed(2)} is not the disabled button's ${out.disabled.toFixed(2)} (±${NEXT_TOLERANCE * 100}%)`);
    }
    if (!SKIP_BANNER) {
      // #114: the banner's next step against Settings' (the same answer: the download being checked)
      await page.evaluate(() => { location.hash = '#overview'; });
      await showState(page, (a) => { answer = a; }, 'checking', true, BANNER_AT);
      out.bannerNext = await drawnContrast(page, page.locator('#update-banner-progress .nm-chip[data-step="next"]'));
      await page.locator('.nm-update').screenshot({ path: path.join(OUT, `variant-${variant.name}-banner-checking.png`) });
      if (Math.abs(out.bannerNext / out.next - 1) > NEXT_TOLERANCE) {
        fail(`${where}: the banner's next step's contrast ${out.bannerNext.toFixed(2)} is not Settings' ${out.next.toFixed(2)} (±${NEXT_TOLERANCE * 100}%)`);
      }
      await page.evaluate(() => { location.hash = '#settings'; });
      await page.waitForSelector('[data-action="install-update"]:not([hidden])', { timeout: 30000 });
    }
    if (variant.settings.theme_id === 'nostromo' || variant.settings.theme_id === 'starbase') {
      for (const state of ['stalled', 'failed-timeout']) {
        await showState(page, (a) => { answer = a; }, state, true);
        const info = await page.evaluate(READ);
        out[state] = { mark: info.chipMark[0], bar: info.barPattern, look: info.chipLook[0] };
        await page.locator('#set-update-progress').screenshot({ path: path.join(OUT, `variant-${variant.name}-${state}.png`) });
      }
      if (out.stalled.mark === out['failed-timeout'].mark && out.stalled.bar === out['failed-timeout'].bar) {
        fail(`${where}: a stalled and a failed download differ only by their fill (${out.stalled.mark})`);
      }
    }
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`);
  await context.close();
  return out;
}

// ── Step 5 (#97): what each update button says ─────────────────────────────────────────────────────────────────────────
// Every line, with its English before #97 ("today") and as stored since ("gates"): the b1 record. The release on offer is
// the demo's 9.9.9 (the record's 2.4.0 in the offered line).
const SAID_LINES = JSON.parse(fs.readFileSync(path.join(REPO, 'tests', 'fixtures', 'update_lines_english.json'), 'utf8')).lines;
const SAID_STEP = { check: 'check', install: 'apply', skip: 'skip' };
const SAID_BUTTON = { check: 'check-update', install: 'install-update', skip: 'skip-update' };
const SAID_REPLY = {   // the monitor's answer to each button, as ui/server.py gives it
  'check:found': [200, { ok: true, result: { available: true, version: '9.9.9', checked: true } }],
  'check:up_to_date': [200, { ok: true, result: { available: false, version: null, checked: true } }],
  'check:unreached': [200, { ok: true, result: { available: false, version: null, checked: false } }],
  'install:browser': [200, { ok: true, result: { started: true, mode: 'browser' } }],
  'install:installer': [200, { ok: true, result: { started: true, mode: 'installer' } }],
  'install:not_started': [200, { ok: true, result: { started: false, mode: 'none' } }],
  'skip:skipping': [200, { ok: true }],
  'check:checking': 'hang', 'install:installing': 'hang',
};
function saidReply(said) {
  if (SAID_REPLY[said]) return SAID_REPLY[said];
  const [op, reason] = said.split(':');
  const step = SAID_STEP[op];
  return { error: [500, { error: `update ${step} failed` }], internal: [500, { error: 'internal error' }],
    unavailable: [501, { error: `update ${step} is not available` }], token: [401, { error: 'missing or wrong token' }],
    http: [502, null], lost: 'lost' }[reason];
}
const stored = (line) => line.gates.replace('2.4.0', '9.9.9');
// A drafted language's own line (#104 on): its catalog's text for the line's key with the line's values, or null where its
// catalog has none (the page then shows the English, marked lang="en"). The pseudo-language has no catalog file.
const CATALOGS = {};
function ownLine(lang, line) {
  if (!(lang in CATALOGS)) {
    const file = path.join(REPO, 'usage_monitor', 'webui', 'i18n', `${lang}.json`);
    CATALOGS[lang] = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {};
  }
  const text = CATALOGS[lang][line.key];
  if (typeof text !== 'string') return null;
  return text.replace(/\{(\w+)\}/g, (m, name) => (name in line.values ? String(line.values[name]).replace('2.4.0', '9.9.9') : m));
}
// The line a drafted language shows: its own, with no lang of its own, or the English one marked lang="en"
function judgeOwn(at, lang, line, item) {
  const own = ownLine(lang, line);
  if (own === null) {
    if (item.lang !== 'en') fail(`${at}: an English line on the ${lang} page has no lang="en"`);
    return;
  }
  if (item.stored !== own.trim()) fail(`${at}: says "${item.stored}", its ${lang} catalog "${own}"`);
  if (item.lang !== null) fail(`${at}: a ${lang} line on the ${lang} page carries lang="${item.lang}"`);
}
// the waits last (their requests are never answered), the installer's line in the banner only (in Settings it hides under
// the run's block, #58), and a skip that works in Settings only (in the banner it hides the banner)
const SETTINGS_SAID = SAID_LINES.filter((l) => /^(check|install|skip):/.test(l.said) && l.said !== 'install:installer')
  .sort((a, b) => (saidReply(a.said) === 'hang') - (saidReply(b.said) === 'hang'));
// the installer's line hides under the run in the banner too (#114): saidLook checks the run's start there instead
const BANNER_SAID = SAID_LINES.filter((l) => (/^install:/.test(l.said) && l.said !== 'install:installer') ||
  (/^skip:/.test(l.said) && l.said !== 'skip:skipping'))
  .sort((a, b) => (saidReply(a.said) === 'hang') - (saidReply(b.said) === 'hang'));
const NARROW_SAID = ['check:unreached', 'check:unavailable', 'install:browser', 'install:unavailable', 'skip:unavailable', 'skip:lost'];
const NARROW_BANNER_SAID = ['install:unavailable', 'skip:unavailable'];

// What Settings' System card and the banner show, read from the page: each text as shown and as stored, its lang, and
// whether it runs wider than its card (a button, which does not wrap, by its own scroll width too).
const READ_SAID = () => {
  const item = (el, box) => el ? { shown: el.innerText.trim(), stored: el.textContent.trim(), lang: el.getAttribute('lang'),
    wide: el.scrollWidth > el.clientWidth + 1 || el.getBoundingClientRect().right > box.right + 1 } : null;
  const status = document.getElementById('set-update-status');
  const out = {};
  if (status) {
    const card = status.closest('.nm-card').getBoundingClientRect();
    const row = document.querySelector('input[data-key="check_updates"]').closest('label');
    out.settings = { line: item(status, card), hidden: status.hidden, rowLabel: item(row.querySelector('.t'), card),
      rowHelp: item(row.querySelector('.d'), card),
      buttons: [...document.querySelectorAll('#set-update-actions .nm-btn')].filter((b) => !b.hidden).map((b) => item(b, card)) };
  }
  const banner = document.querySelector('.nm-update');
  if (banner) {
    const box = banner.getBoundingClientRect();
    out.banner = { title: item(banner.querySelector('.nm-update-t > b'), box), sentence: item(banner.querySelector('.nm-update-t > span'), box),
      line: item(banner.querySelector('.nm-status'), box), buttons: [...banner.querySelectorAll('.nm-btn')].map((b) => item(b, box)) };
  }
  return out;
};

const SENTENCE_CAPS = { nostromo: true, night_city: false, edgerun: false, 'gates-dark': false, 'gates-light': false,
  'starbase-federation': false, 'starbase-empire': false, 'starbase-republic': false, 'starbase-dominion': false,   // the banner's sentence as written
  overseer: false, 'overseer-pip': false };

// A text as the look shows it in English: capitals (Nostromo, Night City) or as stored (Gates).
function judgeText(where, item, want, caps) {
  if (!item) { fail(`${where}: not drawn`); return; }
  if (item.stored !== want) fail(`${where}: stored "${item.stored}" (want "${want}")`);
  const shown = caps ? want.toUpperCase() : want;
  if (item.shown !== shown) fail(`${where}: shown "${item.shown}" (want "${shown}")`);
}

function judgeWide(where, info) {
  const items = [];
  if (info.settings) items.push(['line', info.settings.line], ['row title', info.settings.rowLabel], ['row help', info.settings.rowHelp],
    ...info.settings.buttons.map((b, i) => ['button ' + (i + 1), b]));
  if (info.banner) items.push(['banner heading', info.banner.title], ['banner sentence', info.banner.sentence], ['banner line', info.banner.line],
    ...info.banner.buttons.map((b, i) => ['banner button ' + (i + 1), b]));
  for (const [name, item] of items) {
    if (item && item.wide) fail(`${where}: the ${name} is wider than its card ("${item.shown}")`);
  }
}

async function saidLook(browser, server, look, opts) {
  const { width, prefix, lang } = opts;
  const english = !lang;
  const caps = LOOK[look].caps;
  const replies = { check: null, apply: null, skip: null };
  const routes = async (page) => {
    for (const step of Object.keys(replies)) {
      await page.route('**/api/update/' + step, (r) => {
        const reply = replies[step];
        if (reply === 'hang') return undefined;                    // never answered: the button's wait
        if (reply === 'lost') return r.abort();
        if (!reply) return r.continue();
        return r.fulfill({ status: reply[0], contentType: 'application/json', body: JSON.stringify(reply[1]) });
      });
    }
  };
  const result = { settings: {}, banner: {} };
  // Settings
  {
    const { context, page, errors } = await openSettings(browser, server, look, { width });
    await routes(page);
    const card = page.locator('section[data-card="system"]');
    const at = `${prefix}${look}/settings`;
    try {
      const first = await page.evaluate(READ_SAID);
      result.settings.first = first;
      if (english) {
        judgeText(`${at}/offered`, first.settings.line, 'Version 9.9.9 is available.', caps);
        ['Check for updates now', 'Install update', 'Skip this version'].forEach((want, i) => judgeText(`${at}/button ${i + 1}`, first.settings.buttons[i], want, caps));
        judgeText(`${at}/row title`, first.settings.rowLabel, 'Check for updates', caps);
        judgeText(`${at}/row help`, first.settings.rowHelp, 'Look for a newer release once in a while.', false);
      }
      judgeWide(`${at}/first`, first);
      await card.screenshot({ path: path.join(OUT, `${prefix}${look}-settings-offered.png`) });
      for (const line of SETTINGS_SAID.filter((l) => english || NARROW_SAID.includes(l.said))) {
        const [op] = line.said.split(':');
        const before = await page.evaluate(() => document.getElementById('set-update-status').textContent);
        replies[SAID_STEP[op]] = saidReply(line.said);
        await page.click(`[data-action="${SAID_BUTTON[op]}"]`);
        if (line.said === 'check:checking') {
          // a check that waits shows its line when Settings is drawn again (as it is at the next state that changed)
          await page.evaluate(() => { location.hash = '#about'; });
          await page.waitForTimeout(400);
          await page.evaluate(() => { location.hash = '#settings'; });
        }
        try {
          await page.waitForFunction(([want, was]) => {
            const s = document.getElementById('set-update-status');
            return !s.hidden && (want === null ? s.textContent !== was && s.textContent !== '' : s.textContent === want);
          }, [english ? stored(line) : (lang === 'pseudo' ? null : ownLine(lang, line)), before], { timeout: 8000 });
        } catch (e) {
          fail(`${at}/${line.said}: the line did not change (it says "${await page.evaluate(() => document.getElementById('set-update-status').textContent)}")`);
        }
        const info = await page.evaluate(READ_SAID);
        result.settings[line.said] = info.settings;
        if (english) {
          judgeText(`${at}/${line.said}`, info.settings.line, stored(line), caps);
          if (caps && info.settings.line.shown !== line.today) fail(`${at}/${line.said}: shown "${info.settings.line.shown}", before #97 "${line.today}"`);
          if (!caps && info.settings.line.shown !== line.gates) fail(`${at}/${line.said}: shown "${info.settings.line.shown}", Gates before #97 "${line.gates}"`);
          if (info.settings.line.lang !== null) fail(`${at}/${line.said}: an English line on an English page carries lang="${info.settings.line.lang}"`);
        } else if (lang !== 'pseudo') {
          judgeOwn(`${at}/${line.said}`, lang, line, info.settings.line);
        }
        judgeWide(`${at}/${line.said}`, info);
        replies[SAID_STEP[op]] = null;
        await card.screenshot({ path: path.join(OUT, `${prefix}${look}-settings-${line.said.replace(':', '-')}.png`) });
      }
    } catch (e) {
      fail(`${at}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`);
    await context.close();
  }
  // the banner, on the Overview
  {
    const { context, page, errors } = await openSettings(browser, server, look, { width });
    await routes(page);
    const at = `${prefix}${look}/banner`;
    try {
      await page.evaluate(() => { location.hash = '#overview'; });
      await page.waitForSelector('.nm-update', { timeout: 15000 });
      await page.waitForTimeout(800);
      const banner = page.locator('.nm-update');
      const first = await page.evaluate(READ_SAID);
      result.banner.first = first;
      if (english) {
        judgeText(`${at}/heading`, first.banner.title, 'Claude Usage Monitor v9.9.9 is available', caps);
        judgeText(`${at}/sentence`, first.banner.sentence, 'Update now installs it and restarts the monitor.', SENTENCE_CAPS[look]);
        ['Update now', 'Release notes', 'Skip this version'].forEach((want, i) => judgeText(`${at}/button ${i + 1}`, first.banner.buttons[i], want, caps));
      }
      judgeWide(`${at}/first`, first);
      await banner.screenshot({ path: path.join(OUT, `${prefix}${look}-banner.png`) });
      for (const line of BANNER_SAID.filter((l) => english || NARROW_BANNER_SAID.includes(l.said))) {
        const [op] = line.said.split(':');
        const before = await page.evaluate(() => { const l = document.querySelector('.nm-update .nm-status'); return l ? l.textContent : ''; });
        replies[SAID_STEP[op]] = saidReply(line.said);
        await page.click(`.nm-update [data-action="${op === 'install' ? 'update-now' : 'update-skip'}"]`);
        try {
          await page.waitForFunction(([want, was]) => {
            const l = document.querySelector('.nm-update .nm-status');
            return !!l && (want === null ? l.textContent !== was && l.textContent !== '' : l.textContent === want);
          }, [english ? stored(line) : (lang === 'pseudo' ? null : ownLine(lang, line)), before], { timeout: 8000 });
        } catch (e) {
          fail(`${at}/${line.said}: the banner's line did not change`);
        }
        const info = await page.evaluate(READ_SAID);
        result.banner[line.said] = info.banner;
        if (english) {
          judgeText(`${at}/${line.said}`, info.banner.line, stored(line), caps);
          if (caps && info.banner.line.shown !== line.today) fail(`${at}/${line.said}: shown "${info.banner.line.shown}", before #97 "${line.today}"`);
          if (!caps && info.banner.line.shown !== line.gates) fail(`${at}/${line.said}: shown "${info.banner.line.shown}", Gates before #97 "${line.gates}"`);
        } else if (lang !== 'pseudo') {
          judgeOwn(`${at}/${line.said}`, lang, line, info.banner.line);
        }
        judgeWide(`${at}/${line.said}`, info);
        replies[SAID_STEP[op]] = null;
        await banner.screenshot({ path: path.join(OUT, `${prefix}${look}-banner-${line.said.replace(':', '-')}.png`) });
      }
      // the installer's answer (#114): the banner shows the run's start (the demo's record has no run yet: the click's grace),
      // its line hidden under it and Update now busy
      replies.apply = saidReply('install:installer');
      await page.click('.nm-update [data-action="update-now"]');
      try {
        await page.waitForFunction(() => {
          const box = document.getElementById('update-banner-progress');
          return !!box && !box.hidden && [...box.querySelectorAll('.nm-chip')].map((c) => c.getAttribute('data-step')).join() === 'now,next,next';
        }, null, { timeout: 2500 });
        const start = await page.evaluate(READ, BANNER_AT);
        result.banner['install:installer'] = start;
        if (!start.statusHidden) fail(`${at}/install:installer: the banner's line shows beside the run's start`);
        if (start.install !== 'true') fail(`${at}/install:installer: Update now is not busy`);
        if (start.overflow) fail(`${at}/install:installer: something in the banner's block is wider than the banner`);
        await banner.screenshot({ path: path.join(OUT, `${prefix}${look}-banner-install-installer.png`) });
      } catch (e) {
        fail(`${at}/install:installer: the banner did not show the run's start`);
      }
      replies.apply = null;
    } catch (e) {
      fail(`${at}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`);
    await context.close();
  }
  return result;
}

// ── Step 6 (#114): the run in the update banner ───────────────────────────────────────────────────────────────────────
// A run goes while its state is one of these (Update now aria-disabled): the start, a run and the monitor closing (gone).
const BUSY = (state) => !/^failed-/.test(state) && state !== 'lost' && state !== 'lost-early';
// The window sizes the banner is measured at, as WebView2 frames them (the page is 16 x 39 px smaller).
const WINDOWS = [[1200, 780], [1060, 640], [720, 480]];
const SIZED_STATES = ['downloading', 'stalled', 'failed-redirect', 'failed-digest', 'gone'];

// The banner's block judged as Settings' is, and the banner's own rules.
function judgeBanner(where, look, state, info, reduced) {
  judge(where, look, state, info, reduced);
  if (info.hidden) { return; }
  if ((info.install === 'true') !== BUSY(state)) fail(`${where}: Update now is ${info.install === 'true' ? '' : 'not '}busy`);
  if (!info.place || !info.place.below || Math.abs(info.place.left) > 1 || Math.abs(info.place.right) > 1) {
    fail(`${where}: the block is not on a row of its own across the banner: ${JSON.stringify(info.place)}`);
  }
}

// Overview's banner and Settings' System card, each in a context of its own, both answered as one: each state shown on the
// banner, then on Settings (lost and gone end with no answer, so each page is read before the other is shown), and the banner's
// block judged and compared with Settings'.
async function bannerLook(browser, server, look, reduced) {
  let answer = IDLE;
  const route = (r) => (answer === 'lost' ? r.abort() : r.fulfill({ status: 200, contentType: 'application/json',
    headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify(answer) }));
  const settingsPage = await openSettings(browser, server, look, { reduced, route });
  const overview = await openSettings(browser, server, look, { reduced, route, hash: 'overview' });
  const set = (a) => { answer = a; };
  const result = {};
  const tag = `${look}${reduced ? '-reduced' : ''}`;
  for (const state of SHOWN.filter((s) => s !== 'gone').concat(SHOWN.includes('gone') ? ['gone'] : [])) {
    const where = `banner/${tag}/${state}`;
    try {
      await showState(overview.page, set, state, reduced, BANNER_AT);
      const info = await overview.page.evaluate(READ, BANNER_AT);
      judgeBanner(where, look, state, info, reduced);
      if (state === 'checking') judgeColours(where, info);
      await overview.page.locator('.nm-update').screenshot({ path: path.join(OUT, `banner-${tag}-${state}.png`) });
      await showState(settingsPage.page, set, state, reduced, SETTINGS_AT);
      const own = await settingsPage.page.evaluate(READ, SETTINGS_AT);
      result[state] = { banner: info, settings: own };
      info.styles.forEach((s, i) => {
        if (s !== own.styles[i]) fail(`${where}: the block's part ${i + 1} is drawn "${s}" in the banner, "${own.styles[i]}" on Settings`);
      });
      if (JSON.stringify(info.chipText) !== JSON.stringify(own.chipText) || info.line !== own.line || info.story !== own.story) {
        fail(`${where}: the banner's block says ${JSON.stringify([info.chipText, info.story, info.line])}, Settings' ${JSON.stringify([own.chipText, own.story, own.line])}`);
      }
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (STATES[state].then === 'lost') {
      answer = IDLE;                                          // fresh pages for what follows
      for (const p of [overview.page, settingsPage.page]) {
        await p.reload({ waitUntil: 'load' });
      }
      await overview.page.waitForSelector('#update-banner-progress', { state: 'attached', timeout: 30000 });
      await settingsPage.page.waitForSelector('[data-action="install-update"]:not([hidden])', { timeout: 30000 });
      await overview.page.waitForTimeout(reduced ? 800 : 2500);
    }
  }
  for (const [name, opened] of [['overview', overview], ['settings', settingsPage]]) {
    if (opened.errors.length) fail(`banner/${tag}/${name}: page errors: ${opened.errors.slice(0, 3).join(' | ')}`);
    await opened.context.close();
  }
  return result;
}

// The banner at the three window sizes (reduced motion): its height with no run and in each of SIZED_STATES, nothing wider
// than the banner, the chips on one row (English).
async function bannerSizes(browser, server, look) {
  const out = {};
  for (const [w, h] of WINDOWS) {
    let answer = IDLE;
    const route = (r) => (answer === 'lost' ? r.abort() : r.fulfill({ status: 200, contentType: 'application/json',
      headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify(answer) }));
    const opened = await openSettings(browser, server, look, { reduced: true, route, hash: 'overview', width: w - 16, height: h - 39 });
    const size = `${w}x${h}`;
    out[size] = { none: await opened.page.evaluate(() => document.querySelector('.nm-update').getBoundingClientRect().height) };
    for (const state of SIZED_STATES) {
      const where = `banner-sizes/${look}/${size}/${state}`;
      try {
        await showState(opened.page, (a) => { answer = a; }, state, true, BANNER_AT);
        const info = await opened.page.evaluate(READ, BANNER_AT);
        out[size][state] = info.place ? info.place.frameHeight : null;
        if (info.overflow) fail(`${where}: something in the block is wider than the banner`);
        if (info.chipRows !== 1) fail(`${where}: the chips take ${info.chipRows} rows`);
        await opened.page.locator('.nm-update').screenshot({ path: path.join(OUT, `banner-sizes-${look}-${size}-${state}.png`) });
      } catch (e) {
        fail(`${where}: ${String(e).split('\n')[0]}`);
      }
    }
    if (opened.errors.length) fail(`banner-sizes/${look}/${size}: page errors: ${opened.errors.slice(0, 3).join(' | ')}`);
    await opened.context.close();
  }
  return out;
}

// Another language at a narrow width: the chips wrap, nothing is wider than the banner.
async function bannerNarrow(browser, server, look, lang, width) {
  let answer = IDLE;
  const route = (r) => (answer === 'lost' ? r.abort() : r.fulfill({ status: 200, contentType: 'application/json',
    headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify(answer) }));
  const opened = await openSettings(browser, server, look, { reduced: true, route, hash: 'overview', width });
  const out = {};
  for (const state of NARROW_STATES) {
    const where = `banner-${lang}-${width}/${look}/${state}`;
    try {
      await showState(opened.page, (a) => { answer = a; }, state, true, BANNER_AT);
      const info = await opened.page.evaluate(READ, BANNER_AT);
      out[state] = { chipRows: info.chipRows, height: info.place ? info.place.frameHeight : null };
      if (info.overflow) fail(`${where}: something in the block is wider than the banner`);
      await opened.page.locator('.nm-update').screenshot({ path: path.join(OUT, `banner-${lang}-${width}-${look}-${state}.png`) });
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (STATES[state].then === 'lost') {
      answer = IDLE;
      await opened.page.reload({ waitUntil: 'load' });
      await opened.page.waitForSelector('#update-banner-progress', { state: 'attached', timeout: 30000 });
      await opened.page.waitForTimeout(800);
    }
  }
  if (opened.errors.length) fail(`banner-${lang}-${width}/${look}: page errors: ${opened.errors.slice(0, 3).join(' | ')}`);
  await opened.context.close();
  return out;
}

// The demo's run from Overview's Update now, as liveLook runs it from Settings.
async function liveBannerLook(browser, look, reduced) {
  const where = `live-banner/${look}${reduced ? '-reduced' : ''}`;
  const server = await startServer(['--update-demo', 'ok']);
  const out = { samples: [] };
  let context = null;
  try {
    const opened = await openSettings(browser, server, look, { reduced, hash: 'overview' });
    context = opened.context;
    const page = opened.page;
    await page.click('.nm-update [data-action="update-now"]');
    const t0 = Date.now();
    for (;;) {
      await page.waitForTimeout(400);
      const info = await page.evaluate(READ, BANNER_AT);
      out.samples.push({ t: Date.now() - t0, steps: info.steps, lit: info.lit, story: info.story, install: info.install, pending: info.pending,
        now: info.valueNow, lineHidden: info.statusHidden });
      if (JSON.stringify(info.steps) === JSON.stringify(['done', 'done', 'now']) || Date.now() - t0 > 25000) break;
    }
    await page.waitForTimeout(1000);
    const banner = page.locator('.nm-update');
    out.restarting = await page.evaluate(READ, BANNER_AT);
    await banner.screenshot({ path: path.join(OUT, `live-banner-${look}${reduced ? '-reduced' : ''}-restarting.png`) });
    const lits = out.samples.map((s) => s.lit || 0);
    if (!lits.every((n, i) => i === 0 || n >= lits[i - 1])) fail(`${where}: the cells went back: ${lits}`);
    if (!lits.some((n) => n > 0 && n < 32)) fail(`${where}: no sample between empty and full: ${lits}`);
    if (out.restarting.lit !== 32) fail(`${where}: the bar is not full at the restart`);
    if (JSON.stringify(out.restarting.steps) !== JSON.stringify(['done', 'done', 'now'])) fail(`${where}: the restart was not reached: ${out.restarting.steps}`);
    if (out.samples.some((s) => s.steps.length && (s.install !== 'true' || !s.lineHidden))) {
      fail(`${where}: Update now was not busy, or the banner's line showed, during the run`);
    }
    const sized = out.samples.findIndex((s) => s.now !== null);
    if (sized < 0 || out.samples.slice(sized).some((s) => s.pending)) fail(`${where}: the bar stayed pending after the size came`);
    if (reduced && out.restarting.running.length) fail(`${where}: moves under reduced motion: ${out.restarting.running}`);
    if (LOOK[look].caps ? !out.restarting.chipText.every(upper) : out.restarting.chipText.some(upper)) fail(`${where}: chip case ${out.restarting.chipText}`);
    await stopServer(server);                                 // the monitor closes for the installer
    await page.waitForFunction(() => /tray/i.test((document.querySelector('#update-banner-progress [data-part="line"]') || {}).textContent || ''), null, { timeout: 15000 })
      .catch(() => fail(`${where}: the banner did not say the monitor is closing`));
    out.gone = await page.evaluate(READ, BANNER_AT);
    await banner.screenshot({ path: path.join(OUT, `live-banner-${look}${reduced ? '-reduced' : ''}-gone.png`) });
    if (opened.errors.length) fail(`${where}: page errors: ${opened.errors.slice(0, 3).join(' | ')}`);
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  } finally {
    if (context) await context.close();
    await stopServer(server);
  }
  return out;
}

// One look's odd cases: a state on About, a Skip the monitor refuses during a run (its line shows above the block, the block
// unchanged), and the accessibility tree's live settings.
async function bannerOdds(browser, server, look) {
  const out = {};
  let answer = IDLE;
  const route = (r) => r.fulfill({ status: 200, contentType: 'application/json', headers: { 'Cache-Control': 'no-store' },
    body: JSON.stringify(answer) });
  const set = (a) => { answer = a; };
  // About
  {
    const opened = await openSettings(browser, server, look, { reduced: true, route, hash: 'about' });
    const where = `banner-about/${look}`;
    try {
      await showState(opened.page, set, 'downloading', true, BANNER_AT);
      out.about = await opened.page.evaluate(READ, BANNER_AT);
      judgeBanner(where, look, 'downloading', out.about, true);
      await opened.page.locator('.nm-update').screenshot({ path: path.join(OUT, `banner-about-${look}-downloading.png`) });
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (opened.errors.length) fail(`${where}: page errors: ${opened.errors.slice(0, 3).join(' | ')}`);
    await opened.context.close();
  }
  // a refused Skip during a run, and the accessibility tree
  answer = IDLE;
  const opened = await openSettings(browser, server, look, { reduced: true, route, hash: 'overview' });
  const page = opened.page;
  const where = `banner-skip/${look}`;
  try {
    await showState(page, set, 'downloading', true, BANNER_AT);
    // the accessibility tree: Chromium marks only a live region's root (live, atomic, relevant); the block's status line must
    // be a polite one, and neither the slot nor the sizes a root of their own (a role=status, or an aria-live polite or
    // assertive, there fails). The tree reads the same with or without the slot's aria-live="off", which test_webui.py's
    // test_the_banner_holds_an_empty_hidden_slot_after_its_line holds in the markup. Whether a screen reader keeps the sizes
    // quiet inside the banner's own status region is Narrator's to show (#114's QA).
    const client = await page.context().newCDPSession(page);
    const tree = (await client.send('Accessibility.getFullAXTree')).nodes;
    const doc = await client.send('DOM.getDocument', { depth: 0 });
    const liveOf = async (selector) => {
      const { nodeId } = await client.send('DOM.querySelector', { nodeId: doc.root.nodeId, selector });
      if (!nodeId) { return 'no element'; }
      const backend = (await client.send('DOM.describeNode', { nodeId })).node.backendNodeId;
      const node = tree.filter((n) => n.backendDOMNodeId === backend)[0];
      if (!node) { return 'not in the tree'; }
      const p = (node.properties || []).filter((x) => x.name === 'live')[0];
      return p ? p.value.value : 'none';
    };
    out.liveRegions = { banner: await liveOf('.nm-update'), slot: await liveOf('#update-banner-progress'),
      sizes: await liveOf('#update-banner-progress .nm-story'), line: await liveOf('#update-banner-progress [data-part="line"]') };
    if (out.liveRegions.line !== 'polite') fail(`${where}: the block's status line is not a polite live region (${out.liveRegions.line})`);
    for (const name of ['slot', 'sizes']) {
      if (out.liveRegions[name] === 'polite' || out.liveRegions[name] === 'assertive') fail(`${where}: the ${name} is a live region of its own (${out.liveRegions[name]})`);
    }
    await page.route('**/api/update/skip', (r) => r.fulfill({ status: 500, contentType: 'application/json',
      body: JSON.stringify({ error: 'update skip failed' }) }));
    await page.click('.nm-update [data-action="update-skip"]');
    await page.waitForFunction(() => {
      const l = document.querySelector('.nm-update > .nm-status');
      return !!l && !l.hidden && l.textContent !== '';
    }, null, { timeout: 8000 });
    await page.waitForTimeout(600);
    const after = await page.evaluate(() => {
      const l = document.querySelector('.nm-update > .nm-status').getBoundingClientRect();
      const b = document.getElementById('update-banner-progress');
      return { lineBottom: l.bottom, blockTop: b.getBoundingClientRect().top, hidden: b.hidden,
        steps: [...b.querySelectorAll('.nm-chip')].map((c) => c.getAttribute('data-step')),
        busy: document.querySelector('.nm-update [data-action="update-now"]').getAttribute('aria-disabled') };
    });
    out.refusedSkip = after;
    if (after.hidden || after.steps.join() !== 'now,next,next' || after.busy !== 'true') fail(`${where}: the run changed under a refused Skip: ${JSON.stringify(after)}`);
    if (after.lineBottom > after.blockTop + 0.5) fail(`${where}: the refused Skip's line is not above the block`);
    await page.locator('.nm-update').screenshot({ path: path.join(OUT, `banner-skip-refused-${look}.png`) });
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (opened.errors.length) fail(`${where}: page errors: ${opened.errors.slice(0, 3).join(' | ')}`);
  await opened.context.close();
  return out;
}

(async () => {
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const result = { out: OUT, routed: {}, narrow: {}, live: {}, variants: {}, said: {}, banner: {}, bannerSizes: {}, bannerNarrow: {},
    liveBanner: {}, bannerOdds: {}, hold: HOLD };
  const ordered = SHOWN.filter((s) => s !== 'gone').concat(SHOWN.includes('gone') ? ['gone'] : []);
  try {
    const server = await startServer(['--update-demo', 'ok']);
    try {
      for (const look of SAID_ONLY || BANNER_ONLY ? [] : LOOKS) {
        for (const reduced of [false, true]) {
          result.routed[look + (reduced ? '-reduced' : '')] = await routedLook(browser, server, look, reduced, ordered, '', 1280);
          console.log('routed', look, reduced ? 'reduced' : '', 'done');
        }
      }
      for (const look of SKIP_BANNER ? [] : LOOKS) {
        for (const reduced of [false, true]) {
          result.banner[look + (reduced ? '-reduced' : '')] = await bannerLook(browser, server, look, reduced);
          console.log('banner', look, reduced ? 'reduced' : '', 'done');
        }
        result.bannerSizes[look] = await bannerSizes(browser, server, look);
        result.bannerOdds[look] = await bannerOdds(browser, server, look);
        console.log('banner sizes and odds', look, 'done');
      }
      for (const look of SKIP_SAID || BANNER_ONLY ? [] : LOOKS) {
        result.said[look] = await saidLook(browser, server, look, { width: 1280, prefix: 'said-' });
        console.log('said', look, 'done');
      }
      if (!SKIP_VARIANTS) {
        for (const variant of VARIANTS.filter((v) => !opt('variants', '') || opt('variants', '').split(',').includes(v.name))) {
          result.variants[variant.name] = await variantPass(browser, server, variant);
          const v = result.variants[variant.name];
          console.log('variant', variant.name, v.next ? `next ${v.next.toFixed(2)} disabled ${v.disabled.toFixed(2)}` : '', 'done');
        }
      }
    } finally {
      await stopServer(server);
    }
    for (const lang of LANGS) {
      const local = await startServer(['--update-demo', 'ok', '--lang', lang]);
      try {
        for (const look of LOOKS) {
          if (!SAID_ONLY && !BANNER_ONLY) {
            result.narrow[lang + '/' + look] = await routedLook(browser, local, look, false, NARROW_STATES, lang + '-narrow-', NARROW);
            console.log('narrow', lang, look, 'done');
          }
          if (!SKIP_BANNER) {
            for (const width of [NARROW, 704]) {
              result.bannerNarrow[lang + '/' + look + '/' + width] = await bannerNarrow(browser, local, look, lang, width);
            }
            console.log('banner narrow', lang, look, 'done');
          }
          if (!SKIP_SAID && !BANNER_ONLY) {
            result.said[lang + '/' + look] = await saidLook(browser, local, look, { width: NARROW, prefix: 'said-' + lang + '-narrow-', lang });
            console.log('said narrow', lang, look, 'done');
          }
        }
      } finally {
        await stopServer(local);
      }
    }
    if (!SKIP_LIVE && !SAID_ONLY) {
      for (const look of LOOKS) {
        for (const reduced of [false, true]) {
          if (!BANNER_ONLY) {
            result.live[look + (reduced ? '-reduced' : '')] = await liveLook(browser, look, reduced);
            console.log('live', look, reduced ? 'reduced' : '', 'done');
          }
          if (!SKIP_BANNER) {
            result.liveBanner[look + (reduced ? '-reduced' : '')] = await liveBannerLook(browser, look, reduced);
            console.log('live banner', look, reduced ? 'reduced' : '', 'done');
          }
        }
      }
    }
  } finally {
    await browser.close();
  }
  result.failures = failures;
  fs.writeFileSync(path.join(OUT, 'update_probe.json'), JSON.stringify(result, null, 1));
  console.log('screens and update_probe.json in ' + OUT);
  console.log(failures.length ? 'VERDICT: FAIL (' + failures.length + ')' : 'VERDICT: PASS');
  if (failures.length) process.exitCode = 1;
})().catch((e) => { console.error(e); process.exit(1); });
