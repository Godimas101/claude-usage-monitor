/* starbase.js: the Starbase flavour, as small as the page allows until its motion lands (#68).
 *
 * Starbase has no boot and no text effects (DESIGN_NOTES 2.11), and its entrances are still to come, so this registers the
 * start hook app.js calls once the script has loaded, and gives the motion layer (motion.js) a director with nothing to
 * play: no heading or figure is typed, no card waits for a run, and a card whose numbers arrive is only noticed. Without
 * motion.js it registers start alone, and the page is complete and still. Reduced motion changes nothing here: nothing moves.
 */
(function () {
  "use strict";

  var FX = window.USAGE_MONITOR_FX || null;

  /* Called by app.js after this file loads, once per page load and again when the theme comes back. Starbase has no opening
   * (motion.js raises no curtain for it), so there is nothing to start. */
  function start() {
    return undefined;
  }

  /* No group of the page is typed or rolled: an entrance only marks #main for its length, which no Starbase rule reads. */
  var dir = FX ? FX.director({
    id: "starbase", c0: 0, step: 0, total: 0, landMs: 0, ghost: false, defer: false,
    head: [],
    card: [],
    fallback: { at: 0, per: 0, cap: 0 },
    make: function () {
      return null;
    }
  }) : null;

  window.USAGE_MONITOR_THEME_FX = window.USAGE_MONITOR_THEME_FX || {};
  window.USAGE_MONITOR_THEME_FX.starbase = { start: start };
  if (dir) {
    window.USAGE_MONITOR_THEME_FX.starbase.enter = dir.enter;
    window.USAGE_MONITOR_THEME_FX.starbase.cancel = dir.cancel;
    window.USAGE_MONITOR_THEME_FX.starbase.arrive = FX.noticeCard;
  }
})();
