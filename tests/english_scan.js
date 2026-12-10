"use strict";
/* The dashboard half of the "no English left" scan (#89; tests/english_left.py, tests/test_english_left.py).
 *
 * Runs the real page under node with no browser: index.html as the dev server serves it, then its scripts (formats.js,
 * the catalog, charts.js, app.js) from the same server, on the small DOM in tests/mini_dom.js. app.js starts as it does
 * in the app (init: the first render and the first state), and each pass then works the page the way a person would: it
 * opens every page from the menu, presses the segment buttons (the windows, the metrics, the folder mode), and in some
 * passes every action button, every Settings control and the update banner's buttons. After each step it keeps the
 * page's title and body, once each. A pass is one fresh load of the page; it can rewrite what the server answers, to
 * show the page as an installed monitor (not a dev instance), with an update offered, with the reports still loading or
 * failing, or with every change refused:
 *
 *   installed       every page, with every segment, as an installed monitor shows them
 *   dev             every page as the dev server serves it (its dev-instance wording)
 *   actions         Settings, About and the sign-in help: every action button and every control, one at a time, and (#100)
 *                   each of the theme picker's buttons (a theme card, a colour, a mode), each on a page opened afresh
 *   update          an update offered (opened in the browser): the banner on every page, then each of its buttons
 *   update-self     the same, with the monitor able to install it itself
 *   pending         every page while nothing it asks for besides the state has arrived (reports, themes, ...)
 *   reports-503     ... while the usage database is not ready (503)
 *   reports-501     ... in a build without statistics (501)
 *   reports-failed  ... when the request itself fails
 *   lookups-failed  every page when what it looks up besides the state and the reports fails (themes, supporters...)
 *   posts-failed    actions and the update banner when every change the page sends fails
 *   update-run:S    Settings, Overview and About while the monitor installs an update itself, in state S of the run
 *                   (downloading, unknown, connecting, checking, starting, restarting, stalled, or failed-CODE for each
 *                   failure code): the update status route answers that state, and Settings (#58) and the update banner
 *                   (#114) show it at their first ask
 *   update-said:A   what each update button says (#97): a release on offer that the monitor installs itself, and every
 *                   POST to /api/update/<check|apply|skip> answered A (found, none, unchecked: the three results of each;
 *                   error, internal, unavailable, token, http: the monitor's refusals; lost: no answer; hang: none yet);
 *                   Settings' three update buttons and the banner's Update now and Skip this version are pressed, each on
 *                   a page opened afresh (in the hang pass the page is then opened again, as its next state redraws it)
 *   status:S        Overview, Limits, Cost & value, Efficiency and History with the state's status S (offline,
 *                   rate_limited, paused, loading) and the detail the data layer words for it (#98: the header's link word,
 *                   the status banner, the health box's link row, Efficiency's pipeline; the detail is the data layer's
 *                   English, #102's)
 *   link-lost       the same five pages when the monitor never answers the state (#98: the header and the health box say the
 *                   link is lost: a first poll that fails draws them)
 *   reports-stale   the same five pages, each with its reports in, then Refresh pressed while every report fails (#98: the
 *                   banner that says the figures are old; #99: on the statistics pages too, whose reports live longer)
 *   gates           the same five pages in the Gates theme (the state's theme and the shell's, as the server writes them):
 *                   the words app.js gives Gates alone (#98's page.gates.* keys); and (#100) Settings and About, and each of
 *                   the theme picker's buttons pressed (Gates' colours and modes are words of its own)
 *   export:A        History's two export buttons, each pressed on a page opened afresh, with the save dialog of the app's
 *                   window (pywebview's save_export) or, without one, the export route answering A (#99: EXPORT_ANSWERS);
 *                   the line under the buttons says each outcome
 *   language-trial  the prompt after a language change (#115): the state carries a trial from English to the page's
 *                   language, its previous half in en.json's words (marked lang="en", which the scan skips), and the
 *                   page's shown is answered with the count at 15 seconds and then, on a page loaded afresh, at 1 (the
 *                   plural's two forms); the Overview and Settings. Each step's prompt is read apart (trials: its
 *                   halves, the previous half's words and each button's second line), for english_left.py to hold
 *
 *   node tests/english_scan.js <webui folder> <the page's URL, with its key> <now, in ms since 1970> <passes as JSON>
 *        [<the status details as JSON: {code: text}, for the status passes>]
 *
 * The page's clock stands still at <now> (the dev server's, so its times agree), its timers never fire (nothing is
 * left to a later tick), and english_left.py runs node with TZ pinned, so two runs give the same snapshots. motion.js
 * and the theme scripts are not run: they move and decorate what app.js draws, and the themes' boot texts are #101's.
 * Prints {shell, snapshots: [{pass, step, title, theme, body}], problems: [text]}; a problem is an error the page met (a
 * script or a listener that threw, a rejected promise, a console.error) or a step the scan could not take. Nothing
 * here reads a user's data: the dev server's data is made up.
 *
 * The scan asks its dev server alone (#121): the page's URL must be on 127.0.0.1, and a request or a script off that
 * server's origin is a problem and is never made (the page's fetch fails as a browser's does, "Failed to fetch"). A change
 * the theme picker saves (a theme, a colour or a mode, #100) is answered here as ui/server.py answers it, so the dev server
 * keeps the scenario's theme for the passes after it.
 */
