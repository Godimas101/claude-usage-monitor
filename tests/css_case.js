"use strict";
/* The letter case a look's stylesheets give an element: text-transform as the browser's cascade decides it (#97, #98).
 *
 * A look's sheets (its theme sheet, motion.css and every theme's motion sheet, as index.html links them) are read rule by rule.
 * For an element, the author rules whose selectors match it (tests/mini_dom.js's matching, :root read as html) give their
 * text-transform by importance, specificity and order. Without one, a button, an input, a select or a textarea takes the
 * browser's own sheet's `text-transform: none` (Chromium's html.css), and any other element its parent's value (the property
 * is inherited), as a browser's cascade does. A text-transform inside an at-rule, on ::first-letter or ::first-line, or behind a
 * pseudo-class this cannot judge is an error, so no rule is skipped unread.
 *
 * Used by tests/webui_checks.js (the update texts, #97) and tests/page_words.js (the page's English in every look, #98). Run on
 * its own, it reads the words the looks' sheets draw with `content`, as drawn (--words, --record-words: #101, at the end).
 */
const fs = require("fs");
const path = require("path");
const DOM = require("./mini_dom.js");

const AS_DRAWN_FALSE = new Set(["hover", "focus", "focus-visible", "focus-within", "active", "empty"]);  // never true of these texts as drawn
// The motion sheets in index.html's order; tests/test_webui.py holds the list to the page's links, so a new theme's is not missed.
const SHEETS = (theme) => ["themes/" + theme + ".css", "motion.css", "themes/nostromo.motion.css", "themes/night_city.motion.css",
  "themes/gates.motion.css", "themes/starbase.motion.css", "themes/overseer.motion.css"];
// The elements the browser's own sheet resets to text-transform: none (they do not inherit their parent's case).
const UA_RESET = new Set(["button", "input", "select", "textarea"]);

function splitTopLevel(text, sep) {
  const out = [];
  let depth = 0;
  let quote = null;
  let start = 0;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quote) { if (c === quote) { quote = null; } continue; }
    if (c === '"' || c === "'") { quote = c; } else if (c === "(" || c === "[") { depth++; } else if (c === ")" || c === "]") { depth--; }
    else if (c === sep && depth === 0) { out.push(text.slice(start, i)); start = i + 1; }
  }
  out.push(text.slice(start));
  return out.map((part) => part.trim()).filter(Boolean);
}

function declared(body, property) {
  let found = null;
  for (const declaration of splitTopLevel(body, ";")) {
    const colon = declaration.indexOf(":");
    if (colon > 0 && declaration.slice(0, colon).trim().toLowerCase() === property) {
      const value = declaration.slice(colon + 1).trim();
      const important = /!\s*important$/i.test(value);
      if (!found || important || !found.important) {
        const raw = value.replace(/!\s*important$/i, "").trim();
        found = { value: raw.toLowerCase(), raw, important };
      }
    }
  }
  return found;
}

function specificity(selector) {
  let a = 0;
  let b = 0;
  let c = 0;
  let rest = selector.replace(/\[[^\]]*\]/g, () => { b += 1; return " "; });
  rest = rest.replace(/:not\(([^()]*)\)/g, (whole, inner) => { const [x, y, z] = specificity(inner); a += x; b += y; c += z; return " "; });
  rest = rest.replace(/::?(before|after|placeholder|selection|marker|backdrop)\b/g, () => { c += 1; return " "; });
  rest = rest.replace(/#[\w-]+/g, () => { a += 1; return " "; });
  rest = rest.replace(/\.[\w-]+/g, () => { b += 1; return " "; });
  rest = rest.replace(/:[\w-]+/g, () => { b += 1; return " "; });
  rest.replace(/(^|[\s>+~])([A-Za-z][\w-]*)/g, (whole) => { c += 1; return whole; });
  return [a, b, c];
}

function caseRule(selector, where) {
  const bare = selector.replace(/\[[^\]]*\]/g, "");
  if (/::?(first-letter|first-line)\b/.test(bare)) {
    throw new Error(where + ": " + selector + " sets the case of a first letter or line, which the case check cannot judge");
  }
  if (/::?(before|after|placeholder|selection|marker|backdrop)\b/.test(bare)) {
    return null;                                               // generated text, not the element's own
  }
  for (const m of bare.matchAll(/(?<!:):([\w-]+)/g)) {
    if (m[1] !== "not" && m[1] !== "root" && !AS_DRAWN_FALSE.has(m[1])) {
      throw new Error(where + ": " + selector + " has :" + m[1] + ", which the case check cannot judge");
    }
  }
  return { test: DOM.compile(selector.replace(/:root\b/g, "html")), spec: specificity(selector) };
}

