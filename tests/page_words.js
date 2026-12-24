"use strict";
/* The dashboard's English as a person sees it, in every look (#98): the record that holds the shell, the header, the sidebar,
 * the page headings and banners, Overview and Limits, and the cards elsewhere that share their code, to today's English
 * while their words move into the catalog.
 *
 *   node tests/page_words.js <webui folder>                  prints the views as one JSON object
 *   node tests/page_words.js <webui folder> --record         writes tests/fixtures/page_words_english.json (refused once it exists)
 *   node tests/page_words.js <webui folder> --record-more    writes tests/fixtures/page_words_english_more.json: MORE_CASES,
 *                                                            the answers the first record lacked, from the same code at c05f45d
 *                                                            (a copy of it: git archive), refused once it exists
 *   node tests/page_words.js <webui folder> --worlds a,b     prints each named case's world (what its small server answers)
 *                                                            and steps, for tests/browser/page_probe.js to answer a real
 *                                                            browser the same way; forms:<name> names a case of FORMS_CASES
 *                                                            (#100), its world the forms record's, with the form pages' routes;
 *                                                            python:<name> (with --python <answers.json>) a case of #102's
 *                                                            record (pythonCases), with its routes, the update buttons' answers,
 *                                                            the regions it keeps and whether it reads the header and sidebar
 *   node tests/page_words.js <webui folder> --stats          prints the statistics pages' views (#99): STATS_CASES, every card
 *                                                            of Cost & value, Efficiency and History with their top parts
 *   node tests/page_words.js <webui folder> --record-stats   writes tests/fixtures/page_words_english_stats.json from them, on
 *                                                            the code at 12245c9 (a copy of it: git archive), refused once it
 *                                                            exists
 *   node tests/page_words.js <webui folder> --refresh        prints the pages after the header's Refresh failed (#116):
 *                                                            REFRESH_CASES, the parts above each page's cards and every
 *                                                            request the page made; not a record
 *   node tests/page_words.js <webui folder> --forms          prints the form pages' views (#100): FORMS_CASES, every card of
 *                                                            Settings and About, the status line, and the sign-in help on
 *                                                            Overview
 *   node tests/page_words.js <webui folder> --record-forms   writes tests/fixtures/page_words_english_forms.json from them, on
 *                                                            the code at 70a1783 (a copy of it: git archive), refused once it
 *                                                            exists
 *   node tests/page_words.js <webui folder> --update         prints a running update's views (#114): UPDATE_CASES, Settings
 *                                                            (with its System card and the run's block), Overview and About,
 *                                                            and the French banner's unmarked text (frenchBanner)
 *   node tests/page_words.js <webui folder> --record-update  writes tests/fixtures/page_words_english_update.json from them,
 *                                                            on the code at 70a1783 (a copy of it: git archive), refused
 *                                                            once it exists
 *   node tests/page_words.js <webui folder> --python <answers.json>
 *                                                            prints the page's views of Python's words (#102): each answer
 *                                                            tests/python_words.py --answers wrote to the file, given to the
 *                                                            part of the page that reads it (PYTHON_READERS), in every look,
 *                                                            each region's text and attributes and its markup (innerHTML)
 *   node tests/page_words.js <webui folder> --record-python <answers.json>
 *                                                            writes tests/fixtures/page_words_english_python.json from them,
 *                                                            on the code at ff2fa46 and its answers (a copy of it: git
 *                                                            archive), refused once it exists
 *   node tests/page_words.js <webui folder> --boots          prints each look's boot as drawn (#101): motion.js and the look's
 *                                                            theme script run with motion not reduced (runBoots)
 *   node tests/page_words.js <webui folder> --boots --catalog <page.json>
 *                                                            the same on a page in another language: page.json holds the
 *                                                            locale meta's value and the catalog ({locale, catalog}), and each
 *                                                            text node is drawn in its own language's capitals (drawnMarkup)
 *   node tests/page_words.js <webui folder> --record-boots   writes tests/fixtures/page_words_english_boots.json from them, on
 *                                                            the code at 923f04d (a copy of it: git archive), refused once it
 *                                                            exists. --boots also plays the looks added since (#81: Overseer's
 *                                                            hack, ADDED_BOOTS), beside the record's, as "added"
 *   node tests/page_words.js <webui folder> --record-boots-b
 *                                                            writes tests/fixtures/page_words_english_boots_b.json: the added
 *                                                            looks' boots in English as option B of #81 draws Overseer's (its
 *                                                            words are new, so the record is its own, made once from the code
 *                                                            that built B), refused once it exists. It took the place of the
 *                                                            first build's record (--record-boots-added), retired with it.
 *   node tests/page_words.js <webui folder> --gates-tips     prints Gates' chart tooltips (#101): every tooltip target of the
 *                                                            pages with charts, hovered, in both Gates looks (runGatesTips)
 *   node tests/page_words.js <webui folder> --record-gates-tips
 *                                                            writes tests/fixtures/gates_tips_english.json from them, on the
 *                                                            code at 923f04d (a copy of it: git archive), refused once it exists
 *   node tests/page_words.js <webui folder> --language-trial prints the language trial's prompt (#115) as the page shows and answers
 *                                                            it (runTrial): every look's opening ended by a key, the markup,
 *                                                            the keys, the countdown, the reload rule, the page hidden and
 *                                                            seen, allow_focus; not a record
 *   node tests/page_words.js <webui folder> --gates-held     prints Gates' views of the main, more, statistics, forms and update
 *                                                            records' cases once the state is in, with gates.js held back
 *                                                            (#101: what the page stores, for runGatesHeld's test)
 *   node tests/page_words.js <webui folder> --in-place       prints what fades on Overseer's dashboard when a reading changes in
 *                                                            place (#129, runInPlace), and on Efficiency's pipeline card while
 *                                                            the monitor reads its transcripts and once it is done: with motion
 *                                                            and under reduced motion; not a record
 *
 * Both records have since gained one deliberate change, derived from them and never re-recorded (Chris on #98, 2026-11-27):
 * every Overview card subtitle carries its full text in a title. test_webui.py's
 * test_the_records_differ_from_their_first_making_by_the_subtitle_titles_alone takes those titles out and finds, byte for
 * byte, the files this script first wrote.
 *
 * Each view is one fresh load of the real page on the small DOM (tests/mini_dom.js): index.html as the server serves it in
 * English (its theme on <html>, as ui/server.py's _themed_shell writes it), then formats.js, the English catalog, charts.js
 * and app.js, which starts as it does in the app (init: the first render, the first poll). A small server in this file
 * answers the page from tests/fixtures/page_words_inputs.json (the dev server's made-up answers, frozen), changed by the case:
 * another status, a report that fails, waits or goes stale, another verdict, and so on. Then the page is opened at each of the
 * case's pages from the menu. The clock stands still at the inputs' moment (a case moves it on and fires the timers that fall
 * due, as the 1 s tick and the 2 s poll do); run with TZ=UTC (test_webui.py does).
 *
 * In every look the text is read as it is drawn: each text node in the case its element takes from the look's stylesheets
 * (tests/css_case.js), and in Gates after gates.js, which the page loads with the theme as it does in the app, has reworded it.
 * A region is the header's brand, link line, data age and Refresh button, the whole sidebar, each part above a page's cards
 * (the hazard band, the heading, the banners) and the cards the record keeps (every card of Overview and Limits; Cost's value
 * and credits cards; Efficiency's pipeline card). Each region gives its text and its attributes people read (title,
 * aria-label, data-tip, alt, placeholder) in document order. In Gates, a view before the first state (gates.js comes with
 * the state's theme) also gives the text once gates.js has run over it.
 *
 * motion.js and the other theme scripts do not run: they move and decorate what app.js draws, and the record is the settled
 * page. The boots are the exception (--boots, #101): there motion.js and the look's theme script run with motion not reduced,
 * and the clock moves a frame at a time. Nothing here reads a user's data or needs a browser, a window or the network.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const D = require("./mini_dom.js");
const CSS_CASE = require("./css_case.js");

const webui = process.argv[2];
const RECORD = process.argv.includes("--record");
const RECORD_MORE = process.argv.includes("--record-more");
const WORLDS = process.argv.includes("--worlds") ? process.argv[process.argv.indexOf("--worlds") + 1].split(",") : null;
const STATS = process.argv.includes("--stats");
const RECORD_STATS = process.argv.includes("--record-stats");
const REFRESH = process.argv.includes("--refresh");
const FORMS = process.argv.includes("--forms");
const RECORD_FORMS = process.argv.includes("--record-forms");
const GATES_HELD = process.argv.includes("--gates-held");
const UPDATE = process.argv.includes("--update");
const RECORD_UPDATE = process.argv.includes("--record-update");
const PYTHON_FLAG = ["--python", "--record-python"].filter((flag) => process.argv.includes(flag))[0];
const PYTHON = PYTHON_FLAG === "--python";
const RECORD_PYTHON = PYTHON_FLAG === "--record-python";
const PYTHON_ANSWERS = PYTHON_FLAG ? process.argv[process.argv.indexOf(PYTHON_FLAG) + 1] : null;
const BOOTS = process.argv.includes("--boots");
const RECORD_BOOTS = process.argv.includes("--record-boots");
const RECORD_BOOTS_B = process.argv.includes("--record-boots-b");
const BOOT_PAGE = process.argv.includes("--catalog") ? JSON.parse(fs.readFileSync(process.argv[process.argv.indexOf("--catalog") + 1], "utf8")) : null;
const GATES_TIPS = process.argv.includes("--gates-tips");
const RECORD_GATES_TIPS = process.argv.includes("--record-gates-tips");
const TRIAL_RUN = process.argv.includes("--language-trial");
const IN_PLACE = process.argv.includes("--in-place");
const FIXTURE = path.join(__dirname, "fixtures", "page_words_english.json");
const MORE_FIXTURE = path.join(__dirname, "fixtures", "page_words_english_more.json");
const STATS_FIXTURE = path.join(__dirname, "fixtures", "page_words_english_stats.json");
const FORMS_FIXTURE = path.join(__dirname, "fixtures", "page_words_english_forms.json");
const UPDATE_FIXTURE = path.join(__dirname, "fixtures", "page_words_english_update.json");
const PYTHON_FIXTURE = path.join(__dirname, "fixtures", "page_words_english_python.json");
const BOOTS_FIXTURE = path.join(__dirname, "fixtures", "page_words_english_boots.json");
const BOOTS_B_FIXTURE = path.join(__dirname, "fixtures", "page_words_english_boots_b.json");
const GATES_TIPS_FIXTURE = path.join(__dirname, "fixtures", "gates_tips_english.json");
const INPUTS = JSON.parse(fs.readFileSync(path.join(__dirname, "fixtures", "page_words_inputs.json"), "utf8"));
const NOW = Date.parse(INPUTS.now);
const WIDTH = 1184;
if (!webui) {
  throw new Error("usage: node tests/page_words.js <webui folder> [--record]");
}
if (new Date(NOW).getTimezoneOffset() !== 0) {
  throw new Error("run with TZ=UTC: the record's clocks are UTC");
}

const LOOKS = [
  { name: "nostromo", theme: "nostromo", variant: "amber" },
  { name: "night_city", theme: "night_city", variant: "blackwall" },
  { name: "edgerun", theme: "night_city", variant: "edgerun" },
  { name: "gates-dark", theme: "gates", variant: "blue-dark" },
  { name: "gates-light", theme: "gates", variant: "blue-light" },
];
const ALL_PAGES = ["overview", "limits", "cost", "efficiency", "history", "settings", "about"];
const MODEL_PAGES = ["overview", "limits", "cost", "efficiency", "history"];      // the pages with banners
const STAT_PAGES = ["overview", "limits"];
// The cards each page's view keeps, besides its top parts ("*": every card).
const KEPT_CARDS = { overview: "*", limits: "*", cost: ["value", "credits"], efficiency: ["pipeline"] };
// The statistics pages (#99) and the cards their views keep: all of them.
const STATS_PAGES = ["cost", "efficiency", "history"];
const STATS_CARDS = { cost: "*", efficiency: "*", history: "*" };
const TEXT_ATTRS = ["title", "aria-label", "data-tip", "alt", "placeholder"];
const CHROME = [["brand", ".nm-brand"], ["uplink", "#uplink"], ["age", "#data-age"], ["refresh", "#refresh"], ["nav", "nav.nm-nav"]];

const clone = (value) => JSON.parse(JSON.stringify(value));
const iso = (ms) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, "Z");
const HOUR = 3600000;

// ── the cases ────────────────────────────────────────────────────────────────────

// A world is what the small server answers: the state, the four reports (undefined: as the inputs have it; "hang": never
// answered; "fail": the request fails; {status, body}: that answer), and the themes.
function world() {
  return {
    state: clone(INPUTS.state), themes: clone(INPUTS.themes), stateAnswer: undefined, serial: 1,
    reports: { pacing: clone(INPUTS.pacing), cost: clone(INPUTS.cost), history: clone(INPUTS.history), efficiency: clone(INPUTS.efficiency) },
    answers: { pacing: undefined, cost: undefined, history: undefined, efficiency: undefined },
    // the export route (#99): undefined, the file with its name; "unnamed", the file with no name; "hang", "fail" or
    // {status}, as a report's; "blob-fail", the file's body cannot be read
    exportAnswer: undefined,
    // the form pages' routes (#100), answered only in a world that has them (forms: true; elsewhere they are a 404 as
    // before): /api/guard's body and answer, the answers of POST /api/settings (undefined: the settings with the change),
    // /api/guard/resume and /api/guard/setup (its body: setupResult), /api/supporters' body and answer; and for every
    // world /api/refresh's and /api/themes' answers (undefined: as before) and the clipboard (undefined: it takes the
    // text; "refuse", "throw" or "none")
    forms: false, guard: undefined, guardAnswer: undefined, settingsAnswer: undefined, resumeAnswer: undefined,
    setupResult: undefined, setupAnswer: undefined, supporters: undefined, supportersAnswer: undefined,
    refreshAnswer: undefined, themesAnswer: undefined, clipboard: undefined,
    // GET /api/update/status (#114): undefined, 404 (the monitor has no such route); "hang", never answered; a record, 200
    updateStatus: undefined,
    // the update buttons' routes, POST /api/update/<check | apply | skip>, answered only in a world of #102's records
    // (python: true; elsewhere they are a 404 as before): each operation's answer, as a report's
    python: false, updateAnswers: {},
  };
}
const st = (w) => w.state.state;
const limitOf = (w, kind) => st(w).usage.limits.filter((l) => l.kind === kind)[0];
const allReports = (w, answer) => { Object.keys(w.answers).forEach((k) => { w.answers[k] = answer; }); };
const failWith = (status, error) => (w) => allReports(w, { status, body: error === undefined ? null : { error } });

const STATUS_DETAILS = {
  loading: "Loading usage", offline: "Usage API unreachable (timed out); next try at 4:20 PM", rate_limited: "Usage API rate limited",
  paused: "Paused", stale: "The sign-in has expired. Claude Code renews it when you use it.",
};
function status(code, extra) {
  return (w) => {
    st(w).status = code;
    st(w).status_detail = STATUS_DETAILS[code] || "";
    if (extra) { extra(w); }
  };
}

/* The pacing report's blocks for a verdict. */
function sessionVerdict(w, verdict) {
  const blk = w.reports.pacing.session;
  blk.verdict = verdict;
  if (verdict === "LIMITED") { blk.percent = 100; limitOf(w, "session").percent = 100; blk.projected_limit_at = null; }
  if (verdict === "AT_RISK") { blk.percent = 71; limitOf(w, "session").percent = 71; blk.projected_limit_at = iso(NOW + 1.25 * HOUR); blk.slope_pct_per_hour = 23.4; }
  if (verdict === "IDLE") { blk.slope_pct_per_hour = 0.2; }
  if (verdict === "UNKNOWN") { blk.slope_pct_per_hour = null; blk.points = blk.points.slice(0, 1); }
}
function weeklyVerdict(blk, verdict) {
  blk.verdict = verdict;
  if (verdict === "AHEAD") { blk.percent = 78; blk.pace_delta_pp = 20.3; blk.projected_end_pct = 135.1; blk.daily_budget_pct = 7.2; }
  if (verdict === "ON_PACE") { blk.percent = 55; blk.pace_delta_pp = -2.7; blk.projected_end_pct = 95.3; blk.daily_budget_pct = 15.0; }
  if (verdict === "UNKNOWN") { blk.pace_delta_pp = null; blk.projected_end_pct = null; blk.daily_budget_pct = null; blk.even_daily_pct = null; }
}
function verdicts(session, weekly, scoped) {
  return (w) => {
    sessionVerdict(w, session);
    weeklyVerdict(w.reports.pacing.weekly, weekly);
    w.reports.pacing.scoped.forEach((b) => weeklyVerdict(b, scoped));
    limitOf(w, "weekly_all").percent = w.reports.pacing.weekly.percent;
  };
}
function limits(patches) {
  return (w) => {
    Object.keys(patches).forEach((kind) => Object.assign(limitOf(w, kind), patches[kind]));
  };
}
function velocity(code) {
  return (w) => { st(w).burn = code === null ? null : { ...st(w).burn, velocity: code }; };
}
const SECOND_SCOPED = { kind: "weekly_scoped", group: "weekly", percent: 31, severity: "normal", resets_at: "2026-10-24T15:12:00.000Z",
  is_active: true, label: "CLAUDE CODE WEEKLY", scope_model: null, scope_surface: "claude_code", window_seconds: 604800, allowance_pct: 80,
  used_pct_of_weekly: 24.8, locked_reason: null, dollars: null, fraction: 0.31 };

/* Each case: a name, what it changes in the world, what it does once the page is up (steps), and the pages it views. */
const CASES = [
  { name: "live", pages: ALL_PAGES },
  { name: "status-loading", world: status("loading"), pages: MODEL_PAGES },
  { name: "status-stale", world: status("stale"), pages: MODEL_PAGES },
  { name: "status-stale-refused", world: status("stale", (w) => { st(w).signin_refused = 403; }), pages: ["overview"] },
  { name: "status-offline", world: status("offline"), pages: MODEL_PAGES },
  { name: "status-rate-limited", world: status("rate_limited"), pages: MODEL_PAGES },
  { name: "status-no-credentials", world: status("no_credentials", (w) => {
    st(w).usage.limits = []; st(w).usage.breakdown = []; st(w).plan = null;
  }), pages: MODEL_PAGES },
  { name: "status-paused", world: status("paused"), pages: MODEL_PAGES },
  { name: "status-unknown", world: status("mystery"), pages: ["overview"] },
  { name: "link-lost", steps: [{ state: "fail" }, { advance: 2000 }], pages: STAT_PAGES },
  { name: "before-state", world: (w) => { w.stateAnswer = "hang"; allReports(w, "hang"); }, pages: ALL_PAGES },
  { name: "before-state-tick", world: (w) => { w.stateAnswer = "hang"; allReports(w, "hang"); }, steps: [{ advance: 1000 }], pages: STAT_PAGES },
  { name: "first-poll-failed", world: (w) => { w.stateAnswer = "fail"; allReports(w, "hang"); }, steps: [{ advance: 1000 }], pages: ["overview", "limits", "about"] },
  { name: "reports-pending", world: (w) => allReports(w, "hang"), pages: MODEL_PAGES },
  { name: "reports-503-busy", world: failWith(503, "statistics are not available right now"), pages: MODEL_PAGES },
  { name: "reports-503-closed", world: failWith(503, "the statistics database could not be opened"), pages: STAT_PAGES },
  { name: "reports-501", world: failWith(501, "statistics are not available"), pages: MODEL_PAGES },
  { name: "reports-500", world: failWith(500, "internal error"), pages: MODEL_PAGES },
  { name: "reports-401", world: failWith(401, "missing or wrong token"), pages: STAT_PAGES },
  { name: "reports-502", world: failWith(502), pages: STAT_PAGES },
  { name: "reports-lost", world: (w) => allReports(w, "fail"), pages: MODEL_PAGES },
  // a report on screen whose refresh failed, once each report has been asked for again (history's is the slowest, 120 s)
  { name: "reports-stale", steps: [{ reports: { status: 503, body: { error: "statistics are not available right now" } } }, { advance: 125000 }],
    pages: MODEL_PAGES },
  { name: "reports-stale-seconds", steps: [{ reports: "fail" }, { advance: 35000 }], pages: ["overview", "limits", "cost"] },
  { name: "pacing-pending", world: (w) => { w.answers.pacing = "hang"; }, pages: STAT_PAGES },
  { name: "pacing-lost", world: (w) => { w.answers.pacing = "fail"; }, pages: STAT_PAGES },
  { name: "cost-pending", world: (w) => { w.answers.cost = "hang"; }, pages: ["overview", "cost"] },
  { name: "cost-pending-no-plan", world: (w) => { w.answers.cost = "hang"; st(w).plan = null; }, pages: ["overview", "cost", "efficiency"] },
  { name: "cost-failed", world: (w) => { w.answers.cost = { status: 503, body: { error: "statistics are not available right now" } }; },
    pages: ["overview", "cost"] },
  // with a billing day the monitor has no month of its own to stand in, so the Overview's cost cards wait for the report
  { name: "cost-failed-billing-day", world: (w) => {
    w.state.settings.billing_day = 15;
    w.answers.cost = { status: 503, body: { error: "the statistics database could not be opened" } };
  }, pages: ["overview"] },
  { name: "cost-pending-billing-day", world: (w) => { w.state.settings.billing_day = 15; w.answers.cost = "hang"; }, pages: ["overview"] },
  { name: "history-failed", world: (w) => { w.answers.history = { status: 500, body: { error: "internal error" } }; }, pages: ["overview", "history"] },
  { name: "verdicts-limited-ahead", world: verdicts("LIMITED", "AHEAD", "ON_PACE"), pages: STAT_PAGES },
  { name: "verdicts-at-risk-on-pace", world: verdicts("AT_RISK", "ON_PACE", "UNKNOWN"), pages: STAT_PAGES },
  { name: "verdicts-idle-unknown", world: verdicts("IDLE", "UNKNOWN", "AHEAD"), pages: STAT_PAGES },
  { name: "verdicts-unknown-behind", world: verdicts("UNKNOWN", "BEHIND", "BEHIND"), pages: STAT_PAGES },
  { name: "chips-unused-on-pace-ahead", world: limits({ session: { percent: 0 }, weekly_all: { percent: 60, severity: "warning" },
    weekly_scoped: { percent: 80, severity: "warning" } }), pages: STAT_PAGES },
  { name: "chips-no-clock-ahead", world: limits({ session: { percent: 20, resets_at: null }, weekly_all: { percent: 93, severity: "critical" },
    weekly_scoped: { percent: 12, locked_reason: "Weekly limit reached for this model" } }), pages: STAT_PAGES },
  { name: "velocity-idle", world: velocity("IDLE"), pages: ["overview"] },
  { name: "velocity-slow", world: velocity("SLOW"), pages: ["overview"] },
  { name: "velocity-fast", world: velocity("FAST"), pages: ["overview"] },
  { name: "velocity-very-fast", world: velocity("VERY FAST"), pages: ["overview"] },
  { name: "velocity-unknown", world: velocity("WARP"), pages: ["overview"] },
  { name: "burn-none", world: velocity(null), pages: ["overview"] },
  { name: "credits-on", world: (w) => {
    st(w).usage.spend = { enabled: true, used: 12.5, limit: 50, percent: 25, severity: "normal", currency: "USD", balance: null, disabled_reason: null };
    w.reports.cost.spend = clone(st(w).usage.spend);
  }, pages: ["limits", "cost"] },
  { name: "scoped-none", world: (w) => { st(w).usage.limits = st(w).usage.limits.filter((l) => l.kind !== "weekly_scoped"); w.reports.pacing.scoped = []; },
    pages: STAT_PAGES },
  { name: "scoped-two", world: (w) => {
    st(w).usage.limits.push(clone(SECOND_SCOPED));
    w.reports.pacing.scoped.push({ ...clone(w.reports.pacing.scoped[0]), label: "CLAUDE CODE WEEKLY", model: null, scope_model: null,
      scope_surface: "claude_code", allowance_pct: 80, used_pct_of_weekly: 24.8, percent: 31, verdict: "ON_PACE", pace_delta_pp: -1.4,
      projected_end_pct: 53.7 });
  }, pages: STAT_PAGES },
  { name: "plan-unknown", world: (w) => {
    st(w).plan = null;
    Object.assign(w.reports.cost.plan, { name: "", subscription_type: null, rate_limit_tier: null, price_usd: null, price_source: "none" });
    w.reports.cost.value.multiplier = null;
  }, pages: ["overview", "cost", "efficiency"] },
  { name: "plan-override-unknown", world: (w) => {
    st(w).plan = { subscription_type: null, rate_limit_tier: null, name: null, monthly_price_usd: null };
    w.state.settings.plan_price_override = 50;
    Object.assign(w.reports.cost.plan, { name: "", subscription_type: null, rate_limit_tier: null, price_usd: 50, price_source: "override" });
    w.reports.cost.value.multiplier = w.reports.cost.value.cycle_cost_usd / 50;
  }, pages: ["overview", "cost", "efficiency"] },
  { name: "ingest-running", world: (w) => { Object.assign(st(w).ingest, { running: true, files_done: 1200 }); }, pages: ["overview", "efficiency"] },
  { name: "unpriced", world: (w) => { st(w).unpriced_models = ["mystery-model", "claude-next-1"]; }, pages: ["overview", "efficiency"] },
  { name: "no-activity", world: (w) => {
    st(w).windows.all.totals.requests = 0;
    Object.assign(st(w).ingest, { running: false, files_done: 0, files_total: 0, last_duration_s: 0.05, last_error: null });
  }, pages: MODEL_PAGES },
  { name: "update-offered", world: (w) => {
    w.state.update = { available: true, version: "9.9.9", url: "https://github.com/example/example/releases/tag/v9.9.9", can_self_update: false,
      skipped: false, info: null, skip_version: "" };
  }, pages: ALL_PAGES },
  { name: "age-minutes", world: (w) => { st(w).usage.fetched_at = iso(NOW - 5 * 60000 - 7000); }, pages: ["overview"] },
  { name: "age-hours", world: (w) => { st(w).usage.fetched_at = iso(NOW - 3 * HOUR - 60000); }, pages: ["overview"] },
  { name: "age-days", world: (w) => { st(w).usage.fetched_at = iso(NOW - 50 * HOUR); }, pages: ["overview"] },
];

