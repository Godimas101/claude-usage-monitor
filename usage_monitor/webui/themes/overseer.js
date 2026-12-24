/* overseer.js: the Overseer flavour of the dashboard's motion layer (#81), a companion to overseer.motion.css.
 *
 * Calm, as the style guide's section 7 asks: the page head and the cards fade in together over 300 ms and the bars fill once
 * from the left over 300 ms, and the header's needles rise from 0 with the entrance that opens the page (#127: app.js decides,
 * overseer.motion.css moves them); nothing moves after that but a needle that turns to a new reading (240 ms, #127), a
 * number that changes in place and History's comparison when it turns (#129), nothing loops and nothing blinks. A figure
 * whose data has just arrived fades in over 150 ms, and so does a card's number that changed in place (NUMBERS) and the
 * comparison when it turns (overseer.motion.css alone: app.js draws it anew). On the pointer a screen's lines brighten one
 * step (a card's outline and its head's rule, a tab's word) and the grey metal does not change. All of that is CSS: this
 * script gives the motion layer (motion.js) a director with no text effect, whose bars take the engine's 300 ms fill timing
 * (barMs), and says which numbers changed in place (arrived).
 *
 * The opening is the terminal hack (the guide's 7.1, option B of #84 as Chris approved it): it plays on the dashboard's own
 * case, measured on the page laid out under the curtain, with no metal of its own, and goes up only once that case is in (the
 * colour keys, every picture of the case, the fonts, the access screen's collar and the screens' grain: caseIn(), keysIn(),
 * partsIn(), collarIn() and grainIn()), so nothing on the metal or the glass changes while it plays; the curtain shows the
 * case dark only from then (#screen.ov-case-in, once the keys, the case's pictures and the fonts are in). The dashboard's
 * small screens are covered dark and its LINK lamp's lens is out; the big screen stands in the main screen's place on the
 * same glass and powers on to a memory dump, three columns of addresses and symbol junk with eleven words hidden in it; the
 * access panel stands in DATA HEALTH's box (which waits under it, and the knob group where the panel reaches it): the prompt
 * printed on the metal, a small screen in a collar of the case's, and four lamps with TRIES printed above them. Three guesses
 * at the access code are typed in turn on the small screen; each miss logs one line with how many letters are in the right
 * place (inPlace(), worked out here, never stored) and puts out a lamp, and the third guess is the code: CODE ACCEPTED. At
 * the hand-over the panel gives DATA HEALTH back in one step, and the dashboard's screens and lamp come on as the page
 * enters. About 2.5 s, no flash, no sound, the same in all five colours. The dump is the same every run (a seeded hash, no
 * Math.random) and nothing reflows: every line and row is laid out at the start and shown in place. It plays once per browser
 * session (ov-boot-session), never under reduced motion or with Nostromo's sheet standing in for overseer.css (#82's rescue),
 * and a switch to the look waits for its case under the same dark console as a first open (motion.js raises the curtain with
 * the switch); a click, Esc, Enter or Space skips to the hand-over, and a resize ends it at once (a font that comes in late
 * places its covers again). Its words are the catalog's (window.USAGE_MONITOR_WORDS, which app.js sets before it adds this
 * file), stored in capitals and never cased here; a language's word list that breaks the puzzle's rules gives way to
 * English's, marked lang="en".
 *
 * Without motion.js it registers start alone, the page is complete and still, and no opening plays.
 */
