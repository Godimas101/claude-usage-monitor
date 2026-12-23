"use strict";
/* Runs each theme script (webui/themes/<id>.js) the way the page runs it when motion.js is missing: in a vm with no
 * window.USAGE_MONITOR_FX, so the script's `var FX = window.USAGE_MONITOR_FX || null` is null. It prints what happened as one JSON object.
 *
 * tests/test_motion.py starts this with `node tests/theme_scripts_checks.js <webui folder>` and asserts on the result: the
 * script loads, registers its `start` hook and nothing else (the motion hooks exist only with an engine), and `start()`, a
 * second `start()`, the timers and animation frames it leaves behind, the theme being switched off and on again, and a
 * reduced-motion preference all run without throwing. A later `FX.x()` that is not behind `if (FX)` throws here, which a
 * test that only read the source for `var FX = window.USAGE_MONITOR_FX || null;` never saw.
 *
 * The DOM is a small fake: elements keep their attributes, classes and children, the page's own landmarks (#main, #screen, the
 * boot overlay, the nav) are registered by the scenario, and everything a script looks for that is not registered is not found.
 * Nothing here needs a browser or the network; every input is made up.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const webui = process.argv[2];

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

// The theme scripts' words as app.js gives them (#101, window.USAGE_MONITOR_WORDS: tLine's { text, lang }, the product's name,
// the page's language; #81: a key's English as a line, and the monitor's version, "" before the first state), from the English
// catalog. Every page here gets it, as in the app, unless a check says none (noWords).
const WORDS = {
  line: (key) => (Object.prototype.hasOwnProperty.call(EN_CATALOG.fallback, key) ? { text: EN_CATALOG.fallback[key], lang: "en" } : { text: key, lang: "en" }),
  product: "Claude Usage Monitor",
  page: "en",
  english: (key) => ({ text: Object.prototype.hasOwnProperty.call(EN_CATALOG.fallback, key) ? EN_CATALOG.fallback[key] : key, lang: "en" }),
  version: () => "",
};

class El {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.nodeType = 1;
    this._a = {};
    this._cls = new Set();
    this.children = [];
    this.childNodes = this.children;
    this.parentNode = null;
    this.firstChild = null;
    this.style = {};
    this.textContent = "";
    this.innerHTML = "";
    this.hidden = false;
    this.isConnected = true;
  }
  get id() { return this._a.id || ""; }
  set id(v) { this._a.id = String(v); }
  get className() { return Array.from(this._cls).join(" "); }
  set className(v) { this._cls = new Set(String(v).split(/\s+/).filter(Boolean)); }
  get classList() {
    const el = this;
    return {
      add: (...names) => names.forEach((n) => el._cls.add(n)),
      remove: (...names) => names.forEach((n) => el._cls.delete(n)),
      contains: (n) => el._cls.has(n),
      toggle: (n, on) => { if (on === undefined ? !el._cls.has(n) : on) { el._cls.add(n); } else { el._cls.delete(n); } },
    };
  }
  setAttribute(k, v) { this._a[k] = String(v); if (k === "class") { this.className = v; } }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this._a, k) ? this._a[k] : null; }
  hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this._a, k); }
  removeAttribute(k) { delete this._a[k]; }
  appendChild(n) { n.parentNode = this; this.children.push(n); return n; }
  insertBefore(n, ref) {
    n.parentNode = this;
    const at = ref ? this.children.indexOf(ref) : -1;
    if (at >= 0) { this.children.splice(at, 0, n); } else { this.children.push(n); }
    return n;
  }
  removeChild(n) { const at = this.children.indexOf(n); if (at >= 0) { this.children.splice(at, 1); } n.parentNode = null; return n; }
  remove() { if (this.parentNode) { this.parentNode.removeChild(this); } }
  addEventListener(type, fn) { (this._on = this._on || {})[type] = fn; }
  removeEventListener(type) { if (this._on) { delete this._on[type]; } }
  contains() { return false; }
  querySelector() { return null; }
  querySelectorAll() { return []; }
  closest() { return null; }
  matches() { return false; }
  cloneNode() { return new El(this.tagName); }
  focus() {}
  getContext() { return { measureText: () => ({ width: 10 }) }; }
  get offsetWidth() { return 100; }
}

/* One page: <html data-theme=...>, a manual clock with timers and animation frames, a session store, and the landmarks a
 * scenario asks for. No window.USAGE_MONITOR_FX. */