/* Cases the first record lacked (#98's review): the statistics routes' own texts that the page does not word (a query the
 * monitor refused, a report it does not know), which English shows as the monitor sent them, and the unknown plan as the
 * data layer names it. Recorded later, from the same code at c05f45d, into page_words_english_more.json, so the first record
 * stays as it was made. */
const MORE_CASES = [
  { name: "reports-400", world: failWith(400, "invalid days: expected a whole number from 7 to 800"), pages: MODEL_PAGES },
  { name: "reports-404", world: failWith(404, "unknown report"), pages: STAT_PAGES },
  { name: "reports-stale-400", steps: [{ reports: { status: 400, body: { error: "unknown parameter: windw" } } }, { advance: 125000 }],
    pages: MODEL_PAGES },
  // a sign-in that names no subscription, as the data layer names it ("Unknown plan"), with a price the user set: from the
  // cost report, and from the state while the report is on its way
  { name: "plan-unknown-named", world: (w) => {
    st(w).plan = { subscription_type: null, rate_limit_tier: null, name: "Unknown plan", monthly_price_usd: null };
    w.state.settings.plan_price_override = 50;
    Object.assign(w.reports.cost.plan, { name: "Unknown plan", subscription_type: null, rate_limit_tier: null, price_usd: 50, price_source: "override" });
    w.reports.cost.value.multiplier = w.reports.cost.value.cycle_cost_usd / 50;
  }, pages: ["overview", "cost", "efficiency"] },
  { name: "plan-unknown-named-pending", world: (w) => {
    st(w).plan = { subscription_type: null, rate_limit_tier: null, name: "Unknown plan", monthly_price_usd: null };
    w.state.settings.plan_price_override = 50;
    w.answers.cost = "hang";
  }, pages: ["overview", "cost"] },
];

/* The statistics pages (#99): Cost & value, Efficiency and History, every card, in every state their words depend on, recorded
 * into page_words_english_stats.json from the code at 12245c9 before #99 moved their words into the catalog. A case's
 * `bridge` is the save dialog the app's window offers (pywebview's save_export): its answer, "hang" (never answered),
 * "throw" or "reject"; without one the page downloads through the export route (the world's exportAnswer). */
const caseOf = (name) => CASES.concat(MORE_CASES).filter((c) => c.name === name)[0];
const seg = (name, value) => ({ click: 'button[data-seg="' + name + '"][data-value="' + value + '"]' });
const OTHER_WINDOWS = ["session", "today", "week", "month", "all"];       // the cycle is the page's own first choice
const DAY = 24 * HOUR;
function rows(n, make) { return Array.from({ length: n }, (_, i) => make(i)); }
function breakdownRows(n, kind) {
  return rows(n, (i) => {
    const row = { name: kind + "-" + (i + 1), requests: 40 - i, tokens: 1000000 * (40 - i), cost_usd: 50 - i * 3, share: (50 - i * 3) / 600 };
    if (kind === "folder") { row.folder = "C:\\Demo\\" + kind + "-" + (i + 1); } else if (kind === "launch") { row.project = "C--Demo-" + kind + "-" + (i + 1); }
    else { row.model = "claude-" + kind + "-" + (i + 1); }
    return row;
  });
}
/* Every count the statistics pages show at one: a file, a request, a tool past the ten the chart names, a day of history. */
function countsOfOne(w) {
  st(w).ingest.files_done = 1; st(w).ingest.files_total = 1;
  const c = w.reports.cost;
  c.monthly = [{ month: "2026-10", requests: 1, tokens: 1, cost_usd: 0.01, multiplier: 0.0001 }];
  c.breakdowns.by_model = [{ model: "claude-opus-5-5", name: "Opus 5.5", requests: 1, tokens: 1, cost_usd: 0.01, share: 1 }];
  c.breakdowns.by_folder = breakdownRows(13, "folder");      // one more than the chart shows
  c.breakdowns.by_thread = { main: { requests: 1, tokens: 1, cost_usd: 0.01 }, subagent: { requests: 1, tokens: 1, cost_usd: 0.01 } };
  c.breakdowns.haiku = { main: { requests: 1, tokens: 1, cost_usd: 0.01 }, subagent: { requests: 0, tokens: 0, cost_usd: 0 } };
  c.breakdowns.fast = { requests: 1, cost_usd: 0.01 };
  c.top_sessions_week = [Object.assign(clone(c.top_sessions_week[0]), { requests: 1, prs: 1, models: ["Opus 5.5"] })];
  const e = w.reports.efficiency;
  e.active_days = 1;
  e.context.requests = 1;
  Object.assign(e.compactions, { count: 1, auto: 1, manual: 1 });
  e.tools.builtin = rows(11, (i) => ({ name: ["Bash", "Read", "Edit", "Grep", "Glob", "TodoWrite", "Write", "Task", "WebSearch", "WebFetch", "MultiEdit"][i], count: i === 0 ? 1 : 200 - i * 10 }));
  e.tools.builtin[10].count = 1;                             // eleven tools: the one past ten is "other", and has one call
  e.tools.mcp = [{ server: "github", count: 1, tools: 1 }];
  e.effort = [{ effort: "high", requests: 1, cost_usd: 0.01 }];
  const h = w.reports.history;
  const today = h.days[h.days.length - 1].date;
  h.days = [{ date: today, requests: 1, tokens: 1, output_tokens: 1, cost_usd: 0.01 }];
  h.hour_weekday = { requests: rows(7, (r) => rows(24, (c) => (r === 2 && c === 16 ? 1 : 0))), cost_usd: rows(7, (r) => rows(24, (c) => (r === 2 && c === 16 ? 0.01 : 0))) };
  h.streaks = { current_days: 1, longest_days: 1, longest_start: today, longest_end: today };
  h.busiest_day = { date: today, cost_usd: 0.01, tokens: 1 };
  h.first_use = iso(NOW - DAY);
  h.active_days = 1;
  Object.assign(h.odometer, { total_tokens: 1, output_tokens: 1, requests: 1, cost_usd: 0.01 });
}
const STATS_CASES = [
  { name: "live", pages: STATS_PAGES },
  // the windows and the toggles
  ...OTHER_WINDOWS.map((v) => ({ name: "cost-window-" + v, steps: [seg("cost-window", v)], pages: ["cost"] })),
  { name: "cost-launch-folder", steps: [seg("folder-mode", "launch")], pages: ["cost"] },
  ...OTHER_WINDOWS.map((v) => ({ name: "efficiency-window-" + v, steps: [seg("efficiency-window", v)], pages: ["efficiency"] })),
  { name: "history-tokens-requests", steps: [seg("cal-metric", "tokens"), seg("matrix-metric", "requests")], pages: ["history"] },
  // another window's report on its way: the notes hold their room with hidden text
  { name: "cost-window-week-pending", steps: [{ answers: { cost: "hang" } }, seg("cost-window", "week")], pages: ["cost"] },
  { name: "efficiency-window-session-pending", steps: [{ answers: { efficiency: "hang" } }, seg("efficiency-window", "session")], pages: ["efficiency"] },
  { name: "efficiency-window-week-pending", steps: [{ answers: { efficiency: "hang" } }, seg("efficiency-window", "week")], pages: ["efficiency"] },
  // the reports' answers
  { name: "reports-pending", world: (w) => allReports(w, "hang"), pages: STATS_PAGES },
  { name: "reports-503-busy", world: failWith(503, "statistics are not available right now"), pages: STATS_PAGES },
  { name: "reports-503-closed", world: failWith(503, "the statistics database could not be opened"), pages: STATS_PAGES },
  { name: "reports-501", world: failWith(501, "statistics are not available"), pages: STATS_PAGES },
  { name: "reports-500", world: failWith(500, "internal error"), pages: STATS_PAGES },
  { name: "reports-400", world: failWith(400, "invalid days: expected a whole number from 7 to 800"), pages: STATS_PAGES },
  { name: "reports-401", world: failWith(401, "missing or wrong token"), pages: STATS_PAGES },
  { name: "reports-404", world: failWith(404, "unknown report"), pages: STATS_PAGES },
  { name: "reports-502", world: failWith(502), pages: STATS_PAGES },
  { name: "reports-lost", world: (w) => allReports(w, "fail"), pages: STATS_PAGES },
  { name: "reports-stale", steps: caseOf("reports-stale").steps, pages: STATS_PAGES },
  { name: "reports-stale-seconds", steps: caseOf("reports-stale-seconds").steps, pages: STATS_PAGES },
  { name: "cost-pending", world: caseOf("cost-pending").world, pages: ["cost"] },
  { name: "cost-failed", world: caseOf("cost-failed").world, pages: ["cost"] },
  { name: "efficiency-failed", world: (w) => { w.answers.efficiency = { status: 500, body: { error: "internal error" } }; }, pages: ["efficiency"] },
  { name: "history-failed", world: caseOf("history-failed").world, pages: ["history"] },
  { name: "before-state", world: caseOf("before-state").world, pages: STATS_PAGES },
  { name: "first-poll-failed", world: caseOf("first-poll-failed").world, steps: caseOf("first-poll-failed").steps, pages: STATS_PAGES },
  { name: "no-activity", world: caseOf("no-activity").world, pages: STATS_PAGES },
  // the link, in the pipeline card
  ...["loading", "stale", "offline", "rate-limited", "no-credentials", "paused", "unknown"].map((code) => ({
    name: "status-" + code, world: caseOf("status-" + code).world, pages: ["efficiency"] })),
  { name: "link-lost", steps: caseOf("link-lost").steps, pages: ["efficiency"] },
  // the plan
  ...["plan-unknown", "plan-override-unknown", "plan-unknown-named", "cost-pending-no-plan"].map((name) => ({
    name, world: caseOf(name).world, pages: ["cost", "efficiency"] })),
  { name: "plan-unknown-named-pending", world: caseOf("plan-unknown-named-pending").world, pages: ["cost"] },
  { name: "plan-override-detected", world: (w) => {
    w.state.settings.plan_price_override = 50;
    Object.assign(w.reports.cost.plan, { price_usd: 50, price_source: "override" });
    w.reports.cost.value.multiplier = w.reports.cost.value.cycle_cost_usd / 50;
  }, pages: ["cost", "efficiency"] },
  { name: "plan-no-projection", world: (w) => { w.reports.cost.value.projected_cycle_cost_usd = null; }, pages: ["cost"] },
  // the monitor's own data
  { name: "ingest-running", world: caseOf("ingest-running").world, pages: ["efficiency"] },
  { name: "ingest-error", world: (w) => { st(w).ingest.last_error = "database is locked"; }, pages: ["efficiency"] },
  { name: "ingest-never", world: (w) => { Object.assign(st(w).ingest, { last_duration_s: null }); }, pages: ["efficiency"] },
  { name: "unpriced", world: caseOf("unpriced").world, pages: ["cost", "efficiency"] },
  { name: "credits-on", world: caseOf("credits-on").world, pages: ["cost"] },
  // the cost report's other shapes
  { name: "fast-none", world: (w) => { w.reports.cost.breakdowns.fast = { requests: 0, cost_usd: 0 }; }, pages: ["cost"] },
  { name: "breakdowns-long", world: (w) => {
    const b = w.reports.cost.breakdowns;
    b.by_model = breakdownRows(13, "model");                  // one more than the chart shows
    b.by_model[12] = { requests: 3, tokens: 9000, cost_usd: 0.5, share: 0.001 };     // no name and no model
    b.by_folder = breakdownRows(14, "folder");                // two more
    b.by_project = breakdownRows(15, "launch");               // three more
  }, pages: ["cost"] },
  { name: "breakdowns-long-launch", world: (w) => { w.reports.cost.breakdowns.by_project = breakdownRows(15, "launch"); },
    steps: [seg("folder-mode", "launch")], pages: ["cost"] },
  { name: "breakdowns-none", world: (w) => {
    Object.assign(w.reports.cost.breakdowns, { by_model: [], by_folder: [], by_project: [] });
    w.reports.cost.monthly = [];
    w.reports.cost.top_sessions_week = [];
  }, pages: ["cost"] },
  { name: "windows-closed-and-open", world: (w) => {
    const win = w.reports.cost.windows;
    win.session.end = win.session.start;                      // not open
    win.week.end = null;                                      // open to now
    w.reports.cost.monthly.forEach((m) => { m.multiplier = null; });        // no plan multiple for a month
  }, pages: ["cost"] },
  // the efficiency report's other shapes
  { name: "tools-many", world: (w) => {
    const t = w.reports.efficiency.tools;
    t.builtin = rows(12, (i) => ({ name: ["Bash", "Read", "Edit", "Grep", "Glob", "TodoWrite", "Write", "Task", "WebSearch", "WebFetch", "MultiEdit", "NotebookEdit"][i], count: 1000 - i * 80 }));
    t.mcp = [];
    w.reports.efficiency.effort = [];
  }, pages: ["efficiency"] },
  { name: "tools-none", world: (w) => {
    const e = w.reports.efficiency;
    Object.assign(e.tools, { total: 0, errors: 0, error_rate: null, builtin: [], mcp: [] });
    Object.assign(e.cache, { fresh_input_tokens: 0, read_tokens: 0, write_tokens: 0, hit_rate: null });
    Object.assign(e.compactions, { count: 0, auto: 0, manual: 0, per_active_day: null, avg_pre_tokens: null });
    Object.assign(e.context, { requests: 0, avg: null, p50: null, p95: null, max: null });
    Object.assign(e.productivity, { lines_added: 0, lines_removed: 0, files_created: 0, commits: 0, pushes: 0, prs: 0, cost_per_pr_usd: null,
      cost_per_100_lines_usd: null });
    e.start = null; e.end = null;
  }, pages: ["efficiency"] },
  // every count of one (#99's critic 4): the English that has no singular today shows it ("1 requests measured")
  { name: "counts-one", world: countsOfOne, pages: STATS_PAGES },
  { name: "counts-one-other-metrics", world: countsOfOne, steps: [seg("cal-metric", "tokens"), seg("matrix-metric", "requests")],
    pages: ["history"] },
  // the history report's other shapes
  { name: "history-sparse", world: (w) => {
    const h = w.reports.history;
    h.streaks = { current_days: 0, longest_days: 0, longest_start: null, longest_end: null };
    h.busiest_day = null;
    h.first_use = null;
  }, pages: ["history"] },
  { name: "compare-britannica", steps: [{ click: 'button[data-cmp="1"]' }], pages: ["history"] },
  { name: "compare-pages-metres", steps: [{ click: 'button[data-cmp="2"]' }], pages: ["history"] },
  { name: "compare-pages-km", world: (w) => {
    w.reports.history.odometer.comparisons = [{ key: "page_stack_m", label: "Stack of printed pages (m)", value: 1234.5 },
      { key: "war_and_peace", label: "War and Peace (copies)", value: 12.5 }, { key: "britannica", label: "Encyclopaedia Britannica (sets)", value: 3.25 }];
  }, pages: ["history"] },
  { name: "compare-unknown", world: (w) => {
    w.reports.history.odometer.comparisons = [{ key: "moon_trips", label: "Trips to the Moon and back", value: 4.2 }];
  }, pages: ["history"] },
  { name: "compare-none", world: (w) => { w.reports.history.odometer.comparisons = [{ key: "war_and_peace", label: "War and Peace (copies)", value: 0 }]; },
    pages: ["history"] },
  // the export card's line: the app's save dialog (the bridge) and a plain browser's download (the export route)
  { name: "export-preparing", bridge: "hang", steps: [{ click: 'button[data-format="csv"]' }], pages: ["history"] },
  { name: "export-saved", bridge: { ok: true, path: "C:\\Users\\demo\\Documents\\claude-usage-daily-2026-10-21.csv" },
    steps: [{ click: 'button[data-format="csv"]' }], pages: ["history"] },
  { name: "export-saved-json-redrawn", bridge: { ok: true, path: "C:\\Users\\demo\\Documents\\claude-usage-daily-2026-10-21.json" },
    steps: [{ click: 'button[data-format="json"]' }, { advance: 2000 }], pages: ["history"] },
  { name: "export-saved-unnamed", bridge: { ok: true }, steps: [{ click: 'button[data-format="json"]' }], pages: ["history"] },
  { name: "export-cancelled", bridge: { ok: false }, steps: [{ click: 'button[data-format="csv"]' }], pages: ["history"] },
  { name: "export-error", bridge: { ok: false, error: "[Errno 13] Permission denied: 'C:\\\\Users\\\\demo\\\\x.csv'" },
    steps: [{ click: 'button[data-format="csv"]' }], pages: ["history"] },
  { name: "export-no-answer", bridge: null, steps: [{ click: 'button[data-format="csv"]' }], pages: ["history"] },
  { name: "export-throws", bridge: "throw", steps: [{ click: 'button[data-format="csv"]' }], pages: ["history"] },
  { name: "export-rejects", bridge: "reject", steps: [{ click: 'button[data-format="json"]' }], pages: ["history"] },
  { name: "export-download-preparing", world: (w) => { w.exportAnswer = "hang"; }, steps: [{ click: 'button[data-format="json"]' }], pages: ["history"] },
  { name: "export-downloaded", steps: [{ click: 'button[data-format="csv"]' }], pages: ["history"] },
  { name: "export-downloaded-unnamed", world: (w) => { w.exportAnswer = "unnamed"; }, steps: [{ click: 'button[data-format="json"]' }], pages: ["history"] },
  { name: "export-http-404", world: (w) => { w.exportAnswer = { status: 404, body: { error: "not found" } }; },
    steps: [{ click: 'button[data-format="csv"]' }], pages: ["history"] },
  // the browser's own words when the request cannot be made (Chromium and WebView2: "Failed to fetch"), shown as they come
  { name: "export-network-failure", world: (w) => { w.exportAnswer = "fail"; }, steps: [{ click: 'button[data-format="csv"]' }], pages: ["history"] },
  { name: "export-download-failed", world: (w) => { w.exportAnswer = "blob-fail"; }, steps: [{ click: 'button[data-format="csv"]' }], pages: ["history"] },
];

/* The header's Refresh pressed through its own listener while every report fails (#116). The reports came as the page opened;
 * 15 s on, inside every report's TTL, Refresh asks for each of them again and gets reports-stale's failure. Not a record:
 * test_webui.py holds each banner to that case's recorded one, its age apart. */
const REFRESH_STEPS = [{ advance: 15000 }, { reports: caseOf("reports-stale").steps[0].reports }, { click: "#refresh" }];
const REFRESH_CASES = [
  { name: "refresh-failed", steps: REFRESH_STEPS, pages: MODEL_PAGES },
  // 6 s on: each report was asked for again once its retry wait (5 s) was over, and failed again
  { name: "refresh-failed-again", steps: REFRESH_STEPS.concat([{ advance: 6000 }]), pages: MODEL_PAGES },
];

/* The form pages (#100): Settings (every card, the guard card and the theme picker among them, and the status line under
 * them), About (every card and the update slot), and the sign-in help on Overview, in every state their words depend on.
 * Recorded into page_words_english_forms.json from the code at 70a1783 before #100 moved their words into the catalog. Each
 * case's world starts from formsWorld: the guard armed with two caps and its setup not done yet, the made-up supporters
 * list of the dev server (devserver.DEV_SUPPORTERS, as /api/supporters gives it), and the routes a click on the pages
 * sends answered as the monitor answers them. */
const FORMS_CARDS = { settings: "*", about: "*", overview: [] };      // Overview: the parts above its cards (the help)
const SETTINGS = ["settings"];
const ABOUT = ["about"];
const HELP = ["overview"];
const MIN = 60000;
const at = (ms) => iso(NOW + ms);
const FORMS_POLICY = { enabled: true, enabled_at: at(-2 * HOUR), session_cap: 95, weekly_cap: 90, scoped_cap: null, stagger_s: 120 };
// where setup stands (agent/setup.py's status): nothing set up yet, a supported Claude Code found
const FORMS_SETUP = {
  available: true, can_remove: true, reason: null, manual: "docs/AGENT_HOOK.md",
  exe: "C:\\Users\\demo\\AppData\\Local\\Programs\\ClaudeUsageMonitor\\ClaudeUsageMonitor.exe",
  settings_path: "C:\\Users\\demo\\.claude\\settings.json", errors: [],
  hooks: { state: "missing", installed: 0, total: 3, events: { SessionStart: "missing", UserPromptSubmit: "missing", PostToolUse: "missing" } },
  mcp: { state: "missing" },
  claude: { found: true, path: "C:\\Users\\demo\\.local\\bin\\claude.exe", version: "2.1.316", min_version: "2.1.287", supported: true,
    command: "claude" },
};
const FORMS_SUPPORTERS = { supporters: ["Avery Example", "Rowan Sample", "Mira Placeholder"],
  tiers: [{ tier: "Example tier one", names: ["Avery Example", "Rowan Sample"] }, { tier: "Example tier two", names: ["Mira Placeholder"] }],
  error: null, cached: false };