(function () {
  "use strict";

  var THEME = "overseer";
  var ROOT = document.documentElement;
  var FX = window.USAGE_MONITOR_FX || null;
  var WORDS = window.USAGE_MONITOR_WORDS || null;

  // ── the director: no text effects ───────────────────────────────────────────────

  /* A figure whose data has just arrived, or a number that changed in place (#129), wears .fx-land for this long; the sheet
   * fades it in over 150 ms. */
  var LAND_MS = 190;

  function landing(owner, el, at) {
    el.classList.add("fx-land");             // now, before the frame that first shows the figure
    return {
      owner: owner,
      update: function (t) {
        if (t < at + LAND_MS) {
          return false;
        }
        el.classList.remove("fx-land");
        return true;
      },
      cancel: function () { el.classList.remove("fx-land"); }
    };
  }

  /* Every card starts at once (c0 0, step 0): they fade in together over 300 ms, and each bar fills from the left over barMs on
   * the engine's decelerate curve. A heat map's wipe takes 4 ms a column and 400 ms at most, so fx-run stays for 400 ms (and
   * 40). No group of the page is typed or rolled; the fallback group is an arriving figure's. */
  var dir = FX ? FX.director({
    id: THEME, c0: 0, step: 0, total: 400, landMs: 400, barMs: 300, ghost: false, defer: false,
    head: [],
    card: [],
    fallback: { at: 0 },
    make: function (owner, el, at) {
      return landing(owner, el, at);
    }
  }) : null;

  /* The numbers that fade when they change in place (#129; the guide's 7: "a change in value fades the number over 150 ms"):
   * the figures an arrival fades (motion.js's num slots) in a card that app.js fills in place: a card's big figure, a stat
   * tile's figure, a mix row's value and a key-value grid's value. Not History's comparison, which is not filled in place: app.js
   * draws it anew when it turns to the next one (every 8 s), marked .is-in, and overseer.motion.css fades it in then, as the
   * shipped looks' sheets do (Chris, 2026-12-24). What an arrival lets just appear (a line of words, a table cell) changes at
   * once, and so do the header (its age ticks every second; its needles turn, #127) and the sidebar, which are not cards. */
  var NUMBERS = ".nm-big, .nm-stat-v, .nm-mrow .v, .nm-kv-grid .nm-kv b";

  /* app.js's arrive(card, info): the card's numbers arrived or changed in place. The arrivals are the engine's (FX.noticeCard: a
   * placeholder that got its figure, #81). A number that changed in place, which app.js marks data-fresh (its text is not the
   * one it showed), fades in over the same 150 ms, wearing .fx-land as long as an arrival does: the new number comes up from
   * nothing at once, and the old one never fades out first, which would hold a number the data no longer says. A number that
   * shows what it showed is not marked and does not fade. Nothing fades under reduced motion (app.js does not call this then
   * either: the number changes at once), in a hidden page or once another look has the page. Nor in a card app.js marks
   * data-ingesting, Efficiency's pipeline card while the monitor reads its transcripts: a backfill changes its numbers at every
   * poll (Chris, 2026-12-24); once the reading is done they fade as the others do, and an arrival there still lands. */
  function arrived(card) {
    FX.noticeCard();
    if (!card || typeof card.querySelectorAll !== "function" || ROOT.getAttribute("data-theme") !== THEME || reducedMotion() ||
        document.visibilityState === "hidden" || card.hasAttribute("data-ingesting")) {
      return;
    }
    var main = document.getElementById("main");
    var at = window.performance.now();
    Array.prototype.forEach.call(card.querySelectorAll(NUMBERS), function (el) {
      if (el.hasAttribute("data-fresh") && !el.hasAttribute("data-pending") && !el.classList.contains("fx-land")) {
        FX.jobs.add(landing(main, el, at));    // owned by #main, as an arrival is: the engine's cancel(main) ends it at once
      }
    });
  }

  // ── the opening: the terminal hack ──────────────────────────────────────────────

  /* Milliseconds from the start of the overlay (the guide's 7.1, the demo's OH): the screens fade on over 200 ms (the lamps'
   * lit lenses with them); the big screen's head types from 200 ms, 3.5 ms a step (a letter, the whole version, or the rule);
   * 30 ms before the dump and before the small screen's input line; a dump row every 12 ms; a guess starts at 900, 1200 and
   * 1500 ms, is typed 20 ms a letter and entered 200 ms after it starts; the hand-over at 2150 ms gives DATA HEALTH back in one
   * step (the access panel and the big screen's dark go) and fades the overlay over 300 ms with the page's entrance under it,
   * and the overlay goes 40 ms after the fade. */
  var OH = { on: 200, print: 200, perChar: 3.5, lineGap: 30, rowStep: 12, guess: [900, 1200, 1500], key: 20, enter: 200,
    handover: 2150, fade: 300, removed: 2490 };
  var FAILSAFE_MS = OH.removed + 500;        // the overlay goes whatever happens

  /* The dump: three columns, each row an address (four hex digits and two spaces, no 0x) and 16 characters of junk from 30
   * symbols (no letter and no digit, so the words are the only letters in it, and no upright | either: ~ stands in its place,
   * so an upright stroke on the screen is never junk); addresses 0x10 a row, each column in a region of its own (C1A0, 7E40 and
   * 3B10: three windows on memory, not one run of it). A word stands with a space either side (the pick's box sits in those
   * spaces). The list's n-th word takes the n-th slot [column, row, position in the row]; every slot's row is under 12, so the
   * short screen's 12 rows show them all, and every position is 1 to 7, so a word of up to 8 letters fits (position + length
   * + 1 <= 16). 20 rows where the big screen, its rim included, is at least 550 px tall, else 12. Four tries, as lamps. */
  var HACK = {
    bases: [0xC1A0, 0x7E40, 0x3B10], width: 16, cols: 3, tries: 4, rows: 20, shortRows: 12, tallAt: 550, guesses: 3,
    junk: "!@#$%^&*()-_=+[]{}<>~\\;:'\",./?",
    slots: [[0, 2, 5], [0, 5, 2], [0, 8, 6], [1, 6, 3], [0, 11, 4], [1, 1, 7], [1, 9, 1], [2, 4, 5], [2, 1, 2], [2, 8, 7], [2, 11, 3]]
  };
  /* The access panel's small screen: 58 px tall with its rim, three 14 px lines of 12 px type. The panel stands in DATA HEALTH's
   * box, the footer's 58 px row 8 px under the main screen's collar (in a window with no DATA HEALTH, 1000 px wide or less, the
   * same place); its widths (the label's 112 px column, the small screen's 360, the lamps' 102, the gaps of 10 and 16 px) are
   * the motion sheet's. */
  var LOG = { h: 58, under: 8 };
  var SEED = 77000;
  var JOIN = " \u00b7 ";                      // the spaced middle dot between the name and the rights line: a mark, not a word
  /* The default window's page, for a page that cannot be measured (the demo's fallback grid reads the window) */
  var DEFAULT_PAGE = { w: 1184, h: 741 };

  var bootChecked = false;
  var bootAbort = null;
  var bootWaits = false;                     // the opening waits for its case (maybeBoot): a curtain may stand over it

  /* A seeded integer hash in place of Math.random (the demo's), so every run shows the same dump. */
  function hash(n) {
    n = Math.imul((n | 0) ^ 0x9e3779b9, 0x85ebca6b);
    n = Math.imul(n ^ (n >>> 13), 0xc2b2ae35);
    return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
  }

  /* Letters in the right place: the count a miss reports, worked out from the list in every language. */
  function inPlace(guess, code) {
    var n = 0;
    for (var i = 0; i < guess.length; i++) {
      if (guess.charAt(i) === code.charAt(i)) {
        n++;
      }
    }
    return n;
  }

  /* A word of the catalog, as tLine gives it, with its key: { text, lang, key } (no text without window.USAGE_MONITOR_WORDS). */
  function word(key, values) {
    var line = WORDS ? WORDS.line(key, values) : { text: "", lang: "" };
    return { text: String(line.text), lang: line.lang, key: key };
  }

  /* The same key's English, for a list that breaks the puzzle's rules in the page's language. */
  function english(said) {
    var line = WORDS && typeof WORDS.english === "function" ? WORDS.english(said.key) : null;
    return line ? { text: String(line.text), lang: "en", key: said.key } : said;
  }

  /* The marks of an element that shows a word, on another language's page: lang="en" while it is English standing in; a brand
   * mark (#86), kept as written in every language, lang="en" translate="no". */
  function markWord(el, lang, brand) {
    if (!WORDS || WORDS.page === "en") {
      return;
    }
    if (brand) {
      el.setAttribute("lang", "en");
      el.setAttribute("translate", "no");
    } else if (lang && lang !== WORDS.page) {
      el.setAttribute("lang", lang);
    }
  }

  function reducedMotion() {
    if (ROOT.getAttribute("data-reduce-motion") === "1") {
      return true;
    }
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  /* The puzzle's list, held to its rules (the catalog's notes; tests/test_motion.py holds every language's): eleven words, one
   * length, none twice, each fitting its slot with a space either side (its place plus its length at most 15) and made of
   * letters only (no junk symbol, digit or space); the code and three guesses among them, the last guess the code and the
   * first two not. */
  function listFits(words, code, guesses) {
    if (words.length !== HACK.slots.length || guesses.length !== HACK.guesses) {
      return false;
    }
    var size = words[0].length;
    var seen = {};
    for (var n = 0; n < words.length; n++) {
      var w = words[n];
      if (!w || w.length !== size || seen["$" + w] || HACK.slots[n][2] + size + 1 > HACK.width || /[\s\d]/.test(w)) {
        return false;
      }
      for (var c = 0; c < w.length; c++) {
        if (HACK.junk.indexOf(w.charAt(c)) >= 0) {
          return false;
        }
      }
      seen["$" + w] = true;
    }
    var last = guesses.length - 1;
    for (var g = 0; g < guesses.length; g++) {
      if (!seen["$" + guesses[g]] || (guesses[g] === code) !== (g === last)) {
        return false;
      }
    }
    return !!seen["$" + code];
  }

  /* The list the page plays: the page's own, or English's where the page's breaks the rules (null when neither keeps them). */
  function hackList() {
    var own = [word("page.overseer.boot.words"), word("page.overseer.boot.answer"), word("page.overseer.boot.guesses")];
    var tries = [own, own.map(english)];
    for (var i = 0; i < tries.length; i++) {
      var words = tries[i][0].text.split(" ");
      var code = tries[i][1].text;
      var guesses = tries[i][2].text.split(" ");
      var lang = tries[i][0].lang === tries[i][1].lang && tries[i][1].lang === tries[i][2].lang ? tries[i][0].lang : "en";
      if (listFits(words, code, guesses)) {
        return { words: words, code: code, guesses: guesses, lang: i ? "en" : lang };
      }
    }
    return null;
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) {
      e.className = cls;
    }
    if (text !== undefined && text !== null) {
      e.textContent = text;
    }
    return e;
  }

  /* overseer.css is in: its chrome greys are on :root (a theme just switched to may still be loading it). */
  function styled() {
    try {
      return !!window.getComputedStyle(ROOT).getPropertyValue("--ov-frame").trim();
    } catch (e) {
      return true;
    }
  }

  /* overseer.css did not load and #82's rescue (app.js) put Nostromo's sheet in its place: the theme's link names another sheet
   * than this look's. The page is not drawn as the case, so no opening plays over it: the flag is set and the page shows, as
   * under reduced motion. A page with no such link (a test's) has lost nothing. */
  var SHEET = "/static/themes/" + THEME + ".css";

  function sheetLost() {
    var link = document.getElementById("theme-css");
    var href = link && typeof link.getAttribute === "function" ? link.getAttribute("href") : null;
    return !!href && href !== SHEET;
  }

  /* What the overlay waits for, past the sheet (#81's review): the case finished under the curtain, and the access screen's
   * collar and the screens' grain decoded, so nothing on the metal or the glass changes once it is up. The colour keys come
   * with the themes list, which app.js asks for with the first state, as it asks for this script: a key coming in under a
   * playing opening brought the knob's turn to it and its lit tick with it. Their pictures (each key's ring, face and pressed
   * face) were then asked for only once its button was drawn, and came a frame or more after it (#81's recheck): the curtain
   * showed the keys as bare words for a frame, and with the pictures late the opening went up over bare keys whose faces then
   * came in under it. The rest of the case's pictures (the plate, its edges and screws, the screens' collars, the knob, the
   * lamp, the wear) were trusted to come first, as the sheet asks for them as soon as it applies (#81's second recheck): with
   * them slow, the opening went up over a bare window and the whole case filled in under it. The case's fonts are asked for
   * once its sheet lays the page out (font-display: block): one that came in after the covers were placed moved LINK, its lamp
   * and the gauges from under them. The collar's picture is the one part of the case no rule names before the overlay is built:
   * asked for then, it showed a bare hole first. The screens' grain (--ov-grain, the tile every screen's glass is drawn with)
   * is waited for as the collar is, before the overlay but not before the curtain's case, which keeps every screen dark:
   * nothing held it, and with every file slow it was the one picture that could still come in under a playing opening, on the
   * big screen and the access screen. A page with no keys' row, no font set or no Image (a test's) waits for none of them. */
  var WAIT_MS = 600;
  var STEP_MS = 50;
  /* #screen's mark once the case is in: the curtain may show it (overseer.motion.css) */
  var CASE = "ov-case-in";
  /* The keys whose pictures the sheet names on :root (--os-key-<key>-ring, --os-key-<key>, --os-key-<key>-pressed): REFRESH and
   * the five colours (tests/test_motion.py holds the list to the sheet's names) */
  var KEYS = ["refresh", "boy", "pip", "rocket", "hotrod", "tesla"];
  var KEY_PICTURES = [];
  KEYS.forEach(function (key) {
    ["-ring", "", "-pressed"].forEach(function (end) { KEY_PICTURES.push("--os-key-" + key + end); });
  });
  /* The case's other pictures the sheet names on :root (--os-<part>, in the block build_css.py writes from parts.json), in its
   * order: all but the keys' (above) and the access screen's collar (--os-access, waited for apart). tests/test_motion.py holds
   * the three lists to that block, every name in one of them once */
  var PARTS = [
    "plate", "head-light", "case-tl", "case-tr", "case-bl", "case-br", "case-top", "case-bottom", "case-left", "case-right",
    "loss-top-a", "loss-top-b", "loss-top-c", "loss-top-d", "loss-left-a", "loss-left-b", "loss-left-c", "loss-right-a",
    "loss-right-b", "loss-right-c", "loss-bottom-a", "loss-bottom-b", "loss-bottom-c", "seam-head", "ledge-a", "ledge-b",
    "ledge-c", "mud-foot-a", "mud-foot-b", "main-tl", "main-tr", "main-bl", "main-br", "main-top", "main-bottom", "main-left",
    "main-right", "bite-top-a", "bite-top-b", "bite-top-c", "bite-bottom-a", "bite-bottom-b", "bite-left-a", "bite-right-a",
    "bite-right-b", "gauge-a", "gauge-b", "gauge-c", "link-left", "link-right", "age-left", "age-right", "readout-mid",
    "cell-a-left", "cell-a-right", "cell-b-left", "cell-b-right", "cell-c-left", "cell-c-right", "cell-mid", "knob", "screw-tl",
    "screw-tr", "screw-bl", "screw-br", "lamp", "gouge", "scuff", "flake-a", "flake-b", "flake-c", "flake-d", "crumbs-a",
    "crumbs-b", "rub-a", "rub-b", "rub-c", "twin", "smear", "hair-a", "hair-b", "hair-c", "hair-d", "drag", "run-a", "run-b",
    "run-c", "run-left", "run-right", "dark-left", "dark-right", "soot-link", "soot-age", "soot-refresh", "soot-cell-a",
    "soot-cell-b", "print-wear"
  ];
  var PART_PICTURES = PARTS.map(function (part) { return "--os-" + part; });

  function cssVar(name) {
    try {
      return String(window.getComputedStyle(ROOT).getPropertyValue(name) || "").trim();
    } catch (e) {
      return "";
    }
  }

  function caseIn() {
    var keys = document.getElementById("variants");
    var fonts = document.fonts;
    return (!keys || !!(keys.children && keys.children.length)) && (!fonts || fonts.status !== "loading");
  }

  /* The pictures these custom properties on :root name, each asked for once (at the first look with the sheet in) and decoded:
   * the answer is true once every one of them is in. A picture that fails holds nothing, and a page with no Image, or a name
   * the sheet does not set, waits for none. Each is held from then on, so none is dropped while it loads. */
  function pictures(names) {
    var left = -1;                             // -1: not asked for yet; else how many are still on their way
    var kept = [];
    return function () {
      if (left < 0) {
        left = 0;
        names.forEach(function (name) {
          var url = /url\(\s*["']?([^"')]+)/.exec(cssVar(name));
          var picture = null;
          if (!url || typeof window.Image !== "function") {
            return;
          }
          try {
            picture = new window.Image();
            picture.src = url[1];
          } catch (e) {
            return;
          }
          if (typeof picture.decode !== "function") {
            return;
          }
          kept.push(picture);
          left += 1;
          var settled = false;
          var done = function () {
            if (!settled) {
              settled = true;
              left -= 1;
            }
          };
          try {
            picture.decode().then(done, done);
          } catch (e) {
            done();
          }
        });
      }
      return left === 0;
    };
  }

  var collarIn = pictures(["--os-access"]);      // the access screen's collar
  var grainIn = pictures(["--ov-grain"]);        // the screens' grain
  var keysIn = pictures(KEY_PICTURES);           // the keys' rings and faces
  var partsIn = pictures(PART_PICTURES);         // the rest of the case

  /* The big screen's box in #screen, rim included, as the page is laid out (hidden) under the curtain; else the mockup grid's:
   * 18 px from the left, 84 from the top, the window's width less 36 and its height less 162. laidOut: a real layout. A box
   * under 200 px is none (the smallest window's big screen is about 316 px tall): a page with no layout engine answers so. */
  var LAID_OUT = 200;

  function bigScreen(screen) {
    var app = document.querySelector ? document.querySelector(".nm-app") : null;
    var sr = screen.getBoundingClientRect ? screen.getBoundingClientRect() : null;
    if (app && sr && app.getBoundingClientRect) {
      var ar = app.getBoundingClientRect();
      if (ar.width > LAID_OUT && ar.height > LAID_OUT) {
        return { x: ar.left - sr.left, y: ar.top - sr.top, w: ar.width, h: ar.height, laidOut: true };
      }
    }
    var w = sr && sr.width > LAID_OUT && sr.height > LAID_OUT ? sr.width : window.innerWidth > LAID_OUT ? window.innerWidth : DEFAULT_PAGE.w;
    var h = sr && sr.width > LAID_OUT && sr.height > LAID_OUT ? sr.height : window.innerHeight > LAID_OUT ? window.innerHeight : DEFAULT_PAGE.h;
    return { x: 18, y: 84, w: w - 36, h: h - 162, laidOut: false };
  }

  function place(node, x, y, w, h) {
    node.style.setProperty("left", x.toFixed(2) + "px");
    node.style.setProperty("top", y.toFixed(2) + "px");
    node.style.setProperty("width", w.toFixed(2) + "px");
    node.style.setProperty("height", h.toFixed(2) + "px");
  }

  /* An element's box in #screen's coordinates; null when it has none (not shown, or a page with no layout). */
  function boxIn(node, screen) {
    if (!node || typeof node.getBoundingClientRect !== "function" || !screen.getBoundingClientRect) {
      return null;
    }
    var b = node.getBoundingClientRect();
    var s = screen.getBoundingClientRect();
    return b.width > 0 && b.height > 0 ? { x: b.left - s.left, y: b.top - s.top, w: b.width, h: b.height } : null;
  }

  /* Where the access panel stands: DATA HEALTH's box, from its printed heading's column on (the row runs on to the big screen's
   * right edge); in a window with no DATA HEALTH (1000 px wide or less) the same place, from the big screen: 3 px in from its
   * left (its rim), 8 px under it, 58 px tall. */
  function footBox(r, screen) {
    var hb = boxIn(document.getElementById("health"), screen);
    if (hb) {
      return { x: hb.x, y: hb.y, w: r.x + r.w - hb.x, h: hb.h };
    }
    return { x: r.x + 3, y: r.y + r.h + LOG.under, w: r.w - 3, h: LOG.h };
  }

  /* The dashboard's instruments stay dark while the opening plays: a cover (the bezel's dark) on each small screen's glass, 4 px
   * inside the element's box (its 3 px rim and the 1 px its collar's picture laps onto the glass, which stays the collar's, as
   * in the curtain and at rest; the header's gauges, LINK and DATA AGE, and the DATA HEALTH cells, whose covers show only from
   * the hand-over: the access panel stands in their place until then), and an out lens (led_off) on the LINK lamp's 9 px lens,
   * 7.5 px inside its ring. They are the overlay's, so they go with its fade, and the screens and the lamp come on as the page
   * enters. A screen that is not shown (the gauges and DATA HEALTH in a window 1000 px wide or less) has no box and gets no
   * cover. Placed as the page is laid out, and again from what it is then (the covers made anew) when a font comes in late.
   * [selector, the cover's classes, how far inside the element's box] */
  var COVERS = [[".nm-gauge, #uplink, #data-age", "ov-c ov-c-scr", 4], ["#health .nm-kv b", "ov-c ov-c-scr ov-c-late", 4],
    ["#uplink-dot", "ov-c ov-c-lens", 7.5]];

  function coverDashboard(ov, screen) {
    Array.prototype.slice.call(ov.children).forEach(function (old) {
      if (old.classList.contains("ov-c")) {
        ov.removeChild(old);
      }
    });
    COVERS.forEach(function (c) {
      Array.prototype.forEach.call(document.querySelectorAll(c[0]), function (node) {
        var b = boxIn(node, screen);
        if (b) {
          var cover = el("i", c[1]);
          place(cover, b.x + c[2], b.y + c[2], b.w - 2 * c[2], b.h - 2 * c[2]);
          ov.appendChild(cover);
        }
      });
    });
  }

  /* What waits under the access panel while the opening plays: #screen carries this class, and the motion sheet keeps DATA
   * HEALTH undrawn under it, and the knob, ACCENT and the keys too where the panel would stand too near them (a page narrower
   * than 1183 px), as the curtain does. They come back in one step at the hand-over (leave(): the frame that adds is-leave), or at
   * once when the opening ends otherwise (hide()). */
  var WAIT = "ov-wait";

  /* A run of words typed a letter a step into a line (or the whole run in one step): its spans and its steps. */
  function typer(at, cur, line, s, t, per) {
    var seg = el("span", s.cls || "");
    var on = el("span");
    var off = el("span", "off", s.text);
    seg.appendChild(on);
    seg.appendChild(off);
    markWord(seg, s.lang, s.brand);
    line.appendChild(seg);
    var put = function (c) {
      return function () {
        on.textContent = s.text.slice(0, c);
        off.textContent = s.text.slice(c);
        seg.insertBefore(cur, off);
      };
    };
    if (s.whole) {
      t += per;
      at(t, put(s.text.length));
    } else {
      for (var c = 1; c <= s.text.length; c++) {
        t += per;
        at(t, put(c));
      }
    }
    return t;
  }

  /* The overlay and its steps: [{ t, fn }] in time order, and what the steps and the hand-over reach. Its markup holds no words:
   * they go in as text, each element marked on another language's page. It draws no metal: under it is the dashboard's case. */
  function buildBoot(r, list, screen) {
    var rows = r.h >= HACK.tallAt ? HACK.rows : HACK.shortRows;
    var ov = el("div", "ov-boot");
    ov.setAttribute("aria-hidden", "true");
    ov.style.setProperty("--ov-on", OH.on + "ms");
    ov.style.setProperty("--ov-fade", OH.fade + "ms");
    // the big screen, in the main screen's place: its rim the case's own collar (the overlay's is clear), its glass drawn by the
    // main screen's rule (overseer.css), and under it the dark it powers on from
    var big = el("div", "ov-b-lip ov-b-big");
    place(big, r.x, r.y, r.w, r.h);
    big.appendChild(el("div", "ov-b-off"));
    var scr = el("div", "ov-b-scr");
    var box = el("div", "ov-h");
    scr.appendChild(box);
    big.appendChild(scr);
    ov.appendChild(big);
    // the access panel, in DATA HEALTH's box, on the small screen's middle line: the prompt printed on the metal as the small
    // screen's label, the small screen in its collar, and TRIES printed above four lamps
    var foot = footBox(r, screen);
    var band = el("div", "ov-b-band");
    place(band, foot.x, foot.y, foot.w, foot.h);
    var code = word("page.overseer.boot.code");
    var ask = el("span", "nm-lbl ov-b-ask", code.text);
    markWord(ask, code.lang);
    band.appendChild(ask);
    var logLip = el("div", "ov-b-lip ov-b-log");
    var logScr = el("div", "ov-b-scr");
    logScr.style.setProperty("--ov-h", String(LOG.h - 6));
    var log = el("div", "ov-r");
    logScr.appendChild(log);
    logLip.appendChild(logScr);
    band.appendChild(logLip);
    var triesBox = el("div", "ov-b-tries");
    var tryWord = word("page.overseer.boot.tries");
    var label = el("span", "nm-lbl ov-b-lbl", tryWord.text);
    markWord(label, tryWord.lang);
    triesBox.appendChild(label);
    var lampRow = el("div", "ov-b-lamps");
    var lamps = [];
    for (var k = 0; k < HACK.tries; k++) {
      var lamp = el("i", "os-lamp ov-b-lamp");           // the case's lamp: its ring and its 9 px lens are overseer.css's
      lampRow.appendChild(lamp);
      lamps.push(lamp);
    }
    triesBox.appendChild(lampRow);
    band.appendChild(triesBox);
    ov.appendChild(band);
    coverDashboard(ov, screen);

    var steps = [];
    var at = function (t, fn) { steps.push({ t: t, fn: fn }); };
    var cur = el("span", "ov-cur");

    // the head: one line, the name and the version, the rights, then the theme's rule with its end tick (one step)
    var version = WORDS && typeof WORDS.version === "function" ? String(WORDS.version() || "") : "";
    var name = word("page.overseer.boot.name", { version: "{version}" });
    var split = name.text.indexOf("{version}");
    var before = split >= 0 ? name.text.slice(0, split) : name.text;
    var after = split >= 0 ? name.text.slice(split + 9) : "";
    var rights = word("page.overseer.boot.rights");
    var head = [{ text: before, cls: "ov-h-tb", brand: true }, { text: version, cls: "ov-h-tb", whole: true, brand: true },
      { text: after, cls: "ov-h-tb", brand: true }, { text: JOIN }, { text: rights.text, lang: rights.lang }];
    var letters = 1;                         // the rule
    head.forEach(function (s) { letters += s.whole ? 1 : s.text.length; });
    /* A head too long to be printed by the first guess types faster, so the print still ends by then (no language needs it). */
    var fixed = OH.print + 2 * OH.lineGap + rows * OH.rowStep;
    var per = Math.min(OH.perChar, (OH.guess[0] - fixed) / Math.max(1, letters + 1));
    var t = OH.print;
    var hd = el("div", "ov-h-hd");
    box.appendChild(hd);
    hd.appendChild(cur);
    head.forEach(function (s) {
      if (s.text) {
        t = typer(at, cur, hd, s, t, per);
      }
    });
    var rule = el("span", "ov-h-rule off");
    hd.appendChild(rule);
    t += per;
    at(t, function () { rule.classList.remove("off"); });

    // the dump: three columns of addresses and junk, a word in its slot with a space either side, shown a row (every column)
    // at a time
    var body = el("div", "ov-h-body");
    var cols = [];
    for (var cc = 0; cc < HACK.cols; cc++) {
      cols.push(el("div", "ov-h-col"));
      body.appendChild(cols[cc]);
    }
    box.appendChild(body);
    var placed = {};
    var wordEl = {};
    list.words.forEach(function (w, n) {
      var slot = HACK.slots[n];
      if (slot[1] < rows) {
        placed[slot[0] + ":" + slot[1]] = { word: w, at: slot[2] };
      }
    });
    var rowEls = [];
    for (var ri = 0; ri < rows; ri++) {
      var line = [];
      for (var ci = 0; ci < HACK.cols; ci++) {
        var row = el("div", "ov-h-row off");
        var junk = "";
        for (var j = 0; j < HACK.width; j++) {
          junk += HACK.junk.charAt(Math.floor(hash(SEED + ci * 1000 + ri * 31 + j) * HACK.junk.length));
        }
        var address = el("span", "ov-h-a", (HACK.bases[ci] + ri * HACK.width).toString(16).toUpperCase() + "  ");
        address.setAttribute("translate", "no");               // a figure in hex, in no language
        row.appendChild(address);
        var p = placed[ci + ":" + ri];
        if (p) {
          row.appendChild(document.createTextNode(junk.slice(0, p.at - 1) + " "));
          var we = el("span", "ov-h-w", p.word);
          markWord(we, list.lang);
          wordEl["$" + p.word] = we;
          row.appendChild(we);
          row.appendChild(document.createTextNode(" " + junk.slice(p.at + p.word.length + 1)));
        } else {
          row.appendChild(document.createTextNode(junk));
        }
        cols[ci].appendChild(row);
        line.push(row);
      }
      rowEls.push(line);
    }
    t += OH.lineGap;
    rowEls.forEach(function (line) {
      t += OH.rowStep;
      at(t, function () {
        line.forEach(function (row) { row.classList.remove("off"); });
        line[line.length - 1].appendChild(cur);
      });
    });

    // the small screen: its input line, where each guess is typed (its label, the prompt, is printed on the metal)
    t += OH.lineGap;
    var input = el("div", "ov-r-in off");
    var typed = el("span", "", "");
    markWord(typed, list.lang);
    input.appendChild(document.createTextNode(">"));
    input.appendChild(typed);
    log.appendChild(input);
    /* never after the first guess starts (a squeezed print's steps add up in floating point) */
    at(Math.min(t, OH.guess[0]), function () { input.classList.remove("off"); input.appendChild(cur); });

    // the guesses: the word picked (a thin box round it), typed, entered. A miss logs one line (the word, DENIED and its letters
    // in place) above the input line, and the rightmost lit lamp goes out. The code's line takes the input line's place, so the
    // screen ends on the whole log, the two misses and CODE ACCEPTED, and the lamps stay as they are
    var left = HACK.tries;
    /* One whole line of the catalog's per entry (the guess is its {word}); the guess goes in as a span of its own, marked with
     * its list's language on another language's page where that is not the line's (English's list in the page's line, or
     * the page's list in a line that is English standing in). */
    var entry = function (said, g, cls) {
      var ln = el("div", "ov-r-ln" + (cls ? " " + cls : ""));
      var gap = said.text.indexOf("{word}");
      var w = el("span", "", g);
      markWord(ln, said.lang);
      if (WORDS && WORDS.page !== "en" && list.lang && list.lang !== said.lang) {
        w.setAttribute("lang", list.lang);
      }
      if (gap < 0) {
        ln.textContent = said.text;
      } else {
        ln.appendChild(document.createTextNode(said.text.slice(0, gap)));
        ln.appendChild(w);
        ln.appendChild(document.createTextNode(said.text.slice(gap + 6)));
      }
      return ln;
    };
    list.guesses.forEach(function (g, gi) {
      var t0 = OH.guess[gi];
      var right = g === list.code;
      at(t0, function () { wordEl["$" + g].classList.add("is-sel"); });
      for (var c = 1; c <= g.length; c++) {
        (function (c) { at(t0 + c * OH.key, function () { typed.textContent = g.slice(0, c); }); })(c);
      }
      at(t0 + OH.enter, function () {
        if (right) {
          var hit = entry(word("page.overseer.boot.hit", { word: "{word}" }), g, "ov-r-ok");
          log.replaceChild(hit, input);
          hit.appendChild(cur);
        } else {
          log.insertBefore(entry(word("page.overseer.boot.miss", { word: "{word}", n: inPlace(g, list.code) }), g), input);
          wordEl["$" + g].classList.remove("is-sel");
          left -= 1;
          lamps[left].classList.add("gone");
          typed.textContent = "";
        }
      });
    });
    steps.sort(function (a, b) { return a.t - b.t; });
    /* the big screen, the panel and the covers placed again from the page as it is laid out now (a font that came in late) */
    var lay = function () {
      var now = bigScreen(screen);
      var at = footBox(now, screen);
      place(big, now.x, now.y, now.w, now.h);
      place(band, at.x, at.y, at.w, at.h);
      coverDashboard(ov, screen);
    };
    return { ov: ov, box: box, steps: steps, rows: rows, laidOut: r.laidOut, lay: lay };
  }

  /* The app's window is a little smaller than the demo's (WebView2's frame), so its big screen can be shorter than the guide's
   * smallest (318 px at 720 x 480): there the lines close up, once, before anything shows, until the head, half a line and
   * every row fit. A line never closes past the type's own block, which the pick's box fills (Azeret Mono's ascent and descent:
   * 19 px tall at 16 px, 14 px at 12 px; LINE_MIN_EM rounds to those): a screen too short for the big type's lines takes the
   * small type first (.is-small, the 900 px rule's 12 px on 17 px lines), as the narrow window does, so a wide, short window
   * does not lay one row's box over the next. */
  var LINE_MIN_EM = 1.2;

  function fitLines(built) {
    if (!built.laidOut) {
      return;
    }
    try {
      var lines = 1.5 + built.rows;          // the one head line, half a line, the rows
      var box = built.box;
      var measure = function () {
        var style = window.getComputedStyle(box);
        return { room: box.clientHeight, line: parseFloat(style.lineHeight), size: parseFloat(style.fontSize) };
      };
      var m = measure();
      if (!(m.room > 0 && m.line > 0) || lines * m.line <= m.room) {
        return;
      }
      if (Math.floor(m.room / lines) < Math.round(m.size * LINE_MIN_EM)) {
        box.classList.add("is-small");
        m = measure();
        if (lines * m.line <= m.room) {
          return;
        }
      }
      box.style.setProperty("--hl", Math.floor(m.room / lines) + "px");
    } catch (e) {
      /* the type's own lines stand */
    }
  }

  function playBoot(screen, list) {
    var built = buildBoot(bigScreen(screen), list, screen);
    var ov = built.ov;
    var steps = built.steps;
    var next = 0;
    var t0 = 0;
    var left = false;
    var stopped = false;
    var handTimer = 0;
    var hideTimer = 0;
    var safeTimer = 0;
    var fonts = document.fonts && typeof document.fonts.addEventListener === "function" ? document.fonts : null;

    function cleanup() {
      ov.removeEventListener("click", onSkip);
      document.removeEventListener("keydown", onKey);
    }

    /* A font that came in while the overlay is up (past the wait's cap, or one the page asked for late) moved what is under
     * the covers: they follow it, as do the big screen and the panel. */
    function relay() {
      built.lay();
    }

    function stop() {
      stopped = true;
      FX.jobs.cancel(ov);                    // the print stops where it is
    }

    /* The overlay goes, and what waited under the access panel is back. */
    function hide() {
      window.clearTimeout(handTimer);
      window.clearTimeout(hideTimer);
      window.clearTimeout(safeTimer);
      cleanup();
      if (window.removeEventListener) {
        window.removeEventListener("resize", cut);
      }
      if (fonts) {
        fonts.removeEventListener("loadingdone", relay);
      }
      stop();
      screen.classList.remove(WAIT);
      ov.classList.remove("is-on");
      if (ov.parentNode) {
        ov.parentNode.removeChild(ov);
      }
      bootAbort = null;
    }

    /* The hand-over, at its time or on a skip: the flag is set; in one frame the access panel goes, DATA HEALTH (and the knob
     * group, where the panel reached it) is back in its place and the overlay starts to fade over 300 ms, with the page's
     * entrance under it; it goes 40 ms after the fade. */
    function leave() {
      if (left) {
        return;
      }
      left = true;
      window.clearTimeout(handTimer);
      cleanup();
      stop();
      FX.boot.mark(THEME);
      screen.classList.remove(WAIT);
      ov.classList.add("is-leave");
      FX.boot.end();                         // the page enters under the fading overlay
      hideTimer = window.setTimeout(hide, OH.fade + 40);
    }

    /* Gone at once, with no fade: the theme changed or reduce motion was switched on (bootAbort), the failsafe, or a resize of
     * the window, whose layout the covers, the big screen and the panel were measured in (during the fade too). The flag is set
     * and the page enters, if the hand-over had not. */
    function cut() {
      if (!left) {
        left = true;
        FX.boot.mark(THEME);
        FX.boot.end();
      }
      hide();
    }

    /* A click, Esc, Enter or Space. */
    function onSkip() { leave(); }

    function onKey(event) {
      if (event.key === "Escape" || event.key === "Enter" || event.key === " ") {
        leave();
      }
    }

    ov.classList.add("is-on");
    ov.addEventListener("click", onSkip);
    document.addEventListener("keydown", onKey);
    if (window.addEventListener) {
      window.addEventListener("resize", cut);
    }
    if (fonts) {
      fonts.addEventListener("loadingdone", relay);
    }
    screen.appendChild(ov);
    screen.classList.add(WAIT);
    fitLines(built);
    FX.boot.begin();                           // the overlay covers the page: the curtain goes, the entrance waits
    screen.classList.remove(CASE);             // (the curtain's mark, with the curtain)
    t0 = window.performance.now();
    FX.jobs.add({
      owner: ov,
      update: function (now) {
        if (stopped) {
          return true;
        }
        var t = now - t0;
        while (next < steps.length && steps[next].t <= t) {
          steps[next++].fn();
        }
        return next >= steps.length;
      },
      cancel: function () { stopped = true; }
    });
    handTimer = window.setTimeout(leave, OH.handover);
    safeTimer = window.setTimeout(cut, FAILSAFE_MS);
    bootAbort = cut;
  }

  /* Once per page load: a variant change, or the theme coming back, never plays it again. */
  function maybeBoot() {
    if (bootChecked || !FX) {
      return;
    }
    bootChecked = true;
    var screen = document.getElementById("screen");
    if (reducedMotion() || sheetLost()) {
      FX.boot.mark(THEME);                     // no overlay, flag set, the page at once
      FX.boot.release();
      return;
    }
    var list = screen && FX.boot.due(THEME) ? hackList() : null;
    if (!list) {
      FX.boot.release();
      return;
    }
    /* The overlay goes up once the case is in, looked at every 50 ms and for 600 ms at most (then it plays with what is
     * there): overseer.css (a theme just switched to finds the page laid out by the last theme's sheet, and would measure the
     * screens where that one put them), the keys and the fonts (caseIn), the keys' pictures (keysIn), the rest of the case's
     * (partsIn), the collar (collarIn) and the screens' grain (grainIn), all asked for as soon as the sheet names them. Each
     * look lays the page out first (bigScreen measures it), so the fonts the page needs are asked for by then; a page with no
     * layout waits for none of it. Once the keys, every picture of the case but the collar and the fonts are in, the curtain
     * may show the case (#screen.ov-case-in: the dark console); until then the shared curtain (a first open's, or the one
     * motion.js raises with a switch to this look, Chris's answer 3 of 2026-12-24) hides the page while it is still being
     * filled in (and motion.js holds the window dark until the bare plate's pictures are in, #screen.fx-plate-in, so the
     * plate comes in whole). The entrance waits with it (FX.boot.hold(WAIT_MS): it parks as under the overlay, and a curtain
     * that is up stays up, its failsafe moved past the wait's 600 ms: a wait that began late, the first state slow to come,
     * lost its curtain to the 3.5 s failsafe and showed the dashboard before the opening, #81's recheck): the sheet coming in
     * redraws the page and asks for its entrance, which would otherwise play before the overlay is up, and none would be left
     * for the hand-over. A theme change, reduce motion or the sheet failing (#82's rescue puts Nostromo's in its place) ends
     * the wait at once (bootAbort, or the next look): the curtain goes, and FX.boot.end() lets the entrance that waited play
     * if it still may. */
    var waited = 0;
    var timer = 0;
    var stopWait = function () {
      window.clearTimeout(timer);
      bootAbort = null;
      bootWaits = false;
      screen.classList.remove(CASE);
      if (ROOT.getAttribute("data-theme") === THEME && (reducedMotion() || sheetLost())) {
        FX.boot.mark(THEME);                   // no opening, the flag set as at the start
      }
      FX.boot.release();
      if (waited) {
        FX.boot.end();
      }
    };
    var go = function () {
      if (ROOT.getAttribute("data-theme") !== THEME || reducedMotion() || sheetLost()) {
        stopWait();
        return;
      }
      var ready = !bigScreen(screen).laidOut;          // a page with no layout (a test's) draws nothing to wait for
      if (!ready && styled()) {
        var collared = collarIn();                     // all asked for at the first look with the sheet in
        var grained = grainIn();
        var faced = keysIn();
        var parted = partsIn();
        if (faced && parted && caseIn()) {
          screen.classList.add(CASE);
          ready = collared && grained;
        }
      }
      if (!ready && waited < WAIT_MS) {
        if (!waited) {
          FX.boot.hold(WAIT_MS);
          bootAbort = stopWait;
          bootWaits = true;
        }
        waited += STEP_MS;
        timer = window.setTimeout(go, STEP_MS);
        return;
      }
      bootAbort = null;
      bootWaits = false;
      playBoot(screen, list);
    };
    go();
  }

  // ── life cycle ──────────────────────────────────────────────────────────────────

  /* Called by app.js after this file loads, and again whenever the theme is applied (a variant change too). */
  function start() {
    if (ROOT.getAttribute("data-theme") !== THEME || !FX) {
      return;
    }
    FX.watch(document.getElementById("main"));
    maybeBoot();
  }

  /* Whether the opening is still to come: this page load's one check is not made yet, or its wait for the case is on. motion.js
   * asks it on a switch to this look, and raises its curtain only then (#81, Chris's answer 3 of 2026-12-24; its review): that the
   * script is loaded does not say it has decided. A script that came while another look was shown was never started; on the
   * switch back app.js starts it in the switch's own task, before motion.js hears of the switch, so its check is made by then
   * and its wait on. */
  function pending() {
    return !bootChecked || bootWaits;
  }

  if (typeof window.MutationObserver === "function") {
    new window.MutationObserver(function () {
      if (ROOT.getAttribute("data-theme") !== THEME && bootAbort) {
        bootAbort();                           // another theme took over: the overlay goes at once
      }
    }).observe(ROOT, { attributes: true, attributeFilter: ["data-theme"] });
  }

  if (FX && FX.onReduced) {
    FX.onReduced(function () {                 // reduce motion was switched on (the setting or the OS): the opening ends
      if (bootAbort) {
        bootAbort();
      }
    });
  }

  window.USAGE_MONITOR_THEME_FX = window.USAGE_MONITOR_THEME_FX || {};
  window.USAGE_MONITOR_THEME_FX.overseer = { start: start };
  if (dir) {
    window.USAGE_MONITOR_THEME_FX.overseer.enter = dir.enter;
    window.USAGE_MONITOR_THEME_FX.overseer.cancel = dir.cancel;
    window.USAGE_MONITOR_THEME_FX.overseer.arrive = arrived;
    window.USAGE_MONITOR_THEME_FX.overseer.pending = pending;
  }
})();
