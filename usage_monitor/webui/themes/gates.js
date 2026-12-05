/* gates.js: the Gates flavour of the dashboard (Windows 11 Fluent), a companion to gates.css.
 * The page works without it: icons and swatch colours are simply absent.
 *
 * Gates shows the page's words as app.js writes them: the catalog's in natural case, names as given, and the dates,
 * durations and labels app.js writes in Gates' own case (#101; before it, this script set the capitals the page wrote in
 * sentence case). This script changes no word. It
 *   - flags html[data-g-icons] when Segoe Fluent Icons (or Segoe MDL2 Assets) is installed, which turns the glyphs on;
 *   - gives each status chip the tone app.js set on it (data-tone: ok, warn, alert, acc, or neutral; anything else is neutral),
 *     as data-g-tone, so an "under pace" chip is green and an "at risk" chip amber;
 *   - sets the small percent sign on the big percentages, and puts the figure back when another theme takes over;
 *   - reads the accent colours from /api/themes (the call app.js makes too) and flags html[data-g-swatches].
 * Nothing here stores or prints a token, a message or a file. app.js calls window.USAGE_MONITOR_THEME_FX.gates.start() once this
 * file has loaded and again whenever the theme is applied; the script watches data-theme and stops when it is not gates.
 *
 * The motion layer (motion.js, gates.motion.css) is Windows 11 Fluent: enter(main, page) plays the page's entrance (the
 * cards fade and rise 8 px, staggered; the figures roll up; the bars fill on the decelerate curve), cancel(main) finishes it,
 * and arrive(card) plays the roll and the fill for a card whose data has just landed (until then a figure and a bar are the
 * Fluent shimmer skeleton). The loading screen is Windows 11's: a full-window Mica surface with the app glyph, the name,
 * the five dots that orbit and a line of status, once per browser session, a click or Esc skips it, never under reduced
 * motion; the dashboard's entrance plays as it fades. Its name and status are the page's (window.USAGE_MONITOR_WORDS, which
 * app.js sets before it adds this file: the product's name and the catalog's line); without it they are empty.
 */