const setupWith = (patch) => Object.assign(clone(FORMS_SETUP), patch);
const claudeWith = (patch) => Object.assign(clone(FORMS_SETUP.claude), patch);
// /api/guard's answer: the guard block of the state, who was told, who waits, who is watched, and where setup stands
const guardBody = (guard, more) => Object.assign({ guard, told: [], waiting: [], watching: [], setup: clone(FORMS_SETUP) }, more || {});
const armed = (policy) => ({ state: "armed", over: [], resume_at: null, policy: Object.assign(clone(FORMS_POLICY), policy || {}) });
const RESUMES = at(3 * HOUR + 27 * MIN);
const holding = (over, more) => Object.assign({ state: "holding", over, resume_at: RESUMES, policy: clone(FORMS_POLICY) }, more || {});
const SESSION_OVER = { name: "session", label: "session", percent: 96, cap: 95, resets_at: RESUMES };
const WEEKLY_OVER = { name: "weekly", label: "weekly", percent: 91.5, cap: 90, resets_at: at(50 * HOUR) };
const MODEL_OVER = { name: "Fable", label: "Fable weekly", percent: 84, cap: 80, resets_at: at(50 * HOUR) };
const SURFACE_OVER = { name: "CLAUDE CODE WEEKLY", label: "claude code weekly", percent: 81, cap: 80, resets_at: at(50 * HOUR) };
const hexId = (base, i, rest) => (base + i).toString(16) + rest;
// who was told (agent/sessions.py's told): by default each session's main conversation, none of its agents
const toldOf = (n, who) => rows(n, (i) => Object.assign({ session_id: hexId(0x3f9a1c20, i, "-7b2d-4c1a-9e55-0a1b2c3d4e5f"),
  told_at: at(-(40 - 4 * i) * MIN) }, who || { main: true, agents: 0 }));
const FOLDERS = ["atlas-web", "billing-api", "docs-site", "infra", "mobile-app", "data-pipeline", "design-system"];
const waiterOf = (i) => ({ pid: 4100 + i, session_id: hexId(0x77b0aa10, i, "-9d3e-4f2a-8b1c-5d6e7f809a1b"), since: at(-(18 - i) * MIN),
  cwd: "C:\\Users\\demo\\code\\" + FOLDERS[i % FOLDERS.length] });
const watcherOf = (i, work) => ({ pid: 5100 + i, session_id: hexId(0x5d2b7e40, i, "-1c2d-4e5f-a6b7-c8d9e0f1a2b3"), since: at(-(25 - i) * MIN), work });
const ALL_WORK = (n) => ({ workflow: n, agent: n, teammate: n, "cloud session": n });      // agent/cli.py's SPENDING words
// what an Install or a Remove answers (agent/setup.py's result)
const result = (patch) => Object.assign({ ok: true, action: "install", changed: [], unchanged: [], backup: null, warnings: [], errors: [],
  manual: null, settings_path: "C:\\Users\\demo\\.claude\\settings.json" }, patch);
const VSCODE_WARNING = "This card checks only the claude command. Claude Code in VS Code has its own version: in VS Code, check under " +
  "Extensions that it is 2.1.287 or newer.";
const HOOKS_ADDED = ["Added the SessionStart hook.", "Added the UserPromptSubmit hook.", "Added the PostToolUse hook."];
const BACKUP = "C:\\Users\\demo\\.claude\\settings.json.usage-monitor-backup-20261021-161200";
const MANUAL_MCP = 'claude mcp add --transport stdio --scope user claude-usage -- "C:\\Users\\demo\\AppData\\Local\\Programs\\' +
  'ClaudeUsageMonitor\\ClaudeUsageMonitor.exe" --mcp';
const TOO_OLD = "Claude Code 2.1.94 (the claude at C:\\Users\\demo\\AppData\\Roaming\\npm\\claude.cmd) is older than 2.1.287, which " +
  "the hooks need. Update it with claude update, then try again.";

function formsWorld(w) {
  w.forms = true;
  w.state.settings.guard_enabled = true;
  w.guard = guardBody(armed());
  w.supporters = clone(FORMS_SUPPORTERS);
}
const guardIs = (guard, more) => (w) => { w.guard = guardBody(guard, more); };
const setupIs = (setup) => (w) => { w.guard.setup = setup; };
const settingsAre = (patch) => (w) => { Object.assign(w.state.settings, patch); };
const both = (...fns) => (w) => fns.forEach((fn) => fn(w));
// a change the page hears: a field's new value, or a switch's ("flip": the other way from how it is drawn)
const flip = (key) => ({ change: { sel: 'input[data-key="' + key + '"]', checked: "flip" } });
const pick = (key, value) => ({ change: { sel: '[data-key="' + key + '"]', value } });
const press = (action) => ({ click: 'button[data-action="' + action + '"]' });
const TOGGLES = ["show_floating", "show_taskbar", "float_transparent_bg", "float_text_fx", "taskbar_transparent_bg", "taskbar_text_fx",
  "hide_floating_in_fullscreen", "reduce_motion", "alerts_enabled", "alert_on_threshold", "alert_on_reset", "alert_on_credits",
  "guard_enabled", "launch_on_startup", "check_updates"];
const FIELDS = [["show_scoped_rows", "always"], ["poll_interval_ms", "300000"], ["billing_day", "5"], ["plan_price_override", "25"],
  ["guard_session_cap", "80"], ["guard_weekly_cap", "85"], ["guard_scoped_cap", "70"], ["guard_resume_stagger_s", "60"]];
const QUIET_ON = settingsAre({ alert_quiet_hours: { start: "22:00", end: "07:00" } });
const FIVE_LEVELS = settingsAre({ alert_thresholds: [50, 60, 70, 80, 90] });
const addLevel = (value) => [{ fill: { sel: "#alert-add", value } }, press("alert-add")];
const NO_SIGNIN = caseOf("status-no-credentials").world;
const STALE = caseOf("status-stale").world;
const REFUSED = caseOf("status-stale-refused").world;
const copy = (which) => ({ click: 'button[data-command="' + which + '"]' });

const FORMS_CASES = [
  { name: "live", pages: ["settings", "about"] },
  { name: "before-state", world: caseOf("before-state").world, pages: ["settings", "about"] },
  { name: "first-poll-failed", world: caseOf("first-poll-failed").world, steps: caseOf("first-poll-failed").steps, pages: ["settings", "about"] },
  { name: "dev-instance", world: (w) => { w.state.dev = true; }, pages: ["settings", "about"] },
  // Settings: what the state shows
  { name: "themes-pending", world: (w) => { w.themesAnswer = "hang"; }, pages: SETTINGS },
  { name: "plan-unknown", world: (w) => { st(w).plan = null; }, pages: SETTINGS },
  { name: "plan-no-price", world: (w) => { st(w).plan.monthly_price_usd = null; }, pages: SETTINGS },
  { name: "plan-override", world: settingsAre({ plan_price_override: 50 }), pages: SETTINGS },
  { name: "billing-day-set", world: settingsAre({ billing_day: 15 }), pages: SETTINGS },
  { name: "poll-odd", world: settingsAre({ poll_interval_ms: 120000 }), pages: SETTINGS },
  { name: "switches-flipped", world: (w) => {
    TOGGLES.forEach((key) => { w.state.settings[key] = !w.state.settings[key]; });
    w.state.settings.alerts_enabled = true;                  // the alert switches stay live
  }, pages: SETTINGS },
  { name: "quiet-on", world: QUIET_ON, pages: SETTINGS },
  { name: "alerts-off", world: settingsAre({ alerts_enabled: false }), pages: SETTINGS },
  { name: "levels-none", world: settingsAre({ alert_thresholds: [] }), pages: SETTINGS },
  { name: "levels-five", world: FIVE_LEVELS, pages: SETTINGS },
  // the guard's status
  { name: "guard-pending", world: (w) => { w.guardAnswer = "hang"; }, pages: SETTINGS },
  { name: "guard-lost", world: (w) => { w.guardAnswer = "fail"; }, pages: SETTINGS },
  { name: "guard-refused", world: (w) => { w.guardAnswer = { status: 500, body: { error: "internal error" } }; }, pages: SETTINGS },
  { name: "guard-before-cycle", world: guardIs({}, { setup: null }), pages: SETTINGS },
  { name: "guard-unknown-state", world: guardIs({ state: "paused", over: [], resume_at: null, policy: clone(FORMS_POLICY) }), pages: SETTINGS },
  { name: "guard-off", world: both(settingsAre({ guard_enabled: false }),
    guardIs({ state: "off", over: [], resume_at: null, policy: Object.assign(clone(FORMS_POLICY), { enabled: false }) })), pages: SETTINGS },
  { name: "guard-armed-one-cap", world: both(settingsAre({ guard_session_cap: null }), guardIs(armed({ session_cap: null }))), pages: SETTINGS },
  { name: "guard-armed-three-caps", world: both(settingsAre({ guard_scoped_cap: 80 }), guardIs(armed({ scoped_cap: 80 }), {
    setup: setupWith({ hooks: { state: "installed", installed: 3, total: 3, events: {} }, mcp: { state: "registered" } }) })), pages: SETTINGS },
  { name: "guard-armed-no-caps", world: both(settingsAre({ guard_session_cap: null, guard_weekly_cap: null }),
    guardIs(armed({ session_cap: null, weekly_cap: null }), { setup: setupWith({ hooks: { state: "partial", installed: 2, total: 3, events: {} },
      mcp: { state: "other" } }) })), pages: SETTINGS },
  { name: "guard-armed-waiting", world: guardIs(armed(), { waiting: [waiterOf(0)] }), pages: SETTINGS },
  { name: "guard-watching-one", world: guardIs(armed(), { watching: [watcherOf(0, ALL_WORK(1))] }), pages: SETTINGS },
  { name: "guard-watching-two", world: guardIs(armed(), { watching: [watcherOf(0, ALL_WORK(2)), watcherOf(1, {})] }), pages: SETTINGS },
  // a word the page does not know, a count that is not whole, one of none, and a watch that names no session or time
  { name: "guard-watching-odd", world: guardIs(armed(), { watching: [watcherOf(0, { monitor: 1, workflow: 1.6, agent: 0 }),
    { pid: 5200, session_id: null, since: null, work: null }] }), pages: SETTINGS },
  { name: "guard-watching-many", world: guardIs(armed(), { watching: rows(7, (i) => watcherOf(i, { agent: i + 1 })) }), pages: SETTINGS },
  { name: "guard-holding", world: guardIs(holding([SESSION_OVER, MODEL_OVER]), { told: toldOf(7), waiting: rows(7, waiterOf),
    watching: [watcherOf(0, { agent: 1 })] }), pages: SETTINGS },
  { name: "guard-holding-weekly", world: guardIs(holding([WEEKLY_OVER, SURFACE_OVER], { resume_at: at(50 * HOUR) }),
    { told: toldOf(1, { main: true, agents: 1 }), waiting: [waiterOf(2)] }), pages: SETTINGS },
  { name: "guard-holding-agents", world: guardIs(holding([SESSION_OVER], { resume_at: null }), { told: [
    Object.assign(toldOf(1)[0], { main: false, agents: 3 }), toldOf(2)[1], Object.assign(toldOf(3)[2], { agents: 2 })] }), pages: SETTINGS },
  { name: "guard-holding-agents-two", world: guardIs(holding([SESSION_OVER]), { told: toldOf(2, { main: false, agents: 2 }) }), pages: SETTINGS },
  { name: "guard-holding-sessions", world: guardIs(holding([SESSION_OVER]), { told: toldOf(2, { main: false, agents: 0 }) }), pages: SETTINGS },
  { name: "guard-holding-one-session", world: guardIs(holding([SESSION_OVER]), { told: toldOf(1, { main: false, agents: 0 }),
    waiting: [waiterOf(0)], watching: [watcherOf(0, { workflow: 1 })] }), pages: SETTINGS },
  // told before #41's fields: each counts as its conversation
  { name: "guard-holding-old-told", world: guardIs(holding([SESSION_OVER]), { told: toldOf(2, {}) }), pages: SETTINGS },
  { name: "guard-holding-moment", world: guardIs(holding([SESSION_OVER], { resume_at: at(30000) }), { told: toldOf(1) }), pages: SETTINGS },
  { name: "guard-holding-nobody", world: guardIs(holding([SESSION_OVER])), pages: SETTINGS },
  // odd data: an over limit with no label or no name at all, told and waiting entries with no session or folder
  { name: "guard-holding-odd", world: guardIs(holding([{ name: "weekly", percent: 92, cap: 90 }, { percent: 97, cap: 95 }]), {
    told: [{ told_at: at(-5 * MIN) }], waiting: [{ pid: 4300, session_id: null, since: at(-3 * MIN), cwd: null },
      { pid: 4301, session_id: hexId(0x77b0aa10, 9, "-9d3e"), since: at(-2 * MIN), cwd: "" }] }), pages: SETTINGS },
  // Resume now
  { name: "guard-resume", world: guardIs(holding([SESSION_OVER]), { told: toldOf(1), waiting: [waiterOf(0)] }),
    steps: [press("guard-resume")], pages: SETTINGS },
  { name: "guard-resuming", world: both(guardIs(holding([SESSION_OVER]), { waiting: [waiterOf(0)] }), (w) => { w.resumeAnswer = "hang"; }),
    steps: [press("guard-resume")], pages: SETTINGS },
  { name: "guard-resume-failed", world: both(guardIs(holding([SESSION_OVER]), { waiting: [waiterOf(0)] }), (w) => {
    w.resumeAnswer = { status: 500, body: { error: "could not record the resume request" } };
  }), steps: [press("guard-resume")], pages: SETTINGS },
  { name: "guard-resume-failed-http", world: both(guardIs(holding([SESSION_OVER]), { waiting: [waiterOf(0)] }), (w) => {
    w.resumeAnswer = { status: 502, body: null };
  }), steps: [press("guard-resume")], pages: SETTINGS },
  { name: "guard-resume-lost", world: both(guardIs(holding([SESSION_OVER]), { waiting: [waiterOf(0)] }), (w) => { w.resumeAnswer = "fail"; }),
    steps: [press("guard-resume")], pages: SETTINGS },
  // where the one-click setup stands
  { name: "setup-installed", world: setupIs(setupWith({ hooks: { state: "installed", installed: 3, total: 3, events: {} },
    mcp: { state: "registered" } })), pages: SETTINGS },
  { name: "setup-partial", world: setupIs(setupWith({ hooks: { state: "partial", installed: 2, total: 3, events: {} }, mcp: { state: "other" } })),
    pages: SETTINGS },
  { name: "setup-unknown", world: setupIs(setupWith({ hooks: { state: "unknown", installed: 0, total: 3, events: {} }, mcp: { state: "unknown" } })),
    pages: SETTINGS },
  { name: "setup-no-hooks-field", world: (w) => { w.guard.setup = setupWith({}); delete w.guard.setup.hooks; delete w.guard.setup.mcp; },
    pages: SETTINGS },
  { name: "setup-too-old", world: setupIs(setupWith({ claude: claudeWith({ version: "2.1.94", supported: false,
    path: "C:\\Users\\demo\\AppData\\Roaming\\npm\\claude.cmd" }) })), pages: SETTINGS },
  { name: "setup-too-old-no-path", world: setupIs(setupWith({ claude: claudeWith({ version: "2.1.94", supported: false, path: null,
    command: null }) })), pages: SETTINGS },
  { name: "setup-too-old-command", world: setupIs(setupWith({ claude: claudeWith({ version: "2.1.94", supported: false,
    command: '& "C:\\Users\\demo\\.local\\bin\\claude.exe"' }) })), pages: SETTINGS },
  { name: "setup-version-unknown", world: setupIs(setupWith({ claude: claudeWith({ version: null, supported: null }) })), pages: SETTINGS },
  { name: "setup-not-found", world: setupIs(setupWith({ available: false, can_remove: true, mcp: { state: "unknown" },
    reason: "Claude Code was not found on this PC: there is no claude command on the PATH. The copy inside the VS Code extension is not " +
      "on it; install Claude Code itself (see the README).",
    claude: { found: false, path: null, version: null, min_version: "2.1.287", supported: null } })), pages: SETTINGS },
  { name: "setup-from-source", world: setupIs({ available: false, can_remove: false,
    reason: "One-click setup works in the installed app. This copy runs from source.", manual: "docs/AGENT_HOOK.md", exe: null,
    settings_path: null, errors: [], hooks: { state: "unknown", installed: 0, total: 3, events: {} }, mcp: { state: "unknown" },
    claude: { found: false, path: null, version: null, min_version: "2.1.287", supported: null } }), pages: SETTINGS },
  { name: "setup-no-reason", world: setupIs(setupWith({ available: false, can_remove: undefined, reason: null })), pages: SETTINGS },
  { name: "setup-unreadable", world: setupIs(setupWith({ hooks: { state: "unknown", installed: 0, total: 3, events: {} },
    errors: ["The Claude Code settings file is not valid JSON, so setup left it alone. Fix it or move it aside, then try again."] })),
    pages: SETTINGS },
  // Install and Remove
  { name: "setup-installing", world: (w) => { w.setupAnswer = "hang"; }, steps: [press("guard-install")], pages: SETTINGS },
  { name: "setup-removing", world: both(setupIs(setupWith({ hooks: { state: "installed", installed: 3, total: 3, events: {} } })),
    (w) => { w.setupAnswer = "hang"; }), steps: [press("guard-remove")], pages: SETTINGS },
  { name: "setup-done-installed", world: (w) => {
    w.setupResult = result({ changed: HOOKS_ADDED.concat(["Registered the claude-usage MCP tool."]), backup: BACKUP, warnings: [VSCODE_WARNING] });
  }, steps: [press("guard-install")], pages: SETTINGS },
  { name: "setup-done-nothing", world: (w) => {
    w.setupResult = result({ unchanged: ["The hooks were already in place.", "The claude-usage MCP tool was already registered."],
      warnings: [VSCODE_WARNING] });
  }, steps: [press("guard-install")], pages: SETTINGS },
  { name: "setup-done-removed", world: (w) => {
    w.setupResult = result({ action: "remove", changed: ["Removed the SessionStart hook.", "Removed the UserPromptSubmit hook.",
      "Removed the PostToolUse hook.", "Removed the claude-usage MCP tool."], backup: BACKUP });
  }, steps: [press("guard-remove")], pages: SETTINGS },
  { name: "setup-done-refused", world: (w) => { w.setupResult = result({ ok: false, errors: [TOO_OLD] }); },
    steps: [press("guard-install")], pages: SETTINGS },
  { name: "setup-done-partly", world: (w) => {
    w.setupResult = result({ ok: false, changed: HOOKS_ADDED, backup: BACKUP, manual: MANUAL_MCP, errors: ["A claude-usage MCP tool that " +
      "starts another program is registered and could not be removed (exit code 1). Remove it with: claude mcp remove claude-usage -s user"] });
  }, steps: [press("guard-install")], pages: SETTINGS },
  { name: "setup-done-by-hand", world: (w) => {
    w.setupResult = result({ changed: HOOKS_ADDED, backup: BACKUP, manual: MANUAL_MCP, warnings: ["The MCP tool was not registered: " +
      "claude here is an npm script that Windows runs through cmd.exe, and this app's path has characters cmd.exe would misread. " +
      "Register it by hand with the command below.", VSCODE_WARNING] });
  }, steps: [press("guard-install")], pages: SETTINGS },
  { name: "setup-done-http-500", world: (w) => { w.setupAnswer = { status: 500, body: { error: "setup install failed" } }; },
    steps: [press("guard-install")], pages: SETTINGS },
  { name: "setup-done-http-502", world: (w) => { w.setupAnswer = { status: 502, body: null }; }, steps: [press("guard-install")], pages: SETTINGS },
  { name: "setup-done-lost", world: (w) => { w.setupAnswer = "fail"; }, steps: [press("guard-remove")], pages: SETTINGS },
  // each setting saved: the status line names it
  ...TOGGLES.map((key) => ({ name: "saved-" + key, steps: [flip(key)], pages: SETTINGS })),
  ...FIELDS.map(([key, value]) => ({ name: "saved-" + key, steps: [pick(key, value)], pages: SETTINGS })),
  { name: "saved-quiet-hours-on", steps: [{ change: { sel: 'input[data-quiet="on"]', checked: true } }], pages: SETTINGS },
  { name: "saved-quiet-hours-off", world: QUIET_ON, steps: [{ change: { sel: 'input[data-quiet="on"]', checked: false } }], pages: SETTINGS },
  { name: "saved-quiet-hours-changed", world: QUIET_ON, steps: [{ change: { sel: "#quiet-start", value: "23:30" } }], pages: SETTINGS },
  { name: "saved-level-added", steps: addLevel("95"), pages: SETTINGS },
  { name: "saved-level-removed", steps: [{ click: 'button[data-action="alert-remove"][data-level="80"]' }], pages: SETTINGS },
  { name: "saved-language", world: (w) => { w.state.locale = Object.assign(clone(w.state.locale), { offered: ["en", "fr"] }); },
    steps: [{ change: { sel: "#set-language", value: "fr" } }, press("language-apply")], pages: SETTINGS },
  // a theme card, each accent button (the look's own, by place) and Gates' modes
  ...["nostromo", "night_city", "gates"].map((id) => ({ name: "saved-theme-" + id, steps: [{ click: 'button[data-theme-id="' + id + '"]' }],
    pages: SETTINGS })),
  ...[0, 1, 2, 3, 4, 5, 6].map((i) => ({ name: "saved-accent-" + (i + 1), steps: [{ click: "#set-accents button", nth: i }], pages: SETTINGS })),
  ...["system", "dark", "light"].map((mode) => ({ name: "saved-mode-" + mode, steps: [{ click: 'button[data-mode="' + mode + '"]', optional: true }],
    pages: SETTINGS })),
  // the status line while a change is on its way, and when it was not saved (under the field too, where it has a line)
  { name: "saving", world: (w) => { w.settingsAnswer = "hang"; }, steps: [flip("float_transparent_bg")], pages: SETTINGS },
  { name: "not-saved", world: (w) => { w.settingsAnswer = { status: 400, body: { error: "invalid value for billing_day" } }; },
    steps: [pick("billing_day", "5")], pages: SETTINGS },
  // a reason with capitals of its own (settings.py's _describe)
  { name: "not-saved-capitals", world: (w) => {
    w.settingsAnswer = { status: 400, body: { error: "invalid value for setting 'show_floating': NoneType None" } };
  }, steps: [flip("show_floating")], pages: SETTINGS },
  { name: "not-saved-http", world: (w) => { w.settingsAnswer = { status: 502, body: null }; }, steps: [pick("plan_price_override", "25")],
    pages: SETTINGS },
  { name: "not-saved-lost", world: (w) => { w.settingsAnswer = "fail"; }, steps: [pick("guard_session_cap", "80")], pages: SETTINGS },
  // Refresh now
  { name: "refresh-requested", steps: [press("refresh")], pages: SETTINGS },
  { name: "refresh-failed", world: (w) => { w.refreshAnswer = { status: 500, body: { error: "internal error" } }; }, steps: [press("refresh")],
    pages: SETTINGS },
  { name: "refresh-failed-501", world: (w) => { w.refreshAnswer = { status: 501, body: { error: "refresh is not available" } }; },
    steps: [press("refresh")], pages: SETTINGS },
  { name: "refresh-failed-http", world: (w) => { w.refreshAnswer = { status: 502, body: null }; }, steps: [press("refresh")], pages: SETTINGS },
  { name: "refresh-lost", world: (w) => { w.refreshAnswer = "fail"; }, steps: [press("refresh")], pages: SETTINGS },
  // the lines under a field the page checks itself
  { name: "field-price-negative", steps: [pick("plan_price_override", "-3")], pages: SETTINGS },
  { name: "field-price-high", steps: [pick("plan_price_override", "20000")], pages: SETTINGS },
  { name: "field-cap-high", steps: [pick("guard_session_cap", "101")], pages: SETTINGS },
  { name: "field-cap-zero", steps: [pick("guard_weekly_cap", "0")], pages: SETTINGS },
  { name: "field-stagger", steps: [pick("guard_resume_stagger_s", "700")], pages: SETTINGS },
  { name: "field-quiet-times", world: QUIET_ON, steps: [{ change: { sel: "#quiet-start", value: "" } }], pages: SETTINGS },
  { name: "field-level-bad", steps: addLevel("0"), pages: SETTINGS },
  { name: "field-level-duplicate", steps: addLevel("90"), pages: SETTINGS },
  { name: "field-level-six", world: FIVE_LEVELS, steps: addLevel("95"), pages: SETTINGS },
  { name: "field-level-last", world: settingsAre({ alert_thresholds: [80] }),
    steps: [{ click: 'button[data-action="alert-remove"][data-level="80"]' }], pages: SETTINGS },
  // About: the version and the supporters list
  { name: "about-no-version", world: (w) => { delete w.state.version; }, pages: ABOUT },
  { name: "about-flat", world: (w) => { w.supporters = { supporters: ["Avery Example", "Rowan Sample"], tiers: [], error: null, cached: false }; },
    pages: ABOUT },
  { name: "about-none", world: (w) => { w.supporters = { supporters: [], tiers: [], error: null, cached: false }; }, pages: ABOUT },
  { name: "about-loading", world: (w) => { w.supportersAnswer = "hang"; }, pages: ABOUT },
  // the monitor could not read the list (ui/server.py's _Supporters: an empty list and the reason)
  { name: "about-unavailable", world: (w) => {
    w.supporters = { supporters: [], tiers: [], error: "URLError: <urlopen error timed out>", cached: false };
  }, pages: ABOUT },
  { name: "about-http-500", world: (w) => { w.supportersAnswer = { status: 500, body: { error: "internal error" } }; }, pages: ABOUT },
  { name: "about-http-502", world: (w) => { w.supportersAnswer = { status: 502, body: null }; }, pages: ABOUT },
  { name: "about-lost", world: (w) => { w.supportersAnswer = "fail"; }, pages: ABOUT },
  // the sign-in help (Overview's status banner): each state, the copy buttons and Check again
  { name: "signin-none", world: NO_SIGNIN, pages: HELP },
  { name: "signin-stale", world: STALE, pages: HELP },
  { name: "signin-stale-no-detail", world: both(STALE, (w) => { st(w).status_detail = ""; }), pages: HELP },
  { name: "signin-refused", world: REFUSED, pages: HELP },
  { name: "signin-copy-install", world: NO_SIGNIN, steps: [copy("install")], pages: HELP },
  { name: "signin-copy-start", world: NO_SIGNIN, steps: [copy("start")], pages: HELP },
  { name: "signin-copy-stale", world: STALE, steps: [copy("start")], pages: HELP },
  { name: "signin-copy-refused", world: both(NO_SIGNIN, (w) => { w.clipboard = "refuse"; }), steps: [copy("install")], pages: HELP },
  { name: "signin-copy-throws", world: both(NO_SIGNIN, (w) => { w.clipboard = "throw"; }), steps: [copy("start")], pages: HELP },
  { name: "signin-copy-none", world: both(NO_SIGNIN, (w) => { w.clipboard = "none"; }), steps: [copy("install")], pages: HELP },
  { name: "signin-copy-over", world: NO_SIGNIN, steps: [copy("install"), { advance: 3000 }], pages: HELP },
  { name: "signin-check-busy", world: NO_SIGNIN, steps: [press("check-again")], pages: HELP },
  { name: "signin-check-still", world: NO_SIGNIN, steps: [press("check-again"), { advance: 16000 }], pages: HELP },
  { name: "signin-check-still-stale", world: STALE, steps: [press("check-again"), { advance: 16000 }], pages: HELP },
  { name: "signin-check-still-refused", world: REFUSED, steps: [press("check-again"), { advance: 16000 }], pages: HELP },
  { name: "signin-check-failed", world: both(NO_SIGNIN, (w) => { w.refreshAnswer = { status: 500, body: { error: "internal error" } }; }),
    steps: [press("check-again")], pages: HELP },
  { name: "signin-check-lost", world: both(STALE, (w) => { w.refreshAnswer = "fail"; }), steps: [press("check-again")], pages: HELP },
];

