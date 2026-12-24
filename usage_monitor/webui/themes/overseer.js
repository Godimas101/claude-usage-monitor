/* overseer.js: the Overseer flavour of the dashboard's motion layer (#81), a companion to overseer.motion.css.
 *
 * Calm, as the style guide's section 7 asks: the page head and the cards fade in together over 300 ms and the bars fill once
 * from the left over 300 ms, and the header's needles rise from 0 with the entrance that opens the page (#127: app.js decides,
 * overseer.motion.css moves them); nothing moves after that but a needle that turns to a new reading (240 ms, #127) and a
 * number that changes in place (#129), nothing loops and nothing blinks. A figure whose data has just arrived fades in over
 * 150 ms, and so does a card's number that changed in place (NUMBERS). On the pointer a screen's lines brighten one step (a
 * card's outline and its head's rule, a tab's word) and the grey metal does not change. All of that is CSS: this script gives
 * the motion layer (motion.js) a director with no text effect, whose bars take the engine's 300 ms fill timing (barMs), and
 * says which numbers changed in place (arrived).
 *
 * The opening is the terminal hack (the guide's 7.1, every number from the boot-openings demo): the window is grey metal with
 * one screen where the big screen sits, measured on the page laid out under the curtain. The screen powers on to a memory
 * dump, two columns of addresses and symbol junk with eleven words hidden in it; three guesses at the access code are typed
 * in turn, each miss logs how many letters are in the right place (inPlace(), worked out here, never stored) and spends a
 * box, and the third guess is the code: CODE ACCEPTED, and the dashboard takes over. About 2.5 s, no flash, no sound, the same
 * in all five colours. The dump is the same every run (a seeded hash, no Math.random) and nothing reflows: every line and row
 * is laid out at the start and shown in place. It plays once per browser session (ov-boot-session), never under reduced
 * motion, and a click, Esc, Enter or Space skips to the hand-over. Its words are the catalog's (window.USAGE_MONITOR_WORDS,
 * which app.js sets before it adds this file), stored in capitals and never cased here; a language's word list that breaks
 * the puzzle's rules gives way to English's, marked lang="en".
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
   * tile's figure, a mix row's value and a key-value grid's value. Not History's comparison: it turns to the next one every 8 s,
   * on a timer, so its fade would come round again and again (the guide: nothing loops). What an arrival lets just appear (a
   * line of words, a table cell) changes at once, and so do the header (its age ticks every second; its needles turn, #127)
   * and the sidebar, which are not cards. */
  var NUMBERS = ".nm-big, .nm-stat-v, .nm-mrow .v, .nm-kv-grid .nm-kv b";

  /* app.js's arrive(card, info): the card's numbers arrived or changed in place. The arrivals are the engine's (FX.noticeCard: a
   * placeholder that got its figure, #81). A number that changed in place, which app.js marks data-fresh (its text is not the
   * one it showed), fades in over the same 150 ms, wearing .fx-land as long as an arrival does: the new number comes up from
   * nothing at once, and the old one never fades out first, which would hold a number the data no longer says. A number that
   * shows what it showed is not marked and does not fade. Nothing fades under reduced motion (app.js does not call this then
   * either: the number changes at once), in a hidden page or once another look has the page. */
  function arrived(card) {
    FX.noticeCard();
    if (!card || typeof card.querySelectorAll !== "function" || ROOT.getAttribute("data-theme") !== THEME || reducedMotion() ||
        document.visibilityState === "hidden") {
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

  /* Milliseconds from the start of the overlay (the guide's 7.1, the demo's OH): the screen fades on over 200 ms; the header
   * types from 200 ms, 3.5 ms a step (a letter, the whole version, or the four boxes), 30 ms before each line after the first
   * and once before the dump; a dump row every 12 ms, then the input line one step after the last; a guess starts at 900, 1200
   * and 1500 ms, is typed 20 ms a letter and entered 200 ms after it starts; the hand-over at 2150 ms fades the overlay over
   * 300 ms with the page's entrance under it, and the overlay goes 40 ms after the fade. */
  var OH = { on: 200, print: 200, perChar: 3.5, lineGap: 30, rowStep: 12, guess: [900, 1200, 1500], key: 20, enter: 200,
    handover: 2150, fade: 300, removed: 2490 };
  var FAILSAFE_MS = OH.removed + 500;        // the overlay goes whatever happens

  /* The dump (the demo's HACK): addresses from 0xC1A0, 12 a row; each row 12 characters of junk from 30 symbols (no letter
   * and no digit, so the words are the only letters in it); four tries. The list's n-th word takes the n-th slot
   * [column, row, position in the row]; every slot's row is under 11, so the short window's 11 rows show them all. 16 rows
   * where the big screen, its lip included, is at least 560 px tall, else 11. */
  var HACK = {
    base: 0xC1A0, width: 12, tries: 4, rows: 16, shortRows: 11, tallAt: 560, guesses: 3,
    junk: "!@#$%^&*()-_=+[]{}<>|\\;:'\",./?",
    slots: [[0, 1, 3], [0, 3, 5], [0, 5, 1], [0, 7, 4], [0, 9, 2], [1, 0, 5], [1, 2, 0], [1, 4, 6], [1, 6, 2], [1, 8, 4], [1, 10, 1]]
  };
  var SEED = 77000;
  var JOIN = " \u00b7 ";                      // the spaced middle dot between the name and the rights line: a mark, not a word
  /* The default window's page, for a page that cannot be measured (the demo's fallback grid reads the window) */
  var DEFAULT_PAGE = { w: 1184, h: 741 };

  var bootChecked = false;
  var bootAbort = null;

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
   * length, none twice, each fitting its slot (its place plus its length at most 12) and made of letters only (no junk symbol,
   * digit or space); the code and three guesses among them, the last guess the code and the first two not. */
  function listFits(words, code, guesses) {
    if (words.length !== HACK.slots.length || guesses.length !== HACK.guesses) {
      return false;
    }
    var size = words[0].length;
    var seen = {};
    for (var n = 0; n < words.length; n++) {
      var w = words[n];
      if (!w || w.length !== size || seen["$" + w] || HACK.slots[n][2] + size > HACK.width || /[\s\d]/.test(w)) {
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

  /* The big screen's box in #screen, lip included, as the page is laid out (hidden) under the curtain; else the mockup grid's:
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

  /* The overlay and its steps: [{ t, fn }] in time order, and what the steps and the hand-over reach. Its markup holds no words:
   * they go in as text, each element marked on another language's page. */
  function buildBoot(r, list) {
    var rows = r.h >= HACK.tallAt ? HACK.rows : HACK.shortRows;
    var ov = el("div", "ov-boot");
    ov.setAttribute("aria-hidden", "true");
    ov.style.setProperty("--ov-on", OH.on + "ms");
    ov.style.setProperty("--ov-fade", OH.fade + "ms");
    var lip = el("div", "ov-b-lip");
    lip.style.setProperty("left", r.x.toFixed(2) + "px");
    lip.style.setProperty("top", r.y.toFixed(2) + "px");
    lip.style.setProperty("width", r.w.toFixed(2) + "px");
    lip.style.setProperty("height", r.h.toFixed(2) + "px");
    var scr = el("div", "ov-b-scr");
    scr.style.setProperty("--ov-h", String(Math.round(r.h - 6)));
    var box = el("div", "ov-h");
    scr.appendChild(box);
    lip.appendChild(scr);
    ov.appendChild(lip);

    var steps = [];
    var at = function (t, fn) { steps.push({ t: t, fn: fn }); };
    var cur = el("span", "ov-cur");

    // the header: five lines; a word typed a letter a step, the version whole in one step, the four boxes in one
    var version = WORDS && typeof WORDS.version === "function" ? String(WORDS.version() || "") : "";
    var name = word("page.overseer.boot.name", { version: "{version}" });
    var cut = name.text.indexOf("{version}");
    var before = cut >= 0 ? name.text.slice(0, cut) : name.text;
    var after = cut >= 0 ? name.text.slice(cut + 9) : "";
    var rights = word("page.overseer.boot.rights");
    var code = word("page.overseer.boot.code");
    var tryWord = word("page.overseer.boot.tries");
    var tries = el("span", "ov-h-tries off");
    for (var k = 0; k < HACK.tries; k++) {
      tries.appendChild(el("i"));
    }
    var head = [
      [{ text: before, cls: "ov-h-tb", brand: true }, { text: version, cls: "ov-h-tb", whole: true, brand: true },
        { text: after, cls: "ov-h-tb", brand: true }, { text: JOIN }, { text: rights.text, lang: rights.lang }],
      [{ text: code.text, lang: code.lang }],
      [],
      [{ text: tryWord.text, lang: tryWord.lang }, { boxes: true }],
      []
    ];
    var letters = 0;
    head.forEach(function (line) {
      line.forEach(function (s) { letters += s.boxes || s.whole ? 1 : s.text.length; });
    });
    /* A header too long to be printed by the first guess types faster, so the print still ends by then (the demo's first draft
     * caps its typing so; English's 81 steps leave room for about 17 more). */
    var fixed = OH.print + head.length * OH.lineGap + (rows + 1) * OH.rowStep;
    var per = Math.min(OH.perChar, (OH.guess[0] - fixed) / Math.max(1, letters));
    var t = OH.print;
    head.forEach(function (line, li) {
      var ln = el("div", "ov-h-ln");
      box.appendChild(ln);
      if (li) {
        t += OH.lineGap;
        at(t, function () { ln.appendChild(cur); });
      } else {
        ln.appendChild(cur);
      }
      line.forEach(function (s) {
        if (s.boxes) {
          ln.appendChild(tries);
          t += per;
          at(t, function () { tries.classList.remove("off"); ln.appendChild(cur); });
          return;
        }
        if (!s.text) {
          return;
        }
        var seg = el("span", s.cls || "");
        var on = el("span");
        var off = el("span", "off", s.text);
        seg.appendChild(on);
        seg.appendChild(off);
        markWord(seg, s.lang, s.brand);
        ln.appendChild(seg);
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
      });
    });

    // the dump: two columns of addresses and junk, a word in its slot, shown a row (left and right) at a time
    var body = el("div", "ov-h-body");
    var cols = [el("div", "ov-h-col"), el("div", "ov-h-col")];
    var log = el("div", "ov-h-log");
    body.appendChild(cols[0]);
    body.appendChild(cols[1]);
    body.appendChild(log);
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
      for (var ci = 0; ci < 2; ci++) {
        var row = el("div", "ov-h-row off");
        var junk = "";
        for (var j = 0; j < HACK.width; j++) {
          junk += HACK.junk.charAt(Math.floor(hash(SEED + ci * 1000 + ri * 31 + j) * HACK.junk.length));
        }
        var address = el("span", "ov-h-a", "0x" + (HACK.base + (ci * rows + ri) * HACK.width).toString(16).toUpperCase() + " ");
        address.setAttribute("translate", "no");               // a figure in hex, in no language
        row.appendChild(address);
        var p = placed[ci + ":" + ri];
        if (p) {
          row.appendChild(document.createTextNode(junk.slice(0, p.at)));
          var we = el("span", "ov-h-w", p.word);
          markWord(we, list.lang);
          wordEl["$" + p.word] = we;
          row.appendChild(we);
          row.appendChild(document.createTextNode(junk.slice(p.at + p.word.length)));
        } else {
          row.appendChild(document.createTextNode(junk));
        }
        cols[ci].appendChild(row);
        rowEls.push(row);
      }
    }
    t += OH.lineGap;
    for (ri = 0; ri < rows; ri++) {
      t += OH.rowStep;
      (function (a, b) {
        at(t, function () { a.classList.remove("off"); b.classList.remove("off"); a.appendChild(cur); });
      })(rowEls[ri * 2], rowEls[ri * 2 + 1]);
    }
    // the input line at the foot of the log, where each guess is typed
    var input = el("div", "ov-h-in off");
    var typed = el("span", "", "");
    markWord(typed, list.lang);
    input.appendChild(document.createTextNode(">"));
    input.appendChild(typed);
    log.appendChild(input);
    t += OH.rowStep;
    /* never after the first guess starts: a squeezed header's steps add up in floating point, and the sum can land a hair
     * past it (the pseudo-locale's 124 steps end at 900.0000000000007 ms) */
    at(Math.min(t, OH.guess[0]), function () { input.classList.remove("off"); input.appendChild(cur); });

    // the guesses: the word in inverse video, typed, entered; a miss logs DENIED and its letters in place and spends a box
    var denied = word("page.overseer.boot.denied");
    var accepted = word("page.overseer.boot.accepted");
    var left = HACK.tries;
    var logLine = function (text, lang, cls) {
      var line = el("div", cls || "", ">" + text);
      markWord(line, lang);
      log.insertBefore(line, input);
    };
    list.guesses.forEach(function (g, gi) {
      var t0 = OH.guess[gi];
      var right = g === list.code;
      at(t0, function () { wordEl["$" + g].classList.add("is-sel"); });
      for (var c = 1; c <= g.length; c++) {
        (function (c) { at(t0 + c * OH.key, function () { typed.textContent = g.slice(0, c); }); })(c);
      }
      at(t0 + OH.enter, function () {
        logLine(g, list.lang);
        if (right) {
          logLine(accepted.text, accepted.lang, "ov-h-ok");
        } else {
          logLine(denied.text, denied.lang);
          var count = word("page.overseer.boot.in_place", { n: inPlace(g, list.code), len: g.length });
          logLine(count.text, count.lang);
          wordEl["$" + g].classList.remove("is-sel");
          left -= 1;
          tries.children[left].classList.add("gone");
        }
        typed.textContent = "";
      });
    });
    steps.sort(function (a, b) { return a.t - b.t; });
    return { ov: ov, box: box, steps: steps, rows: rows, laidOut: r.laidOut };
  }

  /* The app's window is a little smaller than the demo's (WebView2's frame), so its big screen can be shorter than the guide's
   * smallest (318 px at 720 x 480): there the lines close up, once, before anything shows, until the five header lines and
   * every row fit. A line never closes past the type's own block, which the guessed word's inverse video fills (Azeret Mono's
   * ascent and descent: 19 px tall at 16 px, 14 px at 12 px; LINE_MIN_EM rounds to those): a screen too short for the big
   * type's lines takes the small type first (.is-small, the 900 px rule's 12 px on 17 px lines), as the narrow window does,
   * so a wide, short window does not lay one row's block over the next. */
  var LINE_MIN_EM = 1.2;

  function fitLines(built) {
    if (!built.laidOut) {
      return;
    }
    try {
      var lines = 5 + built.rows;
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
    var built = buildBoot(bigScreen(screen), list);
    var ov = built.ov;
    var steps = built.steps;
    var next = 0;
    var t0 = 0;
    var left = false;
    var stopped = false;
    var handTimer = 0;
    var hideTimer = 0;
    var safeTimer = 0;

    function cleanup() {
      ov.removeEventListener("click", onSkip);
      document.removeEventListener("keydown", onKey);
      if (window.removeEventListener) {
        window.removeEventListener("resize", onSkip);
      }
    }

    function stop() {
      stopped = true;
      FX.jobs.cancel(ov);                    // the print stops where it is
    }

    function hide() {
      window.clearTimeout(handTimer);
      window.clearTimeout(hideTimer);
      window.clearTimeout(safeTimer);
      cleanup();
      stop();
      ov.classList.remove("is-on");
      if (ov.parentNode) {
        ov.parentNode.removeChild(ov);
      }
      bootAbort = null;
    }

    /* The hand-over, at its time or on a skip: the flag is set, the overlay fades over 300 ms with the page's entrance under it,
     * and it goes 40 ms after the fade. */
    function leave() {
      if (left) {
        return;
      }
      left = true;
      window.clearTimeout(handTimer);
      cleanup();
      stop();
      FX.boot.mark(THEME);
      ov.classList.add("is-leave");
      FX.boot.end();                         // the page enters under the fading overlay
      hideTimer = window.setTimeout(hide, OH.fade + 40);
    }

    /* A click, Esc, Enter or Space; and a resize of the window, whose layout the dump was fixed to at the start. */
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
      window.addEventListener("resize", onSkip);
    }
    screen.appendChild(ov);
    fitLines(built);
    FX.boot.begin();                           // the overlay covers the page: the curtain goes, the entrance waits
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
    safeTimer = window.setTimeout(function () {
      if (!left) {
        left = true;
        FX.boot.mark(THEME);
        FX.boot.end();
      }
      hide();
    }, FAILSAFE_MS);
    /* the theme changed or reduce motion was switched on while it plays: gone at once, with no fade */
    bootAbort = function () {
      if (!left) {
        left = true;
        FX.boot.mark(THEME);
        FX.boot.end();
      }
      hide();
    };
  }

  /* Once per page load: a variant change, or the theme coming back, never plays it again. */
  function maybeBoot() {
    if (bootChecked || !FX) {
      return;
    }
    bootChecked = true;
    var screen = document.getElementById("screen");
    if (reducedMotion()) {
      FX.boot.mark(THEME);                     // no overlay, flag set, the page at once
      FX.boot.release();
      return;
    }
    var list = screen && FX.boot.due(THEME) ? hackList() : null;
    if (!list) {
      FX.boot.release();
      return;
    }
    /* A page laid out by another theme's sheet (a theme just switched to): wait for overseer.css, 50 ms at a time and 600 ms
     * at most, so the screen is measured where Overseer puts it. The entrance waits with it (FX.boot.begin(); a switch has no
     * curtain to lift): the sheet coming in redraws the page and asks for its entrance, which would otherwise play before the
     * overlay is up, and none would be left for the hand-over. A theme change or reduce motion ends the wait at once
     * (bootAbort), and FX.boot.end() lets the entrance that waited play if it still may. */
    var waited = 0;
    var timer = 0;
    var stopWait = function () {
      window.clearTimeout(timer);
      bootAbort = null;
      if (ROOT.getAttribute("data-theme") === THEME && reducedMotion()) {
        FX.boot.mark(THEME);                   // reduce motion: no opening, the flag set as at the start
      }
      if (waited) {
        FX.boot.end();
      } else {
        FX.boot.release();
      }
    };
    var go = function () {
      if (ROOT.getAttribute("data-theme") !== THEME || reducedMotion()) {
        stopWait();
        return;
      }
      if (!styled() && bigScreen(screen).laidOut && waited < 600) {
        if (!waited) {
          FX.boot.begin();
          bootAbort = stopWait;
        }
        waited += 50;
        timer = window.setTimeout(go, 50);
        return;
      }
      bootAbort = null;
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
  }
})();