function world(theme, opts) {
  opts = opts || {};
  const w = { now: 0, timers: [], frames: [], timerId: 0, store: Object.assign({}, opts.store), observers: [], listeners: [], thrown: [] };
  const root = new El("html");
  root.setAttribute("data-theme", theme);
  const bySelector = {};
  const find = (el, id) => {
    if (el._a.id === id) { return el; }
    for (const child of el.children) { const hit = find(child, id); if (hit) { return hit; } }
    return null;
  };
  const doc = {
    documentElement: root, body: new El("body"), head: new El("head"), visibilityState: "visible",
    getElementById: (id) => find(root, id),
    querySelector: (selector) => bySelector[selector] || null,
    querySelectorAll: () => [],
    createElement: (tag) => new El(tag),
    createTextNode: (text) => ({ nodeType: 3, nodeValue: text }),
    createTreeWalker: () => ({ nextNode: () => null }),
    addEventListener: (type, fn) => w.listeners.push({ type, fn }),
    removeEventListener() {},
  };
  const sandbox = {
    console, Math, JSON, Object, Array, String, Number, RegExp, Set, Map, WeakMap, WeakRef, Promise, Date,
    parseFloat, parseInt, isFinite, isNaN, queueMicrotask,
    document: doc, NodeFilter: { SHOW_TEXT: 4 }, location: { hash: "#overview" },
    performance: { now: () => w.now },
    setTimeout: (fn, ms) => { const id = ++w.timerId; w.timers.push({ id, at: w.now + (ms || 0), fn }); return id; },
    clearTimeout: (id) => { w.timers = w.timers.filter((t) => t.id !== id); },
    requestAnimationFrame: (fn) => { w.frames.push(fn); return w.frames.length; },
    matchMedia: () => ({ matches: !!opts.reduced, addEventListener() {} }),
    getComputedStyle: () => ({ color: "", textShadow: "" }),
    MutationObserver: class { constructor(cb) { this.cb = cb; this.watching = null; w.observers.push(this); } observe(target) { this.watching = target; } disconnect() { this.watching = null; } },
    fetch: () => Promise.resolve({ ok: false }),
    sessionStorage: { getItem: (k) => (k in w.store ? w.store[k] : null), setItem: (k, v) => { w.store[k] = String(v); } },
    MonitorI18n: EN_CATALOG,                       // the catalog the page loads before any theme script (#87)
    addEventListener() {},
  };
  if (!opts.noWords) {
    sandbox.USAGE_MONITOR_WORDS = WORDS;           // what app.js sets before it adds any theme script (#101)
  }
  sandbox.window = sandbox;
  w.root = root;
  w.sandbox = sandbox;
  root.appendChild(doc.head);
  root.appendChild(doc.body);
  w.element = (id, tag) => { const el = new El(tag || "div"); el.id = id; doc.body.appendChild(el); return el; };
  w.landmark = (selector, el) => { bySelector[selector] = el; doc.body.appendChild(el); return el; };
  /* what a page left alone does next: every animation frame, then every timer in time order, until nothing is left */
  w.settle = () => {
    for (let guard = 0; (w.timers.length || w.frames.length) && guard < 5000; guard++) {
      const frames = w.frames;
      w.frames = [];
      frames.forEach((fn) => attempt(w, fn, w.now));
      w.timers.sort((a, b) => a.at - b.at);
      const next = w.timers.shift();
      if (next) { w.now = Math.max(w.now, next.at); attempt(w, next.fn); }
    }
    return !w.timers.length && !w.frames.length;
  };
  return w;
}

/* Runs fn; anything it throws is recorded (a page would log it and carry on) and answered as the message. */
function attempt(w, fn, arg) {
  try {
    fn(arg);
    return null;
  } catch (error) {
    const message = String(error && error.message ? error.message : error);
    w.thrown.push(message);
    return message;
  }
}

