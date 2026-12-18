/* starbase.js: the Starbase flavour of the dashboard's motion layer (#68), a companion to starbase.motion.css.
 *
 * The four variants are four consoles, and each moves in its own way (the style guide's section 7.2): Federation's panels
 * light up and hold still, Empire's switch on in hard steps, Republic's are revealed slowly, Dominion's open from the spine.
 * All of that is CSS. This script gives the motion layer (motion.js) a director with no text effect: no heading or figure
 * types, decodes or rolls. The entrance only marks #main for its length, and a figure whose data has just arrived wears
 * .fx-land for a moment, which Federation and Republic fade in over 150 ms and Empire and Dominion show at once.
 *
 * The opening is the little Claude (the guide's section 7.4): a starfield on the variant's surface; Claude Code's pixel
 * mascot, with happy ^^ eyes, flies in from the bottom left, glows, stretches into a streak and snaps away in one small
 * flash; the stars hold, and the dashboard takes over. One opening for all four variants: a variant changes only its
 * colours. About 1.9 s, no words, no sound. It plays once per browser session (the flag sb-boot-session), never under
 * reduced motion, and a click, Esc, Enter or Space skips to the fade. A skip takes the streak and the flash away first, so it
 * never sets off a flash. The script times it (ST) and builds it; the motion sheet moves it.
 *
 * The mascot is Anthropic's character, and the eyes change it. If it cannot ship, the dashboard header's gauge glyph
 * (.nm-brand svg) flies in its place: set CRAFT below to "glyph". Only what flies changes; the path, the streak, the flash
 * and the timings stay.
 *
 * Without motion.js it registers start alone, and the page is complete and still.
 */
