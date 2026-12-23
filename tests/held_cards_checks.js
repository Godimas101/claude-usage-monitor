"use strict";
/* A limit card the usage guard holds on (#128): runs the dashboard's real scripts (formats.js, charts.js, app.js) under node, the
 * way tests/webui_checks.js does, and draws every case of tests/held_cards.py on the Overview and on Limits (buildModel, as the
 * page builds them), in every look and in each page language, then once more with the case's guard taken away (the state
 * without its guard block: what the card was before #128). Prints one JSON object:
 *
 *   cards[lang][look][case][page]  each limit card: its key (data-card) and kind (data-limit); held (data-held); its classes;
 *                                  the words of its title row (.nm-sev, .nm-cap, Night City's screen-reader .nm-sr.nm-sev:
 *                                  [text, lang]); same (the card is byte for byte the guard-free one) and bodySame (all but
 *                                  its section's tag and its title row are); and where it is not the same, both versions of
 *                                  the tag and the title row
 *   heldOf                         heldOf asked directly where no card can ask it: no state, no reading, no limit, a placeholder
 *
 * tests/test_webui.py starts this with `node tests/held_cards_checks.js <webui folder> <cases.json>` (the cases serialised as
 * /api/state sends them, the page languages' locales, the pseudo-locale's catalog) and asks the skins what the same states'
 * rows say. Nothing here needs a browser, a window, the network or a timer; every input is made up.
 */
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const [webui, inputFile] = process.argv.slice(2);
const INPUT = JSON.parse(fs.readFileSync(inputFile, "utf8"));
const NOW = Date.parse(INPUT.now);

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

const own = (file) => {
  const data = JSON.parse(fs.readFileSync(file, "utf8"));
  return Object.fromEntries(Object.entries(data).filter(([key]) => !key.startsWith("_")));
};
const ENGLISH = own(path.join(webui, "i18n", "en.json"));

/* The page in a language: its catalog (the shipped one, the pseudo-locale's, or none: English stands in) and its locale. */
function load(lang) {
  const spec = INPUT.langs[lang];
  const strings = spec.catalog === "none" || spec.catalog === "en" ? {} : spec.catalog === "pseudo" ? INPUT.pseudo
    : own(path.join(webui, "i18n", spec.catalog + ".json"));
  const catalog = { language: spec.locale.language, strings, fallback: ENGLISH };
  const query = (sel) => (sel === 'meta[name="monitor-locale"]' ? { getAttribute: (k) => (k === "content" ? JSON.stringify(spec.locale) : null) } : null);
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
  return { P: box.__USAGE_MONITOR_TEST__.api, root: doc.documentElement };
}

const word = (re, html) => {
  const m = re.exec(html);
  return m ? [m[2], m[1] || null] : null;
};

/* A limit card's parts, as the checks read them. */
function readCard(key, html, bare) {
  const open = (/^<section\b[^>]*>/.exec(html) || [""])[0];
  const head = (/<div class="nm-card-t">([\s\S]*?)<\/div>/.exec(html) || ["", ""])[1];
  const bareOpen = (/^<section\b[^>]*>/.exec(bare) || [""])[0];
  const bareHead = (/<div class="nm-card-t">([\s\S]*?)<\/div>/.exec(bare) || ["", ""])[1];
  const body = (markup) => markup.slice(markup.indexOf("</div>", markup.indexOf('<div class="nm-card-t">')));
  const card = {
    key, kind: (/\sdata-limit="([^"]*)"/.exec(open) || [])[1] || null, held: /\sdata-held=""/.test(open),
    cls: ((/\sclass="([^"]*)"/.exec(open) || [])[1] || "").split(/\s+/).filter(Boolean),
    sev: word(/<span class="nm-sev"(?: lang="([^"]*)")?>([^<]*)<\/span>/, head),
    cap: word(/<span class="nm-cap"(?: lang="([^"]*)")?>([^<]*)<\/span>/, head),
    sr: word(/<span class="nm-sr nm-sev"(?: lang="([^"]*)")?>([^<]*)<\/span>/, head),
    same: html === bare, bodySame: body(html) === body(bare),
  };
  if (!card.same) {
    Object.assign(card, { open, head, bareOpen, bareHead });
  }
  return card;
}

/* The page's limit cards in a page model, by their key (data-card). */
function limitCards(P, page) {
  return P.buildModel(page).cards.filter((p) => /^limit-/.test(p.key)).map((p) => [p.key, p.html]);
}

const out = { cards: {}, heldOf: {} };
for (const lang of Object.keys(INPUT.langs)) {
  const { P, root } = load(lang);
  out.cards[lang] = {};
  for (const [look, theme, variant] of INPUT.looks) {
    root.setAttribute("data-theme", theme);
    root.setAttribute("data-variant", variant);
    const seen = out.cards[lang][look] = {};
    for (const c of INPUT.cases) {
      const state = Object.assign({}, c.state, c.page.status ? { status: c.page.status } : {});
      const draw = (s) => {
        Object.assign(P.S, { data: { state: s, model_names: {}, settings: {} }, stats: {}, settings: {}, linkOk: c.page.link === false ? false : true });
        return { overview: limitCards(P, "overview"), limits: limitCards(P, "limits") };
      };
      const drawn = draw(state);
      const bare = draw(Object.assign({}, state, { guard: {} }));
      seen[c.name] = {};
      for (const page of ["overview", "limits"]) {
        seen[c.name][page] = drawn[page].map(([key, html], i) => {
          if (!bare[page][i] || bare[page][i][0] !== key) {
            throw new Error(`${lang}/${look}/${c.name}/${page}: the guard-free page has other cards`);
          }
          return readCard(key, html, bare[page][i][1]);
        });
      }
    }
  }
  root.removeAttribute("data-theme");
  root.removeAttribute("data-variant");
  if (lang === "en") {
    // heldOf where no card can ask it: before any state, a state with no reading, no limit, a placeholder; and, for the
    // contrast, the case that holds (the session, its cap) with the link up and then lost
    const held = INPUT.cases.find((c) => c.name === "critical").state;
    const session = held.usage.limits[0];
    const ask = (data, link, limit) => {
      Object.assign(P.S, { data, linkOk: link });
      return P.heldOf(limit);
    };
    out.heldOf = {
      noState: ask(null, true, session),
      noReading: ask({ state: Object.assign({}, held, { usage: null }) }, true, session),
      noLimit: ask({ state: held }, true, null),
      placeholder: ask({ state: held }, true, Object.assign({}, session, { placeholder: true })),
      noPercent: ask({ state: held }, true, Object.assign({}, session, { percent: null })),
      held: ask({ state: held }, true, session),
      firstPoll: ask({ state: held }, null, session),
      lost: ask({ state: held }, false, session),
    };
  }
}
process.stdout.write(JSON.stringify(out));