const vm = require("vm");
const D = require("./mini_dom.js");

const [, , webui, pageUrl, nowArg, passesArg, detailsArg, detailCodesArg] = process.argv;
const NOW = Number(nowArg);
if (!webui || !pageUrl || !Number.isFinite(NOW)) {
  throw new Error("usage: node tests/english_scan.js <webui folder> <page URL> <now in ms> <passes as JSON>");
}
const PASSES = JSON.parse(passesArg || '["installed"]');
const DETAILS = JSON.parse(detailsArg || "{}");          // each status pass's detail, as the data layer words it
const DETAIL_CODES = JSON.parse(detailCodesArg || "{}");  // and its code and values, which the page words (#102)
const flags = { failing: false };                        // reports-stale: the reports fail from the moment this is set
const page = new URL(pageUrl);
if (page.hostname !== "127.0.0.1") {
  throw new Error("the scan runs against a dev server on 127.0.0.1 only (#121), not " + page.href);
}
const origin = page.origin;
const WIDTH = 640;
const UPDATE = { available: true, version: "9.9.9", url: "https://github.com/example/example/releases/tag/v9.9.9" };
const STAT_PAGES = ["overview", "limits", "cost", "efficiency", "history"];
// What an export pass answers (#99): the save dialog of the app's window (bridge: what save_export returns, "hang" for no
// answer yet, "throw" for a dialog that fails to open), or, with no dialog, the export route (route: as rulesFor's rules,
// "file" a file with its name, "unreadable" one whose body cannot be read). The dialog's own error is Python's text, and a
// request that could not be made is the browser's ("Failed to fetch"): both data, which the page marks so.
const EXPORT_ANSWERS = {
  preparing: { bridge: "hang" },
  saved: { bridge: { ok: true, path: "C:\\Users\\demo\\Documents\\claude-usage-daily-2026-11-18.csv" } },
  unnamed: { bridge: { ok: true } },
  cancelled: { bridge: { ok: false } },
  error: { bridge: { ok: false, error: "[Errno 13] Permission denied: 'C:\\\\Users\\\\demo\\\\x.csv'" } },
  unknown: { bridge: null },
  throws: { bridge: "throw" },
  downloaded: { route: "file" },
  http: { route: { status: 404, body: { error: "not found" } } },
  failed: { route: "fail" },
  unreadable: { route: "unreadable" },
};
// A run of the self-update (#58), as GET /api/update/status answers it: 4.2 of 21.0 MB of the release on offer, and what
// each update-run pass changes in it. A failed-CODE pass fails with that code, in the step it fails in.
const UPDATE_RUN = { phase: "downloading", version: UPDATE.version, done: 4404020, total: 22020096, age_s: 3, idle_s: 0,
  stalled: false, reason: null, failed_in: null, http_status: null, limit_mb: 512, timeout_s: 60 };
