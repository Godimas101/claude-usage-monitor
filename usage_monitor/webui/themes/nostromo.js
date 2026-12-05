/* nostromo.js: the Nostromo flavour.
 *
 * 1. The boot. A typed boot log plays once per browser session (sessionStorage), a click or Esc skips it, and reduce_motion
 *    (or prefers-reduced-motion) shows the finished text at once. app.js calls window.USAGE_MONITOR_THEME_FX.nostromo.start() after
 *    this file loads, once per page load. Every storage call is wrapped: a private window or blocked storage just means
 *    the boot plays again. The log's words are the catalog's (window.USAGE_MONITOR_WORDS, which app.js sets before it adds this
 *    file), in natural case: nostromo.css sets them in capitals. Without it the log has no words and the boot still ends.
 * 2. The motion layer (motion.js, nostromo.motion.css): a CRT terminal that prints the page. enter(main, page) plays the
 *    page's entrance (cards flicker on under a phosphor line, the figures are typed out with a block cursor, the pips light
 *    cell by cell), cancel(main) finishes it, and arrive(card) plays the same typing and pips for a card whose data has just
 *    landed. While the boot overlay is up the entrance waits and plays as the tube collapses.
 */
(function () {
  "use strict";

  var STORE_KEY = "nm-boot-session";
  var STEP_CHARS = 2;
  var STEP_MS = 14;
  var STEPS_MAX = 135;          // English's log (269 characters) in steps of STEP_CHARS: a longer log types more a step, never longer
  var LEADER_COLUMN = 33;       // a step's label and its dots end here (English's: 17, 14 and 11 dots), with three dots at least
  var HOLD_MS = 900;

  var FX = window.USAGE_MONITOR_FX || null;
  var WORDS = window.USAGE_MONITOR_WORDS || null;
  var started = false;
  var timers = [];

  function seenThisSession() {
    try {
      return window.sessionStorage.getItem(STORE_KEY) === "1";
    } catch (e) {
      return false;
    }
  }

  function markSeen() {
    try {
      window.sessionStorage.setItem(STORE_KEY, "1");
    } catch (e) {
      /* private window: the boot simply plays again next time */
    }
  }

  function reducedMotion() {
    if (document.documentElement.getAttribute("data-reduce-motion") === "1") {
      return true;
    }
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  /* The log, in the pieces it is typed in: each word of the catalog with the language it came from (lang; the brand mark, kept
   * as written in every language, with mark), and the marks between them (spaces, "> ", line ends, a step's dots). */
  function logPieces() {
    if (!WORDS) {
      return [];
    }
    function word(key, mark) {
      var line = WORDS.line(key);
      return { text: line.text, lang: line.lang, mark: !!mark };
    }
    function logStep(key) {
      var label = word(key);
      var dots = new Array(Math.max(3, LEADER_COLUMN - label.text.length) + 1).join(".");
      return [label, { text: " " + dots + " " }, word("page.nostromo.boot.ok")];
    }
    return [].concat(
      [word("page.nostromo.boot.mark", true), { text: "  " }, word("page.nostromo.boot.rev"), { text: "\n\n> " }],
      logStep("page.nostromo.boot.link"), [{ text: "\n> " }],
      logStep("page.nostromo.boot.log"), [{ text: "\n> " }],
      logStep("page.nostromo.boot.pace"), [{ text: "\n> " }],
      [word("page.nostromo.boot.prices"), { text: "\n\n> " }, word("page.nostromo.boot.nominal")]
    );
  }

  /* The log's first count characters, then the cursor. In English one text node, as the log always was. On another language's
   * page each word is an element of its own carrying its language (lang="en" while it is English standing in; the brand mark
   * lang="en" translate="no"), so each is set in its own language's capitals; the marks between them are plain text. */
  function setText(box, cursor, pieces, count) {
    if (!WORDS || WORDS.page === "en") {
      box.textContent = pieces.map(function (p) { return p.text; }).join("").slice(0, count);
    } else {
      box.textContent = "";
      var left = count;
      for (var i = 0; i < pieces.length && left > 0; i++) {
        var part = pieces[i].text.slice(0, left);
        left -= part.length;
        if (pieces[i].lang === undefined) {
          box.appendChild(document.createTextNode(part));
          continue;
        }
        var el = document.createElement("span");
        el.textContent = part;
        if (pieces[i].mark) {
          el.setAttribute("lang", "en");
          el.setAttribute("translate", "no");
        } else if (pieces[i].lang && pieces[i].lang !== WORDS.page) {
          el.setAttribute("lang", pieces[i].lang);
        }
        box.appendChild(el);
      }
    }
    box.appendChild(cursor);
  }

  function start() {
    if (FX) {
      FX.watch(document.getElementById("main"));
    }
    if (started) {
      return;
    }
    started = true;
    var overlay = document.getElementById("boot");
    var box = document.getElementById("boot-text");
    if (!overlay || !box) {
      if (FX) {
        FX.boot.release();
      }
      return;
    }
    var cursor = document.createElement("span");
    cursor.className = "nm-boot-cur";
    cursor.setAttribute("aria-hidden", "true");
    var pieces = logPieces();
    var length = pieces.reduce(function (n, p) { return n + p.text.length; }, 0);
    var perStep = Math.max(STEP_CHARS, Math.ceil(length / STEPS_MAX));

    function finish() {
      timers.forEach(function (t) { window.clearTimeout(t); });
      timers = [];
      overlay.classList.add("is-done");
      markSeen();
      if (FX) {
        FX.boot.end();                       // the page enters as the tube collapses
      }
      timers.push(window.setTimeout(function () {
        overlay.classList.remove("is-on", "is-done");
        overlay.setAttribute("hidden", "");
      }, 700));
      overlay.removeEventListener("click", finish);
      document.removeEventListener("keydown", onKey);
    }

    function onKey(event) {
      if (event.key === "Escape" || event.key === "Enter" || event.key === " ") {
        finish();
      }
    }

    if (seenThisSession() || reducedMotion()) {
      setText(box, cursor, pieces, length);
      overlay.setAttribute("hidden", "");
      markSeen();
      if (FX) {
        FX.boot.release();
      }
      return;
    }

    overlay.removeAttribute("hidden");
    overlay.classList.add("is-on");
    overlay.addEventListener("click", finish);
    document.addEventListener("keydown", onKey);
    if (FX) {
      FX.boot.begin();                       // the overlay covers the page: the curtain goes, the entrance waits
      if (FX.onReduced) {
        FX.onReduced(function () {           // reduce motion was switched on (the setting or the OS) while the boot plays
          if (overlay.classList.contains("is-on") && !overlay.classList.contains("is-done")) {
            finish();
            overlay.classList.remove("is-on", "is-done");      // no collapse to wait for: it is gone now
            overlay.setAttribute("hidden", "");
          }
        });
      }
    }
    var count = 0;
    (function step() {
      count = Math.min(length, count + perStep);
      setText(box, cursor, pieces, count);
      if (count < length) {
        timers.push(window.setTimeout(step, STEP_MS));
      } else {
        timers.push(window.setTimeout(finish, HOLD_MS));
      }
    })();
  }

  // ── the motion layer ────────────────────────────────────────────────────────────

  /* Steps, not curves. Card i starts at 40 + 55 i ms; `at` is ms after the card starts, `per` the ms a character takes and
   * `cap` the most one text may take (so "13%" types in 132 ms and a long label still ends in time). The title block
   * starts at 0 and 120. */
  var dir = FX ? FX.director({
    id: "nostromo", c0: 40, step: 55, total: 1240, landMs: 760, ghost: false, defer: false,
    head: [
      { sel: ".nm-h1", at: 0, per: 24, cap: 260 },
      { sel: ".nm-sub", at: 120, per: 4, cap: 300 }
    ],
    card: [
      { sel: ".nm-tag, .nm-ttl", at: 100, per: 16, cap: 300 },
      { sel: ".nm-meta-t", at: 150, per: 9, cap: 260 },
      { sel: ".nm-big, .nm-stat-v", at: 150, per: 44, cap: 330 },
      { sel: ".nm-mrow .k", at: 170, per: 14, cap: 200 },
      { sel: ".nm-mrow .v", at: 200, per: 30, cap: 220 },
      { sel: ".nm-kv-grid .nm-kv b", at: 220, per: 12, cap: 240 }
    ],
    fallback: { at: 150, per: 44, cap: 330 },
    make: function (owner, el, at, g, style, early) {
      var text = FX.text.firstText(el);
      return text ? FX.typer(owner, text, at, g.per, g.cap, 90, early) : null;
    }
  }) : null;

  window.USAGE_MONITOR_THEME_FX = window.USAGE_MONITOR_THEME_FX || {};
  window.USAGE_MONITOR_THEME_FX.nostromo = { start: start };
  if (dir) {
    window.USAGE_MONITOR_THEME_FX.nostromo.enter = dir.enter;
    window.USAGE_MONITOR_THEME_FX.nostromo.cancel = dir.cancel;
    window.USAGE_MONITOR_THEME_FX.nostromo.arrive = FX.noticeCard;
  }
})();
