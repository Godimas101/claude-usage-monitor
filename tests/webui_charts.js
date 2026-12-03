"use strict";
/* The charts' English, drawn by charts.js (#99): the record that holds every chart builder's SVG, byte for byte, while the
 * charts' own words move into the catalog and their fixed gutters become measured.
 *
 *   node tests/webui_charts.js <webui folder>             prints every chart, by setting and case, as one JSON object
 *   node tests/webui_charts.js <webui folder> --record    writes tests/fixtures/charts_english.json (refused once it exists),
 *                                                         from the code at 12245c9 (a copy of it: git archive)
 *
 * Each setting loads charts.js on its own in node, as the page loads it (formats.js and the catalog first, when there are
 * any), and draws every case: test_webui.py's CHART_BOUNDS_JS grid (columns, line, hbars, calendar and matrix at its widths)
 * and the shapes the pages pass (Overview's daily columns and burn trace, Limits' session and weekly lines, Cost's months,
 * breakdowns and splits, Efficiency's tool, server and effort mixes, History's calendar and matrix), each at the widths a
 * card gives, plus each builder with no label (its own fallback words), the ring and the old heatmap.
 *
 *   alone      charts.js with no formats and no catalog (the script tests' charts, test_webui.py's chartsAlone)
 *   formats    English formats (formats.js with no locale), no catalog
 *   catalog    English formats and the English catalog (what /static/i18n/en.js sets)
 *   measured   as catalog, on a page that measures text, 7 px a character (tests/mini_dom.js's measure)
 *
 * Run with TZ=UTC (test_webui.py does): the calendars count local days.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const crypto = require("crypto");

const webui = process.argv[2];
const RECORD = process.argv.includes("--record");
const FIXTURE = path.join(__dirname, "fixtures", "charts_english.json");
if (!webui) {
  throw new Error("usage: node tests/webui_charts.js <webui folder> [--record]");
}
if (new Date(2026, 0, 1).getTimezoneOffset() !== 0) {
  throw new Error("run with TZ=UTC: the record's calendars count UTC days");
}
const read = (name) => fs.readFileSync(path.join(webui, name), "utf8").replace(/\r\n/g, "\n");

const EN_CATALOG = (() => {
  const data = JSON.parse(read(path.join("i18n", "en.json")));
  const fallback = {};
  Object.keys(data).filter((k) => !k.startsWith("_")).forEach((k) => { fallback[k] = data[k]; });
  return { language: "en", strings: {}, fallback };
})();

/* A page that measures each text as px a character (an svg <text>'s getComputedTextLength). */
function measuringDocument(px) {
  const element = (tag) => {
    const el = {
      localName: tag, attributes: {}, childNodes: [], parentNode: null, textContent: "",
      setAttribute(k, v) { this.attributes[k] = String(v); }, getAttribute(k) { return this.attributes[k] || null; },
      appendChild(child) { child.parentNode = this; this.childNodes.push(child); return child; },
      insertBefore(child) { child.parentNode = this; this.childNodes.unshift(child); return child; },
      getComputedTextLength() { return String(this.textContent).length * px; },
    };
    return el;
  };
  const head = element("head");
  return { head, body: element("body"), documentElement: element("html"), getElementById: () => null, querySelector: () => null,
    createElement: element, createElementNS: (_ns, tag) => element(tag) };
}

const SETTINGS = {
  alone: () => ({ document: { getElementById: () => ({}) } }),
  formats: () => ({ document: { getElementById: () => ({}), querySelector: () => null }, scripts: ["formats.js"] }),
  catalog: () => ({ document: { getElementById: () => ({}), querySelector: () => null }, scripts: ["formats.js"], MonitorI18n: EN_CATALOG }),
  measured: () => ({ document: measuringDocument(7), scripts: ["formats.js"], MonitorI18n: EN_CATALOG }),
};

function chartsIn(setting) {
  const made = SETTINGS[setting]();
  const box = { document: made.document };
  if (made.MonitorI18n) { box.MonitorI18n = made.MonitorI18n; }
  box.window = box;
  box.getComputedStyle = () => ({ getPropertyValue: () => "" });
  vm.createContext(box);
  for (const name of (made.scripts || []).concat(["charts.js"])) {
    vm.runInContext(read(name), box, { filename: name });
  }
  return box.MonitorCharts;
}

// ── the cases ────────────────────────────────────────────────────────────────────