const UPDATE_RUNS = {
  downloading: {}, unknown: { total: null }, connecting: { done: 0, total: null },
  checking: { phase: "checking", done: 22020096 }, starting: { phase: "starting", done: 22020096 },
  restarting: { phase: "restarting", done: 22020096 }, stalled: { stalled: true, idle_s: 16 },
};
const FAILED_IN = { digest: "checking", helper: "starting" };
// What the monitor answers each update button in an update-said pass (#97), as ui/server.py does: the result of a check, an
// apply and a skip, or the refusal of each (ROUTE_STEP names the step a refusal names).
const ROUTE_STEP = { "/api/update/check": "check", "/api/update/apply": "apply", "/api/update/skip": "skip" };
const UPDATE_SAID = {
  found: { check: { available: true, version: UPDATE.version, checked: true }, apply: { started: true, mode: "browser" } },
  none: { check: { available: false, version: null, checked: true }, apply: { started: false, mode: "none" } },
  unchecked: { check: { available: false, version: null, checked: false }, apply: { started: true, mode: "installer" } },
  error: (step) => ({ status: 500, body: { error: "update " + step + " failed" } }),
  internal: () => ({ status: 500, body: { error: "internal error" } }),
  unavailable: (step) => ({ status: 501, body: { error: "update " + step + " is not available" } }),
  token: () => ({ status: 401, body: { error: "missing or wrong token" } }),
  http: () => ({ status: 502, body: null }),
};
function updateSaid(answer, api) {
  const step = ROUTE_STEP[api];
  if (answer === "lost") { return "fail"; }
  if (answer === "hang") { return "hang"; }
  const said = UPDATE_SAID[answer];
  if (typeof said === "function") { return said(step); }
  return { status: 200, body: step === "skip" ? { ok: true } : { ok: true, result: said[step] } };
}

function updateRun(state) {
  if (state.startsWith("failed-")) {
    const code = state.slice("failed-".length);
    return { ...UPDATE_RUN, phase: "failed", reason: code, failed_in: FAILED_IN[code] || "downloading",
      http_status: code === "http" ? 404 : code === "redirect" ? 302 : null };
  }
  return Object.prototype.hasOwnProperty.call(UPDATE_RUNS, state) ? { ...UPDATE_RUN, ...UPDATE_RUNS[state] } : null;
}

const problems = [];
const snapshots = [];
const kept = new Set();
const trials = [];                     // #115: the language-trial pass's prompts, read apart (readTrial)
let current = "";                      // the pass and step being taken, for the problems

const describe = (e) => String((e && e.stack) || e).split("\n").slice(0, 3).join(" | ");
process.on("unhandledRejection", (e) => problems.push(current + ": a promise was rejected: " + describe(e)));

// What a pass does to the server's answers: undefined passes one through; {rewrite: fn} changes its JSON; {status}
// answers in the server's place; "fail" makes the request fail; "hang" leaves it unanswered.
function rulesFor(pass) {
  const state = (patch) => ({ rewrite: (data) => { Object.assign(data, patch(data)); return data; } });
  const installed = { dev: false };
  return (url, method) => {
    const api = url.pathname;
    if (pass === "dev") {
      return undefined;
    }
    if (pass === "posts-failed" && method !== "GET") {
      return "fail";
    }
    if (pass.startsWith("status:") && api === "/api/state") {
      const code = pass.slice("status:".length);
      return state((data) => ({ dev: false, state: Object.assign(data.state, { status: code, status_detail: DETAILS[code],
        detail: DETAIL_CODES[code] || data.state.detail }) }));
    }
    if (pass === "link-lost" && api === "/api/state") {
      return "fail";
    }
    if (pass === "reports-stale" && api.startsWith("/api/analytics/") && flags.failing) {
      return "fail";
    }
    if (pass.startsWith("export:") && api === "/api/export") {
      const spec = (EXPORT_ANSWERS[pass.slice("export:".length)] || {}).route;
      if (spec === "file" || spec === "unreadable") {
        return { file: spec };
      }
      if (spec !== undefined) {
        return spec;
      }
    }
    if (pass === "gates" && api === "/api/state") {
      return state((data) => ({ dev: false, theme: Object.assign(data.theme, { id: "gates", variant: "blue", mode: "dark" }),
        settings: Object.assign(data.settings, { theme_id: "gates", theme_variant: "blue", theme_mode: "dark" }) }));
    }
    if (pass.startsWith("update-said:")) {
      if (api === "/api/state") {
        return state(() => ({ dev: false, update: { ...UPDATE, can_self_update: true, info: { version: UPDATE.version, can_self_update: true } } }));
      }
      if (method === "POST" && ROUTE_STEP[api]) {
        return updateSaid(pass.slice("update-said:".length), api);
      }
    }
    if (pass.startsWith("update-run:")) {
      if (api === "/api/state") {
        // a release the monitor installs itself, with the check's info, so Settings has one on offer and asks
        return state(() => ({ dev: false, update: { ...UPDATE, can_self_update: true, info: { version: UPDATE.version, can_self_update: true } } }));
      }
      if (api === "/api/update/status") {
        return { status: 200, body: updateRun(pass.slice("update-run:".length)) };
      }
    }
    if (pass === "language-trial" && (api === "/api/state" || api === "/api/language/trial")) {
      return trialScanRule(api);                       // #115
    }
    if (api === "/api/state") {
      if (pass === "update" || pass === "posts-failed") {
        return state(() => ({ dev: false, update: { ...UPDATE, can_self_update: false } }));
      }
      if (pass === "update-self") {
        return state(() => ({ dev: false, update: { ...UPDATE, can_self_update: true } }));
      }
      return state(() => installed);
    }
    if (pass === "lookups-failed" && method === "GET" && api.startsWith("/api/") && !api.startsWith("/api/analytics/")) {
      return "fail";
    }
    if (pass === "pending" && method === "GET" && api.startsWith("/api/")) {
      return "hang";
    }
    if (api.startsWith("/api/analytics/")) {
      if (pass === "reports-503") { return { status: 503, body: { error: "the usage database is not ready" } }; }
      if (pass === "reports-501") { return { status: 501, body: { error: "statistics are not in this build" } }; }
      if (pass === "reports-failed") { return "fail"; }
    }
    return undefined;
  };
}