/* A running update (#114): a release on offer that the monitor installs itself (the check's info names it, so a page has one
 * on offer and asks GET /api/update/status), and that route answering one record of a run, as the English scan's update-run
 * passes answer it (tests/english_scan.js: 4.2 of 21.0 MB of 9.9.9; english_left.UPDATE_RUNS names the states). Each page
 * shows what its first ask was answered; nothing is clicked. update-idle: a record with no run. update-carried:S: Settings
 * opened and answered S, then the route stops answering and the view's own page is opened again, so what that page shows of
 * the run was drawn as it opened, before any answer. Recorded into page_words_english_update.json from the code at 70a1783,
 * before #114 drew the run into the update banner. */
const UPDATE_VERSION = "9.9.9";
const UPDATE_URL = "https://github.com/example/example/releases/tag/v9.9.9";
const UPDATE_RUN = { phase: "downloading", version: UPDATE_VERSION, done: 4404020, total: 22020096, age_s: 3, idle_s: 0,
  stalled: false, reason: null, failed_in: null, http_status: null, limit_mb: 512, timeout_s: 60 };
const UPDATE_RUNS = {
  downloading: {}, unknown: { total: null }, connecting: { done: 0, total: null },
  checking: { phase: "checking", done: 22020096 }, starting: { phase: "starting", done: 22020096 },
  restarting: { phase: "restarting", done: 22020096 }, stalled: { stalled: true, idle_s: 16 },
};
const UPDATE_REASONS = ["timeout", "network", "http", "redirect", "too_large", "cut_short", "digest", "rejected", "helper", "local", "error"];
const UPDATE_FAILED_IN = { digest: "checking", helper: "starting" };
const UPDATE_PAGES = ["settings", "overview", "about"];
function updateRecord(state) {
  if (state === "idle") {
    return { ...UPDATE_RUN, phase: "idle", version: null, done: 0, total: null, age_s: 0 };
  }
  if (state.startsWith("failed-")) {
    const code = state.slice("failed-".length);
    return { ...UPDATE_RUN, phase: "failed", reason: code, failed_in: UPDATE_FAILED_IN[code] || "downloading",
      http_status: code === "http" ? 404 : code === "redirect" ? 302 : null };
  }
  return { ...UPDATE_RUN, ...UPDATE_RUNS[state] };
}
function offerUpdate(state) {
  return (w) => {
    w.state.update = { available: true, version: UPDATE_VERSION, url: UPDATE_URL, can_self_update: true, skipped: false,
      info: { version: UPDATE_VERSION, url: UPDATE_URL, can_self_update: true }, skip_version: "" };
    w.updateStatus = updateRecord(state);
  };
}
const UPDATE_STATES = Object.keys(UPDATE_RUNS).concat(UPDATE_REASONS.map((code) => "failed-" + code));
const UPDATE_CASES = [
  ...UPDATE_STATES.map((state) => ({ name: "update-run:" + state, world: offerUpdate(state), pages: UPDATE_PAGES })),
  { name: "update-idle", world: offerUpdate("idle"), pages: UPDATE_PAGES },
  ...["downloading", "failed-network"].map((state) => ({ name: "update-carried:" + state, world: offerUpdate(state),
    steps: [{ open: "settings" }, { updateStatus: "hang" }, { open: true }], pages: ["overview", "about"] })),
];
// What the Settings views of a running update keep besides the page's own parts: the System card, and the run's block in it.
const UPDATE_EXTRA = { settings: [["card:system", 'section[data-card="system"]'], ["block:update", "#set-update-progress"]] };
// The French pass (T3 of #114's plan): the banner on Overview and About, in these looks.
const FRENCH_LOOKS = ["nostromo", "gates-dark"];

/* Python's words (#102): the answers tests/python_words.py makes from every branch of the code that words them, each given
 * to the part of the page that reads it, as the monitor and the app's window give it. Recorded into
 * page_words_english_python.json from the code at ff2fa46 and its answers, before #102 gave them codes. A case of the answers
 * becomes one page case or more (name@variant): an error reply that every route answers alike (a wrong token, the internal
 * error) goes to every reader of one, a statistics error is also read once a report on screen went stale, the odometer is
 * read at each of its comparisons, a breakdown also with its folded row among the twelve its chart shows. A case the page
 * never gets (the uninstaller's, the save dialog's labels, the routes no page asks, the host check, which the page's own
 * requests always pass) has none. Each view keeps the regions that show the words (keep: names, or a prefix and "*"). */
const PY_CARDS = { settings: "*", about: "*", overview: "*", limits: "*", cost: "*", efficiency: "*", history: "*" };
const PY_OFFERED = { available: true, version: "9.9.9", url: "https://github.com/example/example/releases/tag/v9.9.9", can_self_update: false,
  skipped: false, info: null, skip_version: "" };
// each update button, on Settings and in the banner
const PY_UPDATE_BUTTONS = { check: { settings: "check-update" }, apply: { settings: "install-update", overview: "update-now" },
  skip: { settings: "skip-update", overview: "update-skip" } };
const pyClick = (action) => ({ click: 'button[data-action="' + action + '"]' });
function pyUpdate(op, reply) {
  const buttons = PY_UPDATE_BUTTONS[op];
  const byPage = {};
  Object.keys(buttons).forEach((page) => { byPage[page] = [pyClick(buttons[page])]; });
  return { world: (w) => { w.python = true; w.state.update = clone(PY_OFFERED); w.updateAnswers[op] = reply; }, steps: [{ byPage }],
    pages: Object.keys(buttons), keep: { settings: ["card:system"], overview: ["top:update"] } };
}
// The readers of an error reply, by its route: the world that answers it, what is pressed, the pages and what each keeps.
// A list: more than one view of the same reply (variant names after "@").
const PYTHON_READERS = {
  "POST /api/settings": (reply) => [["", { world: both(formsWorld, (w) => { w.settingsAnswer = reply; }), steps: [pick("billing_day", "5")],
    pages: SETTINGS, keep: { settings: ["top:set-status", "card:data-plan"] } }]],
  "POST /api/refresh": (reply) => [["", { world: both(formsWorld, (w) => { w.refreshAnswer = reply; }), steps: [press("refresh")],
    pages: SETTINGS, keep: { settings: ["top:set-status"] } }]],
  "POST /api/guard/resume": (reply) => [["", { world: both(formsWorld, guardIs(holding([SESSION_OVER]), { waiting: [waiterOf(0)] }),
    (w) => { w.resumeAnswer = reply; }), steps: [press("guard-resume")], pages: SETTINGS, keep: { settings: ["card:guard", "top:set-status"] } }]],
  "POST /api/guard/setup": (reply, name) => [["", { world: both(formsWorld, (w) => { w.setupAnswer = reply; }),
    steps: [press(/-remove-/.test(name) ? "guard-remove" : "guard-install")], pages: SETTINGS, keep: { settings: ["card:guard"] } }]],
  "POST /api/update/check": (reply) => [["", pyUpdate("check", reply)]],
  "POST /api/update/apply": (reply) => [["", pyUpdate("apply", reply)]],
  "POST /api/update/skip": (reply) => [["", pyUpdate("skip", reply)]],
  // every report fails as the page opens; and once the reports on screen went stale (their refresh failed: banner.stats.old_line)
  "GET /api/analytics": (reply) => [
    ["", { world: (w) => allReports(w, reply), pages: STAT_PAGES, keep: { overview: ["top:*"], limits: ["top:*", "card:limit-*"] } }],
    ["stale", { steps: [{ reports: reply }, { advance: 125000 }], pages: ["overview"], keep: { overview: ["top:*"] } }]],
  "GET /api/export": (reply) => [["", { world: (w) => { w.exportAnswer = reply; }, steps: [{ click: 'button[data-format="csv"]' }],
    pages: ["history"], keep: { history: ["card:export"] } }]],
  "GET /api/supporters": (reply) => [["", { world: both(formsWorld, (w) => { w.supportersAnswer = reply; }), pages: ABOUT,
    keep: { about: ["card:about-supporters"] } }]],
};
// What an error that every route answers alike is read by: each reader above (the update buttons once each).
const PY_EVERY_ROUTE = ["POST /api/settings", "POST /api/refresh", "POST /api/guard/resume", "POST /api/guard/setup", "POST /api/update/check",
  "POST /api/update/apply", "POST /api/update/skip", "GET /api/analytics", "GET /api/export", "GET /api/supporters"];
// A breakdown's chart shows its first twelve rows (breakdownList), so Python's folded row (its sixteenth) is not on screen
// with all of them: "folded" gives the page the first eleven rows and the folded one.
const pyFolded = (rows) => rows.slice(0, 11).concat(rows.slice(-1));
const PY_REPORTS = {
  by_folder: (rows) => [rows, pyFolded(rows)].map((given, i) => [i ? "folded" : "", { world: (w) => { w.reports.cost.breakdowns.by_folder = clone(given); },
    pages: ["cost"], keep: { cost: ["card:by-folder"] } }]),
  by_project: (rows) => [rows, pyFolded(rows)].map((given, i) => [i ? "folded" : "", { world: (w) => { w.reports.cost.breakdowns.by_project = clone(given); },
    steps: [seg("folder-mode", "launch")], pages: ["cost"], keep: { cost: ["card:by-folder"] } }]),
  effort: (rows) => [["", { world: (w) => { w.reports.efficiency.effort = clone(rows); }, pages: ["efficiency"], keep: { efficiency: ["card:effort"] } }]],
  comparisons: (rows) => rows.map((_row, i) => [i ? String(i) : "", { world: (w) => { w.reports.history.odometer.comparisons = clone(rows); },
    steps: i ? [{ click: 'button[data-cmp="' + i + '"]' }] : [], pages: ["history"], keep: { history: ["card:odometer"] } }]),
};