(function () {
  "use strict";

  var THEME = "starbase";
  var ROOT = document.documentElement;
  var FX = window.USAGE_MONITOR_FX || null;

  // ── the director: no text effects ───────────────────────────────────────────────

  /* A figure whose data has just arrived wears .fx-land for this long. The sheet fades it in over 150 ms in Federation and
   * Republic and draws nothing for it in Empire and Dominion, where a new number steps in. */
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

  /* Card i starts at 30 + 30 i ms (the sheet's delays). No group of the page is typed or rolled, so an entrance writes no
   * text; the fallback group is an arriving figure's. Federation, Empire and Dominion end by 940 ms and Republic's slower
   * reveal by 1000 ms, so fx-run stays for 1000 ms (and 40). */
  var dir = FX ? FX.director({
    id: THEME, c0: 30, step: 30, total: 1000, landMs: 760, ghost: false, defer: false,
    head: [],
    card: [],
    fallback: { at: 0 },
    make: function (owner, el, at) {
      return landing(owner, el, at);
    }
  }) : null;

  // ── the opening: the little Claude ──────────────────────────────────────────────

  /* Milliseconds from the start: the stars fade in, the mascot flies in (0 to 720), glows (760 to 1000) and fades as the streak
   * stretches (1000 to 1180) and snaps (1180 to 1260); one flash (1240 to 1400); the empty starfield; the hand-over fades the
   * overlay out over 300 ms with the entrance under it, and the overlay goes 40 ms after the fade. The numbers are the demo's
   * (the guide's 7.4); the sheet reads them as --sb-d-* (durations) and --sb-t-* (start times) on the overlay. */
  var ST = { space: 200, fly: 720, glow: [760, 1000], glyphOut: [1000, 1120], streak: [1000, 1260], flash: [1240, 1400], handover: 1560, fade: 300, removed: 1900 };
  var FAILSAFE_MS = ST.removed + 500;        // the overlay goes whatever happens

  /* What flies: "mascot" (the little Claude) or "glyph" (the fallback: the header's gauge glyph, cloned as Gates clones it). */
  var CRAFT = "mascot";

  /* The little Claude, measured from the sticker on a half grid (44 x 34 units): an 18 x 13 body with 2 x 4 arms and four 2 x 4
   * legs, and one ^ outline per eye, 8 x 4 units, where the square eye was. An HTML page needs no xmlns: the parser makes it SVG. */
  var MASCOT = '<svg viewBox="0 0 44 34" aria-hidden="true"><path class="sb-b-body" d="M4 0H40V8H44V16H40V34H36V26H32V34H28V26H16V34H12V26H8V34H4V16H0V8H4Z"/>' +
    '<path class="sb-b-eye" d="M9 8H11V9H12V10H13V11H14V12H12V11H11V10H9V11H8V12H6V11H7V10H8V9H9ZM33 8H35V9H36V10H37V11H38V12H36V11H35V10H33V11H32V12H30V11H31V10H32V9H33Z"/></svg>';

  var STARS = 48;                            // 40 of 1 px and 8 of 2 px
  var SEED = 20261125;
  var bootChecked = false;
  var bootAbort = null;

  /* A seeded integer hash in place of Math.random (the demo's), so every run draws the same sky. */
  function hash(n) {
    n = Math.imul((n | 0) ^ 0x9e3779b9, 0x85ebca6b);
    n = Math.imul(n ^ (n >>> 13), 0xc2b2ae35);
    return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
  }

  function reducedMotion() {
    if (ROOT.getAttribute("data-reduce-motion") === "1") {
      return true;
    }
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  function part(cls) {
    var el = document.createElement("div");
    el.className = cls;
    return el;
  }

  /* What flies, inside its box (.sb-b-g). The glyph is the dashboard's own, so the two never differ: one copy in accent and a
   * lit copy in text_bright that fades in during the glow. */
  function craft(box) {
    var brand = CRAFT === "glyph" ? document.querySelector(".nm-brand svg") : null;
    if (!brand) {
      box.classList.add("is-mascot");
      box.innerHTML = MASCOT;
      return;
    }
    ["sb-b-gs", "sb-b-gl"].forEach(function (cls) {
      var glyph = brand.cloneNode(true);
      glyph.removeAttribute("width");
      glyph.removeAttribute("height");
      glyph.setAttribute("class", cls);
      box.appendChild(glyph);
    });
  }

  /* The overlay: the stars, the two wrappers that carry the flight point (x and y take different curves, so the path bends),
   * what flies, the streak on its rotated wrapper, and the flash. Everything is placed in vw, vh and vmin by the sheet, so a
   * resize refits it as it plays. */
  function buildBoot() {
    var ov = part("sb-boot");
    ov.setAttribute("aria-hidden", "true");
    var ms = function (v) { return v + "ms"; };
    var vars = {
      "--sb-d-space": ms(ST.space), "--sb-d-fly": ms(ST.fly),
      "--sb-t-glow": ms(ST.glow[0]), "--sb-d-glow": ms(ST.glow[1] - ST.glow[0]),
      "--sb-t-out": ms(ST.glyphOut[0]), "--sb-d-out": ms(ST.glyphOut[1] - ST.glyphOut[0]),
      "--sb-t-streak": ms(ST.streak[0]), "--sb-d-streak": ms(ST.streak[1] - ST.streak[0]),
      "--sb-t-flash": ms(ST.flash[0]), "--sb-d-flash": ms(ST.flash[1] - ST.flash[0]),
      "--sb-d-fade": ms(ST.fade)
    };
    Object.keys(vars).forEach(function (k) { ov.style.setProperty(k, vars[k]); });
    var stars = part("sb-b-stars");
    for (var i = 0; i < STARS; i++) {
      var star = document.createElement("i");
      var size = i < 40 ? "1px" : "2px";
      star.style.setProperty("left", (hash(SEED + i * 3) * 100).toFixed(2) + "%");
      star.style.setProperty("top", (hash(SEED + i * 3 + 1) * 100).toFixed(2) + "%");
      star.style.setProperty("width", size);
      star.style.setProperty("height", size);
      star.style.setProperty("opacity", (0.3 + hash(SEED + i * 3 + 2) * 0.4).toFixed(2));
      stars.appendChild(star);
    }
    var x = part("sb-b-x");
    var y = part("sb-b-y");
    var g = part("sb-b-g");
    craft(g);
    y.appendChild(g);
    x.appendChild(y);
    var rot = part("sb-b-rot");
    rot.appendChild(part("sb-b-streak"));
    var flash = part("sb-b-flash");
    ov.appendChild(stars);
    ov.appendChild(x);
    ov.appendChild(rot);
    ov.appendChild(flash);
    return { ov: ov, rot: rot, flash: flash };
  }

  function playBoot(screen) {
    var built = buildBoot();
    var ov = built.ov;
    var left = false;
    var handTimer = 0;
    var hideTimer = 0;
    var safeTimer = 0;

    function cleanup() {
      ov.removeEventListener("click", onSkip);
      document.removeEventListener("keydown", onKey);
    }

    function hide() {
      window.clearTimeout(handTimer);
      window.clearTimeout(hideTimer);
      window.clearTimeout(safeTimer);
      cleanup();
      if (ov.parentNode) {
        ov.parentNode.removeChild(ov);
      }
      bootAbort = null;
    }

    /* A skip takes the streak and the flash away before the fade: no flash is set off, and one under way goes at once. */
    function dropLight() {
      [built.rot, built.flash].forEach(function (el) {
        if (el.parentNode) {
          el.parentNode.removeChild(el);
        }
      });
    }

    function leave(skipped) {
      if (left) {
        return;
      }
      left = true;
      window.clearTimeout(handTimer);
      cleanup();
      if (skipped) {
        dropLight();
      }
      FX.boot.mark(THEME);
      ov.classList.add("is-leave");
      FX.boot.end();                           // the page enters under the fading overlay
      hideTimer = window.setTimeout(hide, ST.fade + 40);
    }

    function onSkip() { leave(true); }

    function onKey(event) {
      if (event.key === "Escape" || event.key === "Enter" || event.key === " ") {
        leave(true);
      }
    }

    ov.addEventListener("click", onSkip);
    document.addEventListener("keydown", onKey);
    screen.appendChild(ov);
    FX.boot.begin();                           // the overlay covers the page: the curtain goes, the entrance waits
    handTimer = window.setTimeout(function () { leave(false); }, ST.handover);
    safeTimer = window.setTimeout(function () {
      dropLight();
      if (!left) {
        left = true;
        FX.boot.mark(THEME);
        FX.boot.end();
      }
      hide();
    }, FAILSAFE_MS);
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
    if (!screen || !FX.boot.due(THEME)) {
      FX.boot.release();
      return;
    }
    playBoot(screen);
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
  window.USAGE_MONITOR_THEME_FX.starbase = { start: start };
  if (dir) {
    window.USAGE_MONITOR_THEME_FX.starbase.enter = dir.enter;
    window.USAGE_MONITOR_THEME_FX.starbase.cancel = dir.cancel;
    window.USAGE_MONITOR_THEME_FX.starbase.arrive = FX.noticeCard;
  }
})();