/* #115: the language-trial pass's answers. The state carries a trial from English (previous: en, its words en.json's) to the
 * page's language, waiting for its prompt; the page's POST /api/language/trial is answered with the trial counting,
 * TRIAL_SCAN.left ms left (the page's timers never fire here, so the count stays where the answer put it). */
const TRIAL_SCAN = { left: 15000, locale: null, words: null };
const TRIAL_KEYS = ["language.trial.title", "language.trial.body", "language.trial.keep", "language.trial.revert", "settings.language.system"];

function trialScanView(counting) {
  if (!TRIAL_SCAN.words) {
    const english = JSON.parse(require("fs").readFileSync(require("path").join(webui, "i18n", "en.json"), "utf8"));
    TRIAL_SCAN.words = {};
    TRIAL_KEYS.forEach((key) => { TRIAL_SCAN.words[key] = { text: english[key], lang: "en" }; });
  }
  const view = { id: 7, phase: counting ? "counting" : "showing", countdown_s: 15, chosen: { setting: "system", locale: TRIAL_SCAN.locale },
    previous: { setting: "en", language: "en", locale: null, words: TRIAL_SCAN.words } };
  if (counting) {
    view.remaining_ms = TRIAL_SCAN.left;
  }
  return view;
}

function trialScanRule(api) {
  if (api === "/api/state") {
    return { rewrite: (data) => {
      TRIAL_SCAN.locale = data.locale;
      return Object.assign(data, { dev: false, language_trial: trialScanView(false) });
    } };
  }
  return { status: 200, body: { ok: true, trial: trialScanView(true) } };
}

/* The prompt as a language-trial step shows it, read apart: its halves, the previous half's lang, title, sentence and the
 * language's name in it (with its marks), and each button's lines (their text and lang). */
function readTrial(doc, step) {
  const prompt = doc.getElementById("language-trial");
  const half = prompt ? prompt.querySelector('[data-trial-half="previous"]') : null;
  const name = half ? half.querySelector("[translate]") : null;
  const text = (sel) => { const el = half && half.querySelector(sel); return el ? el.textContent : null; };
  trials.push({
    step, shown: !!prompt,
    halves: prompt ? prompt.querySelectorAll("[data-trial-half]").map((h) => h.getAttribute("data-trial-half")) : [],
    previous: half ? { lang: half.getAttribute("lang"), title: text(".nm-trial-t"), body: text(".nm-trial-d"),
      name: name ? { text: name.textContent, lang: name.getAttribute("lang"), translate: name.getAttribute("translate") } : null } : null,
    buttons: prompt ? prompt.querySelectorAll(".nm-trial-actions button").map((b) => ({ action: b.getAttribute("data-action"),
      lines: b.querySelectorAll("span").map((s) => ({ text: s.textContent, lang: s.getAttribute("lang") })) })) : [],
  });
}

function response(status, body, headers) {
  return {
    status, ok: status >= 200 && status < 300, headers: { get: (name) => (headers ? headers.get(name) : null) },
    text: () => Promise.resolve(body), json: () => Promise.resolve(JSON.parse(body)),
  };
}

/* The export route's file (#99): its name in Content-Disposition, as ui/server.py sends it; "unreadable", a body that cannot
 * be read (an error with no message of its own). */
