"use strict";
/* Python's words on the page in other languages (#102): runs the dashboard's real scripts (formats.js, charts.js, app.js) under
 * node, the way tests/webui_checks.js does, and gives every answer of tests/python_words.py (its --answers file) to the part of
 * the page that reads it, on a page in each of these catalogs, printing what the page makes of it as one JSON object:
 *
 *   en      the English page (the shipped en.json)
 *   fr      a French page whose catalog is en.json's own values (so a line worded from its code reads as Python's English)
 *   pseudo  the pseudo-locale, as i18n.pseudo_catalog makes it (the test passes it in a file)
 *
 * French and the pseudo-locale write numbers in fr-FR's format, so a code that went in as a number would show it.
 * tests/test_webui.py starts this with `node tests/python_words_checks.js <webui folder> <answers.json> <pseudo.json>` and
 * asserts on the result. Nothing here needs a browser, a window, the network or a timer; every input is made up.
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

function load(name) {
  const { catalog, locale } = CATALOGS[name];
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
  return box.__USAGE_MONITOR_TEST__.api;
}

const SETUP_FIELDS = ["reason", "errors", "warnings", "changed", "unchanged"];
const linesOf = (answer) => SETUP_FIELDS.flatMap((field) => {
  const value = answer[field];
  return (Array.isArray(value) ? value : value ? [value] : []).map((line, i) => ({ field, i, line }));
});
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

function readAll(name) {
  const P = load(name);
  const out = { setup: [], http: [], export: [], detail: [], supporters: [], over: [], themes: [], reports: [], codes: {} };
  for (const c of ANSWERS.cases) {
    const a = c.answer;
    if (c.kind === "setup-status" || c.kind === "setup" || c.kind === "uninstall") {
      linesOf(a).forEach(({ field, i, line }) => {
        out.setup.push({ case: c.name, field, i, code: line && typeof line === "object" ? line.code : null, text: P.noteText(line),
          html: P.noteLine(line).html });
      });
      if (c.kind === "setup") {
        out.setup.push({ case: c.name, field: "card", html: P.guardResultHtml(a) });
      }
    } else if (c.kind === "http" && c.type === "json") {
      const res = { ok: false, status: c.status, data: a };
      const e = { status: c.status, sent: a.error || "", code: a.code || "", error: a.error || "" };
      const op = /^POST \/api\/update\/(check|apply|skip)$/.exec(c.route);
      out.http.push({ case: c.name, code: a.code, text: a.error, html: P.failReason(res).html, worded: html(P.serverReason(a)),
        stat: P.statReason(e), statHtml: P.statReasonHtml(e).html,
        update: op ? P.updateRefusal(op[1] === "apply" ? "install" : op[1], res) : null });
    } else if (c.kind === "export" && a.error) {
      out.export.push({ case: c.name, code: a.code, text: a.error, html: html(P.exportReason(a, P.tLang("history.export.failed"))) });
    } else if (c.kind === "detail") {
      const s = stateWith({ status: a.status, status_detail: a.status_detail, detail: a.detail, signin_refused: a.signin_refused });
      P.S.data = { state: s };
      out.detail.push({ case: c.name, code: a.detail.code, text: a.status_detail, next: !!(a.detail.values || {}).next_try,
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
        out.reports.push({ part: c.part, id: rows[i][key], given: rows[i].name, label: item.label, tip: item.tip, name: item.name });
      });
    } else if (c.kind === "themes") {
      a.themes.forEach((t) => {
        const line = P.taglineLine(t);
        out.themes.push({ id: t.id, text: t.tagline, html: line.html, lang: line.lang });
      });
      // a theme the catalog does not know, and a shipped one whose tagline the monitor gave otherwise: its English, as before
      out.themes.push(Object.assign({ id: "made-up" }, P.taglineLine({ id: "made-up", tagline: "A made-up look.", variants: [] })));
      out.themes.push(Object.assign({ id: "gates-other" }, P.taglineLine({ id: "gates", tagline: "Fluent surfaces.", variants: [] })));
    }
  }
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
  return out;
}

const out = {};
for (const name of Object.keys(CATALOGS)) {
  out[name] = readAll(name);
}
process.stdout.write(JSON.stringify(out));