(function () {
  "use strict";

  var THEME = "gates";
  var ROOT = document.documentElement;
  var TONE_IDS = ["ok", "warn", "alert", "acc"];
  var ICON_PROBE = String.fromCharCode(0xE916);   // Segoe Fluent Icons: the stopwatch glyph

  var FX = window.USAGE_MONITOR_FX || null;
  var WORDS = window.USAGE_MONITOR_WORDS || null;
  var active = false;
  var screen = null;
  var observer = null;
  var undo = [];                 // [{ref: WeakRef(element), text}] so a theme change can put a big figure back
  var swatchState = "idle";      // idle | loading | ready
  var swatchStyle = null;

  // ── the page's text: chip tones and the percent sign, never its words ───────────

  function remember(target, text) {
    if (typeof WeakRef !== "function") {
      return;
    }
    undo.push({ ref: new WeakRef(target), text: text });
    if (undo.length > 2000) {
      // a figure that app.js has since replaced needs no putting back
      undo = undo.filter(function (entry) {
        var node = entry.ref.deref();
        return node !== undefined && node.isConnected;
      });
    }
  }

  /* A text node app.js wrote: the tone of the chip it is in, and the sign of a big percentage it is. */
  function fixText(node) {
    var host = node.parentElement;
    if (host) {
      var chip = host.closest(".nm-chip");
      if (chip) {
        toneChip(chip);
      }
      splitPercent(host);
    }
  }

  /* "13%" in a big figure: the sign is set smaller, as in the approved design. It stays on the side the page's language
   * writes it, with its space (#91: "34 %" in French, "%34" in Turkish); a space inside the digits is a group sign. */
  function splitPercent(el) {
    if (!el.classList.contains("nm-big") || el.classList.contains("m") || el.classList.contains("s") || el.childNodes.length !== 1) {
      return;
    }
    var text = el.textContent;
    var after = /^(\d(?:[\d.,]|[\u00a0\u202f](?=\d))*)([\u00a0\u202f]?%)$/.exec(text);
    var before = after ? null : /^(%[\u00a0\u202f]?)(\d(?:[\d.,]|[\u00a0\u202f](?=\d))*)$/.exec(text);
    if (!after && !before) {
      return;
    }
    remember(el, text);
    var sign = document.createElement("small");
    if (after) {
      el.textContent = after[1];
      sign.textContent = after[2];
      el.appendChild(sign);
    } else {
      el.textContent = before[2];
      sign.textContent = before[1];
      el.insertBefore(sign, el.firstChild);
    }
  }

  /* The tone is app.js's, from the status the chip shows (data-tone), never from its words. */
  function toneChip(chip) {
    var tone = chip.getAttribute("data-tone");
    chip.setAttribute("data-g-tone", TONE_IDS.indexOf(tone) >= 0 ? tone : "neutral");
  }

  /* Every text node of what app.js drew (a chart's SVG holds no chip and no big figure). */
  function fixTree(node) {
    if (node.nodeType === 3) {
      fixText(node);
      return;
    }
    if (node.nodeType !== 1 || (node.closest && node.closest("svg"))) {
      return;
    }
    var walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT, null);
    var list = [];
    for (var n = walker.nextNode(); n; n = walker.nextNode()) {
      list.push(n);
    }
    list.forEach(fixText);
  }

  function onMutations(records) {
    var seen = new Set();
    records.forEach(function (record) {
      if (record.type === "characterData") {
        seen.add(record.target);
        return;
      }
      Array.prototype.forEach.call(record.addedNodes, function (node) { seen.add(node); });
    });
    seen.forEach(function (node) {
      try {
        if (node.isConnected) {
          fixTree(node);
        }
      } catch (e) {
        /* one odd node must not stop the rest */
      }
    });
  }

  function restore() {
    var list = undo;
    undo = [];
    list.forEach(function (entry) {
      var target = entry.ref.deref();
      if (target && target.isConnected) {
        target.textContent = entry.text;
      }
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-g-tone]"), function (el) { el.removeAttribute("data-g-tone"); });
  }

  // ── icons and swatches ──────────────────────────────────────────────────────────

  function hasFont(family) {
    try {
      var ctx = document.createElement("canvas").getContext("2d");
      ctx.font = '32px "' + family + '", monospace';
      var a = ctx.measureText(ICON_PROBE).width;
      ctx.font = '32px "' + family + '", serif';
      return a === ctx.measureText(ICON_PROBE).width;
    } catch (e) {
      return false;
    }
  }

  function flagIcons() {
    if (hasFont("Segoe Fluent Icons") || hasFont("Segoe MDL2 Assets")) {
      ROOT.setAttribute("data-g-icons", "1");
    }
  }

  function swatchRules(themes) {
    var gates = (themes || []).filter(function (t) { return t && t.id === THEME; })[0];
    var rules = [];
    ((gates && gates.variants) || []).forEach(function (v) {
      var hex = v && v.colors && /^#[0-9a-f]{6}/i.test(v.colors.accent || "") ? v.colors.accent.slice(0, 7).toLowerCase() : "";
      var accent = String(v && v.accent || "");
      var mode = v && (v.mode === "light" || v.mode === "dark") ? v.mode : "";
      if (hex && mode && /^[a-z0-9_-]+$/.test(accent)) {
        rules.push("html[data-variant$=\"-" + mode + "\"] [data-accent=\"" + accent + "\"]{--g-swatch:" + hex + "}");
      }
    });
    return rules.join("\n");
  }

  function loadSwatches() {
    if (swatchState !== "idle") {
      return;
    }
    var meta = document.querySelector('meta[name="monitor-token"]');
    swatchState = "loading";
    fetch("/api/themes", {
      headers: { "X-Monitor-Token": meta ? meta.getAttribute("content") || "" : "", Accept: "application/json" },
      cache: "no-store", credentials: "omit"
    }).then(function (res) {
      return res.ok ? res.json() : null;
    }).then(function (data) {
      var css = data ? swatchRules(data.themes) : "";
      if (!css || !active) {
        swatchState = "idle";
        return;
      }
      swatchStyle = document.createElement("style");
      swatchStyle.id = "gates-swatches";
      swatchStyle.textContent = css;
      document.head.appendChild(swatchStyle);
      ROOT.setAttribute("data-g-swatches", "1");
      swatchState = "ready";
    }).catch(function () {
      swatchState = "idle";
    });
  }

  // ── the motion layer ────────────────────────────────────────────────────────────

  /* Calm and traditional. Card i starts at 30 + 30 i ms; `at` is ms after the card starts. The figures roll up on the Fluent
   * decelerate curve cubic-bezier(0.1, 0.9, 0.2, 1); a bar fills on the same curve (barMs, in motion.js). The figures are
   * read after this file has set a big percentage's small sign (defer: a microtask), so "13%" rolls as "13" with its small "%". */
  var dir = FX ? FX.director({
    id: THEME, c0: 30, step: 30, total: 940, landMs: 700, barMs: 520, ghost: true, defer: true,
    card: [{ sel: ".nm-big:not(.is-text), .nm-stat-v:not(.is-text), .nm-mrow .v", at: 70, dur: 500 }],
    fallback: { at: 70, dur: 500 },
    make: function (owner, el, at, g, style) {
      return FX.roller(owner, el, at, g.dur, style);
    }
  }) : null;

  // ── the loading screen ──────────────────────────────────────────────────────────

  var BOOT_HOLD_MS = 1350;       // the screen stays this long, then it leaves (333 ms): about 1.7 s in all
  var BOOT_LEAVE_MS = 333;       // Fluent's long duration
  var bootChecked = false;
  var bootAbort = null;

  function reducedMotion() {
    if (ROOT.getAttribute("data-reduce-motion") === "1") {
      return true;
    }
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  function buildBoot() {
    var box = document.createElement("div");
    box.className = "g-boot";
    box.setAttribute("aria-hidden", "true");
    box.hidden = true;
    var inner = document.createElement("div");
    inner.className = "g-b-in";
    var brand = document.querySelector(".nm-brand svg");
    if (brand) {
      var glyph = brand.cloneNode(true);       // the dashboard's own glyph, so the two never differ
      glyph.removeAttribute("width");
      glyph.removeAttribute("height");
      glyph.setAttribute("class", "g-b-glyph");
      inner.appendChild(glyph);
    }
    // the product's name as written (a name: translate="no" on another language's page) and the status line, the catalog's
    // (lang="en" there while it is English standing in): text, never markup
    var other = !!WORDS && WORDS.page !== "en";
    var title = document.createElement("div");
    title.className = "g-b-title";
    title.textContent = WORDS ? WORDS.product : "";
    if (other) {
      title.setAttribute("translate", "no");
    }
    inner.appendChild(title);
    var ring = document.createElement("div");
    ring.className = "g-ring";
    ring.innerHTML = "<i></i><i></i><i></i><i></i><i></i>";
    inner.appendChild(ring);
    var status = document.createElement("div");
    status.className = "g-b-status";
    var line = WORDS ? WORDS.line("page.gates.boot.status") : { text: "", lang: "" };
    status.textContent = line.text;
    if (other && line.lang && line.lang !== WORDS.page) {
      status.setAttribute("lang", line.lang);
    }
    inner.appendChild(status);
    box.appendChild(inner);
    return box;
  }

  function playBoot() {
    var ov = buildBoot();
    screen.appendChild(ov);
    var left = false;
    var holdTimer = 0;
    var hideTimer = 0;

    function cleanup() {
      ov.removeEventListener("click", leave);
      document.removeEventListener("keydown", onKey);
    }

    function hide() {
      window.clearTimeout(holdTimer);
      window.clearTimeout(hideTimer);
      cleanup();
      if (ov.parentNode) {
        ov.parentNode.removeChild(ov);
      }
      bootAbort = null;
    }

    function leave() {
      if (left) {
        return;
      }
      left = true;
      window.clearTimeout(holdTimer);
      cleanup();
      FX.boot.mark(THEME);
      ov.classList.add("is-out");
      FX.boot.end();                           // the dashboard rises as the screen fades: a crossfade
      hideTimer = window.setTimeout(hide, BOOT_LEAVE_MS + 40);
    }

    function onKey(event) {
      if (event.key === "Escape" || event.key === "Enter" || event.key === " ") {
        leave();
      }
    }

    ov.hidden = false;
    ov.classList.add("is-on");
    ov.addEventListener("click", leave);
    document.addEventListener("keydown", onKey);
    FX.boot.begin();                           // the screen covers the page: the curtain goes, the entrance waits
    holdTimer = window.setTimeout(leave, BOOT_HOLD_MS);
    /* the theme changed or reduce motion was switched on while it plays: gone at once */
    bootAbort = function () {
      if (!left) {
        left = true;
        FX.boot.mark(THEME);
        FX.boot.end();
      }
      hide();
    };
  }

  function maybeBoot() {
    if (bootChecked || !FX || !screen) {
      return;
    }
    bootChecked = true;
    if (reducedMotion()) {
      FX.boot.mark(THEME);                     // no screen, flag set, the page at once
      FX.boot.release();
      return;
    }
    if (!FX.boot.due(THEME)) {
      FX.boot.release();
      return;
    }
    playBoot();
  }

  // ── life cycle ──────────────────────────────────────────────────────────────────

  function start() {
    if (active || ROOT.getAttribute("data-theme") !== THEME) {
      return;
    }
    screen = document.getElementById("screen") || document.body;
    active = true;
    flagIcons();
    try {
      fixTree(screen);
    } catch (e) {
      /* the page still reads fine without the tones and the small sign */
    }
    observer = new MutationObserver(onMutations);
    observer.observe(screen, { childList: true, subtree: true, characterData: true });
    loadSwatches();
    if (FX) {
      FX.watch(document.getElementById("main"));
      maybeBoot();
    }
  }

  function stop() {
    if (!active) {
      return;
    }
    active = false;
    if (bootAbort) {
      bootAbort();
    }
    if (observer) {
      observer.disconnect();
      observer = null;
    }
    restore();
    ROOT.removeAttribute("data-g-icons");
    ROOT.removeAttribute("data-g-swatches");
    if (swatchStyle && swatchStyle.parentNode) {
      swatchStyle.parentNode.removeChild(swatchStyle);
    }
    swatchStyle = null;
    swatchState = "idle";
  }

  new MutationObserver(function () {
    if (ROOT.getAttribute("data-theme") === THEME) {
      start();
    } else {
      stop();
    }
  }).observe(ROOT, { attributes: true, attributeFilter: ["data-theme"] });

  if (FX && FX.onReduced) {
    FX.onReduced(function () {                 // reduce motion was switched on (the setting or the OS): the loading screen goes
      if (bootAbort) {
        bootAbort();
      }
    });
  }

  window.USAGE_MONITOR_THEME_FX = window.USAGE_MONITOR_THEME_FX || {};
  window.USAGE_MONITOR_THEME_FX.gates = { start: start };
  if (dir) {
    window.USAGE_MONITOR_THEME_FX.gates.enter = dir.enter;
    window.USAGE_MONITOR_THEME_FX.gates.cancel = dir.cancel;
    window.USAGE_MONITOR_THEME_FX.gates.arrive = FX.noticeCard;
  }
})();