function exportFile(kind) {
  const disposition = 'attachment; filename="claude-usage-daily-2026-11-18.csv"';
  const res = response(200, "date,requests", { get: (name) => (name.toLowerCase() === "content-disposition" ? disposition : null) });
  res.blob = () => (kind === "unreadable" ? Promise.reject(new Error("")) : Promise.resolve({ size: 13, type: "text/csv" }));
  return res;
}

/* The save dialog of the app's window (pywebview's js_api) for an export pass, answering save_export as EXPORT_ANSWERS says;
 * none for a pass that downloads through the route. */
function bridgeFor(pass) {
  const spec = pass.startsWith("export:") ? EXPORT_ANSWERS[pass.slice("export:".length)] : null;
  if (!spec || !Object.prototype.hasOwnProperty.call(spec, "bridge")) {
    return undefined;
  }
  return { api: { save_export: () => {
    if (spec.bridge === "hang") { return new Promise(() => {}); }
    if (spec.bridge === "throw") { throw new Error("the window is closing"); }
    return Promise.resolve(spec.bridge);
  } } };
}

function window_(doc, pass, waiting, reloads) {
  const rules = rulesFor(pass);
  const frames = [];
  const box = {
    console: {
      log() {}, info() {}, debug() {},
      warn: (...a) => problems.push(current + ": console.warn: " + a.map(String).join(" ")),
      error: (...a) => problems.push(current + ": console.error: " + a.map((x) => (x && x.stack) || String(x)).join(" ")),
    },
    document: doc, Event: D.Event, CustomEvent: D.CustomEvent, name: "",
    location: {
      href: page.href.split("#")[0] + "#overview", origin, protocol: page.protocol, host: page.host, pathname: page.pathname,
      search: page.search, hash: "#overview", reload: () => { reloads.count += 1; }, assign() {}, replace() {},
    },
    history: { replaceState: (_s, _t, url) => { if (typeof url === "string" && url[0] === "#") { box.location.hash = url; } }, pushState() {} },
    navigator: { userAgent: "node (tests/english_scan.js)", clipboard: { writeText: () => Promise.resolve() } },
    matchMedia: (media) => ({ media, matches: false, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} }),
    getComputedStyle: () => ({ getPropertyValue: () => "" }),
    requestAnimationFrame: (fn) => { frames.push(fn); return frames.length; },
    cancelAnimationFrame() {}, setTimeout: () => 0, clearTimeout() {}, setInterval: () => 0, clearInterval() {},
    open: () => null, scrollTo() {}, focus() {}, addEventListener() {}, removeEventListener() {},
    URL: { createObjectURL: () => "blob:english-scan", revokeObjectURL() {} },
    pywebview: bridgeFor(pass),
    __frames: frames,
  };
  // The window takes part in events (a click bubbles up to it), like the document's own nodes.
  Object.setPrototypeOf(box, D.Target.prototype);
  delete box.addEventListener;
  delete box.removeEventListener;
  box.window = box;
  box.self = box;
  doc.defaultView = box;
  box.fetch = (url, options) => {
    const target = new URL(String(url), page.href);
    if (target.origin !== origin) {
      problems.push(current + ": a request off the dev server: " + target.href);
      return Promise.reject(new TypeError("Failed to fetch"));
    }
    const method = String((options && options.method) || "GET").toUpperCase();
    const rule = rules(target, method);
    if (rule === "hang") {
      return new Promise(() => {});                    // never answered: the page waits, and so the scan does not
    }
    waiting.count += 1;
    const done = (value) => { waiting.count -= 1; return value; };
    const failed = (e) => { waiting.count -= 1; throw e; };
    if (rule === "fail") {
      return Promise.reject(new TypeError("Failed to fetch")).then(done, failed);
    }
    if (rule && rule.status) {
      return Promise.resolve(response(rule.status, JSON.stringify(rule.body))).then(done, failed);
    }
    if (rule && rule.file) {
      return Promise.resolve(exportFile(rule.file)).then(done, failed);
    }
    const patch = method === "POST" && target.pathname === "/api/settings" && rule === undefined ? themeChange(options && options.body) : null;
    if (patch) {
      return Promise.resolve(response(200, JSON.stringify({ ok: true, applied: patch, settings: null }))).then(done, failed);
    }
    return fetch(target, options).then(async (res) => {
      let body = await res.text();                    // read here, so waiting counts until the page has the body
      if (rule && rule.rewrite && res.ok && body) {
        body = JSON.stringify(rule.rewrite(JSON.parse(body)));
      }
      return response(res.status, body, res.headers);
    }).then(done, failed);
  };
  return box;
}