/* Each answer of tests/python_words.py as the page cases that read it: [variant, {world, steps, pages, keep, bridge, chrome}]. */
function pythonViews(c) {
  const a = c.answer;
  const reply = c.kind === "http" ? { status: c.status, body: a } : null;
  switch (c.kind) {
    case "setup-status":
      return [["", { world: both(formsWorld, (w) => { w.guard.setup = clone(a); }), pages: SETTINGS, keep: { settings: ["card:guard"] } }]];
    case "setup":
      return [["", { world: both(formsWorld, (w) => { w.setupResult = clone(a); }), steps: [press(c.action === "remove" ? "guard-remove" : "guard-install")],
        pages: SETTINGS, keep: { settings: ["card:guard"] } }]];
    case "http":
      if (c.route === "*") {
        // the host check never refuses the page (it asks its own address): only the token's and the internal error
        return c.status === 403 ? [] : PY_EVERY_ROUTE.map((route) => PYTHON_READERS[route](reply, c.name).map(([variant, view]) =>
          [route.split(" ")[1].replace(/^\/api\//, "").replace(/\//g, "-") + (variant ? "-" + variant : ""), view])).flat();
      }
      return PYTHON_READERS[c.route] ? PYTHON_READERS[c.route](reply, c.name) : [];
    case "export":
      return [["", { bridge: a, steps: [{ click: 'button[data-format="' + (c.fmt === "json" ? "json" : "csv") + '"]' }], pages: ["history"],
        keep: { history: ["card:export"] } }]];
    case "detail":
      return [["", { world: (w) => {
        const s = st(w);
        Object.assign(s, { status: a.status, status_detail: a.status_detail, detail: clone(a.detail), signin_refused: a.signin_refused });
        if (a.status === "no_credentials") { s.usage.limits = []; s.usage.breakdown = []; s.plan = null; }      // as status-no-credentials
      }, pages: ["overview"], keep: { overview: ["top:*"] } }]];
    case "supporters":
      return [["", { world: both(formsWorld, (w) => { w.supporters = clone(a); }), pages: ABOUT, keep: { about: ["card:about-supporters"] } }]];
    case "themes":
      return [["", { world: (w) => { w.themes = clone(a.themes); }, pages: SETTINGS, chrome: true, keep: { settings: ["chrome:nav", "card:theme"] } }]];
    case "report":
      return PY_REPORTS[c.part](a);
    case "over":
      return [["", { world: both(formsWorld, guardIs(clone(a))), pages: SETTINGS, keep: { settings: ["card:guard"] } }]];
    default:
      return [];       // the uninstaller's results and the save dialog's labels: no page reads them
  }
}

/* The page cases of the answers file: name (the answer's, then "@" and the variant), from (the answer's name), pages, keep, and
 * what runPython needs (world, steps, bridge, chrome). */
function pythonCases(file) {
  const answers = JSON.parse(fs.readFileSync(file, "utf8"));
  if (answers.now !== INPUTS.now.replace("Z", "+00:00")) {
    throw new Error("the answers were made at " + answers.now + ", not at the page's moment " + INPUTS.now);
  }
  const cases = [];
  answers.cases.forEach((c) => {
    pythonViews(c).forEach(([variant, view]) => {
      cases.push(Object.assign({ name: c.name + (variant ? "@" + variant : ""), from: c.name }, view));
    });
  });
  return cases;
}

// ── the page ─────────────────────────────────────────────────────────────────────

// read with LF endings: a checkout may have CRLF, and the page does not depend on it
const read = (name) => fs.readFileSync(path.join(webui, name), "utf8").replace(/\r\n/g, "\n");
const SCRIPTS = {};
const script = (name) => (SCRIPTS[name] = SCRIPTS[name] || new vm.Script(read(name), { filename: name }));
const EN_CATALOG = (() => {
  const data = JSON.parse(read(path.join("i18n", "en.json")));
  const fallback = {};
  Object.keys(data).filter((k) => !k.startsWith("_")).forEach((k) => { fallback[k] = data[k]; });
  return { language: "en", strings: {}, fallback };
})();
// --chart-pips as each theme's sheet sets it on :root (the page reads it with getComputedStyle; charts.js draws pips by it).
const PIPS = {};
for (const theme of ["nostromo", "night_city", "gates"]) {
  const m = /--chart-pips:\s*([^;]+);/.exec(read(path.join("themes", theme + ".css")));
  PIPS[theme] = m ? m[1].trim() : "";
}

function themeView(w, look) {
  const theme = w.themes.filter((t) => t.id === look.theme)[0];
  const variant = theme.variants.filter((v) => v.id === look.variant)[0];
  return { id: theme.id, name: theme.name, variant: variant.id, variant_name: variant.name, mode: variant.mode, css_vars: {}, assets: theme.assets };
}

/* index.html as ui/server.py serves it in English: the token, the locale, and the theme on <html> and the stylesheet link. */
function shell(w, look) {
  const view = w.state.theme;
  const scheme = view.mode === "light" ? "light" : "dark";
  return read("index.html")
    .replace(/(<meta name="monitor-token" content=")[^"]*(")/, "$1page-words$2")
    .replace(/(<meta name="monitor-locale" content=")[^"]*(")/, (all, a, b) => a + JSON.stringify(w.state.locale).replace(/"/g, "&quot;") + b)
    .replace(/<html\b[^>]*>/, (tag) => tag.replace(/\s(data-theme|data-variant|style)="[^"]*"/g, "").slice(0, -1) +
      ' data-theme="' + look.theme + '" data-variant="' + look.variant + '" style="color-scheme:' + scheme + '">')
    .replace(/(<meta name="color-scheme" content=")[^"]*(")/, "$1" + scheme + "$2")
    .replace(/<link id="theme-css"[^>]*>/, '<link id="theme-css" rel="stylesheet" href="/static/themes/' + look.theme + '.css" data-theme="' + look.theme + '">');
}

function response(status, body, etag, disposition) {
  const text = body === null || body === undefined ? "" : typeof body === "string" ? body : JSON.stringify(body);
  const headers = { etag: etag || null, "content-disposition": disposition || null };
  return { status, ok: status >= 200 && status < 300, headers: { get: (name) => headers[name.toLowerCase()] || null },
    text: () => Promise.resolve(text), json: () => Promise.resolve(JSON.parse(text)),
    // the file a download hands the browser: blob-fail's body cannot be read (an error with no message of its own)
    blob: () => (body === "blob-fail" ? Promise.reject(new Error("")) : Promise.resolve({ size: text.length, type: "text/plain" })) };
}

/* What the small server answers a request: a promise of a response, a rejected one, or one never settled. The state carries
 * an ETag and an unchanged one is answered 304, as ui/server.py does. */
function answer(w, url, method, headers, body) {
  const route = url.pathname;
  const give = (spec, body) => {
    if (spec === "hang") { return new Promise(() => {}); }
    if (spec === "fail") { return Promise.reject(new TypeError("Failed to fetch")); }
    if (spec && spec.status) { return Promise.resolve(response(spec.status, spec.body)); }
    return Promise.resolve(response(200, body));
  };
  if (route === "/api/state") {
    const etag = '"' + JSON.stringify(w.state).length + "-" + w.serial + '"';
    if (w.stateAnswer === undefined && headers && headers["If-None-Match"] === etag) {
      return Promise.resolve(response(304, null, etag));
    }
    return w.stateAnswer === undefined ? Promise.resolve(response(200, w.state, etag)) : give(w.stateAnswer, w.state);
  }
  if (route === "/api/themes") {
    return give(w.themesAnswer, { themes: w.themes });
  }
  if (route.startsWith("/api/analytics/")) {
    const name = route.slice("/api/analytics/".length);
    return give(w.answers[name], w.reports[name]);
  }
  if (route === "/api/refresh" && method === "POST") {
    return give(w.refreshAnswer, { ok: true });
  }
  if (w.forms && route === "/api/guard") {
    return give(w.guardAnswer, w.guard);
  }
  if (w.forms && route === "/api/guard/resume" && method === "POST") {
    return give(w.resumeAnswer, { ok: true });
  }
  if (w.forms && route === "/api/guard/setup" && method === "POST") {
    return give(w.setupAnswer, w.setupResult);
  }
  if (w.forms && route === "/api/supporters") {
    return give(w.supportersAnswer, w.supporters);
  }
  if (w.forms && route === "/api/settings" && method === "POST") {
    if (w.settingsAnswer !== undefined) { return give(w.settingsAnswer); }
    // as ui/server.py: what was applied, and the settings with it; the next state carries them too (a new ETag)
    const patch = JSON.parse(body);
    Object.assign(w.state.settings, patch);
    w.serial += 1;
    return give(undefined, { ok: true, applied: patch, settings: clone(w.state.settings) });
  }
  if (w.python && route.startsWith("/api/update/") && method === "POST") {
    return give(w.updateAnswers[route.slice("/api/update/".length)], { ok: true, result: {} });
  }
  if (route === "/api/update/status" && w.updateStatus !== undefined) {
    return w.updateStatus === "hang" ? new Promise(() => {}) : Promise.resolve(response(200, w.updateStatus));
  }
  if (route === "/api/export") {
    // the monitor's daily totals as a file (ui/server.py names it by the local day)
    const fmt = url.searchParams.get("format");
    const spec = w.exportAnswer;
    if (spec === "unnamed") { return Promise.resolve(response(200, "date,requests\n")); }
    if (spec === "blob-fail") { return Promise.resolve(response(200, "blob-fail", null, 'attachment; filename="claude-usage-daily-2026-10-21.' + fmt + '"')); }
    if (spec !== undefined) { return give(spec); }
    return Promise.resolve(response(200, "date,requests\n", null, 'attachment; filename="claude-usage-daily-2026-10-21.' + fmt + '"'));
  }
  return Promise.resolve(response(404, { error: "not found" }));
}

// A French page whose catalog has none of the page's words yet: every one of them is English's, marked lang="en".
const FRENCH = { setting: "fr", language: "fr", system: "fr", format: "fr-FR", clock: 24, offered: ["en", "fr"] };
const FRENCH_CATALOG = { language: "fr", strings: {}, fallback: EN_CATALOG.fallback };

/* A fresh page for one case in one look. opts.lang "fr": the French page above. opts.motion: motion.js and every theme script
 * run too, and each theme's entrance (its FX.director settings) is kept in box.__directors, by theme. opts.moving (with
 * opts.motion): motion is not reduced, so the look's boot plays (#101's boots; play() moves the clock). opts.requests: a list
 * that gets every request the page makes, as [ms since the page opened, "METHOD /path?query"]. opts.noGates: gates.js is held
 * back, so Gates shows what the page stores (#100's critic 4). opts.page: a page in another language, { locale, catalog } (the
 * locale meta's value and the catalog the page loads: --boots --catalog). */
function load(w, look, problems, opts) {
  opts = opts || {};
  if (opts.lang === "fr") { w.state.locale = clone(FRENCH); }
  if (opts.page) { w.state.locale = clone(opts.page.locale); }
  let html = shell(w, look);
  if (opts.lang === "fr") { html = html.replace('<html lang="en"', '<html lang="fr"'); }
  if (opts.page) { html = html.replace('<html lang="en"', '<html lang="' + opts.page.locale.language + '"'); }
  const doc = D.createDocument(html, { width: WIDTH, report: (e) => problems.push("a listener threw: " + describe(e)) });
  const clock = { now: NOW };
  const timers = [];
  let timerId = 0;
  const box = {
    console: {
      log() {}, info() {}, debug() {},
      warn: (...a) => problems.push("console.warn: " + a.map(String).join(" ")),
      error: (...a) => problems.push("console.error: " + a.map((x) => (x && x.stack) || String(x)).join(" ")),
    },
    document: doc, Event: D.Event, CustomEvent: D.CustomEvent, MutationObserver: D.MutationObserver, NodeFilter: D.NodeFilter,
    WeakRef, name: "",
    location: { href: "http://127.0.0.1:1/#overview", origin: "http://127.0.0.1:1", protocol: "http:", host: "127.0.0.1:1", pathname: "/",
      search: "", hash: "#overview", reload: () => problems.push("the page reloaded"), assign() {}, replace() {} },
    history: { replaceState: (_s, _t, url) => { if (typeof url === "string" && url[0] === "#") { box.location.hash = url; } }, pushState() {} },
    navigator: { userAgent: "node (tests/page_words.js)", language: "en-US", clipboard: clipboardOf(w.clipboard) },
    // with the motion layer, motion is reduced: the clock stands still, so a boot or an entrance would never end; the
    // directors are made either way (opts.moving: not reduced, for the boots, whose clock play() moves)
    matchMedia: (media) => ({ media, matches: !!opts.motion && !opts.moving && /prefers-reduced-motion:\s*reduce/.test(media),
      addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} }),
    performance: { now: () => clock.now - NOW },
    getComputedStyle: () => ({ getPropertyValue: (name) => (name === "--chart-pips" ? PIPS[doc.documentElement.getAttribute("data-theme")] || "" : "") }),
    requestAnimationFrame: (fn) => { timers.push({ id: ++timerId, at: clock.now, fn, frame: true }); return timerId; },
    cancelAnimationFrame: (id) => { drop(id); },
    setTimeout: (fn, ms) => { timers.push({ id: ++timerId, at: clock.now + Math.max(0, Number(ms) || 0), fn }); return timerId; },
    clearTimeout: (id) => { drop(id); },
    setInterval: (fn, ms) => { timers.push({ id: ++timerId, at: clock.now + Number(ms), fn, every: Number(ms) }); return timerId; },
    clearInterval: (id) => { drop(id); },
    open: () => null, scrollTo() {}, focus() {},
    // a download's link to the file (downloadExport, #99's export line)
    URL: { createObjectURL: () => "blob:page-words", revokeObjectURL() {} },
  };
  function drop(id) {
    const at = timers.findIndex((t) => t.id === id);
    if (at >= 0) { timers.splice(at, 1); }
  }
  Object.setPrototypeOf(box, D.Target.prototype);
  box.window = box;
  box.self = box;
  doc.defaultView = box;
  box.fetch = (url, options) => {
    const where = new URL(String(url), box.location.href);
    const method = String((options && options.method) || "GET").toUpperCase();
    if (opts.requests) { opts.requests.push([clock.now - NOW, method + " " + where.pathname + where.search]); }
    return answer(w, where, method, options && options.headers, options && options.body);
  };
  vm.createContext(box);
  vm.runInContext("(function (clock) { var Real = Date;" +
    " class Still extends Real { constructor(...a) { super(...(a.length ? a : [clock.now])); } static now() { return clock.now; } }" +
    " globalThis.Date = Still; })", box, { filename: "still-clock.js" })(clock);
  // A theme script app.js adds (themes/<id>.js) loads as in a browser: gates.js runs (its rewording is part of what Gates
  // shows); the others only report that they loaded (they move and decorate the page, which the record does not read).
  const head = doc.head;
  const append = head.appendChild.bind(head);
  head.appendChild = (node) => {
    const added = append(node);
    if (node.localName === "script") {
      Promise.resolve().then(() => {
        const src = String(node.src || node.getAttribute("src") || "");         // app.js sets script.src
        try {
          const theme = /\/themes\/([a-z_]+)\.js$/.exec(src);
          if (theme && ((theme[1] === "gates" && !opts.noGates) || opts.motion)) { script("themes/" + theme[1] + ".js").runInContext(box); }
          if (typeof node.onload === "function") { node.onload(); }
        } catch (e) {
          problems.push(src + " threw: " + describe(e));
        }
      });
    }
    return added;
  };
  box.MonitorI18n = opts.page ? opts.page.catalog : opts.lang === "fr" ? FRENCH_CATALOG : EN_CATALOG;
  script("formats.js").runInContext(box);
  if (opts.motion) {
    script("motion.js").runInContext(box);
    const FX = box.USAGE_MONITOR_FX;
    const director = FX.director;
    box.__directors = {};
    FX.director = (config) => { box.__directors[config.id] = config; return director(config); };
  }
  for (const name of ["charts.js", "app.js"]) {
    script(name).runInContext(box);
  }
  return { doc, box, clock, timers, world: w, look };
}

const describe = (e) => String((e && e.stack) || e).split("\n").slice(0, 3).join(" | ");

/* The clipboard a world's page gets: one that takes the text (undefined), refuses it, throws, or none at all. */
function clipboardOf(kind) {
  if (kind === "none") { return undefined; }
  if (kind === "refuse") { return { writeText: () => Promise.reject(new Error("Write permission denied.")) }; }
  if (kind === "throw") { return { writeText: () => { throw new Error("Document is not focused."); } }; }
  return { writeText: () => Promise.resolve() };
}

async function settle(view) {
  for (let idle = 0, round = 0; idle < 3; round++) {
    if (round > 5000) {
      throw new Error("the page did not settle");
    }
    await new Promise((resolve) => setImmediate(resolve));
    const due = view.timers.filter((t) => t.frame);
    due.forEach((t) => { view.timers.splice(view.timers.indexOf(t), 1); t.fn(view.clock.now); });
    idle = due.length ? 0 : idle + 1;
  }
}

/* Moves the clock on by ms, firing each timer as it falls due (in order), and lets the page settle after each. */
async function advance(view, ms) {
  const end = view.clock.now + ms;
  for (;;) {
    const next = view.timers.filter((t) => !t.frame && t.at <= end).sort((a, b) => a.at - b.at || a.id - b.id)[0];
    if (!next) { break; }
    view.clock.now = Math.max(view.clock.now, next.at);
    if (next.every) { next.at += next.every; } else { view.timers.splice(view.timers.indexOf(next), 1); }
    next.fn();
    await settle(view);
  }
  view.clock.now = end;
  await settle(view);
}

/* One step of a case: another answer from the small server, a field's value set (fill), a change the page hears (change: a
 * value, or checked; "flip" turns a switch the other way), a click (nth: the nth of the elements the selector finds, counted
 * round when there are fewer; optional: nothing when there is none), and time moved on. open: a page from the menu (true:
 * the view's own page); updateStatus: what the update status route answers from now on (#114); byPage: the steps of the
 * view's own page, by page (#102: a button on Settings, another in the banner). */
async function step(view, s, page) {
  if (s.state !== undefined) { view.world.stateAnswer = s.state; }
  if (s.reports !== undefined) { allReports(view.world, s.reports); }
  if (s.answers !== undefined) { Object.assign(view.world.answers, s.answers); }
  if (s.updateStatus !== undefined) { view.world.updateStatus = s.updateStatus; }
  if (s.byPage) {
    for (const t of s.byPage[page] || []) { await step(view, t, page); }
  }
  if (s.open) { await open(view, s.open === true ? page : s.open); }
  if (s.fill) { found(view, s.fill.sel).value = s.fill.value; }
  if (s.change) {
    const el = found(view, s.change.sel);
    if (s.change.checked === undefined) { el.value = s.change.value; } else { el.checked = s.change.checked === "flip" ? !el.checked : s.change.checked; }
    el.dispatchEvent(new D.Event("change", { bubbles: true }));
    await settle(view);
  }
  if (s.click && s.nth === undefined && !s.optional) { view.doc.querySelector(s.click).click(); await settle(view); }
  if (s.click && (s.nth !== undefined || s.optional)) {
    const all = view.doc.querySelectorAll(s.click);
    if (!all.length && !s.optional) { throw new Error("nothing matches " + s.click); }
    if (all.length) { all[(s.nth || 0) % all.length].click(); }
    await settle(view);
  }
  if (s.advance) { await advance(view, s.advance); }
}

function found(view, sel) {
  const el = view.doc.querySelector(sel);
  if (!el) { throw new Error("nothing matches " + sel); }
  return el;
}

async function open(view, key) {
  if (view.box.location.hash !== "#" + key) {
    view.box.location.hash = "#" + key;
    view.box._fire(new D.Event("hashchange"), (e) => { throw e; });
    await settle(view);
  }
}

// ── reading what is drawn ────────────────────────────────────────────────────────

const RULES = {};
const rulesOf = (theme) => (RULES[theme] = RULES[theme] || CSS_CASE.caseRules(webui, theme));

/* The text of root as drawn in the look (each text node in its element's case) and its attributes people read. The
 * Overview's sub-tabs (#126, .nm-subtabs in its heading) are read apart (subTabsOf): the records were made before them, and
 * their region is the heading and the sentence alone, as it was; the row's words are held to the catalog by test_webui.py. */
function region(root, rules, memo) {
  let text = "";
  const attrs = [];
  const walk = (node) => {
    if (node.nodeType === 3) {
      const host = node.parentNode;
      text += CSS_CASE.shownIn(node.data, host && host.nodeType === 1 ? CSS_CASE.caseOf(host, rules, memo).value : "none");
      return;
    }
    if (node.nodeType !== 1 || node.localName === "script" || node.localName === "style" || (node !== root && node.classList.contains("nm-subtabs"))) {
      return;
    }
    TEXT_ATTRS.forEach((name) => { if (node.hasAttribute(name)) { attrs.push([name, node.getAttribute(name)]); } });
    node.childNodes.forEach(walk);
  };
  walk(root);
  return { text, attrs };
}

/* An element's markup (innerHTML) without the Overview's sub-tabs (#126), which the records were made before (region). */
function withoutSubTabs(el) {
  let html = el.innerHTML;
  el.children.forEach((c) => { if (c.classList.contains("nm-subtabs")) { html = html.replace(c.outerHTML, ""); } });
  return html;
}

/* The Overview's sub-tabs (#126) in a view, read as region reads a region (their words as drawn, their names), or null. */
function subTabsOf(view, rules, memo) {
  const main = view.doc.getElementById("main");
  let row = null;
  main.children.forEach((el) => { if (el.classList.contains("nm-head")) { el.children.forEach((c) => { if (c.classList.contains("nm-subtabs")) { row = c; } }); } });
  return row ? region(row, rules, memo) : null;
}

/* The page's parts in #main by the keys app.js gives them, or for the two form pages (Settings, About) by their place. cards:
 * the cards each page keeps (KEPT_CARDS, or the statistics record's STATS_CARDS, or the forms record's FORMS_CARDS, which
 * keeps the form pages' cards by their data-card). extra: more regions by page, each [name, selector] in #main, after those
 * (#114's UPDATE_EXTRA). */
function mainParts(doc, page, cards, extra) {
  const main = doc.getElementById("main");
  const parts = [];
  const kept = (cards || KEPT_CARDS)[page];
  main.children.forEach((el) => {
    if (el.__key === "grid") {
      el.children.forEach((c) => { if (kept === "*" || (kept && kept.indexOf(c.__key) >= 0)) { parts.push(["card:" + c.__key, c]); } });
    } else if (kept && !el.__key && el.classList.contains("nm-pgrid")) {
      el.children.forEach((c) => {
        const card = c.getAttribute("data-card");
        if (card && (kept === "*" || kept.indexOf(card) >= 0)) { parts.push(["card:" + card, c]); }
      });
    } else if (el.__key) {
      parts.push(["top:" + el.__key, el]);
    } else if (!el.classList.contains("nm-pgrid") && !el.classList.contains("nm-grid")) {
      parts.push(["top:" + (el.classList.contains("nm-head") ? "head" : el.id || el.className), el]);
    }
  });
  ((extra || {})[page] || []).forEach(([name, sel]) => {
    const el = main.querySelector(sel);
    if (el) { parts.push([name, el]); }
  });
  return parts;
}

function readView(view, page, withChrome, cards, extra) {
  const rules = rulesOf(view.look.theme);
  const memo = new Map();
  const out = {};
  if (withChrome) {
    CHROME.forEach(([name, sel]) => { out["chrome:" + name] = region(view.doc.querySelector(sel), rules, memo); });
  }
  mainParts(view.doc, page, cards, extra).forEach(([name, el]) => { out[name] = region(el, rules, memo); });
  return out;
}

/* Gates before its first state: the same view once gates.js has run over it (it comes with the state's theme in the app). */
async function gatesOver(view, page, withChrome, cards, extra) {
  script("themes/gates.js").runInContext(view.box);
  view.box.USAGE_MONITOR_THEME_FX.gates.start();
  await settle(view);
  return readView(view, page, withChrome, cards, extra);
}

/* The save dialog of the app's window (pywebview's js_api), answering save_export as a case's bridge says. */
function bridgeOf(answer) {
  return { api: { save_export: () => {
    if (answer === "hang") { return new Promise(() => {}); }
    if (answer === "throw") { throw new Error("the window is closing"); }
    if (answer === "reject") { return Promise.reject(new Error("the window is closing")); }
    return Promise.resolve(answer);
  } } };
}

/* Each case in each look, each of its pages a fresh page. opts.cards: the cards each page keeps (KEPT_CARDS by default);
 * opts.chrome: whether a case's first page gives the header and the sidebar too (#98's records; the statistics record leaves
 * them to those); opts.requests: each view's requests too (load's opts.requests); opts.world: what every case's world starts
 * from, before the case's own (the forms record's formsWorld); opts.looks: the looks to read (all by default); opts.noGates: Gates
 * with gates.js held back (load's opts.noGates), read once; opts.extra: more regions by page (mainParts). */
async function run(cases, opts) {
  opts = opts || {};
  const withChrome = opts.chrome !== false;
  const views = {};
  const problems = [];
  const marked = [];
  const requests = {};
  const subtabs = {};
  for (const c of cases) {
    for (const look of opts.looks || LOOKS) {
      for (const [i, page] of c.pages.entries()) {
        // a fresh page for every page of a case, so what one page left behind never colours the next (and Gates before
        // its first state is read twice, before and after gates.js)
        const w = world();
        w.state.theme = themeView(w, look);
        Object.assign(w.state.settings, { theme_id: look.theme, theme_variant: look.variant });
        if (opts.world) { opts.world(w); }
        if (c.world) { c.world(w); }
        const seen = [];
        const key = c.name + "|" + look.name + "|" + page;
        const view = opts.requests ? load(w, look, seen, { requests: (requests[key] = []) }) : load(w, look, seen, { noGates: !!opts.noGates });
        await settle(view);
        await open(view, page);
        if (Object.prototype.hasOwnProperty.call(c, "bridge")) { view.box.pywebview = bridgeOf(c.bridge); }
        for (const s of c.steps || []) { await step(view, s, page); }
        const shown = readView(view, page, withChrome && i === 0, opts.cards, opts.extra);
        if (look.theme === "gates" && !view.box.USAGE_MONITOR_THEME_FX && !opts.noGates) {
          const after = await gatesOver(view, page, withChrome && i === 0, opts.cards, opts.extra);
          Object.keys(shown).forEach((name) => { shown[name].gates = after[name] ? after[name].text : null; });
        }
        views[key] = shown;
        const row = subTabsOf(view, rulesOf(look.theme), new Map());
        if (row) { subtabs[key] = row; }
        // a card holding an element marked translate (a name's span): English's cards had none before #98
        mainParts(view.doc, page, opts.cards).forEach(([name, el]) => {
          if (name.startsWith("card:") && el.querySelectorAll("*").some((d) => d.hasAttribute("translate"))) { marked.push(key + " " + name); }
        });
        seen.forEach((p) => problems.push(key + ": " + p));
      }
    }
  }
  return { views, problems, marked, requests, subtabs };
}

// The markup kept of a region whose words from Python sit in parts of it: the guard card's live status and its setup block (its
// form is #100's, with no word of Python's).
const PY_MARKUP = { "card:guard": ["#guard-live", "#guard-setup"] };

/* #102's cases (pythonCases) in each look, each of a case's pages a fresh page, as run() reads them: each region the case keeps
 * gives its text and attributes as drawn, and its markup (innerHTML: elements, classes, lang and translate marks; PY_MARKUP's
 * parts, joined by a line end) in html. Every view has its state, so gates' views are after gates.js (a view where it has not run
 * is a problem). */
async function runPython(cases) {
  const views = {};
  const html = {};
  const problems = [];
  const kept = (keep, name) => keep.some((k) => (k.endsWith("*") ? name.startsWith(k.slice(0, -1)) : name === k));
  for (const c of cases) {
    for (const look of LOOKS) {
      for (const page of c.pages) {
        const w = world();
        w.state.theme = themeView(w, look);
        Object.assign(w.state.settings, { theme_id: look.theme, theme_variant: look.variant });
        if (c.world) { c.world(w); }
        const seen = [];
        const key = c.name + "|" + look.name + "|" + page;
        const view = load(w, look, seen, {});
        await settle(view);
        await open(view, page);
        if (Object.prototype.hasOwnProperty.call(c, "bridge")) { view.box.pywebview = bridgeOf(c.bridge); }
        for (const s of c.steps || []) { await step(view, s, page); }
        if (look.theme === "gates" && !view.box.USAGE_MONITOR_THEME_FX) { seen.push("gates.js has not run"); }
        const rules = rulesOf(look.theme);
        const memo = new Map();
        const parts = (c.chrome ? CHROME.map(([name, sel]) => ["chrome:" + name, view.doc.querySelector(sel)]) : [])
          .concat(mainParts(view.doc, page, PY_CARDS)).filter(([name]) => kept(c.keep[page], name));
        if (!parts.length) { seen.push("no region kept"); }
        views[key] = {};
        html[key] = {};
        parts.forEach(([name, el]) => {
          views[key][name] = region(el, rules, memo);
          html[key][name] = PY_MARKUP[name] ? PY_MARKUP[name].map((sel) => el.querySelector(sel).innerHTML).join("\n") : withoutSubTabs(el);
        });
        seen.forEach((p) => problems.push(key + ": " + p));
      }
    }
  }
  return { views, html, problems };
}

/* The record: every distinct text once, each view's regions as [text, attributes] indexes. */
function pack(views) {
  const strings = [];
  const index = new Map();
  const ref = (value) => {
    const text = typeof value === "string" ? value : JSON.stringify(value);
    if (!index.has(text)) { index.set(text, strings.length); strings.push(text); }
    return index.get(text);
  };
  const packed = {};
  Object.keys(views).forEach((key) => {
    packed[key] = {};
    Object.keys(views[key]).forEach((name) => {
      const r = views[key][name];
      packed[key][name] = r.gates === undefined ? [ref(r.text), ref(r.attrs)] : [ref(r.text), ref(r.attrs), r.gates === null ? null : ref(r.gates)];
    });
  });
  return { strings, views: packed };
}

/* The record as JSON with one case, string or view a line, so a change reads as a diff of the lines it touches. */
function format(record) {
  const list = (items) => items.map((item, i) => "  " + item + (i < items.length - 1 ? "," : "")).join("\n");
  return "{\n" +
    ' "_about": ' + JSON.stringify(record._about) + ",\n" +
    ' "looks": ' + JSON.stringify(record.looks) + ",\n" +
    ' "cases": [\n' + list(record.cases.map((c) => JSON.stringify(c))) + "\n ],\n" +
    ' "strings": [\n' + list(record.strings.map((s) => JSON.stringify(s))) + "\n ],\n" +
    ' "views": {\n' + list(Object.keys(record.views).map((k) => JSON.stringify(k) + ": " + JSON.stringify(record.views[k]))) + "\n }\n}\n";
}

/* #102's record: pack()'s views, and each view's regions' markup as indexes into the same strings (html), with one case,
 * string or view a line as format() writes them. */
function packPython(views, html) {
  const packed = pack(views);
  const index = new Map(packed.strings.map((text, i) => [text, i]));
  const ref = (text) => {
    if (!index.has(text)) { index.set(text, packed.strings.length); packed.strings.push(text); }
    return index.get(text);
  };
  const marks = {};
  Object.keys(html).forEach((key) => {
    marks[key] = {};
    Object.keys(html[key]).forEach((name) => { marks[key][name] = ref(html[key][name]); });
  });
  return { strings: packed.strings, views: packed.views, html: marks };
}

function formatPython(record) {
  const list = (items) => items.map((item, i) => "  " + item + (i < items.length - 1 ? "," : "")).join("\n");
  return format(record).replace(/\n }\n}\n$/, "\n },\n" +
    ' "html": {\n' + list(Object.keys(record.html).map((k) => JSON.stringify(k) + ": " + JSON.stringify(record.html[k]))) + "\n }\n}\n");
}

// ── the header before the first state, and the themes' entrances (beside the record, not in it) ─────────────────────

/* The header and the health box before the monitor has answered (#98's critic 10, 11 and 17), in each look: as the page
 * opens, after its first 1 s tick, and after a first poll that failed; and the shell's own words, in index.html. */
async function firstChrome(problems) {
  const words = (doc) => ({
    uplink: doc.getElementById("uplink-text").textContent, uplinkLang: doc.getElementById("uplink-text").getAttribute("lang"),
    uplinkClass: doc.getElementById("uplink").className, dotClass: doc.getElementById("uplink-dot").className,
    age: doc.getElementById("data-age").textContent, ageLang: doc.getElementById("data-age").getAttribute("lang"),
    health: doc.getElementById("health").textContent,
  });
  const out = { shell: words(D.createDocument(read("index.html"))), looks: {} };
  for (const look of LOOKS) {
    const moments = {};
    for (const [moment, state, tick] of [["opened", "hang", 0], ["tick", "hang", 1000], ["failed", "fail", 0]]) {
      const w = world();
      w.state.theme = themeView(w, look);
      w.stateAnswer = state;
      allReports(w, "hang");
      const view = load(w, look, problems);
      await settle(view);
      if (tick) { await advance(view, tick); }
      moments[moment] = words(view.doc);
    }
    out.looks[look.name] = moments;
  }
  return out;
}

const norm = (text) => String(text || "").replace(/\s+/g, " ").trim();

/* What each theme's entrance animates (#98's critic 2): every element its director names (its head and card groups, read
 * from the theme script itself), on Overview and Limits (live and before the first state) and on every page's heading, in
 * English and on a French page with English's words. Nostromo's typer types an element's first text node
 * (FX.text.firstText), Night City's decoder its own text nodes (FX.text.directText): words that sit in a child instead (a span
 * for a name or a language) show at once while the rest moves. Gives what was checked, each element whose animated text
 * is not all of its text, and on the French page's Overview and Limits the text that carries no mark (unmarkedText), and
 * live on Cost & value, Efficiency and History (#99) the same, apart (unmarkedStats), and on the form pages (#100: Settings with
 * the guard holding, About, and the sign-in help with no sign-in and an expired one, the forms world's) apart too (unmarkedForms). */
async function entrance(problems) {
  const out = { checked: {}, untyped: [], unmarked: {}, unmarkedStats: {}, unmarkedForms: {} };
  const runs = [];
  for (const lang of ["en", "fr"]) {
    ALL_PAGES.forEach((page) => runs.push({ lang, caseName: "live", page }));
    STAT_PAGES.forEach((page) => runs.push({ lang, caseName: "before-state", page }));
  }
  for (const lang of ["en", "fr"]) {
    [["guard-holding", "settings"], ["forms-live", "about"], ["signin-none", "overview"], ["signin-stale", "overview"]].forEach(([caseName, page]) =>
      runs.push({ lang, caseName, page, forms: true }));
  }
  for (const look of LOOKS.filter((l) => l.name === "nostromo" || l.name === "night_city")) {
    for (const r of runs) {
      const w = world();
      w.state.theme = themeView(w, look);
      Object.assign(w.state.settings, { theme_id: look.theme, theme_variant: look.variant });
      if (r.caseName === "before-state") { w.stateAnswer = "hang"; allReports(w, "hang"); }
      if (r.forms) {
        formsWorld(w);
        const c = FORMS_CASES.filter((x) => x.name === r.caseName)[0];
        if (c && c.world) { c.world(w); }
      }
      const view = load(w, look, problems, { lang: r.lang, motion: true });
      await settle(view);
      await open(view, r.page);
      if (!view.box.__directors[look.theme]) {
        script("themes/" + look.theme + ".js").runInContext(view.box);      // before the first state the theme script waits
      }
      const FX = view.box.USAGE_MONITOR_FX;
      const director = view.box.__directors[look.theme];
      const key = look.name + "|" + r.lang + "|" + r.caseName + "|" + r.page;
      out.checked[key] = {};
      const main = view.doc.getElementById("main");
      for (const group of (director.head || []).concat(director.card || [])) {
        let count = 0;
        for (const el of main.querySelectorAll(group.sel)) {
          const all = norm(el.textContent);
          if (!all) { continue; }
          count += 1;
          const first = look.theme === "nostromo" ? FX.text.firstText(el) : null;
          const moved = look.theme === "nostromo" ? norm(first ? first.nodeValue : "") : norm(FX.text.directText(el));
          if (moved !== all) { out.untyped.push({ view: key, sel: group.sel, text: all, moved }); }
        }
        out.checked[key][group.sel] = count;
      }
      if (r.lang === "fr" && !r.forms && STAT_PAGES.indexOf(r.page) >= 0) {
        out.unmarked[key] = unmarkedText(main);
      }
      if (r.lang === "fr" && r.caseName === "live" && STATS_PAGES.indexOf(r.page) >= 0) {
        out.unmarkedStats[key] = unmarkedText(main);           // #99's pages
      }
      if (r.lang === "fr" && r.forms) {                         // #100's: the help alone on Overview
        out.unmarkedForms[key] = unmarkedText(r.page === "overview" ? main.querySelector(".nm-help") : main);
      }
    }
  }
  return out;
}

/* The update banner on a French page whose catalog has none of its words (#114): on Overview and About, in each case of
 * UPDATE_CASES and FRENCH_LOOKS, the banner's text that carries no mark (unmarkedText), and the text of the run drawn into
 * it ("" while its slot is hidden or not there). */
async function frenchBanner(problems) {
  const out = {};
  for (const c of UPDATE_CASES) {
    for (const look of LOOKS.filter((l) => FRENCH_LOOKS.indexOf(l.name) >= 0)) {
      for (const page of c.pages.filter((p) => p !== "settings")) {
        const w = world();
        w.state.theme = themeView(w, look);
        Object.assign(w.state.settings, { theme_id: look.theme, theme_variant: look.variant });
        if (c.world) { c.world(w); }
        const seen = [];
        const view = load(w, look, seen, { lang: "fr" });
        await settle(view);
        await open(view, page);
        for (const s of c.steps || []) { await step(view, s, page); }
        const banner = view.doc.querySelector("#main .nm-update");
        const run = view.doc.querySelector("#main .nm-update > .nm-uprog");
        const key = c.name + "|" + look.name + "|" + page;
        out[key] = { banner: !!banner, unmarked: banner ? unmarkedText(banner) : [],
          run: run && !run.hidden ? norm(run.textContent) : "" };
        seen.forEach((p) => problems.push(key + " (fr): " + p));
      }
    }
  }
  return out;
}

/* The text of root that carries no mark: neither inside an element with a lang of its own (English on the French page) nor
 * in one marked translate="no" (a name), outside charts' SVG (whose labels are cased by their own language, tUpper). */
function unmarkedText(root) {
  const found = [];
  const walk = (node, marked) => {
    if (node.nodeType === 3) {
      if (!marked && norm(node.data)) { found.push(norm(node.data)); }
      return;
    }
    if (node.nodeType !== 1 || ["svg", "script", "style"].indexOf(node.localName) >= 0) {
      return;
    }
    const own = node.hasAttribute("lang") || node.getAttribute("translate") === "no";
    node.childNodes.forEach((child) => walk(child, marked || own));
  };
  walk(root, false);
  return found;
}

// ── the boots and Gates' chart tooltips (#101) ─────────────────────────────────────────────────────────────────────

/* root's markup as drawn in the look: each element with every attribute, each text node in the case its element takes from the
 * look's stylesheets (tests/css_case.js), so a word stored in another case under a CSS capital reads as the literal did.
 * pageLang (a page in another language, --boots --catalog): a text node is cased by the rules of its language (the nearest
 * lang, else the page's), as a browser's text-transform does it: Turkish capitals keep the dot of i (İ). */
function drawnMarkup(root, rules, memo, pageLang) {
  const esc = (text) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const walk = (node) => {
    if (node.nodeType === 3) {
      const host = node.parentNode;
      const value = host && host.nodeType === 1 ? CSS_CASE.caseOf(host, rules, memo).value : "none";
      return esc(pageLang ? shownInLang(node.data, value, langOf(host, pageLang)) : CSS_CASE.shownIn(node.data, value));
    }
    if (node.nodeType !== 1) { return ""; }
    const attrs = node.attributes.map((a) => " " + a.name + '="' + esc(a.value).replace(/"/g, "&quot;") + '"').join("");
    return "<" + node.localName + attrs + ">" + node.childNodes.map(walk).join("") + "</" + node.localName + ">";
  };
  return walk(root);
}

/* The language an element's text is in: its own lang, else its nearest ancestor's, else the page's. */
function langOf(el, pageLang) {
  for (let n = el; n && n.nodeType === 1; n = n.parentNode) {
    if (n.hasAttribute("lang") && n.getAttribute("lang")) { return n.getAttribute("lang"); }
  }
  return pageLang;
}

/* text as an element drawn in `value` shows it in language lang: Turkish and Azerbaijani capitals write i as İ (and lower
 * case I as ı), as usage_monitor/casing.py and a browser do; every other language takes the default rules. */
function shownInLang(text, value, lang) {
  const turkic = ["tr", "az"].indexOf(String(lang).split("-")[0].toLowerCase()) >= 0;
  if (value === "uppercase") { return (turkic ? text.replace(/i/g, "\u0130") : text).toUpperCase(); }
  if (value === "lowercase") { return (turkic ? text.replace(/\u0130/g, "i").replace(/I/g, "\u0131") : text).toLowerCase(); }
  return text;
}

/* The text of root as drawn on a page in another language (drawnMarkup's pageLang): its text nodes, each in its language's case. */
function drawnText(root, rules, memo, pageLang) {
  let text = "";
  const walk = (node) => {
    if (node.nodeType === 3) {
      const host = node.parentNode;
      text += shownInLang(node.data, host && host.nodeType === 1 ? CSS_CASE.caseOf(host, rules, memo).value : "none", langOf(host, pageLang));
    } else if (node.nodeType === 1 && node.localName !== "script" && node.localName !== "style") {
      node.childNodes.forEach(walk);
    }
  };
  walk(root);
  return text;
}

/* An element as drawn: its text and the attributes people read (region), and its markup (drawnMarkup). On a page in another
 * language (view.pageLang) its text and markup are drawn by each text node's language. */
function drawn(view, root) {
  const rules = rulesOf(view.look.theme);
  const memo = new Map();
  const shown = region(root, rules, memo);
  if (view.pageLang) {
    shown.text = drawnText(root, rules, memo, view.pageLang);
  }
  return { ...shown, markup: drawnMarkup(root, rules, memo, view.pageLang) };
}

const drain = async () => { for (let i = 0; i < 3; i++) { await new Promise((resolve) => setImmediate(resolve)); } };
const FRAME_MS = 16;

/* The page left alone for ms as a browser runs it: the clock moves a frame (FRAME_MS) at a time; the timers that fall due
 * fire in order, then each frame asked for before, once, with the frame's time (performance.now()'s). watch() runs after each.
 * (settle() fires frames until none is asked for, which a playing boot always asks for.) */
async function play(view, ms, watch, problems) {
  const end = view.clock.now + ms;
  const run = async (fn, arg) => {
    try { fn(arg); } catch (e) { problems.push("a timer or frame threw: " + describe(e)); }
    await drain();
    watch();
  };
  while (view.clock.now < end) {
    const to = Math.min(end, view.clock.now + FRAME_MS);
    for (;;) {
      const next = view.timers.filter((t) => !t.frame && t.at <= to).sort((a, b) => a.at - b.at || a.id - b.id)[0];
      if (!next) { break; }
      view.clock.now = Math.max(view.clock.now, next.at);
      if (next.every) { next.at += next.every; } else { view.timers.splice(view.timers.indexOf(next), 1); }
      await run(next.fn);
    }
    view.clock.now = to;
    const frames = view.timers.filter((t) => t.frame);
    frames.forEach((t) => view.timers.splice(view.timers.indexOf(t), 1));
    for (const t of frames) { await run(t.fn, view.clock.now - NOW); }
  }
}

// Each theme's boot: its overlay, and the frame the record keeps of it (the last before it leaves; night_city's at access
// granted, before its split and collapse; overseer's once its code is accepted, before its fade). Starbase's overlay is for
// the language trial only (#69): the record has no Starbase.
const BOOT_OF = { nostromo: "#boot", night_city: ".nc-boot", gates: ".g-boot", starbase: ".sb-boot", overseer: ".ov-boot" };
const BOOT_KEPT = {
  nostromo: (shots) => shots.filter((s) => !/\bis-done\b/.test(s.cls)).pop(),
  night_city: (shots) => shots.filter((s) => s.granted)[0],
  gates: (shots) => shots.filter((s) => !/\bis-out\b/.test(s.cls)).pop(),
  overseer: (shots) => shots.filter((s) => !/\bis-leave\b/.test(s.cls)).pop(),
};
// The looks whose boots came after the record (#81): played beside it, held to a record of their own (BOOTS_B_FIXTURE).
const ADDED_BOOTS = [{ name: "overseer", theme: "overseer", variant: "pip" }];
const TYPED_STEPS = [1, 2, 67, 134, 135];         // nostromo's typed frames the record keeps (135 steps in English)
const BOOT_PLAY_MS = 5000;

/* Each look's boot as it plays on a fresh live page: motion.js and the look's theme script (load's opts.motion and moving), no
 * session storage (every boot is due), the clock moved a frame at a time from the moment the theme script starts the boot
 * (play). Each change of the overlay as drawn is a shot (ms since the page opened); the record keeps BOOT_KEPT's and when the
 * overlay went (gone: hidden or taken out), nostromo's typed frames (TYPED_STEPS: each typing step one shot, until the log is
 * done) and their count, and night_city's nav decoration (#nc-deco, which its script adds with the theme). */
async function runBoots(page) {
  const boots = {};
  const added = {};
  const problems = [];
  for (const look of LOOKS.concat(ADDED_BOOTS)) {
    const w = world();
    if (!w.themes.some((t) => t.id === look.theme)) { w.themes.push(themeFromFile(look.theme)); }
    w.state.theme = themeView(w, look);
    Object.assign(w.state.settings, { theme_id: look.theme, theme_variant: look.variant });
    const seen = [];
    const view = load(w, look, seen, { motion: true, moving: true, page });
    view.pageLang = page ? page.locale.language : null;
    const box = () => view.doc.querySelector(BOOT_OF[look.theme]);
    const shots = [];
    let gone = null;
    const watch = () => {
      const el = box();
      const up = !!el && el.isConnected && !el.hidden && el.classList.contains("is-on");
      if (!up) {
        if (shots.length && gone === null) { gone = view.clock.now - NOW; }
        return;
      }
      const shot = { ms: view.clock.now - NOW, ...drawn(view, el), cls: el.className, granted: !!el.querySelector(".nc-b-grant.is-on") };
      const last = shots[shots.length - 1];
      if (!last || last.text !== shot.text || last.markup !== shot.markup) { shots.push(shot); }
    };
    await drain();
    watch();
    await play(view, BOOT_PLAY_MS, watch, seen);
    const kept = BOOT_KEPT[look.theme](shots);
    const boot = { theme: look.theme, overlay: BOOT_OF[look.theme] };
    if (!kept || gone === null) {
      seen.push("the boot did not play and end in " + BOOT_PLAY_MS + " ms");
    } else {
      Object.assign(boot, { ms: kept.ms, text: kept.text, attrs: kept.attrs, markup: kept.markup, gone });
    }
    if (look.theme === "nostromo") {
      const typed = shots.filter((s) => !/\bis-done\b/.test(s.cls));
      boot.steps = typed.length;
      boot.typed = TYPED_STEPS.filter((n) => n <= typed.length).map((n) => ({ step: n, ms: typed[n - 1].ms, text: typed[n - 1].text,
        markup: typed[n - 1].markup }));
    }
    if (look.theme === "night_city") {
      const deco = view.doc.getElementById("nc-deco");
      if (deco) { boot.deco = drawn(view, deco); } else { seen.push("no nav decoration"); }
    }
    if (look.theme === "overseer") {
      // the opening's timeline as it played: each shot's moment and what the log and the header showed then
      boot.shots = shots.length;
      boot.first = shots.length ? shots[0].ms : null;
    }
    (ADDED_BOOTS.indexOf(look) >= 0 ? added : boots)[look.name] = boot;
    seen.forEach((p) => problems.push(look.name + ": " + p));
  }
  return { boots, added, problems };
}

function formatBoots(record) {
  const names = Object.keys(record.boots);
  return "{\n" +
    ' "_about": ' + JSON.stringify(record._about) + ",\n" +
    ' "looks": ' + JSON.stringify(record.looks) + ",\n" +
    ' "boots": {\n' + names.map((k, i) => "  " + JSON.stringify(k) + ": " + JSON.stringify(record.boots[k]) +
      (i < names.length - 1 ? "," : "")).join("\n") + "\n }\n}\n";
}

// ── a number that changes in place on Overseer's dashboard (#129) ───────────────

// Overseer's Pip (its motion is the same in all five colours) and the pages it is watched on; how long the page is left alone
// before the first change (its opening is gone at 2490 ms, and the entrance it hands over to ends in 440) and after a page is
// opened from the menu (its entrance and its reports); how long a change is watched (the next poll comes within POLL_MS, 2 s,
// and the fade within 190 ms of it)
const IN_PLACE_LOOK = { name: "overseer-pip", theme: "overseer", variant: "pip" };
const IN_PLACE_PAGES = ["overview", "limits"];
const IN_PLACE_SETTLE_MS = 3000;
const IN_PLACE_OPEN_MS = 1000;
const IN_PLACE_WATCH_MS = 2600;
// Efficiency's pipeline card (#129, Chris 2026-12-24), its steps in turn: the monitor starts reading its transcripts, reads
// on (a backfill's next count, as at every poll), and is done (the inputs' 4,210 files)
const IN_PLACE_INGEST = [
  ["ingestStarts", (ingest) => { Object.assign(ingest, { running: true, files_done: 1200 }); }],
  ["ingestRuns", (ingest) => { ingest.files_done = 2400; }],
  ["ingestEnds", (ingest) => { Object.assign(ingest, { running: false, files_done: 4210, last_duration_s: 12.5 }); }],
];

/* What fades on Overseer's dashboard when a reading changes in place: the real page with motion.js and overseer.js (load's
 * opts.motion) on a live Overview, left alone for IN_PLACE_SETTLE_MS, the clock moved a frame at a time (play). On each page of
 * IN_PLACE_PAGES (Limits opened from the menu) the session's reading moves on a point and the page's next poll draws it. From
 * that change on, each element of #main that wears .fx-land (the mark the sheet fades in over 150 ms) is kept as { card, cls
 * (without fx-land), text, first, last }: ms since the change when it was first and last seen with the mark; and each card the
 * page handed the look's arrive hook as [its key, info.first, info.fresh]; and the session card's figure as drawn at the end.
 * Then Efficiency, opened from the menu, through IN_PLACE_INGEST, each step drawn by the next poll and watched the same way,
 * with the pipeline card's data-ingesting at the end and its key-value values that changed ([before, after]).
 * With motion (moving), under the reduce motion setting (setting) and under the system's preference (preference). */
async function runInPlace() {
  const out = { look: IN_PLACE_LOOK };
  const problems = [];
  // from the change on: each element of main that wears .fx-land, as { card, cls, text, first, last } (ms since the change)
  const watching = (view, main, t0) => {
    const marks = new Map();
    const watch = () => {
      const ms = view.clock.now - t0;
      main.querySelectorAll(".fx-land").forEach((el) => {
        if (!marks.has(el)) {
          const card = el.closest(".nm-card");
          const cls = el.className.replace(/\bfx-land\b/, "").trim().split(/\s+/).join(" ");
          marks.set(el, { card: card ? card.getAttribute("data-card") : null, cls, text: el.textContent.trim(), first: ms, last: ms });
        }
        marks.get(el).last = ms;
      });
    };
    return { watch, faded: () => Array.from(marks.values()) };
  };
  for (const [name, setting, moving] of [["moving", false, true], ["setting", true, true], ["preference", false, false]]) {
    const w = world();
    if (!w.themes.some((t) => t.id === IN_PLACE_LOOK.theme)) { w.themes.push(themeFromFile(IN_PLACE_LOOK.theme)); }
    w.state.theme = themeView(w, IN_PLACE_LOOK);
    Object.assign(w.state.settings, { theme_id: IN_PLACE_LOOK.theme, theme_variant: IN_PLACE_LOOK.variant, reduce_motion: setting });
    const seen = [];
    const view = load(w, IN_PLACE_LOOK, seen, { motion: true, moving });
    await drain();
    await play(view, IN_PLACE_SETTLE_MS, () => {}, seen);
    const hooks = view.box.USAGE_MONITOR_THEME_FX && view.box.USAGE_MONITOR_THEME_FX[IN_PLACE_LOOK.theme];
    const announced = [];
    if (hooks && typeof hooks.arrive === "function") {
      const arrive = hooks.arrive;
      hooks.arrive = (card, info) => {
        announced.push([card.getAttribute("data-card"), info.first, info.fresh]);
        return arrive(card, info);
      };
    } else {
      seen.push("the look's script gave the page no arrive hook");
    }
    const main = view.doc.getElementById("main");
    out[name] = {};
    for (const page of IN_PLACE_PAGES) {
      if (view.box.location.hash !== "#" + page) {
        view.box.location.hash = "#" + page;
        view.box._fire(new D.Event("hashchange"), (e) => { throw e; });
        await play(view, IN_PLACE_OPEN_MS, () => {}, seen);
      }
      announced.length = 0;
      const session = limitOf(w, "session");
      const from = session.percent;
      session.percent = from + 1;
      session.fraction = session.percent / 100;
      w.serial += 1;                                      // a new ETag: the next poll is answered with the new reading
      const watched = watching(view, main, view.clock.now);
      await play(view, IN_PLACE_WATCH_MS, watched.watch, seen);
      const figure = main.querySelector('[data-card="limit-session"] .nm-big');
      out[name][page] = { from, to: session.percent, faded: watched.faded(), announced: announced.slice(),
        drawn: figure ? figure.textContent.trim() : null };
    }
    // Efficiency's pipeline card through the ingest's steps
    view.box.location.hash = "#efficiency";
    view.box._fire(new D.Event("hashchange"), (e) => { throw e; });
    await play(view, IN_PLACE_OPEN_MS, () => {}, seen);
    const values = () => Array.from(main.querySelectorAll('[data-card="pipeline"] .nm-kv-grid .nm-kv b'), (el) => el.textContent.trim());
    for (const [step, change] of IN_PLACE_INGEST) {
      announced.length = 0;
      const before = values();
      change(st(w).ingest);
      w.serial += 1;
      const watched = watching(view, main, view.clock.now);
      await play(view, IN_PLACE_WATCH_MS, watched.watch, seen);
      const after = values();
      const card = main.querySelector('[data-card="pipeline"]');
      out[name][step] = { faded: watched.faded(), announced: announced.slice(), ingesting: card ? card.hasAttribute("data-ingesting") : null,
        changed: after.map((text, i) => [before[i], text]).filter(([was, now]) => was !== now) };
    }
    seen.forEach((p) => problems.push(name + ": " + p));
  }
  out.problems = problems;
  return out;
}

// Gates' chart tooltips: the main, more and statistics records' cases on the pages with charts, every card kept
const TIPS_RECORDS = [["main", CASES], ["more", MORE_CASES], ["stats", STATS_CASES]];
const TIPS_CARDS = { overview: "*", limits: "*", cost: "*", efficiency: "*", history: "*" };
const TIP_TARGETS = "[data-tip], .mon-item";      // what charts.js's bind shows a tooltip for (targetOf)

/* Each tooltip target of a view, by the region (mainParts) it is in and in document order: [aria-label, data-tip, shown]. shown
 * is #tip's text once the target was hovered (a mouseover, as bind hears it) and gates.js has run over it; null for a target
 * with neither attribute (bind shows nothing). */
async function hoverAll(view, page, seen) {
  const tip = view.doc.getElementById("tip");
  const out = {};
  let count = 0;
  for (const [name, el] of mainParts(view.doc, page, TIPS_CARDS)) {
    const items = (el.matches(TIP_TARGETS) ? [el] : []).concat(el.querySelectorAll(TIP_TARGETS));
    if (!items.length) { continue; }
    out[name] = [];
    for (const item of items) {
      const label = item.getAttribute("aria-label");
      const own = item.getAttribute("data-tip");
      let shown = null;
      if (label || own) {
        item.dispatchEvent(new D.Event("mouseover", { bubbles: true }));
        await settle(view);
        shown = tip.hasAttribute("hidden") ? null : tip.textContent;
      }
      out[name].push([label, own, shown]);
    }
    count += items.length;
  }
  const all = view.doc.getElementById("main").querySelectorAll(TIP_TARGETS).length;
  if (all !== count) { seen.push((all - count) + " tooltip targets outside the regions read"); }
  return out;
}

/* Every case of TIPS_RECORDS on its pages with charts, in both Gates looks, each page a fresh page as run() makes it (a view
 * before the first state runs gates.js as gatesOver does); each view's tooltip targets (hoverAll). Views are
 * record:case|look|page. tipLooks counts the targets that carry data-tip-look (#101: the tooltip a dated tip shows in Gates):
 * in these views, and in the other looks' views of the main record's live case on the same pages (none there). */
async function runGatesTips() {
  const views = {};
  const cases = [];
  const problems = [];
  const tipLooks = { gates: 0, other: 0 };
  for (const [record, list] of TIPS_RECORDS) {
    for (const c of list) {
      const pages = c.pages.filter((p) => TIPS_CARDS[p]);
      if (!pages.length) { continue; }
      cases.push({ name: record + ":" + c.name, pages });
      for (const look of LOOKS.filter((l) => l.theme === "gates")) {
        for (const page of pages) {
          const w = world();
          w.state.theme = themeView(w, look);
          Object.assign(w.state.settings, { theme_id: look.theme, theme_variant: look.variant });
          if (c.world) { c.world(w); }
          const seen = [];
          const key = record + ":" + c.name + "|" + look.name + "|" + page;
          const view = load(w, look, seen, {});
          await settle(view);
          await open(view, page);
          if (Object.prototype.hasOwnProperty.call(c, "bridge")) { view.box.pywebview = bridgeOf(c.bridge); }
          for (const s of c.steps || []) { await step(view, s, page); }
          if (!view.box.USAGE_MONITOR_THEME_FX) {
            script("themes/gates.js").runInContext(view.box);
            view.box.USAGE_MONITOR_THEME_FX.gates.start();
            await settle(view);
          }
          views[key] = await hoverAll(view, page, seen);
          tipLooks.gates += view.doc.getElementById("main").querySelectorAll("[data-tip-look]").length;
          seen.forEach((p) => problems.push(key + ": " + p));
        }
      }
    }
  }
  const live = CASES.filter((c) => c.name === "live")[0];
  for (const look of LOOKS.filter((l) => l.theme !== "gates")) {
    for (const page of live.pages.filter((p) => TIPS_CARDS[p])) {
      const w = world();
      w.state.theme = themeView(w, look);
      Object.assign(w.state.settings, { theme_id: look.theme, theme_variant: look.variant });
      if (live.world) { live.world(w); }
      const seen = [];
      const view = load(w, look, seen, {});
      await settle(view);
      await open(view, page);
      tipLooks.other += view.doc.getElementById("main").querySelectorAll("[data-tip-look]").length;
      seen.forEach((p) => problems.push("main:live|" + look.name + "|" + page + ": " + p));
    }
  }
  return { views, cases, problems, tipLooks };
}

/* The tooltip record: every distinct text once (strings), every distinct region's targets once (lists: [label, tip, shown]
 * as indexes into strings, null for none), each view's regions as indexes into lists. */
function packTips(views) {
  const strings = [];
  const index = new Map();
  const ref = (text) => {
    if (text === null) { return null; }
    if (!index.has(text)) { index.set(text, strings.length); strings.push(text); }
    return index.get(text);
  };
  const lists = [];
  const listIndex = new Map();
  const packed = {};
  Object.keys(views).forEach((key) => {
    packed[key] = {};
    Object.keys(views[key]).forEach((name) => {
      const list = JSON.stringify(views[key][name].map((item) => item.map(ref)));
      if (!listIndex.has(list)) { listIndex.set(list, lists.length); lists.push(list); }
      packed[key][name] = listIndex.get(list);
    });
  });
  return { strings, lists: lists.map((l) => JSON.parse(l)), views: packed };
}

function formatTips(record) {
  const list = (items) => items.map((item, i) => "  " + item + (i < items.length - 1 ? "," : "")).join("\n");
  return "{\n" +
    ' "_about": ' + JSON.stringify(record._about) + ",\n" +
    ' "looks": ' + JSON.stringify(record.looks) + ",\n" +
    ' "cases": [\n' + list(record.cases.map((c) => JSON.stringify(c))) + "\n ],\n" +
    ' "strings": [\n' + list(record.strings.map((s) => JSON.stringify(s))) + "\n ],\n" +
    ' "lists": [\n' + list(record.lists.map((l) => JSON.stringify(l))) + "\n ],\n" +
    ' "views": {\n' + list(Object.keys(record.views).map((k) => JSON.stringify(k) + ": " + JSON.stringify(record.views[k]))) + "\n }\n}\n";
}

let PY_CASES = null;            // --worlds' python:<name> cases, read once from the answers file

// ── the language trial's prompt (#115) ─────────────────────────────────────────────────────────────────────────────────

// Made-up words of a previous language, as the monitor's trial view carries them (language_trial.WORDS): never fr.json's.
const TRIAL_FRENCH = {
  "language.trial.title": { text: "Garder cette langue ?", lang: "fr" },
  "language.trial.body": { text: { one: "Retour au {language} dans {count} seconde.", other: "Retour au {language} dans {count} secondes." }, lang: "fr" },
  "language.trial.keep": { text: "Garder", lang: "fr" },
  "language.trial.revert": { text: "Revenir", lang: "fr" },
  "settings.language.system": { text: "Langue du système ({language})", lang: "fr" },
};
const TRIAL_ID = 7;
const TRIAL_COUNT_MS = 15000;                    // the trial's countdown as the stand-in monitor counts it (COUNTDOWN_S)
const TRIAL_FRENCH_LOCALE = { setting: "fr", language: "fr", system: "en", format: "fr-FR", clock: 24, offered: ["en", "fr"] };

/* The previous language's words as the monitor sends them when its catalog has none of its own (English's, lang "en"). */
function trialEnglishWords() {
  const words = {};
  for (const key of Object.keys(TRIAL_FRENCH)) { words[key] = { text: clone(EN_CATALOG.fallback[key]), lang: "en" }; }
  return words;
}

/* A world whose monitor holds a language trial from French to the page's own locale. opts.phase: its phase (showing);
 * opts.left: ms left when it starts counting; opts.other: its new locale is not the page's; opts.previous: the previous
 * setting (fr; "system" names Windows' language); opts.stored: the previous setting is that language, stored but not offered
 * (its locale reads it as System); opts.english: the previous words are English's. The previous locale's setting is what
 * the locale reads, as language_trial.view() sends it. The small server answers POST /api/language/trial as
 * language_trial.py does (trialServe) and keeps each answer as [ms, action, id]. */
function trialWorld(look, opts) {
  opts = opts || {};
  const w = world();
  if (look && !w.themes.some((t) => t.id === look.theme)) { w.themes.push(themeFromFile(look.theme)); }
  if (look) {
    w.state.theme = themeView(w, look);
    Object.assign(w.state.settings, { theme_id: look.theme, theme_variant: look.variant });
  }
  const page = clone(w.state.locale);
  const chosen = opts.other ? clone(TRIAL_FRENCH_LOCALE) : page;
  w.trial = { id: TRIAL_ID, phase: opts.phase || "showing", due: opts.phase === "counting" ? NOW + (opts.left || TRIAL_COUNT_MS) : null,
    left: null, chosen: { setting: "en", locale: chosen },
    previous: { setting: opts.stored || opts.previous || "fr", language: "fr",
      locale: Object.assign(clone(TRIAL_FRENCH_LOCALE), opts.stored || opts.previous === "system" ? { setting: "system" } : {}),
      words: opts.english ? trialEnglishWords() : clone(TRIAL_FRENCH) } };
  w.trialPosts = [];
  w.focusAsks = [];
  w.clock = { now: NOW };
  Object.defineProperty(w.state, "language_trial", { enumerable: true, configurable: true, get: () => trialViewOf(w) });
  return w;
}

/* A theme the inputs do not hold (they know the records' three), as /api/themes sends it, read from its theme file. */
function themeFromFile(id) {
  const t = JSON.parse(fs.readFileSync(path.join(webui, "..", "themes", id + ".json"), "utf8"));
  const variants = t.variants.map((v) => ({ id: v.id, name: v.name, accent: v.id, default: !!v.default, mode: v.mode || "dark",
    colors: { accent: v.colors.accent } }));
  return { id: t.id, name: t.name, tagline: t.tagline, default_variant: (variants.filter((v) => v.default)[0] || variants[0]).id,
    assets: { css: true, js: true }, modes: [], variants };
}

// The looks the language trial's prompt is held in: the records' five, (#69) Starbase's four and (#81) Overseer's Pip (its
// opening is the same in all five colours), whose openings it waits for too.
const TRIAL_LOOKS = LOOKS.concat(themeFromFile("starbase").variants.map((v) => ({ name: "starbase-" + v.id, theme: "starbase",
  variant: v.id })), [{ name: "overseer-pip", theme: "overseer", variant: "pip" }]);

/* The trial as /api/state carries it (language_trial.LanguageTrial.view). */
function trialViewOf(w) {
  const t = w.trial;
  if (!t.phase) { return null; }
  const view = { id: t.id, phase: t.phase, countdown_s: TRIAL_COUNT_MS / 1000, chosen: t.chosen, previous: t.previous };
  if (t.phase === "counting") { view.remaining_ms = Math.max(0, t.due - w.clock.now); }
  return view;
}

/* The page's answer, as language_trial.LanguageTrial.answer takes it. */
function trialAnswer(w, body) {
  const t = w.trial;
  const now = w.clock.now;
  let ok = false;
  if (body && body.id === t.id && t.phase) {
    if (body.action === "shown" && t.phase === "showing") {
      t.due = now + (t.left !== null ? t.left : TRIAL_COUNT_MS);
      t.left = null;
      t.phase = "counting";
      ok = true;
    } else if (body.action === "hidden" && t.phase === "counting") {
      t.left = Math.max(0, t.due - now);
      t.phase = "showing";
      ok = true;
    } else if ((body.action === "keep" || body.action === "revert") && (t.phase === "showing" || t.phase === "counting")) {
      t.phase = body.action === "revert" ? "reverting" : null;
      ok = true;
    }
  }
  return { ok, trial: trialViewOf(w) };
}

/* The small server learns the trial's route, and the page gets the bridge's allow_focus when focus says how it answers
 * ("now": at once, "held": when the run calls w.grant(), "never"). answerFails: a keep or revert the monitor never hears,
 * answered "status" (500) or "reject" (the request fails). Called right after load(), before the first state lands. */
function trialServe(view, focus, answerFails) {
  const w = view.world;
  w.clock = view.clock;
  const fetch = view.box.fetch;
  view.box.fetch = (url, options) => {
    const where = new URL(String(url), view.box.location.href);
    if (where.pathname === "/api/language/trial" && String((options && options.method) || "GET").toUpperCase() === "POST") {
      const body = JSON.parse(options.body);
      w.trialPosts.push([view.clock.now - NOW, body.action, body.id]);
      if (answerFails && (body.action === "keep" || body.action === "revert")) {
        return answerFails === "reject" ? Promise.reject(new TypeError("Failed to fetch")) : Promise.resolve(response(500, { error: "made up" }));
      }
      w.serial += 1;
      return Promise.resolve(response(200, trialAnswer(w, body)));
    }
    return fetch(url, options);
  };
  if (focus) {
    view.box.pywebview = { api: { allow_focus: () => {
      w.focusAsks.push(view.clock.now - NOW);
      if (focus === "now") { return Promise.resolve(true); }
      return new Promise((resolve) => { if (focus === "held") { w.grant = () => resolve(true); } });
    } } };
  }
}

/* What the prompt shows now. */
function trialRead(view) {
  const doc = view.doc;
  const el = doc.getElementById("language-trial");
  const active = doc.activeElement;
  const text = (sel) => { const found = el && el.querySelector(sel); return found ? found.textContent : null; };
  return {
    open: !!el, markup: el ? el.outerHTML : null, inert: doc.querySelector(".nm-content").hasAttribute("inert"),
    focus: active === el ? "dialog" : (active && (active.getAttribute("data-action") || active.id)) || (active && active.localName) || null,
    body: text("#trial-d"), previousBody: text("#trial-d2"),
  };
}

const trialAnswered = (w) => w.trialPosts.filter((p) => p[1] === "keep" || p[1] === "revert").map((p) => p[1]);

/* A key as Chromium delivers it: keydown to the focused element, then (unless a listener prevented it) its default action
 * in the same task, after the microtasks the listeners left: Enter's keypress clicks the button focused by then, Space marks
 * the button that had the keydown, whose keyup clicks it. opts.repeat: an auto-repeat of a held key. opts.until: the
 * keypress comes later, as on Windows (WM_CHAR, an input event of its own), once until() has run the page on (#115's
 * review); a keydown that was prevented makes none. Returns what keyup needs. */
async function trialKeyDown(view, key, opts) {
  const doc = view.doc;
  const target = doc.activeElement;
  const down = new D.Event("keydown", { bubbles: true, cancelable: true, key });
  down.repeat = !!(opts && opts.repeat);
  down.shiftKey = !!(opts && opts.shift);
  target.dispatchEvent(down);
  await drain();
  if (opts && opts.until) { await opts.until(); }
  if (down.defaultPrevented) { return null; }
  const now = doc.activeElement;
  if (key === "Enter" && now && now.localName === "button") { now.click(); await drain(); }
  return key === " " && target.localName === "button" ? target : null;
}

async function trialKeyUp(view, key, pressed) {
  const doc = view.doc;
  const up = new D.Event("keyup", { bubbles: true, cancelable: true, key });
  doc.activeElement.dispatchEvent(up);
  if (key === " " && pressed && doc.activeElement === pressed && !up.defaultPrevented) { pressed.click(); }
  await drain();
}

/* Whether the look's opening overlay is still drawn (BOOT_OF's element: on, not hidden), as it leaves after the opening.
 * Starbase's has no "on" class: it is drawn while it is in the page, and starbase.js takes it out once it has faded. */
function trialOverlayDrawn(view) {
  const el = view.doc.querySelector(BOOT_OF[view.look.theme]);
  return !!el && el.isConnected && !el.hidden && (view.look.theme === "starbase" || el.classList.contains("is-on"));
}

/* Runs the page on, a frame at a time, until the prompt is open (3 s at most). */
async function trialUntilOpen(view, seen) {
  for (let ms = 0; ms < 3000 && !view.doc.getElementById("language-trial"); ms += FRAME_MS) { await play(view, FRAME_MS, () => {}, seen); }
}

/* critic 1: in each look, a key that ends the opening (a tap, or held with its repeats) never answers the prompt, which
 * opens after the opening with focus on Keep. The review: nor does it when its keypress comes once the prompt is open
 * (late), nor a second key pressed while the opening's overlay leaves, its keypress once the prompt is open (again). */
async function trialKeys(problems) {
  const found = {};
  for (const look of TRIAL_LOOKS) {
    for (const key of ["Enter", " ", "Escape"]) {
      for (const how of ["tap", "held", "late", "again"]) {
        const seen = [];
        const w = trialWorld(look);
        const view = load(w, look, seen, { motion: true, moving: true });
        trialServe(view);
        await drain();
        await play(view, 500, () => {}, seen);
        const FX = view.box.USAGE_MONITOR_FX;
        const during = { bootUp: !!FX.boot.active, open: trialRead(view).open };
        let atKey = null;
        const late = async () => { atKey = trialRead(view).open; await trialUntilOpen(view, seen); };
        let pressed = await trialKeyDown(view, key, how === "late" ? { until: late } : undefined);
        if (atKey === null) { atKey = trialRead(view).open; }
        let again = null;
        if (how === "held") {
          for (let n = 0; n < 4; n++) {
            await play(view, 40, () => {}, seen);
            pressed = (await trialKeyDown(view, key, { repeat: true })) || pressed;
          }
        } else if (how === "again") {
          await trialKeyUp(view, key, pressed);
          await play(view, 30, () => {}, seen);
          again = { overlay: trialOverlayDrawn(view), open: trialRead(view).open };
          pressed = await trialKeyDown(view, key, { until: () => trialUntilOpen(view, seen) });
        } else {
          await play(view, 80, () => {}, seen);
        }
        await trialKeyUp(view, key, pressed);
        await play(view, 2500, () => {}, seen);
        const after = trialRead(view);
        found[look.name + "|" + (key === " " ? "Space" : key) + "|" + how] = {
          during, atKey, answered: trialAnswered(w), open: after.open, focus: after.focus, bootUp: !!FX.boot.active,
          shown: w.trialPosts.some((p) => p[1] === "shown"), ...(again ? { again } : {}),
        };
        seen.forEach((p) => problems.push(look.name + " " + key + ": " + p));
      }
    }
  }
  return found;
}

/* With no key: the prompt opens only once the look's opening has ended and its overlay has gone, never while either is up. */
async function trialAfterOpening(problems) {
  const found = {};
  for (const look of TRIAL_LOOKS) {
    const seen = [];
    const w = trialWorld(look);
    const view = load(w, look, seen, { motion: true, moving: true });
    trialServe(view);
    await drain();
    const FX = view.box.USAGE_MONITOR_FX;
    let wasUp = false;
    let ended = null;
    let opened = null;
    let overlap = false;
    const watch = () => {
      const up = !!FX.boot.active || view.doc.documentElement.hasAttribute("data-fx-boot") || trialOverlayDrawn(view);
      const open = !!view.doc.getElementById("language-trial");
      if (up) { wasUp = true; }
      if (wasUp && !up && ended === null) { ended = view.clock.now - NOW; }
      if (open && opened === null) { opened = view.clock.now - NOW; }
      if (up && open) { overlap = true; }
    };
    watch();
    await play(view, BOOT_PLAY_MS, watch, seen);
    found[look.name] = { wasUp, ended, opened, overlap, shownAt: (w.trialPosts.filter((p) => p[1] === "shown")[0] || [null])[0] };
    seen.forEach((p) => problems.push(look.name + ": " + p));
  }
  return found;
}

/* The review: an overlay that never leaves (a made-up one beside nostromo's opening) holds the prompt for TRIAL_OVERLAY_MS
 * after a key ended the opening, and no longer: the prompt opens then, and says shown. */
async function trialStuckOverlay(problems) {
  const seen = [];
  const w = trialWorld(LOOKS[0]);
  const view = load(w, LOOKS[0], seen, { motion: true, moving: true });
  trialServe(view);
  await drain();
  await play(view, 500, () => {}, seen);
  const stuck = view.doc.createElement("div");
  stuck.className = "nc-boot is-on";
  view.doc.getElementById("screen").appendChild(stuck);
  const at = view.clock.now;
  await trialKeyDown(view, "Escape");
  let opened = null;
  await play(view, 2500, () => { if (opened === null && view.doc.getElementById("language-trial")) { opened = view.clock.now - at; } }, seen);
  seen.forEach((p) => problems.push("stuck overlay: " + p));
  const shown = w.trialPosts.filter((p) => p[1] === "shown")[0];
  return { opened, shownAt: shown ? shown[0] - (at - NOW) : null, answered: trialAnswered(w) };
}

/* One page with no motion layer (no opening): the prompt with the first state. setup(view, w) runs before it lands. */
async function trialPage(opts, problems, setup) {
  const seen = [];
  const w = trialWorld(null, opts);
  if (opts.firstFails) { w.stateAnswer = "fail"; }                // the first state comes with the next poll
  const view = load(w, LOOKS[0], seen, opts.motion ? { motion: true } : {});
  trialServe(view, opts.focus, opts.answerFails);
  if (setup) { setup(view, w); }
  await settle(view);
  view.seen = seen;
  view.done = () => seen.forEach((p) => problems.push(p));
  return { view, w };
}

async function runTrial() {
  const problems = [];
  const out = { keys: await trialKeys(problems), afterOpening: await trialAfterOpening(problems) };
  out.stuckOverlay = await trialStuckOverlay(problems);
  // reduced motion: no opening, the prompt with the first state; a trial for another locale than the page's: no prompt
  {
    const { view, w } = await trialPage({ motion: true }, problems);
    out.reduced = { ...trialRead(view), shown: w.trialPosts.map((p) => p[1]) };
    view.done();
    const other = await trialPage({ other: true }, problems);
    out.otherLocale = { open: trialRead(other.view).open, posts: other.w.trialPosts.length };
    other.view.done();
    const answered = await trialPage({}, problems);
    out.markupFrench = trialRead(answered.view);
    answered.view.done();
    const english = await trialPage({ english: true }, problems);
    out.markupEnglish = trialRead(english.view).markup;
    english.view.done();
    const system = await trialPage({ previous: "system" }, problems);
    out.markupSystem = trialRead(system.view).markup;
    system.view.done();
    const stored = await trialPage({ stored: "es" }, problems);
    out.markupNotOffered = trialRead(stored.view).markup;
    stored.view.done();
  }
  // the keyboard: focus on Keep; Tab and Shift+Tab stay on Keep and Revert; Enter on a button is its own, on the dialog Keep;
  // Esc reverts
  {
    const { view, w } = await trialPage({}, problems);
    const focus = [trialRead(view).focus];
    for (const shift of [false, false, true, true]) {
      await trialKeyDown(view, "Tab", { shift });
      focus.push(trialRead(view).focus);
    }
    out.tab = focus;
    view.done();
    out.enterOn = {};
    for (const [name, where] of [["keep", '[data-action="trial-keep"]'], ["revert", '[data-action="trial-revert"]'], ["dialog", "#language-trial"]]) {
      const page = await trialPage({}, problems);
      page.view.doc.querySelector(where).focus();
      const pressed = await trialKeyDown(page.view, "Enter");
      await trialKeyUp(page.view, "Enter", pressed);
      await settle(page.view);
      out.enterOn[name] = { answered: trialAnswered(page.w), open: trialRead(page.view).open, focus: trialRead(page.view).focus,
        inert: trialRead(page.view).inert };
      page.view.done();
    }
    const esc = await trialPage({}, problems);
    await trialKeyDown(esc.view, "Escape");
    await settle(esc.view);
    out.escape = { answered: trialAnswered(esc.w), open: trialRead(esc.view).open, inert: trialRead(esc.view).inert };
    esc.view.done();
    void w;
  }
  // the countdown: from remaining_ms (9000 -> 9), down to 0 and no further; the page never answers by itself; at 0 the next
  // window may take the front (allow_focus, once)
  {
    const { view, w } = await trialPage({ phase: "counting", left: 9000, focus: "now" }, problems);
    const bodies = [trialRead(view).body];
    for (const ms of [1000, 3000, 4500, 600, 10000]) {
      await advance(view, ms);
      bodies.push(trialRead(view).body);
    }
    out.countdown = { bodies, previousBody: trialRead(view).previousBody, answered: trialAnswered(w), focusAsks: w.focusAsks.length,
      posts: w.trialPosts.map((p) => p[1]), open: trialRead(view).open };
    view.done();
  }
  // a window the monitor is closing (reopening, reverting) never reloads; one with no window to reopen (showing) reloads in
  // place and forgets the openings first, so the reloaded page plays its opening
  out.reload = {};
  for (const phase of ["reopening", "reverting", "showing"]) {
    const flags = { "nm-boot-session": "1", "nc-boot-session": "1", "g-boot-session": "1", "sb-boot-session": "1", "ov-boot-session": "1",
      "other-key": "1" };
    const { view } = await trialPage({ phase, motion: true, firstFails: true }, problems, (v, w) => {
      v.box.sessionStorage = { getItem: (k) => (k in flags ? flags[k] : null), setItem: (k, s) => { flags[k] = String(s); },
        removeItem: (k) => { delete flags[k]; } };
      w.state.locale = clone(TRIAL_FRENCH_LOCALE);            // the monitor's locale is the trial's, not this page's
      w.stateAnswer = undefined;
      w.serial += 1;
    });
    await advance(view, 2500);
    out.reload[phase] = { reloads: view.seen.filter((p) => p === "the page reloaded").length, flags: Object.keys(flags).sort() };
    view.seen.splice(0, view.seen.length, ...view.seen.filter((p) => p !== "the page reloaded"));
    view.done();
  }
  // critic 6: the count runs only while the prompt can be seen
  {
    const { view, w } = await trialPage({}, problems, (v) => { v.doc.visibilityState = "hidden"; });
    const steps = [{ open: trialRead(view).open, posts: w.trialPosts.map((p) => p[1]), phase: w.trial.phase }];
    const turn = async (state) => {
      view.doc.visibilityState = state;
      view.doc.dispatchEvent(new D.Event("visibilitychange", { bubbles: false }));
      await settle(view);
      await advance(view, 3000);
      steps.push({ open: trialRead(view).open, posts: w.trialPosts.map((p) => p[1]), phase: w.trial.phase,
        left: w.trial.phase === "counting" ? w.trial.due - view.clock.now : w.trial.left });
    };
    await turn("visible");
    await turn("hidden");
    await turn("visible");
    out.visibility = steps;
    view.done();
  }
  // critic 17: shown waits for allow_focus's answer (or FOCUS_WAIT_MS); Keep asks for no grant, Revert for one before it posts
  {
    const held = await trialPage({ focus: "held" }, problems);
    const before = { asks: held.w.focusAsks.length, posts: held.w.trialPosts.map((p) => p[1]) };
    await advance(held.view, 300);
    const waiting = held.w.trialPosts.map((p) => p[1]);
    held.w.grant();
    await settle(held.view);
    out.focusHeld = { before, waiting, after: held.w.trialPosts.map((p) => p[1]) };
    held.view.done();
    const never = await trialPage({ focus: "never" }, problems);
    await advance(never.view, 900);
    const early = never.w.trialPosts.map((p) => p[1]);
    await advance(never.view, 200);
    out.focusNever = { early, late: never.w.trialPosts.map((p) => [p[0], p[1]]) };
    never.view.done();
    const keep = await trialPage({ focus: "held" }, problems);
    keep.w.grant();
    await settle(keep.view);
    const asksBefore = keep.w.focusAsks.length;
    keep.view.doc.querySelector('[data-action="trial-keep"]').click();
    await settle(keep.view);
    out.focusKeep = { asks: keep.w.focusAsks.length - asksBefore, answered: trialAnswered(keep.w), focus: trialRead(keep.view).focus,
      inert: trialRead(keep.view).inert };
    keep.view.done();
    const revert = await trialPage({ focus: "held" }, problems);
    revert.w.grant();
    await settle(revert.view);
    const asked = revert.w.focusAsks.length;
    revert.view.doc.querySelector('[data-action="trial-revert"]').click();
    await settle(revert.view);
    const beforeGrant = trialAnswered(revert.w);
    revert.w.grant();
    await settle(revert.view);
    out.focusRevert = { asks: revert.w.focusAsks.length - asked, beforeGrant, after: trialAnswered(revert.w) };
    revert.view.done();
  }
  // the review: a Keep the monitor did not hear (an error status, a request that failed) brings the prompt back as it opened;
  // a changed state that lands while Revert waits for its grant does not reopen the prompt it answered
  {
    out.answerLost = {};
    for (const fails of ["status", "reject"]) {
      const lost = await trialPage({ answerFails: fails }, problems);
      lost.view.doc.querySelector('[data-action="trial-keep"]').click();
      await settle(lost.view);
      const now = trialRead(lost.view);
      out.answerLost[fails] = { answered: trialAnswered(lost.w), open: now.open, focus: now.focus, inert: now.inert };
      lost.view.done();
    }
    const held = await trialPage({ phase: "counting", focus: "held" }, problems);
    const fetchOn = held.view.box.fetch;
    let states = 0;
    held.view.box.fetch = (url, options) => fetchOn(url, options).then((res) => {
      if (/\/api\/state/.test(String(url)) && res.status === 200) { states += 1; }
      return res;
    });
    await advance(held.view, 1500);                            // a poll is due 500 ms after the click, the grant's wait 1000
    held.view.doc.querySelector('[data-action="trial-revert"]').click();
    await settle(held.view);
    held.w.serial += 1;                                        // that poll brings a changed state
    await advance(held.view, 700);
    const waiting = { open: trialRead(held.view).open, answered: trialAnswered(held.w), states };
    held.w.grant();
    await settle(held.view);
    out.pollBeforeAnswer = { waiting, after: trialAnswered(held.w), open: trialRead(held.view).open };
    held.view.done();
  }
  // the openings say when they are done (mon:boot-done): not at begin(), at end() and at a release() with no overlay up;
  // forget() takes every opening's flag and nothing else
  {
    const { view } = await trialPage({ motion: true }, problems);
    const FX = view.box.USAGE_MONITOR_FX;
    let heard = 0;
    view.doc.addEventListener("mon:boot-done", () => { heard += 1; });
    const counts = {};
    for (const [name, call] of [["begin", () => FX.boot.begin()], ["end", () => FX.boot.end()], ["release", () => FX.boot.release()],
      ["beginAgain", () => FX.boot.begin()], ["releaseUp", () => FX.boot.release()]]) {
      const was = heard;
      call();
      counts[name] = heard - was;
    }
    FX.boot.end();
    const flags = { "nm-boot-session": "1", "nc-boot-session": "1", "g-boot-session": "1", "sb-boot-session": "1", "ov-boot-session": "1",
      "other-key": "1" };
    view.box.sessionStorage = { getItem: (k) => (k in flags ? flags[k] : null), setItem() {}, removeItem: (k) => { delete flags[k]; } };
    FX.boot.forget();
    const kept = Object.keys(flags);
    view.box.sessionStorage = { getItem() { throw new Error("blocked"); }, removeItem() { throw new Error("blocked"); } };
    let threw = false;
    try { FX.boot.forget(); } catch (e) { threw = true; }
    out.bootDone = { counts, kept, threw };
    view.done();
  }
  return { ...out, problems };
}

async function main() {
  if (TRIAL_RUN) {
    process.stdout.write(JSON.stringify(await runTrial()));
    return;
  }
  if (IN_PLACE) {
    process.stdout.write(JSON.stringify(await runInPlace()));
    return;
  }
  if (WORLDS) {
    const out = {};
    for (const name of WORLDS) {
      // a statistics case named as one of #98's ("live", "reports-pending") has its world: only its pages differ; a forms case
      // (#100) is named forms:<name>, its world the forms record's (formsWorld, then the case's own); a case of #102's record
      // python:<name>, its world made from the answers file (--python)
      const forms = name.startsWith("forms:");
      const python = name.startsWith("python:");
      if (python && !PYTHON_ANSWERS) { throw new Error(name + " needs --python <answers.json>"); }
      const c = python ? (PY_CASES = PY_CASES || pythonCases(PYTHON_ANSWERS)).filter((x) => x.name === name.slice(7))[0] :
        (forms ? FORMS_CASES : CASES.concat(MORE_CASES, STATS_CASES)).filter((x) => x.name === (forms ? name.slice(6) : name))[0];
      if (!c) { throw new Error("no case " + name); }
      const w = world();
      if (forms) { formsWorld(w); }
      if (c.world) { c.world(w); }
      out[name] = { state: w.state, reports: w.reports, answers: w.answers, stateAnswer: w.stateAnswer === undefined ? null : w.stateAnswer,
        steps: c.steps || [], pages: c.pages, now: INPUTS.now };
      if (w.exportAnswer !== undefined) { out[name].exportAnswer = w.exportAnswer; }
      if (Object.prototype.hasOwnProperty.call(c, "bridge")) { out[name].bridge = c.bridge; }
      if (forms || python) {
        // the form pages' routes and their answers (null: as the small server answers by default), and the clipboard
        ["guard", "guardAnswer", "settingsAnswer", "resumeAnswer", "setupResult", "setupAnswer", "supporters", "supportersAnswer",
          "refreshAnswer", "themesAnswer", "clipboard"].forEach((k) => { out[name][k] = w[k] === undefined ? null : w[k]; });
      }
      if (python) {
        Object.assign(out[name], { python: w.python, updateAnswers: w.updateAnswers, keep: c.keep, chrome: !!c.chrome });
      }
    }
    process.stdout.write(JSON.stringify(out));
    return;
  }
  if (BOOTS || RECORD_BOOTS) {
    if (BOOT_PAGE && RECORD_BOOTS) {
      throw new Error("--record-boots records English: no --catalog");
    }
    const { boots, added, problems } = await runBoots(BOOT_PAGE);
    const record = {
      _about: ["The boots' English before #101 moved their words into the catalog: each look's boot as drawn, nostromo's typed " +
        "log, night_city's jack-in and gates' loading screen, and night_city's nav decoration. tests/page_words.js " +
        "--record-boots on the code at 923f04d (a copy of it), with TZ=UTC: a fresh live page with motion.js and the look's " +
        "theme script, motion not reduced, no session storage, the clock moved a frame (16 ms) at a time. Each look: its boot's " +
        "theme and overlay, the frame kept (nostromo's once its log is typed, night_city's at access granted, gates' before it " +
        "leaves: ms since the page opened, text and attributes as drawn, markup with each text node as drawn), when the " +
        "overlay went; nostromo's step count and typed frames at steps 1, 2, 67, 134 and 135; night_city's decoration. Never " +
        "re-recorded."],
      looks: LOOKS, boots,
    };
    if (RECORD_BOOTS) {
      if (fs.existsSync(BOOTS_FIXTURE)) {
        throw new Error(BOOTS_FIXTURE + " exists: the record is made once, from the code before the change");
      }
      if (problems.length) {
        throw new Error("the page met problems; nothing recorded:\n" + problems.slice(0, 20).join("\n"));
      }
      fs.writeFileSync(BOOTS_FIXTURE, formatBoots(record));
      process.stdout.write(JSON.stringify({ recorded: BOOTS_FIXTURE, looks: Object.keys(boots).length }) + "\n");
      return;
    }
    process.stdout.write(JSON.stringify({ ...record, added, problems }));
    return;
  }
  if (RECORD_BOOTS_B) {
    if (fs.existsSync(BOOTS_B_FIXTURE)) {
      throw new Error(BOOTS_B_FIXTURE + " exists: the record is made once, from the code that built option B");
    }
    const { added, problems } = await runBoots(null);
    if (problems.length) {
      throw new Error("the page met problems; nothing recorded:\n" + problems.slice(0, 20).join("\n"));
    }
    const record = {
      _about: ["The English of the boots added since the boots record (#81: Overseer's terminal hack, as option B draws it on " +
        "the dashboard's own case, Chris 2026-12-23), whose words are new, so they have a record of their own; it took the " +
        "place of the first build's record. tests/page_words.js --record-boots-b on the code that built option B, with " +
        "TZ=UTC: a fresh live page with motion.js and the look's theme script, motion not reduced, no session storage, the " +
        "clock moved a frame (16 ms) at a time, the page at the inputs' version. Each look: its boot's theme and overlay, the " +
        "frame kept (overseer's once its code is accepted, before its fade: ms since the page opened, text and attributes as " +
        "drawn, markup with each text node as drawn), when the overlay went, how many frames changed it and the first. Never " +
        "re-recorded."],
      looks: ADDED_BOOTS, boots: added,
    };
    fs.writeFileSync(BOOTS_B_FIXTURE, formatBoots(record));
    process.stdout.write(JSON.stringify({ recorded: BOOTS_B_FIXTURE, looks: Object.keys(added).length }) + "\n");
    return;
  }
  if (GATES_TIPS || RECORD_GATES_TIPS) {
    const { views, cases, problems, tipLooks } = await runGatesTips();
    const record = {
      _about: ["Gates' chart tooltips before #101 took gates.js' re-casing out: every case of the main, more and statistics " +
        "records on its pages with charts (Overview, Limits, Cost & value, Efficiency, History), in gates-dark and gates-light. " +
        "tests/page_words.js --record-gates-tips on the code at 923f04d (a copy of it), with TZ=UTC. Each view is " +
        "record:case|look|page; each region (as the records name them) an index into lists; each list its tooltip targets " +
        "([data-tip] or .mon-item) in document order as [aria-label, data-tip, the text #tip showed once the target was hovered " +
        "and gates.js had run], indexes into strings (null: none). Never re-recorded."],
      looks: LOOKS.filter((l) => l.theme === "gates"), cases, ...packTips(views),
    };
    if (RECORD_GATES_TIPS) {
      if (fs.existsSync(GATES_TIPS_FIXTURE)) {
        throw new Error(GATES_TIPS_FIXTURE + " exists: the record is made once, from the code before the change");
      }
      if (problems.length) {
        throw new Error("the page met problems; nothing recorded:\n" + problems.slice(0, 20).join("\n"));
      }
      fs.writeFileSync(GATES_TIPS_FIXTURE, formatTips(record));
      process.stdout.write(JSON.stringify({ recorded: GATES_TIPS_FIXTURE, views: Object.keys(views).length, strings: record.strings.length }) + "\n");
      return;
    }
    process.stdout.write(JSON.stringify({ ...record, problems, tipLooks }));
    return;
  }
  if (REFRESH) {
    const { views, problems, requests } = await run(REFRESH_CASES, { cards: {}, chrome: false, requests: true });
    process.stdout.write(JSON.stringify({ looks: LOOKS, cases: REFRESH_CASES.map((c) => ({ name: c.name, pages: c.pages })), views,
      requests, problems }));
    return;
  }
  if (PYTHON || RECORD_PYTHON) {
    if (!PYTHON_ANSWERS) { throw new Error("usage: node tests/page_words.js <webui folder> " + PYTHON_FLAG + " <answers.json>"); }
    const cases = pythonCases(PYTHON_ANSWERS);
    const { views, html, problems } = await runPython(cases);
    const python = {
      _about: ["The page's views of Python's own English before #102 gave it codes and the catalog's words: each answer " +
        "tests/python_words.py --answers made from the code at ff2fa46, given to the part of the page that reads it (the guard " +
        "card, the status line, the update lines, the statistics banners and Limits' charts, the export line, About's " +
        "supporters, the status banner and the sign-in help, the theme cards and the sidebar, Cost's folders, the effort card, " +
        "the odometer), in every look. tests/page_words.js --record-python on the code at ff2fa46 (a copy of it), with TZ=UTC. " +
        "Each case: its name, the answer it reads (from), its pages and the regions it keeps; each view is case|look|page, each " +
        "region [text, attributes] as indexes into strings, and its markup (innerHTML) in html. Never re-recorded."],
      looks: LOOKS, cases: cases.map((c) => ({ name: c.name, from: c.from, pages: c.pages, keep: c.keep })), ...packPython(views, html),
    };
    if (RECORD_PYTHON) {
      if (fs.existsSync(PYTHON_FIXTURE)) {
        throw new Error(PYTHON_FIXTURE + " exists: the record is made once, from the code before the change");
      }
      if (problems.length) {
        throw new Error("the page met problems; nothing recorded:\n" + problems.slice(0, 20).join("\n"));
      }
      fs.writeFileSync(PYTHON_FIXTURE, formatPython(python));
      process.stdout.write(JSON.stringify({ recorded: PYTHON_FIXTURE, views: Object.keys(views).length, strings: python.strings.length }) + "\n");
      return;
    }
    process.stdout.write(JSON.stringify({ ...python, problems }));
    return;
  }
  if (UPDATE || RECORD_UPDATE) {
    const { views, problems } = await run(UPDATE_CASES, { chrome: false, extra: UPDATE_EXTRA });
    const update = {
      _about: ["A running update before #114 showed it in the update banner: Settings (its System card and the run's block), " +
        "Overview and About, each answered one record of a run at its first ask, in every look. tests/page_words.js's " +
        "UPDATE_CASES (--record-update) on the code at 70a1783 (a copy of it), with TZ=UTC, as the first record. Each view is " +
        "case|look|page; each region [text, attributes], as indexes into strings. Never re-recorded."],
      looks: LOOKS, cases: UPDATE_CASES.map((c) => ({ name: c.name, pages: c.pages })), ...pack(views),
    };
    if (RECORD_UPDATE) {
      if (fs.existsSync(UPDATE_FIXTURE)) {
        throw new Error(UPDATE_FIXTURE + " exists: the record is made once, from the code before the change");
      }
      if (problems.length) {
        throw new Error("the page met problems; nothing recorded:\n" + problems.slice(0, 20).join("\n"));
      }
      fs.writeFileSync(UPDATE_FIXTURE, format(update));
      process.stdout.write(JSON.stringify({ recorded: UPDATE_FIXTURE, views: Object.keys(views).length, strings: update.strings.length }) + "\n");
      return;
    }
    const french = await frenchBanner(problems);
    process.stdout.write(JSON.stringify({ ...update, problems, french }));
    return;
  }
  if (STATS || RECORD_STATS) {
    const { views, problems, marked } = await run(STATS_CASES, { cards: STATS_CARDS, chrome: false });
    const stats = {
      _about: ["The statistics pages' English before #99 moved their words into the catalog: Cost & value, Efficiency and History, " +
        "every card and the parts above them, in every look. tests/page_words.js's STATS_CASES (--record-stats) on the code at " +
        "12245c9 (a copy of it), with TZ=UTC, as the first record. Each view is case|look|page; each region [text, attributes] " +
        "(and, in Gates before the first state, the text once gates.js has run), as indexes into strings. Never re-recorded."],
      looks: LOOKS, cases: STATS_CASES.map((c) => ({ name: c.name, pages: c.pages })), ...pack(views),
    };
    if (RECORD_STATS) {
      if (fs.existsSync(STATS_FIXTURE)) {
        throw new Error(STATS_FIXTURE + " exists: the record is made once, from the code before the change");
      }
      if (problems.length) {
        throw new Error("the page met problems; nothing recorded:\n" + problems.slice(0, 20).join("\n"));
      }
      fs.writeFileSync(STATS_FIXTURE, format(stats));
      process.stdout.write(JSON.stringify({ recorded: STATS_FIXTURE, views: Object.keys(views).length, strings: stats.strings.length }) + "\n");
      return;
    }
    process.stdout.write(JSON.stringify({ ...stats, problems, marked }));
    return;
  }
  if (GATES_HELD) {
    // Gates once the state is in, with gates.js held back, for each record run() reads: what the page stores (#100's critic 4),
    // which is what Gates shows (#101). A case before the first state is left out: gates.js comes with the state.
    const gates = LOOKS.filter((look) => look.theme === "gates");
    const records = {};
    const problems = [];
    for (const [name, list, opts] of [["main", CASES, {}], ["more", MORE_CASES, {}], ["stats", STATS_CASES, { cards: STATS_CARDS, chrome: false }],
      ["forms", FORMS_CASES, { cards: FORMS_CARDS, chrome: false, world: formsWorld }], ["update", UPDATE_CASES, { chrome: false, extra: UPDATE_EXTRA }]]) {
      const cases = list.filter((c) => ["before-state", "before-state-tick", "first-poll-failed"].indexOf(c.name) < 0);
      const held = await run(cases, Object.assign({ noGates: true, looks: gates }, opts));
      held.problems.forEach((p) => problems.push(name + ": " + p));
      records[name] = { cases: cases.map((c) => ({ name: c.name, pages: c.pages })), ...pack(held.views) };
    }
    process.stdout.write(JSON.stringify({ looks: gates, records, problems }));
    return;
  }
  if (FORMS || RECORD_FORMS) {
    const { views, problems, marked } = await run(FORMS_CASES, { cards: FORMS_CARDS, chrome: false, world: formsWorld });
    const forms = {
      _about: ["The form pages' English before #100 moved their words into the catalog: every card of Settings (the guard card and " +
        "the theme picker among them) and the status line under them, every card of About, and the sign-in help on Overview, in " +
        "every look. tests/page_words.js's FORMS_CASES (--record-forms) on the code at 70a1783 (a copy of it), with TZ=UTC. Each view " +
        "is case|look|page; each region [text, attributes] (and, in Gates before the first state, the text once gates.js has run), " +
        "as indexes into strings. Never re-recorded."],
      looks: LOOKS, cases: FORMS_CASES.map((c) => ({ name: c.name, pages: c.pages })), ...pack(views),
    };
    if (RECORD_FORMS) {
      if (fs.existsSync(FORMS_FIXTURE)) {
        throw new Error(FORMS_FIXTURE + " exists: the record is made once, from the code before the change");
      }
      if (problems.length) {
        throw new Error("the page met problems; nothing recorded:\n" + problems.slice(0, 20).join("\n"));
      }
      fs.writeFileSync(FORMS_FIXTURE, format(forms));
      process.stdout.write(JSON.stringify({ recorded: FORMS_FIXTURE, views: Object.keys(views).length, strings: forms.strings.length }) + "\n");
      return;
    }
    process.stdout.write(JSON.stringify({ ...forms, problems, marked }));
    return;
  }
  if (RECORD_MORE) {
    if (fs.existsSync(MORE_FIXTURE)) {
      throw new Error(MORE_FIXTURE + " exists: the record is made once, from the code before the change");
    }
    const { views, problems } = await run(MORE_CASES);
    if (problems.length) {
      throw new Error("the page met problems; nothing recorded:\n" + problems.slice(0, 20).join("\n"));
    }
    const more = {
      _about: ["Cases tests/fixtures/page_words_english.json lacked (#98's review): the statistics routes' own texts the page " +
        "does not word, and the unknown plan as the data layer names it. tests/page_words.js's MORE_CASES on the code at c05f45d " +
        "(a copy of it), with TZ=UTC, as the first record. Never re-recorded."],
      looks: LOOKS, cases: MORE_CASES.map((c) => ({ name: c.name, pages: c.pages })), ...pack(views),
    };
    fs.writeFileSync(MORE_FIXTURE, format(more));
    process.stdout.write(JSON.stringify({ recorded: MORE_FIXTURE, views: Object.keys(views).length, strings: more.strings.length }) + "\n");
    return;
  }
  const { views, problems, marked, subtabs } = await run(CASES);
  const record = {
    _about: ["The dashboard's English before #98 moved its words into the catalog: tests/page_words.js on the code at c05f45d, " +
      "with TZ=UTC. Each view is case|look|page; each region [text, attributes] (and, in Gates before the first state, the text " +
      "once gates.js has run), as indexes into strings. Never re-recorded."],
    looks: LOOKS, cases: CASES.map((c) => ({ name: c.name, pages: c.pages })), ...pack(views),
  };
  if (RECORD) {
    if (fs.existsSync(FIXTURE)) {
      throw new Error(FIXTURE + " exists: the record is made once, from the code before the change");
    }
    if (problems.length) {
      throw new Error("the page met problems; nothing recorded:\n" + problems.slice(0, 20).join("\n"));
    }
    fs.writeFileSync(FIXTURE, format(record));
    process.stdout.write(JSON.stringify({ recorded: FIXTURE, views: Object.keys(views).length, strings: record.strings.length }) + "\n");
    return;
  }
  const first = await firstChrome(problems);
  const moving = await entrance(problems);
  const more = await run(MORE_CASES);
  more.problems.forEach((p) => problems.push(p));
  process.stdout.write(JSON.stringify({ ...record, problems, marked: marked.concat(more.marked), first, entrance: moving,
    more: { cases: MORE_CASES.map((c) => ({ name: c.name, pages: c.pages })), ...pack(more.views) }, subtabs }));
}

main().catch((e) => {
  console.error(e && e.stack ? e.stack : e);
  process.exit(1);
});