const HOUR = 3600000;
const pad = (n) => String(n).padStart(2, "0");
const ymd = (d) => d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
const range = (n, f) => Array.from({ length: n }, (_, i) => f(i));
/* n consecutive days up to and including end, with their values and tips. */
function daysTo(end, n, tip) {
  return range(n, (i) => {
    const d = new Date(end.getFullYear(), end.getMonth(), end.getDate() - (n - 1) + i);
    return { date: ymd(d), value: (i * 37) % 50, tip: tip ? ymd(d) + ": $" + ((i * 37) % 50) + ".00 API-equivalent" : "t" };
  });
}
const GRID = range(7, (r) => range(24, (c) => (r * c) % 9));
const COL_LABELS = [0, 3, 6, 9, 12, 15, 18, 21].map((h) => ({ c: h, text: pad(h) }));
const WEEKDAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"];
const MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
const PERCENT_TICKS = [0, 25, 50, 75, 100].map((v) => ({ v, label: v + "%", limit: v === 100 }));
// Limits' session window: five hours, a tick each hour, the clock, the readings and a forecast that reaches the limit
const T0 = Date.UTC(2026, 9, 21, 14, 39);
const SESSION = {
  height: 176, xMin: T0, xMax: T0 + 5 * HOUR, yMin: 0, yMax: 100, yTicks: PERCENT_TICKS,
  xTicks: [1, 2, 3, 4, 5].map((h) => ({ t: T0 + h * HOUR - 39 * 60000, label: [3, 4, 5, 6, 7][h - 1] + " PM" })),
  marks: [{ t: T0 + 93 * 60000, label: "NOW" }],
  series: [{ kind: "forecast", points: [[T0 + 93 * 60000, 41], [T0 + 4.2 * HOUR, 100]], endLabel: "100% AT 6:51 PM", endTip: "Reaches 100% at 6:51 PM" },
    { kind: "actual", points: range(19, (i) => [T0 + i * 5 * 60000, i * 2.2]), marks: range(19, (i) => ({ i, tip: "3:" + pad(i * 5 % 60) + " PM: " + (i * 2.2).toFixed(1) + "%" })) }],
  label: "18 readings this session, reaches 100% at 6:51 PM",
};
// a weekly window: seven days, a weekday at each midnight, the even pace and a forecast that stays under the limit
const W0 = Date.UTC(2026, 9, 17, 15, 12);
const WEEKLY = {
  height: 176, xMin: W0, xMax: W0 + 168 * HOUR, yMin: 0, yMax: 120, yTicks: PERCENT_TICKS.concat([{ v: 120, label: "120%" }]),
  xTicks: range(7, (i) => ({ t: Date.UTC(2026, 9, 18 + i), label: ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"][i] })),
  marks: [{ t: W0 + 97 * HOUR, label: "NOW" }],
  series: [{ kind: "ideal", points: [[W0, 0], [W0 + 168 * HOUR, 100]] }, { kind: "forecast", points: [[W0 + 97 * HOUR, 78], [W0 + 168 * HOUR, 112]] },
    { kind: "actual", points: range(25, (i) => [W0 + i * 4 * HOUR, i * 3.2]), marks: range(25, (i) => ({ i, tip: "reading " + i })) }],
  label: "25 readings this week",
};
const PENDING_LINE = { height: 176, xMin: W0, xMax: W0 + 168 * HOUR, yMin: 0, yMax: 100, yTicks: PERCENT_TICKS, xTicks: WEEKLY.xTicks,
  marks: [{ t: W0 + 97 * HOUR, label: "NOW" }], series: [{ kind: "ideal", points: [[W0, 0], [W0 + 168 * HOUR, 100]] }], label: "0 readings this week" };
// Cost's month-by-month bars, its breakdowns, Efficiency's mixes
const MONTH_ROWS = range(13, (i) => {
  const m = (9 + i) % 12, y = 25 + Math.floor((9 + i) / 12);
  return { label: MONTHS[m] + " " + y, value: 100 + i * 37 % 500, text: "$" + (100 + i * 37 % 500) + " · " + (1 + i * 0.7).toFixed(1) + "×",
    tip: MONTHS[m] + " " + y + ": $" + (100 + i * 37 % 500) + ".00 API-equivalent", alt: i === 12 };
});
const MODEL_ROWS = [["Opus 5.5", 395.99, 75], ["Sonnet 5.5", 74.42, 14], ["Haiku 4.5", 33.9, 6], ["Haiku 5.5", 21.73, 4]].map((r) => ({
  label: r[0], value: r[1], text: "$" + r[1].toFixed(2) + " · " + r[2] + "%", tip: r[0] + ": $" + r[1] + " (" + r[2] + "% of cost)" }));
const FOLDER_ROWS = ["atlas-web", "ledger-tools", "home-automation", "atlas-api", "prototype", "design-system-with-a-long-name", "notes", "dotfiles"]
  .map((name, i) => ({ label: name, value: 160 - i * 18, text: "$" + (160 - i * 18) + ".13 · " + (30 - i * 3) + "%", tip: name + ": $" + (160 - i * 18) }));
// (as app.js's toolRows gives them in English: no name mark, and the other row not whole, so it is cut as it always was, its
// language English's; outside English app.js marks it whole, which test_the_tool_mix_draws_englishs_other_row_as_before holds)
const TOOL_ROWS = ["Bash", "Read", "Edit", "Grep", "Glob", "TodoWrite", "Write", "Task", "WebSearch", "WebFetch"].map((name, i) => ({
  label: name, value: 1019 - i * 90, text: String(1019 - i * 90), tip: name + ": " + (1019 - i * 90) + " calls", name: false }))
  .concat([{ label: "2 other built-in tools", value: 31, text: "31", tip: "2 other built-in tools: 31 calls", alt: true, whole: false, lang: "en" }]);
const MCP_ROWS = [["github", 140], ["n8n-mcp", 123]].map((r) => ({ label: r[0], value: r[1], text: String(r[1]), alt: true, tip: r[0] + " (MCP server): " + r[1] + " calls" }));
const EFFORT_ROWS = [["medium", 175.08], ["high", 112.61], ["xhigh", 101.14], ["default", 75.06], ["low", 62.14]].map((r) => ({
  label: r[0], value: r[1], text: "$" + r[1].toFixed(2), tip: r[0] + ": $" + r[1] + " API-equivalent" }));
const DAILY = range(30, (i) => (i * 7) % 23 + (i === 29 ? 9 : 0));
const DAILY_OPTS = (w, pips) => ({ width: w, height: 132, gutterRight: 68, step: 5, pips, current: 29, tips: DAILY.map((v) => "$" + v + ".00"),
  avg: { value: 9.87, label: "AVG $9.87" }, labels: [{ i: 29, text: "TODAY" }, { i: 9, text: "OCT 1" }, { i: 0, text: "SEP 22" }],
  label: "Daily API-equivalent cost, last 30 days, $9.87 a day on average" });

function cases(C) {
  const out = [];
  const add = (name, build) => out.push([name, build]);
  // test_webui.py's CHART_BOUNDS_JS grid
  for (const w of [180, 220, 260, 300, 340, 400, 500, 700, 1000]) {
    for (const label of ["AVG $26", "AVG $9.87", "AVG $1.2K", "AVG $123"]) {
      const costs = range(30, (i) => (i * 7) % 23);
      add("bounds columns " + w + " " + label, () => C.columns(costs, { width: w, height: 132, gutterRight: 68, step: 5, pips: true, current: 29,
        tips: costs.map(String), avg: { value: 9.87, label }, labels: [{ i: 29, text: "TODAY" }, { i: 21, text: "OCT 1" }, { i: 0, text: "SEP 22" }] }));
    }
    add("bounds line " + w, () => C.line({ width: w, height: 190, xMin: 0, xMax: 100, yMin: 0, yMax: 100,
      yTicks: [0, 25, 50, 75, 100].map((v) => ({ v, label: v + "%", limit: v === 100 })),
      xTicks: [{ t: 0, label: "MON" }, { t: 50, label: "THU" }, { t: 100, label: "SUN" }], marks: [{ t: 99, label: "NOW" }, { t: 3, label: "NOW" }],
      series: [{ kind: "actual", points: [[0, 0], [50, 30], [99, 41]], tips: ["a", "b", "c"] }, { kind: "forecast", points: [[99, 41], [100, 55]] }] }));
  }
  for (const w of [300, 340, 400, 500, 700, 1000]) {
    const rows = ["atlas-web", "a-very-long-folder-name-for-a-project", "x", "home-automation"].map((l, i) => ({ label: l, value: 10 - i, text: "$12,345.67 · 100%" }));
    add("bounds hbars " + w, () => C.hbars(rows, { width: w }));
    add("bounds hbars valueWidth " + w, () => C.hbars(rows, { width: w, valueWidth: 70 }));
  }
  for (const w of [260, 340, 500, 700, 1000]) {
    for (const end of [new Date(2026, 9, 1), new Date(2026, 9, 3), new Date(2026, 9, 7), new Date(2026, 0, 2), new Date(2026, 9, 22)]) {
      add("bounds calendar " + w + " " + ymd(end), () => C.calendar(daysTo(end, 371), { width: w, maxCell: 22, legend: ["LESS", "MORE"] }));
    }
    add("bounds matrix " + w, () => C.matrix(GRID, { width: w, rowLabels: WEEKDAYS, colLabels: COL_LABELS }));
  }
  // the pages' own shapes
  for (const w of [180, 260, 300, 400, 500, 700]) {
    add("overview daily " + w, () => C.columns(DAILY, DAILY_OPTS(w, false)));
    add("overview daily pips " + w, () => C.columns(DAILY, DAILY_OPTS(w, true)));
  }
  add("overview burn", () => C.sparkline(range(20, (i) => (i * 13) % 40), { width: 300, height: 58, label: "Output tokens a minute, last 20 polls" }));
  add("overview burn sampling", () => C.sparkline([], { width: 300, height: 58, label: "Sampling" }));
  add("overview surfaces", () => C.stackedBar([{ value: 62, cls: "main", tip: "Claude Code: 62%" }, { value: 30, cls: "alt", tip: "Web: 30%" },
    { value: 8, cls: "dim", tip: "Desktop: 8%" }], { width: 520, height: 16, label: "Usage by surface" }));
  for (const w of [200, 260, 300, 340, 400, 500, 700, 1000]) {
    add("limits session " + w, () => C.line(Object.assign({ width: w }, SESSION)));
    add("limits weekly " + w, () => C.line(Object.assign({ width: w }, WEEKLY)));
    add("limits pending " + w, () => C.line(Object.assign({ width: w }, PENDING_LINE)));
  }
  for (const w of [220, 300, 400, 500, 700]) {
    add("cost monthly " + w, () => C.hbars(MONTH_ROWS, { width: w, labelWidth: 64, fitLabels: true, valueWidth: 118, label: "API-equivalent cost by month" }));
    add("cost by model " + w, () => C.hbars(MODEL_ROWS, { width: w, valueWidth: 124, label: "By model" }));
    add("cost by folder " + w, () => C.hbars(FOLDER_ROWS, { width: w, valueWidth: 124, label: "By folder" }));
    add("cost by folder pips " + w, () => C.hbars(FOLDER_ROWS, { width: w, valueWidth: 124, label: "By folder", pips: true }));
    add("efficiency tool mix " + w, () => C.hbars(TOOL_ROWS, { width: w, valueWidth: 70, label: "Built-in tool calls" }));
    add("efficiency mcp " + w, () => C.hbars(MCP_ROWS, { width: w, valueWidth: 70, label: "MCP server calls" }));
    add("efficiency effort " + w, () => C.hbars(EFFORT_ROWS, { width: w, valueWidth: 80, label: "Cost by effort level" }));
  }
  add("cost threads", () => C.stackedBar([{ value: 511.22, cls: "main", tip: "Main threads: $511.22" }, { value: 14.82, cls: "alt", tip: "Subagents: $14.82" }],
    { width: 300, height: 14, label: "Cost split between main threads and subagents" }));
  add("efficiency cache", () => C.stackedBar([{ value: 992717764, cls: "main", tip: "Read from cache: 992,717,764" },
    { value: 48835897, cls: "alt", tip: "Written to cache: 48,835,897" }, { value: 5091887, cls: "dim", tip: "Fresh input: 5,091,887" }],
  { width: 300, height: 12, label: "Where prompt tokens came from: cache reads, cache writes, fresh input" }));
  for (const w of [260, 300, 500, 700, 1000, 1184]) {
    const year = daysTo(new Date(2026, 9, 21), 371, true);
    add("history calendar " + w, () => C.calendar(year, { width: w, maxCell: 22, label: "Daily cost heatmap, 371 days", legend: ["LESS", "MORE"] }));
    add("history calendar own legend " + w, () => C.calendar(year, { width: w, maxCell: 22, label: "Daily cost heatmap, 371 days" }));
    add("history calendar 60 days " + w, () => C.calendar(daysTo(new Date(2026, 9, 21), 60, true), { width: w, maxCell: 22, label: "Daily cost heatmap, 60 days" }));
    add("history matrix " + w, () => C.matrix(GRID, { width: w, maxCell: 34, rowLabels: WEEKDAYS, colLabels: COL_LABELS,
      label: "Activity by weekday and hour of day, local time",
      tip: (r, c, v) => WEEKDAYS[r] + " " + c + " PM to " + (c + 1) + " PM: " + (v > 0 ? v + " requests" : "no activity") }));
  }
  add("history calendar one day", () => C.calendar(daysTo(new Date(2026, 9, 21), 1, true), { width: 1000, maxCell: 22, label: "Daily cost heatmap, 1 days" }));
  // each builder's own words: no label given, no rows, a row without its tip or its value
  add("own sparkline", () => C.sparkline([1, 2, 3]));
  add("own line", () => C.line({ width: 300 }));
  add("own columns", () => C.columns([1, 2, 3], { width: 300 }));
  add("own bars", () => C.bars([1, 2, 3], { width: 300 }));
  add("own hbars", () => C.hbars([{ label: "Bash", value: 3, text: "3" }, { label: "Read", value: 2 }, { label: "Edit", value: 1, text: "1", tip: "Edit: 1 call" }],
    { width: 400 }));
  add("own hbars empty", () => C.hbars([], { width: 400 }));
  add("own stack", () => C.stackedBar([{ value: 2 }, { value: 1, cls: "alt" }]));
  add("own heatmap", () => C.heatmap([[0, 0.2, 0.4], [0.6, 0.8, 1]]));
  add("own calendar", () => C.calendar(daysTo(new Date(2026, 9, 21), 30), { width: 700 }));
  add("own calendar empty", () => C.calendar([], {}));
  add("own matrix", () => C.matrix(GRID, { width: 700 }));
  for (const [p, opts] of [[0, undefined], [12.345, undefined], [34.5, undefined], [50, { size: 96, stroke: 8 }], [99.95, undefined], [100, undefined],
    [150, undefined], [-5, undefined], [null, undefined]]) {
    add("ring " + p + (opts ? " big" : ""), () => C.ring(p, opts));
  }
  return out;
}

function draw(setting) {
  const C = chartsIn(setting);
  const out = {};
  for (const [name, build] of cases(C)) {
    if (Object.prototype.hasOwnProperty.call(out, name)) { throw new Error("two cases named " + name); }
    out[name] = build();
  }
  return out;
}

const drawn = {};
Object.keys(SETTINGS).forEach((setting) => { drawn[setting] = draw(setting); });

/* The record: every distinct SVG once, by its sha256 and length, with its <svg> tag and its texts (each <text> element) to
 * read; one of up to WHOLE characters (most charts but the year calendars and the matrices) is kept whole as well. Each
 * setting's cases are indexes into it. */
const WHOLE = 6000;
function entry(svg) {
  const out = { sha256: crypto.createHash("sha256").update(svg, "utf8").digest("hex"), length: svg.length, head: svg.slice(0, svg.indexOf(">") + 1),
    texts: svg.match(/<text\b[^>]*>[^<]*<\/text>/g) || [] };
  if (svg.length <= WHOLE) { out.svg = svg; }
  return out;
}
function pack() {
  const svgs = [];
  const index = new Map();
  const charts = {};
  Object.keys(drawn).forEach((setting) => {
    charts[setting] = {};
    Object.keys(drawn[setting]).forEach((name) => {
      const svg = drawn[setting][name];
      if (!index.has(svg)) { index.set(svg, svgs.length); svgs.push(entry(svg)); }
      charts[setting][name] = index.get(svg);
    });
  });
  return { svgs, charts };
}

if (RECORD) {
  if (fs.existsSync(FIXTURE)) {
    throw new Error(FIXTURE + " exists: the record is made once, from the code before the change");
  }
  const { svgs, charts } = pack();
  const lines = (items) => items.map((item, i) => "  " + item + (i < items.length - 1 ? "," : "")).join("\n");
  const about = ["The charts' English before #99 moved charts.js's words into the catalog and measured its gutters: " +
    "tests/webui_charts.js on the code at 12245c9 (a copy of it), with TZ=UTC. charts holds each setting's cases as indexes " +
    "into svgs: every SVG once, by its sha256 and length, with its <svg> tag and texts (and the whole SVG up to " + WHOLE + " characters). " +
    "Never re-recorded."];
  fs.writeFileSync(FIXTURE, "{\n" +
    ' "_about": ' + JSON.stringify(about) + ",\n" +
    ' "settings": ' + JSON.stringify(Object.keys(SETTINGS)) + ",\n" +
    ' "charts": {\n' + lines(Object.keys(charts).map((s) => JSON.stringify(s) + ": {\n" +
      Object.keys(charts[s]).map((name, i, all) => "   " + JSON.stringify(name) + ": " + charts[s][name] + (i < all.length - 1 ? "," : "")).join("\n") +
      "\n  }")) + "\n },\n" +
    ' "svgs": [\n' + lines(svgs.map((s) => JSON.stringify(s))) + "\n ]\n}\n");
  process.stdout.write(JSON.stringify({ recorded: FIXTURE, cases: Object.keys(drawn.alone).length, svgs: svgs.length }) + "\n");
} else {
  process.stdout.write(JSON.stringify(drawn));
}
