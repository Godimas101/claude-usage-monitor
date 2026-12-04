"use strict";
/* Python's words on the page in other languages (#102): runs the dashboard's real scripts (formats.js, charts.js, app.js) under
 * node, the way tests/webui_checks.js does, and gives every answer of tests/python_words.py (its --answers file) to the part of
 * the page that reads it, on a page in each of these catalogs, printing what the page makes of it as one JSON object:
 *
 *   en      the English page (the shipped en.json)
 *   fr      a French page whose catalog is en.json's own values (so a line worded from its code reads as Python's English)
 *   pseudo  the pseudo-locale, as i18n.pseudo_catalog makes it (the test passes it in a file)
 *
 * and, on a French page whose catalog lacks the report ids' words (bare), the rows that use them. French and the
 * pseudo-locale write numbers in fr-FR's format, so a code that went in as a number would show it. The save dialog's
 * errors go through exportData and the taglines through syncThemePicker too, so the call sites are read, not only the
 * helpers.
 * tests/test_webui.py starts this with `node tests/python_words_checks.js <webui folder> <answers.json> <pseudo.json>` and
 * asserts on the result. Nothing here needs a browser, a window, the network or the page's timers; every input is made up.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const [webui, answersFile, pseudoFile] = process.argv.slice(2);
const ANSWERS = JSON.parse(fs.readFileSync(answersFile, "utf8"));
const PSEUDO = JSON.parse(fs.readFileSync(pseudoFile, "utf8"));
const NOW = Date.parse(ANSWERS.now);

function element(id) {
  const attrs = {};
  return {
    id: id || "", innerHTML: "", textContent: "", className: "", style: {}, hidden: false, disabled: false,
    getAttribute: (k) => (Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null),
    setAttribute: (k, v) => { attrs[k] = String(v); },
    removeAttribute: (k) => { delete attrs[k]; },
    classList: { toggle() {}, add() {}, remove() {}, contains: () => false },
    querySelector: () => null, querySelectorAll: () => [], addEventListener() {}, appendChild() {},
    insertBefore() {}, focus() {}, closest: () => null,
  };
}

const ENGLISH = (() => {
  const data = JSON.parse(fs.readFileSync(path.join(webui, "i18n", "en.json"), "utf8"));
  const fallback = {};
  Object.keys(data).filter((k) => !k.startsWith("_")).forEach((k) => { fallback[k] = data[k]; });
  return fallback;
})();
const CATALOGS = {
  en: { catalog: { language: "en", strings: {}, fallback: ENGLISH }, locale: null },
  fr: { catalog: { language: "fr", strings: ENGLISH, fallback: ENGLISH },
    locale: { setting: "fr", language: "fr", system: "fr", format: "fr-FR", clock: 24, offered: ["en", "fr"] } },
  pseudo: { catalog: { language: "pseudo", strings: PSEUDO, fallback: ENGLISH },
    locale: { setting: "system", language: "pseudo", system: "en", format: "fr-FR", clock: 24, offered: ["en"] } },
};

function load(name, strings) {
  const { catalog: given, locale } = CATALOGS[name];
  const catalog = strings ? Object.assign({}, given, { strings }) : given;
  const query = (sel) => (sel === 'meta[name="monitor-locale"]' && locale
    ? { getAttribute: (k) => (k === "content" ? JSON.stringify(locale) : null) } : null);
  const doc = {
    readyState: "complete", visibilityState: "visible", documentElement: element("html"), head: element("head"),
    body: element("body"), querySelector: query, querySelectorAll: () => [], getElementById: () => null,
    createElement: (tag) => element(tag), createElementNS: (_ns, tag) => element(tag), addEventListener() {},
  };
  const box = { console, document: doc, __USAGE_MONITOR_TEST__: {}, MonitorI18n: catalog };
  box.window = box;
  box.location = { hash: "" };
  box.matchMedia = () => ({ matches: false });
  box.getComputedStyle = () => ({ getPropertyValue: () => "" });
  box.requestAnimationFrame = () => 0;
  box.setInterval = () => 0;
  box.setTimeout = () => 0;
  box.addEventListener = () => {};
  box.fetch = () => { throw new Error("no network in the script tests"); };
  vm.createContext(box);
  vm.runInContext("Date.now = function () { return " + NOW + "; };", box);
  for (const file of ["formats.js", "charts.js", "app.js"]) {
    vm.runInContext(fs.readFileSync(path.join(webui, file), "utf8"), box, { filename: file });
  }
  return { P: box.__USAGE_MONITOR_TEST__.api, box };
}

// a promise's callbacks run (exportData's bridge answers at once)
const settle = () => new Promise((resolve) => setImmediate(resolve));

const SETUP_FIELDS = ["reason", "errors", "warnings", "changed", "unchanged"];
const linesOf = (answer) => SETUP_FIELDS.flatMap((field) => {
  const value = answer[field];
  return (Array.isArray(value) ? value : value ? [value] : []).map((line, i) => ({ field, i, line }));
});
const lineOf = (P, field, line) => ({ field, code: line && typeof line === "object" ? line.code : null,
  values: line && typeof line === "object" ? line.values : null, text: P.noteText(line), html: P.noteLine(line).html });
const html = (value) => (value && typeof value === "object" ? value.html : value === null || value === undefined ? null : String(value));

// The state an over item and a detail are read against: one scoped limit of a model, named as the guard names it.
function stateWith(extra) {
  const week = new Date(NOW + 2 * 86400000).toISOString();
  return Object.assign({
    status: "live", status_detail: "", detail: null, signin_refused: null,
    usage: { limits: [
      { kind: "session", label: "SESSION", percent: 96, resets_at: week, scope_model: null, scope_surface: null },
      { kind: "weekly_all", label: "WEEKLY", percent: 91.5, resets_at: week, scope_model: null, scope_surface: null },
      { kind: "weekly_scoped", label: "FABLE WEEKLY", percent: 84, resets_at: week, scope_model: "Fable", scope_surface: null },
    ] },
  }, extra || {});
}

// The guard card's setup block for a setup status (guardSetupHtml reads it through S.guard, as the page does)
function setupCard(P, status) {
  P.S.guard = { guard: {}, told: [], waiting: [], watching: [], setup: status };
  P.S.setup = { busy: "", result: null, failure: null };
  const card = P.guardSetupHtml(P.guardView());
  P.S.guard = null;
  return card;
}

// The theme cards' taglines as syncThemePicker draws them: each card's <small>, named by names (one per theme, in order)
function themeCards(P, themes, names) {
  const els = { "#set-themes": element("set-themes"), "#set-accents": element("set-accents"), "#set-mode": element("set-mode"),
    "#set-theme-meta": element("set-theme-meta") };
  const main = element("main");
  main.querySelector = (sel) => els[sel] || null;
  P.S.themes = themes;
  P.S.settings = {};
  P.S.data = null;
  P.syncThemePicker(main);
  P.S.themes = null;
  const cards = [];
  els["#set-themes"].innerHTML.replace(/data-theme-id="[^"]*"[^>]*>.*?(<small[^>]*>.*?<\/small>)/g, (_, small) => {
    cards.push({ id: names[cards.length], small });
  });
  return cards;
}

async function readAll(name) {
  const { P, box } = load(name);
  const out = { setup: [], cards: [], http: [], export: [], exportLines: [], detail: [], supporters: [], over: [], themes: [],
    themeCards: [], reports: [], effort: [], codes: {} };
  for (const c of ANSWERS.cases) {
    const a = c.answer;
    if (c.kind === "setup-status" || c.kind === "setup" || c.kind === "uninstall") {
      linesOf(a).forEach(({ field, i, line }) => {
        out.setup.push(Object.assign({ case: c.name, i }, lineOf(P, field, line)));
      });
      // the guard card: an Install's or a Remove's result, and the setup block of a status, with the lines each shows
      if (c.kind === "setup") {
        out.cards.push({ case: c.name, kind: "result", html: P.guardResultHtml(a),
          lines: linesOf(a).filter(({ field }) => field !== "reason").map(({ field, line }) => lineOf(P, field, line)) });
      } else if (c.kind === "setup-status") {
        const shown = linesOf(a).filter(({ field }) => (field === "reason" && !a.available) || field === "errors");
        out.cards.push({ case: c.name, kind: "status", html: setupCard(P, a), lines: shown.map(({ field, line }) => lineOf(P, field, line)) });
      }
    } else if (c.kind === "http" && c.type === "json") {
      const res = { ok: false, status: c.status, data: a };
      const e = { status: c.status, sent: a.error || "", code: a.code || "", error: a.error || "" };
      const op = /^POST \/api\/update\/(check|apply|skip)$/.exec(c.route);
      out.http.push({ case: c.name, code: a.code, values: a.values || null, text: a.error, html: P.failReason(res).html,
        worded: html(P.serverReason(a)),
        stat: P.statReason(e), statHtml: P.statReasonHtml(e).html,
        update: op ? P.updateRefusal(op[1] === "apply" ? "install" : op[1], res) : null });
    } else if (c.kind === "export" && a.error) {
      out.export.push({ case: c.name, code: a.code, text: a.error, html: html(P.exportReason(a, P.tLang("history.export.failed"))) });
      // the export line as exportData writes it when the save dialog answers so
      box.pywebview = { api: { save_export: () => Promise.resolve(a) } };
      P.exportData(c.fmt === "json" ? "json" : "csv");
      await settle();
      box.pywebview = undefined;
      out.exportLines.push({ case: c.name, code: a.code, text: a.error, line: P.S.exportStatus.html, error: P.S.exportStatus.error });
    } else if (c.kind === "detail") {
      const s = stateWith({ status: a.status, status_detail: a.status_detail, detail: a.detail, signin_refused: a.signin_refused });
      P.S.data = { state: s };
      // the next try's clock as the page's language writes it, made here from Python's HH:MM:SS (not by the page's detailClock)
      const next = (a.detail.values || {}).next_try || null;
      const hms = next ? next.split(":").map(Number) : null;
      out.detail.push({ case: c.name, code: a.detail.code, text: a.status_detail, next: !!next, nextTry: next,
        clock: hms ? P.FMT.clock(new Date(NOW).setHours(hms[0], hms[1], hms[2], 0)) : null,
        html: html(P.detailHtml(s)), banner: P.statusBanner() });
    } else if (c.kind === "supporters") {
      out.supporters.push({ case: c.name, code: a.code, text: a.error, html: html(P.supportersReason(a)) });
    } else if (c.kind === "over") {
      // with the scoped limit on the page (its card), with none (the model the guard sent), and with neither
      P.S.data = { state: stateWith() };
      const withCard = a.over.map(P.overLine);
      P.S.data = { state: stateWith({ usage: { limits: [] } }) };
      const withModel = a.over.map(P.overLine);
      const withNeither = a.over.map((item) => Object.assign({}, item, { model: undefined })).map(P.overLine);
      out.over.push({ case: c.name, items: a.over, withCard, withModel, withNeither });
    } else if (c.kind === "report" && (c.part === "by_folder" || c.part === "by_project")) {
      const key = c.part === "by_folder" ? "folder" : "project";
      // the first eleven rows and the folded one, as a chart of twelve shows them
      const rows = a.slice(0, 11).concat(a.slice(-1));
      P.breakdownList(rows, key, key === "folder" ? "folder" : "launch").list.forEach((item, i) => {
        out.reports.push({ part: c.part, id: rows[i][key], given: rows[i].name, label: item.label, tip: item.tip, name: item.name,
          lang: item.lang || null });
      });
    } else if (c.kind === "report" && c.part === "effort") {
      P.effortRows(a).forEach((item, i) => {
        out.effort.push({ id: a[i].effort, label: item.label, name: item.name, lang: item.lang || null });
      });
    } else if (c.kind === "themes") {
      a.themes.forEach((t) => {
        const line = P.taglineLine(t);
        out.themes.push({ id: t.id, text: t.tagline, html: line.html, lang: line.lang });
      });
      // a theme the catalog does not know, and a shipped one whose tagline the monitor gave otherwise: its English, as before
      out.themes.push(Object.assign({ id: "made-up" }, P.taglineLine({ id: "made-up", tagline: "A made-up look.", variants: [] })));
      out.themes.push(Object.assign({ id: "gates-other" }, P.taglineLine({ id: "gates", tagline: "Fluent surfaces.", variants: [] })));
      // the same, drawn in their theme cards (the made-up one, and gates with the other tagline, last)
      out.themeCards = themeCards(P, a.themes.concat([{ id: "made-up", name: "Made up", tagline: "A made-up look.", variants: [] },
        { id: "gates", name: "Gates", tagline: "Fluent surfaces.", variants: [] }]), a.themes.map((t) => t.id).concat(["made-up", "gates-other"]));
    }
  }
  // lines that came as strings (a world without codes): Python's English, marked so, as before #102 (G4)
  ["Added the SessionStart hook.", "One-click setup works in the installed app. This copy runs from source."].forEach((line, i) => {
    out.setup.push(Object.assign({ case: "hand-made", i }, lineOf(P, i ? "reason" : "changed", line)));
  });
  const statusCase = ANSWERS.cases.filter((c) => c.kind === "setup-status" && !c.answer.available)[0];
  const plainStatus = Object.assign({}, statusCase.answer, { reason: "One-click setup works in the installed app. This copy runs from source." });
  out.cards.push({ case: "hand-made-status", kind: "status", html: setupCard(P, plainStatus), lines: [lineOf(P, "reason", plainStatus.reason)] });
  const plainResult = { ok: true, action: "install", changed: ["Added the SessionStart hook.", "Registered the claude-usage MCP tool."],
    unchanged: [], backup: null, warnings: ["The MCP tool was not registered."], errors: [], manual: null };
  out.cards.push({ case: "hand-made-result", kind: "result", html: P.guardResultHtml(plainResult),
    lines: ["changed", "warnings"].flatMap((field) => plainResult[field].map((line) => lineOf(P, field, line))) });
  // the readers' code first, and today's rule without one (G6)
  const e = (status, sent, code) => P.statReason({ status, sent, code, error: sent });
  out.codes.stat = {
    busy: e(503, "statistics are not available right now", "statistics_busy"), busyOtherText: e(503, "the disk is on fire", "statistics_busy"),
    busyNoCode: e(503, "statistics are not available right now", ""), wrongStatus: e(501, "x", "statistics_busy"),
    closed: e(503, "the statistics database could not be opened", "statistics_closed"), noCodeOther: e(503, "the disk is on fire", ""),
  };
  const refused = (status, data) => P.updateRefusal("check", { ok: false, status, data });
  out.codes.update = {
    failed: refused(500, { error: "update check failed", code: "update_failed" }), internal: refused(500, { error: "internal error", code: "internal" }),
    internalNoCode: refused(500, { error: "internal error" }), failedNoCode: refused(500, { error: "update check failed" }),
    unavailable: refused(501, { error: "update check is not available", code: "update_unavailable" }), token: refused(401, { error: "x", code: "token" }),
    teapot: refused(418, { error: "x" }),
    // a code its status would not give: the code is what is read
    internalOtherText: refused(500, { error: "a handler raised", code: "internal" }), unavailableAt500: refused(500, { error: "x", code: "update_unavailable" }),
  };
  const reply = (status, data) => P.failReason({ ok: false, status, data }).html;
  out.codes.fail = {
    coded: reply(400, { error: "invalid value for billing_day", code: "invalid_setting", values: { key: "billing_day" } }),
    noCode: reply(400, { error: "invalid value for billing_day" }), unknownCode: reply(400, { error: "invalid value for billing_day", code: "new_one" }),
    noValues: reply(400, { error: "invalid value for setting 'x': int 1", code: "setting_refused", values: {} }), empty: reply(500, null),
  };
  out.codes.export = {
    coded: html(P.exportReason({ ok: false, error: "the monitor answered 503", code: "http", values: { status: 503 } }, "en")),
    noCode: html(P.exportReason({ ok: false, error: "the monitor answered 503" }, "en")),
    noValues: html(P.exportReason({ ok: false, error: "could not write x.csv: denied", code: "write_failed", values: {} }, "en")),
  };
  // the detail with its own status only (G5): a foreign one, and a status with none
  const detailed = (status, detail) => html(P.detailHtml(stateWith({ status, status_detail: "As it came", detail })));
  out.codes.detail = {
    foreign: detailed("offline", { code: "expired", values: {} }), own: detailed("stale", { code: "expired", values: {} }),
    updated: detailed("live", { code: "updated", values: { clock: "16:11:48" } }), none: detailed("offline", null),
    unknownReason: detailed("offline", { code: "offline", values: { reason: "solar_flare" } }),
    clock: detailed("rate_limited", { code: "rate_limited", values: { next_try: "16:17:00" } }),
    fmtClock: P.FMT.clock(new Date(NOW).setHours(16, 17, 0, 0)),
  };
  // the sign-in help with an expired sign-in (G7: the product in its sentences)
  P.S.data = { state: stateWith({ status: "stale", status_detail: "x", detail: { code: "refused", values: { http: 403, advice: "login" } },
    signin_refused: 403 }) };
  out.codes.help = P.statusBanner();
  // exit codes and statuses go in as written (G8)
  out.codes.written = {
    exit: P.noteLine({ text: "exit code -1073741819", code: "ran_exit", values: { code: -1073741819 } }).html,
    http: html(P.detailHtml(stateWith({ status: "stale", detail: { code: "refused", values: { http: 403, advice: "login" } } }))),
    renew: html(P.detailHtml(stateWith({ status: "stale", detail: { code: "refused", values: { http: 401, advice: "renew" } } }))),
    supporters: html(P.supportersReason({ error: "HTTPError: HTTP Error 404: Not Found", code: "http", values: { status: 4040 } })),
  };
  // the supporters list's failures: each code Python sends (the record holds three), and the answers the page cannot word
  const failure = (code, values) => html(P.supportersReason({ supporters: [], error: "SomeError: as Python said it", code, values }));
  out.codes.supporters = {
    timed_out: failure("timed_out", {}), unreachable: failure("unreachable", {}), http: failure("http", { status: 503 }),
    too_large: failure("too_large", {}), not_understood: failure("not_understood", {}), failed: failure("failed", {}),
    noCode: failure(undefined, {}), unknownCode: failure("solar_flare", {}), httpNoStatus: failure("http", {}),
  };
  return out;
}

// A French page whose catalog lacks the report ids' words: the rows that use them show English's, marked lang="en" (code
// finding 1 of #102's review), and charts.js writes that mark on the label
const BARE_KEYS = ["cost.breakdown.other", "cost.breakdown.temp", "cost.breakdown.unknown", "efficiency.effort.default"];
function readBare() {
  const strings = Object.assign({}, ENGLISH);
  BARE_KEYS.forEach((key) => { delete strings[key]; });
  const { P, box } = load("fr", strings);
  const reports = [];
  const effort = [];
  for (const c of ANSWERS.cases) {
    if (c.kind === "report" && c.part === "by_folder") {
      reports.push(...P.breakdownList(c.answer.slice(0, 11).concat(c.answer.slice(-1)), "folder", "folder").list);
    } else if (c.kind === "report" && c.part === "effort") {
      effort.push(...P.effortRows(c.answer));
    }
  }
  // a model row with no name: the page's "(unknown)"
  reports.push(...P.breakdownList([{ model: null, cost_usd: 1, share: 0.1, requests: 1, tokens: 5 }], "model", "model").list);
  const rows = reports.concat(effort);
  return { rows: rows.map((r) => ({ label: r.label, name: r.name, lang: r.lang || null })),
    chart: box.MonitorCharts.hbars(rows, { width: 400, label: "bars" }) };
}

(async () => {
  const out = {};
  for (const name of Object.keys(CATALOGS)) {
    out[name] = await readAll(name);
  }
  out.bare = readBare();
  process.stdout.write(JSON.stringify(out));
})().catch((e) => {
  process.stderr.write(String(e && e.stack || e));
  process.exit(1);
});