function load(w, theme) {
  const code = fs.readFileSync(path.join(webui, "themes", theme + ".js"), "utf8");
  vm.createContext(w.sandbox);
  let error = null;
  try {
    vm.runInContext(code, w.sandbox, { filename: theme + ".js" });
  } catch (e) {
    error = String(e && e.message ? e.message : e);
  }
  const hooks = (w.sandbox.USAGE_MONITOR_THEME_FX && w.sandbox.USAGE_MONITOR_THEME_FX[theme]) || null;
  return { error, hooks, engine: typeof w.sandbox.USAGE_MONITOR_FX };
}

function run(theme, opts, scenario) {
  const w = world(theme, opts);
  const main = w.element("main", "main");
  const screen = w.element("screen", "div");
  const result = { loaded: false, error: null, engine: null, hooks: [], startIsFunction: false };
  if (scenario) { scenario.before(w, { main, screen }); }
  const loaded = load(w, theme);
  result.error = loaded.error;
  result.engine = loaded.engine;
  result.loaded = loaded.error === null && loaded.hooks !== null;
  result.hooks = loaded.hooks ? Object.keys(loaded.hooks).sort() : [];
  result.startIsFunction = !!loaded.hooks && typeof loaded.hooks.start === "function";
  if (!result.startIsFunction) { return { result, w }; }
  result.start = attempt(w, loaded.hooks.start);                 // null: it did not throw
  result.restart = attempt(w, loaded.hooks.start);               // app.js calls start() again whenever the theme is applied
  result.settled = w.settle();                                   // the frames and timers it left behind
  result.thrown = w.thrown.slice();
  return { result, w, hooks: loaded.hooks };
}

const out = {};

// every theme with a script, so a new theme's is run from the day it lands
const THEMES = fs.readdirSync(path.join(webui, "themes")).filter((name) => name.endsWith(".js")).map((name) => name.slice(0, -3));

for (const theme of THEMES) {
  const plain = run(theme, {});
  out[theme] = plain.result;

  // a user who asked for reduced motion
  out[theme].reduced = run(theme, { reduced: true }).result;

  // the theme switched off and on again, as it is when another theme is chosen in Settings and then this one
  if (plain.hooks) {
    const w = plain.w;
    const watching = w.observers.filter((o) => o.watching === w.root);
    w.thrown.length = 0;
    for (const to of THEMES.filter((id) => id !== theme).concat([theme])) {
      w.root.setAttribute("data-theme", to);
      watching.forEach((o) => attempt(w, o.cb, []));
      w.settle();
    }
    out[theme].themeSwitch = { observers: watching.length, thrown: w.thrown.slice() };
  }
}

// Nostromo's boot has to finish and flag the session by itself, with nobody to tell it the page is ready
{
  const boot = run("nostromo", {}, { before: (w) => { w.element("boot", "div"); w.element("boot-text", "pre"); } });
  out.nostromoBoot = { start: boot.result.start, restart: boot.result.restart, thrown: boot.result.thrown, settled: boot.result.settled,
    flagged: boot.w.store["nm-boot-session"] === "1", overlayHidden: boot.w.sandbox.document.getElementById("boot").hasAttribute("hidden"),
    typed: boot.w.sandbox.document.getElementById("boot-text").textContent };
  // and with no words (a page whose app.js gave none, #101): the log is empty and the boot still ends
  const bare = run("nostromo", { noWords: true }, { before: (w) => { w.element("boot", "div"); w.element("boot-text", "pre"); } });
  out.nostromoBootNoWords = { thrown: bare.result.thrown, settled: bare.result.settled, flagged: bare.w.store["nm-boot-session"] === "1",
    overlayHidden: bare.w.sandbox.document.getElementById("boot").hasAttribute("hidden"),
    typed: bare.w.sandbox.document.getElementById("boot-text").textContent };
  const seen = run("nostromo", { store: { "nm-boot-session": "1" } }, { before: (w) => { w.element("boot", "div"); w.element("boot-text", "pre"); } });
  out.nostromoSeen = { thrown: seen.result.thrown, overlayHidden: seen.w.sandbox.document.getElementById("boot").hasAttribute("hidden") };
}

