/* overseer.js: the Overseer flavour, as small as the page allows until its motion and its boot land (#81).
 *
 * The dashboard's look is all in overseer.css (#80): the weathered case, the screens and every page. Its entrance, the hover
 * and the boot are #81's, so this registers the start hook app.js calls once the script has loaded, and gives the motion
 * layer (motion.js) a director with nothing to play: no heading or figure is typed, no card waits for a run, and a card whose
 * numbers arrive is only noticed. Without motion.js it registers start alone, and the page is complete and still. Reduced
 * motion changes nothing here: nothing moves.
 */
(function () {
  "use strict";

  var FX = window.USAGE_MONITOR_FX || null;

  /* Called by app.js after this file loads, once per page load and again when the theme comes back. Overseer's boot is #81's,
   * so there is nothing to start yet. */
  function start() {
    return undefined;
  }

  /* No group of the page is typed or rolled: an entrance only marks #main for its length, which no Overseer rule reads. */
  var dir = FX ? FX.director({
    id: "overseer", c0: 0, step: 0, total: 0, landMs: 0, ghost: false, defer: false,
    head: [],
    card: [],
    fallback: { at: 0, per: 0, cap: 0 },
    make: function () {
      return null;
    }
  }) : null;

  window.USAGE_MONITOR_THEME_FX = window.USAGE_MONITOR_THEME_FX || {};
  window.USAGE_MONITOR_THEME_FX.overseer = { start: start };
  if (dir) {
    window.USAGE_MONITOR_THEME_FX.overseer.enter = dir.enter;
    window.USAGE_MONITOR_THEME_FX.overseer.cancel = dir.cancel;
    window.USAGE_MONITOR_THEME_FX.overseer.arrive = FX.noticeCard;
  }
})();