/* The change a POST to /api/settings asks for when it is the theme picker's (#100: only theme_id, theme_variant or
 * theme_mode), else null. */
function themeChange(body) {
  let patch = null;
  try { patch = JSON.parse(String(body || "")); } catch (e) { return null; }
  const keys = patch && typeof patch === "object" ? Object.keys(patch) : [];
  return keys.length && keys.every((k) => ["theme_id", "theme_variant", "theme_mode"].includes(k)) ? patch : null;
}

async function settle(box, waiting) {
  for (let idle = 0, round = 0; idle < 3; round++) {
    if (round > 20000) {
      problems.push(current + ": the page did not settle (requests still out: " + waiting.count + ")");
      return;
    }
    await new Promise((resolve) => setImmediate(resolve));
    const frames = box.__frames.splice(0);
    frames.forEach((fn) => {
      try { fn(NOW); } catch (e) { problems.push(current + ": an animation frame threw: " + describe(e)); }
    });
    if (waiting.count || frames.length) {
      idle = 0;
      await new Promise((resolve) => setTimeout(resolve, 1));
    } else {
      idle += 1;
    }
  }
}

function keep(doc, pass, step) {
  const body = doc.body ? doc.body.outerHTML : "";
  if (!kept.has(body)) {
    kept.add(body);
    snapshots.push({ pass, step, title: doc.title, theme: doc.documentElement.getAttribute("data-theme"), body });
  }
}