/* Every rule of a theme's look that sets text-transform: {test, spec, selector, sheet, value, important, order}. */
function caseRules(webui, theme) {
  const rules = [];
  for (const sheet of SHEETS(theme)) {
    const css = fs.readFileSync(path.join(webui, sheet), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    const block = (text, at) => {
      let i = 0;
      while (i < text.length) {
        const open = text.indexOf("{", i);
        if (open < 0) { break; }
        const prelude = text.slice(i, open).trim();
        let depth = 0;
        let j = open;
        for (; j < text.length; j++) {
          if (text[j] === "{") { depth += 1; } else if (text[j] === "}") { depth -= 1; if (depth === 0) { break; } }
        }
        const body = text.slice(open + 1, j);
        i = j + 1;
        if (prelude.startsWith("@")) {
          if (/^@(media|supports|container|layer|scope)\b/.test(prelude)) { block(body, prelude); }
          continue;                                            // @keyframes, @font-face: no element's case
        }
        const transform = declared(body, "text-transform");
        if (transform === null) { continue; }
        if (at) { throw new Error(sheet + ": a text-transform inside " + at + " (" + prelude + "), which the case check cannot judge"); }
        for (const selector of splitTopLevel(prelude, ",")) {
          const rule = caseRule(selector, sheet);
          if (rule) { rules.push({ ...rule, selector, sheet, value: transform.value, important: transform.important, order: rules.length }); }
        }
      }
    };
    block(css, "");
  }
  return rules;
}

/* The author rule that wins on node itself, or null. */
function winner(node, rules) {
  const rank = (r) => [r.important ? 1 : 0, ...r.spec, r.order];
  const higher = (x, y) => { for (let i = 0; i < x.length; i++) { if (x[i] !== y[i]) { return x[i] > y[i]; } } return false; };
  let best = null;
  for (const rule of rules) {
    if (rule.test(node) && (!best || higher(rank(rule), rank(best)))) { best = rule; }
  }
  return best && best.value !== "inherit" && best.value !== "unset" ? best : null;
}

/* The case el is drawn in: {value, by}. value is "none", "uppercase" or another text-transform; by names the rule (with
 * " (inherited)" when it is an ancestor's) or the browser's own sheet. memo, a Map, may hold what earlier calls found. */
function caseOf(el, rules, memo) {
  const chain = [];                                            // the elements that take their case from an ancestor
  let found = null;
  let node = el;
  for (; node && node.nodeType === 1; node = node.parentNode) {
    if (memo && memo.has(node)) {
      found = memo.get(node);
      break;
    }
    const best = winner(node, rules);
    if (best) {
      found = { value: best.value === "initial" ? "none" : best.value, by: best.sheet + " " + best.selector };
    } else if (UA_RESET.has(node.localName)) {
      found = { value: "none", by: "the browser's own sheet (" + node.localName + ")" };
    }
    if (found) {
      if (memo) { memo.set(node, found); }
      break;
    }
    chain.push(node);
  }
  found = found || { value: "none", by: "" };
  const inherited = { value: found.value, by: found.by ? found.by.replace(/ \(inherited\)$/, "") + " (inherited)" : "" };
  if (memo) { chain.forEach((n) => memo.set(n, inherited)); }
  return chain.length ? inherited : found;
}

/* text as an element drawn in `value` shows it (English: the case of the text's own language, which the page's records are). */
function shownIn(text, value) {
  return value === "uppercase" ? text.toUpperCase() : value === "lowercase" ? text.toLowerCase() : text;
}

// ── The words a look's sheets draw with `content` (#101) ─────────────────────────────────────────────────────────────

const WORD_LOOKS = [
  { name: "nostromo", theme: "nostromo", variant: "amber" },
  { name: "night_city", theme: "night_city", variant: "blackwall" },
  { name: "edgerun", theme: "night_city", variant: "edgerun" },
  { name: "gates-dark", theme: "gates", variant: "blue-dark" },
  { name: "gates-light", theme: "gates", variant: "blue-light" },
];
const PSEUDO = /::?(before|after)$/;

/* Every style rule of a look's sheets, in cascade order: {sheet, prelude, body, at, order}. at: the at-rule around it ("" when
 * none). */
function styleRules(webui, theme) {
  const rules = [];
  for (const sheet of SHEETS(theme)) {
    const css = fs.readFileSync(path.join(webui, sheet), "utf8").replace(/\r\n/g, "\n").replace(/\/\*[\s\S]*?\*\//g, "");
    const block = (text, at) => {
      let i = 0;
      while (i < text.length) {
        const open = text.indexOf("{", i);
        if (open < 0) { break; }
        const prelude = text.slice(i, open).trim();
        let depth = 0;
        let j = open;
        for (; j < text.length; j++) {
          if (text[j] === "{") { depth += 1; } else if (text[j] === "}") { depth -= 1; if (depth === 0) { break; } }
        }
        const body = text.slice(open + 1, j);
        i = j + 1;
        if (prelude.startsWith("@")) {
          if (/^@(media|supports|container|layer|scope)\b/.test(prelude)) { block(body, prelude); }
          continue;
        }
        rules.push({ sheet, prelude, body, at, order: rules.length });
      }
    };
    block(css, "");
  }
  return rules;
}

/* The strings of a `content` value, decoded (CSS escapes: a backslash and up to six hex digits with one optional space, or a
 * backslash and the character), before any "/" (the alt text). [] when the value holds no string (var(), attr(), none). */
function contentStrings(value) {
  const out = [];
  for (let i = 0; i < value.length; i++) {
    const c = value[i];
    if (c === "/") { break; }
    if (c !== '"' && c !== "'") { continue; }
    let text = "";
    for (i += 1; i < value.length && value[i] !== c; i++) {
      if (value[i] !== "\\") { text += value[i]; continue; }
      const hex = /^[0-9a-fA-F]{1,6}\s?/.exec(value.slice(i + 1));
      if (hex) { text += String.fromCodePoint(parseInt(hex[0], 16)); i += hex[0].length; } else { i += 1; text += value[i]; }
    }
    out.push(text);
  }
  return out;
}

/* The look's own page as the server serves it (index.html, its theme and variant on <html>). */
function lookShell(webui, look) {
  const html = fs.readFileSync(path.join(webui, "index.html"), "utf8").replace(/\r\n/g, "\n")
    .replace(/<html\b[^>]*>/, '<html lang="en" data-theme="' + look.theme + '" data-variant="' + look.variant + '">');
  return DOM.createDocument(html, { width: 1184 });
}

/* An element for a host selector: the page's own when it has one, else a chain of elements made from the selector's
 * compounds under #main (where every host of a CSS word sits), its first compound the root when it names html or :root.
 * Gives {el, made} (made: the top of the chain to take out again), or null when the selector cannot match in this look. */
function hostFor(doc, selector) {
  const test = DOM.compile(selector.replace(/:root\b/g, "html"));
  const real = doc.querySelectorAll(selector.replace(/:root\b/g, "html")).filter(test)[0];
  if (real) { return { el: real, made: null }; }
  const parts = splitTopLevel(selector.replace(/\s*([>+~])\s*/g, " $1 "), " ");
  let parent = doc.getElementById("main");
  let made = null;
  let el = null;
  parts.forEach((part, i) => {
    if (part === ">") { return; }
    if (part === "+" || part === "~") { throw new Error(selector + ": a sibling combinator, which the words check cannot place"); }
    if (i === 0 && /^(html|:root)\b/.test(part)) { parent = doc.documentElement; return; }
    const tag = /^[A-Za-z][\w-]*/.exec(part);
    el = doc.createElement(tag ? tag[0] : "div");
    const bare = part.replace(/:not\([^()]*\)/g, "");
    for (const m of bare.matchAll(/\.([\w-]+)/g)) { el.classList.add(m[1]); }
    for (const m of bare.matchAll(/#([\w-]+)/g)) { el.setAttribute("id", m[1]); }
    for (const m of bare.matchAll(/\[\s*([\w-]+)\s*(?:=\s*(?:"([^"]*)"|'([^']*)'|([^\]\s]+)))?\s*\]/g)) {
      el.setAttribute(m[1], m[2] !== undefined ? m[2] : m[3] !== undefined ? m[3] : m[4] !== undefined ? m[4] : "");
    }
    parent.appendChild(el);
    made = made || el;
    parent = el;
  });
  if (el && test(el)) { return { el, made }; }
  if (made) { made.parentNode.removeChild(made); }
  return null;
}

/* The rule that wins a property on a host's pseudo-element (::before or ::after), or null. */
function pseudoWinner(rules, host, pseudo, property) {
  let best = null;
  const rank = (r) => [r.important ? 1 : 0, ...r.spec, r.order];
  const higher = (x, y) => { for (let i = 0; i < x.length; i++) { if (x[i] !== y[i]) { return x[i] > y[i]; } } return false; };
  for (const rule of rules) {
    const found = declared(rule.body, property);
    if (!found) { continue; }
    for (const selector of splitTopLevel(rule.prelude, ",")) {
      const m = PSEUDO.exec(selector);
      if (!m || "::" + m[1] !== pseudo) { continue; }
      const hostSel = selector.slice(0, m.index).trim() || "*";
      if (!DOM.compile(hostSel.replace(/:root\b/g, "html"))(host)) { continue; }
      const cand = { rule, selector, value: found.value, raw: found.raw, important: found.important, spec: specificity(selector), order: rule.order };
      if (!best || higher(rank(cand), rank(best))) { best = cand; }
    }
  }
  return best;
}

/* The custom properties a sheet's :root rules set, as written: {name: value} (#101: the words' sheet, i18n.page_css). */
function rootVars(file) {
  const css = fs.readFileSync(file, "utf8").replace(/\r\n/g, "\n").replace(/\/\*[\s\S]*?\*\//g, "");
  const vars = {};
  let i = 0;
  while (i < css.length) {
    const open = css.indexOf("{", i);
    if (open < 0) { break; }
    const prelude = css.slice(i, open).trim();
    let j = open + 1;
    for (let quote = null; j < css.length && (quote || css[j] !== "}"); j++) {
      if (quote) { if (css[j] === "\\") { j++; } else if (css[j] === quote) { quote = null; } } else if (css[j] === '"' || css[j] === "'") { quote = css[j]; }
    }
    if (prelude === ":root") {
      for (const declaration of splitTopLevel(css.slice(open + 1, j), ";")) {
        const colon = declaration.indexOf(":");
        if (colon > 0 && declaration.slice(0, colon).trim().startsWith("--")) { vars[declaration.slice(0, colon).trim()] = declaration.slice(colon + 1).trim(); }
      }
    }
    i = j + 1;
  }
  return vars;
}

/* A content value with each var(--nm-word-...) replaced by the variable's value (vars); one the words' sheet lacks is an error.
 * Other variables (Gates' icons, --g-ico) hold no words and stay as written. */
function resolveVars(value, vars, where) {
  return value.replace(/var\(\s*(--nm-word-[\w-]+)\s*\)/g, (whole, name) => {
    if (!vars || !Object.prototype.hasOwnProperty.call(vars, name)) {
      throw new Error(where + ": content " + value + " reads " + name + ", which no --vars sheet sets");
    }
    return vars[name];
  });
}

/* Every word a look's sheets draw with `content` (a string holding a letter, on ::before or ::after), as drawn: for each
 * selector of such a rule, its host (hostFor), the rule that wins the pseudo-element's content there and the text-transform
 * it takes (its own rule's, else its host's: the property is inherited). One entry per winning rule and look: {look, sheet,
 * selector, pseudo, host, content (as written), text, case, drawn}. A word inside an at-rule is an error (no rule unread).
 * vars (#101: rootVars of the words' sheet): a content that reads a variable (var(--nm-word-...)) is read through it, its text
 * the variable's string (before any "/", the alt text); without vars such a content is an error, never a word left out. */
function cssWords(webui, vars) {
  const words = [];
  const wanted = new Set();
  const placed = new Set();
  for (const look of WORD_LOOKS) {
    const doc = lookShell(webui, look);
    const rules = styleRules(webui, look.theme);
    const cases = caseRules(webui, look.theme);
    const seen = new Set();
    for (const rule of rules) {
      const content = declared(rule.body, "content");
      if (!content || !contentStrings(resolveVars(content.raw, vars, rule.sheet)).some((s) => /\p{L}/u.test(s))) { continue; }
      if (rule.at) { throw new Error(rule.sheet + ": a word in content inside " + rule.at + ", which the words check cannot judge"); }
      for (const selector of splitTopLevel(rule.prelude, ",")) {
        const m = PSEUDO.exec(selector);
        if (!m) { throw new Error(rule.sheet + ": " + selector + " draws a word with content outside ::before and ::after"); }
        const pseudo = "::" + m[1];
        const hostSel = selector.slice(0, m.index).trim();
        wanted.add(rule.sheet + " " + selector);
        const host = hostFor(doc, hostSel);
        if (!host) { continue; }                                // a rule of another theme's look
        const win = pseudoWinner(rules, host.el, pseudo, "content");
        const own = pseudoWinner(rules, host.el, pseudo, "text-transform");
        const text = contentStrings(resolveVars(win.raw, vars, win.rule.sheet)).join("");
        const value = own && own.value !== "inherit" && own.value !== "unset" ? (own.value === "initial" ? "none" : own.value)
          : caseOf(host.el, cases).value;
        const key = win.rule.sheet + " " + win.selector;
        if (host.made) { host.made.parentNode.removeChild(host.made); }
        placed.add(rule.sheet + " " + selector);
        if (seen.has(key) || !/\p{L}/u.test(text)) { continue; }
        seen.add(key);
        words.push({ look: look.name, sheet: win.rule.sheet, selector: win.selector, pseudo,
          host: win.selector.slice(0, PSEUDO.exec(win.selector).index).trim(), content: win.raw, text, case: value,
          drawn: shownIn(text, value) });
      }
    }
  }
  // a word's selector that found its host in no look (one this cannot read) is an error, not a word left out
  wanted.forEach((key) => { if (!placed.has(key)) { throw new Error(key + ": a word whose selector found its host in no look"); } });
  return words;
}

const WORDS_FIXTURE = path.join(__dirname, "fixtures", "css_words_english.json");

/* The record: the looks, then one word a line. */
function formatWords(record) {
  return "{\n" +
    ' "_about": ' + JSON.stringify(record._about) + ",\n" +
    ' "looks": ' + JSON.stringify(record.looks) + ",\n" +
    ' "words": [\n' + record.words.map((w, i) => "  " + JSON.stringify(w) + (i < record.words.length - 1 ? "," : "")).join("\n") + "\n ]\n}\n";
}

/*   node tests/css_case.js <webui folder> --words          prints the words the looks' sheets draw with content (cssWords)
 *   node tests/css_case.js <webui folder> --words --vars <sheet>
 *                                                          the same, each var(--name) read from the :root rule of <sheet>
 *                                                          (#101: the words' sheet a page loads, i18n.page_css)
 *   node tests/css_case.js <webui folder> --record-words   writes tests/fixtures/css_words_english.json from them, on the
 *                                                          code at 923f04d (a copy of it: git archive), refused once it exists */
if (require.main === module) {
  const webui = process.argv[2];
  const record = process.argv.includes("--record-words");
  if (!webui || !(record || process.argv.includes("--words"))) {
    throw new Error("usage: node tests/css_case.js <webui folder> --words [--vars <sheet>] | --record-words");
  }
  const vars = process.argv.includes("--vars") ? rootVars(process.argv[process.argv.indexOf("--vars") + 1]) : null;
  const words = {
    _about: ["The words the looks' stylesheets drew with CSS content before #101 moved them into the catalog: in each look, " +
      "each rule whose content string holds a letter, on the host the rule's selector names (the page's own element, else " +
      "one made from the selector under #main), with the text-transform its pseudo-element takes there (its host's, " +
      "inherited) and the word as drawn. tests/css_case.js --record-words on the code at 923f04d (a copy of it). Each word: " +
      "look, sheet, selector and pseudo-element of the rule that wins the content, host, the content as written, its text, " +
      "case and drawn. Never re-recorded."],
    looks: WORD_LOOKS, words: cssWords(webui, vars),
  };
  if (record) {
    if (fs.existsSync(WORDS_FIXTURE)) {
      throw new Error(WORDS_FIXTURE + " exists: the record is made once, from the code before the change");
    }
    fs.writeFileSync(WORDS_FIXTURE, formatWords(words));
    process.stdout.write(JSON.stringify({ recorded: WORDS_FIXTURE, words: words.words.length }) + "\n");
  } else {
    process.stdout.write(JSON.stringify(words) + "\n");
  }
}

module.exports = { caseRules, caseOf, shownIn, SHEETS, UA_RESET, cssWords, contentStrings, rootVars };
