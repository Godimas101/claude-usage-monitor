"use strict";
/* Runs the dashboard's real scripts (formats.js, charts.js, app.js) under node and prints what they do as one JSON
 * object.
 *
 * tests/test_webui.py starts this with `node tests/webui_checks.js <webui folder>` and asserts on the result.
 * app.js is loaded in a vm context with a small fake DOM and window.__USAGE_MONITOR_TEST__ set, so it hands back its
 * helpers (see the test hook at the end of app.js) instead of starting the page. Nothing here needs a browser,
 * a window, the network or a timer, and nothing in it reads or prints a user's data: every input is made up.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const webui = process.argv[2];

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

// A stand-in for the browser's text measure: every character is this many px wide (a proportional font is narrower
// than the 7.9 px charts.js assumes without a page to ask). Tests change it between measurements.
let pxPerChar = 6;

function svgElement(tag) {
  const el = element(tag);
  el.parentNode = null;
  el.appendChild = (child) => { child.parentNode = el; return child; };
  el.getComputedTextLength = () => String(el.textContent).length * pxPerChar;
  return el;
}

// The catalog the server builds from en.json (#87; i18n.page_script). Every page here gets it, as in the app, unless a
// check gives another one, or none.
const EN_CATALOG = (() => {
  const data = JSON.parse(fs.readFileSync(path.join(webui, "i18n", "en.json"), "utf8"));
  const fallback = {};
  for (const key of Object.keys(data)) {
    if (!key.startsWith("_")) {
      fallback[key] = data[key];
    }
  }
  return { language: "en", strings: {}, fallback };
})();

function load(query, globals) {
  const elements = {};
  const doc = {
    readyState: "complete", visibilityState: "visible", documentElement: element("html"), head: element("head"),
    body: svgElement("body"), querySelector: query || (() => null), querySelectorAll: () => [],
    getElementById: (id) => elements[id] || null, createElement: (tag) => element(tag),
    createElementNS: (_ns, tag) => svgElement(tag), addEventListener() {},
  };
  const box = { console, document: doc, __USAGE_MONITOR_TEST__: {} };
  box.window = box;
  box.location = { hash: "" };
  box.matchMedia = () => ({ matches: false });
  box.getComputedStyle = () => ({ getPropertyValue: () => "" });
  box.requestAnimationFrame = () => 0;
  box.setInterval = () => 0;
  box.setTimeout = () => 0;
  box.addEventListener = () => {};
  box.fetch = () => { throw new Error("no network in the script tests"); };
  box.MonitorI18n = EN_CATALOG;                    // what /static/i18n/en.js sets before app.js runs (#87)
  Object.assign(box, globals || {});               // what the page's other scripts set first: another catalog, or none
  vm.createContext(box);
  for (const name of ["formats.js", "charts.js", "app.js"]) {
    vm.runInContext(fs.readFileSync(path.join(webui, name), "utf8"), box, { filename: name });
  }
  return { api: box.__USAGE_MONITOR_TEST__.api, charts: box.MonitorCharts, elements, box };
}

const out = {};
// node's ICU and CLDR: test_webui.py keys a figure by the CLDR version that writes it, where versions differ.
out.versions = { node: process.version, icu: process.versions.icu, cldr: process.versions.cldr };
const { api, charts, elements, box } = load();
const S = api.S;
const NOW = Date.UTC(2026, 9, 21, 16, 12);

function reset() {
  S.data = null; S.stats = {}; S.settings = {}; S.linkOk = null;
}

// ── a theme's stylesheet that is not there (its file landed first, #75) or does not load: applyTheme asks for Nostromo's ──
{
  const L = load();
  const link = element("theme-css");
  const root = L.box.document.documentElement;
  const asked = [], scripts = [], vars = {};
  const keep = link.setAttribute;
  link.setAttribute = (k, v) => { if (k === "href") { asked.push(v); } keep(k, v); };
  L.elements["theme-css"] = link;
  root.style = { setProperty: (k, v) => { vars[k] = v; }, removeProperty: (k) => { delete vars[k]; } };
  L.box.document.head.appendChild = (script) => { scripts.push(script.src); };
  const apply = (id, css, tokens) => {
    L.api.applyTheme({ id, name: id, variant: "v", mode: "dark", css_vars: tokens, assets: { css, js: false } });
    return { asked: asked.splice(0), theme: root.getAttribute("data-theme"), vars: { ...vars } };
  };
  out.themeSheets = { without: apply("overseer", false, { "--accent": "#14ff17", "--screen-hi": "#2c5f2b" }) };
  out.themeSheets.variant = apply("overseer", false, { "--accent": "#83a3ee" });         // another variant: no second request
  out.themeSheets.own = apply("gates", true, { "--accent": "#60cdff" });
  link.onerror();
  out.themeSheets.failed = { asked: asked.splice(0), again: link.onerror };
  out.themeSheets.scripts = scripts;
}
// the stylesheet the page opened with (the server's link, its data-theme set) did not load (#82): Nostromo's stands in at
// start-up, as for a theme chosen later. A load that failed leaves no sheet, or, in Chromium (measured), a sheet with no rules
// (an error answer) or one whose rules may not be read (no answer). A sheet that loaded, one the page cannot tell (no sheet
// property), one that is Nostromo's already, and a page with no link are left alone. Each: [href, data-theme, onload] after
{
  const rescue = (sheet, href) => {
    const L = load();
    const link = element("theme-css");
    link.setAttribute("href", href);
    link.setAttribute("data-theme", "overseer");
    if (sheet !== undefined) { link.sheet = sheet; }
    L.elements["theme-css"] = link;
    L.api.rescueThemeCss();
    return [link.getAttribute("href"), link.getAttribute("data-theme"), typeof link.onload];
  };
  const own = "/static/themes/overseer.css";
  const unreadable = { get cssRules() { throw new Error("SecurityError: Cannot access rules"); } };
  out.themeSheets.rescue = {
    none: rescue(null, own), empty: rescue({ cssRules: [] }, own), unreadable: rescue(unreadable, own),
    loaded: rescue({ cssRules: { length: 592 } }, own), unknown: rescue(undefined, own), nostromo: rescue(null, "/static/themes/nostromo.css"),
  };
  load().api.rescueThemeCss();
  out.themeSheets.rescue.noLink = "nothing thrown";
}

// ── languages (#87): the catalog, the locale the monitor chose, the Language row, a reload on a change ──────
{
  const catalog = {
    language: "fr",
    strings: { "k.own": "Clé {name}", "k.plural": { one: "{count} session", many: "{count} de sessions", other: "{count} sessions" } },
    fallback: {
      "k.own": "Key {name}", "k.en": "Session <b> & {x}", "k.plural": { one: "{count} session", other: "{count} sessions" },
      "k.enplural": { one: "{count} session", other: "{count} sessions" },
      "settings.language.label": "Language", "settings.language.help": "Help", "settings.language.system": "System default ({language})",
      "settings.language.apply": "Apply",
    },
  };
  const localeMeta = (content) => (sel) => (sel === 'meta[name="monitor-locale"]' ? { getAttribute: (k) => (k === "content" ? content : null) } : null);
  const french = { setting: "fr", language: "fr", system: "tr", format: "fr-CA", clock: 24, offered: ["en", "fr", "tr"] };
  const holder = { select: null };
  const frenchQuery = (sel) => (sel === "#set-language" ? holder.select : localeMeta(JSON.stringify(french))(sel));
  const loaded = load(frenchQuery, { MonitorI18n: catalog });
  const fr = loaded.api;
  out.i18n = {
    own: fr.t("k.own", { name: "x" }), ownLang: fr.tLang("k.own"),
    english: fr.t("k.en", { x: 1 }), englishLang: fr.tLang("k.en"),
    missing: fr.t("no.such.key"), unfilled: fr.t("k.own"),
    html: fr.tHtml("k.en", { x: "<i>" }), htmlMarkup: fr.tHtml("k.own", { name: fr.markup("<code>claude</code>") }),
    htmlForged: fr.tHtml("k.own", { name: { html: "<b>x</b>" } }),       // data shaped like markup is still data
    code: fr.tCode("claude --resume <id>").html, path: fr.tPath("C:\\Users\\t & co").html, name: fr.tName("Opus <4>").html,
    pluralZero: fr.tPlural("k.plural", 0), pluralTwo: fr.tPlural("k.plural", 2), pluralMillion: fr.tPlural("k.plural", 1000000),
    pluralFallbackZero: fr.tPlural("k.enplural", 0),                       // English text, English rules: 0 is other
    row: fr.languageRow(), locale: fr.LOCALE, known: fr.LOCALE_KNOWN, names: fr.LANGUAGE_NAMES,
  };
  // What counts as a change of locale: the language, the format and the clock, nothing else.
  out.i18nChanged = [
    fr.localeChanged({ ...french }), fr.localeChanged(null), fr.localeChanged({}),
    fr.localeChanged({ ...french, language: "en" }), fr.localeChanged({ ...french, format: "fr-FR" }),
    fr.localeChanged({ ...french, clock: 12 }), fr.localeChanged({ ...french, setting: "system", system: "en", offered: ["en"] }),
  ];
  // The list keeps a pick that is not applied yet, and follows a stored change.
  {
    const attrs = { "data-synced": "fr" };
    const select = {
      value: "tr", options: [{ value: "system" }, { value: "en" }, { value: "fr" }, { value: "tr" }],
      getAttribute: (k) => (k in attrs ? attrs[k] : null), setAttribute: (k, v) => { attrs[k] = String(v); },
    };
    const main = { querySelector: (sel) => (sel === "#set-language" ? select : null) };
    fr.S.data = { locale: { ...french } };
    fr.syncLanguage(main);
    const kept = select.value;
    fr.S.data = { locale: { ...french, setting: "system" } };
    fr.syncLanguage(main);
    out.i18nSync = { kept, followed: select.value, synced: attrs["data-synced"] };
  }
  // Apply saves the pick; the next state brings the reload.
  {
    const sent = [];
    loaded.box.fetch = (url, opts) => {
      sent.push({ url, method: opts.method, body: JSON.parse(opts.body) });
      return new Promise(() => {});
    };
    holder.select = { value: "tr" };
    fr.applyLanguage();
    out.i18nApply = sent.splice(0);
    holder.select = { value: "es" };                       // and through the button's click, as the dashboard does it
    fr.settingsClick({ target: { closest: () => ({ hasAttribute: () => false, getAttribute: (n) => (n === "data-action" ? "language-apply" : null) }) } });
    out.i18nApplyClick = sent.splice(0);
  }
  // What a new state does first, on a page that knows its locale: nothing for its own locale or none, a reload for another.
  {
    const page = load(localeMeta(JSON.stringify(french)), { MonitorI18n: catalog });
    let count = 0;
    page.box.location.reload = () => { count += 1; };
    out.i18nLocaleReload = [{ locale: { ...french } }, {}, { locale: null }, { locale: { ...french, clock: 12 } }].map((data) => {
      page.api.S.data = data;
      return [page.api.localeReload(), count];
    });
  }
  // A change of locale reloads the page once.
  const reloads = [];
  loaded.box.location.reload = () => reloads.push("reload");
  fr.S.data = { locale: { ...french, language: "en", format: "en-US", clock: 12 }, settings: {}, theme: null };
  fr.onState();
  fr.onState();
  out.i18nReloads = reloads.length;
  // Never twice in a row for the same locale in a window (its name carries the mark over the reload); never on a page
  // that did not know its own locale.
  const reloadIn = (meta, name) => {
    const page = load(localeMeta(meta), { MonitorI18n: catalog, name });
    let count = 0;
    page.box.location.reload = () => { count += 1; };
    const answered = page.api.reloadForLocale({ language: "en", format: "en-US", clock: 12 });
    return { answered, count, name: page.box.name };
  };
  const first = reloadIn(JSON.stringify(french), "");
  out.i18nMarks = [first, reloadIn(JSON.stringify(french), first.name),
                   reloadIn(JSON.stringify(french), "usage-monitor-locale-reload:fr|fr-FR|24")];
  out.i18nUnknownPage = [reloadIn("{not json", ""), reloadIn("", ""), reloadIn(JSON.stringify({ format: "x" }), "")];
  // A page that arrives in the locale it was reloaded for clears the mark; one that did not keeps it.
  out.i18nArrived = load(localeMeta(JSON.stringify(french)), { MonitorI18n: catalog, name: "usage-monitor-locale-reload:fr|fr-CA|24" }).box.name;
  out.i18nNotArrived = load(localeMeta(JSON.stringify(french)), { MonitorI18n: catalog, name: "usage-monitor-locale-reload:en|en-US|12" }).box.name;
  // A dev instance showing a language that is not offered lists it too.
  out.i18nDevRow = load(localeMeta(JSON.stringify({ setting: "system", language: "fr", system: "en", format: "fr-FR", clock: 24,
                                                     offered: ["en"] })), { MonitorI18n: catalog }).api.languageRow();
  const badMeta = load(localeMeta("{not json")).api;
  out.i18nBadMeta = badMeta.LOCALE;
  out.i18nBadMetaKnown = badMeta.LOCALE_KNOWN;
}
out.i18nEnglishRow = api.languageRow();
out.i18nDefaultLocale = api.LOCALE;
out.i18nDefaultCatalog = api.t("settings.language.label");
out.i18nEnglishHtml = api.tHtml("settings.language.label");
out.i18nNoCatalog = load(null, { MonitorI18n: undefined }).api.t("settings.language.label");
// The page's plural rules, for test_webui.py to hold against i18n.plural_category.
out.i18nPlurals = [];
for (const language of ["en", "fr", "es", "tr"]) {
  for (const n of [0, 1, 1.5, 2, 5, -1, -2, 0.5, 1000000, 2000000, 1000001, Infinity, -Infinity, NaN]) {
    out.i18nPlurals.push([language, String(n), api.pluralCategory(language, n)]);
  }
}

// ── escaping: titles, folder names and labels come from the user's own files ─────────────────────────────
const hostile = "<img src=x onerror=alert(1)> \"quoted\" 'single' & done";
out.esc = api.esc(hostile);
out.escNull = api.esc(null) + "|" + api.esc(undefined) + "|" + api.esc(0);
out.chartLabelMarkup = charts.hbars([{ label: hostile, value: 1, text: "<b>1</b>", tip: hostile }], { width: 400 });
out.sessionsTable = api.sessionsTable([{
  title: hostile, project: "p\"q<", project_name: "<b>name</b>", cost_usd: 1.5, requests: 3,
  models: ["<m>"], prs: 1, subagent_cost_usd: 0.25,
}]);
out.sessionsTableUntitled = api.sessionsTable([{ title: null, project: "p", project_name: "p", cost_usd: 1, requests: 1, models: [], prs: 0, subagent_cost_usd: 0 }]);

// ── heat maps: each says how many columns it has, so the motion layer can wipe it on without reading its cells ──
{
  const day = (i) => { const d = new Date(2026, 9, 22 - 370 + i); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); };
  const days = Array.from({ length: 371 }, (_, i) => ({ date: day(i), value: (i * 37) % 50, tip: "t" }));
  const grid = Array.from({ length: 7 }, (_, r) => Array.from({ length: 24 }, (_, c) => (r * c) % 9));
  const drawn = (svg) => new Set([...svg.matchAll(/ data-c="(\d+)"/g)].map((m) => m[1])).size;       // the columns that hold a cell
  const said = (svg) => { const m = /<svg[^>]* data-cols="(\d+)"/.exec(svg); return m ? Number(m[1]) : null; };
  const calendar = charts.calendar(days, { width: 700, maxCell: 22 });
  const matrix = charts.matrix(grid, { width: 700 });
  out.heatCols = {
    calendar: { said: said(calendar), drawn: drawn(calendar) },
    matrix: { said: said(matrix), drawn: drawn(matrix) },
    empty: said(charts.calendar([], {})),                                             // nothing to draw, nothing to say
    other: [said(charts.hbars([{ label: "a", value: 1, text: "1" }], { width: 400 })), said(charts.columns([1, 2, 3], { width: 300, height: 100 }))],
  };
}

// ── chart labels: cut to the measured width, in the middle, so the end that tells names apart stays ──────────
function labelsOf(rows, width, opts) {
  const svg = charts.hbars(rows.map((l, i) => ({ label: l, value: 10 - i, text: "$20.31 · 52%" })), Object.assign({ width }, opts || {}));
  return [...svg.matchAll(/<text class="mon-t" x="0" y="[\d.]+">([^<]*)<\/text>/g)].map((m) => m[1]);
}
const folders = ["se-infolcd-apex-advanced", "se-infolcd-apex-update", "se-infolcd-apex-server", "SpaceEngineersModSDK", "claude-usage-monitor", "x"];
out.labels = {};
for (const per of [6, 7.9, 9]) {
  pxPerChar = per;
  charts.refresh();
  out.labels[per] = labelsOf(folders, 406);
}
pxPerChar = 6;
charts.refresh();
out.labelsNarrow = labelsOf(folders, 300);
// the bar takes what the label column and the value text leave; the value text is measured, not assumed
const barWidth = () => +charts.hbars([{ label: "a", value: 1, text: "$20.31 · 52%" }], { width: 406, valueWidth: 0 })
  .match(/<rect class="mon-track" x="[\d.]+" y="[\d.]+" width="([\d.]+)"/)[1];
out.barWidth = { six: barWidth() };           // 12 characters of 6 px: the 84 px default is wider than the text
pxPerChar = 10;
out.barWidthStale = barWidth();               // answers are kept until refresh() ...
charts.refresh();
out.barWidthWide = barWidth();                // ... and asked again after it: 12 characters of 10 px
pxPerChar = 6;
charts.refresh();

// ── number formats ────────────────────────────────────────────────────────────────────────────────────────
out.fmtRate = [api.fmtRate(0.87), api.fmtRate(0), api.fmtRate(1), api.fmtRate(null), api.fmtRate(0.8765, 2)];
out.fmtPct = [api.fmtPct(12.4), api.fmtPct(12.6), api.fmtPct(12.345, 1), api.fmtPct(null)];

// ── pace: the band is the one the widgets use ─────────────────────────────────────────────────────────────
function paceAt(delta) {
  const span = 7 * 24 * 3600 * 1000;
  const limit = { percent: 50 + delta, resets_at: new Date(NOW + span / 2).toISOString(), window_seconds: 7 * 24 * 3600 };
  const p = api.paceOf(limit, NOW);
  return [p.kind, Math.round(p.diff * 100) / 100];
}
out.paceBand = api.PACE_BAND;
out.pace = {};
for (const delta of [-11, -10, -7, 0, 7, 9, 10, 11, 30]) out.pace[delta] = paceAt(delta);

// ── model mix: shares are percentages of cost, 0 to 100 ───────────────────────────────────────────────────
reset();
S.data = { state: { status: "live", plan: { name: "Max 5x", monthly_price_usd: 100 }, windows: {} }, model_names: {} };
S.stats["cost?window=cycle"] = {
  key: "cost?window=cycle", name: "cost", url: "", error: "", status: 200, at: Date.now(), errAt: 0, pending: false, digest: "x",
  data: {
    windows: { cycle: { tokens: { input: 10, output: 20, cache_read: 60, cache_write: 30, thinking: 5 }, cost_usd: 40, nocache_cost_usd: 100 },
               today: { cost_usd: 3 }, week: { cost_usd: 9 } },
    value: { multiplier: 0.4, projected_cycle_cost_usd: 80, cycle_start: "2026-10-01T04:00:00Z", cycle_end: "2026-11-01T04:00:00Z" },
    plan: { name: "Max 5x", price_usd: 100 },
    breakdowns: { by_model: [{ model: "claude-opus-5-5", name: "Opus 5.5", share: 0.75 }, { model: "claude-sonnet-5-5", name: "Sonnet 5.5", share: 0.25 }] },
  },
};
const numbers = api.costNumbers();
out.modelShares = numbers.models.map((m) => m.share);
out.modelMixCard = api.modelMixCard(numbers);
out.cacheHit = numbers.hit;
out.multiplier = numbers.multiplier;

// ── real money keeps its own currency ─────────────────────────────────────────────────────────────────────
function spend(currency) {
  return api.spendCardBody({ enabled: true, used: 12.5, limit: 50, percent: 25, currency });
}
out.spend = { EUR: spend("EUR"), GBP: spend("GBP"), USD: spend("USD"), none: spend(null), lower: spend("eur"), bad: spend("EURO"), jpy: spend("JPY") };
out.fmtMoney = [api.fmtMoney(1234.5, "EUR"), api.fmtMoney(null, "EUR"), api.fmtMoney(0, "USD")];
out.fmtUsdUnchanged = [api.fmtUsd(12.5), api.fmtUsd(1234.5)];

// ── formats (#91): formats.js on its own, in English, the pseudo-locale and the languages' format tags ─────────
{
  const source = fs.readFileSync(path.join(webui, "formats.js"), "utf8");
  // formats.js in a context of its own; meta is the monitor-locale meta's content (none: no meta, undefined: no page).
  const formatsIn = (meta) => {
    const b = {};
    if (meta !== undefined) {
      const found = meta === null ? null : { getAttribute: (k) => (k === "content" ? meta : null) };
      b.document = { querySelector: (sel) => (sel === 'meta[name="monitor-locale"]' ? found : null) };
    }
    b.window = b;
    vm.createContext(b);
    vm.runInContext(source, b, { filename: "formats.js" });
    return b.MonitorFormats;
  };
  const M = formatsIn(undefined);
  const of = (language, format) => M.make({ setting: "system", language, system: "en", format, clock: 24, offered: ["en"] });
  const sample = (F) => ({
    tag: F.tag, english: F.english, signs: [F.group, F.decimal],
    number: [F.number("1234.5"), F.number("1234.5", { group: false }), F.number(1234.5), F.number(1234.5, { digits: 2 }),
      F.number(-0), F.number("-0.0"), F.number("x"), F.number("1234"), F.number("12345")],
    percent: [F.percent("34"), F.percent("33.5"), F.percent("-34"), F.percent("34", { tight: true })],
    parts: [F.percentParts("34"), F.percentParts("-34"), F.percentParts("34", { tight: true })],
    usd: [F.usd("5.96"), F.usd("-5.96"), F.usd("1235"), F.usd(1234.5, { digits: 2 }), F.usd(-1234.5, { digits: 0 }),
      F.usd("1.2", { scale: 3 }), F.usd("-1.2", { scale: 3 }), F.usd("5.96", { tight: true }),
      F.usd("1.2", { scale: 3, tight: true })],
    money: [F.money(5.96, "USD"), F.money(5.96, "EUR"), F.money(5.96, "EURO"), F.money(1234.5, "USD")],
    compact: [F.compact("1.5", 3), F.compact("1.5", 6), F.compact("-1.5", 3)],
  });
  out.formats = {};
  for (const [name, language, format] of [["en", "en", "en-US"], ["pseudo", "pseudo", "en-US"], ["frFR", "fr", "fr-FR"],
    ["frCA", "fr", "fr-CA"], ["frCH", "fr", "fr-CH"], ["esES", "es", "es-ES"], ["esMX", "es", "es-MX"],
    ["trTR", "tr", "tr-TR"]]) {
    out.formats[name] = sample(of(language, format));
  }
  // The tag Intl gets: the format tag of the same language, else the language's base; English for anything else.
  out.formatsTags = [of("fr", "en-US").tag, of("fr", "").tag, of("fr", "fr_CA").tag, of("tr", "not a tag").tag,
    of("es", "es-419").tag, of("de", "de-DE").tag, of("en", "fr-FR").tag, M.make(null).tag, M.make("fr").tag,
    M.make({ language: 7 }).tag];
  // active(): the page's own formats, from the monitor-locale meta; English without one or with one it cannot read.
  out.formatsActive = [JSON.stringify({ language: "tr", format: "tr-TR", clock: 24 }), null, "{not json", "",
    JSON.stringify({ format: "fr-FR" }), undefined].map((meta) => {
    const formats = formatsIn(meta);
    const active = formats.active();
    return [active.tag, active.percent("34"), formats.active() === active];
  });
}

// ── the page's figures in the locale (#91): numbers, percents, money, compact figures, the odometer ──────────
{
  const localeMeta = (locale) => (sel) => (sel === 'meta[name="monitor-locale"]'
    ? { getAttribute: (k) => (k === "content" ? JSON.stringify(locale) : null) } : null);
  const pageIn = (language, format) => load(localeMeta({ setting: "system", language, system: language, format,
    clock: 24, offered: ["en", language] })).api;
  const odometer = (html) => [(html.match(/aria-label="([^"]*)"/) || [])[1],
    Array.from(html.matchAll(/data-d="([^"]*)"|<span class="nm-od-sep"[^>]*>([^<]*)</g), (m) => (m[1] !== undefined ? m[1] : m[2])).join(""),
    (html.match(/class="nm-od-sep"/g) || []).length];
  const figures = (a) => {
    a.S.nextCharts = {};
    a.pacingChart({ window_start: "2026-10-15T16:00:00Z", resets_at: "2026-10-22T16:00:00Z", percent: 40, verdict: "AHEAD",
      points: [["2026-10-16T16:00:00Z", 10], ["2026-10-20T16:00:00Z", 133.3]] }, "weekly", NOW, "d", false);
    const ticks = Object.keys(a.S.nextCharts).map((id) => Array.from(String(a.S.nextCharts[id].build(500))
      .matchAll(/<text[^>]*>([^<]*%[^<]*)<\/text>/g), (m) => m[1]))[0];
    return {
      percent: [a.fmtPct(33.5, 1), a.fmtPct(34), a.fmtRate(0.335), a.pctWords(34.5), a.fmtPct(-0.4)],
      usd: [a.fmtUsd(5.96), a.fmtUsd(-5.96), a.fmtUsd(1234.5), a.fmtUsdExact(1234.5), a.fmtUsdShort(1234.5),
        a.fmtPlanPrice(100), a.fmtPlanPrice(17.5)],
      tile: [a.fmtUsdTile(5.96), a.fmtUsdTile(-5.96), a.fmtUsdTile(123), a.fmtUsdTile(1234.5), a.fmtUsdTile(1234567)],
      hero: [a.fmtUsdHero(5.96), a.fmtUsdHero(1234.5), a.fmtUsdHero(12345), a.fmtUsdHero(1234567)],
      money: [a.fmtMoney(5.96, "usd"), a.fmtMoney(5.96, "EUR"), a.fmtMoney(5.96, "EURO")],
      count: [a.fmtCount(1500), a.fmtCount(1.5e6), a.fmtCount(999), a.fmtInt(1234), a.fmtInt(12345), a.fmtMult(6.04),
        a.fmtCompare(1234.5), a.fmtCompare(12.34), a.signed(-3.25, 1), a.plural(1234, "request")],
      prose: [a.weeklyStory({ verdict: "AHEAD", pace_delta_pp: 12.345 }).text,
        a.weeklyForecast({ percent: 40, projected_end_pct: 33.3, daily_budget_pct: 14.28 }),
        (a.efficiencyCard({ hit: 0.3345, thinking: 0.125, saved: 5.96, loaded: true }).match(/class="nm-big m">([^<]*)</) || [])[1],
        a.comparisonList({ comparisons: [{ key: "page_stack_m", value: 1234.5 }] })[0].n],
      ticks: ticks,
      odometer: [odometer(a.odometerHTML(1234567, false)), odometer(a.odometerHTML(null, true))],
    };
  };
  out.pageFormats = {};
  for (const [name, language, format] of [["frFR", "fr", "fr-FR"], ["frCA", "fr", "fr-CA"], ["esES", "es", "es-ES"],
    ["esMX", "es", "es-MX"], ["trTR", "tr", "tr-TR"], ["pseudo", "pseudo", "en-US"], ["en", "en", "en-US"]]) {
    out.pageFormats[name] = figures(pageIn(language, format));
  }
  // The money boxes sized for English's figures (fmtUsdTile, fmtUsdHero), at the amounts where English's own figure has
  // six characters at most, in every format tag the test names (tests/budgets.py's PAGE_MONEY is held to these).
  const TILE_AT = [0, 5.96, 99.99, 100, 999, 1000, 9949, 99949, 1e6, 99.94e6, -9.99, -100, -999, -1000, -9949, -1e6, -9.94e6];
  const HERO_AT = [0, 5.96, 99.99, 100, 999, 9999, 10000, 99949, 1e6, 99.94e6, -9.99, -100, -999];
  const tags = process.argv[3] ? JSON.parse(process.argv[3]) : ["fr-FR", "es-ES", "tr-TR"];
  const english = pageIn("en", "en-US");
  out.pageMoney = { english: TILE_AT.map(english.fmtUsdTile).concat(HERO_AT.map(english.fmtUsdHero)), tags: {} };
  for (const tag of tags) {
    const a = pageIn(tag.split("-")[0], tag);
    out.pageMoney.tags[tag] = TILE_AT.map(a.fmtUsdTile).concat(HERO_AT.map(a.fmtUsdHero));
  }
}

// ── the page's dates, times, durations, lists and case in the locale (#91, steps 2.3 to 2.7) ─────────────────
{
  const localeMeta = (locale) => (sel) => (sel === 'meta[name="monitor-locale"]'
    ? { getAttribute: (k) => (k === "content" ? JSON.stringify(locale) : null) } : null);
  const pageIn = (language, format, clock) => load(localeMeta({ setting: "system", language, system: language, format,
    clock, offered: ["en", language] }));
  // Local wall times, so the answers do not depend on the zone the test runs in: today at 16:12 and 9:05 (a same-day clock
  // has no weekday), and Saturday 2026-10-24 at 16:12.
  const todayAt = (h, m) => { const d = new Date(); d.setHours(h, m, 0, 0); return d.getTime(); };
  const SAT = new Date(2026, 9, 24, 16, 12).getTime();
  const texts = (svg) => Array.from(String(svg).matchAll(/<text[^>]*>([^<]*)<\/text>/g), (m) => m[1]);
  const dates = (page) => {
    const a = page.api;
    const days = [];
    for (let i = 0; i < 120; i++) {
      const d = new Date(2026, 0, 1 + i);
      days.push({ date: d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"), value: i % 5, tip: "t" });
    }
    return {
      constants: { DAYS: a.DAYS, WEEKDAYS_MON: a.WEEKDAYS_MON, MONTHS: a.MONTHS },
      clock: [a.clockText(todayAt(16, 12)), a.clockText(todayAt(9, 5)), a.clockText(SAT)],
      stamp: a.stampText(SAT), day: [a.dayText("2026-10-24"), a.dayText("2026-10-24", true)], date: a.dateText(SAT),
      hour: [a.hourText(new Date(2026, 9, 24, 16).getTime()), a.hourText(new Date(2026, 9, 24, 9).getTime())],
      range: a.rangeText("2026-04-01T12:00:00", "2026-10-24T12:00:00"), hourRange: a.hourRange(16),
      labels: [a.dayLabel("2026-04-09"), a.monthLabel("2026-10"), a.monthLabel("2027-01")],
      calendar: texts(page.charts.calendar(days, { width: 1000, maxCell: 22, legend: ["LESS", "MORE"] })).filter((t) => !/^(LESS|MORE)$/.test(t)),
      remain: [a.fmtRemain(183600000), a.fmtRemain(172800000), a.fmtRemain(12420000), a.fmtRemain(3600000), a.fmtRemain(1620000),
        a.fmtRemain(30000)],
      age: [0, 12000, 180000, 3600000, 10800000, 172800000].map((ms) => [a.ageWords(a.fmtAge(ms), a.AGE_UNIT),
        a.ageWords(a.fmtAge(ms), a.AGE_UNIT_IN_SENTENCE)]),
      list: [a.listWords([]), a.listWords(["A"]), a.listWords(["A", "B"]), a.listWords(["A", "B", "C"])],
      plural: [a.plural(1, "session"), a.plural(1234, "request")],
      // a name in capitals (the model mix, the surfaces), and English words as lines of their language (#100: the guard's rows, a
      // failure's reason)
      named: [(a.modelMixCard({ models: [{ id: "claude-haiku-4-5", name: "Haiku 4.5", share: 50 }], loaded: true })
        .match(/<span class="k"[^>]*>([^<]*)</) || [])[1],
        (a.surfaceCard({ breakdown: [{ key: "chrome", name: "Claude in Chrome", percent: 50 }] }).match(/<span class="k">([^<]*)</) || [])[1]],
      english: [a.whoLine("4:07 PM", { main: false, agents: 2 }), a.workLine({ teammate: 2 }),
        a.failReason({ ok: false, data: { error: "signing is missing" } }).html],
    };
  };
  out.pageDates = {};
  for (const [name, language, format, clock] of [["en", "en", "en-US", 12], ["pseudo", "pseudo", "en-US", 12],
    ["frFR", "fr", "fr-FR", 24], ["frFR12", "fr", "fr-FR", 12], ["frCA", "fr", "fr-CA", 24], ["esES", "es", "es-ES", 24],
    ["esMX12", "es", "es-MX", 12], ["trTR", "tr", "tr-TR", 24], ["trTR12", "tr", "tr-TR", 12]]) {
    out.pageDates[name] = dates(pageIn(language, format, clock));
  }
  // charts.js without the formats layer (a page that has none) keeps English's names
  {
    const b = { document: { getElementById: () => ({}) } };            // its style is there; no text to measure
    b.window = b;
    vm.createContext(b);
    vm.runInContext(fs.readFileSync(path.join(webui, "charts.js"), "utf8"), b, { filename: "charts.js" });
    const days = [];
    for (let i = 0; i < 90; i++) {
      const d = new Date(2026, 11, 1 + i);
      days.push({ date: d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"), value: 1, tip: "t" });
    }
    out.chartsAlone = texts(b.MonitorCharts.calendar(days, { width: 1000, maxCell: 22, legend: ["LESS", "MORE"] }));
  }
  // formats.js's own case rules, by a language or a tag; English has no duration of its own (it throws, as formats.py's)
  {
    const F = pageIn("tr", "tr-TR", 24).box.MonitorFormats;
    const tr = F.make({ language: "tr", format: "tr-TR", clock: 24 });
    const en = F.make({ language: "en", format: "en-US", clock: 12 });
    let threw = null;
    try {
      en.duration([[1, "h"]]);
    } catch (e) {
      threw = e.message;
    }
    out.formatsCase = {
      tr: [tr.upper("istanbul \u0131l\u0131k"), tr.lower("\u0130STANBUL ILIK"), tr.lower("I\u0307"), tr.upper("i", "en"), tr.lower("I", "en")],
      en: [en.upper("i"), en.upper("i", "tr-TR"), en.upper("i", "az"), en.lower("I", "tr_TR"), en.lower("\u0130")],
      hours: [tr.hours, en.hours, F.make({ language: "fr", format: "fr-FR", clock: 12 }).hours, F.make({ language: "fr", format: "fr-FR" }).hours,
        F.make({ language: "pseudo", format: "en-US", clock: 24 }).hours],
      englishDuration: threw,
    };
  }
}

// ── #91's review: billions, other currencies, the alert levels, the pending money notes, the month labels ───
{
  const meta = (locale) => ({ getAttribute: (k) => (k === "content" ? JSON.stringify(locale) : null) });
  // A page in a format tag; input stands for the alert level field (#alert-add) the Settings page has.
  const pageIn = (tag, input) => {
    const found = meta({ setting: "system", language: tag.split("-")[0], system: tag.split("-")[0], format: tag, clock: 24,
      offered: ["en", tag.split("-")[0]] });
    return load((sel) => (sel === 'meta[name="monitor-locale"]' ? found : sel === "#alert-add" ? input || null : null));
  };
  const TAGS = ["en-US", "fr-FR", "fr-CA", "es-ES", "es-MX", "es-US", "tr-TR"];
  out.review = { billions: {}, money: {}, levels: {}, pending: {}, months: {} };
  const MONTHS_OF = (year) => Array.from({ length: 12 }, (_, i) => year + "-" + String(i + 1).padStart(2, "0"));
  const labelsIn = (svg) => [...String(svg).matchAll(/<text class="mon-t" x="0" y="[\d.]+">([^<]*)<\/text>/g)].map((m) => m[1]);
  for (const tag of TAGS) {
    const input = { value: "80" };
    const page = pageIn(tag, input);
    const a = page.api;
    // a count in the billions: Spanish writes it in millions ("2254 M"), with the digits of the unrounded count
    out.review.billions[tag] = [2.254e9, 9.995e9, 1.5e9, 1.25e10, -2.254e9].map(a.fmtCount);
    // real money in another currency is written with its code, never with the plain "$" of the US-dollar figures
    out.review.money[tag] = [a.fmtMoney(5.96, "cad"), a.fmtMoney(5.96, "MXN"), a.fmtMoney(-1234.5, "EUR"), a.fmtUsd(5.96)];
    // the alert levels' chips and the error for a level that is set already
    a.S.settings = { alert_thresholds: [80, 50], alerts_enabled: true };
    const chips = element("alert-chips");
    a.syncAlerts({ querySelector: (sel) => (sel === "#alert-chips" ? chips : null), querySelectorAll: () => [] });
    page.elements["err-alert_thresholds"] = element("err-alert_thresholds");
    a.addLevel();
    out.review.levels[tag] = {
      chips: [...chips.innerHTML.matchAll(/<b>([^<]*)<\/b>/g)].map((m) => m[1]),
      labels: [...chips.innerHTML.matchAll(/aria-label="([^"]*)"/g)].map((m) => m[1]),
      error: page.elements["err-alert_thresholds"].textContent,
    };
    // the money a pending note shows until its figure comes, beside the figure that comes
    a.S.stats = {};
    a.S.nextCharts = {};
    out.review.pending[tag] = [(a.dailyChart(null).match(/<span class="nm-meta-t"[^>]*>([^<]*)</) || [])[1],
      (a.costToolbar("week", null, false).match(/<span class="nm-toolbar-n"[^>]*>([^<]*)</) || [])[1],
      (a.costToolbar("week", 123.45, false).match(/<span class="nm-toolbar-n"[^>]*>([^<]*)</) || [])[1]];
    // the month-by-month chart's labels, measured with charts.js's own estimate (7.9 px a character, wider than the
    // themes' fonts): none is cut, and English's label column stays 64 px
    pxPerChar = 7.9;
    page.charts.refresh();
    a.S.nextCharts = {};
    const monthly = MONTHS_OF(2026).map((month, i) => ({ month, cost_usd: 100 + i, multiplier: 1.5, requests: 10, tokens: 1e6 }));
    a.monthlyCard({ monthly }, { digest: "d" });
    const built = Object.keys(a.S.nextCharts).map((id) => a.S.nextCharts[id].build(500))[0];
    const rows = monthly.map((m) => ({ label: a.monthLabel(m.month), value: m.cost_usd, text: "x" }));
    out.review.months[tag] = { labels: labelsIn(built), full: rows.map((r) => r.label),
      bars: (String(built).match(/<rect class="mon-(?:track|mark)[^"]*" x="([\d.]+)"/) || [])[1],
      plain: (page.charts.hbars(rows, { width: 500, labelWidth: 64 })
        .match(/<rect class="mon-(?:track|mark)[^"]*" x="([\d.]+)"/) || [])[1] };
    pxPerChar = 6;
    page.charts.refresh();
  }
}

// ── the plan multiple: a cell a month, or a month per N cells beyond 24 ───────────────────────────────────
function cells(ratio) {
  const html = api.ratioCells(ratio, "r");
  return {
    count: (html.match(/<i/g) || []).length, on: (html.match(/<i class="on">/g) || []).length,
    part: (html.match(/<i class="part" style="--f:(\d+)%"/) || [])[1] || null, label: html.match(/aria-label="([^"]*)"/)[1],
    scale: api.ratioScale(ratio), note: api.ratioNote(ratio, "Pro"),
  };
}
out.ratio = {};
for (const r of [0, 0.01, 1, 2.3, 23.5, 24, 24.5, 28.15, 30.5, 48, 100, 1000]) out.ratio[r] = cells(r);

// ── data health: the link is "ok" only while it is live ──────────────────────────────────────────────────
const statuses = ["live", "loading", "stale", "offline", "rate_limited", "no_credentials", "paused"];
out.link = {};
for (const status of statuses) {
  reset();
  elements.health = element("health");
  S.data = { state: { status, ingest: { running: false, files_done: 1, files_total: 1 }, unpriced_models: [] } };
  api.renderHealth();
  out.link[status] = (elements.health.innerHTML.match(/<span>Link<\/span><b class="([^"]*)"/) || [])[1] || null;
}
reset();
elements.health = element("health");
S.data = { state: { status: "live", ingest: null, unpriced_models: [] } };
S.linkOk = false;
api.renderHealth();
out.link.nolink = (elements.health.innerHTML.match(/<span>Link<\/span><b class="([^"]*)"/) || [])[1] || null;
reset();
elements.health = element("health");
api.renderHealth();
out.link.nostate = (elements.health.innerHTML.match(/<span>Link<\/span><b class="([^"]*)"/) || [])[1] || null;

// ── the plan price: the override wins where a price is used, the detected price is still known ───────────
reset();
S.data = { state: { status: "live", plan: { name: "Max 5x", monthly_price_usd: 100, rate_limit_tier: "default_claude_max_5x" }, windows: {}, ingest: null, unpriced_models: [] } };
out.price = { detected: [api.effectivePlanPrice(), api.planFromState().price] };
S.settings = { plan_price_override: 50 };
out.price.override = [api.effectivePlanPrice(), api.planFromState().price];
out.price.overrideFallback = api.costNumbers().price;
out.price.pipeline = api.pipelineCard(S.data.state);
S.settings = { plan_price_override: null };
out.price.cleared = [api.effectivePlanPrice(), api.costNumbers().price];

// ── the time left in a window: a bar for the themes that draw one (Night City's Edgerun) ────────────────────
function remainAt(elapsed, windowSeconds) {
  const span = windowSeconds * 1000;
  const limit = { percent: 20, resets_at: new Date(NOW + span * (1 - elapsed)).toISOString(), window_seconds: windowSeconds };
  return api.remainHTML(api.paceOf(limit, NOW));
}
out.remain = {
  fresh: remainAt(0, 5 * 3600), mid: remainAt(0.25, 5 * 3600), week: remainAt(0.5, 7 * 24 * 3600), done: remainAt(1, 5 * 3600),
  none: api.remainHTML(api.paceOf({ percent: 5, resets_at: null, window_seconds: 5 * 3600 }, NOW)),
  card: api.limitCard({ kind: "session", percent: 13, resets_at: new Date(Date.now() + 3.5 * 3600 * 1000).toISOString(), window_seconds: 5 * 3600 }, {}),
};

// ── a page is never empty: the whole card layout from the first frame, each card marked by how its numbers are doing ────
function modelOf(page) {
  const model = api.buildModel(page);
  const cards = [];
  const walk = (parts) => parts.forEach((p) => { if (p.grid) { walk(p.parts); } else if (p.card) { cards.push({ key: p.key, state: p.state, html: p.html }); } });
  walk(model.cards);
  return { cls: model.cls, top: model.top.map((p) => p.key), cards };
}
// the window toolbar of the Cost and Efficiency pages: a part of the page, not a card
function toolbarOf(page) {
  let html = null;
  const walk = (parts) => parts.forEach((p) => { if (p.grid) { walk(p.parts); } else if (p.key === "toolbar") { html = p.html; } });
  walk(api.buildModel(page).cards);
  return html;
}
const PAGE_LIST = ["overview", "limits", "cost", "efficiency", "history"];
const states = (page) => modelOf(page).cards.map((c) => c.key + ":" + c.state);
out.pageKeys = api.PAGE_KEYS;
reset();                                                      // nothing has arrived: no state, no report
out.empty = {};
for (const page of PAGE_LIST) out.empty[page] = modelOf(page);
// the state has arrived and no report has
const liveLimit = (kind, label, percent, scope) => ({ kind, label, percent, severity: "normal", window_seconds: kind === "session" ? 18000 : 604800, resets_at: new Date(NOW + 3 * 3600 * 1000).toISOString(), scope_model: scope || null, allowance_pct: scope ? 50 : null, used_pct_of_weekly: scope ? 0 : null });
reset();
S.data = { state: { status: "live", plan: { name: "Max 5x", monthly_price_usd: 100 }, windows: {}, ingest: null, unpriced_models: [],
  usage: { limits: [liveLimit("session", "SESSION", 13), liveLimit("weekly_all", "WEEKLY", 2), liveLimit("weekly_scoped", "SCOPED", 0, "Fable")], breakdown: [], spend: null } }, model_names: {} };
out.stateOnly = {};
for (const page of PAGE_LIST) out.stateOnly[page] = states(page);
// ── Part 3 (#90): the scripts read ids, never the words on the page ─────────────────────────────────────────
// Every card names itself by data-card (gates.css picks its icons by it), the Settings and About cards too, and the
// Limits wrapper's two inner sections.
const cardKeyOf = (html) => { const m = /^<\w+[^>]*data-card="([^"]*)"/.exec(html); return m ? m[1] : null; };
const keysIn = (html) => (html.match(/data-card="[^"]*"/g) || []).map((attr) => attr.slice(11, -1));
const pageHtml = (fn) => {
  const main = element("main");
  S.formKey = null;
  try { fn(main); } catch (error) { /* the page asks for the guard once it is written; the fetch is refused here */ }
  return main.innerHTML;
};
reset();
out.cards = {};
for (const page of PAGE_LIST) out.cards[page] = modelOf(page).cards.map((c) => cardKeyOf(c.html));
out.cards.settings = keysIn(pageHtml(api.settingsPage));
out.cards.about = keysIn(pageHtml(api.aboutPage));
reset();
S.noActivity = true;                                                              // no Claude Code activity: the one explanatory card
out.cards.none = modelOf("cost").cards.map((c) => cardKeyOf(c.html));
reset();
S.noActivity = false;
S.data = { state: { status: "live", plan: { name: "Max 5x", monthly_price_usd: 100 }, windows: {}, ingest: null,
  unpriced_models: ["mystery-model"], usage: { limits: [], breakdown: [], spend: null } }, model_names: {} };
out.cards.unpriced = modelOf("cost").cards.map((c) => cardKeyOf(c.html));
reset();
out.tokensTotal = (modelOf("efficiency").cards.filter((c) => c.key === "tokens")[0].html.match(/<tr class="([^"]*)"><th scope="row" class="lead">Total<\/th>/) || [])[1] || null;
out.tokensToday = (modelOf("efficiency").cards.filter((c) => c.key === "tokens")[0].html.match(/is-today/g) || []).length;
S.data = { state: { status: "live", plan: { name: "Max 5x", monthly_price_usd: 100 }, windows: {}, ingest: null, unpriced_models: [],
  usage: { limits: [liveLimit("session", "SESSION", 13), liveLimit("weekly_all", "WEEKLY", 2), liveLimit("weekly_scoped", "SCOPED", 0, "Fable")], breakdown: [], spend: null } }, model_names: {} };
out.cards.limitsInner = keysIn(((modelOf("limits").cards.filter((c) => c.key === "credits-surfaces")[0] || { html: "" }).html).replace(/^<\w+[^>]*>/, ""));
out.cards.limitsKeys = modelOf("limits").cards.map((c) => cardKeyOf(c.html));

// the chips: each names its tone by id (data-tone); the tone table is the status's, not its words
const tagsOf = (html) => html.match(/<span class="nm-chip[^"]*"[^>]*>/g) || [];
const toneOfTag = (tag) => { const m = /data-tone="([^"]*)"/.exec(tag); return m ? m[1] : null; };
out.chipTags = [];
for (const page of ["overview", "limits"]) for (const c of modelOf(page).cards) out.chipTags.push(...tagsOf(c.html));
out.burnTone = {};
for (const velocity of ["IDLE", "SLOW", "NORMAL", "FAST", "VERY FAST", "constructor"]) {
  S.data.state.burn = { velocity, tokens_per_min: 900, usd_per_hour: 1.1 };
  const burn = modelOf("overview").cards.filter((c) => c.key === "burn")[0];
  out.burnTone[velocity] = toneOfTag(tagsOf(burn.html)[0]);
}
out.tones = {
  pace: {
    ahead: api.paceChip({ percent: 13 }, { kind: "ahead" }, false).tone,
    behind: api.paceChip({ percent: 13 }, { kind: "behind" }, false).tone,
    onPace: api.paceChip({ percent: 13 }, { kind: "on_pace" }, false).tone,
    noClock: api.paceChip({ percent: 13 }, { kind: "none" }, false).tone,
    unused: api.paceChip({ percent: 0 }, { kind: "ahead" }, false).tone,
    noDraw: api.paceChip({ percent: 0 }, { kind: "ahead" }, true).tone,
  },
  session: ["LIMITED", "AT_RISK", "SAFE", "IDLE", "UNKNOWN", "constructor"].map((v) => api.sessionStory({ verdict: v, percent: 50, resets_at: null, projected_limit_at: null }).toneId),
  weekly: ["AHEAD", "ON_PACE", "BEHIND", "UNKNOWN", "constructor"].map((v) => api.weeklyStory({ verdict: v, percent: 50, pace_delta_pp: 3 }).toneId),
};
out.paceWords = [api.paceChip({ percent: 13 }, { kind: "ahead" }, false).text, api.paceChip({ percent: 13 }, { kind: "behind" }, false).text,
  api.paceChip({ percent: 0 }, { kind: "ahead" }, true).text];

// the uplink line: its words come from the status code, and the health box shows them
out.uplinkWords = {};
for (const status of ["live", "loading", "stale", "offline", "rate_limited", "no_credentials", "paused", "unknown"]) {
  reset();
  elements.health = element("health");
  S.data = { state: { status, ingest: { running: false, files_done: 1, files_total: 1 }, unpriced_models: [] } };
  api.renderHealth();
  out.uplinkWords[status] = (elements.health.innerHTML.match(/<span>Link<\/span><b class="[^"]*"><i[^>]*><\/i>([^<]*)<\/b>/) || [])[1] || null;
}
reset();
elements.health = element("health");
S.data = { state: { status: "live", ingest: null, unpriced_models: [] } };
S.linkOk = false;
api.renderHealth();
out.uplinkWords.nolink = (elements.health.innerHTML.match(/<span>Link<\/span><b class="[^"]*"><i[^>]*><\/i>([^<]*)<\/b>/) || [])[1] || null;
S.linkOk = null;

// the age: a number and a unit code, written as the badges write it and inside the stale sentence
const AGES = [0, 999, 59000, 60000, 3599000, 3600000, 47 * 3600000, 48 * 3600000, 4 * 86400000];
out.age = AGES.map((ms) => ({ badge: api.ageWords(api.fmtAge(ms), api.AGE_UNIT), sentence: api.ageWords(api.fmtAge(ms), api.AGE_UNIT_IN_SENTENCE) }));
out.ageNone = api.ageWords(api.fmtAge(null), api.AGE_UNIT);
out.staleBanner = api.staleBanner([{ data: { x: 1 }, error: "HTTP 500", status: 500, at: Date.now() - 180000 }]);

// scoped limits: the row is matched by kind and model, so two limits with one label keep their own rows
const scopedRows = [
  { label: "SCOPED", kind: "weekly_scoped", scope_model: "Opus", percent: 90 },
  { label: "SCOPED", kind: "weekly_scoped", scope_model: "Fable", percent: 10 },
];
out.scoped = {
  fable: api.matchScoped(scopedRows, { label: "SCOPED", kind: "weekly_scoped", scope_model: "Fable" }, 0).percent,
  opus: api.matchScoped(scopedRows, { label: "SCOPED", kind: "weekly_scoped", scope_model: "Opus" }, 1).percent,
  unnamed: api.matchScoped(scopedRows, { label: "SCOPED", kind: "weekly_scoped", scope_model: "Sonnet" }, 1).percent,
  none: api.matchScoped(null, { label: "SCOPED", kind: "weekly_scoped", scope_model: "Fable" }, 0),
};
// limits scoped by surface have no model: the surface keeps them apart, and a model-scoped one beside them keeps its own row
// (each index points at the wrong row, so only the match can find the right one)
const surfaceRows = [
  { label: "X", kind: "weekly_scoped", scope_model: null, scope_surface: "claude_code", percent: 40 },
  { label: "X", kind: "weekly_scoped", scope_model: null, scope_surface: "cowork", percent: 5 },
  { label: "X", kind: "weekly_scoped", scope_model: "Fable", scope_surface: null, percent: 70 },
];
out.scopedSurface = {
  code: api.matchScoped(surfaceRows, { kind: "weekly_scoped", scope_model: null, scope_surface: "claude_code" }, 2).percent,
  cowork: api.matchScoped(surfaceRows, { kind: "weekly_scoped", scope_model: null, scope_surface: "cowork" }, 0).percent,
  fable: api.matchScoped(surfaceRows, { kind: "weekly_scoped", scope_model: "Fable", scope_surface: null }, 1).percent,
};

// the accent tooltip: a name that is not the colour's id is shown, so the id is the tooltip
const nostromoTheme = { variants: [{ id: "amber", name: "RAY TUBE" }, { id: "blue", name: "CRYO" }] };
const cityTheme = { variants: [{ id: "blackwall", name: "Blackwall" }] };
out.accentTitled = {
  amber: api.accentTitled(nostromoTheme, "amber"), blue: api.accentTitled(nostromoTheme, "blue"),
  blackwall: api.accentTitled(cityTheme, "blackwall"), unnamed: api.accentTitled(nostromoTheme, "green"),
};
reset();

// a report failed and there is nothing to show: its cards say so, each in its own frame, and the other cards stand
const failed = (name, params, status) => { const e = api.statEntry(name, params); e.error = "HTTP " + status; e.status = status; e.errAt = 1; return e; };
reset();
failed("efficiency", { window: "cycle" }, 503);
out.failed = { efficiency: modelOf("efficiency") };
reset();
failed("cost", { window: "cycle" }, 500);
out.failed.cost = modelOf("cost");
// the toolbar note beside the window buttons is a placeholder while the report is on its way, and settled text once it failed
out.toolbar = { costFailed: toolbarOf("cost") };
reset();
failed("efficiency", { window: "cycle" }, 500);
out.toolbar.efficiencyFailed = toolbarOf("efficiency");
reset();
out.toolbar.costWaiting = toolbarOf("cost");
out.toolbar.efficiencyWaiting = toolbarOf("efficiency");
// the reports are in
reset();
const filled = (name, params, data) => { const e = api.statEntry(name, params); e.data = data; e.digest = "d"; e.at = Date.now(); return e; };
filled("efficiency", { window: "cycle" }, api.skelEfficiency());
filled("history", {}, api.skelHistory());
out.arrived = { efficiency: states("efficiency"), history: states("history") };
// a window that has not come yet shows the last window's numbers where they do not depend on the window
reset();
S.ui.costWindow = "cycle";
filled("cost", { window: "cycle" }, api.skelCost());
S.ui.costWindow = "week";
out.lastKnown = states("cost");
S.ui.costWindow = "cycle";

// ── the Efficiency page, under its old name too ────────────────────────────────────────────────────────────
box.location.hash = "#nerds";
out.alias = api.currentPage();
box.location.hash = "#efficiency";
out.aliasNew = api.currentPage();
box.location.hash = "#nowhere";
out.aliasUnknown = api.currentPage();
box.location.hash = "";
// the dashboard's choices (#54): taken from the page's monitor-prefs meta, saved through POST /api/settings
const shown = (a) => Object.fromEntries(Object.keys(a.PREF_CHOICES).map((k) => [k, a.S.ui[k]]));   // the choices in force
api.loadPrefs({ nerdsWindow: "today" });                     // the old name alone: nothing carries it over (#54)
out.prefsAfterOldNameAlone = shown(api);
api.loadPrefs({ costWindow: "month", efficiencyWindow: "week", folderMode: "launch", calMetric: "bogus", nerdsWindow: "today" });
out.loadedPrefs = shown(api);
api.loadPrefs(null);
api.loadPrefs("costWindow=all");
out.loadedPrefsAfterJunk = shown(api);
out.prefChoices = api.PREF_CHOICES;
out.savedPrefsWithoutMeta = api.SAVED_PREFS;
{
  const sent = [];
  const realFetch = box.fetch;
  box.fetch = (url, opts) => {
    sent.push({ url, method: opts.method, body: JSON.parse(opts.body), token: Object.prototype.hasOwnProperty.call(opts.headers, "X-Monitor-Token") });
    return new Promise(() => {});                          // never answers: the choice holds in the window anyway
  };
  api.savePrefs("costWindow");
  out.savedPrefsPost = sent.splice(0);
  api.savePrefs("nerdsWindow");                              // not a choice: nothing is sent
  out.savedPrefsUnknown = sent.splice(0);
  api.onSegment("folder-mode", "folder");                    // a click on a segment saves that one choice
  out.segmentPost = sent.splice(0);
  out.segmentShown = shown(api);
  api.onSegment("no-such-segment", "x");
  out.segmentUnknown = sent.splice(0);
  box.fetch = realFetch;
}
const prefsMeta = (content) => (sel) => (sel === 'meta[name="monitor-prefs"]' ? { getAttribute: (k) => (k === "content" ? content : null) } : null);
const withPrefs = load(prefsMeta('{"costWindow":"week","calMetric":"tokens","folderMode":"nope"}')).api;
out.savedPrefsFromMeta = withPrefs.SAVED_PREFS;
withPrefs.loadPrefs(withPrefs.SAVED_PREFS);
out.prefsFromMeta = shown(withPrefs);
out.savedPrefsBadMeta = load(prefsMeta("{not json")).api.SAVED_PREFS;
out.savedPrefsEmptyMeta = load(prefsMeta("")).api.SAVED_PREFS;
S.ui.efficiencyWindow = "cycle"; S.ui.costWindow = "cycle"; S.ui.folderMode = "folder"; S.ui.calMetric = "cost"; S.ui.matrixMetric = "cost";

// the compaction figure and the largest request are different counters, and say so
reset();
filled("efficiency", { window: "cycle" }, api.skelEfficiency());
out.counters = modelOf("efficiency").cards.filter((c) => c.key === "compactions" || c.key === "context").map((c) => c.html);
reset();
S.data = { state: { status: "live", plan: { name: "Max 5x", monthly_price_usd: 100, rate_limit_tier: "default_claude_max_5x" }, ingest: null, unpriced_models: [] }, model_names: {} };
out.pipeline = api.pipelineCard(S.data.state);

// ── the update banner ──────────────────────────────────────────────────────────────────────────────────────
const RELEASE = "https://github.com/Godimas101/claude-usage-monitor/releases/tag/v2.1.0";
function bannerFor(update) {
  reset();
  S.skipped = "";
  S.data = { state: { status: "live" }, model_names: {}, update };
  return { found: api.pendingUpdate(), html: api.updateBanner() };
}
out.banner = {
  none: bannerFor({ available: false, version: "", url: "", can_self_update: false, skipped: false, info: null, skip_version: "" }),
  noBlock: bannerFor(undefined),
  available: bannerFor({ available: true, version: "2.1.0", url: RELEASE, can_self_update: true, skipped: false, info: null, skip_version: "" }),
  browser: bannerFor({ available: true, version: "2.1", url: RELEASE, can_self_update: false, skipped: false, info: null, skip_version: "" }),
  skipped: bannerFor({ available: true, version: "2.1.0", url: RELEASE, can_self_update: true, skipped: true, info: null, skip_version: "2.1.0" }),
  skippedByVersion: bannerFor({ available: true, version: "2.1.0", url: RELEASE, can_self_update: true, skipped: false, info: null, skip_version: "2.1.0" }),
  newerThanSkipped: bannerFor({ available: true, version: "2.2.0", url: RELEASE, can_self_update: true, skipped: false, info: null, skip_version: "2.1.0" }),
  fromInfo: bannerFor({ available: true, info: { version: "3.0", url: RELEASE, can_self_update: true } }),
  hostileVersion: bannerFor({ available: true, version: "<img src=x onerror=alert(1)>", url: RELEASE, can_self_update: true }),
  foreignUrl: bannerFor({ available: true, version: "2.1.0", url: "https://example.com/evil", can_self_update: true }),
};
// skipped in this window a moment ago, before the state has caught up
reset();
S.data = { state: { status: "live" }, model_names: {}, update: { available: true, version: "2.1.0", url: RELEASE, can_self_update: true, skipped: false, skip_version: "" } };
S.skipped = "2.1.0";
out.banner.skippedHere = api.updateBanner();
S.skipped = "";
S.update = { text: "This version will be skipped.", lang: "en", version: "2.0.9" };
out.banner.staleStatus = api.updateBanner();
S.update = { text: "" };

// ── the theme picker shows one swatch per accent ───────────────────────────────────────────────────────────
const accents = ["system", "blue", "teal", "purple", "rose", "orange", "green"];
const gatesVariants = [];
for (const mode of ["dark", "light"]) {
  accents.forEach((accent, i) => gatesVariants.push({ id: accent + "-" + mode, name: accent, accent, mode, colors: { accent: "#" + (0x100000 * (i + 1) + (mode === "dark" ? 0x1111 : 0x2222)).toString(16).padStart(6, "0") } }));
}
out.swatches = {
  gatesDark: api.themeSwatches({ id: "gates", variants: gatesVariants }, { id: "gates", mode: "dark" }),
  gatesLight: api.themeSwatches({ id: "gates", variants: gatesVariants }, { id: "gates", mode: "light" }),
  gatesOther: api.themeSwatches({ id: "gates", variants: gatesVariants }, { id: "nostromo", mode: "" }),
  nostromo: api.themeSwatches({ id: "nostromo", variants: ["amber", "green", "white", "red", "blue", "purple"].map((id, i) => ({ id, accent: id, colors: { accent: "#" + (0x200000 * (i + 1)).toString(16).padStart(6, "0") } })) }, null),
  nightCity: api.themeSwatches({ id: "night_city", variants: ["blackwall", "relic", "edgerun", "mox"].map((id, i) => ({ id, colors: { accent: "#" + (0x300000 * (i + 1)).toString(16).padStart(6, "0") } })) }, null),
};

// ── the colour buttons say each colour's name: Nostromo's phosphors and Night City's colourways by name, Gates by accent ──
// The themes are made up the way /api/themes sends them: a theme with a light variant lists its modes.
const nostromoMeta = { id: "nostromo", modes: [], variants: [["amber", "RAY TUBE"], ["green", "TERMINAL"], ["white", "STATIC"], ["red", "ALERT"], ["blue", "CRYO"], ["purple", "PLASMA"]].map(([id, name]) => ({ id, name, accent: id, mode: "dark", colors: {} })) };
const nightCityMeta = { id: "night_city", modes: [], variants: [["blackwall", "Blackwall"], ["relic", "Relic"], ["edgerun", "Edgerun"], ["mox", "Mox"]].map(([id, name]) => ({ id, name, accent: id, mode: "dark", colors: {} })) };
const gatesMeta = { id: "gates", modes: ["dark", "light", "system"], variants: gatesVariants.map((v) => Object.assign({}, v, { name: v.accent + " · " + v.mode })) };
// Starbase (#69) is read from its theme file, as /api/themes sends it: four looks, each a name and a colour, dark only.
const STARBASE_FILE = JSON.parse(fs.readFileSync(path.join(webui, "..", "themes", "starbase.json"), "utf8"));
const starbaseMeta = { id: "starbase", modes: [], variants: STARBASE_FILE.variants.map((v) => ({ id: v.id, name: v.name, accent: v.id, mode: v.mode || "dark",
  colors: { accent: v.colors.accent, text: v.colors.text } })) };
out.swatches.starbase = api.themeSwatches(starbaseMeta, null);
out.swatches.starbaseChosen = api.themeSwatches(starbaseMeta, { id: "starbase", mode: "dark" });
// Overseer (#82) the same way: five colours, each a name and a colour (Hot Rod's name is not its id), dark only
const OVERSEER_FILE = JSON.parse(fs.readFileSync(path.join(webui, "..", "themes", "overseer.json"), "utf8"));
const overseerMeta = { id: "overseer", modes: [], variants: OVERSEER_FILE.variants.map((v) => ({ id: v.id, name: v.name, accent: v.id, mode: v.mode || "dark",
  colors: { accent: v.colors.accent, text: v.colors.text } })) };
out.swatches.overseer = api.themeSwatches(overseerMeta, null);
out.swatches.overseerChosen = api.themeSwatches(overseerMeta, { id: "overseer", mode: "dark" });
out.accentLabels = {
  nostromo: nostromoMeta.variants.map((v) => api.accentLabel(nostromoMeta, v.accent)),
  nightCity: nightCityMeta.variants.map((v) => api.accentLabel(nightCityMeta, v.accent)),
  starbase: starbaseMeta.variants.map((v) => api.accentLabel(starbaseMeta, v.accent)),
  overseer: overseerMeta.variants.map((v) => api.accentLabel(overseerMeta, v.accent)),
  gates: accents.map((accent) => api.accentLabel(gatesMeta, accent)),
  retired: api.accentLabel(nostromoMeta, "cyan"),                                       // no variant has it: the id, in capitals
  noTheme: api.accentLabel(null, "amber"),
};
// each theme's switch as its COLOUR_SWITCHES entry has it (#82): the word, names or codes, tooltips; and a theme it does not know
out.colourSwitches = Object.fromEntries(["nostromo", "night_city", "gates", "starbase", "overseer", "made-up", ""].map((id) => {
  const sw = api.colourSwitch(id);
  return [id, { label: sw.label().text, names: sw.names, tip: sw.tip }];
}));
out.colourSwitchIds = Object.keys(api.COLOUR_SWITCHES);
// the switch's word before the first state (#82): renderFirstChrome writes the look's own word (COLOUR_SWITCHES by <html>'s
// data-theme), where the served shell has Nostromo's PHOSPHOR in every look; read in each theme, and on a page with none
{
  const L = load();
  const label = element("phos-label");
  L.elements["phos-label"] = label;
  const root = L.box.document.documentElement;
  out.firstSwitchWord = Object.fromEntries(["nostromo", "night_city", "gates", "starbase", "overseer", "made-up", ""].map((id) => {
    label.textContent = "Phosphor";                // the shell's own word (index.html)
    root.setAttribute("data-theme", id);
    L.api.renderFirstChrome();
    return [id, label.textContent];
  }));
}
{
  // the sidebar: Nostromo names its six phosphors in full, and Overseer its five keys; the other themes keep their short labels
  elements.variants = element("variants");
  elements["phos-label"] = element("phos-label");
  const sidebar = (meta, variant) => {
    S.themes = [meta];
    S.data = { theme: { id: meta.id, variant } };
    api.renderVariants();
    return { label: elements["phos-label"].textContent, html: elements.variants.innerHTML };
  };
  out.sidebar = { nostromo: sidebar(nostromoMeta, "blue"), nightCity: sidebar(nightCityMeta, "relic"), gates: sidebar(gatesMeta, "teal-dark"),
    starbase: sidebar(starbaseMeta, "republic"), overseer: sidebar(overseerMeta, "hotrod") };
  // the label of a page whose theme is not known yet, or not in the table: ACCENT, as before
  S.themes = [];
  S.data = null;
  api.renderVariants();
  out.sidebar.noTheme = { label: elements["phos-label"].textContent, html: elements.variants.innerHTML };
  const unknownMeta = { id: "made-up", modes: [], variants: [{ id: "amber", name: "Lamp", accent: "amber", mode: "dark", colors: {} }] };
  out.sidebar.unknown = sidebar(unknownMeta, "amber");
  delete elements.variants;
  delete elements["phos-label"];
  // a French page whose catalog has teal's tooltip and Gates' "blu" (made up here), the other buttons' words English's: a
  // button is marked lang="en" while its tooltip or its letters are English
  const frenchSidebar = (meta, variant) => {
    const P = load(null, { MonitorI18n: { language: "fr", strings: { "nav.colour.title.teal": "sarcelle", "nav.colour.title.blue": "bleu",
      "nav.colour.short.blue": "BLE" }, fallback: EN_CATALOG.fallback } });
    P.elements.variants = element("variants");
    P.elements["phos-label"] = element("phos-label");
    P.api.S.themes = [meta];
    P.api.S.data = { theme: { id: meta.id, variant } };
    P.api.renderVariants();
    return { label: P.elements["phos-label"].textContent, html: P.elements.variants.innerHTML };
  };
  out.sidebarFrench = { nostromo: frenchSidebar(nostromoMeta, "blue"), nightCity: frenchSidebar(nightCityMeta, "relic"),
    gates: frenchSidebar(gatesMeta, "teal-dark"), starbase: frenchSidebar(starbaseMeta, "republic"), overseer: frenchSidebar(overseerMeta, "hotrod") };
  // the Settings page: the same names, and a name that is not the colour's id keeps the id as its tooltip
  const picker = (meta, variant) => {
    const parts = { "#set-themes": element("set-themes"), "#set-accents": element("set-accents"), "#set-mode": element("set-mode"), "#set-theme-meta": element("set-theme-meta") };
    const main = Object.assign(element("main"), { querySelector: (selector) => parts[selector] || null });
    S.themes = [meta];
    S.data = { theme: { id: meta.id, name: meta.id, variant, variant_name: api.accentLabel(meta, variant.replace(/-(dark|light)$/, "")) } };
    api.syncThemePicker(main);
    return { accents: parts["#set-accents"].innerHTML, meta: parts["#set-theme-meta"].textContent };
  };
  out.settingsAccents = { nostromo: picker(nostromoMeta, "blue"), nightCity: picker(nightCityMeta, "relic"), gates: picker(gatesMeta, "teal-dark"),
    starbase: picker(starbaseMeta, "republic"), overseer: picker(overseerMeta, "hotrod") };
  S.themes = null;
  reset();
}

// ── the forecast of a weekly limit: from now at the average rate so far ─────────────────────────────────────────
const HOUR = 3600 * 1000;
const reset7 = NOW + 100 * HOUR;
const blockOf = (percent, end, resets) => ({ percent, projected_end_pct: end, resets_at: new Date(resets === undefined ? reset7 : resets).toISOString() });
out.forecast = {
  below: api.averageRateForecast(blockOf(10, 40), NOW),
  crossing: api.averageRateForecast(blockOf(60, 120), NOW),
  exact: api.averageRateForecast(blockOf(50, 100), NOW),
  reached: api.averageRateForecast(blockOf(100, 130), NOW),
  noProjection: api.averageRateForecast({ percent: 10, projected_end_pct: null, resets_at: new Date(reset7).toISOString() }, NOW),
  over: api.averageRateForecast(blockOf(10, 40, NOW - HOUR), NOW),
  expectCross: NOW + (100 - 60) / (120 - 60) * (reset7 - NOW),
  reset: reset7,
};
function weeklyCard(percent, end) {
  const limit = { kind: "weekly_all", label: "WEEKLY", percent, severity: "normal", window_seconds: 7 * 24 * 3600, resets_at: new Date(reset7).toISOString() };
  const blk = Object.assign(blockOf(percent, end), { window_start: new Date(reset7 - 7 * 24 * HOUR).toISOString(), points: [[new Date(NOW - 20 * HOUR).toISOString(), percent / 2], [new Date(NOW - HOUR).toISOString(), percent]], verdict: "AHEAD", pace_delta_pp: 5, daily_budget_pct: 10, even_daily_pct: 14.3, slope_pct_per_hour: 0.1 });
  S.nextCharts = {};
  const host = api.pacingChart(blk, "weekly", NOW, "d", false);
  const spec = S.nextCharts[/data-chart="([^"]+)"/.exec(host)[1]];
  return { svg: spec.build(480), facts: api.limitFacts(limit, blk, "weekly", api.paceOf(limit, NOW), false) };
}
reset();
const crossing = weeklyCard(60, 120.4);
const staying = weeklyCard(10, 40);
out.forecastCard = {
  crossingLabel: (/100% ~ ([^<]+)</.exec(crossing.svg) || [])[1] || null, crossingClock: api.clockText(NOW + (100 - 60) / (120.4 - 60) * (reset7 - NOW)),
  crossingTip: (/aria-label="(Reaches 100% about [^"]+)"/.exec(crossing.svg) || [])[1] || null,
  crossingFacts: [/Projected end<\/span><b>([^<]+)</.exec(crossing.facts)[1], (/Limit reached<\/span><b>([^<]+)</.exec(crossing.facts) || [])[1] || null],
  stayingLabel: /100% ~/.test(staying.svg), stayingFacts: [/Projected end<\/span><b>([^<]+)</.exec(staying.facts)[1], /Limit reached/.test(staying.facts)],
  stayingForecastDrawn: /class="mon-fore"/.test(staying.svg), crossingForecastDrawn: /class="mon-fore"/.test(crossing.svg),
};

// ── Top sessions: the folder column is as wide as the longest folder name needs ─────────────────────────────
const folderColumn = (names) => (/<col class="c-folder" style="width:(\d+)%">/.exec(api.sessionsTable(names.map((n) => ({ title: "t", project: n, project_name: n, cost_usd: 1, requests: 1, models: [], prs: 0, subagent_cost_usd: 0 })))) || [])[1];
out.folderColumn = { short: folderColumn(["x", "api"]), usual: folderColumn(["claude-usage-monitor", "x"]), long: folderColumn(["a-folder-name-that-is-much-longer-than-any-table-has-room-for"]) };

// ── the Fast mode card says the same thing before its report, with no fast-mode request and with some: only its tone changes ──
// (a note that said something else per state wrapped to another line count, and the card grew when the report landed)
const cardHtml = (page, key) => { const c = modelOf(page).cards.filter((x) => x.key === key)[0]; return c ? { state: c.state, html: c.html } : null; };
const costWith = (fast) => { const d = api.skelCost(); d.breakdowns.fast = fast; return d; };
reset();
S.ui.costWindow = "cycle";
out.fast = { pending: cardHtml("cost", "fast") };
reset();
filled("cost", { window: "cycle" }, costWith({ requests: 0, cost_usd: 0 }));
out.fast.none = cardHtml("cost", "fast");
reset();
filled("cost", { window: "cycle" }, costWith({ requests: 29, cost_usd: 15.44 }));
out.fast.some = cardHtml("cost", "fast");
// the placeholder threads carry a typical request count, so their tiles wrap like the real ones
reset();
out.threadsPending = cardHtml("cost", "threads");

// ── the Overview says so when the cost report failed and the monitor has no month of its own to stand in ────────────────────
const overviewPart = (key) => { const p = api.buildModel("overview").top.filter((x) => x.key === key)[0]; return p ? p.html : null; };
const overviewState = (settings, windows, entry) => {
  reset();
  S.settings = settings;
  S.data = { state: { status: "live", plan: { name: "Max 5x", monthly_price_usd: 100 }, windows, ingest: null, unpriced_models: [],
    usage: { limits: [liveLimit("session", "SESSION", 13), liveLimit("weekly_all", "WEEKLY", 2)], breakdown: [], spend: null } }, model_names: {} };
  if (entry) { failed("cost", { window: "cycle" }, entry); }
  const cards = modelOf("overview").cards.filter((c) => ["cost", "efficiency", "models"].indexOf(c.key) >= 0);
  return { states: cards.map((c) => c.key + ":" + c.state), stillPending: cards.some((c) => /data-pending/.test(c.html)), errorLines: cards.filter((c) => /class="nm-error"/.test(c.html)).length, problem: overviewPart("problem") };
};
const MONTH = { month: { totals: { cost_usd: 40, caching_saved_usd: 5, cache_hit_rate: 0.5, output: 20, thinking: 5 }, by_model: { "claude-opus-5-5": { cost_usd: 40, total_tokens: 100 } } },
  today: { totals: { cost_usd: 3 } }, week: { totals: { cost_usd: 9 } } };
out.overviewCost = {
  failedBilling: overviewState({ billing_day: 5 }, MONTH, 500),                 // a billing day: the month is not the cycle, so nothing stands in
  failedNoMonth: overviewState({ billing_day: null }, {}, 500),                 // no month in the state either
  failed501: overviewState({ billing_day: 5 }, {}, 501),
  waiting: overviewState({ billing_day: 5 }, {}, null),                         // still on its way: placeholders, no banner
  fallback: overviewState({ billing_day: null }, MONTH, 500),                   // the monitor's own month stands in: numbers, no banner
};

// #112: the cost card while its report is on its way (a billing day set), outside English's formats, holds the monitor's own
// figures (invisible until they land) so it takes its shape at once; English and the pseudo-locale keep their zeros.
{
  const localeMeta = (locale) => (sel) => (sel === 'meta[name="monitor-locale"]'
    ? { getAttribute: (k) => (k === "content" ? JSON.stringify(locale) : null) } : null);
  const pageIn = (language, format) => load(localeMeta({ setting: "system", language, system: language, format,
    clock: 24, offered: ["en", language] })).api;
  const OWN = { today: { totals: { cost_usd: 1234 } }, week: { totals: { cost_usd: 12345 } }, cycle: { totals: { cost_usd: 23456 } } };
  const waitingCost = (language, format, windows, price) => {
    const a = pageIn(language, format);
    a.S.stats = {};
    a.S.settings = { billing_day: 5 };
    a.S.data = { state: { status: "live", plan: { name: "Max 20x", monthly_price_usd: price }, windows, ingest: null, unpriced_models: [],
      usage: { limits: [liveLimit("session", "SESSION", 13), liveLimit("weekly_all", "WEEKLY", 2)], breakdown: [], spend: null } }, model_names: {} };
    const card = a.buildModel("overview").cards.filter((c) => c.key === "cost")[0];
    const bigs = Array.from(card.html.matchAll(/class="nm-big [hm]"[^>]*>([^<]*)</g), (m) => m[1]);
    return { state: "cost:" + card.state, hero: bigs[0], multiple: bigs[1], tiles: bigs.slice(2, 4),
      own: { tiles: [a.fmtUsdTile(1234), a.fmtUsdTile(12345)], hero: a.fmtUsdHero(23456), multiple: a.fmtMult(23456 / 200) },
      zeros: { tile: a.fmtUsdTile(0), hero: a.fmtUsdHero(0), multiple: a.fmtMult(0) } };
  };
  const noCycle = { today: OWN.today, week: OWN.week };
  out.waitingCost = {
    frFR: waitingCost("fr", "fr-FR", OWN, 200), esES: waitingCost("es", "es-ES", OWN, 200),
    noCycle: waitingCost("fr", "fr-FR", noCycle, 200), noPrice: waitingCost("es", "es-ES", OWN, null),
    en: waitingCost("en", "en-US", OWN, 200), pseudo: waitingCost("pseudo", "en-US", OWN, 200),
  };
}

// ── the update banner is on every page the page model draws, not only the Overview ──────────────────────────────────────────
const UPDATE = { available: true, version: "2.1.0", url: RELEASE, can_self_update: true, skipped: false, info: null, skip_version: "" };
function bannerOn(page, update) {
  reset();
  S.skipped = "";
  S.data = { state: { status: "live", plan: { name: "Max 5x", monthly_price_usd: 100 }, windows: {}, ingest: null, unpriced_models: [] }, model_names: {}, update };
  return (api.buildModel(page).top.filter((x) => x.key === "update")[0] || {}).html;
}
out.bannerPages = {};
for (const page of PAGE_LIST) out.bannerPages[page] = { shown: bannerOn(page, UPDATE), none: bannerOn(page, undefined), skipped: bannerOn(page, Object.assign({}, UPDATE, { skipped: true })) };
// the About page is built once, so its banner slot is kept in step by hand
function aboutBanner(update) {
  reset();
  S.skipped = "";
  S.formKey = null;
  S.supportersRequested = true;
  S.data = { state: { status: "live" }, model_names: {}, update, version: "2.0.0" };
  const slot = element("about-update");
  const main = element("main");
  main.querySelector = (sel) => (sel === "#about-update" ? slot : null);
  api.aboutPage(main);
  const first = slot.innerHTML;
  api.aboutPage(main);                                                           // a second render with the same state leaves the slot alone
  return { html: first, sig: slot.getAttribute("data-sig"), again: slot.innerHTML === first, hasSlot: main.innerHTML.indexOf('id="about-update"') >= 0 };
}
out.bannerAbout = { shown: aboutBanner(UPDATE), none: aboutBanner(undefined) };
S.formKey = null;

// ── the sign-in help and the pages of a PC with no Claude Code (#28) ─────────────────────────────────────────────────────────
// A sign-in that is missing or has expired gets the help panel in place of the plain status line, on every page. A PC whose records
// the monitor has read and found empty (someone who uses Claude on the web or in the app) has nothing for the cost, efficiency and
// history pages to count. Every state here is made up; the page is as it starts (nothing decided, nothing being checked).
const SIGN_UPDATED = "2026-10-21T16:11:48.000Z";
const SIGN_LATER = "2026-10-21T16:12:05.000Z";
const NO_SIGN_IN = "No Claude sign-in on this PC; sign in to Claude Code once (the dashboard shows how)";
const ingestOf = (patch) => Object.assign({ running: false, files_done: 0, files_total: 0, last_duration_s: 0.01, last_error: null }, patch);
const requestsIn = (n) => ({ all: { name: "all", start: null, end: null, totals: { requests: n } } });
function forget() {
  reset();
  S.noActivity = false;
  S.copy = "";
  S.copyOf = "";
  S.check = { busy: false, sent: false, from: "", at: 0, still: false, failed: false };
  S.themesRequested = true;                                       // no /api/themes ask in the recorded calls
}
function monitorState(status, patch) {
  forget();
  S.data = { state: Object.assign({
    status, status_detail: NO_SIGN_IN, plan: { name: "Max 5x", monthly_price_usd: 100 }, windows: requestsIn(0), ingest: ingestOf({}),
    unpriced_models: [], updated_at: SIGN_UPDATED,
    usage: { limits: [liveLimit("session", "SESSION", 13), liveLimit("weekly_all", "WEEKLY", 2)], breakdown: [], spend: null },
  }, patch || {}), model_names: {}, settings: {} };
}
const topPart = (page, key) => (api.buildModel(page).top.filter((x) => x.key === key)[0] || {}).html;
out.signIn = { banner: {}, onPages: {} };
for (const status of statuses) {
  monitorState(status, { status_detail: "detail of " + status });
  out.signIn.banner[status] = api.statusBanner();
}
for (const page of PAGE_LIST) {
  monitorState("no_credentials");
  out.signIn.onPages[page] = topPart(page, "status");
}
monitorState("stale", { status_detail: "The Claude sign-in has expired; send Claude Code a message to renew it" });
out.signIn.expired = api.statusBanner();
monitorState("stale", { status_detail: hostile });
out.signIn.hostile = api.statusBanner();
monitorState("stale", { status_detail: "" });
out.signIn.noDetail = api.statusBanner();
monitorState("stale", { status_detail: "Claude did not accept the sign-in (HTTP 403); sign in to Claude Code again with /login", signin_refused: 403 });
out.signIn.refused = api.statusBanner();
monitorState("stale", { status_detail: "Claude did not accept the sign-in (HTTP 401); send Claude Code a message, and sign in again if it asks", signin_refused: 401 });
out.signIn.refused401 = api.statusBanner();

// limits only: decided from the all-time window once an ingest is done, held through the ingests that follow
function decided(patch, before) {
  monitorState("live", patch);
  S.noActivity = !!before;
  return api.limitsOnly();
}
const reading = ingestOf({ running: true, files_done: 3, files_total: 40 });
out.limitsOnly = {
  noState: (forget(), api.limitsOnly()),
  noIngest: decided({ ingest: null }),
  firstIngestRunning: decided({ ingest: ingestOf({ running: true, files_done: 3, files_total: 40, last_duration_s: null }) }),
  firstIngestFailed: decided({ ingest: ingestOf({ last_duration_s: null, last_error: "RuntimeError: boom" }) }),
  doneWithErrors: decided({ ingest: ingestOf({ last_error: "PermissionError on a.jsonl" }) }),
  done: decided({}),
  doneNoTotals: decided({ windows: { all: {} } }),
  noWindow: decided({ windows: {} }),
  withRequests: decided({ windows: requestsIn(7) }),
  laterIngestHolds: decided({ ingest: reading }, true),
  laterIngestFromNothing: decided({ ingest: reading }, false),
  aRequestEndsIt: decided({ windows: requestsIn(3), ingest: reading }, true),
};

// the pages of such a PC: three of them are one card, the Overview keeps its limit, surface and burn cards, nothing is asked for
monitorState("live");
out.noRecords = { pages: {}, stats: {}, top: {} };
for (const page of ["cost", "efficiency", "history"]) {
  out.noRecords.pages[page] = modelOf(page);
  out.noRecords.top[page] = { problem: topPart(page, "problem"), stale: topPart(page, "stale") };
}
for (const page of PAGE_LIST) out.noRecords.stats[page] = api.pageStats(page).map((e) => e.key);
out.noRecords.overview = modelOf("overview");
out.noRecords.limits = states("limits");
// the same PC on a French page (an empty catalog: English's sentence, marked): Claude Code keeps its name's span off English
{
  const P = load(null, { MonitorI18n: { language: "fr", strings: {}, fallback: EN_CATALOG.fallback } }).api;
  P.S.data = JSON.parse(JSON.stringify(S.data));
  const cards = [];
  const walk = (parts) => parts.forEach((p) => { if (p.grid) { walk(p.parts); } else if (p.card) { cards.push({ key: p.key, html: p.html }); } });
  walk(P.buildModel("overview").cards);
  out.noRecords.frenchOverview = cards.filter((c) => ["cost", "efficiency", "models"].includes(c.key));
}
// a failed cost report is nothing to report when nothing is counted
monitorState("live");
failed("cost", { window: "cycle" }, 500);
out.noRecords.failedReport = { states: states("overview"), problem: topPart("overview", "problem"), stale: topPart("overview", "stale") };
// a PC with Claude Code records, and a first ingest that is still running: the pages are what they were
monitorState("live", { windows: requestsIn(9800) });
out.records = { overview: states("overview"), cost: states("cost"), efficiency: states("efficiency"), history: states("history"), stats: api.pageStats("cost").map((e) => e.key) };
monitorState("live", { ingest: ingestOf({ running: true, files_done: 3, files_total: 40, last_duration_s: null }) });
out.firstIngest = { overview: states("overview"), cost: states("cost"), efficiency: states("efficiency"), history: states("history") };
forget();

// ── a failure's line is one sentence of the catalog in natural case (#100; the update buttons' since #97), the monitor's reason in
// it as it came ("update apply failed"), and worded by the answer's status where it gave none (updateSaid below). isCaps: a line
// all in capitals, which the page never stores (every look shows a line as written or sets its capitals by CSS).
const isCaps = (text) => /[A-Z]/.test(text) && !/[a-z]/.test(text);
const answer = (status, body) => () => Promise.resolve({ ok: status >= 200 && status < 300, status, headers: { get: () => null }, text: () => Promise.resolve(body === undefined ? "" : JSON.stringify(body)) });
const settle = async () => { for (let i = 0; i < 12; i++) { await new Promise((resolve) => setImmediate(resolve)); } };
const mainElement = element("main");
const savedQuery = box.document.querySelector;
const click = (action) => ({ target: { closest: () => ({ hasAttribute: () => false, getAttribute: (name) => (name === "data-action" ? action : null) }) } });

async function failures() {
  box.document.querySelector = (selector) => (selector === "#main" ? mainElement : null);
  box.clearTimeout = () => {};                                                  // poll() reschedules itself
  const lines = {};
  // the monitor answers a server error with its lower-case reason, and an unreadable body with only the status
  for (const [label, reply] of [["reason", answer(503, { error: "update apply failed" })], ["status", answer(502)]]) {
    box.fetch = reply;
    reset();
    S.data = { state: { status: "live" }, model_names: {}, update: UPDATE };
    api.settingsClick(click("refresh"));
    await settle();
    const refresh = S.status.html;
    api.settingsClick(click("check-update"));
    await settle();
    const check = S.update.text;
    api.updateAction("update-now");
    await settle();
    const install = S.update.text;
    api.updateAction("update-skip");
    await settle();
    const skip = S.update.text;
    lines[label] = { refresh, check, install, skip };
  }
  // the dashboard losing its link to the monitor
  box.fetch = () => Promise.reject(new Error("link lost"));
  reset();
  S.data = { state: { status: "live" }, model_names: {}, update: UPDATE };
  api.settingsClick(click("refresh"));
  await settle();
  const lost = { refresh: S.status.html };
  api.settingsClick(click("check-update"));
  await settle();
  lost.check = S.update.text;
  lines.lost = lost;
  // "Check for updates now" when it worked: a lookup that could not be made is not "up to date"
  const checkText = async (result) => {
    box.fetch = answer(200, { ok: true, result });
    reset();
    api.settingsClick(click("check-update"));
    await settle();
    return S.update.text;
  };
  out.checkText = {
    upToDate: await checkText({ available: false, version: null, checked: true }),
    notChecked: await checkText({ available: false, version: null, checked: false }),
    foundBefore: await checkText({ available: true, version: "2.1.0", checked: false }),
    found: await checkText({ available: true, version: "2.1.0", checked: true }),
    oldMonitor: await checkText({ available: false, version: null }),                // a monitor that sends no `checked` looked, as before
    noResult: await checkText(undefined),
  };
  out.failureLines = lines;
  out.failureLinesNatural = Object.keys(lines).every((label) => !isCaps(lines[label].refresh));
  box.document.querySelector = savedQuery;
  box.fetch = () => { throw new Error("no network in the script tests"); };
  reset();
}

// ── what each update button says, for every answer the monitor can give (#97) ───────────────────────────────────────────
// Through the page's real click paths: Check for updates now (settingsClick), Install update and the banner's Update now
// (installUpdate), Skip this version (skipUpdate), and the line under the buttons while a release is on offer (updateLine).
// test_webui.py holds each line to tests/fixtures/update_lines_english.json. The answers are ui/server.py's for these routes.
const UPDATE_ROUTE = { check: "/api/update/check", install: "/api/update/apply", skip: "/api/update/skip" };
const UPDATE_REFUSALS = {
  error: (op) => answer(500, { error: "update " + (op === "install" ? "apply" : op) + " failed" }),
  internal: () => answer(500, { error: "internal error" }),
  unavailable: (op) => answer(501, { error: "update " + (op === "install" ? "apply" : op) + " is not available" }),
  token: () => answer(401, { error: "missing or wrong token" }),
  http: () => answer(502),
  lost: () => () => Promise.reject(new Error("link lost")),
};
const UPDATE_OFFER = { available: true, version: "2.4.0", url: RELEASE, can_self_update: true, skipped: false, skip_version: "",
  info: { version: "2.4.0", can_self_update: true } };

async function updateSaid() {
  const saved = { fetch: box.fetch, clear: box.clearTimeout, query: box.document.querySelector };
  box.document.querySelector = (selector) => (selector === "#main" ? mainElement : null);
  box.clearTimeout = () => {};
  const said = {};
  const press = async (op, reply) => {
    reset();
    S.skipped = "";
    S.update = { text: "" };
    S.data = { state: { status: "live" }, model_names: {}, update: UPDATE_OFFER };
    box.fetch = (url) => {
      const where = String(url);
      if (where.indexOf(UPDATE_ROUTE[op]) >= 0) { return reply(); }
      if (where.indexOf("/api/state") >= 0) { return answer(200, S.data)(); }
      return answer(404, { error: "not in this test" })();
    };
    if (op === "check") {
      api.settingsClick(click("check-update"));
    } else if (op === "install") {
      api.installUpdate();
    } else {
      api.skipUpdate();
    }
    await settle();
    return { text: S.update.text, lang: S.update.lang === undefined ? null : S.update.lang };
  };
  const hang = () => () => new Promise(() => {});
  const result = (body) => () => answer(200, { ok: true, result: body })();
  said["check:checking"] = await press("check", hang());
  said["check:found"] = await press("check", result({ available: true, version: "2.4.0", checked: true }));
  said["check:up_to_date"] = await press("check", result({ available: false, version: null, checked: true }));
  said["check:unreached"] = await press("check", result({ available: false, version: null, checked: false }));
  said["install:installing"] = await press("install", hang());
  said["install:browser"] = await press("install", result({ started: true, mode: "browser" }));
  said["install:installer"] = await press("install", result({ started: true, mode: "installer" }));
  said["install:not_started"] = await press("install", result({ started: false, mode: "none" }));
  said["skip:skipping"] = await press("skip", () => answer(200, { ok: true })());
  for (const op of ["check", "install", "skip"]) {
    for (const reason of Object.keys(UPDATE_REFUSALS)) {
      said[op + ":" + reason] = await press(op, UPDATE_REFUSALS[reason](op));
    }
  }
  // the monitor's own words never reach a line: every status, its error a phrase of its own
  const WORDS = "xyzzy plugh words of the server";
  out.updateServerWords = {};
  for (const op of ["check", "install", "skip"]) {
    for (const status of [500, 501, 401, 403, 404, 503]) {
      out.updateServerWords[op + ":" + status] = (await press(op, () => answer(status, { error: WORDS })())).text;
    }
  }
  out.updateServerWordsSeen = Object.values(out.updateServerWords).filter((line) => /xyzzy|plugh|server/i.test(line));
  // the reason of each answer, as updateRefusal reads it: the status, and for a 500 whether its error is "internal error"
  const res = (status, data) => ({ status, ok: false, data: data === undefined ? null : data });
  out.updateRefusals = {};
  for (const op of ["check", "install", "skip"]) {
    out.updateRefusals[op] = {
      failed: api.updateRefusal(op, res(500, { error: "update " + op + " failed" })), bare500: api.updateRefusal(op, res(500)),
      internal: api.updateRefusal(op, res(500, { error: "internal error" })),
      internalOtherwise: api.updateRefusal(op, res(500, { error: "Internal error" })),
      unavailable: api.updateRefusal(op, res(501, { error: "update " + op + " is not available" })),
      token: api.updateRefusal(op, res(401, { error: "missing or wrong token" })), forbidden: api.updateRefusal(op, res(403, { error: "forbidden host" })),
      teapot: api.updateRefusal(op, res(418)), lost: api.updateRefusal(op, null),
    };
  }
  reset();
  S.update = { text: "" };
  S.data = { state: { status: "live" }, model_names: {}, update: UPDATE_OFFER };
  said.offered = api.updateLineSaid();
  out.updateSaid = said;
  box.fetch = saved.fetch;
  box.clearTimeout = saved.clear;
  box.document.querySelector = saved.query;
  S.progress = api.updateProgressState();
  S.update = { text: "" };
  S.skipped = "";
  reset();
}

// The update lines on another language's page (#97): a French page (fr-FR) whose catalog has one update line of its own and
// English's for the rest. An English line is marked lang="en" where it shows (the element of the line under Settings' buttons,
// the banner's line in its markup), and the buttons' and the banner's words are in tHtml's lang="en" span; a French one is not.
async function updateFrenchLines() {
  const french = { setting: "fr", language: "fr", system: "fr", format: "fr-FR", clock: 24, offered: ["en", "fr"] };
  const statusLine = element("set-update-status");
  const frMain = element("main");
  let drawn = "";
  Object.defineProperty(frMain, "innerHTML", { get: () => drawn, set: (html) => { drawn = html; } });
  frMain.querySelector = (sel) => (sel === "#set-update-status" ? statusLine : null);
  const meta = { getAttribute: (k) => (k === "content" ? JSON.stringify(french) : null) };
  const query = (sel) => (sel === 'meta[name="monitor-locale"]' ? meta : sel === "#main" ? frMain : null);
  const own = { "settings.update.status.found": "Une mise à jour est disponible." };
  const loaded = load(query, { MonitorI18n: { language: "fr", strings: own, fallback: EN_CATALOG.fallback } });
  const fr = loaded.api;
  const F = fr.S;
  loaded.elements.main = frMain;
  loaded.box.clearTimeout = () => {};
  let reply = null;
  loaded.box.fetch = (url) => {
    const where = String(url);
    if (where.indexOf("/api/update/") >= 0 && where.indexOf("/api/update/status") < 0) { return reply(); }
    if (where.indexOf("/api/state") >= 0) { return answer(200, F.data)(); }
    return answer(404, { error: "not in this test" })();
  };
  const line = () => ({ text: statusLine.textContent, lang: statusLine.getAttribute("lang") });
  F.page = "settings";
  F.data = { state: { status: "live" }, model_names: {}, update: UPDATE_OFFER };
  F.update = { text: "" };
  fr.syncUpdate(frMain);
  const result = { offered: line() };
  reply = () => answer(200, { ok: true, result: { available: true, version: "2.4.0", checked: true } })();
  fr.settingsClick(click("check-update"));
  await settle();
  result.found = line();
  reply = () => answer(500, { error: "update check failed" })();
  fr.settingsClick(click("check-update"));
  await settle();
  result.failed = line();
  reply = () => answer(200, { ok: true, result: { started: true, mode: "browser" } })();
  fr.installUpdate();
  await settle();
  result.installed = { said: { text: F.update.text, lang: F.update.lang }, line: line(), banner: fr.updateBanner() };
  F.update = { text: "" };
  result.bannerEmpty = fr.updateBanner();
  F.formKey = null;
  fr.settingsPage(frMain);
  await settle();
  result.settings = drawn;
  out.updateFrench97 = result;
}

// ── how each look cases the update texts (#97): text-transform as the cascade gives it ─────────────────────────────────
// tests/css_case.js reads the look's stylesheets rule by rule and gives an element its text-transform as a browser's cascade
// does (the rules that match it by importance, specificity and order; else the browser's reset of a button, an input, a
// select or a textarea; else its parent's). The markup is the page's own: index.html's shell with, in #main, Settings'
// System card or the Overview's top parts with the update banner, as app.js draws them, each with a run's block (#58, and
// #114 in the banner's slot) drawn into its place as syncUpdateProgress draws it.
const DOM = require("./mini_dom.js");
const CSS_CASE = require("./css_case.js");
const caseRules = (theme) => CSS_CASE.caseRules(webui, theme);
const caseOf = (el, rules) => CSS_CASE.caseOf(el, rules);

const CASE_LOOKS = {
  nostromo: { theme: "nostromo", variant: "amber" }, night_city: { theme: "night_city", variant: "blackwall" },
  edgerun: { theme: "night_city", variant: "edgerun" }, "gates-dark": { theme: "gates", variant: "blue-dark" },
  "gates-light": { theme: "gates", variant: "blue-light" },
};
const CASE_TARGETS = {
  settings: {
    line: "#set-update-status", check: '[data-action="check-update"]', install: '[data-action="install-update"]',
    skip: '[data-action="skip-update"]', rowLabel: "label.nm-row-set.check-updates-row .t", rowHelp: "label.nm-row-set.check-updates-row .d",
    chip: "#set-update-progress .nm-chip", story: "#set-update-progress .nm-story", runLine: '#set-update-progress [data-part="line"]',
  },
  banner: {
    title: ".nm-update-t > b", sentence: ".nm-update-t > span", now: '[data-action="update-now"]', notes: '[data-action="update-notes"]',
    skip: '[data-action="update-skip"]', line: ".nm-update > .nm-status",
    chip: "#update-banner-progress .nm-chip", story: "#update-banner-progress .nm-story", runLine: '#update-banner-progress [data-part="line"]',
  },
};
// The run each place draws for the case check: the download being checked (a chip of each step), as Settings shows it.
const CASE_RUN = { phase: "checking", version: "2.4.0", done: 22020096, total: 22020096, age_s: 1, idle_s: 0, stalled: false, reason: null,
  failed_in: null, http_status: null, limit_mb: 512, timeout_s: 60 };

async function updateCase() {
  const shell = fs.readFileSync(path.join(webui, "index.html"), "utf8");
  const saved = { fetch: box.fetch, clear: box.clearTimeout, query: box.document.querySelector };
  box.clearTimeout = () => {};
  box.fetch = () => answer(404, { error: "not in this test" })();
  // Settings' System card and the Overview's top parts, as the page draws them, with a release on offer and a line said
  reset();
  S.skipped = "";
  S.data = { state: { status: "live", plan: { name: "Max 5x", monthly_price_usd: 100 }, windows: {}, ingest: null, unpriced_models: [] },
    model_names: {}, settings: {}, update: UPDATE_OFFER };
  S.update = { text: "Opened the release page in your browser.", lang: "en", version: "2.4.0" };
  let drawn = "";
  const capture = element("main");
  Object.defineProperty(capture, "innerHTML", { get: () => drawn, set: (html) => { drawn = html; } });
  box.document.querySelector = (selector) => (selector === "#main" ? capture : null);
  S.formKey = null;
  api.settingsPage(capture);
  await settle();
  const pages = { settings: drawn, banner: api.buildModel("overview").top.map((part) => part.html).join("") };
  const run = api.progressHtml(api.progressParts(api.progressView(Object.assign(api.updateProgressState(), { status: CASE_RUN }), Date.now(),
    "2.4.0", S.update)));
  const found = {};
  for (const [look, set] of Object.entries(CASE_LOOKS)) {
    const rules = caseRules(set.theme);
    found[look] = {};
    for (const [page, targets] of Object.entries(CASE_TARGETS)) {
      const doc = DOM.createDocument(shell);
      const root = doc.documentElement;
      root.setAttribute("data-theme", set.theme);
      root.setAttribute("data-variant", set.variant);
      if (set.theme === "gates") { root.setAttribute("data-g-icons", ""); root.setAttribute("data-g-swatches", ""); }
      const main = doc.querySelector("#main");
      main.innerHTML = pages[page];
      const block = doc.querySelector(page === "settings" ? "#set-update-progress" : "#update-banner-progress");
      if (block) { block.innerHTML = run; block.removeAttribute("hidden"); }
      const row = doc.querySelector('input[data-key="check_updates"]');
      if (row) { row.closest("label").classList.add("check-updates-row"); }   // a hook for the two row targets, matched by no sheet
      for (const [name, selector] of Object.entries(targets)) {
        const el = doc.querySelector(selector);
        found[look][page + "." + name] = el ? { ...caseOf(el, rules), text: el.textContent } : null;
      }
    }
  }
  out.updateCase = found;
  box.fetch = saved.fetch;
  box.clearTimeout = saved.clear;
  box.document.querySelector = saved.query;
  S.formKey = null;
  S.update = { text: "" };
  reset();
}

// ── the usage guard card: its markup, the status block in every state, the setup block, the fields and the clicks ──────────────
// Every input is made up. The page asks /api/guard, which answers { guard, told, waiting, watching, setup }.
const GUARD_T = Date.UTC(2026, 9, 21, 16, 12);
const isoAt = (ms) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, "Z");
const POLICY = { enabled: true, session_cap: 95, weekly_cap: 90, scoped_cap: null, stagger_s: 120 };
const RESETS = isoAt(GUARD_T + 3 * HOUR + 27 * 60000);
const SESSION_OVER = { name: "session", label: "session", percent: 96, cap: 95, resets_at: RESETS };
const FABLE_OVER = { name: "Fable weekly", label: "Fable weekly", percent: 91.5, cap: 90, resets_at: RESETS };
const toldN = (n) => Array.from({ length: n }, (_, i) => ({ session_id: "3f9a1c2e-" + i + "aaa-bbbb", told_at: isoAt(GUARD_T - (30 - i) * 60000) }));
// a workflow's agents heard it but its conversation did not (#41), and another conversation that did
const AGENTS_TOLD = [
  { session_id: "3f9a1c2e-0aaa-bbbb", told_at: isoAt(GUARD_T - 20 * 60000), main: false, agents: 3 },
  { session_id: "5d2b7e41-1ccc-dddd", told_at: isoAt(GUARD_T - 10 * 60000), main: true, agents: 0 },
];
const waiterOf = (id, cwd, pid) => ({ pid: pid || 4242, session_id: id, since: isoAt(GUARD_T - 18 * 60000), cwd });
const guardAnswer = (guard, told, waiting, setup, watching) => ({ guard, told: told || [], waiting: waiting || [], watching: watching || [], setup: setup || null });
// a conversation the Stop hook watches while it waits for its background work (#41)
const watcherOf = (id, work) => ({ pid: 5151, session_id: id, since: isoAt(GUARD_T - 25 * 60000), work });
const ARMED_GUARD = { state: "armed", over: [], resume_at: null, policy: POLICY };
const holding = (over, extra) => Object.assign({ state: "holding", over, resume_at: RESETS, policy: POLICY }, extra || {});
const SETUP_OK = {
  available: true, can_remove: true, reason: null, manual: "docs/AGENT_HOOK.md", exe: "C:/x/ClaudeUsageMonitor.exe", settings_path: "C:/Users/t/.claude/settings.json", errors: [],
  hooks: { state: "missing", installed: 0, total: 3, events: {} }, mcp: { state: "missing" },
  claude: { found: true, path: "C:/c/claude.exe", version: "2.1.160", min_version: "2.1.139", supported: true },
};
const setupWith = (patch) => Object.assign({}, SETUP_OK, patch);

function liveFor(answer, opts) {
  reset();
  S.guard = answer;
  S.guardLost = !!(opts && opts.lost);
  S.resumeBusy = !!(opts && opts.busy);
  const html = api.guardLiveHtml(api.guardView(), (opts && opts.now) || GUARD_T);
  S.resumeBusy = false;
  return html;
}
function setupFor(setup, result, busy) {
  reset();
  S.guard = setup ? guardAnswer({}, [], [], setup) : null;
  S.setup = { busy: busy || "", result: result || null };
  const html = api.guardSetupHtml(api.guardView());
  S.setup = { busy: "", result: null };
  return html;
}
const done = (patch) => Object.assign({ ok: true, action: "install", changed: [], unchanged: [], backup: null, warnings: [], errors: [], manual: null }, patch);
const manyWaiting = Array.from({ length: 7 }, (_, i) => waiterOf("77b0aa1" + i + "-9d3e", "C:\\Demo\\project-" + i, 4000 + i));

out.guard = {
  card: api.guardCard(),
  live: {
    pending: liveFor(null),
    lost: liveFor(null, { lost: true }),
    beforeTheFirstCycle: liveFor(guardAnswer({})),
    off: liveFor(guardAnswer({ state: "off", over: [], resume_at: null, policy: Object.assign({}, POLICY, { enabled: false }) })),
    armed: liveFor(guardAnswer({ state: "armed", over: [], resume_at: null, policy: POLICY })),
    armedThree: liveFor(guardAnswer({ state: "armed", over: [], resume_at: null, policy: Object.assign({}, POLICY, { scoped_cap: 80 }) })),
    armedNoCaps: liveFor(guardAnswer({ state: "armed", over: [], resume_at: null, policy: { enabled: true, session_cap: null, weekly_cap: null, scoped_cap: null, stagger_s: 120 } })),
    armedStillWaiting: liveFor(guardAnswer({ state: "armed", over: [], resume_at: null, policy: POLICY }, [], [waiterOf("77b0aa10-9d3e", "C:\\Demo\\atlas-web")])),
    armedNoHooks: liveFor(guardAnswer({ state: "armed", over: [], resume_at: null, policy: POLICY }, [], [], SETUP_OK)),
    armedHooked: liveFor(guardAnswer({ state: "armed", over: [], resume_at: null, policy: POLICY }, [], [], setupWith({ hooks: { state: "installed", installed: 3, total: 3, events: {} } }))),
    holdingPartHooked: liveFor(guardAnswer(holding([SESSION_OVER]), [], [], setupWith({ hooks: { state: "partial", installed: 2, total: 3, events: {} } }))),
    holding: liveFor(guardAnswer(holding([SESSION_OVER, FABLE_OVER]), toldN(2), [waiterOf("77b0aa10-9d3e", "C:\\Demo\\atlas-web")])),
    holdingAgents: liveFor(guardAnswer(holding([SESSION_OVER]), AGENTS_TOLD)),
    armedWatching: liveFor(guardAnswer(ARMED_GUARD, [], [], null, [watcherOf("3f9a1c2e-0aaa-bbbb", { workflow: 1, agent: 2 })])),
    offWatching: liveFor(guardAnswer({ state: "off", over: [], resume_at: null, policy: Object.assign({}, POLICY, { enabled: false }) }, [], [], null,
      [watcherOf("3f9a1c2e-0aaa-bbbb", { workflow: 1 })])),
    holdingWatchingMany: liveFor(guardAnswer(holding([SESSION_OVER]), [], [], null,
      Array.from({ length: 7 }, (_, i) => watcherOf("5d2b7e4" + i + "-1ccc", { agent: i + 1 })))),
    watchingOdd: liveFor(guardAnswer(ARMED_GUARD, [], [], null, [{ session_id: null, since: null, work: "x" },
      { session_id: "abc", since: "nonsense", work: { agent: -1, workflow: "2", teammate: 1 } }])),
    holdingBusy: liveFor(guardAnswer(holding([SESSION_OVER]), toldN(1), [waiterOf("77b0aa10-9d3e", "C:\\Demo\\atlas-web")]), { busy: true }),
    holdingNobody: liveFor(guardAnswer(holding([SESSION_OVER]))),
    holdingNoResetTime: liveFor(guardAnswer(holding([SESSION_OVER], { resume_at: null }), toldN(1))),
    holdingAMomentLeft: liveFor(guardAnswer(holding([SESSION_OVER]), toldN(1)), { now: Date.parse(RESETS) - 20000 }),
    holdingMany: liveFor(guardAnswer(holding([SESSION_OVER]), toldN(7), manyWaiting)),
    holdingHostile: liveFor(guardAnswer(holding([{ name: hostile, label: hostile, percent: 96, cap: 95, resets_at: RESETS }]),
      [{ session_id: hostile, told_at: isoAt(GUARD_T) }], [waiterOf(hostile, "C:\\<b>x</b>\\" + hostile)], null,
      [{ session_id: hostile, since: isoAt(GUARD_T), work: { [hostile]: 1 } }])),
    odd: liveFor({ guard: "x", told: "y", waiting: 3, setup: [] }),
  },
  clock: { resumes: api.clockText(Date.parse(RESETS)), told: api.clockText(GUARD_T - 30 * 60000), since: api.clockText(GUARD_T - 18 * 60000),
    watched: api.clockText(GUARD_T - 25 * 60000) },
  setup: {
    pending: setupFor(null),
    missing: setupFor(SETUP_OK),
    installed: setupFor(setupWith({ hooks: { state: "installed", installed: 3, total: 3, events: {} }, mcp: { state: "registered" } })),
    partial: setupFor(setupWith({ hooks: { state: "partial", installed: 2, total: 3, events: {} }, mcp: { state: "other" } })),
    tooOld: setupFor(setupWith({ claude: { found: true, version: "2.1.94", min_version: "2.1.139", supported: false } })),
    tooOldOnNoPath: setupFor(setupWith({ claude: { found: true, path: "C:\\Users\\t\\.local\\bin\\claude.exe", command: "& 'C:\\Users\\t\\.local\\bin\\claude.exe'", version: "2.1.94", min_version: "2.1.139", supported: false } })),
    tooOldAt: setupFor(setupWith({ claude: { found: true, path: "C:\\Users\\t\\AppData\\Roaming\\npm\\claude.CMD", version: "2.1.94", min_version: "2.1.139", supported: false } })),
    versionUnknown: setupFor(setupWith({ claude: { found: true, version: null, min_version: "2.1.139", supported: null } })),
    noClaude: setupFor(setupWith({ available: false, reason: "Claude Code was not found on this PC: there is no claude command on the PATH.", claude: { found: false, version: null, min_version: "2.1.139", supported: null } })),
    fromSource: setupFor(setupWith({ available: false, can_remove: false, reason: "One-click setup works in the installed app. This copy runs from source.", hooks: { state: "unknown", installed: 0, total: 3, events: {} }, mcp: { state: "unknown" }, claude: { found: false, version: null, min_version: "2.1.139", supported: null } })),
    unreadable: setupFor(setupWith({ errors: ["The Claude Code settings file is not valid JSON, so setup left it alone."], hooks: { state: "unknown", installed: 0, total: 3, events: {} } })),
    installing: setupFor(SETUP_OK, null, "install"),
    removing: setupFor(SETUP_OK, null, "remove"),
    installed_ok: setupFor(SETUP_OK, done({ changed: ["Added the SessionStart hook.", "Registered the claude-usage MCP tool."], backup: "C:\\Users\\t\\.claude\\settings.json.usage-monitor-backup-20261028-180509", warnings: ["This card checks only the claude command. Claude Code in VS Code has its own version: in VS Code, check under Extensions that it is 2.1.139 or newer."] })),
    nothing: setupFor(SETUP_OK, done({ unchanged: ["The three hooks were already in place."] })),
    removed_ok: setupFor(SETUP_OK, done({ action: "remove", changed: ["Removed the PostToolUse hook."], backup: "C:\\b" })),
    refused: setupFor(SETUP_OK, done({ ok: false, errors: ["Claude Code 2.1.94 is older than 2.1.139, which hooks need, so setup changed nothing. Update it with: claude update"] })),
    byHand: setupFor(SETUP_OK, done({ changed: ["Added the SessionStart hook."], warnings: ["The MCP tool was not registered."], manual: "claude mcp add --transport stdio --scope user claude-usage '--' 'C:\\Users\\A&B\\x.exe' --mcp" })),
    hostile: setupFor(setupWith({ available: false, reason: hostile }), done({ ok: false, changed: [hostile], unchanged: [hostile], backup: hostile, warnings: [hostile], errors: [hostile], manual: hostile })),
  },
  labels: ["guard_enabled", "guard_session_cap", "guard_weekly_cap", "guard_scoped_cap", "guard_resume_stagger_s", "poll_interval_ms", "no_such_setting"].map((key) => api.settingLine(key)),
};

// the two blocks are rewritten only when their markup changed, so a poll never drops the focus of someone tabbing through them
{
  reset();
  const live = element("guard-live");
  const setupBox = element("guard-setup");
  const main = element("main");
  let writes = 0;
  for (const box2 of [live, setupBox]) {
    let held = "";
    Object.defineProperty(box2, "innerHTML", { get: () => held, set: (v) => { writes += 1; held = v; } });
  }
  main.querySelector = (selector) => (selector === "#guard-live" ? live : selector === "#guard-setup" ? setupBox : null);
  S.guard = guardAnswer(holding([SESSION_OVER]), toldN(1), [waiterOf("77b0aa10-9d3e", "C:\\Demo\\atlas-web")]);
  api.syncGuard(main);
  const first = writes;
  api.syncGuard(main);
  api.syncGuard(main);
  const unchanged = writes;
  S.guard = guardAnswer(holding([SESSION_OVER]), toldN(1), []);
  api.syncGuard(main);
  out.guard.sync = { first, unchanged, afterOneChange: writes, liveHasButtonDisabled: /data-action="guard-resume"[^>]* disabled/.test(live.innerHTML) };
  S.guard = null;
}

// the tick: the Settings page asks again every few seconds while it is on screen and visible, one ask at a time
async function guardPolling() {
  const saved = { query: box.document.querySelector, visible: box.document.visibilityState };
  const asked = [];
  box.document.querySelector = () => null;
  box.fetch = (url, init) => { asked.push((init && init.method) + " " + url); return answer(200, guardAnswer({})) (); };
  const tick = async (page, form, visibility, ago, flight) => {
    reset();
    S.page = page; S.formKey = form; S.guardFlight = !!flight; S.guardAt = Date.now() - ago;
    box.document.visibilityState = visibility;
    asked.length = 0;
    api.guardTick();
    await settle();
    return asked.slice();
  };
  out.guard.polling = {
    due: await tick("settings", "settings", "visible", 4000),
    notYet: await tick("settings", "settings", "visible", 1000),
    inFlight: await tick("settings", "settings", "visible", 4000, true),
    elsewhere: await tick("overview", null, "visible", 4000),
    hidden: await tick("settings", "settings", "hidden", 4000),
    pageNotBuilt: await tick("settings", null, "visible", 4000),
  };
  box.document.querySelector = saved.query;
  box.document.visibilityState = saved.visible;
  box.fetch = () => { throw new Error("no network in the script tests"); };
  reset();
}

// the fields and the clicks, against a recording monitor
async function guardActions() {
  const saved = box.document.querySelector;
  const main = element("main");
  const live = element("guard-live");
  const setupBox = element("guard-setup");
  main.querySelector = (selector) => (selector === "#guard-live" ? live : selector === "#guard-setup" ? setupBox : null);
  box.document.querySelector = (selector) => (selector === "#main" ? main : null);
  box.clearTimeout = () => {};
  const calls = [];
  const run = async (table, act) => {
    calls.length = 0;
    box.fetch = (url, init) => {
      const key = ((init && init.method) || "GET") + " " + url;
      calls.push({ key, body: init && init.body ? JSON.parse(init.body) : null });
      const hit = table[key] || [404, { error: "not in this test" }];
      return hit === "lost" ? Promise.reject(new Error("link lost")) : answer(hit[0], hit[1])();
    };
    act();
    await settle();
    return calls.map((c) => c.key + (c.body ? " " + JSON.stringify(c.body) : ""));
  };
  const GOOD = [200, guardAnswer(holding([SESSION_OVER]), toldN(2), [waiterOf("77b0aa10-9d3e", "C:\\Demo\\atlas-web")], SETUP_OK)];
  const fresh = () => { reset(); S.page = "settings"; S.formKey = "settings"; S.setup = { busy: "", result: null, failure: null }; S.guard = null; S.resumeBusy = false; S.guardFlight = false; S.status = { html: "", lang: "", error: false }; };
  const actions = {};

  fresh();
  actions.resume = { calls: await run({ "POST /api/guard/resume": [200, { ok: true }], "GET /api/guard": GOOD }, () => api.settingsClick(click("guard-resume"))), status: S.status, busy: S.resumeBusy, learned: !!S.guard };
  fresh();
  actions.resumeRefused = { calls: await run({ "POST /api/guard/resume": [500, { error: "could not record the resume request" }], "GET /api/guard": GOOD }, () => api.settingsClick(click("guard-resume"))), status: S.status, busy: S.resumeBusy };
  fresh();
  actions.resumeLost = { calls: await run({ "POST /api/guard/resume": "lost" }, () => api.settingsClick(click("guard-resume"))), status: S.status, busy: S.resumeBusy };
  fresh();
  S.resumeBusy = true;                                    // a click while one is on its way does nothing
  actions.resumeTwice = await run({}, () => api.settingsClick(click("guard-resume")));
  S.resumeBusy = false;

  const RESULT = done({ changed: ["Added the SessionStart hook."], backup: "C:\\b", warnings: ["w"] });
  fresh();
  const installing = await run({ "POST /api/guard/setup": [200, RESULT], "GET /api/guard": GOOD }, () => { api.settingsClick(click("guard-install")); actions.whileRunning = { busy: S.setup.busy, live: setupBox.innerHTML }; });
  actions.install = { calls: installing, result: S.setup.result, busy: S.setup.busy, shown: setupBox.innerHTML };
  fresh();
  actions.remove = { calls: await run({ "POST /api/guard/setup": [200, done({ action: "remove", changed: ["Removed the SessionStart hook."] })], "GET /api/guard": GOOD }, () => api.settingsClick(click("guard-remove"))), result: S.setup.result };
  fresh();
  actions.refusedByTheMonitor = { calls: await run({ "POST /api/guard/setup": [200, done({ ok: false, errors: ["not valid JSON"] })], "GET /api/guard": GOOD }, () => api.settingsClick(click("guard-install"))), result: S.setup.result };
  fresh();
  actions.serverError = { calls: await run({ "POST /api/guard/setup": [500, { error: "setup install failed" }], "GET /api/guard": GOOD }, () => api.settingsClick(click("guard-install"))), result: S.setup.result, failure: S.setup.failure, shown: setupBox.innerHTML };
  fresh();
  actions.serverErrorNoReason = { calls: await run({ "POST /api/guard/setup": [502, null], "GET /api/guard": GOOD }, () => api.settingsClick(click("guard-install"))), result: S.setup.result, failure: S.setup.failure };
  fresh();
  actions.setupLost = { calls: await run({ "POST /api/guard/setup": "lost" }, () => api.settingsClick(click("guard-remove"))), result: S.setup.result, failure: S.setup.failure, busy: S.setup.busy };
  fresh();
  S.setup = { busy: "install", result: null, failure: null };            // one at a time
  actions.setupTwice = await run({}, () => api.settingsClick(click("guard-remove")));
  fresh();

  // the fields: a blank cap is off, a stagger is a whole number of seconds, and what the server would refuse is refused here
  // badInput is what a number box reports for text it cannot hold ("9e", "-"): its value then reads as ""
  const field = (key, value, badInput) => ({ target: { type: "number", value, validity: { badInput: !!badInput }, getAttribute: (name) => (name === "data-key" ? key : null), hasAttribute: () => false } });
  const typed = async (key, value, badInput) => {
    elements["err-" + key] = element("err-" + key);
    const lines = await run({ "POST /api/settings": [200, { ok: true, applied: {}, settings: {} }] }, () => api.settingsChange(field(key, value, badInput)));
    const wrote = calls.filter((c) => c.key === "POST /api/settings").map((c) => c.body);
    return { wrote, error: elements["err-" + key].textContent, shown: elements["err-" + key].hidden === false, status: S.status.html, lines: lines.length };
  };
  actions.fields = {};
  for (const [label, key, value, bad] of [
    ["capBlank", "guard_session_cap", ""], ["capSpaces", "guard_weekly_cap", "  "], ["cap1", "guard_session_cap", "1"], ["cap95", "guard_session_cap", "95"],
    ["cap100", "guard_scoped_cap", "100"], ["cap0", "guard_session_cap", "0"], ["cap101", "guard_weekly_cap", "101"], ["capDecimal", "guard_session_cap", "9.5"],
    ["capNegative", "guard_scoped_cap", "-5"], ["capText", "guard_session_cap", "abc"], ["capExp", "guard_session_cap", "1e2"], ["capLong", "guard_session_cap", "0095"],
    ["stagger0", "guard_resume_stagger_s", "0"], ["stagger120", "guard_resume_stagger_s", "120"], ["stagger600", "guard_resume_stagger_s", "600"],
    ["stagger601", "guard_resume_stagger_s", "601"], ["staggerBlank", "guard_resume_stagger_s", ""], ["staggerNegative", "guard_resume_stagger_s", "-1"], ["staggerDecimal", "guard_resume_stagger_s", "1.5"],
    ["capBadInput", "guard_session_cap", "", true],
  ]) {
    fresh();
    actions.fields[label] = await typed(key, value, bad);
  }
  fresh();
  const toggled = { target: { type: "checkbox", checked: true, value: "on", getAttribute: (name) => (name === "data-key" ? "guard_enabled" : name === "data-kind" ? "bool" : null), hasAttribute: () => false } };
  actions.toggle = { calls: await run({ "POST /api/settings": [200, { ok: true, applied: {}, settings: { guard_enabled: true } }], "GET /api/guard": GOOD }, () => api.settingsChange(toggled)), status: S.status.html };
  fresh();
  actions.otherSettingDoesNotAskTheGuard = (await run({ "POST /api/settings": [200, { ok: true, applied: {}, settings: {} }] }, () => api.settingsChange({ target: { type: "checkbox", checked: true, getAttribute: (name) => (name === "data-key" ? "reduce_motion" : null), hasAttribute: () => false } }))).filter((line) => /api\/guard/.test(line));
  out.guard.actions = actions;
  box.document.querySelector = saved;
  box.fetch = () => { throw new Error("no network in the script tests"); };
  reset();
}

// "Check again" and "Copy" on the sign-in help, against a recording monitor and a clipboard that answers as the test says
async function signInActions() {
  const saved = { fetch: box.fetch, set: box.setTimeout, clear: box.clearTimeout, navigator: box.navigator };
  const calls = [];
  const timers = [];
  box.clearTimeout = () => {};
  box.setTimeout = (fn, ms) => { timers.push({ fn, ms }); return timers.length; };
  const run = async (table, act) => {
    calls.length = 0;
    box.fetch = (url, init) => {
      const key = ((init && init.method) || "GET") + " " + url;
      calls.push(key);
      const hit = table[key] || [404, { error: "not in this test" }];
      return hit === "lost" ? Promise.reject(new Error("link lost")) : answer(hit[0], hit[1])();
    };
    act();
    await settle();
    return calls.slice();
  };
  const payload = (status, at, extra) => ({ state: Object.assign({}, S.data.state, { status, updated_at: at }, extra || {}), model_names: {}, settings: {} });
  const where = () => Object.assign({}, S.check);
  const REFRESHED = { "POST /api/refresh": [200, { ok: true }] };
  const out2 = {};

  // the monitor looks again and the state of that cycle still has no sign-in: the panel says so
  monitorState("no_credentials");
  const during = {};
  out2.still = {
    calls: await run(Object.assign({ "GET /api/state": [200, payload("no_credentials", SIGN_LATER)] }, REFRESHED), () => {
      api.checkAgain();
      during.check = where();
      during.html = api.statusBanner();
    }),
    during, check: where(), html: api.statusBanner(),
  };
  // the same for an expired sign-in, in its own words
  monitorState("stale", { status_detail: "The Claude sign-in has expired; send Claude Code a message to renew it" });
  await run(Object.assign({ "GET /api/state": [200, payload("stale", SIGN_LATER)] }, REFRESHED), () => api.helpAction("check-again"));
  out2.stillExpired = { check: where(), html: api.statusBanner() };
  // one request at a time: clicks while a check is on its way send nothing
  monitorState("no_credentials");
  out2.twice = await run(Object.assign({ "GET /api/state": [200, payload("no_credentials", SIGN_LATER)] }, REFRESHED), () => {
    api.checkAgain();
    api.checkAgain();
    api.helpAction("check-again");
  });
  monitorState("no_credentials");
  S.check = { busy: true, sent: false, from: SIGN_UPDATED, at: Date.now(), still: false, failed: false };
  out2.busyIgnores = await run(REFRESHED, () => api.checkAgain());
  // found: the next state is live, the panel is gone and nothing is left to say
  monitorState("no_credentials");
  await run(Object.assign({ "GET /api/state": [200, payload("live", SIGN_LATER, { status_detail: "Updated 12:12:05" })] }, REFRESHED), () => api.checkAgain());
  out2.found = { check: where(), html: api.statusBanner() };
  // the cycle has not been published yet (updated_at has not moved): the check goes on, until it has waited long enough
  monitorState("no_credentials");
  await run(Object.assign({ "GET /api/state": [200, payload("no_credentials", SIGN_UPDATED)] }, REFRESHED), () => api.checkAgain());
  out2.waiting = { check: where(), ended: api.syncCheck() };
  S.check.at = Date.now() - 20000;
  out2.late = { ended: api.syncCheck(), check: where(), html: api.statusBanner() };
  // not before the monitor has answered the click
  monitorState("no_credentials");
  S.check = { busy: true, sent: false, from: SIGN_UPDATED, at: Date.now() - 20000, still: false, failed: false };
  S.data.state.updated_at = SIGN_LATER;
  out2.notSentYet = { ended: api.syncCheck(), check: where() };
  // the monitor refuses, or the link is lost
  monitorState("no_credentials");
  out2.refused = { calls: await run({ "POST /api/refresh": [501, { error: "refresh is not available" }] }, () => api.checkAgain()), check: where(), html: api.statusBanner() };
  monitorState("no_credentials");
  out2.lost = { calls: await run({ "POST /api/refresh": "lost" }, () => api.checkAgain()), check: where(), html: api.statusBanner() };
  // what a check said does not outlive the panel
  monitorState("live");
  S.check = { busy: false, sent: true, from: SIGN_UPDATED, at: 0, still: true, failed: false };
  out2.outlived = { ended: api.syncCheck(), check: where() };

  // Copy: the command of the button pressed goes to the clipboard once, and that button says so for a moment; where the clipboard
  // refuses or is not there the command is selected instead (no selection API in this page, which must not matter). A command the
  // panel does not have copies nothing.
  const writes = [];
  const writer = { writeText: (text) => { writes.push(text); return Promise.resolve(); } };
  // renderPage asks for #main first, so each ask is a paint: what the copy state was when the page was drawn
  const painted = [];
  const byId = box.document.getElementById;
  box.document.getElementById = (id) => { if (id === "main") { painted.push([S.copy, S.copyOf]); } return byId(id); };
  const copyWith = async (clipboard, which = "install", status = "no_credentials") => {
    monitorState(status);
    writes.length = 0;
    timers.length = 0;
    painted.length = 0;
    box.navigator = clipboard === undefined ? undefined : { clipboard };
    api.helpAction("copy-command", which);
    await settle();
    const shown = { copy: S.copy, copyOf: S.copyOf, html: api.statusBanner(), timers: timers.map((t) => t.ms), writes: writes.slice() };
    if (timers.length) { timers[timers.length - 1].fn(); }
    shown.after = { copy: S.copy, copyOf: S.copyOf, html: api.statusBanner(), painted: painted.slice() };
    return shown;
  };
  out2.copy = {
    written: await copyWith(writer),
    refused: await copyWith({ writeText: (text) => { writes.push(text); return Promise.reject(new Error("denied")); } }),
    throws: await copyWith({ writeText: () => { throw new Error("no permission"); } }),
    missing: await copyWith({}),
    noClipboard: await copyWith(undefined),
    start: await copyWith(writer, "start"),
    expiredStart: await copyWith(writer, "start", "stale"),
    unknownCommand: await copyWith(writer, "toString"),
    noCommand: await copyWith(writer, null),
  };

  // What "Press Ctrl+C" selects. This page has no selection of its own, so these stand in for one: a found code element is its selector.
  const chosen = [];
  const query = box.document.querySelector;
  box.document.querySelector = (selector) => (selector.startsWith(".nm-help") ? { selector } : null);
  box.document.createRange = () => ({ selectNodeContents(node) { this.node = node; } });
  box.getSelection = () => ({ removeAllRanges() {}, addRange(range) { chosen.push(range.node.selector); } });
  const selectedBy = async (clipboard, which, status) => {
    chosen.length = 0;
    await copyWith(clipboard, which, status);
    return chosen.slice();
  };
  out2.selected = {
    install: await selectedBy({}, "install"),
    start: await selectedBy({}, "start"),
    expiredStart: await selectedBy({}, "start", "stale"),
    copied: await selectedBy(writer, "start"),
  };
  box.document.querySelector = query;
  delete box.document.createRange;
  delete box.getSelection;

  // Both buttons within the moment: the answer moves to the second, and the first press's timer is called off
  const cleared = [];
  monitorState("no_credentials");
  writes.length = 0;
  timers.length = 0;
  box.clearTimeout = (id) => { cleared.push(id); };
  box.navigator = { clipboard: writer };
  api.helpAction("copy-command", "install");
  await settle();
  api.helpAction("copy-command", "start");
  await settle();
  out2.handOver = { copyOf: S.copyOf, html: api.statusBanner(), writes: writes.slice(), cleared, timers: timers.length };
  box.clearTimeout = () => {};
  box.document.getElementById = byId;

  monitorState("no_credentials");
  out2.unknownAction ={ calls: await run({}, () => api.helpAction("nothing-here")), copy: S.copy, check: where() };      // an unknown action does nothing

  box.fetch = saved.fetch; box.setTimeout = saved.set; box.clearTimeout = saved.clear; box.navigator = saved.navigator;
  forget();
  out.signInActions = out2;
}

// ── saving a colour names it on the status line (Saved CRYO, not Saved blue) and sends the colour's id ──────────────
async function colourSaves() {
  const saved = { fetch: box.fetch, clear: box.clearTimeout };
  const posts = [];
  box.document.querySelector = (selector) => (selector === "#main" ? mainElement : null);
  box.clearTimeout = () => {};                                                  // poll() reschedules itself
  box.fetch = (url, init) => {
    if (init && init.method === "POST") {
      posts.push(url + " " + init.body);
      return answer(200, { settings: {} })();
    }
    return answer(404, { error: "not in this test" })();
  };
  const accentClick = (accent) => ({ target: { closest: () => ({ hasAttribute: (name) => name === "data-accent", getAttribute: (name) => (name === "data-accent" ? accent : null) }) } });
  const saveOf = async (meta, variant, click) => {
    reset();
    posts.length = 0;
    S.themes = [meta];
    S.data = { state: { status: "live" }, model_names: {}, theme: { id: meta.id, variant } };
    click();
    const saving = S.status.html;
    await settle();
    return { saving, saved: S.status.html, posts: posts.slice() };
  };
  out.colourSaves = {
    nostromo: await saveOf(nostromoMeta, "amber", () => api.settingsClick(accentClick("blue"))),
    gates: await saveOf(gatesMeta, "system-dark", () => api.settingsClick(accentClick("teal"))),
    sidebar: await saveOf(nostromoMeta, "amber", () => api.chooseAccent("purple")),       // what the sidebar's buttons call
    starbase: await saveOf(starbaseMeta, "federation", () => api.settingsClick(accentClick("dominion"))),
    overseer: await saveOf(overseerMeta, "pip", () => api.settingsClick(accentClick("hotrod"))),         // its name, not its id
    overseerKey: await saveOf(overseerMeta, "pip", () => api.chooseAccent("tesla")),                    // a key in its footer
  };
  box.document.querySelector = savedQuery;
  box.fetch = saved.fetch;
  box.clearTimeout = saved.clear;
  S.themes = null;
  reset();
}

// the plan price hint: loaded on #settings, the page is drawn before the first state, and a first sign-in or a new plan changes the plan
// under a page that is open. These are init()'s two steps and then polls, on a fake page that keeps the hint's text as a browser does:
// parsed out of what the page drew, and changed after that only through the hint's own element.
async function planHint() {
  const saved = { hash: box.location.hash, main: elements.main, fetch: box.fetch, clear: box.clearTimeout };
  const main = element("main");
  const hint = element("plan-hint");
  const parsed = (html) => html.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&");
  let drawn = "";
  let text = null;
  let writes = 0;
  let asMarkup = 0;
  Object.defineProperty(main, "innerHTML", {
    get: () => drawn,
    set: (html) => { drawn = html; const found = /id="plan-hint">([^<]*)</.exec(html); text = found ? parsed(found[1]) : null; },
  });
  Object.defineProperty(hint, "textContent", { get: () => text, set: (value) => { writes += 1; text = value; } });
  Object.defineProperty(hint, "innerHTML", { get: () => "", set: () => { asMarkup += 1; } });
  main.querySelector = (selector) => (selector === "#plan-hint" ? hint : null);
  elements.main = main;
  box.location.hash = "#settings";
  box.clearTimeout = () => {};
  let answerWith = null;
  box.fetch = (url) => (String(url).indexOf("/api/state") >= 0 ? answer(200, answerWith)() : answer(404, { error: "not in this test" })());
  const stateWith = (plan, settings) => ({ state: { status: "live", plan }, settings: settings || {}, model_names: {} });
  const planOf = (name, price) => ({ name, monthly_price_usd: price });
  const seen = () => ({ text, writes });
  const arrives = async (state) => { answerWith = state; api.poll(true); await settle(); return seen(); };

  reset();
  S.page = null;
  api.renderPage();
  out.planHint = { before: seen() };
  out.planHint.firstState = await arrives(stateWith(planOf("Max 5x", 100)));
  out.planHint.sameState = await arrives(stateWith(planOf("Max 5x", 100)));
  out.planHint.override = await arrives(stateWith(planOf("Max 5x", 100), { plan_price_override: 50 }));   // it names the detected price
  out.planHint.newPlan = await arrives(stateWith(planOf("Max 20x", 200)));
  out.planHint.noPrice = await arrives(stateWith(planOf("Unknown plan", null)));
  out.planHint.signedIn = await arrives(stateWith(planOf("Pro", 20)));
  out.planHint.noPlan = await arrives(stateWith(undefined));
  out.planHint.hostile = await arrives(stateWith(planOf(hostile, 20)));
  S.page = null;                                                                 // what leaving Settings and coming back does
  api.renderPage();
  out.planHint.drawnAgain = seen();
  out.planHint.hostileName = hostile;
  out.planHint.drawnEscaped = drawn.indexOf(api.esc(hostile)) >= 0 && drawn.indexOf(hostile) < 0;
  out.planHint.asMarkup = asMarkup;

  box.location.hash = saved.hash;
  elements.main = saved.main;
  box.fetch = saved.fetch;
  box.clearTimeout = saved.clear;
  S.page = null;
  S.formKey = null;
  reset();
}

// three texts that outlived what they described (#47), each through the page's real paths: the first paint, a poll, a click
async function staleTexts() {
  const saved = { hash: box.location.hash, main: elements.main, fetch: box.fetch, clear: box.clearTimeout, query: box.document.querySelector };
  const main = element("main");
  const statusLine = element("set-update-status");
  const installButton = element("install");
  const startupHint = element("startup-hint");
  const supportersBox = element("about-supporters");
  const parts = {
    "#set-update-status": statusLine, '[data-action="install-update"]': installButton, '[data-action="skip-update"]': element("skip"),
    "#startup-hint": startupHint, "#about-supporters": supportersBox,
  };
  let drawn = "";
  let startup = null;
  let startupWrites = 0;
  Object.defineProperty(main, "innerHTML", {
    get: () => drawn,
    set: (html) => { drawn = html; const found = /id="startup-hint">([^<]*)</.exec(html); startup = found ? found[1] : null; },
  });
  Object.defineProperty(startupHint, "textContent", { get: () => startup, set: (value) => { startupWrites += 1; startup = value; } });
  main.querySelector = (selector) => parts[selector] || null;
  elements.main = main;
  box.document.querySelector = (selector) => (selector === "#main" ? main : null);
  box.clearTimeout = () => {};
  let stateNow = null;
  let checkResult = null;
  let heldCheck = null;
  let supportersReply = null;
  let asks = 0;
  box.fetch = (url) => {
    const path = String(url);
    if (path.indexOf("/api/supporters") >= 0) { asks += 1; return supportersReply(); }
    if (path.indexOf("/api/update/check") >= 0) { return heldCheck || answer(200, { ok: true, result: checkResult })(); }
    if (path.indexOf("/api/update/apply") >= 0) { return answer(200, { result: { mode: "browser" } })(); }
    if (path.indexOf("/api/update/skip") >= 0) { return answer(200, { ok: true })(); }
    if (path.indexOf("/api/state") >= 0) { return answer(200, stateNow)(); }
    return answer(404, { error: "not in this test" })();
  };
  const offering = (version, skipped) => ({
    state: { status: "live" }, settings: {}, model_names: {},
    update: version ? { available: true, version, skipped: !!skipped, skip_version: skipped ? version : null, info: { version } } : { available: false },
  });
  const line = () => ({ line: statusLine.textContent, install: !installButton.hidden });
  const lands = async (state) => { stateNow = state; api.poll(true); await settle(); return line(); };
  const clicked = async (action, state, result) => { stateNow = state; checkResult = result; api.settingsClick(click(action)); await settle(); return line(); };
  const opens = async (hash) => { box.location.hash = hash; S.page = null; api.renderPage(); await settle(); };

  // 1. The line under the update buttons: what a click said lasts only while it is about the release on offer.
  reset();
  S.update = { text: "" };
  S.skipped = "";
  stateNow = offering(null);
  await opens("#settings");
  await lands(offering(null));
  out.updateLine = {};
  out.updateLine.upToDate = await clicked("check-update", offering(null), { available: false, version: null, checked: true });
  out.updateLine.foundLater = await lands(offering("2.3.0"));
  let finishCheck = null;
  heldCheck = new Promise((resolve) => { finishCheck = resolve; }).then(() => answer(200, { ok: true, result: { available: true, version: "2.3.0", checked: true } })());
  api.settingsClick(click("check-update"));
  out.updateLine.checking = await lands(offering("2.3.0"));
  finishCheck();
  heldCheck = null;
  await settle();
  out.updateLine.checked = line();
  out.updateLine.banner = api.updateBanner();
  heldCheck = Promise.reject(new Error("link lost"));
  out.updateLine.linkLost = await clicked("check-update", offering("2.3.0"));
  heldCheck = null;
  out.updateLine.noGithub = await clicked("check-update", offering("2.3.0"), { available: false, version: null, checked: false });
  out.updateLine.newerAfterThat = await lands(offering("2.4.0"));
  out.updateLine.skipped = await clicked("skip-update", offering("2.4.0", true));
  out.updateLine.newerAfterSkip = await lands(offering("2.5.0"));
  api.installUpdate();
  await settle();
  out.updateLine.installing = line();
  out.updateLine.newerAfterInstall = await lands(offering("2.6.0"));
  // the monitor goes on offering a release that was skipped, and Settings is the one place left to install it from
  await lands(offering("2.6.0", true));
  S.update = { text: "" };
  out.updateLine.skippedOnOffer = line();
  api.installUpdate();
  await settle();
  out.updateLine.installSkipped = line();
  await clicked("skip-update", offering("2.6.0", true));
  out.updateLine.skipSkipped = line();

  // 2. The note under Start with Windows: a page loaded on #settings is drawn before the state says it is a dev instance.
  reset();
  S.update = { text: "" };
  S.skipped = "";
  const hinted = () => ({ text: startup, writes: startupWrites });
  const devState = Object.assign(offering(null), { dev: true });
  await opens("#settings");
  out.startupHint = { before: hinted() };
  await lands(devState);
  out.startupHint.dev = hinted();
  await lands(devState);
  out.startupHint.sameState = hinted();
  await lands(offering(null));
  out.startupHint.notDev = hinted();
  await lands(devState);
  await opens("#settings");
  out.startupHint.drawnAgain = hinted();

  // 3. The supporters: a list that failed is asked for at the next visit, not on every state, and one that worked is not asked for again.
  reset();
  S.supporters = null;
  S.supportersRequested = false;
  const listed = () => ({ asks, unavailable: /unavailable/.test(supportersBox.innerHTML), named: /Ada/.test(supportersBox.innerHTML) });
  const works = answer(200, { supporters: ["Ada"] });
  stateNow = offering(null);
  supportersReply = answer(200, { supporters: [], error: "the list could not be fetched" });
  await opens("#about");
  out.supporters = { failed: listed() };
  await lands(offering(null));
  out.supporters.sameVisit = listed();
  supportersReply = works;
  await opens("#about");
  out.supporters.nextVisit = listed();
  await opens("#about");
  out.supporters.visitAfterThat = listed();
  S.supporters = null;
  S.supportersRequested = false;
  supportersReply = () => Promise.reject(new Error("link lost"));
  await opens("#about");
  out.supporters.linkLost = listed();
  supportersReply = works;
  await opens("#about");
  out.supporters.afterLinkLost = listed();

  box.location.hash = saved.hash;
  elements.main = saved.main;
  box.fetch = saved.fetch;
  box.clearTimeout = saved.clear;
  box.document.querySelector = saved.query;
  S.page = null;
  S.formKey = null;
  S.update = { text: "" };
  S.skipped = "";
  S.supporters = null;
  reset();
}

// ── a running update on Settings (#58): the steps, the bar, the sizes, the status line, and when the page asks ─────────────────
// Every record is made up, shaped as GET /api/update/status answers (update_check.UpdateProgress.snapshot). It runs after the
// other scenarios and puts back what it changes, so they never see a run.
const UPDATE_NOW = Date.UTC(2026, 10, 26, 16, 0);
const OFFERED = "2.4.0";
const record = (extra) => Object.assign({ phase: "downloading", version: OFFERED, done: 0, total: null, age_s: 1, idle_s: 0,
  stalled: false, reason: null, failed_in: null, http_status: null, limit_mb: 512, timeout_s: 60 }, extra || {});
const unesc = (text) => String(text).replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
// What the page shows for a record: the view, the parts and the block's markup ("" for nothing).
function runOf(a, p, update, offered, hold) {
  const view = a.progressView(Object.assign(a.updateProgressState(), p), UPDATE_NOW, offered === undefined ? OFFERED : offered, update, hold);
  if (!view) {
    return { view: null, html: "" };
  }
  const parts = a.progressParts(view);
  const html = a.progressHtml(parts);
  const chips = [...html.matchAll(/<span class="nm-chip([^"]*)" data-tone="([^"]*)" data-step="([^"]*)">/g)];
  return {
    kind: view.kind, phase: view.phase, busy: view.busy, tone: parts.tone, err: parts.err, size: parts.size, text: parts.text, line: parts.line,
    now: parts.now, pending: parts.bar.pending, hot: parts.bar.hot, sig: parts.barSig,
    lit: (parts.cells.match(/class="on"/g) || []).length, part: (parts.cells.match(/class="part"/g) || []).length,
    partFill: (/--f:([0-9.]+)%/.exec(parts.cells) || [])[1] || null,
    steps: chips.map((m) => m[3]), tones: chips.map((m) => m[2]), classes: chips.map((m) => m[1].trim()), html
  };
}
// A block as the browser holds it (Settings' by default; #114: the banner's, by its id): writing its markup makes its parts,
// which keep their data-sig and count their writes.
function fakeBlock(id) {
  const box = element(id || "set-update-progress");
  box.hidden = true;
  box.className = "nm-uprog";
  let html = "";
  let parts = {};
  const counts = { box: 0, steps: 0, cells: 0, size: 0, line: 0 };
  const part = (name, sig, extra) => {
    const el = element(name);
    let inner = "";
    Object.defineProperty(el, "innerHTML", { get: () => inner, set: (v) => { inner = v; counts[name] += 1; } });
    if (sig !== null) { el.setAttribute("data-sig", sig); }
    Object.assign(el, extra || {});
    return el;
  };
  Object.defineProperty(box, "innerHTML", {
    get: () => html,
    set: (value) => {
      html = value;
      counts.box += 1;
      parts = {};
      if (!value) { return; }
      const sig = (name) => { const m = new RegExp('data-part="' + name + '"[^>]*? data-sig="([^"]*)"').exec(value); return m ? unesc(m[1]) : null; };
      const cellsSig = /class="nm-cells[^"]*" aria-hidden="true" data-sig="([^"]*)"/.exec(value);
      parts.steps = part("steps", sig("steps"));
      parts.cells = part("cells", cellsSig ? unesc(cellsSig[1]) : null, { className: /class="(nm-cells[^"]*)"/.exec(value)[1] });
      if (/data-pending=""/.test(value)) { parts.cells.setAttribute("data-pending", ""); }
      parts.bar = part("bar", null);
      for (const name of ["aria-valuenow", "aria-valuetext"]) {
        const m = new RegExp('role="progressbar"[^>]*? ' + name + '="([^"]*)"').exec(value);
        if (m) { parts.bar.setAttribute(name, unesc(m[1])); }
      }
      parts.bar.querySelector = (sel) => (sel === ".nm-cells" ? parts.cells : null);
      parts.size = part("size", sig("size"));
      parts.line = part("line", sig("line"), { className: /<p class="(nm-status[^"]*)" role="status"/.exec(value)[1] });
    },
  });
  box.querySelector = (sel) => ({ '[data-part="steps"]': parts.steps, '[data-part="bar"]': parts.bar, '[data-part="size"]': parts.size,
    '[data-part="line"]': parts.line })[sel] || null;
  return { box, counts, parts: () => parts };
}

async function updateProgress() {
  const saved = {
    hash: box.location.hash, main: elements.main, fetch: box.fetch, set: box.setTimeout, clear: box.clearTimeout,
    query: box.document.querySelector, visibility: box.document.visibilityState, progress: S.progress, update: S.update
  };
  const a = api;
  const U = {};
  const R = (extra) => ({ status: record(extra) });                // the page's state after one answer
  const SUB = Object.freeze({ text: "" });                           // the S.update a run or a failure was drawn over

  // 1. the bytes and the bar: 4.2 of 21.0 MB, a sixth of the cells and part of the next; done floored and the total rounded,
  // so the done never reads the total's figure before the end
  U.bytes = {
    fifth: runOf(a, R({ done: 4404020, total: 22020096 })),
    nearlyRoundsUp: runOf(a, R({ done: 22015000, total: 22020096 })),
    midTenth: runOf(a, R({ done: 4466934, total: 22020096 })),     // 4.26 MB: floored 4.2, rounded 4.3
    sameTenth: runOf(a, R({ done: 22030000, total: 22060000 })),
    sameTenthEnd: runOf(a, R({ done: 22060000, total: 22060000 })),
    whole: runOf(a, R({ done: 22020096, total: 22020096 })),
    nothingYet: runOf(a, R({ done: 0, total: 22020096 })),
    sizes: [[4404020, 22020096], [22015000, 22020096], [22030000, 22060000], [0, 1048576], [1048575, 1048576], [104857, 104857600]]
      .map(([done, total]) => a.updateSizes(done, total)),
  };
  // 2. an unknown size is the theme's pending bar; before the first byte it says it is connecting
  U.unknown = {
    soFar: runOf(a, R({ done: 4404020, total: null })),
    connecting: runOf(a, R({ done: 0, total: null })),
    stalledUnknown: runOf(a, R({ done: 4404020, total: null, stalled: true })),
  };
  // 3. the steps of every phase, and of a failure in each step
  U.steps = {
    connecting: runOf(a, R({})), downloading: runOf(a, R({ done: 9, total: 99 })), stalled: runOf(a, R({ done: 9, total: 99, stalled: true })),
    checking: runOf(a, R({ phase: "checking", done: 99, total: 99 })), starting: runOf(a, R({ phase: "starting", done: 99, total: 99 })),
    restarting: runOf(a, R({ phase: "restarting", done: 99, total: 99 })),
  };
  const failed = (reason, failedIn, extra) => runOf(a, Object.assign(R(Object.assign({ phase: "failed", reason, failed_in: failedIn, done: 9, total: 99 }, extra || {})), { failOver: SUB, failFor: OFFERED }), SUB);
  U.failedIn = {
    downloading: failed("cut_short", "downloading"), checking: failed("digest", "checking", { done: 99 }),
    starting: failed("helper", "starting", { done: 99 }), restarting: failed("error", "restarting", { done: 99 }), none: failed("error", null),
  };
  // 4. a stall and each failure say so, every code in its own words
  const CODES = ["timeout", "network", "http", "redirect", "too_large", "cut_short", "digest", "rejected", "helper", "local", "error"];
  U.failures = {};
  for (const code of CODES) {
    U.failures[code] = failed(code, "downloading", { http_status: code === "http" ? 404 : code === "redirect" ? 302 : null });
  }
  U.failures.unknownCode = failed("not-a-code", "downloading");
  U.failures.httpWithoutStatus = failed("http", "downloading");
  U.failures.tooLargeAnnounced = failed("too_large", "downloading", { done: 0, total: 600 * 1048576 });
  U.failures.rejectedNoVersion = failed("rejected", "downloading", { version: null, done: 0, total: null });
  U.stall = runOf(a, R({ done: 7759462, total: 22020096, stalled: true }));
  // 5. the release on offer only
  U.offer = {
    otherVersion: runOf(a, R({ version: "2.3.0", done: 9, total: 99 })),
    otherVersionFailed: runOf(a, Object.assign(R({ phase: "failed", reason: "network", version: "2.3.0" }), { failOver: SUB }), SUB),
    nothingOnOffer: runOf(a, R({ done: 9, total: 99 }), undefined, ""),
    idle: runOf(a, R({ phase: "idle", version: null, age_s: 0 })),
    none: runOf(a, Object.assign(R({ done: 9, total: 99 }), { none: true })),
  };
  // 5b. a failure that names no version is the release's that was on offer when it was shown, not a newer one found later
  {
    const noVersion = Object.assign(R({ phase: "failed", reason: "rejected", version: null, failed_in: "downloading", done: 0, total: null }),
      { failOver: SUB, failFor: OFFERED });
    U.noVersion = { underItsOffer: runOf(a, noVersion, SUB), underANewerOne: runOf(a, noVersion, SUB, "2.5.0"),
      named: runOf(a, Object.assign({}, noVersion, { status: record({ phase: "failed", reason: "network", failed_in: "downloading" }), failFor: "" }), SUB) };
  }
  // 6. just after a click: a record with no run yet, or a failure older than the click, is the click's run not begun; a run
  // that is going is shown as it is, however old
  const clicked = (ago, extra, p) => runOf(a, Object.assign({ clickedAt: UPDATE_NOW - ago, failOver: SUB }, R(extra), p || {}), SUB);
  U.afterClick = {
    nothingYet: runOf(a, { clickedAt: UPDATE_NOW - 200, status: null }),
    idle: clicked(500, { phase: "idle", version: null, age_s: 0 }),
    olderFailure: clicked(1000, { phase: "failed", reason: "network", age_s: 40 }),
    newFailure: clicked(2000, { phase: "failed", reason: "network", age_s: 1.5 }),
    olderRun: clicked(1000, { phase: "downloading", done: 4404020, total: 22020096, age_s: 60 }),
    graceOver: clicked(3500, { phase: "idle", version: null, age_s: 0 }),
  };
  // 7. the link lost while the update downloads, or once the monitor has begun to close for it; never with no run
  const missed = (active, misses, extra) => runOf(a, Object.assign(R(extra), { misses, active }));
  U.lost = {
    downloading: missed("downloading", 3, { done: 4404020, total: 22020096 }),
    checking: missed("checking", 3, { phase: "checking", done: 99, total: 99 }),
    restarting: missed("restarting", 3, { phase: "restarting", done: 99, total: 99 }),
    starting: missed("starting", 3, { phase: "starting", done: 99, total: 99 }),
    twoMisses: missed("downloading", 2, { done: 4404020, total: 22020096 }),
    noRun: missed("", 3, { phase: "idle", version: null }),
    afterClickNoAnswer: runOf(a, { clickedAt: UPDATE_NOW - 1500, active: "downloading", misses: 3, status: null }),
  };
  // 8. the owner's hold on the Check step: 0 by default (the Check chip shows done at once), and a hold shows it a while
  const held = (ago, hold) => runOf(a, Object.assign(R({ phase: "starting", done: 99, total: 99 }), { checkAt: UPDATE_NOW - ago }), undefined, undefined, hold);
  U.hold = { constant: a.UPDATE_CHECK_HOLD_MS, byDefault: held(300), holding: held(300, 1000), heldLongEnough: held(1500, 1000) };
  // 9. a failure lasts until the next click on an update button gives S.update a new answer
  U.lasts = {
    sameAnswer: failed("network", "downloading"),
    newAnswer: runOf(a, Object.assign(R({ phase: "failed", reason: "network", failed_in: "downloading" }), { failOver: SUB }), { text: "Checking…", lang: "en" }),
    neverShown: runOf(a, R({ phase: "failed", reason: "network", failed_in: "downloading" }), SUB),
  };
  // 10. the texts are the catalog's when they are drawn, not when the page loaded
  {
    const key = "settings.update.progress.failed.network";
    const was = EN_CATALOG.fallback[key];
    EN_CATALOG.fallback[key] = "Changed after the page loaded.";
    U.drawnAtDrawTime = failed("network", "downloading").line;
    EN_CATALOG.fallback[key] = was;
  }

  // 11. the bar's data-sig moves with the part of a cell: a block that arrives redraws the cells even when no cell fills
  {
    const block = fakeBlock();
    const parts = (extra) => a.progressParts(a.progressView(Object.assign(a.updateProgressState(), R(extra)), UPDATE_NOW, OFFERED, SUB));
    a.patchUpdateBlock(block.box, parts({ done: 4404020, total: 22020096 }));
    const first = Object.assign({}, block.counts);
    a.patchUpdateBlock(block.box, parts({ done: 4404020, total: 22020096 }));
    const same = Object.assign({}, block.counts);
    a.patchUpdateBlock(block.box, parts({ done: 4500000, total: 22020096 }));
    const partMoved = Object.assign({}, block.counts);
    const cellsHtml = block.parts().cells.innerHTML;
    a.patchUpdateBlock(block.box, parts({ phase: "checking", done: 22020096, total: 22020096 }));
    const nextStep = Object.assign({}, block.counts);
    a.patchUpdateBlock(block.box, null);
    U.patches = { first, same, partMoved, nextStep, cellsHtml, hiddenAfter: block.box.hidden, emptyAfter: block.box.innerHTML === "" };
  }
  // 11b. one block drawn once and patched for the rest of the run keeps what a screen reader and the theme read in step: the
  // bar's figures, its pending mark, the hot bar and the line's error tone
  {
    const block = fakeBlock();
    const parts = (p) => a.progressParts(a.progressView(Object.assign(a.updateProgressState(), p), UPDATE_NOW, OFFERED, SUB));
    const read = () => {
      const q = block.parts();
      return { now: q.bar.getAttribute("aria-valuenow"), text: q.bar.getAttribute("aria-valuetext"), pending: q.cells.getAttribute("data-pending") !== null,
        cells: q.cells.className, line: q.line.className };
    };
    a.patchUpdateBlock(block.box, parts(R({ done: 0, total: null })));
    const connecting = read();
    a.patchUpdateBlock(block.box, parts(R({ done: 4404020, total: 22020096 })));
    const sized = read();
    a.patchUpdateBlock(block.box, parts(Object.assign(R({ phase: "failed", reason: "cut_short", failed_in: "downloading", done: 4404020, total: 22020096 }),
      { failOver: SUB, failFor: OFFERED })));
    const failedRun = read();
    a.patchUpdateBlock(block.box, parts(R({ done: 1048576, total: 22020096 })));
    const newRun = read();
    U.patched = { connecting, sized, failed: failedRun, newRun, draws: block.counts.box };
  }

  // The page's real paths, against a recording monitor: Settings opened, the asks, the clicks.
  const main = element("main");
  const statusLine = element("set-update-status");
  const install = element("install");
  const skip = element("skip");
  let block = fakeBlock();
  let drawn = "";
  Object.defineProperty(main, "innerHTML", { get: () => drawn, set: (html) => { drawn = html; } });
  main.querySelector = (sel) => ({ "#set-update-progress": block.box, "#set-update-status": statusLine,
    '[data-action="install-update"]': install, '[data-action="skip-update"]': skip })[sel] || null;
  elements.main = main;
  box.document.querySelector = (sel) => (sel === "#main" ? main : null);
  const timers = [];
  box.setTimeout = (fn, ms) => { timers.push({ fn, ms }); return timers.length; };
  box.clearTimeout = () => {};
  const calls = [];
  let replies = {};
  box.fetch = (url, init) => {
    const key = ((init && init.method) || "GET") + " " + url;
    if (/\/api\/update\//.test(key)) { calls.push(key); }
    const hit = typeof replies[key] === "function" ? replies[key]() : replies[key];
    if (hit === "lost") { return Promise.reject(new Error("link lost")); }
    if (hit === "hang") { return new Promise(() => {}); }
    return answer(...(hit || [404, { error: "not in this test" }]))();
  };
  const offering = (version) => ({ state: { status: "live" }, settings: {}, model_names: {},
    update: version ? { available: true, version, skipped: false, skip_version: null, info: { version, can_self_update: true } } : { available: false } });
  const STATUS = "GET /api/update/status";
  const fresh = (version) => {
    reset();
    S.update = { text: "" };
    S.skipped = "";
    S.progress = a.updateProgressState();
    S.data = offering(version === undefined ? OFFERED : version);
    block = fakeBlock();
    calls.length = 0;
    timers.length = 0;
    install.removeAttribute("aria-disabled");
    statusLine.hidden = false;
  };
  const opens = async (hash) => { box.location.hash = hash; S.page = null; api.renderPage(); await settle(); };
  const look = () => ({
    shown: !block.box.hidden, cls: block.box.className, html: block.box.innerHTML, line: statusLine.textContent, lineHidden: !!statusLine.hidden,
    busy: install.getAttribute("aria-disabled"), calls: calls.slice(), quick: timers.filter((t) => t.ms === a.UPDATE_POLL_MS).length,
    said: Object.keys(block.parts()).length ? block.parts().line.getAttribute("data-sig") : null,
    size: Object.keys(block.parts()).length ? block.parts().size.getAttribute("data-sig") : null,
    steps: Object.keys(block.parts()).length ? [...block.parts().steps.getAttribute("data-sig").matchAll(/data-step="(\w+)"/g)].map((m) => m[1]) : null
  });
  // the page's clock, for the checks that need age_s to grow with it (the vm's Date.now, put back after each)
  const VMDate = vm.runInContext("Date", box);
  const realNow = VMDate.now;
  let clock = 0;
  const useClock = (at) => { clock = at; VMDate.now = () => clock; };
  const realClock = () => { VMDate.now = realNow; };
  const tickClock = async (ms) => { clock += ms; a.updateTick(); await settle(); };
  // the quick asks that are due (any other timer the page set is dropped: nothing here waits on one)
  const fire = async () => { const due = timers.filter((t) => t.ms === a.UPDATE_POLL_MS); timers.length = 0; due.forEach((t) => t.fn()); await settle(); };
  const tickAfter = async (ms) => { S.progress.askedAt = Date.now() - ms; a.updateTick(); await settle(); };

  // 12. a page opened while an update runs shows it at its first ask, and asks again in half a second
  fresh();
  replies = { [STATUS]: [200, record({ done: 4404020, total: 22020096, age_s: 3 })] };
  await opens("#settings");
  U.flow = { opened: look() };
  await fire();
  U.flow.again = look();
  replies[STATUS] = [200, record({ phase: "idle", version: null, done: 0, total: null, age_s: 0 })];
  await fire();
  U.flow.idle = look();                                               // no run: today's line, and no quick ask
  await tickAfter(1000);
  U.flow.tickEarly = look();
  await tickAfter(3000);
  U.flow.tickDue = look();
  box.document.visibilityState = "hidden";
  await tickAfter(9000);
  a.askUpdateStatus();
  await settle();
  U.flow.hidden = look();
  box.document.visibilityState = "visible";
  S.page = "overview";
  S.skipped = OFFERED;                                              // #114: a banner would ask; this page has none
  await tickAfter(9000);
  a.askUpdateStatus();
  await settle();
  U.flow.otherPage = look();
  S.skipped = "";
  S.page = "settings";
  S.data = offering(null);
  await tickAfter(9000);
  U.flow.noOffer = look();
  S.data = offering(OFFERED);
  replies[STATUS] = [404, { error: "not found" }];
  await tickAfter(9000);
  await tickAfter(9000);
  U.flow.notFound = look();
  fresh();
  replies = { [STATUS]: [501, { error: "update status is not available" }] };
  await opens("#settings");
  await tickAfter(9000);
  U.flow.notAvailable = Object.assign(look(), { none: S.progress.none });
  // a page change stops the quick asks
  fresh();
  replies = { [STATUS]: [200, record({ done: 9, total: 99 })] };
  await opens("#settings");
  const quickBefore = timers.filter((t) => t.ms === a.UPDATE_POLL_MS).length;
  const cleared = [];
  box.clearTimeout = (id) => { cleared.push(id); };
  const pending = S.progress.timer;
  S.skipped = OFFERED;                                              // #114: About without its banner, so no place for the run
  await opens("#about");                                            // another page: the quick ask is called off
  const timerAfter = S.progress.timer;
  box.clearTimeout = () => {};
  await fire();                                                     // and a timer that fires anyway asks nothing there
  U.flow.pageChange = { quickBefore, calledOff: pending > 0 && cleared.indexOf(pending) >= 0, timer: timerAfter, calls: calls.slice() };
  S.skipped = "";

  // 13. Install update: the start at once, then the run; a second click sends nothing; a check's answer shows under the run;
  // the failure that ends it shows until the next click on an update button
  fresh();
  replies = {
    [STATUS]: [200, record({ phase: "failed", reason: "network", failed_in: "downloading", age_s: 40 })],
    "POST /api/update/check": [200, { ok: true, result: { available: true, version: OFFERED, checked: true } }],
    "GET /api/state": [200, offering(OFFERED)],
    "POST /api/update/apply": [200, { ok: true, result: { started: true, mode: "installer" } }],
    "POST /api/update/skip": [200, { ok: true }],
  };
  await opens("#settings");
  U.click = { oldFailure: look() };
  api.settingsClick(click("check-update"));
  await settle();
  U.click.checked = look();
  calls.length = 0;
  api.settingsClick(click("install-update"));
  await settle();
  U.click.started = look();                                          // the record still has the old failure: the start shows
  replies[STATUS] = [200, record({ done: 4404020, total: 22020096, age_s: 0.4 })];
  await fire();
  U.click.running = look();
  calls.length = 0;
  api.settingsClick(click("install-update"));
  await settle();
  U.click.secondClick = look();
  api.settingsClick(click("check-update"));
  await settle();
  U.click.checkDuringRun = look();
  replies[STATUS] = [200, record({ phase: "failed", reason: "cut_short", failed_in: "downloading", done: 4404020, total: 22020096, age_s: 0 })];
  await fire();
  U.click.failed = look();
  api.settingsClick(click("skip-update"));
  await settle();
  U.click.skipped = look();
  // a run the tray starts later shows, and its failure shows in turn
  S.update = { text: "" };
  replies[STATUS] = [200, record({ done: 9, total: 99, age_s: 0.2 })];
  await tickAfter(9000);
  U.click.trayRun = look();
  replies[STATUS] = [200, record({ phase: "failed", reason: "helper", failed_in: "starting", done: 99, total: 99, age_s: 0 })];
  await fire();
  U.click.trayFailed = look();

  // 14. the link lost: three asks with no answer
  const losing = async (rec) => {
    fresh();
    replies = { [STATUS]: [200, rec] };
    await opens("#settings");
    replies[STATUS] = "lost";
    const seen = [];
    for (let i = 0; i < 3; i++) {
      await fire();
      await tickAfter(9000);
      seen.push(look());
    }
    await tickAfter(9000);
    return { seen, after: look() };
  };
  U.linkLost = {
    downloading: await losing(record({ done: 4404020, total: 22020096 })),
    restarting: await losing(record({ phase: "restarting", done: 99, total: 99 })),
    idle: await losing(record({ phase: "idle", version: null })),
  };

  // 16. question 4: a failure that a click ended does not come back with its run's next answer; a later run's failure shows
  // (the tray started it, and it failed before an ask saw it going), and ends at a click in turn
  const failure = (extra) => record(Object.assign({ phase: "failed", reason: "network", failed_in: "downloading" }, extra));
  fresh();
  useClock(UPDATE_NOW);
  replies = {
    [STATUS]: [200, failure({ age_s: 40 })],
    "POST /api/update/check": [200, { ok: true, result: { available: true, version: OFFERED, checked: true } }],
    "GET /api/state": [200, offering(OFFERED)],
  };
  await opens("#settings");
  U.again = { shown: look() };
  api.settingsClick(click("check-update"));
  await settle();
  U.again.checked = look();
  replies[STATUS] = [200, failure({ age_s: 43 })];
  await tickClock(3000);
  U.again.sameRun = look();
  replies[STATUS] = [200, failure({ reason: "http", http_status: 404, age_s: 0.8 })];
  await tickClock(3000);
  U.again.laterRun = look();
  api.settingsClick(click("check-update"));
  await settle();
  replies[STATUS] = [200, failure({ reason: "http", http_status: 404, age_s: 3.8 })];
  await tickClock(3000);
  U.again.laterRunEnded = look();
  realClock();

  // 17. the same failure with no version, then a newer release on offer (the six-hourly check found it) and no click
  fresh();
  useClock(UPDATE_NOW);
  replies = { [STATUS]: [200, failure({ reason: "rejected", version: null, done: 0, total: null, age_s: 9 })] };
  await opens("#settings");
  U.newerOffer = { shown: look() };
  S.data = offering("2.5.0");
  replies[STATUS] = [200, failure({ reason: "rejected", version: null, done: 0, total: null, age_s: 12 })];
  await tickClock(3000);
  U.newerOffer.after = look();
  realClock();

  // 18. the link back after it was lost: the run shows again, asked every half second; misses count only in a row
  const back = await losing(record({ done: 4404020, total: 22020096 }));
  replies[STATUS] = [200, record({ done: 5404020, total: 22020096, age_s: 30 })];
  await tickAfter(9000);
  U.linkBack = { lost: back.after, back: look() };
  fresh();
  replies = { [STATUS]: [200, record({ done: 4404020, total: 22020096 })] };
  await opens("#settings");
  for (let i = 0; i < 3; i++) {
    replies[STATUS] = "lost";
    await fire();
    replies[STATUS] = [200, record({ done: 4404020 + i, total: 22020096 })];
    await fire();
  }
  U.linkBack.spread = look();

  // 19. Install update again over a shown failure: the block stays, as the new run's start, while the click is answered (the
  // card neither drops to the one line nor grows back); the new run's failure shows at its first answer, even within a second
  // of the last; any other answer shows in its place; an answer that never comes leaves the line after the grace
  const STARTED = [200, { ok: true, result: { started: true, mode: "installer" } }];
  const rerun = async (applied, then) => {
    fresh();
    useClock(UPDATE_NOW);
    replies = { [STATUS]: [200, failure({ done: 0, total: null, age_s: 0.5 })], "POST /api/update/apply": applied };
    await opens("#settings");
    const shown = look();
    clock += 300;
    calls.length = 0;
    api.settingsClick(click("install-update"));
    const asking = look();                                          // the click's POST is on its way
    replies[STATUS] = then;
    clock += 100;
    await settle();
    return { shown, asking, answered: look() };
  };
  U.rerun = {
    failedAgain: await rerun(STARTED, [200, failure({ reason: "cut_short", done: 4404020, total: 22020096, age_s: 0 })]),
    started: await rerun(STARTED, "hang"),                          // the monitor started it; its record not asked yet
    browser: await rerun([200, { ok: true, result: { started: false, mode: "browser" } }], "hang"),
    linkLost: await rerun("lost", "hang"),
    hung: await rerun("hang", "hang"),
  };
  await tickClock(a.UPDATE_CLICK_GRACE_MS + 500);
  U.rerun.hung.afterGrace = look();
  realClock();

  // 20. the run in the update banner (#114), on About: aboutPage keeps its banner in step by hand, so the page's own path runs
  // here (renderPage, aboutPage, syncAboutBanner, syncBannerRun). Each time the banner's markup changes, its slot is replaced
  // as replaceHtml does: a fresh banner, with an empty hidden block, its line as the markup has it and a free Update now.
  const bmain = element("main");
  let bdrawn = "";
  Object.defineProperty(bmain, "innerHTML", { get: () => bdrawn, set: (html) => { bdrawn = html; } });
  const aboutSlot = element("about-update");
  let slotHtml = "";
  let bblock = fakeBlock("update-banner-progress");
  let bline = element("banner-line");
  let bnow = element("banner-now");
  let rebuilt = 0;
  Object.defineProperty(aboutSlot, "innerHTML", { get: () => slotHtml, set: (html) => {
    slotHtml = html;
    rebuilt += 1;
    bblock = fakeBlock("update-banner-progress");
    bline = element("banner-line");
    bline.textContent = unesc((/<p class="nm-status" role="status"[^>]*>([^<]*)<\/p>/.exec(html) || ["", ""])[1]);
    bnow = element("banner-now");
  } });
  bmain.querySelector = (sel) => {
    if (sel === "#about-update") { return aboutSlot; }
    if (slotHtml.indexOf('id="update-banner-progress"') < 0) { return null; }
    return ({ "#update-banner-progress": bblock.box, ".nm-update > .nm-status": bline, '.nm-update [data-action="update-now"]': bnow })[sel] || null;
  };
  const toBanner = () => {
    elements.main = bmain;
    box.document.querySelector = (sel) => (sel === "#main" ? bmain : null);
    slotHtml = "";
    aboutSlot.removeAttribute("data-sig");                          // a banner drawn by an earlier check is not this one's
    rebuilt = 0;
    S.supporters = { supporters: [] };                              // About's list is not this check's
    S.supportersRequested = true;
  };
  const toSettings = () => {
    elements.main = main;
    box.document.querySelector = (sel) => (sel === "#main" ? main : null);
  };
  const bopens = async () => { box.location.hash = "#about"; S.page = null; api.renderPage(); await settle(); };
  const blook = () => {
    const parts = bblock.parts();
    const has = Object.keys(parts).length > 0;
    return {
      shown: !bblock.box.hidden, cls: bblock.box.className, line: bline.textContent, lineHidden: !!bline.hidden,
      busy: bnow.getAttribute("aria-disabled"), calls: calls.slice(), quick: timers.filter((t) => t.ms === a.UPDATE_POLL_MS).length,
      said: has ? parts.line.getAttribute("data-sig") : null, size: has ? parts.size.getAttribute("data-sig") : null,
      steps: has ? [...parts.steps.getAttribute("data-sig").matchAll(/data-step="(\w+)"/g)].map((m) => m[1]) : null,
      banner: slotHtml.indexOf('class="nm-update"') >= 0, rebuilt, draws: bblock.counts.box,
      slot: (/<div class="nm-uprog" id="update-banner-progress"[^>]*><\/div>/.exec(slotHtml) || [""])[0],
    };
  };
  const IDLE = [200, record({ phase: "idle", version: null, done: 0, total: null, age_s: 0 })];

  // 20a. Update now: the start at once, then the run, its steps through to Restart, asked every half second; the banner's line
  // hidden while it is the run's; Update now busy
  fresh();
  toBanner();
  replies = { [STATUS]: IDLE, "POST /api/update/apply": STARTED, "POST /api/update/skip": [200, { ok: true }],
    "GET /api/state": [200, offering(OFFERED)] };
  await bopens();
  U.banner = { opened: blook() };                                   // asked at once; no run: today's banner
  calls.length = 0;
  a.updateAction("update-now");
  await settle();
  U.banner.started = blook();
  replies[STATUS] = [200, record({ done: 4404020, total: 22020096, age_s: 0.4 })];
  await fire();
  U.banner.running = blook();
  // 20b. a second Update now sends nothing while the run goes
  calls.length = 0;
  a.updateAction("update-now");
  await settle();
  U.banner.secondClick = blook();
  replies[STATUS] = [200, record({ phase: "checking", done: 22020096, total: 22020096, age_s: 1 })];
  await fire();
  U.banner.checking = blook();
  replies[STATUS] = [200, record({ phase: "restarting", done: 22020096, total: 22020096, age_s: 2 })];
  await fire();
  U.banner.restarting = blook();
  // Skip this version still works during a run: the banner goes at once (Settings keeps the run)
  calls.length = 0;
  a.updateAction("update-skip");
  await settle();
  U.banner.skipped = blook();

  // 20c. Update now over a failure that shows: the block stays, as the new run's start, while the click is answered (the
  // banner is drawn again with the Installing… line, and its fresh slot is filled at once); an answer that opened the browser
  // ends it and shows in its place, and an answer that never comes leaves the line once the click's grace is over
  const brerun = async (applied) => {
    fresh();
    toBanner();
    useClock(UPDATE_NOW);
    replies = { [STATUS]: [200, failure({ done: 0, total: null, age_s: 0.5 })], "POST /api/update/apply": applied };
    await bopens();
    const shown = blook();
    clock += 300;
    calls.length = 0;
    replies[STATUS] = "hang";
    a.updateAction("update-now");
    const asking = blook();                                         // the click's POST is on its way
    clock += 100;
    await settle();
    return { shown, asking, answered: blook() };
  };
  U.bannerRerun = { browser: await brerun([200, { ok: true, result: { started: false, mode: "browser" } }]), hung: await brerun("hang") };
  await tickClock(a.UPDATE_CLICK_GRACE_MS + 500);
  U.bannerRerun.hung.afterGrace = blook();
  realClock();

  // 20d. the link lost: three asks with no answer
  const blosing = async (rec) => {
    fresh();
    toBanner();
    replies = { [STATUS]: [200, rec] };
    await bopens();
    replies[STATUS] = "lost";
    const seen = [];
    for (let i = 0; i < 3; i++) {
      await fire();
      await tickAfter(9000);
      seen.push(blook());
    }
    await tickAfter(9000);
    return { seen, after: blook() };
  };
  U.bannerLost = {
    downloading: await blosing(record({ done: 4404020, total: 22020096 })),
    restarting: await blosing(record({ phase: "restarting", done: 99, total: 99 })),
  };

  // 20e. which pages ask: every page while its banner shows (owner question 1 on #114), Settings once its form is drawn; none
  // with the release skipped (here, or in the monitor's settings), the window hidden, nothing on offer, or no status route
  const asksOn = async (page, setup) => {
    fresh();
    replies = { [STATUS]: IDLE };
    S.page = page;
    S.formKey = page === "about" || page === "settings" ? page : null;
    if (setup) { setup(); }
    const wanted = { open: a.updateHostOpen(), wanted: a.updateAsksWanted() };
    a.askUpdateStatus();
    await settle();
    box.document.visibilityState = "visible";
    return Object.assign(wanted, { calls: calls.slice() });
  };
  toSettings();
  U.bannerAsks = {};
  for (const page of ["overview", "limits", "cost", "efficiency", "history", "about", "settings"]) {
    U.bannerAsks[page] = await asksOn(page);
  }
  U.bannerAsks.settingsNotDrawn = await asksOn("settings", () => { S.formKey = null; });
  U.bannerAsks.skippedHere = await asksOn("overview", () => { S.skipped = OFFERED; });
  U.bannerAsks.skippedInSettings = await asksOn("overview", () => { S.data.update.skipped = true; });
  U.bannerAsks.hidden = await asksOn("overview", () => { box.document.visibilityState = "hidden"; });
  U.bannerAsks.nothingOnOffer = await asksOn("cost", () => { S.data = offering(null); });
  U.bannerAsks.noInfo = await asksOn("history", () => { delete S.data.update.info; });   // a release the monitor cannot install
  for (const [name, status] of [["notFound", 404], ["notAvailable", 501]]) {
    fresh();
    replies = { [STATUS]: [status, { error: "no such route" }] };
    S.page = "overview";
    a.askUpdateStatus();
    await settle();
    await tickAfter(9000);
    a.askUpdateStatus();
    await settle();
    U.bannerAsks[name] = { calls: calls.slice(), none: S.progress.none };
  }
  S.skipped = "";

  // 20f. a page change: Settings with a run, then About with its banner. The quick ask is called off, the banner draws the run
  // it knows as it opens (before any answer: the route hangs from here) and asks at once.
  fresh();
  toSettings();
  replies = { [STATUS]: [200, record({ done: 4404020, total: 22020096 })] };
  await opens("#settings");
  {
    const quickBefore = timers.filter((t) => t.ms === a.UPDATE_POLL_MS).length;
    const cleared = [];
    box.clearTimeout = (id) => { cleared.push(id); };
    const pendingTimer = S.progress.timer;
    replies[STATUS] = "hang";
    calls.length = 0;
    toBanner();
    await bopens();
    box.clearTimeout = () => {};
    U.flow.toBanner = Object.assign(blook(), { quickBefore, calledOff: pendingTimer > 0 && cleared.indexOf(pendingTimer) >= 0,
      askedAt: S.progress.askedAt });
  }
  toSettings();

  // 15. the banner and the line under the buttons are what they were, with a run and without
  fresh();
  S.data = Object.assign(offering(OFFERED), { update: { available: true, version: OFFERED, url: RELEASE, can_self_update: true, skipped: false, skip_version: "", info: { version: OFFERED } } });
  S.update = { text: "Downloading and checking the update; if it checks out, the monitor closes and restarts by itself.", lang: "en", version: OFFERED };
  const without = { banner: a.updateBanner(), line: a.updateLine() };
  S.progress = Object.assign(a.updateProgressState(), { status: record({ done: 4404020, total: 22020096 }), clickedAt: Date.now() });
  U.untouched = { without, with: { banner: a.updateBanner(), line: a.updateLine() }, busy: a.updateRunBusy() };

  box.location.hash = saved.hash;
  elements.main = saved.main;
  box.fetch = saved.fetch;
  box.setTimeout = saved.set;
  box.clearTimeout = saved.clear;
  box.document.querySelector = saved.query;
  box.document.visibilityState = saved.visibility;
  S.progress = saved.progress;
  S.update = saved.update;
  S.page = null;
  S.formKey = null;
  S.skipped = "";
  reset();
  out.updateProgress = U;
}

// ── Gates' own words (#98): the header, the health box, the status line and the burn rate's unit, in Gates and elsewhere ──
// The look is the page's data-theme. Gates writes page.gates.* where gates.js used to turn the capitals into other words, every
// other look the header's words; a French page with no translation shows either look's English marked lang="en".
function gatesWords(page, theme) {
  const P = page.api;
  const els = page.elements;
  const result = {};
  const root = page.box.document.documentElement;
  root.setAttribute("data-theme", theme);
  const when = (ms) => new Date(Date.now() - ms).toISOString();
  for (const status of ["live", "loading", "stale", "offline", "rate_limited", "no_credentials", "paused", "lost", "none"]) {
    P.S.data = null; P.S.stats = {}; P.S.settings = {}; P.S.linkOk = null;
    for (const id of ["uplink", "uplink-dot", "uplink-text", "screen", "data-age", "refresh", "health"]) { els[id] = element(id); }
    if (status !== "none") {
      P.S.data = { state: { status: status === "lost" ? "live" : status, status_detail: "detail of " + status, updated_at: when(12000),
        usage: { fetched_at: when(12000), limits: [], breakdown: [], spend: null }, ingest: { running: false, files_done: 1, files_total: 1 },
        unpriced_models: [], windows: {}, burn: { velocity: "NORMAL", tokens_per_min: 900, usd_per_hour: 1.1 } }, model_names: {} };
    }
    if (status === "lost") { P.S.linkOk = false; }
    P.renderChrome();
    const health = els.health.innerHTML;
    const row = /<b class="(?:ok|is-down)"( lang="[^"]*")?><i[^>]*><\/i>([^<]*)<\/b>/.exec(health) || [];     // the link row
    const burn = ((P.buildModel("overview").cards.filter((c) => c.key === "burn")[0] || {}).html || "");
    result[status] = {
      uplink: els["uplink-text"].textContent, uplinkLang: els["uplink-text"].getAttribute("lang"),
      age: els["data-age"].textContent, ageLang: els["data-age"].getAttribute("lang"),
      link: row[2] === undefined ? null : row[2], linkLang: row[1] ? row[1].slice(7, -1) : null,
      banner: P.statusBanner(), unit: (burn.match(/<div class="nm-facts"><span( lang="[^"]*")?>([^<]*)<\/span>/) || []).slice(1),
      hour: (burn.match(/<div class="nm-facts"><span[^>]*>[^<]*<\/span><span( lang="[^"]*")?>([^<]*)<\/span>/) || []).slice(1),
    };
  }
  root.removeAttribute("data-theme");
  P.S.data = null; P.S.linkOk = null;
  return result;
}
{
  const french = { setting: "fr", language: "fr", system: "fr", format: "fr-FR", clock: 24, offered: ["en", "fr"] };
  const meta = (sel) => (sel === 'meta[name="monitor-locale"]' ? { getAttribute: (k) => (k === "content" ? JSON.stringify(french) : null) } : null);
  const page = { api, elements, box };
  const fr = load(meta, { MonitorI18n: { language: "fr", strings: {}, fallback: EN_CATALOG.fallback } });
  out.gatesWords = {
    gates: gatesWords(page, "gates"), nostromo: gatesWords(page, "nostromo"), nightCity: gatesWords(page, "night_city"),
    frenchGates: gatesWords(fr, "gates"), frenchNostromo: gatesWords(fr, "nostromo"),
  };
  reset();
}

// ── The banners', Overview's and Limits' words (#98) ───────────────────────────────────────────────────────────────────
// English, and a French page (fr-FR, a 24-hour clock) whose catalog has a few of these words (made up here), the rest English's.
{
  const french = { setting: "fr", language: "fr", system: "fr", format: "fr-FR", clock: 24, offered: ["en", "fr"] };
  const meta = (sel) => (sel === 'meta[name="monitor-locale"]' ? { getAttribute: (k) => (k === "content" ? JSON.stringify(french) : null) } : null);
  const strings = {
    "stats.reason.busy": "BUSY-FR", "banner.stats.old_line": "OLD-FR ({reason}) {age}", "stats.problem.failed": "FAILED-FR ({reason})",
    "format.now": "maintenant", "limit.name.session": "SESSION-FR", "limit.name.scoped": "{name} HEBDO-FR",
    "plan.unknown": "Forfait inconnu", "limits.severity.normal": "normal-fr", "limits.chart.label": "{forecast} // {readings}",
    "overview.daily.tip": { one: "{day} {cost} {count} R-ONE", many: "{day} {cost} {count} R-MANY", other: "{day} {cost} {count} R-OTHER" },
  };
  const fr = load(meta, { MonitorI18n: { language: "fr", strings, fallback: EN_CATALOG.fallback } }).api;
  const spanish = { setting: "es", language: "es", system: "es", format: "es-ES", clock: 24, offered: ["en", "es"] };
  const esMeta = (sel) => (sel === 'meta[name="monitor-locale"]' ? { getAttribute: (k) => (k === "content" ? JSON.stringify(spanish) : null) } : null);
  const es = load(esMeta, { MonitorI18n: { language: "es", strings: { "overview.daily.tip": strings["overview.daily.tip"] },
    fallback: EN_CATALOG.fallback } }).api;
  const B = {};
  // why a report failed: each answer the page can get, and some it cannot. [status, the answer's own text ("" when it has
  // none)]; the entry holds them as loadStat does (error: the text, or "HTTP n" when there is none)
  const answers = {
    lost: [0, ""], token: [401, "missing or wrong token"], token_blank: [401, ""],
    unavailable: [501, "statistics are not available"], internal: [500, "internal error"], internal_blank: [500, ""],
    internal_other: [500, "database is locked"],
    busy: [503, "statistics are not available right now"], closed: [503, "the statistics database could not be opened"],
    busy_other: [503, "the disk is on fire"], bad_gateway: [502, ""], query: [400, "invalid days: expected a whole number from 7 to 800"],
    unknown_report: [404, "unknown report"], wrong_status: [503, "internal error"], markup: [400, "unknown parameter: <b>&x"],
  };
  B.reasons = {};
  for (const [name, [status, sent]] of Object.entries(answers)) {
    const error = !status ? "the dashboard lost its link" : sent || "HTTP " + status;
    const stale = { data: { x: 1 }, error, sent, status, at: Date.now() - 180000 };
    const failed = { data: null, error, sent, status, at: 0 };
    B.reasons[name] = {
      code: api.statReason(failed), problem: api.problemBanner([failed]), stale: api.staleBanner([stale]),
      frenchStale: fr.staleBanner([stale]), frenchProblem: fr.problemBanner([failed]),
    };
  }
  B.statErrors = { texts: api.STAT_ERRORS, statuses: api.STAT_ERROR_STATUS };
  // the time left: a badge, and inside a sentence
  const H = 3600000, M = 60000;
  B.remain = {
    en: { sentence: [3 * H + 27 * M, 2 * 24 * H + 3 * H, 59 * M, 30000, -1].map((ms) => api.fmtRemain(ms, true)),
      badge: [3 * H + 27 * M, 2 * 24 * H + 3 * H, 59 * M, 30000, -1].map((ms) => api.fmtRemain(ms)) },
    fr: { sentence: [3 * H + 27 * M, 30000].map((ms) => fr.fmtRemain(ms, true)), badge: [3 * H + 27 * M, 30000].map((ms) => fr.fmtRemain(ms)) },
    card: api.limitCard({ kind: "session", percent: 13, resets_at: new Date(Date.now() + 3 * H + 27 * M + 30000).toISOString(), window_seconds: 18000 }, {}),
  };
  // the daily chart's tips: a column's requests with the plural form of the page's language
  const tipsOf = (P) => {
    P.S.stats = {};
    const e = P.statEntry("history");
    e.data = P.skelHistory();
    e.data.days.slice(-3).forEach((x, i) => { x.cost_usd = 1.5; x.requests = i; });
    P.S.nextCharts = {};
    P.dailyChart(null);
    const spec = Object.values(P.S.nextCharts)[0];
    const tips = [...spec.build(600).matchAll(/mon-item" tabindex="-?\d" role="img" aria-label="([^"]*)"/g)].map((m) => m[1]);
    P.S.stats = {};
    return tips.slice(-3);
  };
  B.tips = { en: tipsOf(api), fr: tipsOf(fr), es: tipsOf(es) };
  // a limit's tag: English shows the limit's own label, another language names it from its kind
  const limits = {
    scoped: { kind: "weekly_scoped", label: "FABLE WEEKLY", scope_model: "Fable", percent: 10 },
    surface: { kind: "weekly_scoped", label: "CLAUDE_CODE WEEKLY", scope_surface: "claude_code", percent: 10 },
    unnamed: { kind: "weekly_scoped", label: "WEEKLY SCOPED", percent: 10 },
    pending: { kind: "weekly_scoped", label: "SCOPED", scope_model: "-", placeholder: true, percent: 0 },
    session: { kind: "session", label: "SESSION", percent: 10 }, unlabelled: { kind: "session", percent: 10 },
    weekly: { kind: "weekly_all", label: "WEEKLY", percent: 10 }, other: { kind: "monthly_thing", label: "MONTHLY THING", percent: 10 },
    otherBare: { kind: "monthly_thing", percent: 10 },
  };
  B.tags = { en: {}, fr: {} };
  for (const [name, limit] of Object.entries(limits)) {
    B.tags.en[name] = api.limitTag(limit);
    B.tags.fr[name] = fr.limitTag(limit);
  }
  const reset7 = new Date(Date.now() + 2 * 24 * H).toISOString();
  const entry = { data: null, error: "", digest: "d", key: "pacing" };
  B.tagMarkup = {
    en: api.limitCard(limits.scoped, { meta: api.tLine("limit.meta.weekly") }), fr: fr.limitCard(limits.scoped, { meta: fr.tLine("limit.meta.weekly") }),
    frWeekly: fr.limitCard(limits.weekly, { meta: fr.tLine("limit.meta.weekly") }),
    pacingEn: api.pacingCard(Object.assign({ resets_at: reset7, window_seconds: 604800 }, limits.session), null, "session", entry, Date.now()),
    pacingFr: fr.pacingCard(Object.assign({ resets_at: reset7, window_seconds: 604800 }, limits.session), null, "session", entry, Date.now()),
  };
  // an unknown plan: the sign-in names no subscription, and the data layer's name for it is English
  const n = { cycle: 10, today: 1, week: 5, multiplier: 0.2, projected: null, price: 50, cycleStart: null, cycleEnd: null, pending: false };
  const unknown = { name: "Unknown plan", subscription_type: null };
  // a French page whose catalog has the plan line but not plan.unknown: the English word is marked inside the French line
  const partial = load(meta, { MonitorI18n: { language: "fr", strings: { "overview.cost.plan_price": "{plan} - {price} PAR MOIS" },
    fallback: EN_CATALOG.fallback } }).api;
  const card = (P, plan) => {
    P.S.nextCharts = P.S.nextCharts || {};             // the card's daily chart registers itself there
    return P.costCard(Object.assign({ planName: P.planWords(plan), planUnknown: P.planUnknown(plan) }, n));
  };
  B.plan = {
    words: [api.planWords(unknown), fr.planWords(unknown), fr.planWords({ name: "Max 5x", subscription_type: "max" }),
      api.planWords({ name: null, subscription_type: null }), api.planWords(null), api.planWords({ name: "Team", subscription_type: undefined })],
    unknown: [api.planUnknown(unknown), api.planUnknown({ name: "Max 5x", subscription_type: "max" }), api.planUnknown({ name: null, subscription_type: null }),
      api.planUnknown(null)],
    en: card(api, unknown), fr: card(fr, unknown), partial: card(partial, unknown),
    named: { en: card(api, { name: "Max 5x", subscription_type: "max" }), fr: card(fr, { name: "Max 5x", subscription_type: "max" }) },
  };
  // the pacing cards' hidden sizing texts, in the page's words and formats
  B.pending = { en: [api.pendingStory("session"), api.pendingStory("weekly")], fr: [fr.pendingStory("session"), fr.pendingStory("weekly")] };
  // a pacing chart's label: one key holds both parts, the readings and the forecast
  const crossing = { window_start: new Date(Date.now() - 4 * 24 * H).toISOString(), resets_at: reset7, percent: 60, verdict: "AHEAD",
    points: [[new Date(Date.now() - 2 * 24 * H).toISOString(), 30], [new Date(Date.now() - H).toISOString(), 60]], projected_end_pct: 120.4 };
  const labelOf = (P) => {
    P.S.nextCharts = {};
    P.pacingChart(crossing, "weekly", Date.now(), "d", false);
    const svg = Object.values(P.S.nextCharts)[0].build(480);
    return (/<svg[^>]*aria-label="([^"]*)"/.exec(svg) || [])[1] || null;
  };
  B.chartLabel = { en: labelOf(api), fr: labelOf(fr) };
  // the label above the forecast's end: the language's percent (French "100 %", Turkish "%100"), as its tooltip has it
  const turkish = { setting: "tr", language: "tr", system: "tr", format: "tr-TR", clock: 24, offered: ["en", "tr"] };
  const trMeta = (sel) => (sel === 'meta[name="monitor-locale"]' ? { getAttribute: (k) => (k === "content" ? JSON.stringify(turkish) : null) } : null);
  const tr = load(trMeta, { MonitorI18n: { language: "tr", strings: {}, fallback: EN_CATALOG.fallback } }).api;
  const endOf = (P) => {
    P.S.nextCharts = {};
    P.pacingChart(crossing, "weekly", Date.now(), "d", false);
    const svg = Object.values(P.S.nextCharts)[0].build(480);
    return { label: (/<text class="mon-t is-strong is-mid"[^>]*>([^<]*)<\/text>/.exec(svg) || [])[1] || null,
      tip: (/mon-dot is-hollow[^>]*aria-label="([^"]*)"/.exec(svg) || [])[1] || null };
  };
  B.endLabel = { en: endOf(api), fr: endOf(fr), tr: endOf(tr) };
  // the severity in a limit's facts
  B.severity = { en: api.limitFacts(limits.session, null, "session", api.paceOf(limits.session, Date.now()), false),
    fr: fr.limitFacts(limits.session, null, "session", fr.paceOf(limits.session, Date.now()), false) };
  out.stageB = B;
  reset();
}

// ── Long text outside English (#98's owner question 1, as decided): the Overview's cut lines keep their whole text ──────────
// The Overview's cards with a meta, and a limit card's pace chip, in English and on a French page (a few words of its own,
// made up here, the rest English's): outside English each meta and chip carries its whole text in a title, and the card's
// name (aria-label) holds it; English keeps its markup.
{
  const french = { setting: "fr", language: "fr", system: "fr", format: "fr-FR", clock: 24, offered: ["en", "fr"] };
  const meta = (sel) => (sel === 'meta[name="monitor-locale"]' ? { getAttribute: (k) => (k === "content" ? JSON.stringify(french) : null) } : null);
  const strings = { "overview.card.name": "{name} : {meta}", "limit.meta.session": "fenêtre de 5 heures", "limit.pace.under": "sous le rythme",
    "overview.surfaces.meta": "part, 7 jours" };
  const fr = load(meta, { MonitorI18n: { language: "fr", strings, fallback: EN_CATALOG.fallback } }).api;
  const H = 3600000;
  const session = { kind: "session", label: "SESSION", percent: 13, resets_at: new Date(Date.now() + 3 * H).toISOString(), window_seconds: 18000 };
  const n = { cycle: 10, today: 1, week: 5, multiplier: 0.2, projected: null, price: 50, planName: "Max 5x", planUnknown: false, cycleStart: null,
    cycleEnd: null, pending: false, loaded: true, hit: 0.5, thinking: 0.2, saved: 3, models: [{ name: "Opus", id: "opus", share: 60 }] };
  const cards = (P) => {
    P.S.nextCharts = {};
    return {
      limit: P.limitCard(session, { meta: P.tLine("limit.meta.session") }),
      empty: P.emptyLimitCard(P.tLine("limit.name.scoped_pending"), P.tLine("overview.limit.no_scoped")),
      cost: P.costCard(n), efficiency: P.efficiencyCard(n), models: P.modelMixCard(n),
      surfaces: P.surfaceCard({ breakdown: [{ name: "CLI", percent: 70 }] }),
    };
  };
  out.q1 = { en: cards(api), fr: cards(fr) };
  reset();
}

// ── tUpper (#98): a chart label in its language's capitals, its values as they are ─────────────────────────────────────
{
  const catalog = { language: "tr", strings: { "k.avg": "ort. {amount} gün", "k.plain": "bugün" }, fallback: { "k.avg": "avg {amount}", "k.en": "today {n}" } };
  const tr = load(null, { MonitorI18n: catalog }).api;
  out.tUpper = {
    own: tr.tUpper("k.avg", { amount: "1,2 k$" }), plain: tr.tUpper("k.plain"), english: tr.tUpper("k.en", { n: "i" }),
    missing: tr.tUpper("no.such.key"), unfilled: tr.tUpper("k.avg"),
  };
}

// The sizes in another language: a French page (fr-FR) whose catalog has no update text yet shows English's, marked lang="en",
// with the figures in French numbers.
{
  const french = { setting: "fr", language: "fr", system: "fr", format: "fr-FR", clock: 24, offered: ["en", "fr"] };
  const meta = (sel) => (sel === 'meta[name="monitor-locale"]' ? { getAttribute: (k) => (k === "content" ? JSON.stringify(french) : null) } : null);
  const fr = load(meta, { MonitorI18n: { language: "fr", strings: {}, fallback: EN_CATALOG.fallback } }).api;
  const view = (extra) => fr.progressParts(fr.progressView(Object.assign(fr.updateProgressState(), { status: record(extra), failOver: fr.S.update }),
    UPDATE_NOW, OFFERED, fr.S.update));
  const sized = view({ done: 4404020, total: 22020096 });
  out.updateFrench = {
    size: sized.size, text: sized.text, soFar: view({ done: 4404020, total: null }).size, step: sized.steps,
    timeout: view({ phase: "failed", reason: "timeout", failed_in: "downloading" }).line,
    tooLarge: view({ phase: "failed", reason: "too_large", failed_in: "downloading" }).line,
  };
}

// ── the statistics pages' words (#99) ──────────────────────────────────────────────────────────────────────────────────
// Cost & value, Efficiency and History on an English page and on a French one (fr-FR) whose catalog has none of their words, or
// a test catalog's: the marks of names and of English, the plural forms by each language's rules, the hidden sizing text, the
// export card's line, and the case each look's stylesheets give the words the page writes in natural case.
const STATS_FRENCH = { setting: "fr", language: "fr", system: "fr", format: "fr-FR", clock: 24, offered: ["en", "fr"] };
const statsMeta = (locale) => (sel) => (sel === 'meta[name="monitor-locale"]' ? { getAttribute: (k) => (k === "content" ? JSON.stringify(locale) : null) } : null);
// a page in a language: its locale, and a catalog with the given strings (English's behind them)
function statsPage(locale, strings, query) {
  const meta = statsMeta(locale);
  const loaded = load((sel) => meta(sel) || (query ? query(sel) : null), { MonitorI18n: { language: locale.language, strings: strings || {}, fallback: EN_CATALOG.fallback } });
  loaded.api.S.nextCharts = {};
  return loaded;
}
// every chart a page part asked for, drawn at 600 px: its svg markup
function drawnCharts(P) {
  const svgs = Object.keys(P.S.nextCharts).map((id) => P.S.nextCharts[id].build(600));
  P.S.nextCharts = {};
  return svgs;
}
const ariaLabels = (svg) => (svg.match(/aria-label="[^"]*"/g) || []).map((a) => a.slice(12, -1));
const STATS_STATE = (extra) => Object.assign({
  status: "live", usage_fetched_at: "2026-10-21T16:10:05Z", updated_at: "2026-10-21T16:12:00Z",
  ingest: { running: false, files_done: 4210, files_total: 4210, last_duration_s: 0.42, last_error: null },
  plan: { name: "Max 5x", monthly_price_usd: 100, subscription_type: "max" }, unpriced_models: [], windows: {},
}, extra || {});
const SESSIONS = [
  { title: "Fix the login loop", project: "C:\\Demo\\atlas-web", project_name: "atlas-web", cost_usd: 12, requests: 3, models: ["Opus 5.5"], prs: 1, subagent_cost_usd: 1 },
  { title: null, project: "C:\\Demo\\atlas-api", project_name: "atlas-api", cost_usd: 1, requests: 1, models: [], prs: 0, subagent_cost_usd: 0 },
];
const TOOLS = ["Bash", "Read", "Edit", "Grep", "Glob", "Write", "TodoWrite", "Task", "WebSearch", "WebFetch", "MultiEdit"]
  .map((name, i) => ({ name, count: 100 - i }));

async function stats99() {
  const result = {};
  const english = statsPage({ setting: "en", language: "en", system: "en", format: "en-US", clock: 12, offered: ["en"] });
  const french = statsPage(STATS_FRENCH);

  // ── the marks: names (translate="no") and English (lang="en") on the French page; English's markup as it was ──
  const marks = (L) => {
    const P = L.api;
    P.S.data = { state: STATS_STATE(), settings: {} };
    const out = {
      sessions: P.sessionsTable(SESSIONS),
      unpriced: P.notPricedCard({ unpriced_models: ["claude-next-1"] }),
      none: P.notPricedCard({ unpriced_models: [] }),
      pipeline: P.pipelineCard(STATS_STATE()),
      pipelineError: P.pipelineCard(STATS_STATE({ ingest: { running: false, files_done: 1, files_total: 1, last_duration_s: 1, last_error: "database is locked" } })),
      windowClosed: P.windowRow("session", { start: "2026-10-21T16:00:00Z", end: "2026-10-21T16:00:00Z" }),
      tools: L.charts.hbars(P.toolRows(TOOLS), { width: 400, label: "t" }),
      named: P.toolRows(TOOLS).map((r) => [r.label, !!r.name, !!r.whole, r.lang || null]),
      breakdown: P.breakdownList([{ name: "Opus 5.5", model: "claude-opus-5-5", cost_usd: 1, share: 1, requests: 1, tokens: 1 },
        { cost_usd: 1, share: 0, requests: 1, tokens: 1 }], "model", "model").list.map((r) => [r.label, !!r.name]),
    };
    const d = P.skelEfficiency();
    d.effort = [{ effort: "high", requests: 2, cost_usd: 1 }];
    const e = P.statEntry("efficiency", { window: "cycle" });
    P.efficiencyCards(d, e, "ready");
    out.effort = drawnCharts(P).filter((svg) => svg.indexOf("Cost by effort level") >= 0)[0] || "";
    P.S.data = null;
    return out;
  };
  result.marks = { en: marks(english), fr: marks(french) };

  // ── the tool mix's other row (#99's review): whole outside English only. English draws the app's rows as it always did, the
  // row cut in its middle where its column is too narrow (21 tools: "11 other built-in tools", 23 characters) ──
  const TOOLS21 = TOOLS.map((tool) => tool.name).concat(["NotebookEdit", "BashOutput", "KillShell", "ExitPlanMode", "SlashCommand",
    "Skill", "AskUserQuestion", "ToolSearch", "LS", "NotebookRead"]).map((name, i) => ({ name, count: 300 - i * 7 }));
  const toolMix = (L) => {
    const rows = L.api.toolRows(TOOLS21);
    const out = { other: [rows[10].label, !!rows[10].whole, rows[10].lang || null], same: {}, labels: {} };
    for (const w of [300, 340, 380, 420, 460, 500, 523, 540, 560]) {
      const opts = { width: w, valueWidth: 70, label: "Built-in tool calls" };
      const svg = L.charts.hbars(rows, opts);
      out.same[w] = svg === L.charts.hbars(rows.map((r) => { const plain = Object.assign({}, r); delete plain.whole; return plain; }), opts);
      out.labels[w] = (svg.match(/<text class="mon-t"[^>]* x="0" [^>]*>[^<]*<\/text>/g) || []).slice(-1)[0] || "";
    }
    return out;
  };
  result.toolMix = { en: toolMix(english), fr: toolMix(french) };

  // ── charts.js's own words on another language's page (#99's review): the calendar legend from the catalog carries the
  // language it comes from where that is not the page's; a legend the page gives carries its legendLang ──
  const DAYS = Array.from({ length: 60 }, (_, i) => ({ date: "2026-" + (i < 30 ? "09-" + String(i + 1).padStart(2, "0") : "10-" + String(i - 29).padStart(2, "0")), value: i % 5 }));
  const legend = (L, opts) => (L.charts.calendar(DAYS, Object.assign({ width: 700, maxCell: 22, label: "c" }, opts || {}))
    .match(/<text class="mon-t[^"]*"[^>]*>[^<]*<\/text>/g) || []).filter((tag) => />(?:LESS|MORE|MOINS|PLUS|FEW|MANY)</.test(tag));
  const frOwn = statsPage(STATS_FRENCH, { "chart.calendar.less": "Moins", "chart.calendar.more": "Plus", "chart.ring": "{percent} pour cent" });
  result.chartLangs = {
    en: legend(english), fr: legend(french), frOwn: legend(frOwn), frGiven: legend(french, { legend: ["FEW", "MANY"] }),
    frGivenEnglish: legend(french, { legend: ["FEW", "MANY"], legendLang: "en" }), enGivenEnglish: legend(english, { legend: ["FEW", "MANY"], legendLang: "en" }),
    ring: { en: english.charts.ring(34.5).slice(0, 120), fr: french.charts.ring(34.5).slice(0, 120), frOwn: frOwn.charts.ring(34.5).slice(0, 120) },
    rowEn: english.charts.hbars([{ label: "Bash", value: 1, text: "1", tip: "t", lang: "en" }], { width: 400, label: "t" }),
    rowFr: french.charts.hbars([{ label: "Bash", value: 1, text: "1", tip: "t", lang: "en" }, { label: "x", value: 1, text: "1", tip: "t", lang: "fr" }],
      { width: 400, label: "t" }),
  };


  // ── the plural forms: each language's own rules pick the form, by the figure as it is shown ──
  const forms = (prefix, categories) => {
    const out = {};
    categories.forEach((c) => { out[c] = prefix + "-" + c.toUpperCase() + " {count}"; });
    return out;
  };
  const pluralStrings = (categories) => ({
    "history.calendar.tip": Object.fromEntries(categories.map((c) => [c, "TIP-" + c.toUpperCase() + " {day} {cost} {tokens} {count}"])),
    "efficiency.mcp.calls": forms("CALLS", categories), "efficiency.mcp.tools": forms("TOOLS", categories),
    "history.odometer.requests": forms("REQ", categories), "history.odometer.active_days": forms("DAYS", categories),
    "history.compare.war_and_peace.unit": Object.fromEntries(categories.map((c) => [c, "UNIT-" + c.toUpperCase()])),
  });
  const plurals = (L, counts) => {
    const P = L.api;
    const out = {};
    for (const n of counts) {
      const h = P.skelHistory();
      h.days = [{ date: "2026-10-21", requests: n, tokens: 5, cost_usd: 1 }];
      h.odometer.requests = n;
      h.active_days = n;
      h.odometer.comparisons = [{ key: "war_and_peace", value: n, label: "x" }];
      const he = P.statEntry("history");
      he.data = h;
      P.S.nextCharts = {};
      const page = P.historyPage();
      const odometer = page.cards.filter((p) => p.key === "odometer")[0].html;
      const tips = drawnCharts(P).map(ariaLabels).reduce((a, b) => a.concat(b), []);
      const d = P.skelEfficiency();
      d.tools.mcp = [{ server: "github", count: n, tools: n === 1 ? 2 : 1 }];
      P.efficiencyCards(d, P.statEntry("efficiency", { window: "cycle" }), "ready");
      const mcp = drawnCharts(P).map(ariaLabels).reduce((a, b) => a.concat(b), []).filter((t) => t.indexOf("github") === 0);
      out[String(n)] = {
        tip: tips.filter((t) => t.indexOf("2026") >= 0)[0] || "",
        odometer: (odometer.match(/<div class="nm-odo-facts">(.*?)<\/div>/) || [])[1] || "",
        mcp: mcp[0] || "", unit: P.comparisonList(h.odometer).map((c) => c.u)[0] || "",
      };
      he.data = null;
    }
    return out;
  };
  result.plurals = {
    en: plurals(english, [0, 1, 2]),
    fr: plurals(statsPage(STATS_FRENCH, pluralStrings(["one", "many", "other"])), [0, 1, 1.5, 2, 1000000]),
    es: plurals(statsPage({ setting: "es", language: "es", system: "es", format: "es-ES", clock: 24, offered: ["en", "es"] },
      pluralStrings(["one", "many", "other"])), [1, 2, 1000000]),
    tr: plurals(statsPage({ setting: "tr", language: "tr", system: "tr", format: "tr-TR", clock: 24, offered: ["en", "tr"] },
      pluralStrings(["one", "other"])), [1, 2]),
  };
  result.countOf = [english.api.countOf(1.4), english.api.countOf(1.5), english.api.countOf(null), english.api.countOf("2")];

  // ── the comparison's unit (#99's review): the plural form of its figure as shown (rounded), not of the report's value ──
  const unitForms = (categories) => Object.assign(pluralStrings(categories), {
    "history.compare.pages.unit_km": Object.fromEntries(categories.map((c) => [c, "KM-" + c.toUpperCase()])),
    "history.compare.pages.unit_m": Object.fromEntries(categories.map((c) => [c, "M-" + c.toUpperCase()])),
  });
  const units = (L, cases) => cases.map(([key, value]) => {
    const c = L.api.comparisonList({ comparisons: [{ key, value }] })[0];
    return [key, value, c.n, c.u];
  });
  const COMPARE = [["war_and_peace", 0.96], ["war_and_peace", 1.04], ["war_and_peace", 1.5], ["war_and_peace", 1.96], ["war_and_peace", 999999.6],
    ["britannica", 1.96], ["page_stack_m", 1.96], ["page_stack_m", 150.4], ["page_stack_m", 1990], ["page_stack_m", 1000000]];
  result.compareUnits = {
    en: units(english, COMPARE),
    fr: units(statsPage(STATS_FRENCH, unitForms(["one", "many", "other"])), COMPARE),
    es: units(statsPage({ setting: "es", language: "es", system: "es", format: "es-ES", clock: 24, offered: ["en", "es"] },
      unitForms(["one", "many", "other"])), COMPARE),
  };

  // ── the hidden sizing text: the real note's words and formats, its range's and count's digits zeroed ──
  const hidden = (L) => {
    const P = L.api;
    const out = {};
    for (const pick of ["week", "session"]) {
      P.S.ui.efficiencyWindow = pick;
      P.S.stats = {};
      const toolbar = P.efficiencyPage().cards.filter((p) => p.key === "toolbar")[0].html;
      out["efficiency-" + pick] = (toolbar.match(/<span class="nm-toolbar-n"([^>]*)>([^<]*)</) || []).slice(1);
    }
    P.S.ui.efficiencyWindow = "cycle";
    out.cost = (P.costToolbar("week", null, false).match(/<span class="nm-toolbar-n"([^>]*)>([^<]*)</) || []).slice(1);
    P.S.cmpList = null;
    P.updateCompare();
    out.compare = L.elements.compare ? L.elements.compare.innerHTML : "";
    return out;
  };
  const compareHost = (L) => {
    L.elements.compare = element("compare");
    L.elements.compare.contains = () => false;
    return L;
  };
  const withCompare = (locale, strings) => {
    let host = null;
    const L = statsPage(locale, strings, (sel) => (sel === "#compare" ? host : null));
    host = compareHost(L).elements.compare;
    return L;
  };
  const fakeForms = {
    "efficiency.toolbar.note_range": { one: "ONE {window}, {range}, {count}", many: "MANY {window}, {range}, {count}", other: "OTHER {window}, {range}, {count}" },
    "efficiency.toolbar.note": { one: "ONE {window}, {count}", many: "MANY {window}, {count}", other: "OTHER {window}, {count}" },
    "window.week.phrase": "les 7 derniers jours", "window.session.phrase": "cette session",
    "cost.toolbar.note": "{window} : {amount} en équivalent API",
    "history.compare.war_and_peace.unit": { one: "exemplaire de Guerre et Paix", many: "d'exemplaires de Guerre et Paix", other: "exemplaires de Guerre et Paix" },
    "history.compare.war_and_peace.text": "Tout ce que Claude vous a répondu remplirait autant d'exemplaires.",
  };
  const pseudoForms = {
    "efficiency.toolbar.note_range": { one: "[ONE {window}, {range}, {count}]", other: "[OTHER {window}, {range}, {count}]" },
    "efficiency.toolbar.note": { one: "[ONE {window}, {count}]", other: "[OTHER {window}, {count}]" },
  };
  result.hidden = {
    en: hidden(withCompare({ setting: "en", language: "en", system: "en", format: "en-US", clock: 12, offered: ["en"] })),
    pseudo: hidden(withCompare({ setting: "system", language: "pseudo", system: "en", format: "en-US", clock: 12, offered: ["en"] }, pseudoForms)),
    fr: hidden(withCompare(STATS_FRENCH, fakeForms)),
    frEnglish: hidden(withCompare(STATS_FRENCH)),
  };

  // ── the export card's line: one catalog sentence each time, the path or Python's error as it came, a page phrase as words ──
  const exportLines = async (L) => {
    const P = L.api;
    const b = L.box;
    const status = element("export-status");
    L.elements["export-status"] = status;
    b.URL = { createObjectURL: () => "blob:x", revokeObjectURL: () => {} };
    b.document.createElement = (tag) => Object.assign(element(tag), { click() {}, remove() {} });
    b.document.body.appendChild = () => {};
    const out = {};
    const bridges = {
      saved: () => Promise.resolve({ ok: true, path: "C:\\Users\\demo\\x.csv" }), chosen: () => Promise.resolve({ ok: true }),
      cancelled: () => Promise.resolve({ ok: false }), error: () => Promise.resolve({ ok: false, error: "[Errno 13] Permission denied" }),
      unknown: () => Promise.resolve(null), throws: () => { throw new Error("closing"); }, rejects: () => Promise.reject(new Error("closing")),
    };
    for (const [name, save] of Object.entries(bridges)) {
      b.pywebview = { api: { save_export: save } };
      P.exportData("csv");
      out["preparing-" + name] = [P.S.exportStatus.html, P.S.exportStatus.lang];
      await settle();
      out[name] = [P.S.exportStatus.html, P.S.exportStatus.lang, P.S.exportStatus.error, status.innerHTML === P.S.exportStatus.html,
        status.getAttribute("lang")];
    }
    b.pywebview = undefined;
    const downloads = {
      downloaded: () => Promise.resolve({ ok: true, status: 200, headers: { get: () => 'attachment; filename="claude-usage-daily-2026-10-21.json"' },
        blob: () => Promise.resolve({}) }),
      refused: () => Promise.resolve({ ok: false, status: 404, headers: { get: () => null } }),
      network: () => Promise.reject(new TypeError("Failed to fetch")),
      unreadable: () => Promise.resolve({ ok: true, status: 200, headers: { get: () => null }, blob: () => Promise.reject(new Error("")) }),
    };
    for (const [name, fetch] of Object.entries(downloads)) {
      b.fetch = fetch;
      P.exportData("json");
      await settle();
      out[name] = [P.S.exportStatus.html, P.S.exportStatus.lang, P.S.exportStatus.error];
    }
    return out;
  };
  result.exportLines = {
    en: await exportLines(statsPage({ setting: "en", language: "en", system: "en", format: "en-US", clock: 12, offered: ["en"] })),
    fr: await exportLines(statsPage(STATS_FRENCH)),
    frOwn: await exportLines(statsPage(STATS_FRENCH, { "history.export.failed": "Non enregistré : {reason}", "history.export.saved": "{format} enregistré dans {path}" })),
  };

  // ── the case each look gives the words written in natural case (the four rules), from the page's own markup ──
  const shell = fs.readFileSync(path.join(webui, "index.html"), "utf8");
  const P = english.api;
  P.S.data = { state: STATS_STATE(), settings: {} };
  const cardOf = (key, body) => '<section class="nm-card" data-card="' + key + '"><div class="nm-card-in">' + body + "</div></section>";
  const markup = cardOf("windows", '<table class="nm-table"><tbody>' + P.windowRow("today", { start: "2026-10-21T00:00:00Z", end: null, tokens: {} }) +
      P.windowRow("session", { start: "2026-10-21T16:00:00Z", end: "2026-10-21T16:00:00Z" }) + "</tbody></table>") +
    P.pipelineCard(STATS_STATE()) +
    P.pipelineCard(STATS_STATE({ ingest: { running: false, files_done: 1, files_total: 1, last_duration_s: 1, last_error: "database is locked" } }))
      .replace('data-card="pipeline"', 'data-card="pipeline" id="pipeline-error"') +
    P.notPricedCard({ unpriced_models: [] }) + cardOf("sessions", P.sessionsTable(SESSIONS));
  P.S.data = null;
  const targets = {
    windowLabel: '[data-card="windows"] td.lead', notOpen: '[data-card="windows"] td.nm-closed', pipelineLabel: '[data-card="pipeline"] .nm-kv span',
    pipelineError: "#pipeline-error .nm-kv b.nm-data",
    pipelineLink: '[data-card="pipeline"] .nm-kv b', none: ".nm-supp li.nm-none", sessionTitle: '[data-card="sessions"] td.lead.nm-trunc',
  };
  result.caps = {};
  for (const [look, set] of Object.entries(CASE_LOOKS)) {
    const rules = caseRules(set.theme);
    const doc = DOM.createDocument(shell);
    doc.documentElement.setAttribute("data-theme", set.theme);
    doc.documentElement.setAttribute("data-variant", set.variant);
    doc.querySelector("#main").innerHTML = markup;
    result.caps[look] = {};
    for (const [name, selector] of Object.entries(targets)) {
      const el = doc.querySelector(selector);
      result.caps[look][name] = el ? [caseOf(el, rules).value, el.textContent] : null;
    }
    // the last error's value with no error: the sixth row of the first pipeline card
    const none = doc.querySelector('[data-card="pipeline"]').querySelectorAll(".nm-kv b")[5];
    result.caps[look].pipelineNone = none ? [caseOf(none, rules).value, none.textContent, none.getAttribute("class")] : null;
  }
  out.stats99 = result;
}

// ── the form pages' words (#100): Settings, the guard card, the theme picker, the sign-in help and About ─────────────────────
// On an English page, the pseudo-locale's, a French one (fr-FR) and a Turkish one (tr-TR) whose catalogs have none of their
// words, or a test catalog's: the status line's sentences, the lists' choices and the boxes' placeholders in each look, the
// guard's plural forms and its list of work, the hidden sizing text, the names' marks, the help's commands, and the case each
// look's stylesheets give the words the page writes in natural case.
const FORMS_ENGLISH = { setting: "en", language: "en", system: "en", format: "en-US", clock: 12, offered: ["en"] };
const FORMS_FRENCH = { setting: "fr", language: "fr", system: "fr", format: "fr-FR", clock: 24, offered: ["en", "fr"] };
const FORMS_TURKISH = { setting: "tr", language: "tr", system: "tr", format: "tr-TR", clock: 24, offered: ["en", "tr"] };
const FORMS_PSEUDO = { setting: "system", language: "pseudo", system: "en", format: "en-US", clock: 12, offered: ["en"] };
// a page whose #main, #set-status and each line under a field are elements of the fake document
function formsPage(locale, strings) {
  const els = { "#main": element("main"), "#set-status": element("set-status") };
  const L = statsPage(locale, strings, (sel) => els[sel] || null);
  L.els = els;
  L.box.clearTimeout = () => {};
  L.box.fetch = answer(404, { error: "not in this test" });
  return L;
}
// the theme list as /api/themes gives it, three themes with their colours
const FORMS_THEMES = [
  { id: "nostromo", name: "Nostromo", tagline: "Amber phosphor.", modes: [], default_variant: "amber",
    variants: [["amber", "RAY TUBE"], ["blue", "CRYO"]].map(([id, name]) => ({ id, name, accent: id, mode: "dark", colors: {} })) },
  { id: "night_city", name: "Night City", tagline: "Yellow plates.", modes: [], default_variant: "blackwall",
    variants: [["blackwall", "Blackwall"], ["relic", "Relic"]].map(([id, name]) => ({ id, name, accent: id, mode: "dark", colors: {} })) },
  { id: "gates", name: "Gates", tagline: "Fluent surfaces.", modes: ["dark", "light", "system"], default_variant: "system-dark",
    variants: [["system-dark", "System accent · Dark"], ["blue-dark", "Blue · Dark"]].map(([id, name]) => ({ id, name, accent: id.replace(/-dark$/, ""), mode: "dark", colors: {} })) },
];
const themeState = (id, variant) => {
  const theme = FORMS_THEMES.filter((t) => t.id === id)[0];
  const v = theme.variants.filter((x) => x.id === variant)[0];
  return { id, name: theme.name, variant, variant_name: v.name, mode: "dark", css_vars: {}, assets: { css: true, js: false } };
};

// ── Gates' case without gates.js (#101). On another language's page Gates writes each chart label as the formats and the catalog
// give it (Intl's names as Intl writes them, the catalog's words as stored; the other looks: the language's capitals), Cost's cycle
// range too; a Turkish capital stays whole. An English identity label is labelCase's in Gates (names as the data gave them kept),
// its attributes today's capitals; a catalog word and a name on another language's page are never re-cased ──
{
  const SPANISH = { setting: "es", language: "es", system: "es", format: "es-ES", clock: 24, offered: ["en", "es"] };
  const texts = (svg) => Array.from(String(svg).matchAll(/<text[^>]*>([^<]*)<\/text>/g), (m) => unesc(m[1]));
  const limitOf = (kind, extra) => Object.assign({ kind, label: kind === "session" ? "SESSION" : "WEEKLY", percent: 40, severity: "normal",
    window_seconds: kind === "session" ? 18000 : 604800, resets_at: new Date(Date.now() + (kind === "session" ? 3 : 50) * 3600 * 1000).toISOString() }, extra || {});
  const entry = { data: null, error: "", digest: "d", key: "pacing" };
  const pageIn = (locale, strings, look) => {
    const L = statsPage(locale, strings);
    L.box.document.documentElement.setAttribute("data-theme", look);
    L.api.S.data = { state: STATS_STATE(), settings: {} };
    L.api.S.stats = {};
    return L.api;
  };
  // every chart label of the Overview's daily chart, History's calendar and matrix, Cost's monthly bars and Limits' two line charts
  const labels = (P) => {
    const he = P.statEntry("history");
    he.data = P.skelHistory();
    he.data.days.forEach((x, i) => { x.cost_usd = 1 + (i % 4); x.requests = 1 + (i % 3); x.tokens = 1000 * (1 + (i % 5)); });
    const out = {};
    P.S.nextCharts = {};
    P.dailyChart(null);
    out.daily = drawnCharts(P).map(texts).flat();
    P.historyPage();
    out.history = drawnCharts(P).map(texts).flat();
    P.monthlyCard({ monthly: Array.from({ length: 12 }, (_, i) => ({ month: "2026-" + String(i + 1).padStart(2, "0"), cost_usd: 100 + i, multiplier: 1.5,
      requests: 10, tokens: 1e6 })) }, { digest: "d" });
    out.monthly = drawnCharts(P).map(texts).flat();
    P.pacingCard(limitOf("session"), null, "session", entry, Date.now());
    P.pacingCard(limitOf("weekly_all"), null, "weekly", entry, Date.now());
    out.limits = drawnCharts(P).map(texts).flat();
    he.data = null;
    return out;
  };
  out.gates101 = { labels: {}, names: {}, range: {} };
  for (const [lang, locale] of [["fr", FORMS_FRENCH], ["es", SPANISH], ["tr", FORMS_TURKISH]]) {
    out.gates101.labels[lang] = {};
    for (const look of ["gates", "nostromo"]) {
      const P = pageIn(locale, {}, look);
      out.gates101.labels[lang][look] = labels(P);
      out.gates101.range[lang + "-" + look] = P.rangeText("2026-12-01T12:00:00Z", "2027-01-01T12:00:00Z");
      if (look === "gates") {
        // the formats' own names, as Intl writes them: what Gates' labels are made of
        out.gates101.names[lang] = { months: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11].map((i) => P.FMT.month(i)),
          weekdays: [0, 1, 2, 3, 4, 5, 6].map((i) => P.FMT.weekday(i)) };
      }
    }
  }
  // a Turkish catalog's own words with a dotted capital (made up here): gates keeps them as stored, nostromo in Turkish capitals
  const TURKISH_WORDS = { "chart.calendar.less": "İz", "chart.calendar.more": "İleri", "overview.daily.today": "Bugün" };
  out.gates101.turkish = { gates: labels(pageIn(FORMS_TURKISH, TURKISH_WORDS, "gates")), nostromo: labels(pageIn(FORMS_TURKISH, TURKISH_WORDS, "nostromo")) };
  out.gates101.range["en-gates"] = pageIn(FORMS_ENGLISH, {}, "gates").rangeText("2026-12-01T12:00:00Z", "2027-01-01T12:00:00Z");
  out.gates101.range["en-nostromo"] = pageIn(FORMS_ENGLISH, {}, "nostromo").rangeText("2026-12-01T12:00:00Z", "2027-01-01T12:00:00Z");

  // the label rule: English's identity labels in gates, the same in nostromo, and the attributes that say them
  const LIMITS = {
    fable: { label: "FABLE WEEKLY", scope_model: "Fable" }, api: { label: "API WEEKLY", scope_model: "API" },
    github: { label: "GITHUB WEEKLY", scope_model: "GitHub" }, sonnet: { label: "SONNET 1M WEEKLY", scope_model: "Sonnet 1M" },
    surface: { label: "CLAUDE_CODE WEEKLY", scope_surface: "claude_code" }, session: { label: "SESSION" },
  };
  const rule = (P) => {
    const out = { tags: {}, cards: {}, plans: {}, over: {} };
    for (const [name, extra] of Object.entries(LIMITS)) {
      const limit = limitOf(name === "session" ? "session" : "weekly_scoped", extra);
      out.tags[name] = P.limitTag(limit).text;
      P.S.nextCharts = {};
      out.cards[name] = (/^<section [^>]*aria-label="([^"]*)"/.exec(P.pacingCard(limit, null, name === "session" ? "session" : "weekly", entry, Date.now())) || [])[1];
    }
    out.tags.kind = P.limitTag({ kind: "weekly_api_thing", percent: 1 }).text;           // a kind the page has no words for, unlabelled
    for (const plan of ["Max 5x", "Team Premium", "Pro", "Context 1M"]) {          // a plan takes no name: 1M by the magnitude rule
      out.plans[plan] = P.pipelinePlan({ plan: { name: plan, subscription_type: "max" } }).text;
    }
    out.over.api = P.overLine({ name: "API WEEKLY", label: "API WEEKLY", model: "API" }).text;
    out.over.code = P.overLine({ name: "CLAUDE CODE WEEKLY", label: "CLAUDE CODE WEEKLY", model: "Claude Code" }).text;
    P.S.nextCharts = {};
    return out;
  };
  // a French page whose catalog words a limit with an acronym and a name with inner capitals (made up here)
  const FRENCH_LIMITS = { "limit.name.session": "Fenêtre de 5 h (IA)", "limit.name.scoped": "{name} : semaine", "limit.name.weekly": "Semaine (TOUS)" };
  out.gates101.rule = {
    gates: rule(pageIn(FORMS_ENGLISH, {}, "gates")), nostromo: rule(pageIn(FORMS_ENGLISH, {}, "nostromo")),
    frGates: rule(pageIn(FORMS_FRENCH, FRENCH_LIMITS, "gates")), frNostromo: rule(pageIn(FORMS_FRENCH, FRENCH_LIMITS, "nostromo")),
  };
  // ids no table words (made up here: the branches are defensive, as WINDOW_ORDER is the server's windows and gates' accents are
  // all in ACCENT_SHORT): the windows table's row label and a colour button's three letters, by labelCase in gates, in capitals
  // in night_city (which shows an accent's three letters) and nostromo; "api_week" has an acronym but no name to keep it by
  const unknown = (P) => ({
    windows: Object.fromEntries(["fortnight", "api_week"].map((id) =>
      [id, unesc((/<td class="lead"[^>]*>([^<]*)<\/td>/.exec(P.windowRow(id, { start: null, end: null, tokens: {} })) || [])[1])])),
    accent: P.accentShortLine("cyan").text,
  });
  out.gates101.unknown = { gates: unknown(pageIn(FORMS_ENGLISH, {}, "gates")), night_city: unknown(pageIn(FORMS_ENGLISH, {}, "night_city")),
    nostromo: unknown(pageIn(FORMS_ENGLISH, {}, "nostromo")) };
}

async function forms100() {
  const result = {};

  // ── the status line and the line under a field: one catalog sentence each time; the setting's words, a name or the monitor's
  // reason in it, each marked when it is not the page's language; the same line in every look (#101) ──
  const said = async (L, look, act, reply) => {
    const P = L.api;
    L.box.document.documentElement.setAttribute("data-theme", look);
    L.box.fetch = reply;
    P.S.themes = FORMS_THEMES;
    P.S.data = { state: { status: "live" }, model_names: {}, settings: {}, theme: themeState("nostromo", "amber") };
    const el = L.els["#set-status"];
    const err = L.elements["err-billing_day"] = element("err-billing_day");
    el.textContent = ""; el.innerHTML = ""; el.removeAttribute("lang");
    act(P);
    await settle();
    return { text: el.textContent, html: el.innerHTML, lang: el.getAttribute("lang"), field: [err.textContent, err.innerHTML, err.getAttribute("lang")] };
  };
  const SAVED = answer(200, { ok: true, applied: {}, settings: {} });
  const REFUSED = answer(400, { error: "invalid value for setting 'show_floating': NoneType None" });
  const BAD_GATEWAY = answer(502);
  const LOST = () => Promise.reject(new Error("link lost"));
  const lines = async (L, look) => ({
    saved: await said(L, look, (P) => P.saveSettings({ show_floating: true }, P.settingLine("show_floating")), SAVED),
    saving: await said(L, look, (P) => P.saveSettings({ show_floating: true }, P.settingLine("show_floating")), () => new Promise(() => {})),
    theme: await said(L, look, (P) => P.applyThemeChoice("night_city", "blackwall"), SAVED),
    accent: await said(L, look, (P) => P.chooseAccent("blue"), SAVED),
    unknown: await said(L, look, (P) => P.saveSettings({ new_thing: 1 }, P.settingLine("new_thing")), SAVED),
    refused: await said(L, look, (P) => P.saveSettings({ billing_day: 5 }, P.settingLine("billing_day"), "billing_day"), REFUSED),
    badGateway: await said(L, look, (P) => P.saveSettings({ billing_day: 5 }, P.settingLine("billing_day"), "billing_day"), BAD_GATEWAY),
    lost: await said(L, look, (P) => P.saveSettings({ billing_day: 5 }, P.settingLine("billing_day"), "billing_day"), LOST),
    refresh: await said(L, look, (P) => P.settingsClick(click("refresh")), answer(500, { error: "internal error" })),
    resumed: await said(L, look, (P) => P.settingsClick(click("guard-resume")), answer(200, { ok: true })),
  });
  const FRENCH_LINES = {
    "settings.status.saving": "Enregistrement de {setting}…", "settings.status.saved": "Enregistré : {setting}",
    "settings.status.not_saved": "Non enregistré : {reason}", "settings.status.not_saved_lost": "Non enregistré : le tableau de bord a perdu le lien",
    "settings.status.reason_http": "HTTP {status}", "settings.field.not_saved": "Non enregistré : {reason}.",
    "settings.setting.show_floating": "widget flottant", "settings.setting.billing_day": "jour de facturation",
  };
  result.status = {
    en: await lines(formsPage(FORMS_ENGLISH), "nostromo"),
    enGates: await lines(formsPage(FORMS_ENGLISH), "gates"),
    fr: await lines(formsPage(FORMS_FRENCH), "nostromo"),
    frOwn: await lines(formsPage(FORMS_FRENCH, FRENCH_LINES), "nostromo"),
    frOwnGates: await lines(formsPage(FORMS_FRENCH, FRENCH_LINES), "gates"),
  };
  // the look changed under a line (#101): the line is written once, as said, the same in every look (said in Gates, it reads as
  // said elsewhere); Settings' next sync (syncSettings) never writes it again, in English or in another language, and the line
  // the page keeps (S.status) names no look
  const relook = async (locale) => {
    const L = formsPage(locale);
    const P = L.api;
    const root = L.box.document.documentElement;
    const el = L.els["#set-status"];
    const main = L.els["#main"];
    main.querySelector = (sel) => L.els[sel] || null;                    // Settings' sync finds the line in #main
    const seen = {};
    const read = () => (locale === FORMS_ENGLISH ? el.textContent : el.innerHTML);
    root.setAttribute("data-theme", "night_city");
    L.box.fetch = SAVED;
    P.S.themes = FORMS_THEMES;
    P.S.data = { state: { status: "live" }, model_names: {}, settings: {}, theme: themeState("night_city", "blackwall") };
    P.applyThemeChoice("night_city", "relic");
    await settle();
    seen.written = read();
    seen.kept = Object.keys(P.S.status).sort();
    root.setAttribute("data-theme", "gates");
    el.innerHTML = ""; el.textContent = "";
    P.applyThemeChoice("night_city", "relic");
    await settle();
    seen.inGates = read();
    el.innerHTML = "kept"; el.textContent = "kept";                       // a line written again would not read so
    P.syncSettings(main);
    seen.gates = read();
    root.setAttribute("data-theme", "nostromo");
    P.syncSettings(main);
    seen.back = read();
    seen.lang = el.getAttribute("lang");
    return seen;
  };
  result.relook = { en: await relook(FORMS_ENGLISH), fr: await relook(FORMS_FRENCH) };

  // ── the lists' choices and the boxes' placeholders, in the look's case where CSS cannot set it, again when the look changes ──
  const shell = fs.readFileSync(path.join(webui, "index.html"), "utf8");
  const picked = (main) => ({
    options: Object.fromEntries(main.querySelectorAll("select[data-key]").map((s) =>
      [s.getAttribute("data-key"), s.options.map((o) => [o.textContent, o.getAttribute("lang")])])),
    placeholders: main.querySelectorAll("input[placeholder]").map((i) => [i.getAttribute("data-key") || i.id, i.getAttribute("placeholder"), i.getAttribute("lang")]),
    language: main.querySelector("#set-language") ? main.querySelector("#set-language").options.map((o) => o.textContent) : null,
  });
  const lists = (L, first, then) => {
    const P = L.api;
    L.box.document.documentElement.setAttribute("data-theme", first);
    let drawn = "";
    const capture = element("main");
    Object.defineProperty(capture, "innerHTML", { get: () => drawn, set: (html) => { drawn = html; } });
    P.S.formKey = null;
    P.S.data = { state: { status: "live" }, model_names: {}, settings: { poll_interval_ms: 120000 } };
    P.S.settings = P.S.data.settings;
    P.settingsPage(capture);
    const doc = DOM.createDocument(shell);
    const main = doc.querySelector("#main");
    main.innerHTML = drawn;
    const odd = doc.createElement("option");                       // a value the list does not offer, as syncSettings adds it
    odd.setAttribute("value", "120000");
    main.querySelector('select[data-key="poll_interval_ms"]').appendChild(odd);
    P.syncOptions(main);
    const drawnFirst = picked(main);
    L.box.document.documentElement.setAttribute("data-theme", then);
    P.syncOptions(main);
    const afterChange = picked(main);
    P.S.formKey = null;
    P.S.data = null;
    return { [first]: drawnFirst, [then]: afterChange };
  };
  result.lists = {
    en: lists(formsPage(FORMS_ENGLISH), "nostromo", "gates"),
    enFromGates: lists(formsPage(FORMS_ENGLISH), "gates", "night_city"),
    fr: lists(formsPage(FORMS_FRENCH), "nostromo", "gates"),
    frOwn: lists(formsPage(FORMS_FRENCH, { "settings.row.billing_day.calendar": "Mois civil", "settings.guard.cap_placeholder": "Désactivé" }), "nostromo", "gates"),
    trOwn: lists(formsPage(FORMS_TURKISH, { "settings.row.show_scoped_rows.never": "Hiçbir zaman", "settings.row.plan_price_override.placeholder": "Otomatik" }),
      "night_city", "gates"),
  };

  // ── the guard's counts: each language's own rules pick the form, by the count as it is shown ──
  const forms = (prefix, categories, extra) => Object.fromEntries(categories.map((c) => [c, "{count} " + (extra || "") + prefix + "-" + c.toUpperCase()]));
  const guardStrings = (categories) => ({
    "settings.guard.count.conversations": forms("CONV", categories), "settings.guard.count.agents": forms("AGENT", categories),
    "settings.guard.count.sessions": forms("SESS", categories), "settings.guard.work.workflow": forms("FLOW", categories),
    "settings.guard.work.agent": forms("WAGENT", categories), "settings.guard.work.teammate": forms("MATE", categories),
    "settings.guard.work.cloud_session": forms("CLOUD", categories), "settings.guard.work.unknown": forms("KIND", categories, "{kind} "),
    "settings.guard.live.more": forms("MORE", categories), "settings.guard.live.not_told": forms("UNTOLD", categories),
    "settings.row.poll_interval_ms.minutes": forms("MIN", categories),
  });
  const counted = (L, counts) => {
    const P = L.api;
    const out = {};
    for (const n of counts) {
      const row = (html, label) => (kvRows(html).filter((r) => r[0] === label || r[0].indexOf(label) === 0)[0] || [])[1] || null;
      P.S.guard = guardAnswer(holding([SESSION_OVER]), toldN(5 + n), [], null, []);
      const more = kvRows(P.guardLiveHtml(P.guardView(), GUARD_T)).map((r) => r[0]).filter((label) => /MORE|more/.test(label))[0] || null;
      P.S.guard = guardAnswer(holding([SESSION_OVER]), Array.from({ length: n }, (_, i) => ({ session_id: "3f9a1c2e-" + i, told_at: isoAt(GUARD_T), main: false, agents: 1 })));
      const untold = row(P.guardLiveHtml(P.guardView(), GUARD_T), P.t("settings.guard.live.not_told_label"));
      P.S.guard = null;
      out[String(n)] = {
        conversations: P.toldCount(n, 0, 0).text, agents: P.toldCount(0, n, 0).text, sessions: P.toldCount(0, 0, n).text,
        workflow: (P.workLine({ workflow: n }) || {}).text || null, agent: (P.workLine({ agent: n }) || {}).text || null,
        teammate: (P.workLine({ teammate: n }) || {}).text || null, cloud: (P.workLine({ "cloud session": n }) || {}).text || null,
        unknown: (P.workLine({ monitor: n }) || {}).text || null, more, untold,
        minutes: P.optionLine("poll_interval_ms", String(n * 60000)).text,
      };
    }
    return out;
  };
  result.plurals = {
    en: counted(formsPage(FORMS_ENGLISH), [0, 1, 2]),
    fr: counted(formsPage(FORMS_FRENCH, guardStrings(["one", "many", "other"])), [0, 1, 2, 1000000]),
    tr: counted(formsPage(FORMS_TURKISH, guardStrings(["one", "other"])), [1, 2]),
  };

  // ── the work a watched conversation waits for, as the language lists amounts that make one whole (Intl's unit list) ──
  const TURKISH_WORK = { "settings.guard.work.workflow": { one: "{count} iş akışı", other: "{count} iş akışı" },
    "settings.guard.work.agent": { one: "{count} ajan", other: "{count} ajan" }, "settings.guard.work.teammate": { one: "{count} ekip üyesi", other: "{count} ekip üyesi" } };
  const work = (L) => [L.api.workLine({ workflow: 1, agent: 2 }), L.api.workLine({ workflow: 1, agent: 2, teammate: 3 }), L.api.workLine({ agent: 1, monitor: 2 })];
  result.work = {
    en: work(formsPage(FORMS_ENGLISH)),
    tr: work(formsPage(FORMS_TURKISH, TURKISH_WORK)),
    trIntl: [["1 iş akışı", "2 ajan"], ["1 iş akışı", "2 ajan", "3 ekip üyesi"]].map((items) =>
      [new Intl.ListFormat("tr-TR", { type: "unit" }).format(items), new Intl.ListFormat("tr-TR", { type: "conjunction" }).format(items)]),
  };

  // ── the hidden sizing text of the guard's status: the armed chip, the story over the default caps and Resume now ──
  const FRENCH_GUARD = {
    "settings.guard.live.chip.armed": "Armée", "settings.guard.live.watching": "Surveille {limits}. Chaque limite surveillée est sous son plafond.",
    "settings.guard.live.watched.session": "la limite de session à {percent}", "settings.guard.live.watched.weekly": "la limite hebdomadaire à {percent}",
    "settings.guard.live.resume": "Reprendre maintenant",
  };
  const PSEUDO_GUARD = {
    "settings.guard.live.chip.armed": "[Árméd]", "settings.guard.live.watching": "[Wátçhıñğ {limits}.]",
    "settings.guard.live.watched.session": "[thé şéşşıöñ lımıt át {percent}]", "settings.guard.live.watched.weekly": "[thé wééklý lımıt át {percent}]",
    "settings.guard.live.resume": "[Réşümé ñöw]",
  };
  const hiddenGuard = (L) => ({ html: L.api.guardLivePlaceholder(), percents: [L.api.fmtPct(95), L.api.fmtPct(90)] });
  result.hiddenGuard = {
    en: hiddenGuard(formsPage(FORMS_ENGLISH)), pseudo: hiddenGuard(formsPage(FORMS_PSEUDO, PSEUDO_GUARD)),
    fr: hiddenGuard(formsPage(FORMS_FRENCH, FRENCH_GUARD)), frEnglish: hiddenGuard(formsPage(FORMS_FRENCH)),
  };

  // ── the names: translate="no" on another language's page (a theme, a colour, a font, a supporter, a tier, a session id, a
  // folder, a version), none on an English page, whose markup is as it was ──
  const named = (L) => {
    const P = L.api;
    const els = { "#set-themes": element("set-themes"), "#set-accents": element("set-accents"), "#set-mode": element("set-mode"),
      "#set-theme-meta": element("set-theme-meta"), "#about-supporters": element("about-supporters"), "#about-supporters-meta": element("about-supporters-meta") };
    const main = element("main");
    main.querySelector = (sel) => els[sel] || null;
    P.S.themes = FORMS_THEMES;
    P.S.settings = {};
    P.S.data = { state: { status: "live" }, model_names: {}, settings: {}, theme: themeState("nostromo", "blue") };
    P.syncThemePicker(main);
    P.S.supporters = { supporters: [], tiers: [{ tier: "Example tier one", names: ["Avery Example"] }], error: null };
    P.renderSupporters(main);
    P.S.guard = guardAnswer(holding([SESSION_OVER]), toldN(1), [waiterOf("77b0aa10-9d3e", "C:\\Demo\\atlas-web")], SETUP_OK,
      [watcherOf("5d2b7e40-1ccc", { agent: 1 })]);
    const live = P.guardLiveHtml(P.guardView(), GUARD_T);
    const setup = P.guardSetupHtml(P.guardView());
    P.S.guard = null;
    P.S.supporters = null;
    P.S.data = null;
    return { cards: els["#set-themes"].innerHTML, accents: els["#set-accents"].innerHTML, metaTranslate: els["#set-theme-meta"].getAttribute("translate"),
      meta: els["#set-theme-meta"].textContent, fonts: P.fontsCardBody(), supporters: els["#about-supporters"].innerHTML, live, setup };
  };
  result.named = { en: named(formsPage(FORMS_ENGLISH)), fr: named(formsPage(FORMS_FRENCH)) };

  // ── the sign-in help: the commands are placeholders, inserted as they are; {check} is the button's own words ──
  const help = (L) => {
    const P = L.api;
    const out = {};
    for (const [name, status, extra] of [["missing", "no_credentials", {}], ["stale", "stale", { status_detail: "The sign-in has expired." }],
      ["refused", "stale", { status_detail: "Claude did not accept the sign-in (HTTP 403).", signin_refused: 403 }]]) {
      P.S.data = { state: Object.assign({ status, updated_at: SIGN_UPDATED }, extra), model_names: {}, settings: {} };
      out[name] = P.statusBanner();
    }
    P.S.data = null;
    return out;
  };
  const FRENCH_HELP = { "signin.check": "Vérifier", "signin.expired.renew": "{product} renouvelle la connexion. Lancez {command} dans PowerShell, puis appuyez sur {check}.",
    "signin.expired.refused": "Lancez {command}, tapez {login}, puis appuyez sur {check}." };
  result.help = { en: help(formsPage(FORMS_ENGLISH)), frOwn: help(formsPage(FORMS_FRENCH, FRENCH_HELP)) };

  // ── the case each look gives the words the page writes in natural case (#100's four rules), from the page's own markup ──
  const P = formsPage(FORMS_ENGLISH).api;
  P.S.guard = guardAnswer(holding([SESSION_OVER]), toldN(1), [waiterOf("77b0aa10-9d3e", "C:\\Demo\\atlas-web")], SETUP_OK);
  const markup = P.toggleRow("show_floating", P.tLine("settings.row.show_floating.title"), P.tLine("settings.row.show_floating.help")) +
    '<section class="nm-card" data-card="guard"><div class="nm-card-in"><div id="guard-live">' + P.guardLiveHtml(P.guardView(), GUARD_T) +
    '</div><div id="guard-setup">' + P.guardSetupHtml(P.guardView()) + "</div></div></section>" +
    '<section class="nm-card" data-card="about-credits"><div class="nm-card-in"><div class="nm-kv nm-authors"><span>' + P.t("about.credits.authors") +
    "</span><b>" + P.tHtml("about.credits.byline", { author: "Chris Carpenter", assistant: "Claude" }) + "</b></div></div></section>";
  P.S.guard = null;
  const targets = {
    switch: ".nm-toggle .lbl", label: "#guard-live .nm-kv span:not(.nm-data)", value: "#guard-live .nm-kv b",
    session: "#guard-live .nm-kv span.nm-data", version: "#guard-setup .nm-kv b.nm-data", hooks: "#guard-setup .nm-kv span",
    authors: ".nm-authors span", byline: ".nm-authors b",
  };
  result.caps = {};
  for (const [look, set] of Object.entries(CASE_LOOKS)) {
    const rules = caseRules(set.theme);
    const doc = DOM.createDocument(shell);
    doc.documentElement.setAttribute("data-theme", set.theme);
    doc.documentElement.setAttribute("data-variant", set.variant);
    doc.querySelector("#main").innerHTML = markup;
    result.caps[look] = {};
    for (const [name, selector] of Object.entries(targets)) {
      const el = doc.querySelector(selector);
      result.caps[look][name] = el ? [caseOf(el, rules).value, el.textContent] : null;
    }
  }
  out.forms100 = result;
}

// the label and value of each row of a kvGrid, as text
function kvRows(html) {
  return Array.from(String(html).matchAll(/<div class="nm-kv"><span[^>]*>([^<]*)<\/span><b[^>]*>([^<]*)<\/b><\/div>/g), (m) => [m[1], m[2]]);
}

// ── Refresh and the reports (#116): what Refresh asks for again and when, and the time each report's figures stand for ──
// A page of its own (the blocks above leave theirs as they end), answered from the dev server's frozen answers
// (fixtures/page_words_inputs.json), its clock held at their moment. A look is what the page does each second: it asks for
// the reports it draws from (pageStats, loadStat), and a report is fetched only when it is missing, past its TTL or due.
async function refreshStale() {
  const L = load();
  const P = L.api;
  const INPUTS = JSON.parse(fs.readFileSync(path.join(__dirname, "fixtures", "page_words_inputs.json"), "utf8"));
  const T0 = Date.parse(INPUTS.now);
  let clock = T0;
  vm.runInContext("Date", L.box).now = () => clock;
  L.box.clearTimeout = () => {};
  const asked = [];
  let failing = false;
  let lost = false;
  L.box.fetch = (url, init) => {
    const where = String(url);
    if (where === "/api/refresh" && init && init.method === "POST") { return answer(200, { ok: true })(); }
    const report = /^\/api\/analytics\/(([a-z]+).*)$/.exec(where);
    if (!report) { return new Promise(() => {}); }                            // the state: never answered here
    asked.push(report[1]);
    if (lost) { return Promise.reject(new TypeError("Failed to fetch")); }    // the dashboard lost its link
    return failing ? answer(503, { error: "statistics are not available right now" })() : answer(200, INPUTS[report[2]])();
  };
  const start = () => { P.S.stats = {}; P.S.data = JSON.parse(JSON.stringify(INPUTS.state)); P.S.inFlight = false; failing = false; lost = false; clock = T0; };
  const during = async (fn) => { asked.length = 0; fn(); await settle(); return asked.slice(); };      // what one step asked for
  const look = (page) => () => { P.S.page = null; L.box.location.hash = "#" + page; P.pageStats(page).forEach((e) => P.loadStat(e, false)); };
  const stale = (page) => (P.buildModel(page).top.filter((part) => part.key === "stale")[0] || { html: "" }).html;
  const result = { pages: {} };
  for (const page of ["overview", "limits", "cost", "efficiency", "history"]) {
    start();
    const r = { first: await during(look(page)) };
    clock = T0 + 15000;
    r.insideTtl = await during(look(page));             // inside every report's TTL (pacing's, 20 s, is the shortest)
    failing = true;
    r.refresh = await during(P.refreshAll);             // what the header's Refresh runs; every report fails
    clock += 1000;
    r.cooling = await during(look(page));               // inside the retry wait (STAT_RETRY_MS, 5 s)
    clock += 5000;
    r.retried = await during(look(page));
    clock += 1000;
    r.refreshCooling = await during(P.refreshAll);      // Refresh inside that retry wait asks again at once; it fails too
    failing = false;
    clock += 6000;
    r.answered = await during(look(page));
    r.bannerAfter = stale(page);
    clock += 1000;
    r.afterAnswer = await during(look(page));           // an answer ends the mark: inside the TTL, nothing
    result.pages[page] = r;
  }
  // the newest report of a kind stands in for a window on its way (lastGoodEntry), after Refresh too. The week's report is
  // fetched again last, so it is the newest but neither the first nor the last in the cache.
  start();
  P.S.ui.costWindow = "cycle";
  await during(look("cost"));                           // the cycle's report, fetched at T0
  clock = T0 + 5000;
  P.S.ui.costWindow = "week";
  await during(look("cost"));                           // the week's, 5 s later
  clock = T0 + 10000;
  P.S.ui.costWindow = "today";
  await during(look("cost"));                           // today's, 10 s later
  clock = T0 + 40000;
  P.S.ui.costWindow = "week";
  result.lastGoodAgain = await during(look("cost"));    // the week's again, past cost's TTL (30 s): now the newest
  clock = T0 + 45000;
  failing = true;
  result.lastGoodAsked = await during(P.refreshAll);    // all due; the page's own (the week's) asked again, and failed
  P.S.ui.costWindow = "month";                          // a window whose report has not come
  result.lastGood = (P.lastGoodEntry("cost") || { key: null }).key;
  P.S.ui.costWindow = "cycle";
  // a saved billing day or plan price (saveSettings) marks the reports due too: the page's report is asked again, and when
  // it fails its figures keep their age
  start();
  await during(look("cost"));
  clock = T0 + 15000;
  failing = true;
  result.settingsAsked = await during(P.invalidateStats);
  result.settingsBanner = stale("cost");
  // the mark reaches the reports of every page, not only the one on screen: Refresh pressed on Cost, and a billing day or
  // plan price saved on Settings, which draws from no report (saveSettings runs there)
  start();
  await during(look("overview"));                       // the cycle's cost, pacing and history, fetched at T0
  clock = T0 + 5000;
  P.S.page = null; L.box.location.hash = "#cost";
  result.refreshOnCost = await during(P.refreshAll);
  clock = T0 + 10000;
  result.refreshLaterOverview = await during(look("overview"));   // inside every TTL
  start();
  await during(look("overview"));
  await during(look("cost"));
  clock = T0 + 5000;
  P.S.page = "settings"; L.box.location.hash = "#settings";
  result.settingsPageAsked = await during(P.invalidateStats);
  clock = T0 + 10000;
  result.settingsLaterCost = await during(look("cost"));
  result.settingsLaterOverview = await during(look("overview"));
  // the link lost after Refresh (the fetch rejects): the report keeps its mark, so once its retry wait is over it is asked
  // for again, though its figures are inside their TTL
  start();
  await during(look("cost"));
  clock = T0 + 15000;
  lost = true;
  result.lostAsked = await during(P.refreshAll);
  lost = false;
  clock = T0 + 16000;
  result.lostCooling = await during(look("cost"));
  result.lostBanner = stale("cost");
  clock = T0 + 21000;
  result.lostRetried = await during(look("cost"));
  out.refreshStale = result;
}

// ── #101: night_city's severity chip word for a screen reader (sevWord) ─────────────────────────────────────────────────
// A warning and a critical limit's cards (the Overview's, Limits') and a warned card() (Cost's Fast mode card), in English, on a
// French page whose catalog lacks the chip words (English stands in) and on one that has them (made up here).
{
  const french = { setting: "fr", language: "fr", system: "fr", format: "fr-FR", clock: 24, offered: ["en", "fr"] };
  const meta = (sel) => (sel === 'meta[name="monitor-locale"]' ? { getAttribute: (k) => (k === "content" ? JSON.stringify(french) : null) } : null);
  const own = { "page.night_city.chip.warn": "Alerte", "page.night_city.chip.crit": "Critique" };
  const pages = {
    en: api,
    fr: load(meta, { MonitorI18n: { language: "fr", strings: {}, fallback: EN_CATALOG.fallback } }).api,
    frOwn: load(meta, { MonitorI18n: { language: "fr", strings: own, fallback: EN_CATALOG.fallback } }).api,
  };
  const limit = (severity) => ({ kind: "weekly_all", label: "WEEKLY", percent: 90, severity, window_seconds: 604800,
    resets_at: new Date(Date.now() + 2 * 24 * 3600 * 1000).toISOString() });
  const entry = { data: null, error: "", digest: "d", key: "pacing" };
  const titleRow = (html) => (/<div class="nm-card-t">([\s\S]*?)<\/div>/.exec(html) || [])[1] || null;
  out.sevWords = {};
  for (const [name, P] of Object.entries(pages)) {
    const rows = {};
    P.S.nextCharts = {};                             // where a card's chart waits to be drawn (chartHost)
    for (const severity of ["warning", "critical", "normal"]) {
      rows["overview-" + severity] = titleRow(P.limitCard(limit(severity), { meta: P.tLine("limit.meta.weekly") }));
      rows["limits-" + severity] = titleRow(P.pacingCard(limit(severity), null, "weekly", entry, Date.now()));
    }
    rows["card-warn"] = titleRow(P.card({ key: "fast", title: P.tLine("cost.fast.title"), meta: P.tLine("cost.fast.meta"), cls: "span-4 is-warn", body: "" }));
    rows["card-plain"] = titleRow(P.card({ key: "fast", title: P.tLine("cost.fast.title"), meta: P.tLine("cost.fast.meta"), cls: "span-4", body: "" }));
    out.sevWords[name] = rows;
  }
}

// ── #123: Settings' status line clears itself, and #main keeps the bar's height while it shows ──────────────────────────────
// A page of its own (English; a French one whose line is marked lang="en"), its clock (Date.now) and its timers made up here: a
// line written with setStatus, then the count's looks fired as their time comes. Gives each write the line took (and when),
// what it showed at given times, its attributes and class, the line the page keeps (S.status), the timers left, and what #main
// keeps of the bar's height through a ResizeObserver made up here (the line's box 37.39 px tall).
{
  const clearPage = (locale) => {
    const L = formsPage(locale);
    const P = L.api;
    const line = L.els["#set-status"];
    const main = L.els["#main"];
    const pg = { L, P, line, main, clock: 0, timers: [], next: 0, writes: [], hovered: false, props: {}, observed: [], disconnects: 0,
      listeners: {}, inMain: [line], scrolls: [] };
    vm.runInContext("Date", L.box).now = () => pg.clock;
    L.box.setTimeout = (fn, ms) => { pg.timers.push({ id: ++pg.next, at: pg.clock + ms, fn }); return pg.next; };
    L.box.clearTimeout = (id) => { pg.timers = pg.timers.filter((t) => t.id !== id); };
    let text = "", html = "", cls = "nm-status";
    Object.defineProperty(line, "textContent", { get: () => text, set: (v) => { text = String(v); html = text; pg.writes.push(["text", text, pg.clock]); } });
    Object.defineProperty(line, "innerHTML", { get: () => html, set: (v) => { html = String(v); text = html.replace(/<[^>]*>/g, ""); pg.writes.push(["html", html, pg.clock]); } });
    Object.defineProperty(line, "className", { get: () => cls, set: (v) => { cls = String(v); pg.writes.push(["class", cls, pg.clock]); } });
    const setAttr = line.setAttribute, unsetAttr = line.removeAttribute;
    line.setAttribute = (k, v) => { setAttr(k, v); pg.writes.push(["attr", k + "=" + v, pg.clock]); };
    line.removeAttribute = (k) => { if (line.getAttribute(k) !== null) { pg.writes.push(["unattr", k, pg.clock]); } unsetAttr(k); };
    setAttr("role", "status");
    setAttr("aria-live", "polite");
    line.matches = (sel) => sel === ":hover" && pg.hovered;
    line.addEventListener = (type, fn) => { (pg.listeners[type] = pg.listeners[type] || []).push(fn); };
    line.contains = (el) => el === line;
    main.contains = (el) => pg.inMain.includes(el);
    line.parentNode = main;
    line.getBoundingClientRect = () => ({ top: 400, bottom: 437.39, height: 37.39 });
    main.style = { setProperty: (k, v) => { pg.props[k] = v; }, removeProperty: (k) => { delete pg.props[k]; } };
    L.box.ResizeObserver = function (fn) {
      this.observe = (el, opts) => { pg.observed.push({ line: el === line, opts, fn }); };
      this.disconnect = () => { pg.disconnects += 1; };
    };
    return pg;
  };
  // the clock moved on by ms, each timer fired as its time comes, in order
  const run = (pg, ms) => {
    const end = pg.clock + ms;
    for (;;) {
      const due = pg.timers.filter((t) => t.at <= end).sort((a, b) => a.at - b.at || a.id - b.id)[0];
      if (!due) { break; }
      pg.timers = pg.timers.filter((t) => t !== due);
      pg.clock = Math.max(pg.clock, due.at);
      due.fn();
    }
    pg.clock = end;
  };
  // an event on the line, as the page's listeners on it get it
  const fire = (pg, type, event) => { (pg.listeners[type] || []).forEach((fn) => fn(Object.assign({ type }, event || {}))); };
  const saved = (pg) => pg.P.setStatus(pg.P.tHtmlLine("settings.status.saved", { setting: pg.P.inLine(pg.P.settingLine("float_text_fx")) }), false);
  const refused = (pg) => pg.P.setStatus(pg.P.tHtmlLine("settings.status.not_saved", { reason: "HTTP 502" }), true);
  // when the line was emptied after it was last written (ms on the page's clock), or null
  const clearedAt = (pg) => {
    const words = pg.writes.filter((w) => w[0] === "text" || w[0] === "html");
    const last = words[words.length - 1];
    return last && last[1] === "" && words.length > 1 ? last[2] : null;
  };
  const state = (pg) => ({ text: pg.line.textContent, cls: pg.line.className, lang: pg.line.getAttribute("lang"), role: pg.line.getAttribute("role"),
    live: pg.line.getAttribute("aria-live"), kept: JSON.parse(JSON.stringify(pg.P.S.status)), timers: pg.timers.length, room: pg.props["--pin-h"] || null });
  const result = { STATUS_CLEAR_MS: null, STATUS_STEP_MS: null };
  {
    const pg = clearPage(FORMS_ENGLISH);
    result.STATUS_CLEAR_MS = pg.P.STATUS_CLEAR_MS;
    result.STATUS_STEP_MS = pg.P.STATUS_STEP_MS;
    // a "Saved" line: what it shows at 5.5 s, when it clears, the page after
    saved(pg);
    const written = state(pg);
    run(pg, 5500);
    const at55 = state(pg);
    run(pg, 1500);
    result.cleared = { written, at55, after: state(pg), at: clearedAt(pg), writes: pg.writes.map((w) => w.slice(0, 2)) };
  }
  {
    // a new line 4 s after the first: the count starts again
    const pg = clearPage(FORMS_ENGLISH);
    saved(pg);
    run(pg, 4000);
    refused(pg);
    run(pg, 5000);
    const at9 = state(pg);
    run(pg, 2000);
    result.restart = { at9, after: state(pg), at: clearedAt(pg) };
  }
  for (const [name, hold, free] of [["hover", (pg) => { pg.hovered = true; fire(pg, "pointermove", { movementX: 3, movementY: 1 }); },
    (pg) => { pg.hovered = false; fire(pg, "pointerleave"); }],
    ["hidden", (pg) => { pg.L.box.document.visibilityState = "hidden"; }, (pg) => { pg.L.box.document.visibilityState = "visible"; }]]) {
    // the pointer on the line (or the window hidden) from 1 s to 21 s: the count waits, then goes on where it was
    const pg = clearPage(FORMS_ENGLISH);
    saved(pg);
    run(pg, 1000);
    hold(pg);
    run(pg, 20000);
    const held = state(pg);
    free(pg);
    run(pg, 4500);
    const freed = state(pg);
    run(pg, 1500);
    result[name] = { held, freed, after: state(pg), at: clearedAt(pg) };
  }
  {
    // a refusal (is-err) on an English page, and a French page's line marked lang="en": each write the line took from the
    // line's own write to the clear, and nothing written after it
    const english = clearPage(FORMS_ENGLISH);
    refused(english);
    const before = english.writes.length;
    run(english, 7000);
    const enWrites = english.writes.slice(before).map((w) => w.slice(0, 2));
    run(english, 10000);
    const french = clearPage(FORMS_FRENCH);
    saved(french);
    const frWritten = state(french);
    const frBefore = french.writes.length;
    run(french, 7000);
    result.announce = { en: { writes: enWrites, after: state(english), later: english.writes.length - before - enWrites.length },
      fr: { written: frWritten, writes: french.writes.slice(frBefore).map((w) => w.slice(0, 2)), after: state(french) } };
  }
  {
    // Settings left 2 s after a line: the count ends; nothing is written to the line after, and #main keeps no height
    const pg = clearPage(FORMS_ENGLISH);
    pg.L.elements.main = pg.main;
    pg.P.S.page = "settings";
    saved(pg);
    pg.observed.forEach((o) => o.fn());
    run(pg, 2000);
    const shown = state(pg);
    const before = pg.writes.length;
    pg.L.box.location.hash = "#about";
    let error = null;
    try { pg.P.renderPage(); } catch (e) { error = String(e); }
    const left = state(pg);
    run(pg, 10000);
    result.leave = { shown, left, error, page: pg.P.S.page, writes: pg.writes.slice(before).filter((w) => w[0] !== "html").map((w) => w.slice(0, 2)),
      disconnects: pg.disconnects };
  }
  {
    // #main keeps the bar's height: one observer of the line's border box, the height rounded up while the line shows, none once
    // it is empty
    const pg = clearPage(FORMS_ENGLISH);
    saved(pg);
    refused(pg);
    const observed = pg.observed.map((o) => ({ line: o.line, opts: o.opts }));
    pg.observed.forEach((o) => o.fn());
    const shown = pg.props["--pin-h"] || null;
    run(pg, 7000);
    pg.observed.forEach((o) => o.fn());
    result.room = { observed, shown, after: pg.props["--pin-h"] || null, disconnects: pg.disconnects };
  }
  {
    // #123's review: a pointer resting where the bar is laid out (it matches :hover, the boundary events come, and a move of
    // nothing) from 1 s: the count goes on, the line clears 6 s after it was written. And a pointer moved onto a line holds it,
    // but a new line written under it starts unheld: it clears 6 s after it was written
    const resting = clearPage(FORMS_ENGLISH);
    saved(resting);
    run(resting, 1000);
    resting.hovered = true;
    ["pointerover", "pointerenter", "mouseover", "mouseenter"].forEach((type) => fire(resting, type));
    fire(resting, "pointermove", { movementX: 0, movementY: 0 });
    run(resting, 20000);
    const rewritten = clearPage(FORMS_ENGLISH);
    saved(rewritten);
    run(rewritten, 1000);
    rewritten.hovered = true;
    fire(rewritten, "pointermove", { movementX: 0, movementY: -2 });
    run(rewritten, 3000);
    const held = state(rewritten);
    refused(rewritten);
    run(rewritten, 7000);
    result.resting = { hovered: resting.line.matches(":hover"), after: state(resting), at: clearedAt(resting) };
    result.rewritten = { held, after: state(rewritten), at: clearedAt(rewritten) };
  }
  {
    // #123's review: a late look. The window hidden 1 s after a line, one look while hidden, then the next look 60 s late as the
    // window shows (a hidden page's timers are slowed); and a PC asleep an hour from 1 s after a line: the late look counts a
    // second at most
    const late = (hide, by) => {
      const pg = clearPage(FORMS_ENGLISH);
      saved(pg);
      run(pg, 1000);
      if (hide) {
        pg.L.box.document.visibilityState = "hidden";
        run(pg, 500);
      }
      const lateAt = pg.clock + by;
      pg.timers.forEach((t) => { t.at = lateAt; });
      pg.clock = lateAt - 1;
      pg.L.box.document.visibilityState = "visible";
      run(pg, 1);
      const atLate = state(pg);
      run(pg, 3000);
      const at3 = state(pg);
      run(pg, 6000);
      return { lateAt, atLate, at3, after: state(pg), at: clearedAt(pg) };
    };
    result.late = { hidden: late(true, 60000), asleep: late(false, 3600000) };
  }
  {
    // #123's review: the control in use kept clear of the bar its line raises (the bar's box 400-437.39 px). A switch (its box
    // under the bar at 410-430 px, or clear of it at 300-320 px) focused in #main; the focus outside #main and a button pressed
    // under the bar first; neither. Each scroll asked: of what, how, and #main's --pin-h then. Then the observer's turn (a
    // resize) and a second line
    const offPage = () => {
      const pg = clearPage(FORMS_ENGLISH);
      pg.L.box.document.activeElement = pg.L.box.document.body;
      return pg;
    };
    const control = (pg, name, top, button) => {
      const box = { getBoundingClientRect: () => ({ top, bottom: top + 20, height: 20 }),
        scrollIntoView: (opts) => { pg.scrolls.push({ of: name, opts, room: pg.props["--pin-h"] || null }); } };
      const el = button ? Object.assign(box, { nodeType: 1, hasAttribute: () => false, getAttribute: () => null })
        : { nodeType: 1, closest: (sel) => (sel === ".nm-toggle" ? box : null) };
      el.closest = button ? (sel) => (sel === "button" ? el : null) : el.closest;
      pg.inMain.push(el);
      return el;
    };
    const focused = (top) => {
      const pg = offPage();
      pg.L.box.document.activeElement = control(pg, "switch", top, false);
      saved(pg);
      const first = pg.scrolls.slice();
      pg.observed.forEach((o) => o.fn());
      const resized = pg.scrolls.length - first.length;
      refused(pg);
      return { scrolls: first, resized, again: pg.scrolls.length - first.length - resized };
    };
    const pressed = offPage();
    pressed.P.settingsClick({ target: control(pressed, "button", 420, true) });
    saved(pressed);
    const none = offPage();
    saved(none);
    result.offControl = { under: focused(410), clear: focused(300), pressed: pressed.scrolls, none: none.scrolls };
  }
  out.statusClear = result;
}

// ── Starbase's hooks (#66): what the page carries for the variants' sheets to draw, in each variant, and none of it in the three
// shipped looks but #uplink's data-status: the header's link word (the widget's, in the variant's words), a limit card's severity
// word, a percent's sign as an element of its own, the daily chart's sizes from its host, and the usage guard's mark. Overseer
// (#82: the theme lists hold it) takes the first four in its own words (#80) and no guard mark; its five colours write one markup.
{
  const STARBASE = ["federation", "empire", "republic", "dominion"];
  const LOOKS = [["nostromo", "amber"], ["night_city", "blackwall"], ["gates", "blue-dark"]].concat(STARBASE.map((v) => ["starbase", v]),
    [["overseer", "tesla"]]);
  const lookName = (theme, variant) => (theme === "starbase" ? variant : theme);
  const catalogOf = (language) => {
    const data = JSON.parse(fs.readFileSync(path.join(webui, "i18n", language + ".json"), "utf8"));
    return Object.fromEntries(Object.entries(data).filter(([key]) => !key.startsWith("_")));
  };
  const metaOf = (locale) => (sel) => (sel === 'meta[name="monitor-locale"]'
    ? { getAttribute: (k) => (k === "content" ? JSON.stringify(locale) : null) } : null);
  const pageIn = (language, format, strings) => (language === "en" ? load() : load(
    metaOf({ setting: language, language, system: language, format, clock: 24, offered: ["en", language] }),
    strings === undefined ? {} : { MonitorI18n: { language, strings, fallback: EN_CATALOG.fallback } }));
  // English; French and Turkish with their catalogs; French with no catalog of its own (English stands in, marked lang="en")
  const PAGES = { en: pageIn("en"), fr: pageIn("fr", "fr-FR", catalogOf("fr")), tr: pageIn("tr", "tr-TR", catalogOf("tr")),
    frNone: pageIn("fr", "fr-FR", {}) };
  const lookAs = (page, theme, variant) => {
    page.box.document.documentElement.setAttribute("data-theme", theme);
    page.box.document.documentElement.setAttribute("data-variant", variant);
  };
  const unlook = (page) => {
    page.box.document.documentElement.removeAttribute("data-theme");
    page.box.document.documentElement.removeAttribute("data-variant");
    Object.assign(page.api.S, { data: null, stats: {}, settings: {}, linkOk: null });
  };
  const at = (ms) => new Date(Date.now() + ms).toISOString();
  const USAGE = { fetched_at: at(-12000), limits: [], breakdown: [], spend: null };
  const stateOf = (status, extra) => Object.assign({ status, updated_at: at(-12000), usage: USAGE,
    ingest: { running: false, files_done: 1, files_total: 1 }, unpriced_models: [], windows: {}, burn: null }, extra || {});
  const HEADER_IDS = ["uplink", "uplink-dot", "uplink-text", "screen", "data-age", "refresh", "health"];
  const R = { looks: LOOKS.map(([theme, variant]) => lookName(theme, variant)), header: {}, cards: {}, guard: {} };

  // the header in each state: [the link's words, their lang, #uplink's data-status, the health box's link row, #screen's
  // data-guard]; "first" is the header before any state (renderFirstChrome)
  const header = (page, theme, variant) => {
    const P = page.api;
    const els = page.elements;
    lookAs(page, theme, variant);
    const seen = {};
    for (const code of ["live", "loading", "stale", "offline", "rate_limited", "no_credentials", "paused", "lost", "made_up", "none"]) {
      Object.assign(P.S, { data: null, stats: {}, settings: {}, linkOk: code === "lost" ? false : null });
      for (const id of HEADER_IDS) { els[id] = element(id); }
      if (code !== "none") {
        P.S.data = { state: stateOf(code === "lost" ? "live" : code), model_names: {} };
      }
      P.renderChrome();
      const row = /<b class="(?:ok|is-down)"(?: lang="[^"]*")?><i[^>]*><\/i>([^<]*)<\/b>/.exec(els.health.innerHTML) || [];
      seen[code] = [els["uplink-text"].textContent, els["uplink-text"].getAttribute("lang"), els.uplink.getAttribute("data-status"),
        row[1] === undefined ? null : row[1], els.screen.getAttribute("data-guard")];
    }
    Object.assign(P.S, { data: null, linkOk: null });
    for (const id of HEADER_IDS) { els[id] = element(id); }
    P.renderFirstChrome();
    seen.first = [els["uplink-text"].textContent, els["uplink-text"].getAttribute("lang"), els.uplink.getAttribute("data-status")];
    unlook(page);
    return seen;
  };

  // a limit card's head and figure on the Overview (limitCard) and on Limits (pacingCard), at each severity, and the cache
  // card's two figures
  const cards = (page, theme, variant) => {
    const P = page.api;
    lookAs(page, theme, variant);
    const limit = (severity) => ({ kind: "session", label: "SESSION", percent: 47, severity, resets_at: at(3 * 3600000), window_seconds: 18000 });
    const entry = { data: null, error: "", digest: "d", key: "pacing" };
    const head = (html) => (/<div class="nm-card-t">(.*?)<\/div>/.exec(html) || [])[1];
    const big = (html) => (/<div class="nm-big(?: [^"]*)?">(.*?)<\/div>/.exec(html) || [])[1];
    const seen = {};
    P.S.nextCharts = {};                                                 // the pacing card's chart host
    for (const severity of ["normal", "warning", "critical"]) {
      const card = P.limitCard(limit(severity), { meta: P.tLine("limit.meta.session") });
      const pacing = P.pacingCard(limit(severity), null, "session", entry, Date.now());
      seen[severity] = { head: head(card), big: big(card), pacingHead: head(pacing), pacingBig: big(pacing),
        label: (/^<section [^>]*aria-label="([^"]*)"/.exec(card) || [])[1] || null };
    }
    const figures = (n) => [...P.efficiencyCard(n).matchAll(/<div class="nm-big m">(.*?)<\/div>/g)].map((m) => m[1]);
    seen.cache = figures({ hit: 0.948, thinking: 0.2, saved: 2500, loaded: true });
    seen.cacheNone = figures({ hit: null, thinking: null, saved: 0, loaded: true });
    seen.fmt = [P.fmtPct(47), P.FMT.percent("94.8"), P.fmtPct(20)];
    unlook(page);
    return seen;
  };

  // the usage guard in the header: [#screen's data-guard, #guard-mark's text, its data-guard, its lang, the bar's children by id]
  const guard = (page, theme, variant) => {
    const P = page.api;
    const els = page.elements;
    const doc = page.box.document;
    lookAs(page, theme, variant);
    for (const id of HEADER_IDS) { els[id] = element(id); }
    const bar = {
      children: [],
      insertBefore(child, ref) {
        child.parentNode = bar;
        bar.children.splice(ref ? bar.children.indexOf(ref) : bar.children.length, 0, child);
        return child;
      },
      removeChild(child) {
        bar.children.splice(bar.children.indexOf(child), 1);
        child.parentNode = null;
        return child;
      },
    };
    for (const id of ["uplink", "data-age", "refresh"]) {
      els[id].parentNode = bar;
      bar.children.push(els[id]);
    }
    els["data-age"].nextSibling = els.refresh;                       // the header's order: the link, the data age, Refresh
    const byId = doc.getElementById;
    doc.getElementById = (id) => els[id] || bar.children.filter((c) => c.id === id)[0] || null;
    const seen = {};
    const show = (name, block, o) => {
      o = o || {};
      P.S.linkOk = null;
      P.S.data = { state: stateOf(o.status || "live", { guard: block, usage: o.noUsage ? null : USAGE }), model_names: {} };
      P.renderChrome();
      const mark = doc.getElementById("guard-mark");
      seen[name] = [els.screen.getAttribute("data-guard"), mark ? mark.textContent : null, mark ? mark.getAttribute("data-guard") : null,
        mark ? mark.getAttribute("lang") : null, bar.children.map((c) => c.id)];
    };
    const HOLD = 2 * 3600000 + 14 * 60000 + 30000;
    show("off", { state: "off", over: [], resume_at: null, policy: {} });
    show("armed", { state: "armed", over: [], resume_at: null, policy: {} });
    show("holding", { state: "holding", over: [{ name: "session" }], resume_at: at(HOLD), policy: {} });
    show("days", { state: "holding", over: [{ name: "weekly" }], resume_at: at(2 * 86400000 + 3 * 3600000 + 30000), policy: {} });
    show("soon", { state: "holding", over: [{ name: "session" }], resume_at: at(20000), policy: {} });
    show("holdNoResume", { state: "holding", over: [{ name: "session" }], resume_at: null, policy: {} });
    show("holdStale", { state: "holding", over: [{ name: "session" }], resume_at: at(HOLD), policy: {} }, { status: "stale" });
    show("holdNoReading", { state: "holding", over: [{ name: "session" }], resume_at: at(HOLD), policy: {} }, { noUsage: true });
    show("missing", undefined);
    show("again", { state: "armed", over: [], resume_at: null, policy: {} });
    show("offAgain", { state: "off", over: [], resume_at: null, policy: {} });
    doc.getElementById = byId;
    unlook(page);
    return seen;
  };

  for (const [name, page] of Object.entries(PAGES)) {
    R.header[name] = {};
    R.cards[name] = {};
    R.guard[name] = {};
    for (const [theme, variant] of LOOKS) {
      R.header[name][lookName(theme, variant)] = header(page, theme, variant);
      R.cards[name][lookName(theme, variant)] = cards(page, theme, variant);
      R.guard[name][lookName(theme, variant)] = guard(page, theme, variant);
    }
  }

  // the countdown in the guard's mark, beside the widgets' (render/model.py's format_countdown) in each tag
  const COUNTDOWN_MS = [183600000, 172800000, 12420000, 3600000, 1620000, 60000, 59000, 30000, -5000];
  R.countdown = {};
  for (const [name, language, format] of [["en", "en", "en-US"], ["pseudo", "pseudo", "en-US"], ["frFR", "fr", "fr-FR"],
    ["esES", "es", "es-ES"], ["trTR", "tr", "tr-TR"]]) {
    const page = language === "en" ? PAGES.en : load(metaOf({ setting: "system", language, system: language, format, clock: 24, offered: ["en", language] }));
    R.countdown[name] = COUNTDOWN_MS.map((ms) => page.api.countdownWords(ms));
  }

  // the daily chart's sizes: read from its host, in each look; a host that sets none draws it as before (132 px, a 68 px gutter
  // with the average's label), and hydrateCharts draws it again when a host's sizes change
  {
    const L = load();
    const P = L.api;
    L.box.getComputedStyle = (el) => ({ getPropertyValue: (name) => (el && el.vars && el.vars[name] !== undefined ? el.vars[name] : "") });
    const shape = (svg) => ({ viewBox: (/viewBox="([^"]*)"/.exec(svg) || [])[1], texts: [...svg.matchAll(/<text[^>]*>([^<]*)<\/text>/g)].map((m) => m[1]),
      line: (/<line class="mon-now" x1="0" x2="([^"]*)"/.exec(svg) || [])[1] || null });
    const C = { sizes: P.DAILY_SIZES, looks: {} };
    for (const [theme, variant] of LOOKS) {
      lookAs(L, theme, variant);
      P.S.stats = {};
      const e = P.statEntry("history");
      e.data = P.skelHistory();
      e.data.days.forEach((x, i) => { x.cost_usd = 1 + (i % 7); x.requests = i; });
      P.S.nextCharts = {};
      P.dailyChart(null);
      const spec = Object.values(P.S.nextCharts)[0];
      const sized = (vars) => P.chartSizes({ vars }, spec.sizes);
      const svg = (vars) => spec.build(600, sized(vars).values);
      C.looks[lookName(theme, variant)] = {
        sizes: spec.sizes, defaults: shape(svg({})), same: spec.build(600) === svg({}),
        tall: shape(svg({ "--chart-daily-h": "180px", "--chart-daily-gutter": "0" })), narrow: shape(svg({ "--chart-daily-gutter": "24px" })),
      };
      if (theme === "starbase" && variant === "federation") {
        C.read = [{}, { "--chart-daily-h": "180px", "--chart-daily-gutter": "0" }, { "--chart-daily-h": " 96 ", "--chart-daily-gutter": "24.5px" },
          { "--chart-daily-h": "calc(2 * 90px)", "--chart-daily-gutter": "-4px" }, { "--chart-daily-h": "10em", "--chart-daily-gutter": "" }]
          .map((vars) => sized(vars)).concat([P.chartSizes(null, spec.sizes), P.chartSizes({ vars: {} }, null)]);
        const h = { clientWidth: 600, vars: {}, writes: 0, shown: "", getAttribute: (k) => (k === "data-chart" ? "daily" : null) };
        Object.defineProperty(h, "innerHTML", { get: () => h.shown, set: (v) => { h.shown = v; h.writes += 1; } });
        P.S.charts = { daily: spec };
        const main = { querySelectorAll: () => [h] };
        const steps = [];
        const step = () => steps.push([h.writes, shape(h.shown).viewBox]);
        P.hydrateCharts(main); step();
        P.hydrateCharts(main); step();                                       // nothing changed: not drawn again
        h.vars = { "--chart-daily-h": "200px" };
        P.hydrateCharts(main); step();                                       // the host's height changed: drawn again
        h.vars = { "--chart-daily-h": "200px", "--chart-daily-gutter": "0" };
        P.hydrateCharts(main); step();
        C.hydrate = steps;
        P.S.charts = {};
      }
      unlook(L);
    }
    R.charts = C;
  }
  out.starbaseHooks = R;
}

// ── Overseer's hooks (#80): what the page writes for Overseer's sheet to draw, driven through renderChrome as the page does it.
// The header in each link state (the LINK screen's word, #uplink's data-status and class, #screen's is-stale and data-plate,
// the health box's LINK cell word, the gauges); the plate taken over every limit, not only the three the gauges show; the
// header before the first reading; the colour keys' words; the one fainter letter's marks; and none of it in another look.
{
  const catalogOf = (language) => {
    const data = JSON.parse(fs.readFileSync(path.join(webui, "i18n", language + ".json"), "utf8"));
    return Object.fromEntries(Object.entries(data).filter(([key]) => !key.startsWith("_")));
  };
  const metaOf = (locale) => (sel) => (sel === 'meta[name="monitor-locale"]'
    ? { getAttribute: (k) => (k === "content" ? JSON.stringify(locale) : null) } : null);
  const pageIn = (language, format, strings) => (language === "en" ? load() : load(
    metaOf({ setting: language, language, system: language, format, clock: 24, offered: ["en", language] }),
    strings === undefined ? {} : { MonitorI18n: { language, strings, fallback: EN_CATALOG.fallback } }));
  const at = (ms) => new Date(Date.now() + ms).toISOString();
  const limit = (kind, percent, severity, extra) => Object.assign({ kind, label: kind.toUpperCase(), percent, severity,
    resets_at: at(3 * 3600000), window_seconds: kind === "session" ? 18000 : 604800 }, extra || {});
  const FABLE = { scope_model: "Fable", allowance_pct: 50, used_pct_of_weekly: 3 };
  const OPUS = { scope_model: "Opus", allowance_pct: 50, used_pct_of_weekly: 40 };
  const usageOf = (limits) => ({ fetched_at: at(-12000), limits, breakdown: [], spend: null });
  const stateOf = (status, usage) => ({ status, updated_at: at(-12000), usage, ingest: { running: false, files_done: 1, files_total: 1 },
    unpriced_models: [], windows: {}, burn: null });
  // The gauges' row as the browser holds it (#127, in the way of fakeBlock): writing its markup makes an element for each
  // b.nm-gauge in it (the tag's attributes in any order, its style's custom properties, whether it holds the needle and the
  // needle's line, the caption after it), which keeps its own attributes, classes and --ov-a when the page changes them in
  // place. Its marks are the attributes it carries but its class and style (#131: none, since a gauge marks no severity).
  // The row counts its writes, and each gauge its style writes.
  const attrsOf = (text) => Object.fromEntries([...String(text).matchAll(/([\w-]+)="([^"]*)"/g)].map((a) => [a[1], a[2]]));
  const gaugeOf = (tag, inner, captionTag, caption) => {
    const attrs = attrsOf(tag);
    const el = element("gauge");
    const marks = new Set();
    const set = el.setAttribute;
    const unset = el.removeAttribute;
    el.setAttribute = (k, v) => { if (k !== "class" && k !== "style") { marks.add(k); } set(k, v); };
    el.removeAttribute = (k) => { marks.delete(k); unset(k); };
    el.marks = () => [...marks].sort();
    for (const [k, v] of Object.entries(attrs)) {
      if (k !== "class" && k !== "style") { el.setAttribute(k, v); }
    }
    const classes = new Set(String(attrs.class || "").split(/\s+/).filter(Boolean));
    el.classList = { add: (c) => classes.add(c), remove: (c) => classes.delete(c), contains: (c) => classes.has(c),
      toggle: (c, on) => { if (on === undefined ? !classes.has(c) : on) { classes.add(c); } else { classes.delete(c); } } };
    const props = {};
    for (const decl of String(attrs.style || "").split(";")) {
      const colon = decl.indexOf(":");
      if (colon > 0) { props[decl.slice(0, colon).trim()] = decl.slice(colon + 1).trim(); }
    }
    el.styleWrites = 0;
    el.style = { getPropertyValue: (k) => props[k] || "", setProperty: (k, v) => { props[k] = String(v); el.styleWrites += 1; },
      removeProperty: (k) => { delete props[k]; el.styleWrites += 1; } };
    const line = /<line class="ov-g-needle"([^>]*)\/>/.exec(inner);
    el.needle = line ? attrsOf(line[1]) : null;
    // the needle as an event's target (#148): its class, and closest() up to this gauge
    el.needleEl = line ? { line: el.needle, classList: { contains: (c) => c === "ov-g-needle" }, closest: (sel) => (sel === ".nm-gauge" ? el : null) } : null;
    el.querySelector = (sel) => (sel === ".ov-g-needle" ? el.needleEl : null);
    el.caption = [caption, attrsOf(captionTag)];
    el.read = () => ({ classes: [...classes].sort(), marks: el.marks(), turn: props["--ov-a"] || null, needle: el.needle });
    return el;
  };
  const fakeGap = (gap) => {
    let html = "";
    let gauges = [];
    gap.writes = 0;
    Object.defineProperty(gap, "innerHTML", {
      get: () => html,
      set: (value) => {
        html = String(value);
        gap.writes += 1;
        gauges = [...html.matchAll(/<b ([^>]*)>([\s\S]*?)<\/b><i([^>]*)>([^<]*)<\/i>/g)]
          .filter((m) => String(attrsOf(m[1]).class || "").split(/\s+/).includes("nm-gauge")).map((m) => gaugeOf(m[1], m[2], m[3], m[4]));
      },
    });
    gap.querySelectorAll = (sel) => (sel === ".nm-gauge" ? gauges.slice() : []);
    gap.gauges = () => gauges.slice();
  };
  // the page's header as a small tree: .nm-bar holds .nm-brand, #uplink and #data-age, and what renderOverseerHead adds to it
  const header = (page) => {
    const els = page.elements;
    const doc = page.box.document;
    for (const id of ["uplink", "uplink-dot", "uplink-text", "data-age", "refresh", "health"]) { els[id] = element(id); }
    const screen = element("screen");
    const classes = new Set();
    screen.classList = { toggle: (c, on) => { if (on) { classes.add(c); } else { classes.delete(c); } }, add: (c) => classes.add(c),
      remove: (c) => classes.delete(c), contains: (c) => classes.has(c) };
    els.screen = screen;
    const made = [];
    const bar = element("bar");
    const brand = element("brand");
    const adds = (html) => {
      const m = /^<(\w+) class="([^"]*)"(?: data-lbl="([^"]*)")?/.exec(html);
      const el = element(m[1]);
      el.className = m[2];
      if (m[3]) { el.setAttribute("data-lbl", m[3]); }
      if (m[2] === "nm-gap") { fakeGap(el); }                       // every row it makes, the one a look's return makes too
      el.parentNode = { removeChild: (child) => { made.splice(made.indexOf(child), 1); } };
      made.push(el);
    };
    for (const el of [brand, els.uplink, els["data-age"]]) { el.insertAdjacentHTML = (_where, html) => adds(html); }
    const one = (sel) => {
      if (sel === ".nm-brand") { return brand; }
      const lbl = /^\.nm-lbl\[data-lbl="(\w+)"\]$/.exec(sel);
      return made.filter((el) => (lbl ? el.className === "nm-lbl" && el.getAttribute("data-lbl") === lbl[1] : el.className === sel.slice(1)))[0] || null;
    };
    bar.querySelector = one;
    bar.querySelectorAll = () => made.slice();
    const query = doc.querySelector;
    doc.querySelector = (sel) => (sel === ".nm-bar" ? bar : query(sel));
    return { els, screen, classes, made, part: one };
  };
  const lookAs = (page, theme, variant) => {
    page.box.document.documentElement.setAttribute("data-theme", theme);
    page.box.document.documentElement.setAttribute("data-variant", variant);
  };
  const healthWord = (html) => ((/<b class="(?:ok|is-down)"(?: lang="[^"]*")?><i[^>]*><\/i>([^<]*)<\/b>/.exec(html) || [])[1] || null);
  // one reading of the header: [the LINK screen's word, data-status, #uplink's class, #screen is-stale, data-plate, the health
  // cell's word, each gauge's marks (its attributes but class and style), read from the gauges as they are now (#127: they
  // change in place)]
  const read = (h) => {
    const gap = h.part(".nm-gap");
    return [h.els["uplink-text"].textContent, h.els.uplink.getAttribute("data-status"), h.els.uplink.className, h.classes.has("is-stale"),
      h.screen.getAttribute("data-plate"), healthWord(h.els.health.innerHTML),
      gap ? gap.gauges().map((g) => g.marks()) : null];
  };
  const show = (page, h, code, limits) => {
    const P = page.api;
    Object.assign(P.S, { data: null, stats: {}, settings: {}, linkOk: code === "lost" ? false : null });
    P.S.data = { state: stateOf(code === "lost" ? "live" : code, usageOf(limits)), model_names: {} };
    P.renderChrome();
    return read(h);
  };
  const R = { states: {}, worst: {}, words: {}, keys: {}, fade: {}, first: null, gone: null };
  // the link states with the session at a warning, the week and Fable normal, and Opus (a second scoped limit) critical
  const page = load();
  const h = header(page);
  lookAs(page, "overseer", "pip");
  const MIXED = [limit("session", 75, "warning"), limit("weekly_all", 20, "normal"), limit("weekly_scoped", 6, "normal", FABLE),
    limit("weekly_scoped", 95, "critical", OPUS)];
  for (const code of ["live", "paused", "stale", "offline", "rate_limited", "no_credentials", "loading", "lost"]) {
    R.states[code] = show(page, h, code, MIXED);
  }
  // the plate over every limit: all normal; a second scoped limit at a warning, or critical, that no gauge shows; no limits
  const NORMAL = [limit("session", 10, "normal"), limit("weekly_all", 20, "normal"), limit("weekly_scoped", 6, "normal", FABLE)];
  R.worst.normal = show(page, h, "live", NORMAL);
  R.worst.secondWarning = show(page, h, "live", NORMAL.concat([limit("weekly_scoped", 82, "warning", OPUS)]));
  R.worst.secondCritical = show(page, h, "live", NORMAL.concat([limit("weekly_scoped", 95, "critical", OPUS)]));
  R.worst.pausedSecondCritical = show(page, h, "paused", NORMAL.concat([limit("weekly_scoped", 95, "critical", OPUS)]));
  R.worst.none = show(page, h, "live", []);
  // #128: a limit the usage guard holds on reads critical for the plate (the lamp's colour, the thumb), live and paused, as its
  // card's cap plate does (its gauge marks nothing, #131); no plate while the readings are old (stale, the page's lost link);
  // armed and a hold on no limit shown change nothing. The session is normal (13 % at a cap of 10), the others too
  const HELD_NORMAL = [limit("session", 13, "normal"), limit("weekly_all", 20, "normal"), limit("weekly_scoped", 6, "normal", FABLE)];
  const guardBlock = (state, name) => ({ state, over: state === "holding" ? [{ name, label: name, percent: 13, cap: 10, resets_at: null }] : [],
    resume_at: null, policy: { enabled: true, session_cap: 10 } });
  const guarded = (code, state, name) => {
    const P = page.api;
    Object.assign(P.S, { data: null, stats: {}, settings: {}, linkOk: code === "lost" ? false : null });
    P.S.data = { state: Object.assign(stateOf(code === "lost" ? "live" : code, usageOf(HELD_NORMAL)), { guard: guardBlock(state, name || "session") }),
      model_names: {} };
    P.renderChrome();
    return read(h);
  };
  R.held = { live: guarded("live", "holding"), paused: guarded("paused", "holding"), stale: guarded("stale", "holding"),
    lost: guarded("lost", "holding"), armed: guarded("live", "armed"), other: guarded("live", "holding", "OPUS WEEKLY") };
  // #130: the LINK lamp at half while the guard holds (DESIGN_NOTES 3.8), the hold read as the limit cards read it (heldOf):
  // #uplink carries data-held, which the sheet reads, while the guard holds on a limit of the reading, live or paused (the week,
  // and a second scoped limit no gauge shows, as much as the session); never while the readings are old (every status that is
  // not live or paused, and the page's lost link), armed, off or with no guard block, or on a hold on a limit the reading does
  // not have (no card is held then). One page, step by step, so that a hold that ends, or a link that goes, is seen to take it
  // away and a hold that comes back to bring it again; then the look's leaving, a hold in every other look, and the return.
  // Each step: [#uplink's data-status, its data-held (null for none), #screen's data-plate]
  {
    const pg = load();
    const hh = header(pg);
    lookAs(pg, "overseer", "boy");
    const holding = (name, label) => ({ state: "holding", over: [{ name, label, percent: 13, cap: 10, resets_at: null }],
      resume_at: null, policy: { enabled: true, session_cap: 10, weekly_cap: 10, scoped_cap: 10 } });
    const SESSION = holding("session", "session");
    const OFF = { state: "off", over: [], resume_at: null, policy: { enabled: false } };
    const WITH_OPUS = HELD_NORMAL.concat([limit("weekly_scoped", 13, "normal", OPUS)]);
    const lampAt = (code, guard, limits) => {
      const P = pg.api;
      Object.assign(P.S, { data: null, stats: {}, settings: {}, linkOk: code === "lost" ? false : null });
      P.S.data = { state: Object.assign(stateOf(code === "lost" ? "live" : code, usageOf(limits || HELD_NORMAL)),
        guard === null ? {} : { guard }), model_names: {} };
      P.renderChrome();
      return [hh.els.uplink.getAttribute("data-status"), hh.els.uplink.getAttribute("data-held"), hh.screen.getAttribute("data-plate")];
    };
    const STEPS = [
      ["held", "live", SESSION], ["armed", "live", guardBlock("armed")], ["again", "live", SESSION], ["off", "live", OFF],
      ["again2", "live", SESSION], ["none", "live", null], ["paused", "paused", SESSION], ["pausedArmed", "paused", guardBlock("armed")],
      ["pausedAgain", "paused", SESSION], ["stale", "stale", SESSION], ["back", "live", SESSION], ["offline", "offline", SESSION],
      ["back2", "live", SESSION], ["rate_limited", "rate_limited", SESSION], ["back3", "live", SESSION],
      ["no_credentials", "no_credentials", SESSION], ["back4", "live", SESSION], ["loading", "loading", SESSION],
      ["back5", "live", SESSION], ["lost", "lost", SESSION], ["back6", "live", SESSION],
      ["weekly", "live", holding("weekly", "weekly")], ["scoped", "live", holding("WEEKLY_SCOPED", "Opus weekly"), WITH_OPUS],
      ["other", "live", holding("OPUS WEEKLY", "OPUS WEEKLY")], ["last", "live", SESSION],
    ];
    const L = { steps: {}, looks: {} };
    for (const [name, code, guard, limits] of STEPS) {
      L.steps[name] = lampAt(code, guard, limits);
    }
    for (const [theme, variant] of [["nostromo", "amber"], ["night_city", "blackwall"], ["gates", "blue-dark"], ["starbase", "federation"],
      ["starbase", "empire"], ["starbase", "republic"], ["starbase", "dominion"], ["overseer", "pip"]]) {
      lookAs(pg, theme, variant);
      L.looks[theme === "starbase" ? variant : theme] = lampAt("live", SESSION);
    }
    R.lamp = L;
  }
  // the fainter letter's marks in English: the brand's word, DATA AGE, the Fable gauge's caption, DATA HEALTH and SOURCES
  const marks = (pg, hh) => ({ made: hh.made.map((el) => [el.className, el.textContent, el.getAttribute("data-ov-fade")]),
    captions: [...hh.part(".nm-gap").innerHTML.matchAll(/<i[^>]*?(?: data-ov-fade="([^"]*)")?>([^<]*)<\/i>/g)].map((m) => [m[2], m[1] || ""]),
    health: [...pg.elements.health.innerHTML.matchAll(/<(div class="nm-kick"|span)(?: data-ov-fade="([^"]*)")?>([^<]*)</g)].map((m) => [m[3], m[2] || ""]) });
  show(page, h, "live", NORMAL);
  R.fade.en = marks(page, h);
  // the header before the first reading: three empty gauges, so the row does not move when the reading comes
  Object.assign(page.api.S, { data: null, linkOk: null });
  page.api.renderFirstChrome();
  R.first = read(h);
  // the look's leaving takes it all away
  lookAs(page, "nostromo", "amber");
  page.api.renderChrome();
  R.gone = { made: h.made.length, plate: h.screen.getAttribute("data-plate"), health: page.elements.health.innerHTML.includes("data-ov-fade") };
  // the words in other languages: the pseudo-locale (its catalog made as i18n.pseudo_catalog makes it) has no fainter letter;
  // French says the lost link's one word in both places, and its SOURCES is the English word, so it keeps its fainter letter
  const PSEUDO_LETTERS = { a: "á", c: "ç", e: "é", g: "ğ", i: "ı", n: "ñ", o: "ö", s: "ş", u: "ü", y: "ý",
    A: "Á", C: "Ç", E: "É", G: "Ğ", I: "İ", N: "Ñ", O: "Ö", S: "Ş", U: "Ü", Y: "Ý" };
  const pseudoText = (text) => {
    const parts = String(text).split(/(\{[^{}]*\})/);
    const letters = parts.filter((_, i) => i % 2 === 0).join("").length;
    const pad = Array.from({ length: Math.ceil(letters * 0.4) }, (_, i) => "ıİğşéñ"[i % 6]).join("");
    return "[" + parts.map((part, i) => (i % 2 ? part : [...part].map((ch) => PSEUDO_LETTERS[ch] || ch).join(""))).join("") + (pad ? " " + pad : "") + "]";
  };
  const PSEUDO = Object.fromEntries(Object.entries(EN_CATALOG.fallback).map(([key, value]) => [key, value && typeof value === "object"
    ? Object.fromEntries(Object.entries(value).map(([form, text]) => [form, pseudoText(text)])) : pseudoText(value)]));
  for (const [name, pg] of [["pseudo", pageIn("pseudo", "en-US", PSEUDO)], ["fr", pageIn("fr", "fr-FR", catalogOf("fr"))]]) {
    const hh = header(pg);
    lookAs(pg, "overseer", "boy");
    R.words[name] = { live: show(pg, hh, "live", NORMAL), lost: show(pg, hh, "lost", NORMAL) };
    show(pg, hh, "live", NORMAL);
    R.fade[name] = marks(pg, hh);
  }
  // the colour keys: the five names in full, as the guide and every figure have them (#80), and Nostromo's as they were
  for (const [name, meta, variant] of [["overseer", overseerMeta, "rocket"], ["nostromo", nostromoMeta, "blue"]]) {
    const pg = load();
    pg.elements.variants = element("variants");
    pg.elements["phos-label"] = element("phos-label");
    pg.api.S.themes = [meta];
    pg.api.S.data = { theme: { id: meta.id, variant } };
    pg.api.renderVariants();
    R.keys[name] = [...pg.elements.variants.innerHTML.matchAll(/<button [^>]*class="(on|)"[^>]*>([^<]*)<\/button>/g)].map((m) => [m[2], m[1]]);
  }
  // #82, round 4: with each colour chosen in turn, each key as the page writes it ([its colour, its words, its class, its
  // aria-pressed, its tooltip]): the chosen one marked on (which keeps it pushed in and turns the knob) and pressed for a screen
  // reader, the rest not; and the same after the colour changes under a page that is open
  {
    const pg = load();
    pg.elements.variants = element("variants");
    pg.elements["phos-label"] = element("phos-label");
    pg.api.S.themes = [overseerMeta];
    const keysOf = (html) => [...html.matchAll(/<button ([^>]*)>([^<]*)<\/button>/g)].map((m) => {
      const attr = (k) => { const a = new RegExp("\\s" + k + '="([^"]*)"').exec(" " + m[1]); return a ? a[1] : null; };
      return [attr("data-accent"), m[2], attr("class"), attr("aria-pressed"), attr("title")];
    });
    R.pressed = {};
    for (const variant of overseerMeta.variants.map((v) => v.id)) {
      pg.api.S.data = { theme: { id: "overseer", variant } };
      pg.api.renderVariants();
      R.pressed[variant] = { label: pg.elements["phos-label"].textContent, keys: keysOf(pg.elements.variants.innerHTML) };
    }
  }
  const weekly = (percent, severity) => limit("weekly_all", percent, severity || "normal");
  const fable = (percent, severity) => limit("weekly_scoped", percent, severity || "normal", FABLE);
  const opus = (percent) => limit("weekly_scoped", percent, "normal", OPUS);
  const session = (percent, severity) => limit("session", percent, severity || "normal");
  const NO_SESSION = limit("session", null, "normal", { placeholder: true });
  // #127: a new reading turns the same needle. The plan's steps (T2) on a fresh page and header: after each state, how many times
  // the row has been written, each gauge as it is now (its classes, its marks, --ov-a and needle line), the captions and each
  // gauge's style writes; and the same state drawn by a fresh page, whose row is written once, so a row turned in place can be
  // held to the row a rewrite draws. Then the first steps again on the pseudo-locale's page, the turns at the scale's edges and
  // the gauge's drawing.
  {
    const gaugesOf = (hh) => { const gap = hh.part(".nm-gap"); return gap ? gap.gauges().map((g) => g.read()) : null; };
    const drawn = (pg, hh, code, limits) => {
      if (code === "first") {
        Object.assign(pg.api.S, { data: null, linkOk: null });
        pg.api.renderFirstChrome();
      } else {
        show(pg, hh, code, limits);
      }
      const gap = hh.part(".nm-gap");
      return { writes: gap ? gap.writes : null, gauges: gaugesOf(hh), captions: gap ? gap.gauges().map((g) => g.caption) : null,
        styleWrites: gap ? gap.gauges().map((g) => g.styleWrites) : null };
    };
    const fresh = (code, limits, pseudo) => {
      const pg = pseudo ? pageIn("pseudo", "en-US", PSEUDO) : load();
      const hh = header(pg);
      lookAs(pg, "overseer", "pip");
      const got = drawn(pg, hh, code, limits);
      return { writes: got.writes, gauges: got.gauges, captions: got.captions };
    };
    const STEPS = [
      ["s0", "first", null],
      ["s1", "live", [session(40), weekly(20), fable(6)]],
      ["s2", "live", [session(60), weekly(25), fable(6)]],
      ["s3", "live", [session(72, "warning"), weekly(25), fable(6)]],
      ["s4", "live", [session(95, "critical"), weekly(25), fable(6)]],
      ["s5", "stale", [session(95, "critical"), weekly(25), fable(6)]],
      // every gauge in place, not only the session's: each one turns as its reading takes a severity, changes it and drops it
      // (which marks nothing on the gauge, #131)
      ["week", "live", [session(95, "critical"), weekly(80, "warning"), fable(6)]],               // the week alone; live again
      ["both", "live", [session(95, "critical"), weekly(96, "critical"), fable(85, "warning")]],  // the week and the scoped limit
      ["all", "live", [session(40), weekly(25), fable(96, "critical")]],                          // all three at once
      ["scoped", "live", [session(40), weekly(25), fable(50)]],                                   // the scoped limit alone
      ["s6", "live", [session(40), weekly(20), opus(40)]],
      ["s7", "live", [NO_SESSION, weekly(20), opus(40)]],
      ["over", "live", [session(104, "critical"), weekly(20), opus(40)]],          // the needle back, past the scale's end
      ["further", "live", [session(110, "critical"), weekly(20), opus(40)]],       // still past it: the same turn
      ["back", "live", [session(40), weekly(20), opus(40)]],
      ["hair", "live", [session(40.01), weekly(20), opus(40)]],                    // the same tenth of a degree
      ["two", "live", [session(40), weekly(20)]],                                  // the scoped limit gone: two gauges
    ];
    const N = { steps: {}, fresh: {}, pseudo: {}, pseudoFresh: {} };
    const pg = load();
    const hh = header(pg);
    lookAs(pg, "overseer", "pip");
    for (const [name, code, limits] of STEPS) {
      N.steps[name] = drawn(pg, hh, code, limits);
      N.fresh[name] = fresh(code, limits);
    }
    // the row's gauges lost while its data-sig stays (written over by something else): not one gauge a slot, so it is written again
    hh.part(".nm-gap").innerHTML = "";
    N.steps.lost = drawn(pg, hh, "live", STEPS[STEPS.length - 1][2]);
    N.fresh.lost = fresh("live", STEPS[STEPS.length - 1][2]);
    // s8: the look leaves (the row goes) and comes back (a new row, written once, every needle at its reading)
    lookAs(pg, "nostromo", "amber");
    pg.api.renderChrome();
    const left = { made: hh.made.length, gap: hh.part(".nm-gap") };
    lookAs(pg, "overseer", "pip");
    N.steps.s8 = Object.assign(drawn(pg, hh, "live", [session(60), weekly(25), fable(6)]), { left: [left.made, left.gap] });
    N.fresh.s8 = fresh("live", [session(60), weekly(25), fable(6)]);
    // the first steps on the pseudo-locale's page: its captions are long and carry no fainter letter
    const ps = pageIn("pseudo", "en-US", PSEUDO);
    const ph = header(ps);
    lookAs(ps, "overseer", "pip");
    for (const [name, code, limits] of STEPS.slice(0, 4)) {
      N.pseudo[name] = drawn(ps, ph, code, limits);
      N.pseudoFresh[name] = fresh(code, limits, true);
    }
    N.turns = Object.fromEntries([-5, 0, 25, 49.99, 50, 50.01, 75, 100, 104].map((p) => [String(p), page.api.overseerTurn(p)]));
    N.drawing = { reading: page.api.overseerGauge(40), none: page.api.overseerGauge(null) };
    R.needle = N;
  }
  // #127: the needles rise with the entrance that opens the dashboard (T5). playEnterIfDue on a fresh page and header whose
  // theme files are in (a fake link and script state), with a theme fx that counts its entrances, the motion layer's boot
  // (USAGE_MONITOR_FX.boot.active: an opening is up, so the entrance is parked), a document that keeps its listeners
  // (watchOverseerRise, as init calls it) and a clock that keeps its timers: which gauges wear fx-rise after each step.
  {
    const ROW = [NO_SESSION, weekly(20), fable(6)];                                // a gauge with no reading, two with one
    const FULL = [session(40), weekly(20), fable(6)];
    const world = (theme) => {
      const pg = load();
      const hh = header(pg);
      const P = pg.api;
      const listeners = {};
      pg.box.document.addEventListener = (type, fn) => { (listeners[type] = listeners[type] || []).push(fn); };
      const timers = [];
      pg.box.setTimeout = (fn, ms) => { timers.push({ fn, ms, on: true }); return timers.length; };
      pg.box.clearTimeout = (id) => { if (timers[id - 1]) { timers[id - 1].on = false; } };
      const entered = [];
      const link = element("theme-css");
      pg.elements["theme-css"] = link;
      pg.box.USAGE_MONITOR_FX = { boot: { active: false } };
      pg.box.USAGE_MONITOR_THEME_FX = {};
      const as = (id) => {
        lookAs(pg, id, id === "overseer" ? "pip" : "amber");
        link.sheet = { href: "http://127.0.0.1:9120/static/themes/" + id + ".css" };
        P.S.lastTheme = { id };
        P.S.loadedScripts[id] = "ready";
        pg.box.USAGE_MONITOR_THEME_FX[id] = { enter: (_main, key) => entered.push(id + ":" + key) };
      };
      as(theme || "overseer");
      P.watchOverseerRise();
      const main = element("main");
      const w = {
        P, hh, pg, as, listeners,
        draw: (code, limits) => show(pg, hh, code || "live", limits || ROW),
        enter: (key) => P.playEnterIfDue(main, key || "overview"),
        page: (key) => { P.wantEnter(); P.playEnterIfDue(main, key); },
        bootDone: () => (listeners["mon:boot-done"] || []).forEach((fn) => fn()),
        tick: () => { const due = timers.filter((t) => t.on); due.forEach((t) => { t.on = false; t.fn(); }); return due.map((t) => t.ms); },
        rising: () => { const gap = hh.part(".nm-gap"); return gap ? gap.gauges().map((g) => g.classList.contains("fx-rise")) : null; },
        gauges: () => { const gap = hh.part(".nm-gap"); return gap ? gap.gauges().map((g) => [g.read().turn, g.styleWrites]) : null; },
        active: (on) => { pg.box.USAGE_MONITOR_FX.boot.active = on; },
        reduce: (on) => pg.box.document.documentElement.setAttribute("data-reduce-motion", on ? "1" : "0"),
        snap: () => ({ entered: entered.slice(), rising: w.rising(), timers: timers.filter((t) => t.on).map((t) => t.ms), due: P.S.ovRise.due,
          opened: P.S.entered }),
      };
      return w;
    };
    const U = {};
    {
      const w = world();
      U.listeners = Object.fromEntries(Object.entries(w.listeners).map(([type, fns]) => [type, fns.length]));
      w.draw();
      w.enter();                                       // the first entrance: the two gauges with a needle rise, for 440 ms
      const at = w.snap();
      const fired = w.tick();
      U.first = { at, fired, after: w.rising() };
      w.page("limits");                                // a page switch: its entrance plays, nothing rises
      U.pageSwitch = w.snap();
      w.bootDone();                                    // an opening's end with no rise waiting (a release with no overlay)
      U.strayDone = w.snap();
    }
    for (const how of ["setting", "system"]) {
      const w = world();
      if (how === "setting") { w.reduce(true); } else { w.pg.box.matchMedia = () => ({ matches: true }); }
      w.draw();
      w.enter();                                       // reduced motion: no entrance and no rise, but the opening is counted
      const at = w.snap();
      if (how === "setting") { w.reduce(false); } else { w.pg.box.matchMedia = () => ({ matches: false }); }
      w.page("limits");                                // so the next entrance, with motion, is a page switch: no rise
      U["reduced_" + how] = { at, next: w.snap() };
    }
    {
      const w = world();
      w.active(true);                                  // the opening is up: the entrance is parked, the rise waits
      w.draw();
      w.enter();
      const parked = w.snap();
      w.active(false);
      w.bootDone();                                    // the hand-over: the parked entrance plays, the needles rise
      U.parked = { parked, handover: w.snap() };
    }
    {
      const w = world();
      w.active(true);
      w.draw();
      w.enter();
      w.reduce(true);                                  // reduced motion switched on during the opening, which ends it
      w.active(false);
      w.bootDone();
      U.parkedReduced = w.snap();
    }
    {
      const w = world();
      w.active(true);
      w.draw();
      w.enter();
      w.as("nostromo");                                // another theme during the opening, which ends it (the header not drawn again yet)
      w.active(false);
      w.bootDone();
      const left = w.snap();
      w.draw();                                        // the header in Nostromo: the gauges go
      const gone = w.snap();
      w.as("overseer");                                // and back: nothing rises later
      w.draw();
      U.parkedLeft = { left, gone, back: w.snap() };
    }
    for (const due of [false, true]) {
      const w = world("nostromo");
      w.draw();
      w.enter();                                       // the page opened in Nostromo
      w.as("overseer");
      w.draw();
      w.active(due);                                   // Overseer's opening due (it plays: parked) or seen
      w.page("overview");
      const at = w.snap();
      w.active(false);
      w.bootDone();
      U[due ? "switchDue" : "switchSeen"] = { at, handover: w.snap() };
    }
    {
      const w = world();
      w.draw("stale");                                 // readings that are not live rise too, in grey, to the last reading
      w.enter();
      U.stale = w.snap();
    }
    {
      const w = world();
      w.draw("live", []);                              // no reading when the entrance starts: no needle, no rise
      w.enter();
      const at = w.snap();
      w.draw("live", FULL);                            // the first reading after it: drawn at its reading
      U.noReading = { at, then: w.snap() };
    }
    {
      const w = world();
      w.draw("live", FULL);
      w.enter();
      const at = { rising: w.rising(), gauges: w.gauges() };
      w.draw("live", [session(60), weekly(20), fable(6)]);   // a new reading while the needles rise: the turn waits
      const during = { rising: w.rising(), gauges: w.gauges() };
      const fired = w.tick();                          // the rise's end turns it (a 240 ms sweep in the page)
      U.heldTurn = { at, during, fired, after: { rising: w.rising(), gauges: w.gauges() } };
    }
    {
      const w = world();
      w.draw("live", FULL);
      w.enter();
      w.draw("live", [session(40), weekly(20), opus(40)]);   // a new caption while they rise: the row is written again
      const during = w.snap();
      U.rewriteDuringRise = { during, fired: w.tick(), after: w.rising() };
    }
    {
      const w = world();
      w.pg.box.document.visibilityState = "hidden";    // a window hidden when the page opens: no entrance yet
      w.draw();
      w.enter();
      const hidden = w.snap();
      w.pg.box.document.visibilityState = "visible";
      w.enter();                                       // shown: its entrance is still the one that opens the dashboard
      U.hidden = { hidden, shown: w.snap() };
    }
    {
      const w = world();
      w.pg.box.USAGE_MONITOR_THEME_FX.overseer = { start() {} };   // the theme's script without the engine: no entrance
      w.draw();
      w.enter();
      U.noEngine = w.snap();
    }
    R.rise = U;
  }
  // #148: a needle that ends a move has its gauge drawn again, whole. watchOverseerNeedles (as init calls it) on a fresh page and
  // header whose document keeps its listeners, the row drawn with three needles; then each kind of event the page sends when a
  // move ends or is cancelled, on one needle at a time, and the same events on targets that are not a needle: which gauges wear
  // fx-redraw after each. (A page with no watchOverseerNeedles says so, and only the test that reads this fails.)
  if (typeof page.api.watchOverseerNeedles !== "function") {
    R.redraw = { missing: "watchOverseerNeedles" };
  } else {
    const pg = load();
    const hh = header(pg);
    const listeners = {};
    pg.box.document.addEventListener = (type, fn) => { (listeners[type] = listeners[type] || []).push(fn); };
    lookAs(pg, "overseer", "pip");
    pg.api.watchOverseerNeedles();
    show(pg, hh, "live", [session(40), weekly(20), fable(6)]);
    const g = hh.part(".nm-gap").gauges();
    const D = { listeners: Object.fromEntries(Object.entries(listeners).map(([type, fns]) => [type, fns.length])), steps: [] };
    const step = (name, type, target) => {
      (listeners[type] || []).forEach((fn) => fn({ type, target }));
      D.steps.push([name, hh.part(".nm-gap").gauges().map((x) => x.classList.contains("fx-redraw"))]);
    };
    step("turnEnd", "transitionend", g[0].needleEl);          // the session's turn ends
    step("riseEnd", "animationend", g[1].needleEl);           // the week's rise ends
    step("turnEndAgain", "transitionend", g[0].needleEl);     // the session's next turn ends: the mark goes, and draws it again
    step("riseCancel", "animationcancel", g[2].needleEl);     // the scoped limit's rise, its mark taken off first
    step("turnCancel", "transitioncancel", g[1].needleEl);    // the week's turn replaced by a newer reading's
    step("gauge", "transitionend", g[0]);                     // the gauge's own: not a needle
    step("noClass", "animationend", {});                      // a target with no classes (text, the document)
    step("none", "transitionend", null);
    D.needles = g.map((x) => !!x.needleEl);
    R.redraw = D;
  }
  out.overseerHooks = R;
}

// ── a choice made from the keyboard keeps its place (#82): the sidebar's colour switch, Settings' colours, theme cards and
// modes are drawn again when a choice changes them (.on or .solid, aria-pressed), on the page's real shell on the small DOM
// (tests/mini_dom.js), which loses an element's focus with the element, as a browser does. The button that has the focus is
// chosen, the page's state then says so, and the buttons are drawn again: what has the focus after, as [its tag, the attribute
// that names its choice, aria-pressed, its class], or ["body"] where it fell to the page. A key that was not the one chosen
// keeps it too, and a focus outside the switch (Refresh) stays where it is.
{
  const shell = fs.readFileSync(path.join(webui, "index.html"), "utf8");
  const page = () => {
    const doc = DOM.createDocument(shell);
    const P = load(null, { document: doc });
    const main = doc.querySelector("#main");
    main.innerHTML = '<div class="nm-themes" id="set-themes"></div><div id="set-mode" class="nm-actions" hidden></div>' +
      '<div class="nm-variants" id="set-accents"></div><span class="nm-meta-t" id="set-theme-meta"></span>';
    return { doc, S: P.api.S, api: P.api, main };
  };
  const themeOf = (meta, variant) => ({ id: meta.id, name: meta.id, variant, variant_name: variant });
  const focused = (doc, attr) => {
    const el = doc.activeElement;
    return el === doc.body ? ["body"] : [el.localName, el.getAttribute(attr), el.getAttribute("aria-pressed"), el.getAttribute("class")];
  };
  // a choice from `from` to `to`, the focus first on `on` (a selector), the sidebar's switch or Settings' drawn again
  const choose = (where, meta, from, to, on, attr, settings) => {
    const pg = page();
    pg.S.themes = Array.isArray(meta) ? meta : [meta];
    pg.S.settings = settings ? settings[0] : {};
    pg.S.data = { theme: from };
    const draw = () => (where === "sidebar" ? pg.api.renderVariants() : pg.api.syncThemePicker(pg.main));
    draw();
    pg.doc.querySelector(on).focus();
    const before = focused(pg.doc, attr);
    pg.S.settings = settings ? settings[1] : {};
    pg.S.data = { theme: to };
    draw();
    return { before, after: focused(pg.doc, attr) };
  };
  const R = { sidebar: {}, settings: {} };
  for (const [name, meta, from, to] of [["overseer", overseerMeta, "pip", "tesla"], ["nostromo", nostromoMeta, "amber", "blue"],
    ["night_city", nightCityMeta, "blackwall", "mox"], ["gates", gatesMeta, "blue-dark", "green-dark"],
    ["starbase", starbaseMeta, "federation", "dominion"]]) {
    const accent = to.replace(/-(dark|light)$/, "");
    R.sidebar[name] = choose("sidebar", meta, themeOf(meta, from), themeOf(meta, to), '#variants button[data-accent="' + accent + '"]', "data-accent");
    R.settings[name] = choose("settings", meta, themeOf(meta, from), themeOf(meta, to), '#set-accents button[data-accent="' + accent + '"]', "data-accent");
  }
  // Overseer's BOY has the focus while the colour changes from PIP to TESLA (from the widget's menu, say): BOY keeps it
  R.otherKey = choose("sidebar", overseerMeta, themeOf(overseerMeta, "pip"), themeOf(overseerMeta, "tesla"), '#variants button[data-accent="boy"]', "data-accent");
  R.refresh = choose("sidebar", overseerMeta, themeOf(overseerMeta, "pip"), themeOf(overseerMeta, "tesla"), "#refresh", "id");
  R.card = choose("settings", [overseerMeta, nostromoMeta], themeOf(overseerMeta, "pip"), themeOf(nostromoMeta, "amber"),
    '#set-themes button[data-theme-id="nostromo"]', "data-theme-id");
  R.mode = choose("settings", gatesMeta, themeOf(gatesMeta, "blue-dark"), themeOf(gatesMeta, "blue-light"), '#set-mode button[data-mode="light"]',
    "data-mode", [{ theme_mode: "dark" }, { theme_mode: "light" }]);
  out.keyboardChoice = R;
}

// The charts redrawn when a web font of the look arrives (#108): a chart sizes its label columns by its words as measured when
// it was drawn, so one drawn before the font came is built again and replaced where it comes out otherwise; a chart drawn
// already is left alone by any other pass.
{
  const L = load();
  const P = L.api;
  L.box.console = { error() {} };                      // the chart that fails on purpose
  const host = (id) => {
    const h = { clientWidth: 300, writes: 0, shown: "", getAttribute: (k) => (k === "data-chart" ? id : null) };
    Object.defineProperty(h, "innerHTML", { get: () => h.shown, set: (v) => { h.shown = v; h.writes += 1; } });
    return h;
  };
  const words = host("words");
  const plain = host("plain");
  const broken = host("broken");
  const main = { querySelectorAll: () => [words, plain, broken] };
  let throws = false;
  P.S.charts = {
    words: { digest: "a", build: (w) => L.charts.hbars([{ label: "lundi", value: 2, text: "2" }, { label: "mercredi après-midi", value: 1, text: "1" }], { width: w, fitLabels: true }) },
    plain: { digest: "b", build: () => "plain" },
    broken: { digest: "c", build: () => { if (throws) { throw new Error("no"); } return "fine"; } },
  };
  const bars = () => Math.max(...Array.from(words.shown.matchAll(/<rect[^>]* x="([\d.]+)"/g), (m) => Number(m[1])));      // where the bars start: after the labels
  const read = () => [[bars(), words.writes], [plain.shown, plain.writes], [broken.shown, broken.writes]];
  pxPerChar = 6;
  P.hydrateCharts(main);
  const first = read();
  pxPerChar = 7;
  P.hydrateCharts(main);
  const again = read();
  P.hydrateCharts(main, true);
  const fonts = read();
  P.hydrateCharts(main, true);
  const twice = read();
  throws = true;
  P.hydrateCharts(main, true);
  const failed = read()[2][0].includes("nm-error");
  throws = false;
  P.hydrateCharts(main, true);
  const back = read();
  pxPerChar = 6;
  out.fontsCame = { first, again, fonts, twice, failed, back };
}

// ── The first answer after a lost link (#134): a failed poll draws the header alone, as the lost link, and the first answer
// after it draws the header and the page again, a 304 (the state has not changed) as a 200 does; any other 304 draws nothing.
// The real page on the small DOM (tests/mini_dom.js, index.html's shell), polled through app.js's poll() by a small server
// that answers as ui/server.py does (the state with an ETag, 304 to an unchanged one; a lost link rejects), in every look and
// in three of the monitor's statuses: live and paused (the usage guard holds on the session, so its card is held and Overseer's
// plate is critical) and stale (old numbers: no held card, no plate). The steps: the state; a failed poll; the minute's redraw
// while the link is lost (tick's renderPage, which raises no held card then); the link back, answered 304; another 304, the
// header's link word written over first, so a header drawn again would show; the link lost again, the minute's redraw, and
// the link back with a new state, answered 200. Each reading: #uplink-text's words, #uplink's data-status and class,
// #uplink-dot's class, #screen's is-stale and data-plate, Overseer's gauges' marks (each one's attributes but class and style;
// no gauge in another look), whether #refresh is disabled, the health box's link row [its class, its words], the held cards
// (data-held) and how many times the page was drawn (mon:page-rendered, which renderPage sends).
async function linkBack() {
  const shell = fs.readFileSync(path.join(webui, "index.html"), "utf8");
  const LOOKS = [["nostromo", "amber"], ["night_city", "blackwall"], ["gates", "blue-dark"]].concat(
    ["federation", "empire", "republic", "dominion"].map((variant) => ["starbase", variant]), [["overseer", "pip"]]);
  const at = (ms) => new Date(Date.now() + ms).toISOString();
  const limit = (kind, percent, extra) => Object.assign({ kind, label: kind.toUpperCase(), percent, severity: "normal",
    resets_at: at(3 * 3600000), window_seconds: kind === "session" ? 18000 : 604800 }, extra || {});
  // every limit normal; the guard holds on the session (13 %) at its cap of 10, as #128's checks have it
  const stateOf = (theme, variant, status) => ({
    state: { status, updated_at: at(-12000), usage: { fetched_at: at(-12000), limits: [limit("session", 13), limit("weekly_all", 20),
      limit("weekly_scoped", 6, { scope_model: "Fable", allowance_pct: 50, used_pct_of_weekly: 3 })], breakdown: [], spend: null },
      guard: { state: "holding", over: [{ name: "session", label: "session", percent: 13, cap: 10, resets_at: null }], resume_at: null,
        policy: { enabled: true, session_cap: 10 } },
      ingest: { running: false, files_done: 1, files_total: 1 }, unpriced_models: [], windows: {}, burn: null },
    settings: {}, model_names: {},
    theme: { id: theme, name: theme, variant, variant_name: variant, mode: "dark", css_vars: {}, assets: { css: true, js: false } },
  });
  const result = {};
  for (const [theme, variant] of LOOKS) {
    const look = theme === "starbase" ? variant : theme;
    result[look] = {};
    for (const status of ["live", "paused", "stale"]) {
      const doc = DOM.createDocument(shell);
      const L = load(null, { document: doc, CustomEvent: DOM.CustomEvent });
      const P = L.api;
      const server = { lost: false, serial: 1, body: stateOf(theme, variant, status) };
      L.box.clearTimeout = () => {};                                         // poll() reschedules itself
      L.box.fetch = (url, init) => {
        if (String(url) !== "/api/state") { return new Promise(() => {}); }   // the reports and the themes: never answered here
        if (server.lost) { return Promise.reject(new TypeError("Failed to fetch")); }
        const etag = '"' + server.serial + '"';
        const headers = { get: (name) => (name.toLowerCase() === "etag" ? etag : null) };
        return Promise.resolve(init && init.headers && init.headers["If-None-Match"] === etag
          ? { ok: false, status: 304, headers, text: () => Promise.resolve("") }
          : { ok: true, status: 200, headers, text: () => Promise.resolve(JSON.stringify(server.body)) });
      };
      let renders = 0;
      doc.getElementById("main").addEventListener("mon:page-rendered", () => { renders += 1; });
      const read = () => {
        const up = doc.getElementById("uplink");
        const screen = doc.getElementById("screen");
        const row = doc.querySelector("#health .nm-kv b");
        return {
          word: doc.getElementById("uplink-text").textContent, status: up.getAttribute("data-status"), uplink: up.className,
          dot: doc.getElementById("uplink-dot").className, stale: screen.classList.contains("is-stale"), plate: screen.getAttribute("data-plate"),
          gauges: Array.from(doc.querySelectorAll(".nm-gap .nm-gauge"),
            (el) => Array.from(el.attributes, (a) => a.name).filter((name) => name !== "class" && name !== "style").sort()),
          refresh: doc.getElementById("refresh").disabled, health: row ? [row.className, row.textContent] : null,
          held: Array.from(doc.querySelectorAll("#main [data-held]"), (el) => el.getAttribute("data-card")), renders,
        };
      };
      const polled = async (lost) => { server.lost = lost; P.poll(); await settle(); return read(); };
      const minute = () => { P.renderPage(); return read(); };
      const seen = {};
      seen.first = await polled(false);
      seen.lost = await polled(true);
      seen.minute = minute();
      seen.back = await polled(false);
      doc.getElementById("uplink-text").textContent = "untouched";
      seen.again = await polled(false);
      seen.lostAgain = await polled(true);
      seen.minuteAgain = minute();
      server.serial += 1;                                                    // a new state: the link back is answered 200
      seen.back200 = await polled(false);
      result[look][status] = seen;
    }
  }
  out.linkBack = result;
}

// ── the Overview's sub-tabs (#126): which tabs show, the row's markup and keys, the choice kept, each window's numbers ──
{
  const L = load();
  const P = L.api;
  const Q = P.S;
  const T = Date.now();
  const HOUR = 3600 * 1000;
  const iso = (ms) => new Date(ms).toISOString();
  const lim = (kind, label, percent, scope, extra) => Object.assign({ kind, label, percent, severity: "normal",
    window_seconds: kind === "session" ? 18000 : 604800, resets_at: iso(T + (kind === "session" ? 3 : 50) * HOUR), scope_model: scope || null,
    allowance_pct: scope ? 50 : null, used_pct_of_weekly: scope ? 0 : null }, extra || {});
  // TokenTotals as the state sends them: input 1,000, cache reads 9,000 (a 90 % hit), output 4,000 with 1,000 thinking
  const totals = (cost, requests) => ({ requests, input: 1000, output: 4000, cache_read: 9000, cache_write: 0, thinking: 1000,
    cost_usd: cost, nocache_cost_usd: cost * 1.5, total_tokens: 14000 });
  const windows = () => ({
    all: { totals: totals(900, 9000) },
    session: { start: iso(T - 2 * HOUR), end: iso(T + 3 * HOUR), totals: totals(12, 60),
      by_model: { "Opus 5.5": totals(9, 40), "Sonnet 5.5": totals(3, 20) } },
    week: { start: iso(T - 118 * HOUR), end: iso(T + 50 * HOUR), totals: totals(200, 900),
      by_model: { "Opus 5.5": totals(150, 600), "Fable 5.1": totals(30, 200), "Fable 5": totals(10, 50), "claude-fable-6": totals(5, 10),
        "Fabled 1": totals(5, 40) } },
  });
  const FULL = () => [lim("session", "SESSION", 27), lim("weekly_all", "WEEKLY", 21), lim("weekly_scoped", "FABLE WEEKLY", 4, "Fable")];
  const state = (limits, extra) => Object.assign({ status: "live", plan: { name: "Max 5x", monthly_price_usd: 100 }, windows: windows(),
    ingest: null, unpriced_models: [], usage: limits === null ? null : { limits, breakdown: [], spend: null } }, extra || {});
  const put = (s) => { Q.data = s ? { state: s, model_names: {} } : null; Q.stats = {}; Q.settings = {}; Q.noActivity = false; Q.ui.overviewScope = "all"; };
  const tabsOf = () => P.overviewTabs().map((t) => [t.scope, t.word.text, t.window.text]);
  const sub = {};
  // which tabs show
  sub.tabs = {};
  put(null); sub.tabs.noState = tabsOf(); sub.headNoState = P.pageHead("overview");
  put(state(null)); sub.tabs.noUsage = tabsOf();
  put(state([])); sub.tabs.noLimits = tabsOf();
  put(state(FULL())); sub.tabs.full = tabsOf();
  put(state(FULL())); Q.noActivity = true; sub.tabs.limitsOnly = tabsOf(); Q.noActivity = false;
  put(state(FULL().slice(0, 2))); sub.tabs.noScoped = tabsOf();
  put(state(FULL().slice(0, 1))); sub.tabs.sessionOnly = tabsOf();
  put(state(FULL().slice(2))); sub.tabs.scopedOnly = tabsOf();
  put(state(FULL().slice(0, 2).concat([lim("weekly_scoped", "CLAUDE CODE WEEKLY", 9, null, { scope_surface: "claude_code" })]))); sub.tabs.surface = tabsOf();
  put(state(FULL().slice(0, 2).concat([lim("weekly_scoped", "", 9)]))); sub.tabs.unnamed = tabsOf();
  // a legacy reply's seven_day_cowork first, as data/usage_api.py makes it (a surface's scope; #126's review), then Fable
  put(state(FULL().slice(0, 2).concat([lim("weekly_scoped", "COWORK WEEKLY", 9, null, { scope_surface: "Cowork" }), lim("weekly_scoped", "FABLE WEEKLY", 4, "Fable")]))); sub.tabs.legacyFirst = tabsOf();
  put(state(FULL().concat([lim("weekly_scoped", "OPUS WEEKLY", 30, "Opus")]))); sub.tabs.twoScoped = tabsOf();
  put(state(FULL().slice(0, 2).concat([lim("weekly_scoped", "SCOPED", 0, "-", { placeholder: true })]))); sub.tabs.placeholder = tabsOf();
  // the row's markup, ALL chosen and 5H chosen; the grid as the tab panel
  put(state(FULL()));
  sub.head = P.pageHead("overview");
  sub.gridAll = P.buildModel("overview").grid;
  Q.ui.overviewScope = "session";
  sub.headSession = P.pageHead("overview");
  sub.gridSession = P.buildModel("overview").grid;
  put(state(FULL().slice(0, 2)));
  sub.gridNoScoped = P.buildModel("overview").grid;
  put(state(null));
  sub.gridNoUsage = P.buildModel("overview").grid;
  // a chosen tab whose limit goes: the page counts ALL, and the choice is kept
  put(state(FULL()));
  Q.ui.overviewScope = "scoped";
  sub.scopeWithScoped = P.overviewScope();
  Q.data.state.usage.limits = FULL().slice(0, 2);
  sub.scopeWithoutScoped = P.overviewScope();
  sub.keptChoice = Q.ui.overviewScope;
  sub.headWithoutScoped = P.pageHead("overview");
  // the keys: Left and Right round the ends, Home and End; Up and Down, and a key with a modifier, are the page's
  put(state(FULL()));
  const sent = [];
  L.box.fetch = (url, opts) => { sent.push({ url: String(url), body: JSON.parse(opts.body) }); return new Promise(() => {}); };
  const focused = [];
  const tabEls = P.OVERVIEW_SCOPES.map((scope) => {
    const el = element("ov-tab-" + scope);
    el.setAttribute("data-scope", scope);
    el.setAttribute("role", "tab");
    el.focus = (opts) => focused.push([scope, !!(opts && opts.preventScroll)]);
    L.elements["ov-tab-" + scope] = el;
    return el;
  });
  const row = { querySelectorAll: () => tabEls };
  tabEls.forEach((el) => { el.parentNode = row; el.closest = (sel) => (sel === '.nm-subtabs [role="tab"]' ? el : null); });
  const press = (from, key, mods) => {
    Q.ui.overviewScope = from;
    let prevented = false;
    const handled = P.subTabKey(Object.assign({ key, target: tabEls[P.OVERVIEW_SCOPES.indexOf(from)], preventDefault: () => { prevented = true; } }, mods || {}));
    return { handled, prevented, chosen: Q.ui.overviewScope, focus: focused.splice(0), saved: sent.splice(0).map((m) => m.body) };
  };
  sub.keys = {
    rightFromAll: press("all", "ArrowRight"), leftFromAll: press("all", "ArrowLeft"), rightFromLast: press("scoped", "ArrowRight"),
    home: press("weekly", "Home"), end: press("session", "End"), down: press("all", "ArrowDown"), up: press("weekly", "ArrowUp"),
    ctrlRight: press("all", "ArrowRight", { ctrlKey: true }), shiftRight: press("all", "ArrowRight", { shiftKey: true }),
    altLeft: press("weekly", "ArrowLeft", { altKey: true }), enter: press("all", "Enter"), tab: press("all", "Tab"),
    notATab: (() => { Q.ui.overviewScope = "all"; return P.subTabKey({ key: "ArrowRight", target: { closest: () => null }, preventDefault() {} }); })(),
  };
  // a click (chooseScope): the tab takes the focus first, the choice is saved once, choosing it again saves nothing, and a
  // scope that is not one of the four is refused
  Q.ui.overviewScope = "all";
  P.chooseScope("weekly", true);
  sub.click = { chosen: Q.ui.overviewScope, focus: focused.splice(0), saved: sent.splice(0).map((m) => [m.url.replace(/\?.*$/, ""), m.body]) };
  P.chooseScope("weekly", true);
  sub.clickAgain = { chosen: Q.ui.overviewScope, focus: focused.splice(0), saved: sent.splice(0).length };
  P.chooseScope("fable", true);
  sub.clickBogus = { chosen: Q.ui.overviewScope, focus: focused.splice(0), saved: sent.splice(0).length };
  // the choice from the page's prefs: a known value taken, another dropped
  P.loadPrefs({ overviewScope: "session" });
  sub.loadedSession = Q.ui.overviewScope;
  P.loadPrefs({ overviewScope: "FABLE" });
  sub.loadedBogus = Q.ui.overviewScope;
  // each window's numbers: the cost report of a cycle that began 3 days ago, with its rows by model
  const report = P.skelCost();
  report.skeleton = false;
  report.windows.cycle.cost_usd = 600;
  report.value.cycle_start = iso(T - 72 * HOUR);
  report.breakdowns.by_model = [{ model: "claude-opus-5-5", name: "Opus 5.5", cost_usd: 500, share: 500 / 600 },
    { model: "claude-fable-5-1", name: "Fable 5.1", cost_usd: 24, share: 0.04 }, { model: "claude-fable-6", name: "claude-fable-6", cost_usd: 6, share: 0.01 },
    { model: "claude-sonnet-5-5", name: "Sonnet 5.5", cost_usd: 70, share: 70 / 600 }];
  const day = (offset) => new Date(T - offset * 24 * HOUR).toISOString().slice(0, 10);
  report.week_days = [{ date: day(4), start: iso(T - 118 * HOUR), requests: 100, cost_usd: 20 }, { date: day(3), start: null, requests: 200, cost_usd: 40 },
    { date: day(2), start: null, requests: 200, cost_usd: 50 }, { date: day(1), start: null, requests: 200, cost_usd: 50 }, { date: day(0), start: null, requests: 200, cost_usd: 40 }];
  const withReport = (limits) => {
    put(state(limits));
    const e = P.statEntry("cost", { window: "cycle" });
    e.data = JSON.parse(JSON.stringify(report)); e.digest = "d"; e.at = T;
  };
  const numbers = (scope) => {
    const x = P.scopeNumbers(scope, P.costNumbers());
    return { start: x.start, own: x.own, open: x.open, none: x.none ? x.none.html : "", cost: x.cost, requests: x.requests, hit: x.hit,
      thinking: x.thinking, saved: x.saved, models: x.models.map((m) => [m.name, m.other ? "other" : m.id, Math.round(m.share * 10) / 10]),
      share: x.share === null ? null : Math.round(x.share * 10) / 10, from: x.from, cycle: x.cycle, weekCost: x.weekCost, name: x.name };
  };
  withReport(FULL());
  sub.numbers = { session: numbers("session"), weekly: numbers("weekly"), scoped: numbers("scoped") };
  sub.cycleStart = Date.parse(report.value.cycle_start);
  // the cycle began before the 5-hour window: no clip, the window's own share
  report.value.cycle_start = iso(T - 1 * HOUR);
  withReport(FULL());
  sub.numbersLateCycle = { session: numbers("session"), weekly: numbers("weekly"), scoped: numbers("scoped") };
  sub.lateCycleStart = Date.parse(report.value.cycle_start);
  report.value.cycle_start = iso(T - 72 * HOUR);
  // the cycle's cost not in yet (no report; a billing day set, so no month stands in): no share, and the card holds its slot
  put(state(FULL()));
  Q.settings = { billing_day: 15 };
  sub.numbersNoCycle = numbers("session");
  // no 5-hour block open (an old reading whose reset passed, nothing in the last 5 hours), and no Fable request this week
  withReport(FULL());
  Q.data.state.windows.session = null;
  sub.numbersNoBlock = numbers("session");
  withReport(FULL());
  Q.data.state.windows.week.by_model = { "Opus 5.5": totals(150, 600) };
  sub.numbersNoFable = numbers("scoped");
  // the session's reading is old: its window ended, and the monitor counts this PC's own block
  withReport(FULL());
  Q.data.state.usage.limits[0].resets_at = iso(T - 1 * HOUR);
  Q.data.state.windows.session.start = iso(T - 30 * 60 * 1000); Q.data.state.windows.session.end = iso(T + 270 * 60 * 1000);
  sub.numbersOwn = numbers("session");
  sub.ownMeta = (/<span class="nm-meta-t"[^>]*>([^<]*)<\/span>/.exec(P.scopeCostCard(P.scopeNumbers("session", P.costNumbers()), P.costNumbers(), P.statEntry("pacing"))) || [])[1];
  // the name rule (Chris's answer of 2026-12-24): the row's name or id holds the scope's name, whatever the case and the
  // separators. Every model of the price list by its name and its id, today's ids, ids with a date or a provider's prefix and
  // suffix and the older ids that put the family after the version, each against each family the price list names (in the
  // usage API's case, and in capitals and lower case); then names written together, longer scopes, underscores and runs of
  // separators (each run one space, in the row's name and in the scope's: fable_5_1, Fable  5.1, claude--fable--5,
  // Fable -_. 5 and fable__5..1), and the empty ones
  const priced = JSON.parse(fs.readFileSync(path.join(webui, "..", "data", "pricing.json"), "utf8")).models;
  const families = Array.from(new Set(priced.map((m) => m.name.split(" ")[0])));
  const ids = priced.map((m) => m.name).concat(priced.map((m) => m.id), ["claude-fable-5-2", "claude-opus-5-5", "claude-sonnet-5-5",
    "claude-haiku-5-5", "claude-opus-4-1-20250805", "us.anthropic.claude-opus-4-1-20250805-v1:0", "claude-opus-4-1@20250805",
    "claude-3-opus", "claude-3-7-sonnet", "CLAUDE-HAIKU-4-5"]);
  sub.matchFamilies = [];
  ids.forEach((key) => families.forEach((family) => [family, family.toUpperCase(), family.toLowerCase()].forEach((model) => {
    sub.matchFamilies.push([key, model, P.scopeMatch(key, model)]);
  })));
  sub.match = [["Fable 5.1", "Fable"], ["Fable5", "Fable"], ["claude-fable5", "Fable"], ["Fabled", "Fable"], ["claude-fabled-1", "Fable"],
    ["fable_5_1", "FABLE"], ["Opus 4.1", "Opus 4"], ["claude-opus-4-1-20250805", "Opus 4.1"], ["claude-opus-4-1-20250805", "opus-4.1"],
    ["us.anthropic.claude-opus-4-1-20250805-v1:0", "Opus 4.1"], ["fable_5_1", "Fable 5.1"], ["claude_opus_4_1", "Opus 4.1"],
    ["Fable  5.1", "Fable 5.1"], ["claude--fable--5", "Fable 5"], ["Fable -_. 5", "Fable 5"], ["Fable 5.1", "fable__5..1"],
    ["Opus 4.1", "Opus 4.5"], ["Opus 5.5", "Fable"], ["Mythos 5.1", "Fable"],
    ["", "Fable"], ["Fable 5.1", ""], ["Fable 5.1", " - "]].map(([key, model]) => [key, model, P.scopeMatch(key, model)]);
  sub.shares = [0.04, 2.44, 9.96, 10, 26.4, 100, null].map((v) => P.fmtShare(v));
  // the page in each scope: the cards' states and needs, the cost card's parts, the cards that keep their windows
  withReport(FULL());
  const page = (scope) => {
    Q.ui.overviewScope = scope;
    const model = P.buildModel("overview");
    const cards = {};
    const walk = (parts) => parts.forEach((p) => { if (p.grid) { walk(p.parts); } else if (p.card) { cards[p.key] = { state: p.state, needs: p.needs.map((e) => e.key), html: p.html }; } });
    walk(model.cards);
    return { grid: model.grid, cards };
  };
  sub.pages = {};
  for (const scope of P.OVERVIEW_SCOPES) { sub.pages[scope] = page(scope); }
  // the 7D chart's days and the 5H pace chart's frame (the pacing report not in: the chart's frame; failed: its words)
  sub.weekChart = P.weekChart(P.scopeNumbers("weekly", P.costNumbers()));
  sub.charts = Object.keys(Q.charts || {}).filter((k) => /cost|week|pace|daily/.test(k));
  const pe = P.statEntry("pacing");
  pe.error = { status: 502, message: "bad gateway" }; pe.data = null;
  sub.paceFailed = P.scopeChart(P.scopeNumbers("session", P.costNumbers()), pe);
  pe.error = null;
  sub.paceWaiting = P.scopeChart(P.scopeNumbers("session", P.costNumbers()), pe);
  // a French page: the scoped tab is a name (translate="no"), the others the catalog's words
  {
    const F = load(null, { MonitorI18n: { language: "fr", strings: { "overview.tabs.all": "Tout", "overview.tabs.weekly": "7J" }, fallback: EN_CATALOG.fallback } }).api;
    F.S.data = { state: state(FULL()), model_names: {} };
    sub.headFrench = F.pageHead("overview");
  }
  // ── #126's review ──
  const review = {};
  // a legacy reply's windows as data/usage_api.py makes them (test_webui.py holds these to the parser's own output): its
  // seven_day_oauth_apps and seven_day_cowork are surfaces, its seven_day_opus a model
  const legacy = (kind, label, percent, model, surface) => ({ kind, group: kind === "session" ? "session" : "weekly", label, percent,
    severity: null, is_active: false, window_seconds: kind === "session" ? 18000 : 604800, resets_at: iso(T + (kind === "session" ? 3 : 50) * HOUR),
    scope_model: model || null, scope_surface: surface || null, allowance_pct: null, used_pct_of_weekly: null });
  review.legacyLimits = [legacy("session", "SESSION", 41), legacy("weekly_all", "WEEKLY", 17.5), legacy("weekly_scoped", "OAUTH APPS WEEKLY", 2, null, "Oauth Apps"),
    legacy("weekly_scoped", "OPUS WEEKLY", 9, "Opus"), legacy("weekly_scoped", "COWORK WEEKLY", 1, null, "Cowork")];
  const copies = (list) => list.map((l) => Object.assign({}, l));
  put(state(copies(review.legacyLimits)));
  review.legacyTabs = tabsOf();
  put(state(copies(review.legacyLimits.filter((l) => !l.scope_surface))));
  review.legacyOpusTabs = tabsOf();
  // 7D's TODAY: today's part of the window, the window's own cost on the week's first day (its reset after midnight)
  // a tile of the window's own column (ALL's, hidden for its room, comes first in the card)
  const tileOf = (html, label) => (new RegExp("<small>" + label + "</small><div class=\"nm-big m\">([^<]*)</div>").exec(html.split('<div class="nm-cost-l">')[1] || "") || [])[1];
  withReport(FULL());
  const midnight = T - 10 * HOUR;
  Q.data.state.windows.today = { start: iso(midnight), end: iso(midnight + 24 * HOUR), totals: totals(24, 2) };
  Q.data.state.windows.week.start = iso(midnight + 6 * HOUR);
  Q.data.state.windows.week.totals = totals(4, 1);
  const firstDay = P.scopeNumbers("weekly", P.costNumbers());
  review.todayFirstDay = { today: firstDay.today, cost: firstDay.cost, tile: tileOf(P.scopeCostCard(firstDay, P.costNumbers(), P.statEntry("pacing")), "Today") };
  Q.data.state.windows.week.start = iso(midnight - 30 * HOUR);
  review.todayLaterDay = P.scopeNumbers("weekly", P.costNumbers()).today;
  delete Q.data.state.windows.today;
  review.todayNoTodayWindow = [P.scopeNumbers("weekly", P.costNumbers()).today, P.costNumbers().today];   // the cost report's today stands in
  // the cycle's report failed and no month stands in (a billing day is set): the share is "--" and its line the card's
  // short failed line; while it is on its way, the share holds its slot
  put(state(FULL()));
  Q.settings = { billing_day: 15 };
  const ce = P.statEntry("cost", { window: "cycle" });
  ce.data = null; ce.error = { status: 502, message: "bad gateway" };
  review.failedShare = P.scopeCostCard(P.scopeNumbers("session", P.costNumbers()), P.costNumbers(), P.statEntry("pacing"));
  ce.error = null;
  review.waitingShare = P.scopeCostCard(P.scopeNumbers("session", P.costNumbers()), P.costNumbers(), P.statEntry("pacing"));
  // Chris's answer 8b: the page in each scope while that report has failed: every tab draws ALL's three failed cards
  ce.error = { status: 500, message: "made up" };
  review.failedPages = {};
  for (const scope of P.OVERVIEW_SCOPES) { review.failedPages[scope] = page(scope); }
  // the scoped tab's "this PC's own" is the weekly limit's window's: the scoped limit's own reset does not decide it
  withReport(FULL());
  Q.data.state.usage.limits[2].resets_at = iso(T + 48 * HOUR);
  review.scopedOwnApart = P.scopeNumbers("scoped", P.costNumbers()).own;
  Q.data.state.usage.limits[1].resets_at = iso(T - HOUR);
  review.scopedOwnOldWeek = P.scopeNumbers("scoped", P.costNumbers()).own;
  // the scoped tab's mix: at most four rows, as 5H's, 7D's and ALL's
  withReport(FULL());
  Q.data.state.windows.week.by_model = { "Fable 5.1": totals(30, 200), "Fable 5": totals(20, 50), "Fable 4.9": totals(10, 10), "Fable 4.8": totals(8, 10),
    "Fable 4.7": totals(6, 10), "Opus 5.5": totals(100, 600) };
  review.scopedRows = P.scopeNumbers("scoped", P.costNumbers()).models.map((m) => (m.other ? "other" : m.name));
  // no week window (latent: the data service always sends it): 7D has no session words, the scoped tab its own
  withReport(FULL());
  Q.data.state.windows.week = null;
  review.noWeek = { weekly: P.scopeNumbers("weekly", P.costNumbers()).none, scoped: (P.scopeNumbers("scoped", P.costNumbers()).none || {}).html || "" };
  // a window with nothing to show: its model mix says why across ALL's rows, hidden (no Fable request; no block open; an open
  // session with no request yet)
  withReport(FULL());
  Q.data.state.windows.week.by_model = { "Opus 5.5": totals(150, 600) };
  review.heldNoFable = page("scoped").cards.models.html;
  withReport(FULL());
  Q.data.state.windows.session = null;
  review.heldNoBlock = page("session").cards.models.html;
  withReport(FULL());
  Q.data.state.windows.session.by_model = {};
  Q.data.state.windows.session.totals = totals(0, 0);
  review.heldEmpty = page("session").cards.models.html;
  review.allModels = page("all").cards.models.html;
  // the tiles' averages: none before a quarter of an hour (per hour) or an hour (per day) of the window
  const rate = (minutes, hours, least) => P.windowRate({ cost: 12, start: Date.now() - minutes * 60000 }, hours, least);
  review.rates = [rate(10, 1, 0.25), rate(20, 1, 0.25), rate(30, 24, 1), rate(120, 24, 1)];
  // 7D's chart: the first column's tip says from when it counts, the others are the daily chart's
  withReport(FULL());
  P.S.nextCharts = {};
  P.S.chartCard = "cost";
  P.S.chartN = 0;
  P.weekChart(P.scopeNumbers("weekly", P.costNumbers()));
  const weekSpec = P.S.nextCharts["cost:1"];
  review.weekTips = weekSpec ? Array.from(String(weekSpec.build(600, { height: 132 })).matchAll(/<g class="mon-col mon-item"[^>]*aria-label="([^"]*)"/g), (m) => m[1]) : null;
  // the pace line's hour labels, thinned in a narrow half of a card in English too, a space apart (charts.js' THIN_GAP)
  const hours = Array.from({ length: 6 }, (_, i) => ({ t: i, label: (i + 1) + " PM" }));
  const lineOf = (thin, width) => L.charts.line({ width, height: 132, xMin: 0, xMax: 5, yMin: 0, yMax: 100, yTicks: [{ v: 0, label: "0%" }, { v: 100, label: "100%" }],
    xTicks: hours, thin, series: [{ kind: "actual", points: [[0, 0], [2, 30]] }] });
  const xLabels = (svg) => Array.from(String(svg).matchAll(/<text class="mon-t( is-mid| is-end)?" x="([\d.]+)"[^>]*>(\d PM)<\/text>/g), (m) => ({ anchor: (m[1] || "").trim(), x: +m[2], text: m[3] }));
  review.thin = { pxPerChar, wide: xLabels(lineOf(false, 200)), thinned: xLabels(lineOf(true, 200)), roomy: xLabels(lineOf(true, 700)) };
  // ── #126's recheck ──
  const recheck = {};
  // the cost card's pace line on 5H and the scoped tab, as its chart is built at its call site (scopeChart): thinned (thin)
  // at the daily chart's sizes. The pacing report not in yet draws the chart's frame through the same call.
  const drawn = [];
  const realLine = L.charts.line;
  L.charts.line = (spec) => { drawn.push({ thin: spec.thin, height: spec.height }); return realLine(spec); };
  recheck.paceSpecs = {};
  for (const scope of ["session", "scoped"]) {
    withReport(FULL());
    P.S.nextCharts = {};
    P.S.chartCard = "cost";
    P.S.chartN = 0;
    P.scopeChart(P.scopeNumbers(scope, P.costNumbers()), P.statEntry("pacing"));
    const spec = P.S.nextCharts["cost:1"];
    drawn.length = 0;
    if (spec) { spec.build(200, { height: 132 }); }
    recheck.paceSpecs[scope] = { sizes: spec ? spec.sizes : null, drawn: drawn.slice() };
  }
  L.charts.line = realLine;
  // the NOW mark's label beside its line: after it, or before it within 40 px of the plot's right edge (where English's NOW
  // has turned since #99) and wherever it would run past the plot (French MAINTENANT in the cost card's half). A chart 200 px
  // wide, its plot from 44 to 186 px; a mark 60 px from the plot's edge with ten capitals (60 px at this measure) and with
  // English's NOW (18 px), and NOW 30 px from the edge
  const markAt = (label, fromEdge) => {
    const svg = String(L.charts.line({ width: 200, height: 132, xMin: 0, xMax: 142, yMin: 0, yMax: 100, yTicks: [{ v: 0, label: "0%" }, { v: 100, label: "100%" }],
      marks: [{ t: 142 - fromEdge, label }], series: [{ kind: "actual", points: [[0, 0], [60, 30]] }] }));
    const plot = /<line class="mon-grid" x1="([\d.]+)" x2="([\d.]+)"/.exec(svg);
    const line = /<line class="mon-now" x1="([\d.]+)"/.exec(svg);
    const text = /<text class="mon-t is-strong( is-end)?" x="([\d.]+)"[^>]*>([^<]*)<\/text>/.exec(svg);
    return { plot: plot ? [+plot[1], +plot[2]] : null, line: line ? +line[1] : null, end: !!(text && text[1]), x: text ? +text[2] : null,
      text: text ? text[3] : null, width: label.length * pxPerChar };
  };
  recheck.nowMarks = { long: markAt("MAINTENANT", 60), now: markAt("NOW", 60), nearEdge: markAt("NOW", 30) };
  // the note's date and its full stop, in each language: the first day of each month as the cost card writes it after "Counted
  // from" (scopeCostCard, the 7D tab's card early in a cycle), and through each of the catalog's fills; French's short months
  // end in a full stop of their own (déc.), and no line may end in two
  const catalogOf = (language) => Object.fromEntries(Object.entries(JSON.parse(fs.readFileSync(path.join(webui, "i18n", language + ".json"), "utf8")))
    .filter(([key]) => !key.startsWith("_")));
  const metaOf = (locale) => (sel) => (sel === 'meta[name="monitor-locale"]'
    ? { getAttribute: (k) => (k === "content" ? JSON.stringify(locale) : null) } : null);
  const noteOf = (html) => (/<div class="nm-note"[^>]*>([^<]*)<\/div>/.exec(html.split('<div class="nm-cost-l">')[1] || "") || [])[1] || null;
  recheck.countedFrom = {};
  for (const [lang, format] of [["en", "en-US"], ["fr", "fr-FR"], ["es", "es-ES"], ["tr", "tr-TR"]]) {
    const A = lang === "en" ? load().api : load(metaOf({ setting: lang, language: lang, system: lang, format, clock: 24, offered: ["en", lang] }),
      { MonitorI18n: { language: lang, strings: catalogOf(lang), fallback: EN_CATALOG.fallback } }).api;
    A.S.data = { state: state(FULL()), model_names: {} };
    A.S.stats = {};
    A.S.settings = {};
    A.S.noActivity = false;
    const e = A.statEntry("cost", { window: "cycle" });
    e.data = JSON.parse(JSON.stringify(report)); e.digest = "d"; e.at = T;
    A.S.nextCharts = {};
    A.S.chartCard = "cost";
    A.S.chartN = 0;
    recheck.countedFrom[lang] = Array.from({ length: 12 }, (_, m) => {
      const ymd = "2026-" + String(m + 1).padStart(2, "0") + "-01";
      const date = A.dayLabel(ymd).replace(/ /g, "\u00a0");
      const x = A.scopeNumbers("weekly", A.costNumbers());
      x.from = new Date(2026, m, 1).getTime();
      return { date, card: noteOf(A.scopeCostCard(x, A.costNumbers(), A.statEntry("pacing"))), t: A.t("overview.cost.counted_from", { date }),
        line: A.tLine("overview.cost.counted_from", { date }).text, html: A.tHtml("overview.cost.counted_from", { date }),
        htmlLine: A.tHtmlLine("overview.cost.counted_from", { date }).html };
    });
  }
  // the rule itself, on a line of its own: a value's full stop where the line's follows, and nowhere else; and in a plural
  // entry's fill and the language trial's (tHtmlPlural, trialWord), whose lines can end in a value and a full stop as
  // French's and Turkish's trial line does ("{language}."): a made-up plural line, as a French page's own string (an English
  // page reads the English catalog alone) and as one of the monitor's words
  const notSaved = { one: "Not saved, {count} field: {reason}.", other: "Not saved, {count} fields: {reason}." };
  const ownPage = load(null, { MonitorI18n: { language: "fr", strings: { "settings.field.not_saved": notSaved }, fallback: EN_CATALOG.fallback } }).api;
  recheck.oneStop = {
    before: P.t("settings.field.not_saved", { reason: "it was refused." }),
    inside: P.t("settings.field.not_saved", { reason: "v2.4. it was refused" }),
    notBefore: P.t("limits.chart.label", { readings: "3 readings.", forecast: "100% at 9 PM." }),
    html: P.tHtml("settings.field.not_saved", { reason: "it was refused." }),
    plural: ownPage.tHtmlPlural("settings.field.not_saved", 2, { reason: "it was refused." }),
    trial: (P.trialWord({ text: notSaved, lang: "en" }, 2, { reason: "it was refused." }) || {}).html,
  };
  L.box.fetch = () => { throw new Error("no network in the script tests"); };
  sub.review = review;
  sub.recheck = recheck;
  out.subtabs = sub;
}

failures().then(updateSaid).then(updateFrenchLines).then(updateCase).then(guardPolling).then(guardActions).then(signInActions).then(colourSaves).then(planHint).then(staleTexts).then(updateProgress).then(stats99).then(forms100).then(refreshStale).then(linkBack).then(() => console.log(JSON.stringify(out)), (error) => { console.error(error && error.stack ? error.stack : String(error)); process.exit(1); });