async function load(pass) {
  current = pass + "/load";
  let shell = await (await fetch(page.href)).text();
  if (pass === "gates") {
    // the shell as the server writes it for the Gates theme (ui/server.py's _themed_shell): the theme on <html>
    shell = shell.replace(/<html\b[^>]*>/, (tag) => tag.replace(/\sdata-theme="[^"]*"/, ' data-theme="gates"'));
  }
  const doc = D.createDocument(shell, {
    width: WIDTH, report: (e, event) => problems.push(current + ": a " + event.type + " listener threw: " + describe(e)),
  });
  const waiting = { count: 0 };
  const reloads = { count: 0 };
  const box = window_(doc, pass, waiting, reloads);
  vm.createContext(box);
  vm.runInContext("(function (now) { var Real = Date;" +
    " class Still extends Real { constructor(...a) { super(...(a.length ? a : [now])); } static now() { return now; } }" +
    " globalThis.Date = Still; })(" + NOW + ");", box, { filename: "still-clock.js" });
  for (const script of D.createDocument(shell).querySelectorAll("script[src]")) {
    const src = script.getAttribute("src");
    if (/\/motion\.js$/.test(src)) {
      continue;
    }
    const at = new URL(src, page.href);
    if (at.origin !== origin) {
      problems.push(current + ": a script off the dev server: " + at.href);
      continue;
    }
    const code = await (await fetch(at)).text();
    try {
      vm.runInContext(code, box, { filename: src });
    } catch (e) {
      problems.push(current + ": " + src + " threw: " + describe(e));
    }
  }
  await settle(box, waiting);
  return { shell, doc, box, waiting, reloads };
}

const pageKeys = (doc) => doc.querySelectorAll("#menu a[data-page]").map((a) => a.getAttribute("data-page"));

async function open(view, pass, key) {
  current = pass + "/" + key;
  view.box.location.hash = "#" + key;
  view.box._fire(new D.Event("hashchange"), (e) => problems.push(current + ": hashchange threw: " + describe(e)));
  await settle(view.box, view.waiting);
  keep(view.doc, pass, key);
}

async function press(view, pass, step, el) {
  current = pass + "/" + step;
  el.click();
  if (el.localName === "input" && (el.type === "checkbox" || el.type === "radio")) {
    el.dispatchEvent(new D.Event("change", { bubbles: true }));
  }
  await settle(view.box, view.waiting);
  keep(view.doc, pass, step);
}

async function change(view, pass, step, el, value) {
  current = pass + "/" + step;
  el.value = value;
  el.dispatchEvent(new D.Event("input", { bubbles: true }));
  el.dispatchEvent(new D.Event("change", { bubbles: true }));
  await settle(view.box, view.waiting);
  keep(view.doc, pass, step);
}

const label = (el) => el.getAttribute("data-action") || el.getAttribute("data-seg") + "=" + el.getAttribute("data-value");
// The theme picker's buttons (#100): a theme card, a colour and Gates' modes, which have no data-action.
const PICKER = "#main [data-theme-id], #main [data-accent], #main [data-mode]";
const pickerLabel = (el) => ["data-theme-id", "data-accent", "data-mode"].filter((a) => el.hasAttribute(a)).map((a) => a + "=" + el.getAttribute(a))[0];

async function everyPage(pass, segments) {
  const view = await load(pass);
  keep(view.doc, pass, "load");
  for (const key of pageKeys(view.doc)) {
    await open(view, pass, key);
    if (!segments) {
      continue;
    }
    const seen = new Set();
    for (;;) {
      const next = view.doc.querySelectorAll("#main button[data-seg], #main button[data-cmp]")
        .find((b) => !seen.has(label(b) + "|" + b.getAttribute("data-cmp")));
      if (!next) {
        break;
      }
      seen.add(label(next) + "|" + next.getAttribute("data-cmp"));
      await press(view, pass, key + ":" + label(next), next);
    }
  }
}

// Every action button and control of a page, one at a time, each on a page opened afresh (a button can change what
// the next one does: skip the update, remove the setup). Applying a language reloads the page, so it is left out.
// Each of the theme picker's buttons on Settings (#100), each on a page opened afresh: the line it saves names a theme, a
// colour or a mode (answered here: see the fetch above).
async function everyPickerButton(pass) {
  const probe = await load(pass);
  await open(probe, pass, "settings");
  for (const name of [...new Set(probe.doc.querySelectorAll(PICKER).map(pickerLabel))]) {
    const view = await load(pass);
    await open(view, pass, "settings");
    const el = view.doc.querySelectorAll(PICKER).find((b) => pickerLabel(b) === name);
    if (el) {
      await press(view, pass, "settings:" + name, el);
    } else {
      problems.push(pass + "/settings: the " + name + " button went away when the page was opened again");
    }
  }
}

async function everyAction(pass, key, scope) {
  const probe = await load(pass);
  await open(probe, pass, key);
  const actions = probe.doc.querySelectorAll(scope + " button[data-action], " + scope + " a[data-action]")
    .map(label).filter((a) => a !== "language-apply");
  for (const action of [...new Set(actions)]) {
    const view = await load(pass);
    await open(view, pass, key);
    const el = view.doc.querySelectorAll(scope + " [data-action]").find((b) => label(b) === action);
    if (el) {
      await press(view, pass, key + ":" + action, el);
    } else {
      problems.push(pass + "/" + key + ": the " + action + " button went away when the page was opened again");
    }
  }
  if (key !== "settings") {
    return;
  }
  const view = await load(pass);
  await open(view, pass, key);
  for (const el of view.doc.querySelectorAll("#main [data-key]")) {
    const name = el.getAttribute("data-key");
    if (el.localName === "input" && el.type === "checkbox") {
      await press(view, pass, key + ":" + name, el);
      await press(view, pass, key + ":" + name + " again", el);
    } else if (el.localName === "select") {
      const was = el.value;
      for (const option of el.options.map((o) => o.value)) {
        await change(view, pass, key + ":" + name + "=" + option, el, option);
      }
      await change(view, pass, key + ":" + name + "=" + was, el, was);
    } else if (el.localName === "input" || el.localName === "textarea") {
      const was = el.value;
      await change(view, pass, key + ":" + name + " (not a value)", el, "x?");
      await change(view, pass, key + ":" + name + " (cleared)", el, "");
      await change(view, pass, key + ":" + name + "=" + was, el, was);
    }
  }
}

(async () => {
  for (const pass of PASSES) {
    try {
      if (pass === "installed") {
        await everyPage(pass, true);
      } else if (pass === "dev" || pass === "lookups-failed" || pass === "pending") {
        await everyPage(pass, false);
      } else if (pass === "actions") {
        await everyAction(pass, "settings", "#main");
        await everyPickerButton(pass);
        await everyAction(pass, "about", "#main");
        await everyAction(pass, "overview", "#main .nm-help");
      } else if (pass === "update" || pass === "update-self") {
        await everyPage(pass, false);
        await everyAction(pass, "overview", "#main .nm-update");
        await everyAction(pass, "about", "#main");
      } else if (pass.startsWith("status:") || pass === "link-lost" || pass === "gates") {
        if (pass.startsWith("status:") && !DETAILS[pass.slice("status:".length)]) {
          problems.push("no detail for " + pass);
          continue;
        }
        const view = await load(pass);
        keep(view.doc, pass, "load");
        for (const key of STAT_PAGES) {
          await open(view, pass, key);
        }
        if (pass === "gates") {
          // #100: Settings and About in Gates, and each of its theme picker's buttons (its own colour and mode words)
          for (const key of ["settings", "about"]) {
            await open(view, pass, key);
          }
          await everyPickerButton(pass);
        }
      } else if (pass === "reports-stale") {
        flags.failing = false;
        const view = await load(pass);
        for (const key of STAT_PAGES.slice(0, 2)) {
          await open(view, pass, key);
        }
        flags.failing = true;
        await press(view, pass, "limits:refresh", view.doc.getElementById("refresh"));
        await open(view, pass, "overview");
        flags.failing = false;
        // #99: each statistics page with its reports in, then Refresh while they fail (their reports live longer than a
        // page's visit, so only Refresh asks again)
        for (const key of STAT_PAGES.slice(2)) {
          const own = await load(pass);
          await open(own, pass, key);
          flags.failing = true;
          await press(own, pass, key + ":refresh", own.doc.getElementById("refresh"));
          flags.failing = false;
        }
      } else if (pass.startsWith("export:")) {
        if (!Object.prototype.hasOwnProperty.call(EXPORT_ANSWERS, pass.slice("export:".length))) {
          problems.push("no such export answer: " + pass);
          continue;
        }
        for (const format of ["csv", "json"]) {
          const view = await load(pass);
          await open(view, pass, "history");
          const el = view.doc.querySelector('#main button[data-format="' + format + '"]');
          if (!el) {
            problems.push(pass + "/history: no " + format + " button");
            continue;
          }
          await press(view, pass, "history:" + format, el);
        }
      } else if (pass.startsWith("reports-")) {
        const view = await load(pass);
        for (const key of STAT_PAGES) {
          await open(view, pass, key);
        }
      } else if (pass.startsWith("update-said:")) {
        const answer = pass.slice("update-said:".length);
        if (!Object.prototype.hasOwnProperty.call(UPDATE_SAID, answer) && answer !== "lost" && answer !== "hang") {
          problems.push("no such update answer: " + pass);
          continue;
        }
        for (const [key, scope, actions] of [["settings", "#main", ["check-update", "install-update", "skip-update"]],
          ["overview", "#main .nm-update", ["update-now", "update-skip"]]]) {
          for (const action of actions) {
            const view = await load(pass);
            await open(view, pass, key);
            const el = view.doc.querySelectorAll(scope + " [data-action]").find((b) => label(b) === action);
            if (!el) {
              problems.push(pass + "/" + key + ": no " + action + " button");
              continue;
            }
            await press(view, pass, key + ":" + action, el);
            if (answer === "hang") {
              // a check that waits shows its line at the page's next draw (the next state, in 2 s): the page opened again
              current = pass + "/" + key + ":" + action + " again";
              view.box._fire(new D.Event("hashchange"), (e) => problems.push(current + ": hashchange threw: " + describe(e)));
              await settle(view.box, view.waiting);
              keep(view.doc, pass, key + ":" + action + " again");
            }
          }
        }
      } else if (pass.startsWith("update-run:")) {
        if (!updateRun(pass.slice("update-run:".length))) {
          problems.push("no such update run: " + pass);
          continue;
        }
        const view = await load(pass);
        for (const key of ["settings", "overview", "about"]) {
          await open(view, pass, key);
        }
      } else if (pass === "language-trial") {
        for (const seconds of [15, 1]) {
          TRIAL_SCAN.left = seconds * 1000;
          const view = await load(pass);
          keep(view.doc, pass, "overview:" + seconds);
          readTrial(view.doc, "overview:" + seconds);
          await open(view, pass, "settings");
          readTrial(view.doc, "settings:" + seconds);
        }
      } else if (pass === "posts-failed") {
        await everyAction(pass, "settings", "#main");
        await everyAction(pass, "about", "#main");
        await everyAction(pass, "overview", "#main .nm-update");
        await everyAction(pass, "overview", "#main .nm-help");
      } else {
        problems.push("no such pass: " + pass);
      }
    } catch (e) {
      problems.push(current + ": the scan stopped: " + describe(e));
    }
  }
  const shell = await (await fetch(page.href)).text();
  process.stdout.write(JSON.stringify({ shell, snapshots, problems, trials }));
})().catch((e) => {
  console.error(e && e.stack ? e.stack : e);
  process.exit(1);
});