// Night City puts its decoration in the nav once (start() runs twice), and takes it out again when the theme goes
{
  let nav;
  const city = run("night_city", {}, { before: (w) => { nav = w.landmark(".nm-nav", new El("nav")); } });
  const w = city.w;
  const watching = w.observers.filter((o) => o.watching === w.root);
  const added = nav.children.length;
  const hiddenAtFirst = nav.children[0] ? nav.children[0].style.display : null;
  w.root.setAttribute("data-theme", "gates");
  watching.forEach((o) => attempt(w, o.cb, []));
  const afterOff = nav.children.length;
  w.root.setAttribute("data-theme", "night_city");
  watching.forEach((o) => attempt(w, o.cb, []));
  w.settle();
  out.nightCityDecoration = { added, hiddenAtFirst, afterOff, afterOn: nav.children.length, thrown: w.thrown.slice() };
}

// Starbase's opening needs the engine (FX.boot hands the page over at its end): with none, start() puts no overlay in the
// window and keeps no flag, however often it runs, and the theme leaving and coming back changes nothing (#68)
{
  const sb = run("starbase", {});
  const w = sb.w;
  const screen = w.sandbox.document.getElementById("screen");
  const watching = w.observers.filter((o) => o.watching === w.root);
  w.thrown.length = 0;
  for (const to of ["gates", "starbase"]) {
    w.root.setAttribute("data-theme", to);
    watching.forEach((o) => attempt(w, o.cb, []));
  }
  attempt(w, sb.hooks.start);
  w.settle();
  out.starbaseNoEngine = { overlays: screen.children.length, flags: Object.keys(w.store), observers: watching.length, thrown: w.thrown.slice() };
}

// Overseer's opening needs the engine as Starbase's does (#81): with none, start() puts no overlay in the window and keeps no
// flag, however often it runs, and the theme leaving and coming back changes nothing
{
  const ov = run("overseer", {});
  const w = ov.w;
  const screen = w.sandbox.document.getElementById("screen");
  const watching = w.observers.filter((o) => o.watching === w.root);
  w.thrown.length = 0;
  for (const to of ["gates", "overseer"]) {
    w.root.setAttribute("data-theme", to);
    watching.forEach((o) => attempt(w, o.cb, []));
  }
  attempt(w, ov.hooks.start);
  w.settle();
  out.overseerNoEngine = { overlays: screen.children.length, flags: Object.keys(w.store), observers: watching.length, thrown: w.thrown.slice() };
}

// Gates sets the percent sign of a big figure smaller (splitPercent), on the side the page's language writes it, with its
// space (#91). The figure is a page's text node that changed, as the observer hears of it.
{
  class Figure {
    constructor(text) { this.nodeType = 1; this.tagName = "DIV"; this.childNodes = []; this.isConnected = true; this.textContent = text; }
    get classList() { return { contains: (name) => name === "nm-big" }; }
    get firstChild() { return this.childNodes[0] || null; }
    get textContent() { return this.childNodes.map((n) => (n.nodeType === 3 ? n.nodeValue : n.textContent)).join(""); }
    set textContent(value) {
      this.childNodes = [{ nodeType: 3, nodeValue: String(value), parentNode: this, parentElement: this, isConnected: true, previousSibling: null }];
    }
    appendChild(n) { this.childNodes.push(n); n.parentNode = this; return n; }
    insertBefore(n, ref) {
      const at = ref ? this.childNodes.indexOf(ref) : -1;
      if (at >= 0) { this.childNodes.splice(at, 0, n); } else { this.childNodes.push(n); }
      n.parentNode = this;
      return n;
    }
    closest() { return null; }
    matches() { return false; }
  }
  const gates = run("gates", {});
  const w = gates.w;
  const screen = w.sandbox.document.getElementById("screen");
  const watching = w.observers.filter((o) => o.watching === screen);
  w.thrown.length = 0;
  out.gatesPercent = { observers: watching.length, split: {} };
  for (const text of ["13%", "100%", "34\u00a0%", "33,5\u00a0%", "1\u202f234\u00a0%", "%34", "%33,5", "13 %x", "Mon", "-%34", "34\u00a0",
    "34\u00a0\u00a0%"]) {
    const figure = new Figure(text);
    watching.forEach((o) => attempt(w, o.cb, [{ type: "characterData", target: figure.firstChild }]));
    out.gatesPercent.split[text] = figure.childNodes.map((n) => [n.nodeType === 3 ? "text" : n.tagName.toLowerCase(),
      n.nodeType === 3 ? n.nodeValue : n.textContent]);
  }
  out.gatesPercent.thrown = w.thrown.slice();
}

console.log(JSON.stringify(out));
