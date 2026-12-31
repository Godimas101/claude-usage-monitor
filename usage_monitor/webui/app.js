/* app.js: the dashboard client. Polls /api/state every 2 s while the window is visible (ETag, so an
 * unchanged state costs a 304), routes on the hash (#overview #limits #cost #efficiency #history #settings
 * #about; #nerds, the old name of Efficiency, still opens it), and renders from the live MonitorState plus the
 * statistics reports (/api/analytics/<name>, /api/export). Settings apply at once through POST /api/settings.
 * Dependencies: charts.js (window.MonitorCharts). The theme's own script (themes/<id>.js, which registers
 * window.USAGE_MONITOR_THEME_FX[id]) and the motion layer (motion.js) are optional: without them the page is complete and still.
 * Nothing here stores a token, a message or a file body. The token comes from the page's meta tag.
 *
 * ── Markup contract for theme authors ─────────────────────────────────────────────────────────────
 * The markup is shared by every theme. A theme's CSS (themes/<id>.css) owns layout, shape and effect and
 * reads colour from the token variables the server sets on :root: --bg --surface --surface-alt --border
 * --border-dim --text --text-bright --text-dim --accent --accent-alt --ok --warn --alert --track --glow
 * --stale, plus --font-display/-body/-mono, --radius, --radius-control, --chamfer, --stroke. The class
 * prefix nm- is historic ("monitor") and shared by every theme. Chart colours come from --chart-* variables
 * that fall back to those tokens (charts.js lists them); --chart-pips: 1 draws bars as pips.
 * Two tiny structural stylesheets (this file's and charts.js's, each inserted first in <head> so any theme rule
 * wins) make the parts work with no theme at all: hidden helper text (.nm-sr), the tooltip's position,
 * the odometer's digit strips, segmented bars (.nm-cells, .nm-ratio), the time-left bar (.nm-remain, hidden), the
 * chart hosts, and the invisible text of a value that has not arrived (see Pending). Everything
 * else, and all of the look, is the theme's. Text is natural case wherever a theme may want a different
 * one (use text-transform). The words of the overview and limits cards and of the banners are the catalog's (#98), and so
 * are Cost & value's, Efficiency's, History's (its export lines too) and the charts' (#99), and Settings', the guard card's, the
 * sign-in help's and About's (#100), in natural case: Nostromo and Night City set the cards' approved capitals with
 * text-transform. Python's own words (the guard card's setup lines, the local API's refusals, the status detail, the export's and
 * the supporters list's failures) come with codes the page words outside English (#102; the supporters list's failure in English
 * too, the owner's one English change); an English page shows Python's other text as before. What CSS cannot case is written in the look's case: a list's choices and a box's placeholder (syncOptions);
 * Gates shows the page's words as written (#101: no script re-cases them). What stays in capitals in the markup is data and
 * figures, in the looks that set capitals: English's limit labels (identity strings), names (FMT.upper, #91), dates and the
 * badges' durations; Gates writes them in its own case (lookUpper, lookFmt, labelCase), its attributes in the capitals. An element a theme's
 * entrance moves (.nm-tag .nm-ttl .nm-meta-t .nm-mrow .k, .nm-kv-grid b, .nm-stat-v) holds its words as its own text.
 * On another language's page the element itself carries lang="en" for English's words and translate="no" for a name, never a
 * span inside it; an English page's markup has neither.
 *
 * Shell       .nm-screen > .nm-content > header.nm-bar (.nm-brand .nm-bar-r .nm-uplink .nm-alive
 *             .nm-refresh) + .nm-app > nav.nm-nav (.nm-kick .nm-menu a.on .nm-health .nm-kv .nm-phos
 *             .nm-sw) + main.nm-main; overlays .nm-boot .nm-scan .nm-vig; #tip.nm-tip is the one tooltip.
 *             Its words, the header's and the sidebar's are the catalog's (#98: shell.*, header.*, nav.*), in natural case: a
 *             theme sets them in capitals with text-transform. Gates has words of its own (page.gates.*) where it says
 *             something else ("Connecting" for ACQUIRING). The product's name is written in the shell and kept as it is.
 *             #uplink carries data-status (live stale offline paused rate_limited no_credentials loading; the page's lost
 *             link is offline) in every look. Starbase (#66) says the widget's status word in #uplink-text, in the variant's
 *             words (widget.starbase.*), and marks the usage guard: #screen[data-guard=armed|holding] and span#guard-mark
 *             after #data-age, its words as its own text (GUARD; HOLD and the time left), there only while the guard is on.
 *             Overseer (#80) prints its header on the metal of its case: while it is the look the header also holds
 *             b.nm-brand-k (the brand's big word, page.overseer.brand) first in .nm-brand, div.nm-gap[aria-hidden] after
 *             .nm-brand (a span each for the session, the week and a scoped limit: b.nm-gauge[style=--ov-a] > the
 *             needle gauge's svg, and i, the window's caption; the needle, line.ov-g-needle, is drawn upright and --ov-a is
 *             its turn, the reading's angle, which a new reading changes on the same element, so the needle turns there
 *             (#127); .fx-rise on each gauge with a needle while the entrance that opens the dashboard plays, #127), and
 *             span.nm-lbl[data-lbl=link|age] before #uplink and #data-age (LINK and DATA AGE, printed; #data-age then holds
 *             the age alone); #uplink-text and the health box's link row say the widget's status word; #screen carries
 *             data-plate (none, warning, critical: the worst severity plate of every limit, while the readings are live or
 *             paused; a limit the usage guard holds on counts as critical, #128; a gauge marks no severity, #131); #uplink
 *             carries data-held while the guard holds on a limit as the limit cards read it (heldOf, never on old readings),
 *             and the sheet lays a live or paused lamp at half its opacity then (#130). A printed
 *             word that is one demo.css measured (USAGE, FABLE 7D, DATA AGE, DATA HEALTH, SOURCES) carries data-ov-fade, its
 *             one fainter letter. None of it in any other look.
 *             The colour switch is .nm-phos > #phos-label (its word) + #variants.nm-sw[role=group][aria-labelledby=phos-label]
 *             (a group its word names, #82) > button[data-accent] (.on and
 *             aria-pressed="true" on the chosen colour, aria-pressed="false" on the rest), worded by the theme's entry in
 *             COLOUR_SWITCHES (#82): the word, the colours' names in full or a short code, and whether a button carries a
 *             tooltip. Overseer draws the buttons as its five keys and turns its knob to the one marked .on.
 * Page        .nm-head > h1.nm-h1 (+ .nm-cur) + p.nm-sub, the catalog's heading.<page>.*, each the element's own text (a
 *             theme's entrance types it), lang="en" on the element while it is English on another language's page;
 *             on the Overview, while a limit is reported and this PC has Claude Code activity, the sub-tabs stand between the
 *             two (#126): div.nm-subtabs.nm-seg[role=tablist][aria-label] > button[role=tab][data-scope=all|session|weekly|
 *             scoped][data-fid][data-word][aria-selected][aria-controls=ov-panel][aria-label="<word>, <window>"] (the chosen
 *             one .on, tabindex 0, the others -1; its word its own text, in natural case: a look sets capitals, and Gates keeps
 *             it as written; the scoped tab is its model's name, translate="no" outside English), and the grid is then
 *             #ov-panel[role=tabpanel][aria-labelledby=ov-tab-<chosen>]. The row is .nm-seg so each look draws its tabs as its
 *             segments; a look seats it on the title's line so the head is no taller with it, and no word moves when the
 *             choice does. The sentence is the page's own on every tab.
 *             .nm-msg is a status banner (role=status);
 *             .nm-hazard the critical stripe. The overview body is .nm-grid (3 columns, 3 rows); every
 *             other page is .nm-pgrid (12 columns) whose children take .span-3 .span-4 .span-5 .span-6
 *             .span-7 .span-8 or .wide (all 12); below 1000 px everything is one column.
 *             .nm-colstack stacks two cards in one grid cell; .nm-toolbar (.nm-toolbar-k, .nm-toolbar-n)
 *             is a full-width row of controls.
 * Update      .nm-update[role=status] > .nm-update-t (b: "Claude Usage Monitor vX.Y is available", span: what Update now
 *             does) + .nm-actions (button.nm-btn[data-action=update-now | update-notes | update-skip]) + .nm-status +
 *             .nm-uprog#update-banner-progress[aria-live=off] (the run, see Progress). The first banner of every page but
 *             Settings (which has the same buttons in its System card), present only while /api/state reports a release that
 *             was not skipped. Its words and the System card's update rows, buttons and line are the catalog's (#97:
 *             banner.update.*, settings.update.*), in natural case: a theme sets them in capitals with text-transform. A line
 *             that is English on another language's page carries lang="en". The run's block has a .nm-status of its own, so a
 *             theme reaches the banner's line as .nm-update > .nm-status, and places the block as .nm-update > .nm-uprog.
 * Progress    A running update (#58): .nm-uprog#set-update-progress in Settings' System card, and (#114) the same block in the
 *             update banner on every other page, after its line; hidden while there is none to show; .is-warn while the
 *             download stalls, .is-crit once the update failed or the dashboard lost the monitor.
 *             Made of the guard card's parts: .nm-verdict > three .nm-chip steps (Download, Check, Restart), each with
 *             data-step=done|now|next|stalled|failed and the tones of the guard's chips (done is-ok, now acc, next neutral and
 *             dimmed as the theme dims a disabled control, stalled solid is-warn, failed solid is-crit); div[role=progressbar] >
 *             .nm-cells (data-pending while the size is not known; .hot once it failed); .nm-story (the sizes, as written; a line
 *             high when it has none); .nm-status (what it is doing). A theme tells the three steps apart with what it has and adds
 *             no motion: an unknown size is the theme's own pending bar, which holds still while the download stalls.
 * Trial       After a language change (#115): .nm-trial#language-trial[role=alertdialog][aria-modal] in .nm-screen beside
 *             .nm-content (inert while it shows) > .nm-trial-box > .nm-trial-half[data-trial-half=chosen] (h2.nm-trial-t,
 *             p.nm-trial-d: the page's language) + .nm-trial-half[data-trial-half=previous][lang] (the same in the previous
 *             language, left out where it reads the same) + .nm-trial-actions > button.nm-btn.solid[data-action=trial-keep] +
 *             button.nm-btn[data-action=trial-revert], each a span a line (the second, the previous language's, smaller). The
 *             title in natural case (Nostromo and Night City set capitals); the buttons grow; nothing in it moves.
 * Help        .nm-msg.nm-help[role=region] is the status banner grown into a help panel, for the two statuses only the user can fix
 *             (no_credentials: the steps to sign in; stale: what to do about an expired sign-in). b (the heading) + p + ol (the steps;
 *             a li may hold a .nm-cmd[data-command] > code.nm-path + button.nm-btn[data-action=copy-command][data-command]; the stale
 *             panel has one after its p) + .nm-actions (button.nm-btn.solid [data-action=check-again], .nm-links > a[data-external])
 *             + p.nm-status[role=status] (what a check found). A code is a command the user types; it keeps its case.
 * Card        section.nm-card[data-card=<key>][.wide|.span-N][.is-warn|.is-crit|.is-real] > .nm-card-in > .nm-card-t
 *             (.nm-tag | h2.nm-ttl, and .nm-meta-t; on a warned card .nm-sr.nm-sev, the severity chip's word outside English
 *             while it is English: sevWord) + the body. .is-real marks the one card of real money. A limit's card is
 *             [data-card^="limit-"] (limit-session, limit-weekly, limit-scoped[-<n>], limit-none), and [data-limit] once it has
 *             a reading. In Starbase a warned or critical limit card's title is followed by span.nm-sev (no .nm-sr), the
 *             widget's severity word in the variant's words (#66), and so in Overseer (#80; widget.overseer.severity.*).
 *             A limit card the usage guard holds on (#128: the guard holds and names the limit, the limit has a reading, the
 *             readings are live or paused) is .is-crit whatever its severity and carries data-held; in Starbase and Overseer
 *             its span.nm-sev says the cap it reached as the widget's row does (CAP 95%; HOLD where the guard names none). In
 *             every other look its title is followed by span.nm-cap, the word its widget draws after the held row's name
 *             (Nostromo's CAP 95%, Night City's CAP 95 or HOLD, Gates' Cap 95%; none in Nostromo and Gates where the guard
 *             names no cap), with the line's lang, and the card has no .nm-sr.nm-sev; a sheet that draws no .nm-cap hides it.
 * Values      .nm-big (sizes .h .m .s), .nm-big-row, .nm-row2 (.is-base), .nm-facts, .nm-chip (.solid
 *             .is-ok .is-warn .is-crit; [data-tone=ok|warn|alert|acc|neutral]), .nm-verdict, .nm-note, .nm-disc (a disclaimer), .nm-lede,
 *             .nm-story (a sentence), .nm-kv-grid (.is-one) > .nm-kv > span + b, .nm-kpi (.is-row) > .nm-kl,
 *             .nm-pace (usage and time; .fc is the forecast line), .nm-rail, .nm-ratio, .nm-cells (a segmented
 *             bar: i.on / i.part with --f), .nm-mix > .nm-mrow (.k label, cells, .v value), .nm-meter
 *             (two .nm-mrow: time against use), .nm-legend, .nm-stack-wrap, .nm-remain (the time left in a window as a
 *             bar: style="--r:<share left>%" > .l label + .v time; hidden until a theme draws it, as Edgerun does in
 *             place of the RESETS and IN facts).
 * Stat        .nm-stats (.is-quad) > .nm-stat (.is-wide, .is-block) [role=group, tabindex=0, title,
 *             aria-describedby] > .nm-stat-k + .nm-stat-v (.is-big, .is-text) + .nm-stat-s + .nm-cells +
 *             .nm-why.nm-sr: the one-line explanation, also shown in #tip on hover or focus. A figure
 *             carries style="--n:<characters>" so a theme can size it to its tile (Nostromo does).
 * Tables      .nm-table-wrap > table.nm-table (.nm-fixed, .nm-tokens; th.r / td.r right-aligned, td.v a value,
 *             td.lead a row label, tr.is-today a highlighted row, .nm-trunc truncates). The windows table's row
 *             labels and td.nm-closed (a window not open yet) are words in natural case that Nostromo and Night City set in
 *             capitals; .nm-kv b.nm-data is text that came as it is (the pipeline's last error, a version), .nm-kv span.nm-data a
 *             row's label that is data (the guard's session ids and folders), and .nm-supp li.nm-none the word in place of a
 *             list's names: a theme that sets its neighbours in capitals decides their case too.
 * Controls    .nm-seg > button[.on][aria-pressed] (segmented), .nm-btn (.solid), .nm-toggle > input + .box +
 *             .lbl, .nm-select, .nm-input (.is-time; aria-invalid), .nm-set > .nm-row-set (.is-stack: its control under its words; .t title,
 *             .d description), .nm-actions, .nm-status (.is-err), .nm-path (a command or a path: lang="en" translate="no", never changed case),
 *             .nm-err (inline validation, role=alert), .nm-levels, .nm-chips > .nm-tchip > b + button,
 *             .nm-addlevel, .nm-quiet, .nm-quiet-to, .nm-themes > .nm-theme (+ .nm-swatches), .nm-variants,
 *             .nm-mode-k, .nm-links, .nm-supp (a list of names; in About's fonts card, [data-card="about-fonts"], a name its
 *             row cannot hold wraps onto a second line, never cut: #143), .nm-tier, .nm-authors. A switched-off group
 *             (.nm-set.is-off, Alerts) disables its controls (:disabled); its text is not dimmed.
 * Guard       The usage guard card on the Settings page (section.nm-card[data-card="guard"]) is made of the parts above and
 *             nothing of its own: a toggle, four .nm-input number fields (a blank one is off) and two blocks the page fills in,
 *             #guard-live (.nm-verdict > .nm-chip Off, Armed or Holding, .nm-story, .nm-kv-grid.is-one, .nm-actions) and
 *             #guard-setup (the same parts, with .nm-callout for a note or the result of a click, .nm-error for a refusal, .nm-path
 *             for a file path or a command and .nm-lede for what it costs). A value that has not arrived is data-pending there too.
 * Status line Settings' #set-status (.nm-status, role=status, aria-live=polite) is #main's last part. While it has words
 *             each theme pins it to #main's foot (#set-status:not(:empty): sticky, its bottom padding --pin-b, #main's own, an
 *             opaque band); app.js keeps its height on #main (--pin-h, for the theme's scroll-padding-bottom), scrolls the
 *             control a change came from above it, and clears it STATUS_CLEAR_MS after its last change (#123).
 * States      .nm-empty, .nm-error, .nm-pending, .nm-callout (.is-warn: a boxed note; with data-pending it keeps its room and shows
 *             nothing, so a note that is there before and after its report does not move the card).
 * Sub-tab     On 5H, 7D or the scoped tab (#126) the limit card of that window carries data-chosen (a look marks it and
 *             moves nothing), and the cost, cache and model mix cards count the window: the cost card is section#cost
 *             [data-scope] > .nm-cost.is-scope > .nm-cost-l.nm-cost-room[aria-hidden] (ALL's left column, hidden, in the same
 *             grid cell, so the card keeps ALL's height) + .nm-cost-l (the window's: .nm-hero with .nm-plan holding the share
 *             of the cycle, a .nm-note when the window began before the cycle, .nm-disc, .nm-tiles) + .nm-cost-r
 *             (.is-usage on 5H and the scoped tab: the limit's pace line, the usage service's readings, which a look greys
 *             with the limits when they are old; the chart host is .nm-daily.is-pace at the daily chart's height); the
 *             model mix keeps ALL's number of rows, those it lacks .nm-mrow.nm-room[aria-hidden] (hidden), and with nothing to
 *             show it is .nm-mix.is-held, its .nm-empty line after ALL's rows, all hidden (the structural sheet stands the
 *             line across the rows in one grid: the mix is ALL's height while the line fits, taller only when it must be).
 *             The three cards' notes and the cost card's title carry ALL's words in data-room, which a sheet stands hidden
 *             behind their own (the structural sheet the notes, Dominion's the cost title), so each takes the line ALL's takes.
 * Overview    .nm-cost > .nm-cost-l (.nm-hero, .nm-plan, .nm-tiles > .nm-tile > small + .nm-big) + .nm-cost-r
 *             (.nm-chart-t, .nm-chart > the daily chart host .nm-daily, whose --chart-daily-h and --chart-daily-gutter, in
 *             px, set the chart's height and its right gutter: 132 and 68 by default, a gutter of 0 drops the average's
 *             label). In Starbase a limit card's figure and the cache card's percents hold their sign as .nm-big > small
 *             (#66). The figure in .nm-hero is
 *             .nm-big.h with style="--n:<characters>", its length, so a theme can size it to the column
 *             (Nostromo does, with a container query) and let the .nm-plan text wrap beside it. Outside English a
 *             theme may move .nm-plan under the figure when it does not fit beside it, and the second .nm-tile
 *             under the first (#112).
 * History     .nm-odo-row > .nm-odo-main (.nm-odo > .nm-od-d > .strip > i, the digit shown set by --d;
 *             .nm-od-sep; .nm-odo-facts) + .nm-compare (.nm-cmp-body > .nm-cmp-n .nm-cmp-u .nm-cmp-t; .nm-dots
 *             > button, the comparison picker).
 * Charts      .nm-chart-host[data-chart] holds one SVG from charts.js (mon-* classes, see that file); the
 *             hosts carry .nm-line .nm-hbars .nm-calendar .nm-matrix .nm-daily so a theme can size them.
 * Data hooks  data-seg / data-value (a segmented button), data-action (a button), data-key (a setting),
 *             data-quiet and data-needs-alerts (the alert form), data-fid (focus returns to this id after a
 *             redraw; a choice's own buttons are matched by data-accent, data-theme-id or data-mode, #82),
 *             data-tip (tooltip text), data-external (a link opened in the browser).
 *
 * ── Pending: a page is never empty ───────────────────────────────────────────────────────────────
 * A page opens as its whole card layout in the first frame: every card, title, label, chart frame and bar track. What has
 * not arrived yet (a report, or the first /api/state) is built from placeholder data of the right shape, so no card is
 * missing and nothing moves when the numbers land. A card is filled in place: its element and frame stay, only its
 * contents are replaced, and a card whose markup is unchanged is not touched at all.
 *   Card      section.nm-card[data-card=<key>][data-state=pending | ready | error][data-needs=<report keys>]. pending: the
 *             numbers are not in (aria-busy=true). error: the report failed; the card shows its title and one .nm-error line
 *             in place of its contents, and the other cards are not affected. data-updating is on a card whose numbers are
 *             on screen and are being fetched again, only once that has taken over 600 ms (a quiet cue, never a blank).
 *             data-ingesting is on Efficiency's pipeline card while the monitor reads its transcripts (state.ingest.running):
 *             a backfill changes its numbers at every poll then, so a look that fades a number changed in place leaves the
 *             card's alone (Overseer, #129).
 *   Marks     A figure (.nm-big .nm-stat-v .nm-stat-s .nm-mrow .v .nm-kv b .nm-facts spans .nm-pace spans .nm-story table
 *             cells .nm-odo-facts b .nm-cmp-n .nm-toolbar-n), a bar (.nm-cells .nm-ratio) or a chart (.nm-chart-host .mon-spark
 *             .mon-stack .nm-odo) whose value is not in carries data-pending (and aria-hidden). Its text is placeholder text
 *             that only sizes the slot; the structural stylesheet makes it transparent and the theme draws what stands in its
 *             place (a block, a cursor, noise). When the value is in: data-final=<its final text> on a figure and data-fill=<0
 *             to 100> on a bar; and data-fresh on the ones that are new or changed in the last paint (a figure showing what
 *             it showed before is not fresh, so a refresh of unchanged numbers replays nothing).
 *   Revisits  The last good report of each page and window is kept in memory: a page opened again shows those numbers at
 *             once and refreshes behind them, without a placeholder and without replaying the figures that did not change.
 *   No records  A PC with no Claude Code activity (the monitor has finished reading and found no request: someone who uses Claude on
 *             the web or in the app) has nothing for the cost, efficiency and history reports to count, and none is asked for. The
 *             Overview's cost, efficiency and model cards keep their frame and title and say so in one .nm-empty line (data-state=ready,
 *             no data-needs); Cost & value, Efficiency and History are one wide card that explains it.
 *
 * Motion      Everything that moves checks data-reduce-motion="1" on <html> (the reduce_motion setting) and
 *             prefers-reduced-motion. With either, nothing animates, enter and arrive are never called (cancel still is:
 *             it only finishes what was playing) and the comparison does not rotate. The hooks a theme script
 *             (window.USAGE_MONITOR_THEME_FX[id]) or the motion layer may implement:
 *               enter(main, page)   the page just drawn into #main is due its entrance: a page was opened (a tab, a link,
 *                                   back or forward), the dashboard started, or the theme changed. Not for a refresh of the
 *                                   same page, a variant or colour change, or a card filled in place. It is called once the
 *                                   theme's stylesheet and script are in and the window is shown, never waiting for reports.
 *               cancel(main)        finish what is playing, at the final state. Called before another page or theme replaces
 *                                   the page and when reduce_motion turns on; not when a card is filled in place.
 *               arrive(card, info)  a card's numbers arrived or changed in place. info is { page, card, first, from, to,
 *                                   fresh, entering, reduced }: first is true for the first numbers of a card, fresh counts
 *                                   the figures and bars marked data-fresh, entering is true while an entrance plays.
 *             Classes on #main: fx-run (the theme's entrance is playing; the theme sets and clears it), fx-quiet (the page just
 *             changed under the pointer: hover effects wait until the pointer moves or the wheel turns; the page sets it and
 *             clears it itself). fx-hold, which kept the page hidden until its reports arrived, is retired.
 *             Events, for code that is not a theme script: mon:card-data on the card (bubbles; detail is the info above) and
 *             mon:page-rendered on #main (detail { page, opened, reduced, updated: [card keys], added: [card keys] }).
 */
(function () {
  "use strict";

  var POLL_MS = 2000;
  var FALLBACK_CSS = "/static/themes/nostromo.css";
  var TOKEN = (function () {
    var meta = document.querySelector('meta[name="monitor-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  })();
  // The dashboard's choices as the monitor keeps them (#54). The server puts them in the page, as it does the token. They used
  // to live in the page's own storage, which does not last: the dashboard window runs pywebview in private mode (its default),
  // which keeps nothing once the window closes, and the browser fallback's origin has a new port on every run.
  var SAVED_PREFS = (function () {
    var meta = document.querySelector('meta[name="monitor-prefs"]');
    var text = meta ? meta.getAttribute("content") || "" : "";
    try {
      return text ? JSON.parse(text) : null;
    } catch (e) {
      return null;
    }
  })();
  // The app's language and formats (#87), as the monitor decided them. The server puts them in the page, as it does the
  // token. The page never reads navigator.language: it can disagree with the Language setting and with Windows.
  var LOCALE_META = (function () {
    var meta = document.querySelector('meta[name="monitor-locale"]');
    var text = meta ? meta.getAttribute("content") || "" : "";
    try {
      var parsed = text ? JSON.parse(text) : null;
      return parsed && typeof parsed === "object" && typeof parsed.language === "string" ? parsed : null;
    } catch (e) {
      return null;
    }
  })();
  // Whether the server said which locale it served the page in. A page that cannot tell (no meta, or one it cannot read)
  // never reloads for a locale: it would not know that it already shows the right one.
  var LOCALE_KNOWN = LOCALE_META !== null;
  var LOCALE = LOCALE_META || { setting: "system", language: "en", system: "en", format: "en-US", clock: 12, offered: ["en"] };
  // Its numbers, percents and money (#91): formats.js, loaded before this file. English keeps the page's own shapes.
  var FMT = window.MonitorFormats.make(LOCALE);
  // The same with English's weekday and month names in natural case, as Gates shows them (lookFmt, #101).
  var FMT_N = window.MonitorFormats.make(LOCALE, { names: "natural" });
  var NO_GROUP = { group: false };
  // The money boxes sized for English's figures, the cost tiles and the big cost figure, take the "$" without its space
  // (Chris's decision on #91; tests/budgets.py measures them so).
  var TIGHT = { tight: true };
  var TIGHT_WHOLE = { digits: 0, tight: true };
  var TIGHT_K = { scale: 3, tight: true };
  var TIGHT_M = { scale: 6, tight: true };
  // Ten zeros, the width a typical all-time total has, grouped as the locale groups them.
  var ODOMETER_PLACEHOLDER = FMT.number(1e9).replace(/\d/g, "0");
  // The money a pending note shows until its figure comes, in the locale's shape: the cost toolbar's "$000.00" and the
  // daily chart's "TOP $00.00" in English.
  var COST_NOTE_PLACEHOLDER = FMT.usd("123.45").replace(/\d/g, "0");
  var TOP_PLACEHOLDER = FMT.usd("12.34").replace(/\d/g, "0");
  var DAILY_DAYS = 30;                    // the days the Overview's daily chart shows
  var LOCALE_RELOAD_MARK = "usage-monitor-locale-reload:";
  // A reload that brought the page into the locale it was for is done: its mark goes (reloadForLocale).
  if (LOCALE_KNOWN && window.name === localeMark(LOCALE)) {
    window.name = "";
  }
  // The catalog, from /static/i18n/<lang>.js (loaded before this file): the language's own strings, English behind them.
  var I18N = window.MonitorI18n || { language: "en", strings: {}, fallback: {} };
  // Each language named in itself, as the Language setting lists them (the same names as i18n.NAMES).
  var LANGUAGE_NAMES = { en: "English", fr: "Français", es: "Español", tr: "Türkçe" };
  var CHARTS = window.MonitorCharts;
  // The pages, in the menu's order. Their headings are the catalog's (HEADINGS, #98).
  var PAGES = [
    { key: "overview" }, { key: "limits" }, { key: "cost" }, { key: "efficiency" }, { key: "history" }, { key: "settings" }, { key: "about" }
  ];
  var PAGE_KEYS = PAGES.map(function (p) { return p.key; });
  // Old names of pages, so a saved link or a bookmark (#nerds, from before the page was called Efficiency) still opens it.
  var PAGE_ALIASES = { nerds: "efficiency" };
  // The link's states, by the status code the monitor sends: whether the link is up (the alive mark lit). Their words are
  // the catalog's (#98, linkLine).
  var STATUS = {
    live: { ok: true }, loading: { ok: false }, stale: { ok: false }, offline: { ok: false }, rate_limited: { ok: false },
    no_credentials: { ok: false }, paused: { ok: false }
  };
  // The report windows of Cost & value and Efficiency, by the ids the server knows (analytics.WINDOW_NAMES), and their words
  // (#99): a row of the windows table, a segment of the toolbars, and the phrase a toolbar's note opens with. One literal key a
  // line (the UPDATE_REFUSED pattern), so the catalog check reads them all.
  var WINDOW_ORDER = ["session", "today", "week", "month", "cycle", "all"];
  var WINDOW_LABEL = {
    session: function () { return tLine("window.session.label"); },
    today: function () { return tLine("window.today.label"); },
    week: function () { return tLine("window.week.label"); },
    month: function () { return tLine("window.month.label"); },
    cycle: function () { return tLine("window.cycle.label"); },
    all: function () { return tLine("window.all.label"); }
  };
  var WINDOW_SEG = [
    ["session", function () { return tLine("window.session.segment"); }],
    ["today", function () { return tLine("window.today.segment"); }],
    ["week", function () { return tLine("window.week.segment"); }],
    ["month", function () { return tLine("window.month.segment"); }],
    ["cycle", function () { return tLine("window.cycle.segment"); }],
    ["all", function () { return tLine("window.all.segment"); }]
  ];
  var WINDOW_PHRASE = {
    session: function () { return tLine("window.session.phrase"); },
    today: function () { return tLine("window.today.phrase"); },
    week: function () { return tLine("window.week.phrase"); },
    month: function () { return tLine("window.month.phrase"); },
    cycle: function () { return tLine("window.cycle.phrase"); },
    all: function () { return tLine("window.all.phrase"); }
  };
  // The weekdays and months in the page's capitals (#91): English's MON and JAN, else the language's own short names,
  // cased by its rule (Turkish NİS, EKİ). WEEKDAYS_MON is Monday first; DAYS is Sunday first, as Date.getDay() counts. An
  // attribute and the test hook read them; a chart's shown labels are the look's (lookWeekdays).
  var WEEKDAYS_MON = [0, 1, 2, 3, 4, 5, 6].map(function (i) { return FMT.upper(FMT.weekday(i)); });
  var DAYS = [6, 0, 1, 2, 3, 4, 5].map(function (i) { return WEEKDAYS_MON[i]; });
  var MONTHS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11].map(function (i) { return FMT.upper(FMT.month(i)); });

  /* The weekdays, Monday first, in the look's case (lookUpper of lookFmt's): a chart's labels, read at each draw. */
  function lookWeekdays() {
    return [0, 1, 2, 3, 4, 5, 6].map(function (i) { return lookUpper(lookFmt().weekday(i)); });
  }
  var LINKS = {
    repo: "https://github.com/Godimas101/claude-usage-monitor",
    bug: "https://github.com/Godimas101/claude-usage-monitor/issues/new?template=bug_report.md&labels=bug",
    patreon: "https://patreon.com/Godimas101",
    hooks: "https://github.com/Godimas101/claude-usage-monitor/blob/main/docs/AGENT_HOOK.md",
    readme: "https://github.com/Godimas101/claude-usage-monitor#-using-claude-on-the-web-or-in-the-app"
  };
  // The Fetch usage every list's choices, in ms. Their words are the catalog's (#100: settings.row.poll_interval_ms.minutes).
  var POLL_CHOICES = [60000, 300000, 600000, 900000, 1800000, 3600000];
  // The ranges the Settings fields take, as ui/server.py's SETTING_SPECS take them: the page checks a value against them, and the
  // line under a field names them (#100).
  var PRICE_MAX = 10000;                         // a plan price: above 0, up to this
  var PERCENT_MIN = 1;                           // an alert level and a guard cap: a whole percent from 1 to 100
  var PERCENT_MAX = 100;
  var LEVELS_MAX = 5;                            // the alert levels: one to five
  var STAGGER_MAX = 600;                         // the guard's stagger: 0 to 600 seconds
  // The usage guard card on the Settings page: how often it asks /api/guard while it is on screen and how many sessions each of
  // its lists names. Its words are the catalog's (#100: settings.guard.*).
  var GUARD_POLL_MS = 3000;
  var GUARD_LISTED = 5;
  var GUARD_MODEL = "Fable";                     // the model the scoped cap's line names as an example: a name, as written
  // The sign-in help (#28): what the status banner says when there is no sign-in or it has expired, and the commands it shows.
  // The commands are text for the user to run in PowerShell; the page never fetches or links them. Anthropic's installer leaves
  // the PATH alone, so "claude" on its own is not found after it: START_COMMAND runs Claude Code from the folder the installer
  // puts it in, whatever the PATH holds (#42). Its words are the catalog's (#100: signin.*), in natural case: Nostromo and Night
  // City set the heading in capitals.
  var INSTALL_COMMAND = "irm https://claude.ai/install.ps1 | iex";
  var START_COMMAND = '& "$env:USERPROFILE\\.local\\bin\\claude.exe"';
  var COMMANDS = { install: INSTALL_COMMAND, start: START_COMMAND };
  var CLAUDE_COMMAND = "claude";                 // the commands the expired help names in its sentences: placeholders (#87)
  var LOGIN_COMMAND = "/login";
  // How long "Check again" waits for the monitor to publish the cycle it asked for, and how long the copy button's answer stays
  // ("Copied", or "Press Ctrl+C" with the command selected, which needs a moment longer to read and act on).
  var CHECK_WAIT_MS = 15000;
  var COPY_MS = 3000;
  var COPY_SELECT_MS = 8000;
  var CLAUDE_CODE = "Claude Code";               // a name, as written: never translated (tName)
  var HAIKU = "Haiku";                           // the model Cost & value counts apart: a name, as written
  var COMPACT_COMMAND = "/compact";              // Claude Code's command: a placeholder of the catalog, inserted as it is (#87)
  // The skeletons' basis field (never shown): the words of the cost figures' basis are the catalog's (#99, and About's #100).
  var BASIS = "API-equivalent at list prices";
  // Points of the clock within which a limit counts as on pace. The same number as windows.PACE_BAND_POINTS on the
  // Python side (the widgets and the pacing report use it), which tests/test_webui.py checks.
  var PACE_BAND = 10;
  // The Overview's sub-tabs (#126), by the window each counts: ALL (the page as it always was), the session's, the week's and
  // the scoped limit's. The page and the settings name them so, never by a tab's word or the scoped model's name.
  var OVERVIEW_SCOPES = ["all", "session", "weekly", "scoped"];
  // The most rows a sub-tab's model mix shows: ALL's (costNumbers takes the cycle's top four), so a tab never grows the card.
  var MIX_ROWS = 4;
  // The choices the dashboard keeps, with the values each may take. ui/server.py's DASHBOARD_PREF_CHOICES holds the same, and
  // tests/test_webui.py checks that they agree.
  var PREF_CHOICES = {
    costWindow: WINDOW_ORDER, efficiencyWindow: WINDOW_ORDER, folderMode: ["folder", "launch"],
    calMetric: ["cost", "tokens"], matrixMetric: ["cost", "requests"], overviewScope: OVERVIEW_SCOPES
  };
  // What the page needs to work whatever the theme: the odometer's strips, segmented bars, chart hosts.
  var BASE_CSS = [
    ".nm-sr{position:absolute;width:1px;height:1px;margin:-1px;padding:0;border:0;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}",
    ".nm-chart-host{width:100%;min-width:0}",
    ".nm-remain{display:none}",
    ".nm-cells,.nm-ratio{display:flex;gap:2px;height:10px;flex:none}",
    ".nm-cells i,.nm-ratio i{display:block;flex:1 1 0;background:var(--track)}",
    ".nm-cells i.on,.nm-ratio i.on{background:var(--accent)}",
    ".nm-cells i.part,.nm-ratio i.part{background:linear-gradient(90deg,var(--accent) var(--f,0%),var(--track) var(--f,0%))}",
    ".nm-odo{display:flex;align-items:center;flex-wrap:nowrap}",
    ".nm-od-d{position:relative;display:block;flex:none;width:.6em;height:1.1em;overflow:hidden}",
    ".nm-od-d .strip{display:flex;flex-direction:column;transform:translateY(calc(var(--d,0) * -1.1em))}",
    ".nm-od-d .strip i{display:block;flex:none;height:1.1em;line-height:1.1em;text-align:center;font-style:normal}",
    // A value that is not known yet keeps its room and shows nothing: the placeholder text under it is only there to size it.
    // A theme draws what stands in its place (a block, a cursor, noise) with a more specific !important rule of its own.
    "[data-pending],[data-pending] *{color:transparent!important;text-shadow:none!important}",
    "[data-pending] .mon-t{fill:transparent!important}",
    "[data-pending] .on,[data-pending] .part{box-shadow:none!important}",
    // A boxed note (the Fast mode card's) that is there before its report and after it: before, it keeps its room and its text
    // is transparent like any placeholder's, and its box is not drawn either.
    ".nm-callout[data-pending]{border-color:transparent!important;background:transparent!important;box-shadow:none!important}",
    // A placeholder may carry a typical number (it sizes the slot like the real one), so a pending bar never shows a fill.
    "[data-pending] i.on,[data-pending] i.part,[data-pending] i.part::after{background:var(--track)!important}",
    // #126: in a sub-tab's window the Overview's cost card keeps ALL's left column, hidden, in the cell its own column takes,
    // so the column is as tall as ALL's whatever the look and the language (scopeCostCard); and the model mix keeps ALL's
    // number of rows, the rows it lacks hidden (modelMixCard's room).
    ".nm-cost.is-scope>.nm-cost-l{grid-row:1;grid-column:1}",
    ".nm-cost-room,.nm-cost-room *,.nm-mrow.nm-room,.nm-mrow.nm-room *{visibility:hidden!important;pointer-events:none}",
    // A window's model mix with nothing to show says why across ALL's rows, all hidden, so the card keeps ALL's box (#126's
    // review). The rows and the line share one grid: row n of the room in grid row n, the line across all of them from the
    // top (it follows the rows, so the line that is child n + 1 spans n rows; ALL shows at most MIX_ROWS, 4). The mix is
    // then as tall as ALL's rows while the line fits beside them and grows only as much as a longer line needs, where a
    // line laid over the rows ran out of a card whose ALL showed one row (#126's recheck).
    ".nm-mix.is-held{display:grid;grid-template-columns:minmax(0,1fr)}",
    ".nm-mix.is-held>*{grid-column:1}",
    ".nm-mix.is-held>.nm-empty{margin:0;align-self:start}",
    ".nm-mix.is-held>.nm-mrow:nth-child(1){grid-row:1}.nm-mix.is-held>.nm-mrow:nth-child(2){grid-row:2}" +
      ".nm-mix.is-held>.nm-mrow:nth-child(3){grid-row:3}.nm-mix.is-held>.nm-mrow:nth-child(4){grid-row:4}",
    ".nm-mix.is-held>.nm-empty:nth-child(2){grid-row:1/span 1}.nm-mix.is-held>.nm-empty:nth-child(3){grid-row:1/span 2}" +
      ".nm-mix.is-held>.nm-empty:nth-child(4){grid-row:1/span 3}.nm-mix.is-held>.nm-empty:nth-child(5){grid-row:1/span 4}",
    // A re-counted card's note on a sub-tab keeps ALL's room (Chris's answer 4 of 2026-12-24: each card's note keeps the same
    // line on every tab): ALL's words (data-room) are a hidden line of no height under its own, so the note is at least as wide
    // as ALL's and goes beside or under its title as ALL's does, its own words at its end, where they stood. A longer note of a
    // tab's own still moves it (5H's English words are short). Dominion's cost card, whose title and note wrap, keeps their
    // lines too (its look's sheet)
    ".nm-meta-t[data-room]{text-align:right}",
    ".nm-meta-t[data-room]::after{content:attr(data-room);display:block;height:0;overflow:hidden;visibility:hidden}",
    // ... and under Windows' contrast themes the chosen sub-tab is a plate in the system's Highlight in every look (a look's own
    // mark, a fill or an edge, may not show there; the plan's critic, M5), and the chosen limit card is edged in it (a look's
    // fill, glow or rail is forced away there; #126's review)
    "@media (forced-colors:active){.nm-subtabs [role=tab][aria-selected=true],.nm-subtabs [role=tab][aria-selected=true]::before," +
      ".nm-subtabs [role=tab][aria-selected=true]::after{" +
      "forced-color-adjust:none;background:Highlight!important;color:HighlightText!important;border-color:Highlight!important}" +
      ".nm-grid>.nm-card[data-chosen]{outline:2px solid Highlight!important;outline-offset:-2px}}"
  ].join("\n");
  // How long a report is shown before it is fetched again, and how soon a failed one is retried.
  var STAT_TTL = { pacing: 20000, cost: 30000, efficiency: 60000, history: 120000, sessions: 60000 };
  var STAT_RETRY_MS = 5000;
  // A report that is being refreshed behind numbers already on screen shows the "updating" cue only if it takes this long.
  var UPDATING_DELAY_MS = 600;
  var COMPARE_MS = 8000;

  // One line each: what a figure means. Shown on hover or focus, and read by aria-describedby. By the figure's id (statTile's
  // key), one literal key a line (#99).
  var WHY = {
    "cache-hit": function () { return tLine("efficiency.why.cache_hit"); },
    "cache-saved": function () { return tLine("efficiency.why.cache_saved"); },
    "cache-fresh": function () { return tLine("efficiency.why.cache_fresh"); },
    "cache-read": function () { return tLine("efficiency.why.cache_read"); },
    "cache-write-5m": function () { return tLine("efficiency.why.cache_write_5m"); },
    "cache-write-1h": function () { return tLine("efficiency.why.cache_write_1h"); },
    "thinking-share": function () { return tLine("efficiency.why.thinking_share"); },
    "thinking-tokens": function () { return tLine("efficiency.why.thinking_tokens"); },
    "output-tokens": function () { return tLine("efficiency.why.output_tokens"); },
    "ctx-avg": function () { return tLine("efficiency.why.ctx_avg"); },
    "ctx-p50": function () { return tLine("efficiency.why.ctx_p50"); },
    "ctx-p95": function () { return tLine("efficiency.why.ctx_p95"); },
    "ctx-max": function () { return tLine("efficiency.why.ctx_max", { product: CLAUDE_CODE }); },
    "compactions": function () { return tLine("efficiency.why.compactions", { product: CLAUDE_CODE, command: COMPACT_COMMAND }); },
    "compactions-day": function () { return tLine("efficiency.why.compactions_day", { product: CLAUDE_CODE }); },
    "compact-pre": function () { return tLine("efficiency.why.compact_pre", { product: CLAUDE_CODE }); },
    "active-days": function () { return tLine("efficiency.why.active_days"); },
    "tool-total": function () { return tLine("efficiency.why.tool_total"); },
    "tool-errors": function () { return tLine("efficiency.why.tool_errors"); },
    "tool-rate": function () { return tLine("efficiency.why.tool_rate"); },
    "lines-added": function () { return tLine("efficiency.why.lines_added"); },
    "lines-removed": function () { return tLine("efficiency.why.lines_removed"); },
    "files-created": function () { return tLine("efficiency.why.files_created"); },
    "commits": function () { return tLine("efficiency.why.commits"); },
    "pushes": function () { return tLine("efficiency.why.pushes"); },
    "prs": function () { return tLine("efficiency.why.prs"); },
    "cost-pr": function () { return tLine("efficiency.why.cost_pr"); },
    "cost-100": function () { return tLine("efficiency.why.cost_100"); },
    "api-errors": function () { return tLine("efficiency.why.api_errors"); },
    "web-searches": function () { return tLine("efficiency.why.web_searches"); },
    "web-fetches": function () { return tLine("efficiency.why.web_fetches"); },
    "streak-current": function () { return tLine("history.why.streak_current"); },
    "streak-longest": function () { return tLine("history.why.streak_longest"); },
    "busiest-day": function () { return tLine("history.why.busiest_day"); },
    "first-use": function () { return tLine("history.why.first_use"); },
    "history-active": function () { return tLine("history.why.history_active"); },
    "haiku-share": function () { return tLine("cost.why.haiku_share", { model: HAIKU, product: CLAUDE_CODE }); },
    "haiku-main": function () { return tLine("cost.why.haiku_main", { model: HAIKU }); },
    "haiku-sub": function () { return tLine("cost.why.haiku_sub", { model: HAIKU }); },
    "thread-main": function () { return tLine("cost.why.thread_main"); },
    "thread-sub": function () { return tLine("cost.why.thread_sub"); },
    "fast-mode": function () { return tLine("cost.why.fast_mode"); },
    "tool-mix": function () { return tLine("efficiency.why.tool_mix"); },
    "effort-mix": function () { return tLine("efficiency.why.effort_mix"); }
  };

  var S = {
    data: null,
    etag: null,
    linkOk: null,
    lastUpdatedAt: null,
    samples: [],
    settings: {},
    themes: null,
    themesRequested: false,
    themeKey: "",
    appliedVars: [],
    lastTheme: null,
    loadedScripts: {},
    page: null,
    formKey: null,
    minuteKey: "",
    status: { html: "", lang: "", error: false },
    update: { text: "" },
    supporters: null,
    supportersRequested: false,
    inFlight: false,
    stats: {},               // "<name>?<params>" -> a statistics report and how it is going
    charts: {},              // chart host id -> how to build it, for the page on screen
    nextCharts: null,
    sig: "",                 // the markup of a form page on screen, to skip a redraw that would change nothing
    building: false,         // true while a page's markup is built: placeholders stand in where nothing has arrived
    enterPending: true,      // an entrance is due: the first page, a page change or a theme change (see playEnterIfDue)
    entered: false,          // the page has decided its first entrance (played, parked, or none under reduced motion): a later
                             // one is a page or theme switch, never the one that opens the dashboard (#127)
    ovRise: { due: false, timer: 0 },     // Overseer's rise (overseerRise): one waits for the opening's hand-over; its timer
    ovTurns: [],             // the turns renderOverseerHead last worked out, a gauge each, for a turn the rise held back
    repaint: false,          // the next paint replaces every card (a theme change)
    skipped: "",             // the version the user skipped in this window, so its banner goes at once
    chartCard: "",           // the card whose markup is being built, and how many charts it has drawn so far
    chartN: 0,
    exportStatus: { html: "", lang: "", error: false },     // the export card's line: its markup, the language of its words
    guard: null,             // the last /api/guard answer: { guard, told, waiting, setup }
    guardAt: 0,              // when it was asked for (ms), so the Settings page asks again after GUARD_POLL_MS
    guardFlight: false,
    guardLost: false,        // the last ask got no answer
    resumeBusy: false,       // "Resume now" is being sent
    setup: { busy: "", result: null, failure: null },   // "install" or "remove" while a click runs; the result of the last click, or
                                                         // the line that says it could not run
    progress: updateProgressState(),     // what the page knows of a running update (#58; see "The update's progress")
    check: { busy: false, sent: false, from: "", at: 0, still: false, failed: false },   // "Check again" on the sign-in help (see checkAgain)
    copy: "",                // the copy button's answer for a moment: "copied" or "select"
    copyOf: "",              // and which button gives it: "install" or "start"
    copyTimer: 0,
    noActivity: false,       // the monitor has finished reading and found no Claude Code activity on this PC (see limitsOnly)
    odoShown: null,
    cmpTimer: 0,
    tipApi: null,
    ui: { costWindow: "cycle", folderMode: "folder", efficiencyWindow: "cycle", calMetric: "cost", matrixMetric: "cost", cmp: 0,
      overviewScope: "all" }
  };

  // ── Helpers ─────────────────────────────────────────────────────────────────────

  function $(selector, root) {
    return (root || document).querySelector(selector);
  }

  // ── Text (#87) ───────────────────────────────────────────────────────────────────
  // Catalog strings are plain text with {named} placeholders. t() gives text for textContent; tHtml() gives escaped
  // HTML, inserting a value as is only when it is markup() this file built (tCode, tPath, tName, a link). Nothing from
  // outside can pass for markup: it is known by a prototype only this file holds.

  /* A catalog entry and the language it came from: the page's own, or English when its catalog lacks the key. */
  function lookupText(key) {
    var own = I18N.strings || {};
    if (I18N.language !== "en" && Object.prototype.hasOwnProperty.call(own, key)) {
      return { value: own[key], lang: I18N.language };
    }
    var english = I18N.fallback || {};
    return Object.prototype.hasOwnProperty.call(english, key) ? { value: english[key], lang: "en" } : null;
  }

  /* A value as it goes into a line's text where its placeholder ends at `at`: a value that ends in a full stop where the line's
   * own full stop follows it loses its own, so a sentence never ends in two in any language (#126's recheck: French's short
   * months end in one, and "Comptée depuis le {date}." read "1 déc.."). Every catalog fill in this file (fillText, so t(),
   * tLine(), tPlural() and tUpper(); tHtml(), tHtmlPlural(), tHtmlLine() and trialWord() through escStop) puts its values
   * in through this. */
  function oneStop(value, text, at) {
    return text.charAt(at) === "." && value.charAt(value.length - 1) === "." ? value.slice(0, -1) : value;
  }

  function fillText(text, values) {
    return String(text).replace(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g, function (whole, name, at, all) {
      return values && Object.prototype.hasOwnProperty.call(values, name) ? oneStop(String(values[name]), all, at + whole.length) : whole;
    });
  }

  var MARKUP = {};

  /* HTML this file built, for a tHtml() placeholder. */
  function markup(html) {
    var built = Object.create(MARKUP);
    built.html = String(html);
    return built;
  }

  function isMarkup(value) {
    return value !== null && typeof value === "object" && Object.getPrototypeOf(value) === MARKUP;
  }

  /* A command, for a block of its own: never translated, and never cased or broken by a language's rules. */
  function tCode(text) {
    return markup('<code class="nm-path" lang="en" translate="no">' + esc(text) + "</code>");
  }

  /* A command or a path inside a sentence, as tCode. */
  function tPath(text) {
    return markup('<span class="nm-path" lang="en" translate="no">' + esc(text) + "</span>");
  }

  /* A name as given (a model, a plan, a folder, a session, a tool, Claude Code): never translated. In the theme's capitals
   * it is cased with the words around it, by the page's language (Chris's decision on #91: Turkish HAİKU), so it carries
   * no lang of its own. */
  function tName(text) {
    return markup('<span translate="no">' + esc(text) + "</span>");
  }

  /* A name inside one of #98's sentences (Claude Code in the no-activity line): plain text on an English page, as English
   * always drew it (a span of its own would split the text run and move its glyphs a sub-pixel), tName's span on another
   * language's. The update banner keeps tName's span in English too, as #97 wrote it. */
  function nameInLine(text) {
    return I18N.language === "en" ? markup(esc(text)) : tName(text);
  }

  /* The cost card's plan name in its line, in the look's case (costCard): as nameInLine. */
  function planNameInLine(text) {
    return nameInLine(text);
  }

  /* The CLDR plural category of count in language: i18n.plural_category's rules, so the page and the app agree whatever
   * the WebView's own ICU says. en and tr have one and other; fr and es have one, many and other; French counts 0, 1
   * and 1.5 as one. A count that is not a finite number is other. */
  function pluralCategory(language, count) {
    if (typeof count !== "number" || !isFinite(count)) {
      return "other";
    }
    var n = Math.abs(count);
    var whole = Math.floor(n);
    var many = n === whole && whole !== 0 && whole % 1000000 === 0;
    if (language === "fr") {
      return whole === 0 || whole === 1 ? "one" : many ? "many" : "other";
    }
    if (language === "es") {
      return n === 1 ? "one" : many ? "many" : "other";
    }
    return n === 1 ? "one" : "other";
  }

  /* The text for key with its placeholders filled; the key itself when no catalog has it (a bug, and easy to see). */
  function t(key, values) {
    var found = lookupText(key);
    return found && typeof found.value === "string" ? fillText(found.value, values) : key;
  }

  /* The language t(key) comes from. An element showing English on another language's page gets lang="en". */
  function tLang(key) {
    var found = lookupText(key);
    return found ? found.lang : "en";
  }

  /* Escaped HTML for key. English text on another language's page is wrapped in lang="en", so it is cased by English
   * rules (a Turkish page would otherwise turn SESSION into SESSİON). */
  function tHtml(key, values) {
    var found = lookupText(key);
    var text = found && typeof found.value === "string" ? found.value : key;
    var out = esc(text).replace(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g, function (whole, name, at, all) {
      if (!values || !Object.prototype.hasOwnProperty.call(values, name)) {
        return whole;
      }
      var value = values[name];
      return isMarkup(value) ? value.html : escStop(value, all, at + whole.length);
    });
    return found && found.lang !== I18N.language ? '<span lang="en">' + out + "</span>" : out;
  }

  /* The plural entry for count, chosen by the CLDR rules of the language the entry came from; {count} is filled too. */
  function tPlural(key, count, values) {
    var found = lookupText(key);
    if (!found || !found.value || typeof found.value !== "object") {
      return key;
    }
    var category = pluralCategory(found.lang, count);
    var all = { count: count };
    Object.keys(values || {}).forEach(function (name) {
      all[name] = values[name];
    });
    return fillText(found.value[category] || found.value.other || "", all);
  }

  /* tPlural's form for count, as tHtml makes HTML of it: escaped, a value inserted as is only when it is markup() (the count in
   * bold: values.count), and wrapped in lang="en" when it is English on another language's page. {count} is count unless
   * values gives it. */
  function tHtmlPlural(key, count, values) {
    var found = lookupText(key);
    if (!found || !found.value || typeof found.value !== "object") {
      return esc(key);
    }
    var all = { count: count };
    Object.keys(values || {}).forEach(function (name) {
      all[name] = values[name];
    });
    var text = found.value[pluralCategory(found.lang, count)] || found.value.other || "";
    var out = esc(text).replace(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g, function (whole, name, at, line) {
      if (!Object.prototype.hasOwnProperty.call(all, name)) {
        return whole;
      }
      return isMarkup(all[name]) ? all[name].html : escStop(all[name], line, at + whole.length);
    });
    return found.lang !== I18N.language ? '<span lang="en">' + out + "</span>" : out;
  }

  /* The whole number a plural form is chosen by, for a figure shown with fmtInt (which rounds it): English's old plural()
   * rule, "1 request" only where the figure reads 1. None (other) for a figure that is not there ("--"). */
  function countOf(value) {
    var n = num(value);
    return n === null ? null : Math.round(n);
  }

  /* The text for key in its language's capitals, its placeholders filled after, so a value keeps its own case ("1,2 k$"): for
   * a chart's SVG label, which a theme cannot set in capitals with text-transform everywhere (#98). As written in Gates
   * (lookUpper). The key itself when no catalog has it. */
  function tUpper(key, values) {
    var found = lookupText(key);
    if (!found || typeof found.value !== "string") {
      return key;
    }
    var cased = found.value.split(/(\{[A-Za-z_][A-Za-z0-9_]*\})/).map(function (part, i) {
      return i % 2 ? part : lookUpper(part, found.lang);
    }).join("");
    return fillText(cased, values);
  }

  /* Escaped HTML for key as tHtml makes it, and the language it came from: { html, lang }, for an element that holds the
   * line as its own text. English on another language's page is marked on that element (lineLangAttr), never by a span
   * inside it: a theme's entrance types and decodes an element's own text (#98's critic 2). */
  function tHtmlLine(key, values) {
    var found = lookupText(key);
    var text = found && typeof found.value === "string" ? found.value : key;
    var html = esc(text).replace(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g, function (whole, name, at, all) {
      if (!values || !Object.prototype.hasOwnProperty.call(values, name)) {
        return whole;
      }
      var value = values[name];
      return isMarkup(value) ? value.html : escStop(value, all, at + whole.length);
    });
    return { html: html, lang: found ? found.lang : "en" };
  }

  /* esc() of a value filled into escaped text whose placeholder ends at `at`, its full stop once (oneStop). */
  function escStop(value, text, at) {
    return esc(oneStop(String(value === null || value === undefined ? "" : value), text, at));
  }

  function esc(value) {
    return String(value === null || value === undefined ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function num(value) {
    if (value === null || value === undefined || value === "") {
      return null;
    }
    var n = Number(value);
    return isFinite(n) ? n : null;
  }

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function pad2(n) {
    return (n < 10 ? "0" : "") + n;
  }

  function plural(n, word) {
    return fmtInt(n) + " " + word + (Math.round(n) === 1 ? "" : "s");
  }

  function fmtPct(value, digits) {
    var n = num(value);
    if (n === null) {
      return "--";
    }
    return FMT.percent(digits ? n.toFixed(digits) : String(Math.round(n)));
  }

  /* A ratio 0..1 as a percentage; "--" when there is none. */
  function fmtRate(value, digits) {
    var n = num(value);
    return n === null ? "--" : fmtPct(n * 100, digits === undefined ? 1 : digits);
  }

  function fmtUsd(value) {
    var n = num(value);
    if (n === null) {
      return "--";
    }
    var a = Math.abs(n);
    if (a >= 1000) {
      return FMT.usd(n < 0 ? -Math.round(a) : Math.round(a), { digits: 0 });
    }
    // English keeps its own text: an amount that rounds up to 1000.00 has no group ("$1000.00").
    return FMT.english ? (n < 0 ? "-$" : "$") + a.toFixed(2) : FMT.usd((n < 0 ? "-" : "") + a.toFixed(2));
  }

  function fmtUsdExact(value) {
    var n = num(value);
    return n === null ? "--" : FMT.usd(n, { digits: 2 });
  }

  /* Real money (usage credits) in the currency the account is billed in, which the usage API reports. The figures
   * of API-equivalent cost stay dollars (fmtUsd). An account that reports no currency is read as USD, and a code
   * the browser does not know is shown as the number and the code (formats.js's money). */
  function fmtMoney(value, currency) {
    var n = num(value);
    if (n === null) {
      return "--";
    }
    return FMT.money(n, String(currency || "USD").trim().toUpperCase());
  }

  function fmtPlanPrice(value) {
    var n = num(value);
    if (n === null) {
      return "--";
    }
    if (n % 1 !== 0) {
      return fmtUsd(n);
    }
    return FMT.english ? "$" + FMT.number(Math.round(n)) : FMT.usd(Math.round(n), { digits: 0 });
  }

  function fmtUsdShort(value) {
    var n = num(value);
    if (n === null) {
      return "--";
    }
    return Math.abs(n) >= 1000 ? FMT.usd((n / 1000).toFixed(1), { scale: 3 }) : fmtUsd(n);
  }

  /* A cost for a tile: at most six characters, so three tiles fit a narrow card. The "$" goes without its space
   * (TIGHT); English keeps its own text. */
  function fmtUsdTile(value) {
    var n = num(value);
    if (n === null) {
      return "--";
    }
    var a = Math.abs(n);
    if (a >= 1e6) {
      return FMT.usd((n / 1e6).toFixed(1), TIGHT_M);
    }
    if (a >= 1000) {
      return FMT.usd((n / 1000).toFixed(1), TIGHT_K);
    }
    if (a >= 100) {
      return FMT.english ? "$" + Math.round(n) : FMT.usd(String(Math.round(n)), TIGHT);
    }
    return FMT.usd((n < 0 ? "-" : "") + a.toFixed(2), TIGHT);
  }

  /* The big cost figure: cents under $100, whole dollars to $10,000, then K. Six characters at most, tight as a tile. */
  function fmtUsdHero(value) {
    var n = num(value);
    if (n === null) {
      return "--";
    }
    var a = Math.abs(n);
    if (a >= 1e6) {
      return FMT.usd((n / 1e6).toFixed(1), TIGHT_M);
    }
    if (a >= 10000) {
      return FMT.usd((n / 1000).toFixed(1), TIGHT_K);
    }
    return a >= 100 ? FMT.usd(n < 0 ? -Math.round(a) : Math.round(a), TIGHT_WHOLE) : FMT.usd((n < 0 ? "-" : "") + a.toFixed(2), TIGHT);
  }

  function fmtMult(value) {
    var n = num(value);
    if (n === null) {
      return "--";
    }
    return FMT.number(n >= 100 ? String(Math.round(n)) : n.toFixed(1), NO_GROUP) + "×";
  }

  function fmtCount(value) {
    var n = num(value);
    if (n === null) {
      return "--";
    }
    var a = Math.abs(n);
    if (a >= 1e9) {
      return FMT.compact((n / 1e9).toFixed(2), 9, n);
    }
    if (a >= 1e6) {
      return FMT.compact((n / 1e6).toFixed(1), 6, n);
    }
    if (a >= 1e3) {
      return FMT.compact((n / 1e3).toFixed(1), 3, n);
    }
    return FMT.number(String(Math.round(n)), NO_GROUP);
  }

  function fmtInt(value) {
    var n = num(value);
    return n === null ? "--" : FMT.number(Math.round(n));
  }

  /* The time left in a window: "3 H 27 M" on its own (a badge, which a theme may show as it is), or inside a sentence
   * (inSentence) "3 h 27 m", which a theme sets in capitals with the words around it (#98: "In {time}"). Under a minute it is
   * format.now: "NOW" and "now". Gates' badge is the sentence's units, "Now" with its first letter raised (#101); attr: an
   * attribute's, today's capitals in every look. */
  function fmtRemain(ms, inSentence, attr) {
    if (ms === null || !isFinite(ms)) {
      return "--";
    }
    var gates = gatesLook() && !attr && !inSentence;
    var minutes = Math.floor(ms / 60000);
    if (minutes <= 0) {
      var now = tLine("format.now");
      return inSentence ? now.text : gates ? FMT.upper(now.text.charAt(0), now.lang) + now.text.slice(1) : FMT.upper(now.text, now.lang);
    }
    var days = Math.floor(minutes / 1440);
    var hours = Math.floor((minutes % 1440) / 60);
    var mins = minutes % 60;
    if (!FMT.english) {
      // CLDR's narrow units in capitals (#91: "2J 3H" in French), with the widgets' parts: no zero tail (countdown_units).
      var parts = days >= 1 ? [[days, "d"], [hours, "h"]] : hours >= 1 ? [[hours, "h"], [mins, "m"]] : [[mins, "m"]];
      var words = FMT.duration(parts[1] && parts[1][0] === 0 ? parts.slice(0, 1) : parts);
      return inSentence || gates ? words : FMT.upper(words);
    }
    var unit = inSentence || gates ? AGE_UNIT_IN_SENTENCE : AGE_UNIT;
    if (days >= 1) {
      return days + " " + unit.D + " " + hours + " " + unit.H;
    }
    if (hours >= 1) {
      return hours + " " + unit.H + " " + mins + " " + unit.M;
    }
    return mins + " " + unit.M;
  }

  /* An age as a number and a unit code (S, M, H or D), or null when there is none. ageWords writes it. */
  function fmtAge(ms) {
    if (ms === null || !isFinite(ms)) {
      return null;
    }
    var s = Math.max(0, Math.floor(ms / 1000));
    if (s < 60) {
      return { n: s, unit: "S" };
    }
    var m = Math.floor(s / 60);
    if (m < 60) {
      return { n: m, unit: "M" };
    }
    var h = Math.floor(m / 60);
    if (h < 48) {
      return { n: h, unit: "H" };
    }
    return { n: Math.floor(h / 24), unit: "D" };
  }

  /* The units of an age as the badges write them ("3 M") and inside a sentence ("from 3 m ago"). */
  var AGE_UNIT = { S: "S", M: "M", H: "H", D: "D" };
  var AGE_UNIT_IN_SENTENCE = { S: "s", M: "m", H: "h", D: "d" };

  /* A table entry for a code from the data; a code the table does not name takes the fallback code's entry. Only the table's
   * own keys count, never an object's inherited ones. */
  function entryOf(table, code, fallback) {
    return Object.prototype.hasOwnProperty.call(table, code) ? table[code] : table[fallback];
  }

  /* The tone of a status code (data-tone): ok, warn, alert, acc, or neutral for any code the table does not name. */
  function toneOf(table, code) {
    return Object.prototype.hasOwnProperty.call(table, code) ? table[code] : "neutral";
  }

  // An age's unit as formats.duration takes it (formats.py's age_unit codes).
  var AGE_CODE = { S: "s", M: "m", H: "h", D: "d" };

  /* An age (fmtAge) written with the given unit words: "3 M", or "--" when there is no age. Other languages write CLDR's
   * narrow unit (#91), in capitals on a badge (AGE_UNIT) and as is inside a sentence: "3MIN" and "3min" in French. */
  function ageWords(age, units) {
    if (age === null) {
      return "--";
    }
    if (!FMT.english) {
      var words = FMT.duration([[age.n, entryOf(AGE_CODE, age.unit, "S")]]);
      return units === AGE_UNIT ? FMT.upper(words) : words;
    }
    return age.n + " " + units[age.unit];
  }

  function parseTime(iso) {
    if (!iso) {
      return null;
    }
    var t = Date.parse(iso);
    return isFinite(t) ? t : null;
  }

  /* Dates and times (#91) are the formats' (English as the page always wrote them, else the locale's on the monitor's
   * clock), in the look's case: the page's capitals, or in Gates as the formats write them (lookFmt, lookUpper: #101).
   * attr: for an attribute, the page's capitals in every look. */
  function clockText(ms, attr) {
    if (ms === null) {
      return "--";
    }
    var d = new Date(ms);
    var now = new Date();
    var sameDay = d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth() && d.getDate() === now.getDate();
    var f = attr ? FMT : lookFmt();
    return attr ? FMT.upper(sameDay ? f.clock(d) : f.dayClock(d)) : lookUpper(sameDay ? f.clock(d) : f.dayClock(d));
  }

  function stampText(ms, attr) {
    if (ms === null) {
      return "--";
    }
    return attr ? FMT.upper(FMT.stamp(new Date(ms))) : lookUpper(lookFmt().stamp(new Date(ms)));
  }

  /* "YYYY-MM-DD" as a local date (new Date("YYYY-MM-DD") would read it as UTC and shift the day). */
  function parseYmd(text) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(text || ""));
    return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null;
  }

  function ymdOf(d) {
    return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate());
  }

  function dayText(ymd, withYear, attr) {
    var d = parseYmd(ymd);
    if (!d) {
      return "--";
    }
    return attr ? FMT.upper(FMT.dayDate(d, withYear)) : lookUpper(lookFmt().dayDate(d, withYear));
  }

  function dateText(ms, attr) {
    if (ms === null) {
      return "--";
    }
    return attr ? FMT.upper(FMT.date(new Date(ms))) : lookUpper(lookFmt().date(new Date(ms)));
  }

  function hourText(ms, attr) {
    return attr ? FMT.upper(FMT.hour(new Date(ms))) : lookUpper(lookFmt().hour(new Date(ms)));
  }

  /* The clock alone, whatever the day (clockText gives another day's its weekday too): for a line that names the day itself. */
  function timeText(ms, attr) {
    return attr ? FMT.upper(FMT.clock(new Date(ms))) : lookUpper(lookFmt().clock(new Date(ms)));
  }

  function accentOf(variantId) {
    return String(variantId || "").replace(/-(dark|light)$/, "");
  }

  function hex6(value) {
    var m = /^#([0-9a-fA-F]{6})/.exec(String(value || ""));
    return m ? "#" + m[1] : null;
  }

  function errorText(res) {
    return res && res.data && res.data.error ? res.data.error : "HTTP " + (res ? res.status : "?");
  }

  /* The reason in a line that says the monitor refused something (#100: a change, Refresh now, Resume now, the guard's setup,
   * the supporters list): the monitor's own words as they came (Python's English), or settings.status.reason_http
   * when it gave none. Markup, for a placeholder: on another language's page the monitor's English is in a span marked lang="en".
   * #102: on another language's page a code the page knows is worded first (serverReason); English reads as it always did. */
  function failReason(res) {
    var said = res && res.data && res.data.error ? String(res.data.error) : "";
    return serverReason(res && res.data) ||
      (said ? englishData(said) : markup(tHtml("settings.status.reason_http", { status: res ? String(res.status) : "?" })));
  }

  /* Text that came as it is, in English (the monitor's reason, a setup result's sentences, a status detail), inside a sentence:
   * escaped, and on another language's page in a span marked lang="en". */
  function englishData(text) {
    return markup(I18N.language === "en" ? esc(text) : '<span lang="en">' + esc(text) + "</span>");
  }

  /* A line inside another line's markup: on an English page its text as it is; elsewhere a name in tName's span
   * (translate="no") and English in a span marked lang="en". */
  function inLine(line) {
    if (I18N.language === "en") {
      return markup(esc(line.text));
    }
    if (line.name) {
      return tName(line.text);
    }
    return markup(line.lang && line.lang !== I18N.language ? '<span lang="' + esc(line.lang) + '">' + esc(line.text) + "</span>" : esc(line.text));
  }

  // ── Python's words (#102) ───────────────────────────────────────────────────────
  // Python sends a code and its values beside its English: a setup line as { text, code, values } (a line inside it the same
  // way), and an error reply, an export error, a failure of the supporters list and a status detail (#90) with theirs. On an
  // English page each reader shows Python's English as it always did, its text and its markup; on another language's page it
  // words a code it knows from the catalog, each value marked by its kind (PY_MARKS). A line that came as a string, an answer
  // without a code, or a code the page does not know is Python's English, as data (englishData). statReason and
  // updateRefusal read the code in every language (their English is the catalog's already), and so does About's supporters
  // list (the owner, 2026-12-03: its reason is worded in every language).

  /* Python's English of a line that came as a string or as { text, code, values }. */
  function noteText(n) {
    return n !== null && typeof n === "object" ? String(n.text === undefined || n.text === null ? "" : n.text) :
      String(n === undefined || n === null ? "" : n);
  }

  /* A name that comes from Claude Code inside one of #102's sentences ({product}, {event}): plain on an English page; elsewhere
   * marked not to translate, with no language of its own, so the theme's capitals follow the page's rules (Turkish HAİKU: the
   * owner, 2026-11-21 and 2026-12-03). The one place for the names from Claude Code in #102's sentences. */
  function claudeName(text) {
    return I18N.language === "en" ? markup(esc(text)) : markup('<span translate="no">' + esc(text) + "</span>");
  }

  /* Data inside one of Python's sentences, never translated: the operating system's words (in Windows' language), or English
   * that Claude Code or Python wrote (english: marked lang="en"). */
  function pyData(text, english) {
    return markup("<span" + (english ? ' lang="en"' : "") + ' translate="no">' + esc(text) + "</span>");
  }

  /* How each value of Python's sentences is marked, by its placeholder (#102): names from Claude Code by claudeName, the
   * editor's name by tName, commands, programs, flags, paths, the tool, addresses and settings' names as a command (tPath),
   * Claude Code's and Python's own English and the operating system's words as data, the Install button in the page's words.
   * Any other value (a version, an exit code, an HTTP status) goes in as written: String(), never formatted. */
  var PY_MARKS = {
    product: claudeName,
    event: claudeName,
    editor: tName,
    command: tPath,
    program: tPath,
    shell: tPath,
    flag: tPath,
    path: tPath,
    tool: tPath,
    url: tPath,
    setting: tPath,
    key: tPath,
    name: tPath,
    said: function (v) { return pyData(v, true); },
    starts: function (v) { return pyData(v, true); },
    value: function (v) { return pyData(v, true); },
    reason: function (v) { return pyData(v, false); },
    button: function () { return markup(tHtml("settings.guard.setup.install")); }
  };

  /* A line's values for tHtml: each marked by PY_MARKS, a line inside it by noteLine, any other as written. */
  function pyValues(values) {
    var out = {};
    Object.keys(values || {}).forEach(function (name) {
      var v = values[name];
      out[name] = v !== null && typeof v === "object" ? noteLine(v) : PY_MARKS[name] ? PY_MARKS[name](String(v)) :
        String(v === null || v === undefined ? "" : v);
    });
    return out;
  }

  // The usage guard's setup lines (agent/setup.py's codes), one literal key a line (the UPDATE_REFUSED pattern).
  var SETUP_WORDS = {
    not_installed: function () { return tHtml("setup.not_installed"); },
    no_claude: function (v) { return tHtml("setup.no_claude", { product: v.product, program: v.program, editor: v.editor }); },
    dev_instance: function (v) { return tHtml("setup.dev_instance", { product: v.product }); },
    unavailable_here: function () { return tHtml("setup.unavailable_here"); },
    status_unreadable: function () { return tHtml("setup.status_unreadable"); },
    vscode_warning: function (v) { return tHtml("setup.vscode_warning", { program: v.program, product: v.product, editor: v.editor, min: v.min }); },
    gate_left: function (v) { return tHtml("setup.gate_left", { flag: v.flag, product: v.product }); },
    hooks_not_object: function (v) { return tHtml("setup.hooks_not_object", { setting: v.setting, product: v.product }); },
    event_not_list: function (v) { return tHtml("setup.event_not_list", { event: v.event, product: v.product }); },
    not_utf8: function (v) { return tHtml("setup.not_utf8", { product: v.product }); },
    unreadable: function (v) { return tHtml("setup.unreadable", { product: v.product, reason: v.reason }); },
    invalid_json_base: function (v) { return tHtml("setup.invalid_json_base", { product: v.product }); },
    invalid_json: function (v) { return tHtml("setup.invalid_json", { product: v.product }); },
    not_object: function (v) { return tHtml("setup.not_object", { product: v.product }); },
    settings_changed_base: function (v) { return tHtml("setup.settings_changed_base", { product: v.product }); },
    settings_changed: function (v) { return tHtml("setup.settings_changed", { product: v.product }); },
    unwritable_value: function (v) { return tHtml("setup.unwritable_value", { product: v.product }); },
    version_unknown: function (v) { return tHtml("setup.version_unknown", { product: v.product, min: v.min, command: v.command }); },
    too_old: function (v) { return tHtml("setup.too_old", { product: v.product, version: v.version, program: v.program, path: v.path, min: v.min, command: v.command }); },
    not_added: function (v) { return tHtml("setup.not_added", { problem: v.problem }); },
    write_failed_add: function (v) { return tHtml("setup.write_failed_add", { product: v.product, reason: v.reason }); },
    hook_added: function (v) { return tHtml("setup.hook_added", { event: v.event }); },
    hook_updated: function (v) { return tHtml("setup.hook_updated", { event: v.event }); },
    hooks_in_place: function () { return tHtml("setup.hooks_in_place"); },
    mcp_already: function (v) { return tHtml("setup.mcp_already", { tool: v.tool }); },
    mcp_cmd_shim: function (v) { return tHtml("setup.mcp_cmd_shim", { program: v.program, shell: v.shell }); },
    mcp_other_stuck: function (v) { return tHtml("setup.mcp_other_stuck", { tool: v.tool, reason: v.reason, command: v.command }); },
    removed_other: function (v) { return tHtml("setup.removed_other", { tool: v.tool }); },
    removed_other_starts: function (v) { return tHtml("setup.removed_other_starts", { tool: v.tool, starts: v.starts }); },
    mcp_exists_unknown: function (v) { return tHtml("setup.mcp_exists_unknown", { tool: v.tool, product: v.product, command: v.command, button: v.button }); },
    mcp_not_registered: function (v) { return tHtml("setup.mcp_not_registered", { product: v.product, tool: v.tool, reason: v.reason }); },
    mcp_registered: function (v) { return tHtml("setup.mcp_registered", { tool: v.tool }); },
    left_if_there: function (v) { return tHtml("setup.left_if_there", { problem: v.problem, url: v.url }); },
    not_removed: function (v) { return tHtml("setup.not_removed", { problem: v.problem }); },
    not_removed_by_hand: function (v) { return tHtml("setup.not_removed_by_hand", { problem: v.problem, url: v.url }); },
    write_failed_remove: function (v) { return tHtml("setup.write_failed_remove", { product: v.product, reason: v.reason }); },
    by_hand: function (v) { return tHtml("setup.by_hand", { problem: v.problem, url: v.url }); },
    hook_removed: function (v) { return tHtml("setup.hook_removed", { event: v.event }); },
    no_hooks_here: function () { return tHtml("setup.no_hooks_here"); },
    no_claude_left: function (v) { return tHtml("setup.no_claude_left", { product: v.product, tool: v.tool, command: v.command }); },
    mcp_removed: function (v) { return tHtml("setup.mcp_removed", { tool: v.tool }); },
    mcp_not_removed: function (v) { return tHtml("setup.mcp_not_removed", { product: v.product, tool: v.tool, reason: v.reason, command: v.command }); },
    mcp_other_left: function (v) { return tHtml("setup.mcp_other_left", { tool: v.tool }); },
    mcp_none: function (v) { return tHtml("setup.mcp_none", { tool: v.tool }); },
    mcp_unknown_left: function (v) { return tHtml("setup.mcp_unknown_left", { tool: v.tool, command: v.command }); },
    ran_timeout: function () { return tHtml("setup.ran_timeout"); },
    ran_not_started: function () { return tHtml("setup.ran_not_started"); },
    ran_exit: function (v) { return tHtml("setup.ran_exit", { code: v.code }); },
    ran_exit_said: function (v) { return tHtml("setup.ran_exit_said", { code: v.code, said: v.said }); }
  };

  /* Whether a line came with a code the page words. */
  function knownNote(n) {
    return n !== null && typeof n === "object" && Object.prototype.hasOwnProperty.call(SETUP_WORDS, n.code);
  }

  /* A setup line as markup: Python's English as it always was on an English page (englishData); elsewhere its code in the
   * catalog's words, its values marked (pyValues). A string, or a code the page does not know: its English, as data. */
  function noteLine(n) {
    if (I18N.language === "en" || !knownNote(n)) {
      return englishData(noteText(n));
    }
    return markup(SETUP_WORDS[n.code](pyValues(n.values)));
  }

  // The local API's refusals the page words, by the answer's code (#102): the reasons of the status line's sentences under
  // Settings, and About's. One literal key a line.
  var SERVER_REASONS = {
    statistics_unavailable: function () { return tHtml("stats.reason.unavailable"); },
    statistics_busy: function () { return tHtml("stats.reason.busy"); },
    statistics_closed: function () { return tHtml("stats.reason.closed"); },
    internal: function () { return tHtml("stats.reason.internal"); },
    token: function () { return tHtml("stats.reason.token"); },
    unknown_setting: function (v) { return tHtml("server.reason.unknown_setting", { key: v.key }); },
    invalid_setting: function (v) { return tHtml("server.reason.invalid_setting", { key: v.key }); },
    setting_refused: function (v) { return tHtml("server.reason.setting_refused", { key: v.key, value: v.value }); },
    startup_failed: function () { return tHtml("server.reason.startup_failed"); },
    unknown_theme: function (v) { return tHtml("server.reason.unknown_theme", { setting: v.setting }); },
    variant_not_theirs: function (v) { return tHtml("server.reason.variant_not_theirs", { setting: v.setting }); },
    refresh_unavailable: function () { return tHtml("server.reason.refresh_unavailable"); },
    resume_failed: function () { return tHtml("server.reason.resume_failed"); },
    setup_unavailable: function (v) {
      return v.action === "remove" ? tHtml("server.reason.setup_remove_unavailable") : tHtml("server.reason.setup_install_unavailable");
    },
    setup_failed: function (v) {
      return v.action === "remove" ? tHtml("server.reason.setup_remove_failed") : tHtml("server.reason.setup_install_failed");
    }
  };
  // The values each of those needs: an answer without them is shown as it came.
  var SERVER_VALUES = { unknown_setting: ["key"], invalid_setting: ["key"], setting_refused: ["key", "value"], unknown_theme: ["setting"],
    variant_not_theirs: ["setting"], setup_unavailable: ["action"], setup_failed: ["action"] };

  /* An error reply's reason in the page's words, as markup, or null: on another language's page, for a code the page knows
   * that came with the values it needs. */
  function serverReason(data) {
    if (I18N.language === "en" || !data || typeof data !== "object" || !Object.prototype.hasOwnProperty.call(SERVER_REASONS, data.code)) {
      return null;
    }
    var values = data.values && typeof data.values === "object" ? data.values : {};
    if ((SERVER_VALUES[data.code] || []).some(function (name) { return values[name] === undefined || values[name] === null; })) {
      return null;
    }
    return markup(SERVER_REASONS[data.code](pyValues(values)));
  }

  /* tPlural's form for count as a line: { text, lang }, the language it came from beside it (#100). */
  function tPluralLine(key, count, values) {
    var found = lookupText(key);
    if (!found || !found.value || typeof found.value !== "object") {
      return { text: key, lang: "en" };
    }
    var all = { count: count };
    Object.keys(values || {}).forEach(function (name) {
      all[name] = values[name];
    });
    return { text: fillText(found.value[pluralCategory(found.lang, count)] || found.value.other || "", all), lang: found.lang };
  }

  /* esc() undone: the text of markup that is only escaped text (an English page's line). */
  function unesc(html) {
    return String(html).replace(/&(amp|lt|gt|quot|#39);/g, function (whole, name) {
      return { amp: "&", lt: "<", gt: ">", quot: '"', "#39": "'" }[name];
    });
  }

  /* A line of markup ({ html, lang }, from tHtmlLine) in an element that shows a sentence the page writes as it goes (the status
   * line, a line under a field). On an English page its text, one text node, as before #100, the same in every look (Gates
   * shows it as written, #101). On
   * another language's page its markup (the monitor's English in a span marked lang="en"), and the element marked lang="en"
   * when the sentence itself is English. */
  function writeHtmlLine(el, line) {
    if (I18N.language === "en") {
      el.textContent = unesc(line.html);
    } else {
      el.innerHTML = line.html;
    }
    markLineLang(el, line.lang);
  }

  // ── The update buttons' words (#97) ─────────────────────────────────────────────
  // What a click on an update button says (S.update) is a line: the catalog's text and the language it came from, so the
  // element that shows it is marked lang="en" when it is English on another language's page. Stored in natural case:
  // Nostromo and Night City set the lines in capitals by CSS, Gates shows them as written.

  var APP_NAME = "Claude Usage Monitor";         // the product's name, as written (#86): the update banner's heading

  /* The line for key, its placeholders filled: { text, lang }. */
  function tLine(key, values) {
    var found = lookupText(key);
    return { text: found && typeof found.value === "string" ? fillText(found.value, values) : key, lang: found ? found.lang : "en" };
  }

  /* The theme scripts' words (#101): the boots' and the nav decoration's words are the catalog's, read through this, which is
   * here before loadThemeScript adds any theme script. line(key) is tLine's { text, lang } (a script marks an element lang="en"
   * while its text is English on another language's page), product the product's name as written, page the page's language.
   * Each script reads its keys as literals (WORDS.line("page.<theme id>...")), so the key scan reads them. #81: english(key) is
   * the key's English as a line (Overseer's opening plays English's word list where the page's breaks the puzzle's rules), and
   * version() the monitor's version as the state gives it ("" before the first state). */
  window.USAGE_MONITOR_WORDS = {
    line: tLine, product: APP_NAME, page: I18N.language,
    english: function (key) {
      var english = I18N.fallback || {};
      return { text: typeof english[key] === "string" ? english[key] : key, lang: "en" };
    },
    version: function () { return S.data && S.data.version ? String(S.data.version) : ""; }
  };

  /* S.update: a line and the release it is about. A click on Install update or Skip this version gives "version" (the banner
   * shows its line too); a check gives "offered" (its words stay out of the banner; see updateLine). */
  function updateAnswer(line, about, version) {
    var answer = { text: line.text, lang: line.lang };
    answer[about] = version;
    return answer;
  }

  /* The words of each update button's refusal, by its reason (updateRefusal). One literal key per line, so the catalog check
   * and a translator's tools read them all. */
  var UPDATE_REFUSED = {
    check: {
      error: function () { return tLine("settings.update.failed.check.error"); },
      internal: function () { return tLine("settings.update.failed.check.internal"); },
      unavailable: function () { return tLine("settings.update.failed.check.unavailable"); },
      token: function () { return tLine("settings.update.failed.check.token"); },
      http: function (status) { return tLine("settings.update.failed.check.http", { status: status }); },
      lost: function () { return tLine("settings.update.failed.check.lost"); }
    },
    install: {
      error: function () { return tLine("settings.update.failed.install.error"); },
      internal: function () { return tLine("settings.update.failed.install.internal"); },
      unavailable: function () { return tLine("settings.update.failed.install.unavailable"); },
      token: function () { return tLine("settings.update.failed.install.token"); },
      http: function (status) { return tLine("settings.update.failed.install.http", { status: status }); },
      lost: function () { return tLine("settings.update.failed.install.lost"); }
    },
    skip: {
      error: function () { return tLine("settings.update.failed.skip.error"); },
      internal: function () { return tLine("settings.update.failed.skip.internal"); },
      unavailable: function () { return tLine("settings.update.failed.skip.unavailable"); },
      token: function () { return tLine("settings.update.failed.skip.token"); },
      http: function (status) { return tLine("settings.update.failed.skip.http", { status: status }); },
      lost: function () { return tLine("settings.update.failed.skip.lost"); }
    }
  };

  // The update routes' codes (#102), by reason: one each, as each status has one reason on these routes.
  var UPDATE_CODES = { internal: "internal", update_unavailable: "unavailable", update_failed: "error", token: "token" };

  /* The line for an update button the monitor refused: op is "check", "install" or "skip", res its answer (null when the
   * request itself failed: the dashboard lost its link). Worded by the answer's HTTP status, never by the English `error`
   * it carries. On these routes each status has one reason (ui/server.py): 501, this monitor has no such step; 500, the
   * step failed, or, rarely, "internal error" (a handler that raised: the one error that is read, and only to tell the two
   * apart); 401, the dashboard's token. Any other status, which the page's own requests do not get, is named by its number.
   * #102: the answer's code is read first (UPDATE_CODES), in every language; an answer without one is worded as before. */
  function updateRefusal(op, res) {
    var coded = res && res.data && Object.prototype.hasOwnProperty.call(UPDATE_CODES, res.data.code) ? UPDATE_CODES[res.data.code] : "";
    var reason = !res ? "lost" : coded ? coded : res.status === 501 ? "unavailable" : res.status === 401 ? "token" : res.status !== 500 ? "http" :
      res.data && res.data.error === "internal error" ? "internal" : "error";
    return UPDATE_REFUSED[op][reason](res ? String(res.status) : "");
  }

  /* The lang of an element that shows a line: "en" while the line is English on another language's page, none otherwise. */
  function markLineLang(el, lang) {
    if (lang && lang !== I18N.language) {
      el.setAttribute("lang", lang);
    } else {
      el.removeAttribute("lang");
    }
  }

  /* The same in markup (the banner's line): ' lang="en"' or nothing. */
  function lineLangAttr(lang) {
    return lang && lang !== I18N.language ? ' lang="' + esc(lang) + '"' : "";
  }

  // ── The header's, the sidebar's and the headings' words (#98) ─────────────────────
  // In natural case: Nostromo and Night City set them in capitals by CSS. Gates says some of them in words of its own
  // (page.gates.*), which gates.js used to make of the capitals: app.js writes them while the look is Gates, from its first
  // render (init's renderFirstChrome, before any state); until then the served shell shows the shell's own words. Each table
  // holds one literal key a line (the UPDATE_REFUSED pattern), so the catalog check reads them all.

  /* Shows a line in an element: its text, and lang="en" while it is English on another language's page. */
  function writeLine(el, line) {
    if (el) {
      el.textContent = line.text;
      markLineLang(el, line.lang);
    }
  }

  /* A value that is not a sentence ("--"): no language of its own. */
  function bareLine(text) {
    return { text: text, lang: "" };
  }

  /* A name that stands alone in an element (a model, a surface, a limit's own label): its text as given, with no language of
   * its own, and translate="no" on the element on another language's page. An English page keeps the markup it had. */
  function nameLine(text) {
    return { text: text, lang: "", name: true };
  }

  /* The attributes of an element that shows a line (from tLine, tHtmlLine, bareLine or nameLine): lang="en" while the line is
   * English on another language's page, and translate="no" there for a name. On the element itself, never on a span inside
   * it: a theme's entrance moves an element's own text (#98's critic 2). A plain string has none. */
  function lineAttrs(line) {
    if (!line || typeof line !== "object") {
      return "";
    }
    return lineLangAttr(line.lang) + (line.name && I18N.language !== "en" ? ' translate="no"' : "");
  }

  /* The text of a line, or a plain string as it is. */
  function lineText(line) {
    return line && typeof line === "object" ? line.text : line;
  }

  /* A line that holds the words of other lines (a window's phrase in a toolbar's note): English, for its element's mark, when
   * any of them is English on another language's page (#99). */
  function lineWith(line, parts) {
    var lang = line.lang;
    parts.forEach(function (part) {
      if (part && part.lang && part.lang !== I18N.language) {
        lang = part.lang;
      }
    });
    return { text: line.text, lang: lang };
  }

  /* Whether the page is in the Gates look: the server writes data-theme into the first paint, applyTheme on a change. */
  function gatesLook() {
    return document.documentElement.getAttribute("data-theme") === "gates";
  }

  /* The page's Starbase variant (#66), "" in any other look: the server writes data-theme and data-variant into the first
   * paint, applyTheme on a change. A variant the page does not know reads as the default, federation. */
  var STARBASE_VARIANTS = ["federation", "empire", "republic", "dominion"];
  function starbaseLook() {
    var root = document.documentElement;
    if (root.getAttribute("data-theme") !== "starbase") {
      return "";
    }
    var variant = root.getAttribute("data-variant");
    return STARBASE_VARIANTS.indexOf(variant) >= 0 ? variant : STARBASE_VARIANTS[0];
  }

  /* The page's Overseer variant (#80), "" in any other look. One look in five colours: the variant changes the palette only, so
   * the page writes the same markup in all five. A variant the page does not know reads as the default, boy (#132: Boy leads
   * the five and is the default, as in the theme file). */
  var OVERSEER_VARIANTS = ["boy", "pip", "rocket", "hotrod", "tesla"];
  function overseerLook() {
    var root = document.documentElement;
    if (root.getAttribute("data-theme") !== "overseer") {
      return "";
    }
    var variant = root.getAttribute("data-variant");
    return OVERSEER_VARIANTS.indexOf(variant) >= 0 ? variant : OVERSEER_VARIANTS[0];
  }

  /* #101: the case of the text the page writes in code. Gates shows it as written: the formats' natural case (English's names
   * as "Wed", "Oct"), the catalog's words as stored, names as given. The other looks write the page's capitals, as before.
   * Attributes (aria-label, title, a chart item's label) keep the page's capitals in every look (FMT, FMT.upper; an attr
   * argument). */
  function lookFmt() {
    return gatesLook() ? FMT_N : FMT;
  }

  function lookUpper(text, lang) {
    return gatesLook() ? String(text) : FMT.upper(text, lang);
  }

  /* English identity text the data layer writes in capitals (a limit's label, a plan's name, a velocity's or a window's code,
   * a scoped limit's label over its cap, an unknown accent's three letters) as Gates shows it: the first letter upper and
   * the rest lower, by English's rule, but for a magnitude after its digits ("Sonnet 1M") and each word of the name the text
   * holds that has a capital after its first letter, kept as the data gave it (name: "API" -> "API weekly", "GitHub"). A
   * case rule, not a word list. */
  function labelCase(text, name) {
    var s = String(text);
    var kept = {};
    String(name || "").split(/[^A-Za-z0-9]+/).forEach(function (word) {
      if (/^[A-Za-z0-9].*[A-Z]/.test(word)) {
        kept[FMT.lower(word, "en")] = word;
      }
    });
    var first = true, raise = true;
    var low = s.replace(/[A-Za-z0-9]*[A-Za-z][A-Za-z0-9]*/g, function (word, at) {
      var lower = FMT.lower(word, "en");
      var own = Object.prototype.hasOwnProperty.call(kept, lower);
      if (first) {
        raise = !own;
        first = false;
      }
      if (own) {
        return kept[lower];
      }
      return word.replace(/[A-Za-z]+/g, function (part, i) {
        return /^[KMBT]$/.test(part) && /[\d.][\u00a0\u202f]?$/.test(s.slice(0, at + i)) ? part : FMT.lower(part, "en");
      });
    });
    return raise ? low.replace(/^([^A-Za-z0-9]*)([a-z])/, function (all, lead, letter) { return lead + FMT.upper(letter, "en"); }) : low;
  }

  /* A chart item's tip (charts.js's {text, look}): its label in the page's capitals, built by make(true), and in Gates the
   * tooltip in the look's case, built by make(false) (#101: a dated tip, "Fri, Oct 16: ..." where its label says "FRI, OCT
   * 16"). Elsewhere the label alone. */
  function lookTip(make) {
    var label = make(true);
    return gatesLook() ? { text: label, look: make(false) } : label;
  }

  // the charts' month and weekday names and their capitals, asked at each draw: Gates' natural case, else the page's
  if (CHARTS && CHARTS.setLook) {
    CHARTS.setLook(function () { return gatesLook() ? { formats: FMT_N, upper: function (text) { return String(text); } } : null; });
  }

  // The link's words for each status code, and for "lost": the dashboard gets no answer from the monitor.
  var LINK_WORDS = {
    live: function () { return tLine("header.link.live"); },
    loading: function () { return tLine("header.link.loading"); },
    stale: function () { return tLine("header.link.stale"); },
    offline: function () { return tLine("header.link.offline"); },
    rate_limited: function () { return tLine("header.link.rate_limited"); },
    no_credentials: function () { return tLine("header.link.no_credentials"); },
    paused: function () { return tLine("header.link.paused"); },
    lost: function () { return tLine("header.link.lost"); }
  };
  var GATES_LINK_WORDS = {
    live: function () { return tLine("page.gates.link.live"); },
    loading: function () { return tLine("page.gates.link.loading"); },
    stale: function () { return tLine("page.gates.link.stale"); },
    offline: function () { return tLine("page.gates.link.offline"); },
    rate_limited: function () { return tLine("page.gates.link.rate_limited"); },
    no_credentials: function () { return tLine("page.gates.link.no_credentials"); },
    paused: function () { return tLine("page.gates.link.paused"); },
    lost: function () { return tLine("page.gates.link.lost"); }
  };

  /* The words of a link state in the look's words: the header's line, the status line's heading, the health box's row. A
   * code the table does not name reads as loading. */
  function linkLine(code) {
    return entryOf(gatesLook() ? GATES_LINK_WORDS : LINK_WORDS, code, "loading")();
  }

  /* The health box's link row: "Live" for a live link (Gates' own word is the header's), else the header's words. */
  function healthLinkLine(code) {
    if (overseerLook()) {
      return overseerWord("status." + linkStatus(code));        // #80: the LINK cell says the header's word (LIVE, STALE ...)
    }
    return code === "live" && !gatesLook() ? tLine("nav.health.live") : linkLine(code);
  }

  // Starbase's words on the page (#66): the widget's own, as its skin picks them (render/skins/starbase/common.py, Words):
  // widget.starbase.<variant>.<group>.<name> where the variant says it its own way, else the shared
  // widget.starbase.<group>.<name> (the "" entry). In capitals in every language, as the catalog stores them. One literal key
  // a line (the UPDATE_REFUSED pattern), so the catalog check reads them all; tests/test_webui.py holds the table to en.json.
  var STARBASE_WORDS = {
    "status.live": {
      federation: function () { return tLine("widget.starbase.federation.status.live"); },
      empire: function () { return tLine("widget.starbase.empire.status.live"); },
      republic: function () { return tLine("widget.starbase.republic.status.live"); },
      dominion: function () { return tLine("widget.starbase.dominion.status.live"); }
    },
    "status.stale": {
      "": function () { return tLine("widget.starbase.status.stale"); }
    },
    "status.offline": {
      "": function () { return tLine("widget.starbase.status.offline"); },
      federation: function () { return tLine("widget.starbase.federation.status.offline"); }
    },
    "status.paused": {
      "": function () { return tLine("widget.starbase.status.paused"); },
      republic: function () { return tLine("widget.starbase.republic.status.paused"); }
    },
    "status.rate_limited": {
      "": function () { return tLine("widget.starbase.status.rate_limited"); },
      federation: function () { return tLine("widget.starbase.federation.status.rate_limited"); },
      republic: function () { return tLine("widget.starbase.republic.status.rate_limited"); }
    },
    "status.no_credentials": {
      federation: function () { return tLine("widget.starbase.federation.status.no_credentials"); },
      empire: function () { return tLine("widget.starbase.empire.status.no_credentials"); },
      republic: function () { return tLine("widget.starbase.republic.status.no_credentials"); },
      dominion: function () { return tLine("widget.starbase.dominion.status.no_credentials"); }
    },
    "status.loading": {
      "": function () { return tLine("widget.starbase.status.loading"); },
      republic: function () { return tLine("widget.starbase.republic.status.loading"); },
      dominion: function () { return tLine("widget.starbase.dominion.status.loading"); }
    },
    "severity.warning": {
      federation: function () { return tLine("widget.starbase.federation.severity.warning"); },
      empire: function () { return tLine("widget.starbase.empire.severity.warning"); },
      republic: function () { return tLine("widget.starbase.republic.severity.warning"); },
      dominion: function () { return tLine("widget.starbase.dominion.severity.warning"); }
    },
    "severity.critical": {
      "": function () { return tLine("widget.starbase.severity.critical"); },
      federation: function () { return tLine("widget.starbase.federation.severity.critical"); },
      empire: function () { return tLine("widget.starbase.empire.severity.critical"); }
    },
    "cap.tag": {
      "": function (percent) { return tLine("widget.starbase.cap.tag", { percent: percent }); }
    },
    "guard.mark": {
      "": function () { return tLine("widget.starbase.guard.mark"); }
    },
    "guard.hold": {
      "": function () { return tLine("widget.starbase.guard.hold"); }
    },
    "guard.hold_for": {
      "": function (countdown) { return tLine("widget.starbase.guard.hold_for", { countdown: countdown }); },
      republic: function (countdown) { return tLine("widget.starbase.republic.guard.hold_for", { countdown: countdown }); }
    }
  };

  /* A Starbase word (a line, as tLine gives it) in the page's variant: its own where the table has one, else the shared one.
   * value fills the one placeholder a word may have (guard.hold_for's countdown, cap.tag's percent). */
  function starbaseWord(name, value) {
    var words = STARBASE_WORDS[name];
    var own = Object.prototype.hasOwnProperty.call(words, starbaseLook()) ? words[starbaseLook()] : null;
    return (own || words[""])(value);
  }

  // Overseer's words on the page (#80): the widget's own (widget.overseer.*, as its skin says them: the header's link word, a
  // limit card's severity plate, and the cap or HOLD on the plate of a card the usage guard holds on (#128), the gauges'
  // captions and the printed LINK), and the dashboard's own two (page.overseer.*: the brand and DATA AGE). Stored in capitals
  // in every language. One literal key a line, so the catalog check reads them all.
  var OVERSEER_WORDS = {
    "status.live": function () { return tLine("widget.overseer.status.live"); },
    "status.stale": function () { return tLine("widget.overseer.status.stale"); },
    "status.offline": function () { return tLine("widget.overseer.status.offline"); },
    "status.paused": function () { return tLine("widget.overseer.status.paused"); },
    "status.rate_limited": function () { return tLine("widget.overseer.status.rate_limited"); },
    "status.no_credentials": function () { return tLine("widget.overseer.status.no_credentials"); },
    "status.loading": function () { return tLine("widget.overseer.status.loading"); },
    "severity.warning": function () { return tLine("widget.overseer.severity.warning"); },
    "severity.critical": function () { return tLine("widget.overseer.severity.critical"); },
    "cap.tag": function (percent) { return tLine("widget.overseer.cap.tag", { percent: percent }); },
    "guard.hold": function () { return tLine("widget.overseer.guard.hold"); },
    "brand": function () { return tLine("page.overseer.brand"); },
    "age": function () { return tLine("page.overseer.age"); },
    "link": function () { return tLine("widget.overseer.band.link"); },
    "gauge.session": function () { return tLine("widget.overseer.window.session"); },
    "gauge.weekly": function () { return tLine("widget.overseer.window.weekly"); },
    "gauge.scoped": function (name) { return tLine("widget.overseer.limit.scoped_short", { name: name }); },
    "gauge.scoped_unnamed": function () { return tLine("widget.overseer.limit.scoped_unnamed_short"); }
  };

  /* An Overseer word (a line, as tLine gives it); value fills the one placeholder a word may have (a scoped limit's name, a
   * cap's percent). */
  function overseerWord(name, value) {
    return OVERSEER_WORDS[name](value);
  }

  /* The link's state as the header's #uplink says it in data-status, in every look (nothing in the three shipped looks styles
   * it; a Starbase variant draws its lamp by it, DESIGN_NOTES 2.7): the monitor's status code (STATUS), the page's own "lost"
   * (its link to the monitor gone) as offline, and a code the page does not know as loading, as linkLine reads it. */
  function linkStatus(code) {
    return code === "lost" ? "offline" : Object.prototype.hasOwnProperty.call(STATUS, code) ? code : "loading";
  }

  /* The header's link words: in Starbase the widget's status word in the variant's words (the health box keeps its own row
   * words, healthLinkLine, and the status line its heading, linkLine); in every other look linkLine's. */
  function headerLinkLine(code) {
    if (overseerLook()) {
      return overseerWord("status." + linkStatus(code));        // #80: the widget's word on the LINK screen (LIVE, STALE ...)
    }
    return starbaseLook() ? starbaseWord("status." + linkStatus(code)) : linkLine(code);
  }

  /* The header's data age (an age from fmtAge, or null): "Data age 12 s", or in Gates "Updated 12 s ago". The unit is the
   * sentence's (#91: CLDR's in other languages); the capitals are the theme's. */
  function ageLine(age) {
    if (overseerLook()) {
      return bareLine(ageWords(age, AGE_UNIT));       // #80: DATA AGE is printed on the metal; its screen holds the age alone
    }
    if (age === null) {
      return gatesLook() ? tLine("page.gates.age_none") : tLine("header.age_none");
    }
    var words = ageWords(age, AGE_UNIT_IN_SENTENCE);
    return gatesLook() ? tLine("page.gates.age", { age: words }) : tLine("header.age", { age: words });
  }

  /* The burn rate's unit beside its figure. */
  function burnUnitLine() {
    return gatesLook() ? tLine("page.gates.burn.unit") : tLine("overview.burn.unit");
  }

  /* The burn rate's cost an hour, under its unit: "$1.10 / hour", "-- / hour" before there is a rate (Gates: "-- / Hour"). */
  function burnHourLine(burn) {
    if (!burn) {
      return gatesLook() ? tLine("page.gates.burn.per_hour_none") : tLine("overview.burn.per_hour", { amount: "--" });
    }
    return tLine("overview.burn.per_hour", { amount: fmtUsd(burn.usd_per_hour) });
  }

  // Each page's heading and the sentence beside it.
  var HEADINGS = {
    overview: function () { return { title: tLine("heading.overview.title"), sub: tLine("heading.overview.sub") }; },
    limits: function () { return { title: tLine("heading.limits.title"), sub: tLine("heading.limits.sub") }; },
    cost: function () { return { title: tLine("heading.cost.title"), sub: tLine("heading.cost.sub") }; },
    efficiency: function () { return { title: tLine("heading.efficiency.title"), sub: tLine("heading.efficiency.sub") }; },
    history: function () { return { title: tLine("heading.history.title"), sub: tLine("heading.history.sub") }; },
    settings: function () { return { title: tLine("heading.settings.title"), sub: tLine("heading.settings.sub") }; },
    about: function () { return { title: tLine("heading.about.title"), sub: tLine("heading.about.sub", { app: APP_NAME }) }; }
  };

  // The sidebar's colour buttons. Their tooltips name the colour by its id's words; a name (Night City's variants) or an id
  // the table does not know is shown as written. Gates' accents have short names of three letters; any other id shows its
  // first three (Night City's names). Nostromo and Overseer name theirs in full (accentLabel, the theme's own names): which
  // a theme does is its COLOUR_SWITCHES entry.
  var ACCENT_TIPS = {
    amber: function () { return tLine("nav.colour.title.amber"); },
    green: function () { return tLine("nav.colour.title.green"); },
    white: function () { return tLine("nav.colour.title.white"); },
    red: function () { return tLine("nav.colour.title.red"); },
    blue: function () { return tLine("nav.colour.title.blue"); },
    purple: function () { return tLine("nav.colour.title.purple"); },
    teal: function () { return tLine("nav.colour.title.teal"); },
    rose: function () { return tLine("nav.colour.title.rose"); },
    orange: function () { return tLine("nav.colour.title.orange"); },
    system: function () { return tLine("nav.colour.title.system"); }
  };
  var ACCENT_SHORT = {
    system: function () { return tLine("nav.colour.short.system"); },
    blue: function () { return tLine("nav.colour.short.blue"); },
    teal: function () { return tLine("nav.colour.short.teal"); },
    purple: function () { return tLine("nav.colour.short.purple"); },
    rose: function () { return tLine("nav.colour.short.rose"); },
    orange: function () { return tLine("nav.colour.short.orange"); },
    green: function () { return tLine("nav.colour.short.green"); }
  };

  /* The colour switch of each theme (#82): one entry a theme, never a branch on its id. One literal key a line.
   *   label  the switch's word over its buttons (#phos-label): PHOSPHOR for Nostromo's phosphors, ACCENT for every other
   *          theme. Overseer prints it on its footer's metal, beside the knob. Another word for a theme is this one edit and
   *          its catalog key (the style guide's Appendix B, item 8).
   *   names  what the sidebar's buttons say. true: the theme's own names for its colours, in full (accentLabel), as Settings
   *          says them: Nostromo's six phosphors two to a row, and Overseer's five keys (#80). Overseer's names fit, so it
   *          needs no short codes (the guide's Appendix B, item 39; #82 measured it in the page at 1200, 1100, 1000, 800 and
   *          720 px wide, in English, French, Spanish, Turkish and the pseudo-locale, whose names are the same): a 92 px key
   *          leaves its word 76 px and the widest, HOT ROD, takes 48.7 chosen; where the sheet cannot load (Nostromo's stands
   *          in), the sidebar's two columns hold it in 88 px, 50.8 wide, the fifth key alone on its row. false: a short code
   *          (accentShortLine): Gates' three letters from the catalog, else the id's first three (Night City's BLA,
   *          Starbase's FED), which the tooltip spells out.
   *   tip    whether a colour button carries its colour's words as a tooltip (accentTipLine): in the sidebar every button, on
   *          Settings a button whose name is not its colour's id (accentTitled). Overseer's would be its colours' ids, which
   *          its keys already say in full ("hotrod" on HOT ROD), so it has none.
   * A theme the table does not know says ACCENT, shows codes and keeps the tooltips (ANY_SWITCH). */
  var COLOUR_SWITCHES = {
    nostromo: { label: function () { return tLine("nav.colour.label.phosphor"); }, names: true, tip: true },
    night_city: { label: function () { return tLine("nav.colour.label.accent"); }, names: false, tip: true },
    gates: { label: function () { return tLine("nav.colour.label.accent"); }, names: false, tip: true },
    starbase: { label: function () { return tLine("nav.colour.label.accent"); }, names: false, tip: true },
    overseer: { label: function () { return tLine("nav.colour.label.accent"); }, names: true, tip: false }
  };
  var ANY_SWITCH = { label: function () { return tLine("nav.colour.label.accent"); }, names: false, tip: true };

  /* A theme's colour switch by the theme's id (COLOUR_SWITCHES), or ANY_SWITCH. */
  function colourSwitch(themeId) {
    return Object.prototype.hasOwnProperty.call(COLOUR_SWITCHES, themeId) ? COLOUR_SWITCHES[themeId] : ANY_SWITCH;
  }

  /* A colour button's tooltip as a line: the id's words, or an id the table does not know as written (no language of its own). */
  function accentTipLine(accent) {
    return Object.prototype.hasOwnProperty.call(ACCENT_TIPS, accent) ? ACCENT_TIPS[accent]() : bareLine(accent);
  }

  /* A colour button's short label (Gates, Night City) as a line: Gates' three letters, or an id's first three. */
  function accentShortLine(accent) {
    return Object.prototype.hasOwnProperty.call(ACCENT_SHORT, accent) ? ACCENT_SHORT[accent]() :
      bareLine(gatesLook() ? labelCase(accent.slice(0, 3)) : accent.slice(0, 3).toUpperCase());
  }

  function accentTip(accent) {
    return accentTipLine(accent).text;
  }

  function accentShort(accent) {
    return accentShortLine(accent).text;
  }

  /* The line after "Check for updates now". `checked` is false when the monitor could not look (offline, GitHub's rate
   * limit, a slow answer): that is not "up to date". A monitor that sends no `checked` is taken to have looked. */
  function checkUpdateText(res) {
    if (!res.ok) {
      return updateRefusal("check", res);
    }
    var result = res.data && res.data.result ? res.data.result : {};
    if (result.available) {
      return tLine("settings.update.status.found");
    }
    return result.checked === false ? tLine("settings.update.status.unreached") : tLine("settings.update.status.up_to_date");
  }

  /* A short stable digest of a string: enough to tell whether a report changed. */
  function hashText(text) {
    var h = 5381;
    for (var i = 0; i < text.length; i++) {
      h = ((h << 5) + h + text.charCodeAt(i)) | 0;
    }
    return (h >>> 0).toString(36) + "." + text.length.toString(36);
  }

  function reduceMotion() {
    if (document.documentElement.getAttribute("data-reduce-motion") === "1") {
      return true;
    }
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  // ── The dashboard's choices (the last window and toggles chosen) ──────────────────

  /* Takes the saved choices (SAVED_PREFS, from the page) into S.ui. A name it does not know, or a value a name cannot take, is
   * skipped, and that choice keeps its default. */
  function loadPrefs(saved) {
    if (!saved || typeof saved !== "object") {
      return;
    }
    Object.keys(PREF_CHOICES).forEach(function (key) {
      if (PREF_CHOICES[key].indexOf(saved[key]) >= 0) {
        S.ui[key] = saved[key];
      }
    });
  }

  /* Keeps one choice in the monitor's settings, so the next window, and the next run of the monitor, opens with it (#54).
   * Only the one that changed is sent: the monitor merges it into the ones it holds, so two windows never undo each other's.
   * Quiet: no status line. A refused or failed save leaves the choice in force for this window. */
  function savePrefs(name) {
    if (!Object.prototype.hasOwnProperty.call(PREF_CHOICES, name)) {
      return Promise.resolve(false);
    }
    var one = {};
    one[name] = S.ui[name];
    return api("POST", "/api/settings", { dashboard_prefs: one }).then(function (res) {
      if (res.ok && res.data && res.data.settings) {
        S.settings = res.data.settings;
      }
      return !!res.ok;
    }, function () {
      return false;
    });
  }

  // ── API client ──────────────────────────────────────────────────────────────────

  function api(method, path, body, etag) {
    var headers = { "X-Monitor-Token": TOKEN, Accept: "application/json" };
    if (body !== undefined && body !== null) {
      headers["Content-Type"] = "application/json";
    }
    if (etag) {
      headers["If-None-Match"] = etag;
    }
    return fetch(path, {
      method: method,
      headers: headers,
      body: body !== undefined && body !== null ? JSON.stringify(body) : undefined,
      cache: "no-store",
      credentials: "omit"
    }).then(function (res) {
      return res.text().then(function (text) {
        var data = null;
        try {
          data = text ? JSON.parse(text) : null;
        } catch (e) {
          data = null;
        }
        return { status: res.status, ok: res.ok, data: data, etag: res.headers.get("ETag") };
      });
    });
  }

  // ── Statistics reports ──────────────────────────────────────────────────────────

  /* The cache cell for a report and its parameters. Pages ask for what they need; a report is fetched when
   * it is missing, older than its TTL or marked due (Refresh, a saved billing day or plan price) and no request for it is
   * on its way, shown stale while the next one loads, and retried after a failure. at is when the figures it holds were
   * fetched. */
  function statEntry(name, params) {
    var query = Object.keys(params || {}).sort().map(function (k) {
      return k + "=" + encodeURIComponent(params[k]);
    }).join("&");
    var key = name + (query ? "?" + query : "");
    var e = S.stats[key];
    if (!e) {
      e = S.stats[key] = {
        key: key, name: name, url: "/api/analytics/" + key, data: null, digest: "", error: "", sent: "", status: 0,
        at: 0, errAt: 0, due: false, pending: false
      };
    }
    return e;
  }

  function loadStat(e, force) {
    if (e.pending) {
      return;
    }
    var now = Date.now();
    var fresh = e.data && !e.due && now - e.at < (STAT_TTL[e.name] || 30000);
    var cooling = e.error && now - e.errAt < STAT_RETRY_MS;
    if (!force && (fresh || cooling)) {
      return;
    }
    if (document.visibilityState === "hidden" && e.data) {
      return;
    }
    e.pending = true;
    e.slow = false;
    if (e.data) {
      // The numbers on screen stay, and the cards that show them say so only if the refresh takes a while.
      window.clearTimeout(e.slowTimer);
      e.slowTimer = window.setTimeout(function () {
        if (e.pending) {
          e.slow = true;
          syncUpdating($("#main"));
        }
      }, UPDATING_DELAY_MS);
    }
    api("GET", e.url).then(function (res) {
      e.pending = false;
      window.clearTimeout(e.slowTimer);
      e.slow = false;
      if (res.ok && res.data) {
        var digest = hashText(JSON.stringify(res.data));
        e.data = res.data;
        e.digest = digest;
        e.error = "";
        e.sent = "";
        e.code = "";
        e.status = 200;
        e.at = Date.now();
        e.due = false;
      } else {
        e.error = errorText(res);
        // the monitor's own text, apart from errorText's "HTTP n" for an answer that has none (statReason)
        e.sent = res.data && res.data.error ? String(res.data.error) : "";
        e.code = res.data && res.data.code ? String(res.data.code) : "";            // what statReason reads first
        e.status = res.status;
        e.errAt = Date.now();
      }
      statArrived();
    }, function () {
      e.pending = false;
      window.clearTimeout(e.slowTimer);
      e.slow = false;
      e.error = "the dashboard lost its link";
      e.sent = "";
      e.code = "";
      e.status = 0;
      e.errAt = Date.now();
      statArrived();
    });
  }

  function statArrived() {
    if (S.page !== "settings" && S.page !== "about") {
      renderPage();
    }
  }

  /* The reports the page on screen draws from. A PC with no Claude Code activity (limitsOnly) has nothing for the cost, efficiency
   * and history reports to count, so the pages that show them, and the Overview's cost cards, ask for none. */
  function pageStats(page) {
    var none = limitsOnly();
    switch (page) {
      case "overview":
        return none ? [statEntry("pacing")] : [statEntry("cost", { window: "cycle" }), statEntry("pacing"), statEntry("history")];
      case "limits":
        return [statEntry("pacing")];
      case "cost":
        return none ? [] : [statEntry("cost", { window: S.ui.costWindow })];
      case "efficiency":
        return none ? [] : [statEntry("efficiency", { window: S.ui.efficiencyWindow })];
      case "history":
        return none ? [] : [statEntry("history")];
      default:
        return [];
    }
  }

  function ensureStats() {
    pageStats(S.page || currentPage()).forEach(function (e) { loadStat(e, false); });
  }

  /* The header's Refresh: the monitor reads the usage now, then the page asks for the state and its own reports again;
   * every other report is marked due (invalidateStats) and is fetched when a page that shows it next looks. */
  function refreshAll() {
    api("POST", "/api/refresh").then(function () {
      poll(true);
      invalidateStats();
    });
  }

  /* Marks every report due and ends its retry wait, so the next look fetches it again whatever its age (Refresh; a
   * settings change that moves the numbers), unless a request for it is already on its way: that answer counts as the new
   * fetch and clears the mark (seen in #116, not built). Its at stays: the figures on screen are still from then, and the
   * stale banner counts from it (#116). */
  function invalidateStats() {
    Object.keys(S.stats).forEach(function (k) {
      S.stats[k].due = true;
      S.stats[k].errAt = 0;
    });
    ensureStats();
  }

  // ── Why a report failed (#98) ───────────────────────────────────────────────────
  // A failed report's reason is worded by the page when the page knows it: its code comes from the answer's HTTP status and,
  // where a status has more than one reason, from the monitor's own text, compared whole. These are the texts ui/server.py
  // answers the statistics routes with (a test holds each to its literal there). Any other text the monitor sends (a query it
  // refused, an unknown report) is shown as it came, Python's English, as it always was; "HTTP {status}" names an answer that
  // has no text. #102: the answer's code is read first (STAT_CODES), the text rule kept for an answer without one.
  var STAT_ERRORS = {
    unavailable: "statistics are not available",                     // 501: this build has no statistics
    busy: "statistics are not available right now",                  // 503: a report failed on the database twice
    closed: "the statistics database could not be opened",           // 503: the database could not be opened
    internal: "internal error",                                      // 500: a handler raised
    token: "missing or wrong token"                                  // 401: the dashboard's token
  };
  var STAT_ERROR_STATUS = { unavailable: 501, busy: 503, closed: 503, internal: 500, token: 401 };
  // The statistics routes' codes (#102), by reason.
  var STAT_CODES = { statistics_unavailable: "unavailable", statistics_busy: "busy", statistics_closed: "closed", internal: "internal",
    token: "token" };

  // The words of each reason, one literal key a line.
  var STAT_REASONS = {
    lost: function () { return tHtml("stats.reason.lost"); },
    unavailable: function () { return tHtml("stats.reason.unavailable"); },
    busy: function () { return tHtml("stats.reason.busy"); },
    closed: function () { return tHtml("stats.reason.closed"); },
    internal: function () { return tHtml("stats.reason.internal"); },
    token: function () { return tHtml("stats.reason.token"); },
    http: function (status) { return tHtml("stats.reason.http", { status: status }); }
  };

  /* The reason a report failed, as a code: "lost" when the monitor did not answer (the request itself failed); the reason of
   * the answer's code (e.code, #102) when it is that reason's status; the reason of a known text with its own status; "sent"
   * for any other text the monitor sent (e.sent); else "http", named by its status (an answer with no text). In English every
   * answer reads as it did before #98. */
  function statReason(e) {
    if (!e.status) {
      return "lost";
    }
    var coded = Object.prototype.hasOwnProperty.call(STAT_CODES, e.code) ? STAT_CODES[e.code] : "";
    if (coded && STAT_ERROR_STATUS[coded] === e.status) {
      return coded;
    }
    var found = Object.keys(STAT_ERRORS).filter(function (code) {
      return STAT_ERROR_STATUS[code] === e.status && STAT_ERRORS[code] === e.sent;
    })[0];
    return found || (e.sent ? "sent" : "http");
  }

  /* The reason in words, as markup for a sentence's {reason}. A text the page does not know is the monitor's English, as it
   * came: marked lang="en" on another language's page, and as plain text on an English one (as it always was). */
  function statReasonHtml(e) {
    var code = statReason(e);
    if (code === "sent") {
      return markup(I18N.language !== "en" ? '<span lang="en">' + esc(e.sent) + "</span>" : esc(e.sent));
    }
    return markup(STAT_REASONS[code](String(e.status)));
  }

  /* The whole sentence of a failed report, as markup: for the banner and for a Limits card's chart. */
  function statProblem(e) {
    if (e.status === 503) {
      return markup(tHtml("stats.problem.not_ready"));
    }
    if (e.status === 501) {
      return markup(tHtml("stats.problem.unavailable"));
    }
    return markup(tHtml("stats.problem.failed", { reason: statReasonHtml(e) }));
  }

  /* The one line a card shows in place of its numbers when its report failed (the whole sentence is in the banner). */
  function statProblemShort(e) {
    return markup(e.status === 503 ? tHtml("stats.short.not_ready") : e.status === 501 ? tHtml("stats.short.unavailable") :
      tHtml("stats.short.failed"));
  }

  /* How a card that draws from these reports is doing: "ready" (every report is in, possibly an older one that is being
   * refreshed), "pending" (waiting for the first answer) or "error" (a report failed and there is nothing to show). */
  function entryState(entries) {
    var pending = false;
    var failed = false;
    entries.forEach(function (e) {
      if (!e.data) {
        if (e.error) {
          failed = true;
        } else {
          pending = true;
        }
      }
    });
    return failed ? "error" : pending ? "pending" : "ready";
  }

  /* The entry of the newest report of a kind that has arrived, whatever its parameters: the parts of a page that do not
   * depend on the window chosen (the plan multiple, the months) keep showing it while the new window's report loads. */
  function lastGoodEntry(name) {
    var best = null;
    Object.keys(S.stats).forEach(function (k) {
      var e = S.stats[k];
      if (e.name === name && e.data && (!best || e.at > best.at)) {
        best = e;
      }
    });
    return best;
  }

  /* Marks the cards whose report is being refreshed slowly (the cue is the card's frame; see the theme's CSS). */
  function syncUpdating(main) {
    if (!main) {
      return;
    }
    var cards = main.querySelectorAll("[data-needs]");
    for (var i = 0; i < cards.length; i++) {
      var keys = String(cards[i].getAttribute("data-needs") || "").split(" ");
      var busy = keys.some(function (k) {
        var e = S.stats[k];
        return !!(e && e.pending && e.data && e.slow);
      });
      if (busy) {
        cards[i].setAttribute("data-updating", "");
        cards[i].setAttribute("aria-busy", "true");
      } else {
        cards[i].removeAttribute("data-updating");
        if (cards[i].getAttribute("data-state") !== "pending") {
          cards[i].removeAttribute("aria-busy");
        }
      }
    }
  }

  /* A banner when a report on screen is older than it should be because the refresh failed. */
  function staleBanner(entries) {
    var bad = entries.filter(function (e) { return e.data && e.error; });
    if (!bad.length) {
      return "";
    }
    var title = tLine("banner.stats.old_title");
    return '<div class="nm-msg" role="status"><b' + lineLangAttr(title.lang) + ">" + esc(title.text) + "</b>" +
      tHtml("banner.stats.old_line", { reason: statReasonHtml(bad[0]), age: ageWords(fmtAge(Date.now() - bad[0].at), AGE_UNIT_IN_SENTENCE) }) + "</div>";
  }

  /* A banner with the whole sentence when a report failed and there is no older one to show: each card it feeds says only
   * that its numbers are not there. */
  function problemBanner(entries) {
    var bad = entries.filter(function (e) { return !e.data && e.error; });
    if (!bad.length) {
      return "";
    }
    var title = tLine("banner.stats.unavailable_title");
    return '<div class="nm-msg" role="status"><b' + lineLangAttr(title.lang) + ">" + esc(title.text) + "</b>" + htmlOf(statProblem(bad[0])) + "</div>";
  }

  // ── State accessors ─────────────────────────────────────────────────────────────

  function st() {
    return S.data && S.data.state ? S.data.state : null;
  }

  /* The limits and the surface split. While a page is being built and the monitor has sent no state at all, they are the
   * placeholder shape (skelUsage), so the page opens as a full set of cards; a state without usage stays an empty card. */
  function usage() {
    var s = st();
    if (s && s.usage) {
      return s.usage;
    }
    return S.building && !s ? skelUsage() : null;
  }

  function limits() {
    var u = usage();
    return u && u.limits ? u.limits : [];
  }

  function limitOf(kind) {
    var list = limits();
    for (var i = 0; i < list.length; i++) {
      if (list[i].kind === kind) {
        return list[i];
      }
    }
    return null;
  }

  function scopedLimits() {
    return limits().filter(function (l) { return l.kind !== "session" && l.kind !== "weekly_all"; });
  }

  function windowOf(name) {
    var s = st();
    return s && s.windows && s.windows[name] ? s.windows[name] : null;
  }

  function modelName(id) {
    var names = S.data && S.data.model_names ? S.data.model_names : {};
    return names[id] || id;
  }

  function currentTheme() {
    return S.data && S.data.theme ? S.data.theme : null;
  }

  function findTheme(id) {
    var list = S.themes || [];
    for (var i = 0; i < list.length; i++) {
      if (list[i].id === id) {
        return list[i];
      }
    }
    return null;
  }

  // ── Limits: severity, pace, cells ───────────────────────────────────────────────

  function windowSeconds(limit) {
    return num(limit.window_seconds) || (limit.kind === "session" ? 18000 : 604800);
  }

  function severityOf(limit) {
    var raw = String(limit.severity || "").toLowerCase();
    if (raw) {
      if (raw.indexOf("crit") >= 0 || raw.indexOf("alert") >= 0) {
        return "critical";
      }
      if (raw.indexOf("warn") >= 0 || raw.indexOf("advis") >= 0) {
        return "warning";
      }
      return "normal";
    }
    var pct = num(limit.percent) || 0;
    if (pct >= 90) {
      return "critical";
    }
    return pct >= 75 ? "warning" : "normal";
  }

  // A limit's severity in words (the Limits page's facts), by severityOf's code.
  var SEVERITY_WORDS = {
    normal: function () { return tLine("limits.severity.normal"); },
    warning: function () { return tLine("limits.severity.warning"); },
    critical: function () { return tLine("limits.severity.critical"); }
  };

  function worstSeverity(list) {
    var rank = { normal: 0, warning: 1, critical: 2 };
    var worst = "normal";
    list.forEach(function (l) {
      var s = severityOf(l);
      if (rank[s] > rank[worst]) {
        worst = s;
      }
    });
    return worst;
  }

  function paceOf(limit, now) {
    var reset = parseTime(limit.resets_at);
    if (reset === null) {
      return { elapsed: null, diff: null, kind: null, reset: null, remain: null };
    }
    var span = windowSeconds(limit) * 1000;
    var elapsed = clamp((now - (reset - span)) / span, 0, 1);
    var pct = num(limit.percent) || 0;
    var diff = pct - elapsed * 100;
    var kind = diff > PACE_BAND ? "ahead" : diff < -PACE_BAND ? "behind" : "on_pace";
    return { elapsed: elapsed, diff: diff, kind: kind, reset: reset, remain: reset - now };
  }

  // A limit's pace chip in words, by its code (paceChip), and the card's pace line that says how far off pace it is. A chip
  // with no clock has no reset time, so its line is limit.diff.no_reset (limitCard).
  var PACE_WORDS = {
    unused: function () { return tLine("limit.pace.unused"); },
    no_draw: function () { return tLine("limit.pace.no_draw"); },
    ahead: function () { return tLine("limit.pace.ahead"); },
    under: function () { return tLine("limit.pace.under"); },
    on: function () { return tLine("limit.pace.on"); },
    no_clock: function () { return tLine("limit.pace.no_clock"); }
  };
  var PACE_DIFF = {
    unused: function (points) { return tLine("limit.diff.unused", { points: points }); },
    no_draw: function (points) { return tLine("limit.diff.no_draw", { points: points }); },
    ahead: function (points) { return tLine("limit.diff.ahead", { points: points }); },
    under: function (points) { return tLine("limit.diff.under", { points: points }); },
    on: function (points) { return tLine("limit.diff.on", { points: points }); }
  };

  /* The chip of a limit: its code, its words (text, lang), its class and its tone (data-tone: the status, which Gates
   * colours). */
  function paceChip(limit, p, scoped) {
    var pct = num(limit.percent) || 0;
    var code = pct <= 0 ? (scoped ? "no_draw" : "unused") : p.kind === "ahead" ? "ahead" : p.kind === "behind" ? "under" :
      p.kind === "on_pace" ? "on" : "no_clock";
    var line = PACE_WORDS[code]();
    return { code: code, text: line.text, lang: line.lang, cls: code === "ahead" ? " solid" : "",
      tone: code === "ahead" ? "warn" : code === "under" || code === "on" ? "ok" : "neutral" };
  }

  function cellsHTML(n, value) {
    var x = clamp(num(value) || 0, 0, 100) / 100 * n;
    var full = Math.floor(x);
    var frac = x - full;
    var out = "";
    for (var i = 0; i < n; i++) {
      if (i < full) {
        out += '<i class="on"></i>';
      } else if (i === full && frac > 0.02) {
        out += '<i class="part" style="--f:' + (frac * 100).toFixed(1) + '%"></i>';
      } else {
        out += "<i></i>";
      }
    }
    return out;
  }

  function railHTML(p) {
    var gone = p.elapsed === null ? 0 : p.elapsed * 100;
    return '<div class="nm-rail" style="--t:' + gone.toFixed(1) + '%" title="' + esc(t("limit.rail.title")) + '"><i></i><b></b></div>';
  }

  /* The time left in a window as a bar: filled by the share of the window that remains, labelled with the time. Every
   * theme gets the markup and only the one that draws it (Night City's Edgerun) shows it. */
  function remainHTML(p) {
    if (p.reset === null || p.elapsed === null) {
      return "";
    }
    var left = fmtRemain(p.remain);
    var text = t("limit.remain.label", { time: fmtRemain(p.remain, false, true), reset: clockText(p.reset, true) });   // the bar's own forms: 3 H 45 M
    var label = tLine("limit.remain.title");
    return '<div class="nm-remain" style="--r:' + ((1 - p.elapsed) * 100).toFixed(1) + '%" role="img" aria-label="' + esc(text) + '" title="' + esc(text) +
      '"><span class="l"' + lineAttrs(label) + ">" + esc(label.text) + '</span><span class="v">' + esc(left) + "</span></div>";
  }

  function sevClass(limit) {
    var s = severityOf(limit);
    return s === "warning" ? " is-warn" : s === "critical" ? " is-crit" : "";
  }

  /* The forecast line under a limit's pace: from the pacing report, or nothing before it arrives. */
  function sessionForecast(blk) {
    if (!blk || num(blk.percent) === null) {
      return "";
    }
    switch (blk.verdict) {
      case "LIMITED":
        return "<b>" + tHtml("limit.forecast.limited") + "</b>";
      case "AT_RISK":
        return tHtml("limit.forecast.at_risk", { lead: boldLead(tHtml("limit.forecast.at_risk_lead", { time: clockText(parseTime(blk.projected_limit_at)) })) });
      case "SAFE":
        return tHtml("limit.forecast.safe", { lead: boldLead(tHtml("limit.forecast.safe_lead")) });
      case "IDLE":
        return tHtml("limit.forecast.idle", { lead: boldLead(tHtml("limit.forecast.idle_lead")) });
      default:
        return tHtml("limit.forecast.more_readings");
    }
  }

  /* The bold words that lead a forecast line, for its {lead} or {end}. */
  function boldLead(html) {
    return markup("<b>" + html + "</b>");
  }

  function weeklyForecast(blk) {
    if (!blk || num(blk.percent) === null) {
      return "";
    }
    var end = num(blk.projected_end_pct);
    var budget = num(blk.daily_budget_pct);
    var lead = end === null ? markup(tHtml("limit.forecast.more_time")) : boldLead(tHtml("limit.forecast.ends_lead", { percent: FMT.percent(String(Math.round(end))) }));
    return budget === null ? lead.html : tHtml("limit.forecast.weekly", { end: lead, budget: FMT.percent(String(Math.round(budget))) });
  }

  /* The pacing row of a scoped limit: the one of the same kind and scope, its model and its surface (the labels of two limits
   * can be the same, and a limit scoped by surface has no model), else the one at its place in the list. */
  function matchScoped(list, limit, index) {
    var found = (list || []).filter(function (b) {
      return b.kind === limit.kind && (b.scope_model || null) === (limit.scope_model || null) &&
        (b.scope_surface || null) === (limit.scope_surface || null);
    })[0];
    return found || (list || [])[index] || null;
  }

  /* The tag of a limit's card (a line). English shows the limit's own label, the identity string the data layer gives (#90:
   * "SESSION", "FABLE WEEKLY"), as a name. Another language names the limit from its kind and scope, as the widgets do (#93),
   * the scope as the usage API names it; a kind it has no words for keeps the limit's label. The scoped limit of a page that
   * waits for its first reading is "Scoped". Gates shows the label by labelCase ("Fable weekly"); attr: the tag an attribute
   * says, today's in every look. */
  function limitTag(limit, attr) {
    var gates = gatesLook() && !attr;
    var name = limit.scope_model || limit.scope_surface || "";
    if (limit.label && I18N.language === "en") {
      return nameLine(gates ? labelCase(limit.label, name) : limit.label);
    }
    if (limit.kind === "session") {
      return tLine("limit.name.session");
    }
    if (limit.kind === "weekly_all") {
      return tLine("limit.name.weekly");
    }
    if (limit.kind === "weekly_scoped") {
      var scope = limit.scope_model || limit.scope_surface || "";
      return limit.placeholder ? tLine("limit.name.scoped_pending") : scope ? tLine("limit.name.scoped", { name: scope }) :
        tLine("limit.name.scoped_unnamed");
    }
    var kind = String(limit.kind || "").replace(/_/g, " ");
    return nameLine(limit.label ? (gates ? labelCase(limit.label, name) : limit.label) : gates ? labelCase(kind) : FMT.upper(kind, "en"));
  }

  /* The attributes of an Overview card's meta (its subtitle, .nm-meta-t): its line's, and its whole text in a title, in every
   * language (Chris on #98, 2026-11-27: a cut subtitle can be read). No look cuts a meta now: since #118 one too long for its
   * title's line moves under it, in every language, and the card grows. The title stays (approved markup), and outside
   * English the card's name reads the meta too (cardName). In every look the title is the words the subtitle shows. */
  function metaAttrs(line) {
    var text = lineText(line);
    return lineAttrs(line) + (text ? ' title="' + esc(text) + '"' : "");
  }

  /* The attributes of a limit card's pace chip outside English: its word in its title, and in the card's name (cardName), as
   * #98 gave them while Nostromo's Overview cut a long chip. Since #117 no look cuts it (the card's facts make room for its
   * word, under the figure where it does not fit beside it); the markup stays as approved. English keeps its markup. */
  function cutAttrs(line) {
    var text = lineText(line);
    return lineAttrs(line) + (I18N.language !== "en" && text ? ' title="' + esc(text) + '"' : "");
  }

  /* The word of night_city's severity chip (a card's .is-warn or .is-crit, #101) for a screen reader on another language's
   * page while the word is English standing in: the look draws it silent there (its alt text, i18n.page_css), and nothing
   * else in the card says it, so this says it in an element of its own, marked lang="en", which only night_city shows
   * (.nm-sev). Nothing in English, when the page's catalog has the word (the chip is read in the page's own voice), or for a
   * card with neither class. cls: the card's classes. */
  function sevWord(cls) {
    var classes = " " + (cls || "") + " ";
    var word = classes.indexOf(" is-crit ") >= 0 ? tLine("page.night_city.chip.crit") : classes.indexOf(" is-warn ") >= 0 ? tLine("page.night_city.chip.warn") : null;
    return word && word.lang !== I18N.language ? '<span class="nm-sr nm-sev"' + lineLangAttr(word.lang) + ">" + esc(word.text) + "</span>" : "";
  }

  // ── The usage guard on a limit card (#128) ──
  // While the guard holds, a limit card it holds on is drawn as that limit's row on the widget: critical whatever its severity,
  // its word the cap it reached (CAP 95%). The rule is the widgets' own, copied here because the page gets the guard's block
  // and not the widgets' view model: render/model.py's _guard_mark maps the guard's over list onto the rows, and a skin raises a
  // row only while the readings are live or paused (Starbase's common._reading, which Overseer's words use; Nostromo's
  // _over_cap; Night City's _row_emphasis and _chip_word). tests/test_webui.py holds the page to the skins on the same states.

  /* A cap as the widgets take one (render/model.py's _cap): a JSON number, finite and above 0 (settings keep whole percents
   * from 1 to 100), else null. Never num(), which takes true as 1 and "95" as 95: the widgets refuse both. */
  function capOf(value) {
    return typeof value === "number" && isFinite(value) && value > 0 ? value : null;
  }

  /* A cap's digits as the widgets write them (their _digits, _number): 95, not 95.0, and a fraction as Python's {:g} does. */
  function capDigits(cap) {
    return Math.floor(cap) === cap ? String(cap) : String(Number(cap.toPrecision(6)));
  }

  /* The guard's entry for a limit in its over list, matched as render/model.py's _over_key matches one to a widget's row:
   * "session" and "weekly" by name; a scoped limit by the pair agent/guard.py names it with (its own label, else that label;
   * and "<model> weekly", else its label in lower case), never by its name alone, since two scoped limits may share a label.
   * _over_key's last step, for an entry whose reading is gone, is not copied: the guard judged the reading this state carries,
   * so the pair always matches here. An entry that is not an object is passed over, as there. null for none. */
  function guardOverOf(guard, limit) {
    var over = Array.isArray(guard.over) ? guard.over : [];
    var scoped = limit.kind !== "session" && limit.kind !== "weekly_all";
    var label = limit.scope_model ? limit.scope_model + " weekly" : String(limit.label || "scoped").toLowerCase();
    var name = String(limit.label || label);
    for (var i = 0; i < over.length; i++) {
      var item = over[i];
      if (!item || typeof item !== "object" || Array.isArray(item)) {
        continue;
      }
      if (item.name === "session" || item.name === "weekly") {
        if (item.name === (limit.kind === "session" ? "session" : limit.kind === "weekly_all" ? "weekly" : null)) {
          return item;
        }
      } else if (scoped && item.name === name && item.label === label) {
        return item;
      }
    }
    return null;
  }

  /* Whether the guard holds on a limit, as its widget shows it: null, or {cap}, the cap it reached (the over entry's; else the
   * policy's for the limit's kind, as the widget's mark fills it; else null, and the widget says HOLD or nothing). Only while
   * the guard holds and names the limit, the limit has a reading, and the readings are live or paused: old numbers raise no
   * card (a stale, offline, rate-limited, signed-out or loading status, or the page's lost link, the same test as #screen's
   * is-stale), and paused ones do (DESIGN_NOTES 2.8; Overseer's 3.8). One rule in every look: Gates' widget raises no row
   * while paused (its _dim), and the page, which a pause does not dim, raises the card. A guard block, a list or a policy of
   * another shape is read as the widgets read it: no hold, no entry, no caps. */
  function heldOf(limit) {
    var s = st();
    var guard = s && s.guard && typeof s.guard === "object" ? s.guard : null;
    if (!guard || guard.state !== "holding" || !s.usage || !limit || limit.placeholder || num(limit.percent) === null ||
        S.linkOk === false || (s.status !== "live" && s.status !== "paused")) {
      return null;
    }
    var item = guardOverOf(guard, limit);
    if (!item) {
      return null;
    }
    var policy = guard.policy && typeof guard.policy === "object" ? guard.policy : {};
    var cap = capOf(item.cap);
    return { cap: cap !== null ? cap : capOf(policy[limit.kind === "session" ? "session_cap" : limit.kind === "weekly_all" ? "weekly_cap" : "scoped_cap"]) };
  }

  /* A limit card's severity word in Starbase (#66; DESIGN_NOTES 2.6, 2.13): the widget's word for a warned or critical limit
   * (widget.starbase.<variant>.severity.warning or .critical, else the shared one), shown, so it is .nm-sev without .nm-sr. The
   * card's title row holds it right after the title, where each variant draws it; nothing for a limit at its normal level, or
   * in any other look (their words stay where limitCard and pacingCard put sevWord's). It is the card's own text, read in its
   * place after the title, so it is not in the card's name too (cardName says the meta and the pace chip outside English).
   * held (heldOf): the guard holds on the limit, and the word is the widget's for its row (#128): the cap it reached, its
   * percent with no space as on the row (CAP 95%), or HOLD where the guard names no cap; the card is critical then. */
  function starbaseSevWord(limit, held) {
    if (!starbaseLook() && !overseerLook()) {
      return "";
    }
    var said = overseerLook() ? overseerWord : starbaseWord;          // #80: Overseer's plate says the widget's word (WARNING, CRITICAL)
    var severity = severityOf(limit);
    var word = held ? (held.cap === null ? said("guard.hold") : said("cap.tag", FMT.percent(capDigits(held.cap), { tight: true }))) :
      severity === "critical" ? said("severity.critical") : severity === "warning" ? said("severity.warning") : null;
    return word ? '<span class="nm-sev"' + lineAttrs(word) + ">" + esc(word.text) + "</span>" : "";
  }

  /* The cap a held limit card names in Nostromo, Night City and Gates (#128): the word the look's widget draws after the held
   * row's name, in an element of its own right after the card's title (span.nm-cap, its own text with the line's lang), which
   * each sheet draws as its widget draws it. Nostromo's outlined CAP 95% and Gates' alert Cap 95% badge write the percent as
   * the language does (nostromo._cap_text, gates._cap_badge on the floating widget) and say nothing where the guard names no
   * cap, as their widgets do (the card is critical anyway); Night City's chip writes the bare number, CAP 95, and HOLD with
   * no cap (night_city._chip_word). "" for a card that is not held, and in the looks with a plate (starbaseSevWord). */
  function capTag(held) {
    if (!held || starbaseLook() || overseerLook()) {
      return "";
    }
    var theme = document.documentElement.getAttribute("data-theme");
    var digits = held.cap === null ? null : capDigits(held.cap);
    var word = theme === "night_city"
      ? (digits === null ? tLine("widget.night_city.guard.hold") : tLine("widget.night_city.cap.tag", { number: FMT.number(digits, NO_GROUP) }))
      : digits === null ? null : gatesLook() ? tLine("widget.gates.cap.tag", { percent: FMT.percent(digits) })
        : tLine("widget.nostromo.cap.tag", { percent: FMT.percent(digits) });
    return word ? '<span class="nm-cap"' + lineAttrs(word) + ">" + esc(word.text) + "</span>" : "";
  }

  /* The markup of a figure that is a percent as the locale writes it ("27%", "27 %", Turkish "%27", "--" for none). In Starbase
   * its sign is an element of its own, <small>%</small>, where the locale puts it and with the locale's space left as it is,
   * so a variant can set it smaller and in a colour of its own (#66); its text is the same. Every other look: the text alone. */
  function pctHtml(text) {
    var html = esc(text);
    return starbaseLook() || overseerLook() ? html.replace("%", "<small>%</small>") : html;
  }

  /* The name (aria-label) of an Overview card with a meta: the card's own name, and outside English the meta's whole text with
   * it (overview.card.name), and a limit card's chip word (overview.card.name_chip), which no look cuts since #117. English keeps
   * the card's own name. */
  function cardName(name, meta, chip) {
    var text = lineText(meta);
    if (I18N.language === "en" || !text) {
      return name;
    }
    return chip ? t("overview.card.name_chip", { name: name, meta: text, chip: lineText(chip) }) : t("overview.card.name", { name: name, meta: text });
  }

  /* The sign and the whole points of a pace difference: "+12", "-30". */
  function pacePoints(diff) {
    return (diff >= 0 ? "+" : "") + FMT.number(String(Math.round(diff)), NO_GROUP);
  }

  function limitCard(limit, opts) {
    opts = opts || {};
    var now = Date.now();
    var p = paceOf(limit, now);
    var pct = num(limit.percent) || 0;
    var chip = paceChip(limit, p, !!opts.share);
    var tag = limitTag(limit);
    var facts = [];
    if (opts.share) {
      var share = tLine("limit.fact.share", { percent: fmtPct(opts.share) });
      facts.push("<span" + lineAttrs(share) + ">" + esc(share.text) + "</span>");
    }
    if (p.reset !== null) {
      var resets = tHtmlLine("limit.fact.resets", { time: markup("<b>" + esc(clockText(p.reset)) + "</b>") });
      facts.push("<span" + lineAttrs(resets) + ">" + resets.html + "</span>");
      if (!opts.share) {
        var left = tLine("limit.fact.in", { time: fmtRemain(p.remain, true) });
        facts.push("<span" + lineAttrs(left) + ">" + esc(left.text) + "</span>");
      }
    }
    facts.push('<span class="nm-chip' + chip.cls + '" data-tone="' + chip.tone + '"' + cutAttrs(chip) + ">" + esc(chip.text) + "</span>");
    var diff = p.diff === null ? tLine("limit.diff.no_reset") : PACE_DIFF[chip.code](pacePoints(p.diff));
    var pace = tLine("limit.pace.line", { used: fmtPct(pct), elapsed: p.elapsed === null ? "--" : fmtPct(p.elapsed * 100) });
    var pending = tLine("limit.forecast.more_readings");
    var starbase = starbaseLook() || overseerLook();       // a look that shows its severity word (.nm-sev) says it there
    var held = heldOf(limit);                              // the usage guard holds on it: critical, and it says the cap
    return '<section class="nm-card' + (opts.wide ? " wide" : "") + (held ? " is-crit" : sevClass(limit)) + '" data-limit="' + esc(limit.kind) + '"' +
      (held ? ' data-held=""' : "") + (opts.chosen ? ' data-chosen=""' : "") +
      (I18N.language !== "en" ? ' aria-label="' + esc(cardName(limitTag(limit, true).text, opts.meta, chip)) + '"' : "") + ">" +
      '<div class="nm-card-in">' +
      '<div class="nm-card-t"><span class="nm-tag"' + lineAttrs(tag) + ">" + esc(tag.text) + "</span>" + starbaseSevWord(limit, held) + capTag(held) +
      '<span class="nm-meta-t"' + metaAttrs(opts.meta) + ">" + esc(lineText(opts.meta) || "") + "</span>" + (starbase || held ? "" : sevWord(sevClass(limit))) + "</div>" +
      '<div class="nm-row2"><div class="nm-big">' + pctHtml(fmtPct(pct)) + '</div><div class="nm-facts">' + facts.join("") + "</div></div>" +
      remainHTML(p) +
      '<div class="nm-pace"><span' + lineAttrs(pace) + ">" + esc(pace.text) + "</span><b" + lineAttrs(diff) + ">" + esc(diff.text) + "</b>" +
      (opts.fcPending ? '<span class="fc" data-pending=""' + lineAttrs(pending) + ">" + esc(pending.text) + "</span>" : opts.fc ? '<span class="fc">' + opts.fc + "</span>" : "") + "</div>" +
      '<div class="nm-cells" aria-hidden="true">' + cellsHTML(32, pct) + "</div>" +
      railHTML(p) +
      "</div></section>";
  }

  /* A limit's card before its first reading, or with no limit to show: tag and meta are lines. On the Overview its meta is a
   * card subtitle (metaAttrs, a title in every language); Limits' card ("limits") keeps the markup it had (cutAttrs). */
  function emptyLimitCard(tag, meta, page) {
    var waiting = tLine("overview.limit.waiting");
    return '<section class="nm-card"' + (I18N.language !== "en" ? ' aria-label="' + esc(cardName(tag.text, meta)) + '"' : "") +
      '><div class="nm-card-in"><div class="nm-card-t"><span class="nm-tag"' + lineAttrs(tag) + ">" + esc(tag.text) +
      '</span><span class="nm-meta-t"' + (page === "limits" ? cutAttrs(meta) : metaAttrs(meta)) + ">" + esc(meta.text) + '</span></div><p class="nm-empty"' + lineAttrs(waiting) + ">" +
      esc(waiting.text) + "</p></div></section>";
  }

  // ── Building blocks shared by the pages ─────────────────────────────────────────

  /* A card. o: {key, title | tag, meta (text) or metaHtml (markup, for controls), cls, id, body, label}. key is the card's id
   * (data-card): what the Gates icons and the scripts name it by. The title is its words, for people, and never a key. */
  function card(o) {
    // title, tag, meta and label may be lines (tLine): an English one on another language's page marks its element itself
    var meta = o.metaHtml !== undefined ? o.metaHtml : '<span class="nm-meta-t"' + lineAttrs(o.meta) + ">" + esc(lineText(o.meta) || "") + "</span>";
    var head = o.tag
      ? '<div class="nm-card-t"><span class="nm-tag"' + lineAttrs(o.tag) + ">" + esc(lineText(o.tag)) + "</span>" + meta + sevWord(o.cls) + "</div>"
      : '<div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(o.title) + ">" + esc(lineText(o.title)) + "</h2>" + meta + sevWord(o.cls) + "</div>";
    return '<section class="nm-card' + (o.cls ? " " + o.cls : "") + '"' + (o.id ? ' id="' + o.id + '"' : "") +
      ' aria-label="' + esc(lineText(o.label) || lineText(o.title) || lineText(o.tag) || "") + '" data-card="' + esc(o.key) + '"' +
      (o.ingesting ? ' data-ingesting=""' : "") + '><div class="nm-card-in">' + head + o.body + "</div></section>";
  }

  /* The heading of a page. Its words are the heading's and the sentence's own text, never in a span of their own: the themes'
   * entrances type and decode .nm-h1 and .nm-sub by their own text (nostromo.js, night_city.js). English on another
   * language's page is marked on the element itself. The Overview's sub-tabs (#126) sit between the two while they show
   * (subTabs). The sentence is the page's own on every tab: a sentence of each tab's own, as long as another in one
   * language and not in the next, moved every card when a tab was chosen (the plan's critic, H1); the tab's name, the
   * panel's and each re-counted card's title or note say the window. */
  function pageHead(key) {
    var head = entryOf(HEADINGS, key, "overview")();
    var tabs = key === "overview" ? overviewTabs() : [];
    return '<div class="nm-head"><h1 class="nm-h1"' + lineLangAttr(head.title.lang) + ">" + esc(head.title.text) +
      '<span class="nm-cur" aria-hidden="true"></span></h1>' + subTabs(tabs, tabs.length ? overviewScope() : "all") + '<p class="nm-sub"' +
      lineLangAttr(head.sub.lang) + ">" + esc(head.sub.text) + "</p></div>";
  }

  // ── The Overview's sub-tabs (#126) ──
  // ALL / 5H / 7D / FABLE beside the Overview's title. ALL is the page as it always was. 5H, 7D and the scoped tab (named by its
  // model) re-scope it: the cost, cache and model mix cards count that limit's window, the cost card's chart shows it, and that
  // limit's card is marked chosen (data-chosen). Every limit stays on the page, and WHERE THE WEEK WENT and BURN RATE keep
  // their own windows. Chris's answers on #126 (2026-12-22, 2026-12-23) and the plan's critic decide what each shows.

  /* The window each scope counts, in words: a sub-tab's name ({tab}, {window}) and the cost card's meta. */
  var SCOPE_WINDOW = {
    all: function () { return tLine("overview.tabs.all_window"); },
    session: function () { return tLine("limit.meta.session"); },
    weekly: function () { return tLine("limit.meta.weekly"); },
    scoped: function () { return tLine("overview.tabs.scoped_window"); }
  };

  /* The first scoped limit while it is a weekly limit scoped to a model (the plan's critic, M2): a surface's scope or an unnamed
   * one has no model whose requests the page could count, so it has no tab, and neither has a limit of another kind (a legacy
   * reply's codename window that is not a seven_day_ one keeps its key as its kind). A legacy reply's seven_day_oauth_apps and
   * seven_day_cowork are surfaces (data/usage_api.py's _legacy_window); its other seven_day_<x> windows name a model as the
   * reply gives it (Opus). One tab, for the first, as on the Overview's card and Overseer's header gauge. */
  function scopedTabLimit() {
    var first = scopedLimits()[0];
    return first && first.kind === "weekly_scoped" && first.scope_model && !first.scope_surface && !first.placeholder ? first : null;
  }

  /* The sub-tabs that show, in their order: [{scope, word (a line), window (a line)}]. None (no row, and the page as it always
   * was) before the first state, while no limit is reported (no sign-in) and while this PC has no Claude Code activity
   * (limitsOnly: the cards a tab re-counts would say there is nothing to count in every tab, a tab list whose panel never
   * changes; the plan's critic, M1). Otherwise ALL, 5H while the session limit is reported, 7D while the weekly one is, and
   * the scoped tab (scopedTabLimit), named by its model as the usage API names it, a name; and none when only ALL is left. */
  function overviewTabs() {
    var s = st();
    if (!s || !s.usage || limitsOnly()) {
      return [];
    }
    var tabs = [];
    if (limitOf("session")) {
      tabs.push({ scope: "session", word: tLine("overview.tabs.session") });
    }
    if (limitOf("weekly_all")) {
      tabs.push({ scope: "weekly", word: tLine("overview.tabs.weekly") });
    }
    var scoped = scopedTabLimit();
    if (scoped) {
      tabs.push({ scope: "scoped", word: nameLine(String(scoped.scope_model)) });
    }
    if (!tabs.length) {
      return [];
    }
    return [{ scope: "all", word: tLine("overview.tabs.all") }].concat(tabs).map(function (tab) {
      tab.window = SCOPE_WINDOW[tab.scope]();
      return tab;
    });
  }

  /* The scope the Overview counts: the chosen one while its tab shows, else ALL. A tab that goes (its limit is no longer
   * reported) only shows ALL: the choice is kept, so a gap in the reading does not undo it (the plan's critic, M1). */
  function overviewScope() {
    var pick = S.ui.overviewScope;
    return pick !== "all" && overviewTabs().some(function (tab) { return tab.scope === pick; }) ? pick : "all";
  }

  /* The row of sub-tabs: a tab list (role=tablist, named by overview.tabs.label) of buttons (role=tab), the chosen one .on with
   * aria-selected and the only Tab stop (a roving tabindex), each controlling the Overview's grid (#ov-panel, its tab panel).
   * The row is also .nm-seg, so each look draws its tabs as its own segmented buttons (Chris's answer 2 on #126) and sizes
   * and seats them on the title's line in its sheet (.nm-subtabs). A tab holds its word as its own text, in the page's
   * natural case (a look sets capitals by CSS), with its language's or name's marks on the button itself, and again in
   * data-word (a look may set a hidden copy, as Gates does to keep a tab as wide as its word in semibold); its name says the
   * window it counts ("5H, 5-hour window"), its word first, so the name holds what it shows (WCAG 2.5.3). "" for no tabs. */
  function subTabs(tabs, scope) {
    if (!tabs.length) {
      return "";
    }
    return '<div class="nm-subtabs nm-seg" role="tablist" aria-label="' + esc(t("overview.tabs.label")) + '">' + tabs.map(function (tab) {
      var on = tab.scope === scope;
      return '<button type="button" role="tab" id="ov-tab-' + tab.scope + '" data-scope="' + tab.scope + '" data-fid="ov-tab-' + tab.scope + '"' +
        (on ? ' class="on"' : "") + ' aria-selected="' + (on ? "true" : "false") + '" aria-controls="ov-panel" tabindex="' + (on ? "0" : "-1") + '"' +
        ' aria-label="' + esc(t("overview.tabs.name", { tab: tab.word.text, window: tab.window.text })) + '" data-word="' + esc(tab.word.text) + '"' +
        lineAttrs(tab.word) + ">" + esc(tab.word.text) + "</button>";
    }).join("") + "</div>";
  }

  /* Chooses a sub-tab (a click, Enter or Space, or an arrow key): the page counts its window at once (nothing has to load: the
   * state holds the windows), and the choice is kept with the dashboard's others (#54), as Cost & value's window is. focus: the
   * tab takes the keyboard focus first, so the repaint keeps it there (replaceHtml, by data-fid). */
  function chooseScope(scope, focus) {
    if (OVERVIEW_SCOPES.indexOf(scope) < 0) {
      return;
    }
    var tab = document.getElementById("ov-tab-" + scope);
    if (focus && tab && typeof tab.focus === "function") {
      tab.focus({ preventScroll: true });
    }
    if (S.ui.overviewScope === scope) {
      return;
    }
    S.ui.overviewScope = scope;
    savePrefs("overviewScope");
    renderPage();
  }

  /* The sub-tabs' keys: a row's tab pattern with automatic activation. Left and Right go to the tab before or after it, round
   * the ends, and choose it; Home and End the first and the last. Up and Down are left to scroll the page (the plan's critic,
   * M6). True when the key was the row's. */
  function subTabKey(event) {
    var tab = event && event.target && event.target.closest ? event.target.closest('.nm-subtabs [role="tab"]') : null;
    if (!tab || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) {
      return false;
    }
    var all = Array.prototype.slice.call(tab.parentNode.querySelectorAll('[role="tab"]'));
    var at = all.indexOf(tab);
    var to = event.key === "ArrowRight" ? at + 1 : event.key === "ArrowLeft" ? at - 1 : event.key === "Home" ? 0 :
      event.key === "End" ? all.length - 1 : null;
    if (to === null || at < 0) {
      return false;
    }
    event.preventDefault();
    chooseScope(all[(to + all.length) % all.length].getAttribute("data-scope"), true);
    return true;
  }

  /* A segmented control: options [[value, line]]; label is what a screen reader calls it. The label and each button's words
   * may be lines (tLine): an English button on another language's page is marked on the button. Clicks are handled by the
   * page's one listener. */
  function seg(name, label, options, current) {
    return '<span class="nm-seg" role="group" aria-label="' + esc(lineText(label)) + '">' + options.map(function (o) {
      var on = o[0] === current;
      return '<button type="button" data-seg="' + name + '" data-value="' + esc(o[0]) + '" data-fid="seg-' + name + "-" + esc(o[0]) + '"' +
        (on ? ' class="on"' : "") + ' aria-pressed="' + (on ? "true" : "false") + '"' + lineAttrs(o[1]) + ">" + esc(lineText(o[1])) + "</button>";
    }).join("") + "</span>";
  }

  /* The segments of a code table of lines ([[value, function]], WINDOW_SEG), as seg() takes them. */
  function segLines(table) {
    return table.map(function (o) { return [o[0], o[1]()]; });
  }

  /* A figure's explanation (WHY), as a line; none for a key WHY does not name. */
  function whyLine(key) {
    return Object.prototype.hasOwnProperty.call(WHY, key) ? WHY[key]() : bareLine("");
  }

  /* One figure with its one-line explanation. key picks the text in WHY and makes the ids unique on a page. label, value and
   * o.sub may be lines (tLine, bareLine): each marks its own element, never a span inside it (the value is the element a theme's
   * entrance rolls or types). o: {sub, big, text (a date or a word, in a smaller face), bar (0..100 for a cells bar), cls}. */
  function statTile(key, label, value, o) {
    o = o || {};
    var why = whyLine(key);
    var shown = String(lineText(value));
    return '<div class="nm-stat' + (o.cls ? " " + o.cls : "") + '" role="group" tabindex="0" data-fid="stat-' + key + '" data-tip="' + esc(why.text) +
      '" title="' + esc(why.text) + '" aria-labelledby="stat-k-' + key + '" aria-describedby="why-' + key + '">' +
      '<div class="nm-stat-k" id="stat-k-' + key + '"' + lineAttrs(label) + ">" + esc(lineText(label)) + "</div>" +
      '<div class="nm-stat-v' + (o.big ? " is-big" : "") + (o.text ? " is-text" : "") + '" style="--n:' + shown.length + '"' + lineAttrs(value) + ">" + esc(shown) + "</div>" +
      (lineText(o.sub) ? '<div class="nm-stat-s"' + lineAttrs(o.sub) + ">" + esc(lineText(o.sub)) + "</div>" : "") +
      (o.bar !== undefined && o.bar !== null ? '<div class="nm-cells" aria-hidden="true">' + cellsHTML(20, o.bar) + "</div>" : "") +
      '<span class="nm-why nm-sr" id="why-' + key + '"' + lineAttrs(why) + ">" + esc(why.text) + "</span></div>";
  }

  /* A chart that is drawn after the page is in the DOM, at the width of the place it sits in.
   * build(width) returns the SVG; key is whatever the picture depends on (it decides when to redraw). The id is the card's
   * key and the chart's number in it, so the same card has the same markup on every render and is not replaced for nothing.
   * pending marks a chart drawn from placeholder data (its frame and nothing else; see the placeholder rules above). sizes
   * (optional) names what the chart takes from its host, { name: [custom property, default px] }: build(width, sizes) gets
   * each as chartSizes reads it there. */
  function chartHost(build, key, cls, pending, sizes) {
    var id = S.chartCard + ":" + (++S.chartN);
    var digest = hashText(JSON.stringify(key));
    S.nextCharts[id] = { build: build, digest: digest, sizes: sizes || null };
    return '<div class="nm-chart-host' + (cls ? " " + cls : "") + '" data-chart="' + esc(id) + '" data-d="' + digest + '"' + (pending ? ' data-pending=""' : "") + "></div>";
  }

  /* Draws each chart of the page at its host's width, unless it is drawn so already. fontsCame: a web font of the look has
   * loaded since, and a chart sizes its label columns by its words as measured when it was drawn (charts.js' textWidth), so
   * every chart is built once more and one that comes out otherwise takes the other's place (#108). */
  function hydrateCharts(main, fontsCame) {
    if (!CHARTS) {
      return;
    }
    var pips = CHARTS.refresh();
    var hosts = main.querySelectorAll("[data-chart]");
    for (var i = 0; i < hosts.length; i++) {
      var host = hosts[i];
      var spec = S.charts[host.getAttribute("data-chart")];
      var width = Math.floor(host.clientWidth);
      if (!spec || width < 40) {
        continue;
      }
      var sizes = chartSizes(host, spec.sizes);
      var key = width + "|" + spec.digest + "|" + (pips ? "p" : "s") + sizes.key;
      if (host.__built === key && !fontsCame) {
        continue;
      }
      try {
        var drawn = spec.build(width, sizes.values);
        if (host.__built !== key || host.__drawn !== drawn) {
          host.innerHTML = drawn;
        }
        host.__built = key;
        host.__drawn = drawn;
      } catch (e) {
        host.__built = key;
        host.__drawn = null;
        host.innerHTML = '<p class="nm-error" role="status">' + tHtml("stats.chart_failed") + "</p>";
        if (window.console && console.error) {
          console.error("chart failed", e);
        }
      }
    }
  }

  /* What a chart takes from its host (chartHost's sizes): each custom property as the host's computed style has it, the way
   * charts.js reads --chart-pips from the page, a plain length in px ("180px" or "180"); one a look does not set, or that is
   * not a length of 0 or more, is the chart's default (and so is each without a host). key says them all, so a chart whose sizes
   * change (a variant's sheet, a window that crosses a width the sheet sizes by) is drawn again. */
  function chartSizes(host, sizes) {
    var out = { values: {}, key: "" };
    if (!sizes) {
      return out;
    }
    var style = null;
    try {
      style = host ? window.getComputedStyle(host) : null;
    } catch (e) {
      style = null;
    }
    Object.keys(sizes).forEach(function (name) {
      var raw = style ? String(style.getPropertyValue(sizes[name][0]) || "").trim() : "";
      var px = /^\d+(?:\.\d+)?(?:px)?$/.test(raw) ? parseFloat(raw) : NaN;
      out.values[name] = isFinite(px) ? px : sizes[name][1];
      out.key += "|" + out.values[name];
    });
    return out;
  }

  /* The line under the heading when the link is not live. No sign-in and an expired one are the two states only the user can fix,
   * so they get the help panel (signInHelp); the rest stay a plain line. */
  function statusBanner() {
    var s = st();
    if (!s || s.status === "live") {
      return "";
    }
    var line = linkLine(s.status);
    if (needsSignIn(s)) {
      return signInHelp(s, line);
    }
    var detail = detailHtml(s);
    return '<div class="nm-msg" role="status"><b' + lineLangAttr(line.lang) + ">" + esc(line.text) + "</b>" +
      (detail ? detail.html : esc(s.status_detail || "")) + "</div>";
  }

  // ── The status detail (#90, #102) ───────────────────────────────────────────────
  // The usage API's status in words, under each page's heading and in the sign-in help: Python's English (status_detail) on an
  // English page; elsewhere the detail's code in the catalog's words when it is the detail of the state's status (#90's pairs:
  // data/usage_api.py, data/service.py), else that English as it came.
  var DETAIL_STATUS = { loading: "loading", paused: "paused", expired: "stale", refused: "stale", rate_limited: "rate_limited",
    offline: "offline" };
  // The words of each detail, one literal key a line.
  var DETAIL_WORDS = {
    loading: function () { return tHtml("status.detail.loading"); },
    paused: function () { return tHtml("status.detail.paused"); },
    expired: function () { return tHtml("status.detail.expired", { product: claudeName(CLAUDE_CODE) }); },
    refused: function (v) {
      return v.advice === "login" ? tHtml("status.detail.refused_login", { http: String(v.http), product: claudeName(CLAUDE_CODE),
        command: tPath(LOGIN_COMMAND) }) : v.advice === "renew" ? tHtml("status.detail.refused_renew", { http: String(v.http),
        product: claudeName(CLAUDE_CODE) }) : null;
    },
    rate_limited: function (v) {
      return v.next_try ? tHtml("status.detail.rate_limited_next", { clock: detailClock(v.next_try) }) : tHtml("status.detail.rate_limited");
    },
    offline: function (v) {
      var reason = Object.prototype.hasOwnProperty.call(DETAIL_REASONS, v.reason) ? markup(DETAIL_REASONS[v.reason](v)) : null;
      return !reason ? null : v.next_try ? tHtml("status.detail.offline_next", { reason: reason, clock: detailClock(v.next_try) }) :
        tHtml("status.detail.offline", { reason: reason });
    }
  };
  // An offline detail's reasons, one literal key a line.
  var DETAIL_REASONS = {
    timed_out: function () { return tHtml("status.detail.reason.timed_out"); },
    network_error: function () { return tHtml("status.detail.reason.network_error"); },
    bad_response: function () { return tHtml("status.detail.reason.bad_response"); },
    unexpected_response: function () { return tHtml("status.detail.reason.unexpected_response"); },
    unexpected_error: function () { return tHtml("status.detail.reason.unexpected_error"); },
    http: function (v) { return tHtml("status.detail.reason.http", { http: String(v.http) }); }
  };

  /* The next try's clock, which the data layer gives as the monitor's local HH:MM:SS, as the page's language writes a time of
   * day (FMT.clock); as written when it is not one. */
  function detailClock(text) {
    var m = /^(\d{1,2}):(\d{2}):(\d{2})$/.exec(String(text));
    if (!m) {
      return String(text);
    }
    var at = new Date(Date.now());
    at.setHours(+m[1], +m[2], +m[3], 0);
    return FMT.clock(at.getTime());
  }

  /* A state's detail in the page's words, as markup, or null (an English page, a detail of another status, one the page cannot
   * word): the readers then show status_detail as before. */
  function detailHtml(s) {
    var d = s && s.detail;
    if (I18N.language === "en" || !d || typeof d !== "object" || !Object.prototype.hasOwnProperty.call(DETAIL_WORDS, d.code) ||
        DETAIL_STATUS[d.code] !== s.status) {
      return null;
    }
    var html = DETAIL_WORDS[d.code](d.values && typeof d.values === "object" ? d.values : {});
    return html === null ? null : markup(html);
  }

  function hazardBand(sev) {
    return '<div class="nm-hazard' + (sev === "critical" ? "" : " is-off") + '" aria-hidden="true"></div>';
  }

  var RATIO_CELLS_MAX = 24;

  /* Months of the plan one cell stands for: 1 up to 24 months, then as many as keep the bar within 24 cells, so it
   * still grows with the number (30.5 months is 16 cells of 2 months, not 24 full cells of 1). */
  function ratioScale(ratio) {
    var r = num(ratio);
    return r === null || r <= RATIO_CELLS_MAX ? 1 : Math.ceil(r / RATIO_CELLS_MAX);
  }

  /* The caption under the bar: what one cell is, as plain text (the Cost & value page escapes it) and the language it came
   * from: { text, lang }. The plan's name goes in as written. */
  function ratioNoteLine(ratio, planName) {
    var step = ratioScale(ratio);
    var count = FMT.number(String(step), NO_GROUP);
    return planName
      ? { text: tPlural("ratio.note", step, { count: count, plan: planName }), lang: tLang("ratio.note") }
      : { text: tPlural("ratio.note_unnamed", step, { count: count }), lang: tLang("ratio.note_unnamed") };
  }

  function ratioNote(ratio, planName) {
    return ratioNoteLine(ratio, planName).text;
  }

  /* cells: a length for the row when the multiple is not known yet (an empty track of that many cells). */
  function ratioCells(ratio, label, cells) {
    var step = ratioScale(ratio);
    var units = Math.max(num(ratio) || 0, 0) / step;
    var whole = Math.floor(units);
    var frac = units - whole;
    var n = cells ? clamp(cells, 1, RATIO_CELLS_MAX) : clamp(Math.ceil(units), 1, RATIO_CELLS_MAX);
    var out = "";
    for (var k = 0; k < n; k++) {
      if (k < whole) {
        out += '<i class="on"></i>';
      } else if (k === whole && frac > 0.02) {
        out += '<i class="part" style="--f:' + Math.round(frac * 100) + '%"></i>';
      } else {
        out += "<i></i>";
      }
    }
    var named = step > 1 ? tPlural("ratio.scaled", step, { label: label, count: FMT.number(String(step), NO_GROUP) }) : label;
    return '<div class="nm-ratio" role="img" aria-label="' + esc(named) + '">' + out + "</div>";
  }

  /* A row of cells with a label and a value: the model mix and the pace meter use it. The label may be a line (tLine, nameLine):
   * it is the label's own text, which Nostromo's entrance types. */
  function mixRow(label, percent, valueText, title) {
    return '<div class="nm-mrow"><span class="k"' + (title ? ' title="' + esc(title) + '"' : "") + lineAttrs(label) + ">" + esc(lineText(label)) +
      '</span><div class="nm-cells" aria-hidden="true">' + cellsHTML(20, percent) + '</div><span class="v">' + esc(valueText) + "</span></div>";
  }

  // ── Placeholders: the shape of what has not arrived yet ─────────────────────────

  /* A page opens as a full set of cards. Where a report (or the monitor's state) has not arrived, the card is built from the
   * data below, which has the shape of the real thing and nothing in it: every label, frame and track is there, every figure is
   * zero. The card is then marked data-state="pending" and its figures, bars and charts data-pending (see markCard), so they are
   * invisible until the real numbers replace them in place. The counts of rows are what a typical account has. */

  function blankRows(n, make) {
    var out = [];
    for (var i = 0; i < n; i++) {
      out.push(make(i));
    }
    return out;
  }

  /* Now, held still for a minute: a placeholder's markup must be the same on every render until the data replaces it. */
  function stillNow() {
    var now = Date.now();
    return now - now % 60000;
  }

  /* The limits, the surface split and the credits as the monitor will send them. Their labels are the identity strings the
   * data layer gives (identity.py), which English shows; placeholder marks them, so another language names the scoped one
   * "Scoped" (limitTag) and not after its stand-in scope. */
  function skelUsage() {
    var now = stillNow();
    function limit(kind, label, seconds, scope) {
      return {
        kind: kind, label: label, percent: 0, severity: "normal", window_seconds: seconds,
        resets_at: new Date(now + seconds * 500).toISOString(), scope_model: scope || null,
        allowance_pct: scope ? 50 : null, used_pct_of_weekly: scope ? 0 : null, placeholder: true
      };
    }
    return {
      skeleton: true,
      limits: [limit("session", "SESSION", 18000), limit("weekly_all", "WEEKLY", 604800), limit("weekly_scoped", "SCOPED", 604800, "-")],
      breakdown: blankRows(3, function () { return { key: "", name: "", percent: 0 }; }),
      spend: null
    };
  }

  function skelWindow() {
    return {
      start: null, end: null, requests: 0, tokens: { input: 0, output: 0, cache_read: 0, cache_write: 0, thinking: 0, total: 0 },
      cost_usd: 0, nocache_cost_usd: 0, unpriced_requests: 0
    };
  }

  function skelBreakdown(n) {
    return blankRows(n, function () { return { model: "", project: "", folder: "", name: "", requests: 0, tokens: 0, cost_usd: 0, share: 0 }; });
  }

  /* The first of this month (offset 0) or of the next (1), as an ISO time: a placeholder billing cycle with the width of a real one. */
  function monthEdge(offset) {
    var d = new Date(stillNow());
    d.setDate(1);
    d.setHours(0, 0, 0, 0);
    d.setMonth(d.getMonth() + offset);
    return d.toISOString();
  }

  /* The cost report of any window. */
  function skelCost() {
    var windows = {};
    WINDOW_ORDER.forEach(function (name) { windows[name] = skelWindow(); });
    function thread() {
      // A typical request count, not zero: the tile's "97% · 2,670 requests" wraps in a narrow tile, and "0% · 0 requests" did
      // not, so the Main and subagents card grew a line when the report landed. The placeholder text is never shown.
      return { requests: 88888, tokens: 0, cost_usd: 0 };
    }
    return {
      skeleton: true, basis: BASIS, windows: windows,
      plan: { name: "", subscription_type: "", rate_limit_tier: "", price_usd: 100, price_source: "detected" },
      value: { cycle_start: monthEdge(0), cycle_end: monthEdge(1), cycle_cost_usd: 0, multiplier: 0, projected_cycle_cost_usd: 0 },
      monthly: blankRows(13, function () { return { month: "", requests: 0, tokens: 0, cost_usd: 0, multiplier: null }; }),
      breakdowns: {
        window: "cycle", by_model: skelBreakdown(4), by_project: skelBreakdown(6), by_folder: skelBreakdown(8),
        by_thread: { main: thread(), subagent: thread() }, haiku: { main: thread(), subagent: thread() }, fast: { requests: 0, cost_usd: 0 }
      },
      top_sessions_week: blankRows(5, function () {
        return { title: "", project: "", project_name: "", cost_usd: 0, requests: 0, models: [], prs: 0, subagent_cost_usd: 0 };
      }),
      spend: null
    };
  }

  function skelEfficiency() {
    return {
      skeleton: true, start: null, end: null, basis: BASIS,
      cache: { hit_rate: 0, fresh_input_tokens: 1, read_tokens: 0, write_tokens: 0, write_5m_tokens: 0, write_1h_tokens: 0, cost_usd: 0, nocache_cost_usd: 0, saved_usd: 0 },
      thinking: { thinking_tokens: 0, output_tokens: 0, share: 0 },
      context: { requests: 0, avg: 347400, p50: 337600, p95: 626100, max: 636800 },      // typical sizes, so the tiles are as tall as real ones
      compactions: { count: 0, auto: 0, manual: 0, per_active_day: null, avg_pre_tokens: null },
      active_days: 0,
      tools: {
        total: 0, errors: 0, error_rate: 0,
        builtin: blankRows(9, function () { return { name: "", count: 0 }; }),
        mcp: blankRows(2, function () { return { server: "", count: 0, tools: 0 }; })
      },
      productivity: { lines_added: 0, lines_removed: 0, files_created: 0, commits: 0, pushes: 0, prs: 0, cost_per_pr_usd: null, cost_per_100_lines_usd: null },
      effort: blankRows(4, function () { return { effort: "", requests: 0, cost_usd: 0 }; }),
      api_errors: 0, web: { searches: 0, fetches: 0 }
    };
  }

  /* n consecutive local days ending today, zero-filled. */
  function skelDays(n) {
    var out = [];
    var d = new Date(stillNow());
    d.setHours(0, 0, 0, 0);
    d.setDate(d.getDate() - (n - 1));
    for (var i = 0; i < n; i++) {
      out.push({ date: ymdOf(d), requests: 0, tokens: 0, output_tokens: 0, cost_usd: 0 });
      d.setDate(d.getDate() + 1);
    }
    return out;
  }

  function skelHistory() {
    var grid = function () { return blankRows(7, function () { return blankRows(24, function () { return 0; }); }); };
    var days = skelDays(371);
    return {
      skeleton: true, tz: "", days: days, hour_weekday: { requests: grid(), cost_usd: grid() },
      streaks: { current_days: 9, longest_days: 26, longest_start: "2026-05-20", longest_end: "2026-08-26" },   // two Wednesdays: the widest text a range has
      busiest_day: { date: days[days.length - 1].date, cost_usd: 0, tokens: 0 }, first_use: new Date(stillNow()).toISOString(), active_days: 0,
      odometer: { total_tokens: 0, output_tokens: 0, requests: 0, cost_usd: 0, comparisons: [] }
    };
  }

  /* The pacing block of a limit, before the pacing report has said anything about it. */
  function skelPacingBlock(limit) {
    var seconds = windowSeconds(limit);
    var reset = parseTime(limit.resets_at);
    var now = stillNow();
    return {
      skeleton: true, percent: num(limit.percent) || 0, resets_at: limit.resets_at || null,
      window_start: reset === null ? null : new Date(reset - seconds * 1000).toISOString(),
      slope_pct_per_hour: 8, projected_limit_at: null, verdict: "UNKNOWN", points: [],
      elapsed_pct: reset === null ? null : clamp((now - (reset - seconds * 1000)) / (seconds * 10), 0, 100),
      pace_delta_pp: -55.7, daily_budget_pct: 33.3, even_daily_pct: 100 / 7, projected_end_pct: 33.3
    };
  }

  // ── Parts of a page: cards that fill in place ───────────────────────────────────

  /* A page is a list of parts: the heading, the banners and the cards. Each has a key; the next render of the page is laid
   * over what is on screen part by part (paint), so a card whose markup has not changed is not touched, and a card whose
   * numbers have just arrived keeps its place and its frame and only gets new contents. A card says how it is doing in
   * data-state ("pending": its numbers have not arrived, "ready", "error": its report failed) and which reports it draws
   * from in data-needs (the keys of S.stats). The markup contract at the top of this file lists what the theme and the
   * motion layer can rely on. */

  function part(key, html, state) {
    return { key: key, html: html, state: state || "static", card: false, needs: [] };
  }

  /* A card (or anything that fills in like one): built under its key, tagged, and in place of its numbers shows the problem
   * when its report failed. needs: the stat entries it draws from. none: a line to show in place of its contents when there is
   * nothing for it to count (a PC with no Claude Code activity; the card is ready, it needs no report). */
  function cardPart(key, state, needs, build, none) {
    S.chartCard = key;
    S.chartN = 0;
    var html = build();
    if (state === "error") {
      var failed = needs.filter(function (e) { return !e.data && e.error; })[0];
      html = errorSwap(html, failed ? statProblemShort(failed) : markup(tHtml("stats.short.none")));
    } else if (none) {
      html = emptySwap(html, none);
    }
    var p = part(key, tagCard(html, key, state, needs), state);
    p.card = true;
    p.needs = needs;
    return p;
  }

  function tagCard(html, key, state, needs) {
    var attrs = ' data-card="' + esc(key) + '" data-state="' + state + '"' +
      (needs.length ? ' data-needs="' + esc(needs.map(function (e) { return e.key; }).join(" ")) + '"' : "") +
      (state === "pending" ? ' aria-busy="true"' : "");
    return html.replace(/^<(\w+)([^>]*)>/, function (all, tag, rest) {
      return "<" + tag + rest.replace(/\sdata-card="[^"]*"/, "") + attrs + ">";
    });
  }

  /* The card as it is with one line in the place of its contents: the same frame and title. */
  function cardSwap(html, line) {
    var open = /^<section\b[^>]*>/.exec(html);
    var head = /<div class="nm-card-t[^"]*">[\s\S]*?<\/div>/.exec(html);
    if (!open || !head) {
      return html;
    }
    return open[0] + '<div class="nm-card-in">' + head[0] + line + "</div></section>";
  }

  /* ... with the problem, when the card's report failed. message: plain text, or markup this file built (a catalog line). */
  function errorSwap(html, message) {
    return cardSwap(html, '<p class="nm-error" role="status">' + htmlOf(message) + "</p>");
  }

  /* ... with what it would have counted, when there is nothing to count. message: as errorSwap's. */
  function emptySwap(html, message) {
    return cardSwap(html, '<p class="nm-empty">' + htmlOf(message) + "</p>");
  }

  var FIGURES = ".nm-big, .nm-stat-v, .nm-stat-s, .nm-mrow .v, .nm-kv b, .nm-facts > span, .nm-pace > span, .nm-pace > b, .nm-pace > .fc, " +
    ".nm-story, .nm-table td.r, .nm-table td.nm-trunc, .nm-odo-facts b, .nm-cmp-n, .nm-toolbar-n";
  var BARS = ".nm-cells, .nm-ratio";
  var CHARTS_SEL = ".nm-chart-host, .mon-spark, .mon-stack, .nm-odo";

  function textOf(el) {
    return String(el.textContent || "").replace(/\s+/g, " ").trim();
  }

  /* How full a bar of cells is, 0 to 100. */
  function barFill(bar) {
    var cells = bar.children;
    var lit = 0;
    for (var i = 0; i < cells.length; i++) {
      var cls = cells[i].className;
      if (cls === "on") {
        lit += 1;
      } else if (cls === "part") {
        lit += (parseFloat(cells[i].style.getPropertyValue("--f")) || 0) / 100;
      }
    }
    return cells.length ? Math.round(lit / cells.length * 1000) / 10 : 0;
  }

  /* Puts the marks on a card the theme and the motion layer read. A card that waits for its numbers has every figure, bar
   * and chart in it marked data-pending (aria-hidden, since there is nothing to read yet); a card with its numbers has
   * every figure marked with its final text (data-final) and every bar with its fill (data-fill, 0 to 100). */
  function markCard(el) {
    var pending = el.getAttribute("data-state") === "pending";
    var figures = el.querySelectorAll(FIGURES);
    var bars = el.querySelectorAll(BARS);
    var charts = el.querySelectorAll(CHARTS_SEL);
    var i;
    for (i = 0; i < figures.length; i++) {
      if (pending) {
        figures[i].setAttribute("data-pending", "");
      } else if (!figures[i].hasAttribute("data-pending")) {
        figures[i].setAttribute("data-final", textOf(figures[i]));
      }
    }
    for (i = 0; i < bars.length; i++) {
      if (pending) {
        bars[i].setAttribute("data-pending", "");
      } else if (!bars[i].hasAttribute("data-pending")) {
        bars[i].setAttribute("data-fill", String(barFill(bars[i])));
      }
    }
    for (i = 0; i < charts.length; i++) {
      if (pending) {
        charts[i].setAttribute("data-pending", "");
      }
    }
    var marked = el.querySelectorAll("[data-pending]");
    for (i = 0; i < marked.length; i++) {
      marked[i].setAttribute("aria-hidden", "true");
    }
  }

  /* What a card shows now, to tell afterwards which of its figures and bars changed. */
  function snapshotCard(el) {
    var figures = el.querySelectorAll(FIGURES);
    var bars = el.querySelectorAll(BARS);
    var out = { figures: [], bars: [], pending: el.querySelectorAll("[data-pending]").length };
    var i;
    for (i = 0; i < figures.length; i++) {
      out.figures.push(figures[i].hasAttribute("data-pending") ? null : textOf(figures[i]));
    }
    for (i = 0; i < bars.length; i++) {
      out.bars.push(bars[i].hasAttribute("data-pending") ? null : bars[i].getAttribute("data-fill"));
    }
    return out;
  }

  /* Marks the figures and bars that differ from the snapshot data-fresh, and says how many there are. A figure or bar that
   * was a placeholder is fresh; one that shows what it showed before is not, so it is not animated again. */
  function markFresh(el, before) {
    var figures = el.querySelectorAll(FIGURES);
    var bars = el.querySelectorAll(BARS);
    var fresh = 0;
    var i;
    for (i = 0; i < figures.length; i++) {
      if (!figures[i].hasAttribute("data-pending") && before.figures[i] !== textOf(figures[i])) {
        figures[i].setAttribute("data-fresh", "");
        fresh++;
      }
    }
    for (i = 0; i < bars.length; i++) {
      if (!bars[i].hasAttribute("data-pending") && before.bars[i] !== bars[i].getAttribute("data-fill")) {
        bars[i].setAttribute("data-fresh", "");
        fresh++;
      }
    }
    return fresh;
  }

  function parsePart(html) {
    var box = document.createElement("template");
    box.innerHTML = html;
    return box.content.firstElementChild;
  }

  /* Makes the attributes of el those of fresh, except the ones other code owns: the inline style and the data-fx marks of the
   * motion layer, the updating cue (syncUpdating) and any fx- class. */
  function patchShell(el, fresh) {
    var want = {};
    var i;
    for (i = 0; i < fresh.attributes.length; i++) {
      want[fresh.attributes[i].name] = fresh.attributes[i].value;
    }
    var kept = String(el.className || "").split(/\s+/).filter(function (c) { return /^fx-/.test(c); });
    want["class"] = (want["class"] ? want["class"] + " " : "") + kept.join(" ");
    for (i = el.attributes.length - 1; i >= 0; i--) {
      var name = el.attributes[i].name;
      if (!(name in want) && !/^(style|data-fx|data-updating)/.test(name)) {
        el.removeAttribute(name);
      }
    }
    Object.keys(want).forEach(function (name) {
      var value = String(want[name]).trim();
      if (el.getAttribute(name) !== value) {
        el.setAttribute(name, value);
      }
    });
  }

  function placeAfter(container, el, prev) {
    var next = prev ? prev.nextSibling : container.firstChild;
    if (next !== el) {
      container.insertBefore(el, next);
    }
  }

  /* Lays parts over the children of container: a part that is not there yet is added, one whose markup changed gets its
   * contents replaced (its frame stays, with whatever the motion layer put on it), one that is the same is left alone, and a
   * child that is no longer a part goes. ctx collects what changed, for the hooks. */
  function reconcile(container, parts, ctx, force) {
    var olds = {};
    var i;
    for (i = 0; i < container.children.length; i++) {
      if (container.children[i].__key) {
        olds[container.children[i].__key] = container.children[i];
      }
    }
    var prev = null;
    parts.forEach(function (p) {
      var el = olds[p.key];
      delete olds[p.key];
      if (p.grid) {
        if (!el) {
          el = document.createElement("div");
          el.__key = p.key;
        }
        if (el.className !== p.cls) {
          el.className = p.cls;
        }
        gridAttrs(el, p.attrs);
        placeAfter(container, el, prev);
        reconcile(el, p.parts, ctx, force);
      } else if (!el) {
        el = parsePart(p.html);
        el.__key = p.key;
        el.__src = p.html;
        placeAfter(container, el, prev);
        if (p.card) {
          markCard(el);
          ctx.added.push({ el: el, key: p.key, state: p.state });
        }
      } else {
        if (el.__src !== p.html || force) {
          patchPart(el, p, ctx);
        }
        placeAfter(container, el, prev);
      }
      prev = el;
    });
    Object.keys(olds).forEach(function (k) {
      container.removeChild(olds[k]);
    });
  }

  function patchPart(el, p, ctx) {
    var fresh = parsePart(p.html);
    var from = el.getAttribute("data-state");
    var before = p.card ? snapshotCard(el) : null;
    if (S.tipApi && (el.matches(":hover") || el.contains(document.activeElement))) {
      S.tipApi.hide();
    }
    patchShell(el, fresh);
    replaceHtml(el, fresh.innerHTML);
    el.__src = p.html;
    if (!p.card) {
      return;
    }
    markCard(el);
    var freshCount = markFresh(el, before);
    var left = el.querySelectorAll("[data-pending]").length;
    if (freshCount || left !== before.pending || from !== p.state) {
      ctx.updated.push({
        el: el, key: p.key, from: from, to: p.state, fresh: freshCount,
        first: before.pending > left || (from === "pending" && p.state !== "pending")
      });
    }
  }

  // The attributes a page's grid may carry (#126: the Overview's grid is its sub-tabs' panel while they show).
  var GRID_ATTRS = ["id", "role", "aria-labelledby"];

  /* Gives the grid the attributes its page asks for (attrs: {name: value}) and takes the others of GRID_ATTRS off, so a page
   * that has no sub-tabs, or no longer has them, leaves no panel behind. */
  function gridAttrs(el, attrs) {
    GRID_ATTRS.forEach(function (name) {
      var value = attrs && Object.prototype.hasOwnProperty.call(attrs, name) ? String(attrs[name]) : null;
      if (value === null) {
        if (el.getAttribute(name) !== null) {
          el.removeAttribute(name);
        }
      } else if (el.getAttribute(name) !== value) {
        el.setAttribute(name, value);
      }
    });
  }

  /* Draws a page model on #main. force replaces every part's contents whatever changed (a new theme). */
  function paint(main, model, force) {
    var ctx = { updated: [], added: [] };
    var parts = model.top.filter(function (p) { return p.html; });
    parts.push({ key: "grid", grid: true, cls: model.cls, attrs: model.grid || null, parts: model.cards });
    reconcile(main, parts, ctx, force);
    return ctx;
  }

  function dispatch(target, name, detail) {
    try {
      target.dispatchEvent(new window.CustomEvent(name, { bubbles: true, detail: detail }));
    } catch (e) {
      /* an engine without CustomEvent: the theme's own hooks have already run */
    }
  }

  function guarded(label, fn) {
    try {
      fn();
    } catch (e) {
      if (window.console && console.error) {
        console.error(label + " failed", e);
      }
    }
  }

  /* Tells the theme and the motion layer what a paint did: for every card whose numbers arrived (or changed), the theme's
   * arrive(card, info) and a mon:card-data event on the card; for the page, a mon:page-rendered event on #main. */
  function announce(main, key, opened, ctx) {
    var fx = themeFx();
    var reduced = reduceMotion();
    var entering = main.classList.contains("fx-run");
    ctx.updated.forEach(function (u) {
      var info = { page: key, card: u.key, first: u.first, from: u.from, to: u.to, fresh: u.fresh, entering: entering, reduced: reduced };
      if (fx && typeof fx.arrive === "function" && !reduced) {
        guarded("arrive", function () { fx.arrive(u.el, info); });
      }
      dispatch(u.el, "mon:card-data", info);
    });
    dispatch(main, "mon:page-rendered", {
      page: key, opened: opened, reduced: reduced,
      updated: ctx.updated.map(function (u) { return u.key; }), added: ctx.added.map(function (a) { return a.key; })
    });
  }

  // ── The theme's motion hooks ────────────────────────────────────────────────────

  function themeFx() {
    var t = S.lastTheme;
    return t && window.USAGE_MONITOR_THEME_FX ? window.USAGE_MONITOR_THEME_FX[t.id] : null;
  }

  /* The theme's own stylesheet AND script are in. Changing the link's href does not clear link.sheet (Chromium keeps the old
   * sheet there until the new one is in), so the sheet's URL says whose CSS it is. loadThemeScript() leaves "loading" in
   * S.loadedScripts[id] until the script has run. */
  function themeReady() {
    var t = S.lastTheme;
    var link = document.getElementById("theme-css");
    var sheet = link && link.sheet;
    return !!(t && sheet && sheet.href && sheet.href.indexOf("/themes/" + encodeURIComponent(t.id) + ".css") >= 0 &&
      S.loadedScripts[t.id] !== "loading");
  }

  /* The page is due an entrance: the first page, a page change, a theme change. */
  function wantEnter() {
    S.enterPending = true;
  }

  /* The entrance plays when it is due, the monitor has answered, the theme's files are in and the window is shown. It does not
   * wait for the reports: a page is made of placeholders from the first frame, and each card's numbers arrive in place later
   * (the theme's arrive hook). Every "not yet" returns with the flag still set, so the next render, the script's load or the
   * window being shown asks again; every "never" clears it, so a stale flag cannot play an entrance out of the blue.
   * The first entrance decided here opens the dashboard, and so does one parked under an opening (FX.boot.active: it plays at the
   * hand-over); with either, Overseer's needles rise (#127, overseerRise). The first is counted even when none plays (reduced
   * motion), so a later page switch never counts as the opening. */
  function playEnterIfDue(main, key) {
    if (!S.enterPending || !S.data || !themeReady() || document.visibilityState === "hidden") {
      return;
    }
    S.enterPending = false;
    var opening = !S.entered;
    S.entered = true;
    var fx = themeFx();
    if (!fx || typeof fx.enter !== "function" || reduceMotion()) {
      return;
    }
    var boot = window.USAGE_MONITOR_FX && window.USAGE_MONITOR_FX.boot;
    var parked = !!(boot && boot.active);
    guarded("enter", function () { fx.enter(main, key); });
    if (opening || parked) {
      overseerRise(parked);
    }
  }

  /* Finishes whatever the theme's motion is doing to the page. */
  function cancelFx(main) {
    var fx = themeFx();
    if (main && fx && typeof fx.cancel === "function") {
      guarded("cancel", function () { fx.cancel(main); });
    }
  }

  // ── A PC with no Claude Code activity (#28) ─────────────────────────────────────

  /* True when the monitor has finished reading this PC's Claude Code records and found none: the all-time window holds no request,
   * and an ingest is done (not running, and it has taken a time) with nothing it could not read (a file it could not read may hold
   * requests). Someone who uses Claude on the web or in the app has none, and the pages that count records would be cards full of
   * zeros. It is never decided before a state has arrived or while the first ingest still runs (the windows read zero then because
   * nothing is counted yet). Once decided it holds through the ingests that
   * follow (one runs every minute, and the state says "running" while it does) and ends when a request is counted. */
  function limitsOnly() {
    var s = st();
    var all = windowOf("all");
    var requests = all && all.totals ? num(all.totals.requests) : null;
    if (!s || !s.ingest || requests === null) {
      return S.noActivity;
    }
    if (requests > 0) {
      S.noActivity = false;
    } else if (!s.ingest.running && num(s.ingest.last_duration_s) !== null && !s.ingest.last_error) {
      S.noActivity = true;
    }
    return S.noActivity;
  }

  /* Cost & value, Efficiency and History on such a PC: one card that says why there is nothing, in place of cards full of zeros. */
  function noActivityPage(key) {
    var cards = [cardPart("none", "ready", [], function () {
      // the product's name plain in the title, which a theme's entrance types (no span inside it)
      return card({ key: "none", title: tLine("stats.no_activity.title", { product: CLAUDE_CODE }), cls: "wide",
        body: '<p class="nm-lede">' + tHtml("stats.no_activity.why", { product: nameInLine(CLAUDE_CODE) }) + "</p>" });
    })];
    return pageModel(key, "nm-pgrid", cards);
  }

  // ── Overview ────────────────────────────────────────────────────────────────────

  /* The plan the sign-in detected, with the price the plan costs (never the override). */
  function planFromState() {
    var s = st();
    return s && s.plan ? { name: s.plan.name, price: num(s.plan.monthly_price_usd) } : { name: "", price: null };
  }

  /* The price the cost reports divide by: the override when the user set one, else the detected price. */
  function effectivePlanPrice() {
    var override = num(S.settings && S.settings.plan_price_override);
    return override !== null ? override : planFromState().price;
  }

  function topModels(month, count) {
    var rows = month && month.by_model ? Object.keys(month.by_model).map(function (id) {
      return { id: id, cost: num(month.by_model[id].cost_usd) || 0, tokens: num(month.by_model[id].total_tokens) || 0 };
    }) : [];
    rows.sort(function (a, b) { return b.cost - a.cost || b.tokens - a.tokens; });
    var totalCost = rows.reduce(function (a, r) { return a + r.cost; }, 0);
    var totalTokens = rows.reduce(function (a, r) { return a + r.tokens; }, 0);
    return rows.slice(0, count).map(function (r) {
      var share = totalCost > 0 ? r.cost / totalCost * 100 : (totalTokens > 0 ? r.tokens / totalTokens * 100 : 0);
      return { id: r.id, name: modelName(r.id), share: share };
    });
  }

  /* A plan's name for people: the catalog's "Unknown plan" for a plan whose sign-in names no subscription (#90: the data layer
   * keeps that English text in its name, and a cost report copies it), else the plan's own name, as written. */
  function planWords(plan) {
    return planUnknown(plan) ? t("plan.unknown") : plan ? plan.name : "";
  }

  /* Whether planWords gives the catalog's plan.unknown: a word, not a name, so the cost card marks it as one. */
  function planUnknown(plan) {
    return !!(plan && plan.name && plan.subscription_type === null);
  }

  /* plan.unknown inside the cost card's plan line: in the capitals of the language it came from, and marked with that
   * language when it is not the line's own (outer: the language of the line around it). Never translate="no": it is the
   * catalog's word, not a name. In the look's case (lookUpper). */
  function unknownPlanHtml(outer) {
    var line = tLine("plan.unknown");
    var html = esc(lookUpper(line.text, line.lang));
    var lang = line.lang !== outer ? ' lang="' + esc(line.lang) + '"' : "";
    return markup(lang ? "<span" + lang + ">" + html + "</span>" : html);
  }

  /* The cost figures the overview shows: from the cost report once it is in, from the data service's own
   * windows until then (the same windows, so the numbers do not jump when the report arrives). */
  function costNumbers() {
    var entry = statEntry("cost", { window: "cycle" });
    var d = entry.data;
    var out = { loaded: !!d, pending: false, entry: entry, cycle: null, today: null, week: null, saved: null, hit: null, thinking: null,
      multiplier: null, projected: null, planName: "", planUnknown: false, price: null, cycleStart: null, cycleEnd: null, models: [] };
    if (d) {
      var c = d.windows.cycle, tk = c.tokens || {};
      var prompt = (tk.input || 0) + (tk.cache_read || 0) + (tk.cache_write || 0);
      out.cycle = num(c.cost_usd);
      out.today = num(d.windows.today.cost_usd);
      out.week = num(d.windows.week.cost_usd);
      out.saved = Math.max(0, (num(c.nocache_cost_usd) || 0) - (num(c.cost_usd) || 0));
      out.hit = prompt > 0 ? tk.cache_read / prompt : null;
      out.thinking = tk.output > 0 ? tk.thinking / tk.output : null;
      out.multiplier = num(d.value.multiplier);
      out.projected = num(d.value.projected_cycle_cost_usd);
      out.planName = planWords(d.plan);
      out.planUnknown = planUnknown(d.plan);
      out.price = num(d.plan.price_usd);
      out.cycleStart = d.value.cycle_start;
      out.cycleEnd = d.value.cycle_end;
      out.models = d.breakdowns.by_model.slice(0, 4).map(function (m) { return { id: m.model, name: m.name, share: m.share * 100 }; });
      return out;
    }
    var s = st();
    var month = windowOf("month"), today = windowOf("today"), week = windowOf("week");
    var calendarCycle = S.settings.billing_day === null || S.settings.billing_day === undefined;
    out.planName = s && s.plan ? planWords(s.plan) : "";
    out.planUnknown = !!(s && planUnknown(s.plan));
    out.price = effectivePlanPrice();
    if (month && calendarCycle) {
      out.cycle = num(month.totals.cost_usd);
      out.saved = num(month.totals.caching_saved_usd);
      out.hit = num(month.totals.cache_hit_rate);
      out.thinking = month.totals.output > 0 ? month.totals.thinking / month.totals.output : null;
      out.models = topModels(month, 4);
      out.multiplier = out.cycle !== null && out.price ? out.cycle / out.price : null;
    }
    out.today = today ? num(today.totals.cost_usd) : null;
    out.week = week ? num(week.totals.cost_usd) : null;
    if (out.cycle === null) {
      // Nothing to show yet (no report, and the monitor has no month to stand in): a placeholder of the right shape.
      // Outside English's formats a figure can be wider than its tile or leave the plan block no room beside it (#112),
      // so the waiting card holds the monitor's own figures (the same windows the report sends) and takes its shape
      // before they show; English's formats never write wider than six characters, and English keeps its zeros
      // (page_words_english.json records them).
      var own = !FMT.english;
      var cycle = own ? windowOf("cycle") : null;
      var known = out.price;
      out.pending = true;
      out.cycle = cycle ? num(cycle.totals.cost_usd) || 0 : 0;
      out.today = own ? out.today || 0 : 0;
      out.week = own ? out.week || 0 : 0;
      out.saved = 0;
      out.hit = 0;
      out.thinking = 0;
      out.multiplier = own && out.cycle && known ? out.cycle / known : 0;
      out.price = out.price === null ? 100 : out.price;              // the plan the monitor knows, if it knows one
      out.planName = out.planName || "PLAN";
      out.models = blankRows(4, function () { return { id: "", name: "", share: 0 }; });
    }
    return out;
  }

  /* Two days as a span, each in the page's capitals: "OCT 1 - NOV 1" (format.span); "" when either is not a time. */
  function rangeText(startIso, endIso) {
    var a = parseTime(startIso), b = parseTime(endIso);
    if (a === null || b === null) {
      return "";
    }
    return t("format.span", { start: lookUpper(lookFmt().monthDay(new Date(a))), end: lookUpper(lookFmt().monthDay(new Date(b))) });
  }

  /* The daily chart's height and right gutter (the average's label room), in px: a look may set each on the chart's host,
   * .nm-daily (#66: --chart-daily-h, --chart-daily-gutter), else these. chartSizes reads them. */
  var DAILY_SIZES = { height: ["--chart-daily-h", 132], gutter: ["--chart-daily-gutter", 68] };

  /* The last 30 days of cost as columns (one pip is a round dollar amount), with the average as a dashed line. */
  function dailyChart(cycleStart) {
    var he = statEntry("history");
    var d = he.data;
    var title = { text: tPlural("overview.daily.title", DAILY_DAYS, { count: fmtInt(DAILY_DAYS) }), lang: tLang("overview.daily.title") };
    if (!d && he.error) {
      return '<div class="nm-card-t nm-chart-t"><span class="nm-ttl"' + lineAttrs(title) + ">" + esc(title.text) + '</span><span class="nm-meta-t">&nbsp;</span></div>' +
        '<div class="nm-chart"><p class="nm-pending">' + tHtml("overview.daily.unavailable") + "</p></div>";
    }
    var waiting = !d;
    if (waiting) {
      d = skelHistory();
    }
    var days = d.days.slice(-DAILY_DAYS);
    var costs = days.map(function (x) { return num(x.cost_usd) || 0; });
    var max = Math.max.apply(null, costs.concat([0]));
    var avg = costs.length ? costs.reduce(function (a, v) { return a + v; }, 0) / costs.length : 0;
    var step = CHARTS.niceStep(max / 14);
    var pipsOn = CHARTS.refresh();
    var meta = waiting ? tLine("overview.daily.top", { amount: TOP_PLACEHOLDER }) : max <= 0 ? tLine("overview.daily.no_use") :
      pipsOn ? tLine("overview.daily.pip", { amount: fmtPlanPrice(step) }) : tLine("overview.daily.top", { amount: fmtUsdShort(max) });
    var labels = [{ i: days.length - 1, text: tUpper("overview.daily.today") }];
    if (cycleStart) {
      var cs = ymdOf(new Date(parseTime(cycleStart)));
      days.forEach(function (x, i) { if (x.date === cs && i > 0) { labels.push({ i: i, text: dayLabel(x.date) }); } });
    }
    labels.push({ i: 0, text: dayLabel(days[0] && days[0].date) });
    var tips = days.map(function (x) {
      return lookTip(function (attr) {
        return tPlural("overview.daily.tip", Math.round(num(x.requests) || 0), { day: dayText(x.date, false, attr), cost: fmtUsd(x.cost_usd), count: fmtInt(x.requests) });
      });
    });
    var avgText = avg >= 1000 ? fmtUsdShort(avg) : avg < 10 ? fmtUsd(avg) :
      FMT.english ? "$" + Math.round(avg) : FMT.usd(String(Math.round(avg)));
    // its height and right gutter are the host's (DAILY_SIZES); with no gutter the average's line runs the chart's width and
    // its label is left out (the chart's name says the average)
    var host = chartHost(function (w, size) {
      size = size || chartSizes(null, DAILY_SIZES).values;
      return CHARTS.columns(costs, {
        width: w, height: size.height, gutterRight: size.gutter, step: step, labels: labels, tips: tips, current: days.length - 1,
        avg: { value: avg, label: size.gutter > 0 ? tUpper("overview.daily.avg", { amount: avgText }) : "" },
        label: tPlural("overview.daily.label", DAILY_DAYS, { count: fmtInt(DAILY_DAYS), amount: fmtUsd(avg) })
      });
    }, [he.digest, pipsOn, cycleStart], "nm-daily", waiting, DAILY_SIZES);
    return '<div class="nm-card-t nm-chart-t"><span class="nm-ttl"' + lineAttrs(title) + ">" + esc(title.text) + '</span><span class="nm-meta-t"' + (waiting ? ' data-pending=""' : "") +
      metaAttrs(meta) + ">" + esc(meta.text) + "</span></div>" +
      '<div class="nm-chart">' + host + "</div>";
  }

  function dayLabel(ymd) {
    var d = parseYmd(ymd);
    return d ? lookUpper(lookFmt().monthDay(d)) : "";
  }

  /* ALL's words at the top of the three cards a sub-tab re-counts (#126): the cost card's title and note, and the cache and
   * model mix cards' notes, as costCard, efficiencyCard and modelMixCard write them on ALL. A sub-tab's card keeps them as the
   * room its own words stand in (data-room, Chris's answer 4 of 2026-12-24). */
  function allHeads(n) {
    return { costTitle: tLine("overview.cost.title"),
      costMeta: n.cycleStart ? tLine("overview.cost.meta_range", { range: rangeText(n.cycleStart, n.cycleEnd) }) : tLine("overview.cost.meta"),
      efficiency: n.loaded ? tLine("overview.efficiency.cycle") : tLine("overview.efficiency.month"),
      models: n.loaded ? tLine("overview.models.cycle") : tLine("overview.models.month") };
  }

  /* A room for a sub-tab's title or note (#126, Chris's answer 4): ALL's words for the same element, which the structural sheet
   * (and Dominion's cost title, its look's sheet) stands hidden behind the element's own, so the element is at least as large
   * as ALL's and takes the lines ALL's takes. "" with none. */
  function roomAttr(line) {
    return line && line.text ? ' data-room="' + esc(line.text) + '"' : "";
  }

  function costCard(n) {
    var heads = allHeads(n);
    var title = heads.costTitle;
    var meta = heads.costMeta;
    return '<section class="nm-card wide" id="cost" aria-label="' + esc(cardName(title.text, meta)) + '" data-card="cost"><div class="nm-card-in">' +
      '<div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(title) + ">" + esc(title.text) + '</h2><span class="nm-meta-t"' + metaAttrs(meta) + ">" + esc(meta.text) + "</span></div>" +
      '<div class="nm-cost">' + costLeft(n) +
      '<div class="nm-cost-r">' + dailyChart(n.cycleStart) + "</div>" +
      "</div></div></section>";
  }

  /* The cost card's left column on ALL: the cycle's cost, the plan's multiple, the months, the notes, today and 7 days. A sub-tab
   * keeps it, hidden, as the room its own column stands in (#126, scopeCostCard); cls marks it so. */
  function costLeft(n, cls) {
    var heroText = fmtUsdHero(n.cycle);
    var planBlock;
    if (n.price === null) {
      planBlock = '<div class="nm-plan"><div class="nm-big m">--</div><div class="nm-facts"><span>' + tHtml("overview.cost.price_unknown") + "</span><span>" +
        tHtml("overview.cost.set_price") + "</span></div></div>";
    } else {
      var proj = n.projected !== null ? t("overview.cost.projection", { amount: fmtUsd(n.projected), multiple: fmtMult(n.projected / n.price) }) : "";
      // the plan's name in the page's capitals, as written (#91), in Gates by labelCase; an unknown plan and a plan with no
      // name are the catalog's
      var plan = n.planUnknown ? unknownPlanHtml(tLang("overview.cost.plan_price")) :
        n.planName ? planNameInLine(gatesLook() ? labelCase(n.planName) : FMT.upper(n.planName)) :
        markup(tHtml("overview.cost.plan_fallback"));
      planBlock = '<div class="nm-plan"><div class="nm-big m"' + (proj ? ' title="' + esc(proj) + '"' : "") + ">" + esc(fmtMult(n.multiplier)) + '</div><div class="nm-facts"><span>' +
        tHtml("overview.cost.your_plan") + "</span><span>" + tHtml("overview.cost.plan_price", { plan: plan, price: fmtPlanPrice(n.price) }) + "</span></div></div>";
    }
    var ratio = n.multiplier;
    var note = n.price === null ? tLine("overview.cost.no_multiple") : ratioNoteLine(ratio, n.planName);
    var today = tLine("overview.cost.today"), week = tLine("overview.cost.week");
    return '<div class="nm-cost-l' + (cls || "") + '"' + (cls ? ' aria-hidden="true"' : "") + '><div class="nm-hero"><div class="nm-big h" style="--n:' + heroText.length + '">' + esc(heroText) + "</div>" + planBlock + "</div>" +
      (ratio === null || n.price === null ? "" : ratioCells(ratio, t("overview.cost.ratio_label", { multiple: fmtMult(ratio) }), n.pending ? 12 : 0)) +
      '<div class="nm-note"' + lineAttrs(note) + ">" + esc(note.text) + "</div>" +
      '<div class="nm-note nm-disc">' + tHtml("overview.cost.basis") + "</div>" +
      '<div class="nm-tiles"><div class="nm-tile"><small' + lineAttrs(today) + ">" + esc(today.text) + '</small><div class="nm-big m">' + esc(fmtUsdTile(n.today)) +
      '</div></div><div class="nm-tile"><small' + lineAttrs(week) + ">" + esc(week.text) + '</small><div class="nm-big m">' + esc(fmtUsdTile(n.week)) + "</div></div></div></div>";
  }

  /* o (#126, a sub-tab's window): meta, the line beside the title, and name, the card's name, in place of the cycle's, and
   * metaRoom, ALL's meta, which the line keeps as its room (roomAttr). */
  function efficiencyCard(n, o) {
    o = o || {};
    var hit = n.hit === null ? null : n.hit * 100;
    var thinking = n.thinking === null ? null : n.thinking * 100;
    var title = tLine("overview.efficiency.title");
    var meta = o.meta || (n.loaded ? tLine("overview.efficiency.cycle") : tLine("overview.efficiency.month"));
    return '<section class="nm-card" id="efficiency" aria-label="' + esc(o.name || cardName(t("overview.efficiency.label"), meta)) + '" data-card="efficiency"><div class="nm-card-in">' +
      '<div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(title) + ">" + esc(title.text) + '</h2><span class="nm-meta-t"' + metaAttrs(meta) + roomAttr(o.metaRoom) + ">" + esc(meta.text) + "</span></div>" +
      '<div class="nm-kpi"><div class="nm-kl">' + tHtml("overview.efficiency.hit") + '</div><div class="nm-big m">' + pctHtml(hit === null ? "--" : FMT.percent(hit.toFixed(1))) +
      '</div><div class="nm-cells" aria-hidden="true">' + cellsHTML(20, hit || 0) + "</div></div>" +
      '<div class="nm-kpi"><div class="nm-kl">' + tHtml("overview.efficiency.thinking") + '</div><div class="nm-big m">' + pctHtml(thinking === null ? "--" : fmtPct(thinking)) +
      '</div><div class="nm-cells" aria-hidden="true">' + cellsHTML(20, thinking || 0) + "</div></div>" +
      '<div class="nm-kpi is-row"><div class="nm-kl">' + tHtml("overview.efficiency.saved") + '</div><div class="nm-big s" title="' + esc(t("overview.efficiency.saved_title")) + '">' +
      esc(fmtUsdShort(n.saved)) + "</div></div>" +
      "</div></section>";
  }

  /* o (#126, a sub-tab's window): meta, name and metaRoom, as efficiencyCard's, and room: the rows ALL shows, so a window with fewer
   * holds the rest as hidden rows (.nm-room) and the card is as tall in a look whose rows take their cards' heights. A row
   * may be the other models together (other: true, a sub-tab's scoped mix), named by the page's words, not as a model. In a
   * window with nothing to show (no row, or o.none: a line that says why), the line stands across ALL's rows, all hidden
   * (.nm-mix.is-held, one grid), so the empty card keeps ALL's box while the line fits beside them, and grows only as much
   * as a longer line needs, never letting it run out of the card (#126's review and recheck). */
  function modelMixCard(n, o) {
    o = o || {};
    var rows = n.models;
    var room = o.room || 0;
    var line = o.none || (rows.length ? "" : markup(tHtml("overview.models.none")));
    var held = line ? room : Math.max(0, room - rows.length);
    var roomRows = new Array(held + 1).join('<div class="nm-mrow nm-room" aria-hidden="true"><span class="k">&nbsp;</span><div class="nm-cells">' +
      cellsHTML(20, 0) + '</div><span class="v">&nbsp;</span></div>');
    // the line after the rows it stands across, so a look's rule for the first row (Overseer's plate) sizes the first of
    // them, and the structural sheet knows by the line's place how many rows it spans
    var body = line
      ? roomRows + '<p class="nm-empty">' + htmlOf(line) + "</p>"
      : rows.map(function (r) {
        var name = r.other ? tLine("overview.models.other") : nameLine(lookUpper(r.name));
        return '<div class="nm-mrow"><span class="k"' + (r.other ? "" : ' title="' + esc(r.id) + '"') + lineAttrs(name) + ">" + esc(name.text) +
          '</span><div class="nm-cells" aria-hidden="true">' + cellsHTML(20, r.share) + '</div><span class="v">' + esc(fmtPct(r.share)) + "</span></div>";
      }).join("") + roomRows;
    var title = tLine("overview.models.title");
    var meta = o.meta || (n.loaded ? tLine("overview.models.cycle") : tLine("overview.models.month"));
    return '<section class="nm-card" id="models" aria-label="' + esc(o.name || cardName(title.text, meta)) + '" data-card="models"><div class="nm-card-in"><div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(title) + ">" +
      esc(title.text) + '</h2><span class="nm-meta-t"' + metaAttrs(meta) + roomAttr(o.metaRoom) + ">" + esc(meta.text) + "</span></div>" +
      '<div class="nm-mix' + (line && held ? " is-held" : "") + '">' + body + "</div></div></section>";
  }

  function surfaceCard(u) {
    var rows = u && u.breakdown ? u.breakdown : [];
    var body = rows.length
      ? rows.map(function (r) {
        var name = nameLine(lookUpper(String(r.name || r.key || "")));
        return '<div class="nm-mrow"><span class="k"' + lineAttrs(name) + ">" + esc(name.text) + '</span><div class="nm-cells" aria-hidden="true">' +
          cellsHTML(20, r.percent) + '</div><span class="v">' + esc(fmtPct(r.percent)) + "</span></div>";
      }).join("")
      : '<p class="nm-empty">' + tHtml("overview.surfaces.none") + "</p>";
    var title = tLine("overview.surfaces.title");
    var meta = tLine("overview.surfaces.meta");
    return '<section class="nm-card" aria-label="' + esc(cardName(title.text, meta)) + '" data-card="surfaces"><div class="nm-card-in"><div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(title) + ">" +
      esc(title.text) + '</h2><span class="nm-meta-t"' + metaAttrs(meta) + ">" + esc(meta.text) + "</span></div>" +
      '<div class="nm-mix">' + body + "</div></div></section>";
  }

  // The tone of a burn velocity, by the code the monitor sends (IDLE, SLOW, NORMAL, FAST or VERY FAST); the others are neutral.
  var VELOCITY_TONE = { NORMAL: "ok", FAST: "acc", "VERY FAST": "warn" };
  // Its words, by the same code. A code the table does not name is shown as it came, as a name.
  var VELOCITY_WORDS = {
    IDLE: function () { return tLine("overview.burn.velocity.idle"); },
    SLOW: function () { return tLine("overview.burn.velocity.slow"); },
    NORMAL: function () { return tLine("overview.burn.velocity.normal"); },
    FAST: function () { return tLine("overview.burn.velocity.fast"); },
    "VERY FAST": function () { return tLine("overview.burn.velocity.very_fast"); }
  };

  function burnCard(s) {
    var burn = s && s.burn ? s.burn : null;
    var velocity = burn ? String(burn.velocity || "IDLE") : "IDLE";
    var unit = burnUnitLine();
    var title = tLine("overview.burn.title");
    var chip = Object.prototype.hasOwnProperty.call(VELOCITY_WORDS, velocity) ? VELOCITY_WORDS[velocity]() :
      nameLine(gatesLook() ? labelCase(velocity) : velocity);
    var hour = burnHourLine(burn);
    // Until two samples are in (one every poll), the trace is its frame alone.
    var spark = S.samples.length > 1
      ? CHARTS.sparkline(S.samples, { width: 300, height: 58, label: t("overview.burn.spark") })
      : CHARTS.sparkline([], { width: 300, height: 58, label: t("overview.burn.sampling") }).replace("<svg ", '<svg data-pending="" ');
    return '<section class="nm-card" id="burn" aria-label="' + esc(title.text) + '" data-card="burn"><div class="nm-card-in"><div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(title) + ">" +
      esc(title.text) + '</h2><span class="nm-chip" data-tone="' + toneOf(VELOCITY_TONE, velocity) + '"' + lineAttrs(chip) + ">" + esc(chip.text) + "</span></div>" +
      '<div class="nm-row2 is-base"><div class="nm-big m">' + esc(burn ? fmtInt(burn.tokens_per_min) : "--") +
      '</div><div class="nm-facts"><span' + lineLangAttr(unit.lang) + ">" + esc(unit.text) + "</span><span" + lineAttrs(hour) + ">" + esc(hour.text) + "</span></div></div>" +
      spark + "</div></section>";
  }

  /* The page's heading, its banners and its cards. cls is the grid the cards sit in (nm-grid, or nm-pgrid for every
   * page but the overview). o: {hazard, update, problem, stale} are the banners that may sit between the heading and the grid.
   * The update banner is on every page (the toast says "Open the tray menu or the dashboard to update", and the dashboard may
   * be on any page); it is empty while no release waits, so a page passes `update` only to replace it. */
  function pageModel(key, cls, cards, o) {
    o = o || {};
    return {
      key: key, cls: cls, cards: cards, grid: o.grid || null,
      top: [part("hazard", o.hazard || ""), part("head", pageHead(key)), part("update", o.update !== undefined ? o.update : updateBanner()),
        part("status", statusBanner()), part("problem", o.problem || ""), part("stale", o.stale || "")]
    };
  }

  function overviewPage() {
    var s = st();
    var u = usage();
    var pe = statEntry("pacing");
    var pd = pe.data;
    var waiting = s ? "ready" : "pending";            // the monitor's own numbers: ready as soon as it has sent a state
    var forecast = !pd && !pe.error;                  // the forecast line is a placeholder until the pacing report answers
    var session = limitOf("session");
    var weekly = limitOf("weekly_all");
    var scoped = scopedLimits();
    // The sub-tab the page counts (#126): "all" draws the page as it always was.
    var tabs = overviewTabs();
    var scope = tabs.length ? overviewScope() : "all";
    var cards = [];
    cards.push(cardPart("limit-session", waiting, [pe], function () {
      return session ? limitCard(session, { meta: tLine("limit.meta.session"), fc: pd ? sessionForecast(pd.session) : "", fcPending: forecast,
        chosen: scope === "session" }) :
        emptyLimitCard(tLine("limit.name.session"), tLine("limit.meta.session"));
    }));
    cards.push(cardPart("limit-weekly", waiting, [pe], function () {
      return weekly ? limitCard(weekly, { meta: tLine("limit.meta.weekly"), fc: pd ? weeklyForecast(pd.weekly) : "", fcPending: forecast,
        chosen: scope === "weekly" }) :
        emptyLimitCard(tLine("limit.name.weekly"), tLine("limit.meta.weekly"));
    }));
    cards.push(cardPart("limit-scoped", waiting, [pe], function () {
      if (!scoped.length) {
        return emptyLimitCard(tLine("limit.name.scoped_pending"), tLine("overview.limit.no_scoped"));
      }
      var first = scoped[0];
      return limitCard(first, { meta: tLine("limit.meta.weekly"), share: num(first.allowance_pct), fc: pd ? weeklyForecast(matchScoped(pd.scoped, first, 0)) : "",
        fcPending: forecast, chosen: scope === "scoped" });
    }));
    var n = costNumbers();
    var he = statEntry("history");
    // No Claude Code activity on this PC (limitsOnly): the three cards that count records say so in place of their figures, and
    // they ask for no report, so they are ready, with no problem to report.
    var none = limitsOnly() ? markup(tHtml("overview.no_activity", { product: nameInLine(CLAUDE_CODE) })) : "";
    // Nothing to show yet (n.pending): the cost report is on its way, or it failed and the monitor has no month of its own to
    // stand in (a billing day is set). The three cards that draw from it say which, as they do on the Cost page.
    var costState = n.pending && !none ? entryState([n.entry]) : "ready";
    // While that report has failed, a sub-tab draws ALL's three cards, their short failed cards, as ALL does (Chris's answer
    // 8b on #126, 2026-12-24): a tab's whole cards were taller, and every card moved between tabs. The page asks again
    // within seconds, and once the report answers the tab counts its window again.
    if (scope === "all" || costState === "error") {
      cards.push(cardPart("cost", costState, none ? [] : [n.entry, he], function () { return costCard(n); }, none));
      cards.push(cardPart("efficiency", costState, none ? [] : [n.entry], function () { return efficiencyCard(n); }, none));
      cards.push(cardPart("models", costState, none ? [] : [n.entry], function () { return modelMixCard(n); }, none));
    } else {
      // A sub-tab's window: counted from the state (its windows, polled every 2 s), so the three cards are ready with it. The
      // cost card's share of the cycle waits for the cycle's cost, and its chart for its report (the pacing report, or for 7D
      // the cost report's days of the week).
      var x = scopeNumbers(scope, n);
      cards.push(cardPart("cost", "ready", scope === "weekly" ? [n.entry] : [n.entry, pe], function () { return scopeCostCard(x, n, pe); }));
      cards.push(cardPart("efficiency", "ready", [], function () { return scopeEfficiencyCard(x, n); }, x.none));
      cards.push(cardPart("models", "ready", [], function () { return scopeModelsCard(x, n); }));      // its line across ALL's room
    }
    cards.push(cardPart("surfaces", waiting, [], function () { return surfaceCard(u); }));
    cards.push(cardPart("burn", waiting, [], function () { return burnCard(s); }));
    return pageModel("overview", "nm-grid", cards, {
      hazard: hazardBand(worstSeverity(limits())), problem: n.pending && !none ? problemBanner([n.entry]) : "",
      stale: staleBanner(none ? [pe] : [n.entry, pe, he]),
      grid: tabs.length ? { id: "ov-panel", role: "tabpanel", "aria-labelledby": "ov-tab-" + scope } : null
    });
  }

  // ── A sub-tab's window (#126) ──

  /* TokenTotals as the state sends them ({requests, input, output, cache_read, cache_write, thinking, cost_usd,
   * nocache_cost_usd, ...}), summed: the scoped tab's rows. */
  function sumTotals(list) {
    var keys = ["requests", "input", "output", "cache_read", "cache_write", "thinking", "cost_usd", "nocache_cost_usd"];
    var out = {};
    keys.forEach(function (k) { out[k] = 0; });
    list.forEach(function (row) {
      keys.forEach(function (k) { out[k] += num(row && row[k]) || 0; });
    });
    return out;
  }

  /* Whether a model's row counts for a scoped limit's model (Chris's answer of 2026-12-24 on #126, which widened his answer 7):
   * the row's name or id has the model's name in it, whatever the case and the separators. Both are lower-cased by English's
   * rules (the names are English) and every run of spaces, hyphens, underscores and full stops is one space; the row counts
   * when its text then holds the model's. The app counts Claude's models only, so anything with Fable in its name is Fable:
   * Fable 5.1, claude-fable-5-2, us.anthropic.claude-fable-5-2-v1:0 and a name written together (Fable5) all count, and an id
   * the price list does not know yet (data/service.py's _by_model keys it by its id) is not left out (the plan's critic, M2). */
  function scopeMatch(key, model) {
    var words = function (text) { return FMT.lower(String(text || ""), "en").replace(/[\s_.-]+/g, " ").trim(); };
    var name = words(key);
    var want = words(model);
    return !!want && !!name && name.indexOf(want) >= 0;
  }

  /* The cost of the billing cycle so far and when it began, as the cost card's ALL counts it (costNumbers: the cost report's
   * cycle, or the monitor's own month standing in for a calendar cycle), with its rows by model: null while neither is in. */
  function cycleOf(n) {
    var d = n.entry.data;
    if (d) {
      return { cost: num(d.windows.cycle.cost_usd), start: parseTime(d.value.cycle_start),
        models: (d.breakdowns.by_model || []).map(function (m) { return { key: m.name || m.model, id: m.model, cost: num(m.cost_usd) || 0 }; }) };
    }
    var month = windowOf("month");
    if (n.pending || !month || !month.totals) {
      return null;
    }
    return { cost: num(month.totals.cost_usd), start: parseTime(month.start),
      models: Object.keys(month.by_model || {}).map(function (k) { return { key: k, id: k, cost: num(month.by_model[k].cost_usd) || 0 }; }) };
  }

  /* What a sub-tab counts: the state's window of its limit (session, or the week for 7D and the scoped tab), as the monitor
   * counts it on this PC; for the scoped tab, the week's rows of its model (scopeMatch). Everything the three cards show:
   *   start, cost, requests, hit (cache hit rate 0..1), thinking (0..1), saved: the window's
   *   own: the window is not the limit's (an old reading whose reset has passed: the monitor counts this PC's own 5-hour
   *        block, or the last 7 days, and the cost card's meta says so; the plan's critic, M1). Judged by the limit whose
   *        window it is: the session's for 5H, the weekly limit's for 7D and the scoped tab, which count the week
   *        (data/windows.py's week: the weekly limit's window, else the last 7 days), whatever the scoped limit's own reset
   *   open: false when no 5-hour block holds now (that old reading, and no request in the last five hours)
   *   none: a line in place of the efficiency and model cards' contents when there is nothing to count (5H with no block
   *        open; no request of the scoped model in the week: the plan's critic, M1 and M2), else ""
   *   models: the rows of the model mix, by share of the window's cost, at most MIX_ROWS as ALL shows; the scoped tab's are
   *        its model's rows and the other models' together, of the week's cost (the largest first, as every model mix is:
   *        the plan's critic, L2)
   *   today: 7D's TODAY, today's part of the window: the window's cost when it began after today's local midnight (the
   *        first day of a week, from its reset on), else today's (the state's today window)
   *   share, from: the window's share of the billing cycle so far (scopeShare) */
  function scopeNumbers(scope, n) {
    var w = windowOf(scope === "session" ? "session" : "week");
    var limit = scope === "session" ? limitOf("session") : scope === "weekly" ? limitOf("weekly_all") : scopedTabLimit();
    var out = { scope: scope, limit: limit, start: null, end: null, own: false, open: true, none: "", cost: null, requests: null, hit: null,
      thinking: null, saved: null, models: [], share: null, from: null, weekCost: null, today: null,
      name: limit && limit.scope_model ? String(limit.scope_model) : "" };
    var totals = w && w.totals ? w.totals : null;
    out.start = w ? parseTime(w.start) : null;
    out.end = w ? parseTime(w.end) : null;
    var bound = scope === "session" ? limit : limitOf("weekly_all");          // the limit whose window this is
    var reset = bound ? parseTime(bound.resets_at) : null;
    out.own = out.start !== null && (reset === null || out.end === null || Math.abs(out.end - reset) > 60000);
    out.open = out.start !== null;
    var rows = w && w.by_model ? Object.keys(w.by_model).map(function (k) { return { key: k, totals: w.by_model[k] }; }) : [];
    var counted = totals;
    if (scope === "scoped") {
      var mine = rows.filter(function (r) { return scopeMatch(r.key, out.name); });
      counted = mine.length ? sumTotals(mine.map(function (r) { return r.totals; })) : null;
      out.weekCost = totals ? num(totals.cost_usd) : null;
      var weekCost = out.weekCost || 0;
      var mix = mine.map(function (r) { return { id: r.key, name: r.key, share: weekCost > 0 ? (num(r.totals.cost_usd) || 0) / weekCost * 100 : 0 }; });
      var rest = weekCost - mine.reduce(function (a, r) { return a + (num(r.totals.cost_usd) || 0); }, 0);
      if (mine.length && weekCost > 0) {
        mix.push({ id: "", name: "", other: true, share: Math.max(0, rest) / weekCost * 100 });
      }
      mix.sort(function (a, b) { return b.share - a.share; });
      out.models = mix.slice(0, MIX_ROWS);              // as many rows as 5H, 7D and ALL show at most (ticket 126's review)
      if (!mine.length) {
        out.none = markup(tHtml("overview.scope.no_scoped", { name: nameInLine(out.name) }));
      }
    } else {
      out.models = topModels(w, MIX_ROWS);
    }
    if (!out.open && scope === "session") {
      out.none = markup(tHtml("overview.scope.no_session"));
    }
    if (scope === "weekly" && out.start !== null) {
      var day = windowOf("today");
      var midnight = day ? parseTime(day.start) : null;
      out.today = midnight !== null && out.start > midnight ? num(totals && totals.cost_usd) :
        day && day.totals ? num(day.totals.cost_usd) : n.today;
    }
    if (counted) {
      var prompt = (num(counted.input) || 0) + (num(counted.cache_read) || 0) + (num(counted.cache_write) || 0);
      out.cost = num(counted.cost_usd);
      out.requests = num(counted.requests);
      out.hit = prompt > 0 ? (num(counted.cache_read) || 0) / prompt : null;
      out.thinking = (num(counted.output) || 0) > 0 ? (num(counted.thinking) || 0) / num(counted.output) : null;
      out.saved = Math.max(0, (num(counted.nocache_cost_usd) || 0) - (num(counted.cost_usd) || 0));
    }
    scopeShare(out, cycleOf(n));
    return out;
  }

  /* The window's share of the billing cycle so far (Chris's answer 5 on #126, and his answer of 2026-12-23 to the plan's
   * critic, H2): the window's cost inside the cycle over the cycle's cost so far, in percent. A window that began before the
   * cycle counts only from the cycle's start (from: that start, which the card's line names): a session or a week, which runs
   * up to now, then holds the whole cycle so far; the scoped tab, its model's rows of the cycle. None (null) while the cycle's
   * cost is not known or is nothing, or with no window open. */
  function scopeShare(x, cycle) {
    x.share = null;
    x.from = null;
    x.cycle = cycle ? cycle.cost : null;
    x.cycleStart = cycle ? cycle.start : null;
    if (!cycle || cycle.cost === null || !(cycle.cost > 0) || x.start === null || x.cost === null) {
      return;
    }
    var inside = x.cost;
    if (cycle.start !== null && x.start < cycle.start) {
      x.from = cycle.start;
      inside = x.scope === "scoped"
        ? cycle.models.filter(function (m) { return scopeMatch(m.key, x.name) || scopeMatch(m.id, x.name); })
          .reduce(function (a, m) { return a + m.cost; }, 0)
        : cycle.cost;
    }
    x.share = clamp(inside / cycle.cost * 100, 0, 100);
  }

  /* A share as the card writes it: a tenth under 10 %, whole above ("2.4%", "26%"). */
  function fmtShare(value) {
    var v = num(value);
    return v === null ? "--" : FMT.percent(v < 10 ? v.toFixed(1) : String(Math.round(v)));
  }

  /* A cost a unit of time, as the window has averaged it since it began: hours a unit, and the least time it needs (an average
   * over a few minutes says little; "--" until then). */
  function windowRate(x, hours, least) {
    if (x.cost === null || x.start === null) {
      return null;
    }
    var spent = (Date.now() - x.start) / 3600000;
    return spent < least ? null : x.cost / (spent / hours);
  }

  /* The cost card's chart in a window: the limit's pace line for 5H and the scoped tab (Chris's answer 6), its readings from the
   * usage service (so the card's chart half is the service's, .is-usage, which a look greys with the limits when the reading is
   * old: the plan's critic, M4); the week's days for 7D (weekChart). The pace line is the Limits page's chart (pacingChart) at
   * the daily chart's height (the host is .nm-daily, so a look's --chart-daily-h sizes it), its labels thinned by width. Until
   * the pacing report answers it is the chart's frame; when it fails, the Limits page's words. */
  function scopeChart(x, pe) {
    if (x.scope === "weekly") {
      return weekChart(x);
    }
    var pd = pe.data;
    var waiting = !pd && !pe.error;
    var limit = x.limit;
    var blk = !limit ? null : pd ? (x.scope === "session" ? pd.session : matchScoped(pd.scoped, limit, 0)) : waiting ? skelPacingBlock(limit) : null;
    // "SESSION · USAGE", "FABLE · USAGE" and "% of the limit": the limit's readings, not this PC's cost (the plan's critic,
    // M4), in about the words of ALL's chart's title and note, so the title row takes the room ALL's took (H1)
    var title = tLine("overview.pace.title", { limit: x.scope === "session" ? (limit ? limitTag(limit).text : "") : x.name });
    var meta = tLine("overview.pace.meta");
    var body;
    if (blk) {
      var nowMs = (pd && parseTime(pd.now)) || Date.now();
      body = pacingChart(blk, x.scope === "session" ? "session" : "scoped", nowMs, pe.digest + "|" + x.scope, waiting, { sizes: DAILY_SIZES, thin: true }) ||
        '<p class="nm-empty">' + tHtml("limits.chart.none") + "</p>";
    } else if (pe.error && !pd) {
      body = '<p class="nm-error" role="status">' + htmlOf(statProblem(pe)) + "</p>";
    } else {
      body = '<p class="nm-empty">' + tHtml("limits.chart.no_data") + "</p>";
    }
    return '<div class="nm-card-t nm-chart-t"><span class="nm-ttl"' + lineAttrs(title) + ">" + esc(title.text) + '</span><span class="nm-meta-t"' +
      metaAttrs(meta) + ">" + esc(meta.text) + '</span></div><div class="nm-chart">' + body + "</div>";
  }

  /* 7D's chart (#126): the weekly window's days so far as the daily chart's columns, from the cost report's week_days, the first
   * day counted from the window's start (the plan's critic, M3: the days add up to the week, and the first column says in its
   * tip from when it counts; the chart's name says since when), today's column lit. No average line: a day of the window is
   * not a day of 24 hours at its ends. Its title and note are the daily chart's kind ("Daily · this week", "Top $50"), so its
   * top line takes the room ALL's took (H1). The report not in yet: the frame of seven days; failed: the daily chart's words. */
  function weekChart(x) {
    var e = statEntry("cost", { window: "cycle" });
    var d = e.data;
    var title = tLine("overview.week.title");
    var start = x.start;
    if (!d && e.error) {
      return '<div class="nm-card-t nm-chart-t"><span class="nm-ttl"' + lineAttrs(title) + ">" + esc(title.text) + '</span><span class="nm-meta-t">&nbsp;</span></div>' +
        '<div class="nm-chart"><p class="nm-pending">' + tHtml("overview.daily.unavailable") + "</p></div>";
    }
    var waiting = !d || !Array.isArray(d.week_days);
    var days = waiting ? skelDays(7).map(function (day, i) { return { date: day.date, start: i ? null : day.date, requests: 0, cost_usd: 0 }; }) : d.week_days;
    if (!days.length) {
      days = skelDays(1).map(function (day) { return { date: day.date, start: null, requests: 0, cost_usd: 0 }; });
    }
    var costs = days.map(function (day) { return num(day.cost_usd) || 0; });
    var max = Math.max.apply(null, costs.concat([0]));
    var step = CHARTS.niceStep(max / 14);
    var pipsOn = CHARTS.refresh();
    var meta = waiting ? tLine("overview.daily.top", { amount: TOP_PLACEHOLDER }) : max <= 0 ? tLine("overview.daily.no_use") :
      pipsOn ? tLine("overview.daily.pip", { amount: fmtPlanPrice(step) }) : tLine("overview.daily.top", { amount: fmtUsdShort(max) });
    var today = ymdOf(new Date(Date.now()));
    var labels = [];
    if (days[days.length - 1].date === today) {
      labels.push({ i: days.length - 1, text: tUpper("overview.daily.today") });
    }
    labels.push({ i: 0, text: dayLabel(days[0].date) });
    var tips = days.map(function (day, i) {
      var from = i === 0 && day.start ? parseTime(day.start) : null;
      return lookTip(function (attr) {
        var values = { day: dayText(day.date, false, attr), cost: fmtUsd(day.cost_usd), count: fmtInt(day.requests) };
        var count = Math.round(num(day.requests) || 0);
        // {time} the clock alone: the line names the day already (#126's review: "SAT, DEC 19 from SAT 6:53 PM")
        return from !== null ? tPlural("overview.week.tip_from", count, { day: values.day, time: timeText(from, attr), cost: values.cost, count: values.count }) :
          tPlural("overview.daily.tip", count, { day: values.day, cost: values.cost, count: values.count });
      });
    });
    var label = t("overview.week.label", { time: start === null ? "--" : clockText(start, true) });
    var host = chartHost(function (w, size) {
      size = size || chartSizes(null, DAILY_SIZES).values;
      return CHARTS.columns(costs, { width: w, height: size.height, gutterRight: 0, step: step, labels: labels, tips: waiting ? [] : tips,
        current: days.length - 1, label: label });
    }, [e.digest, "week", pipsOn, start], "nm-daily", waiting, DAILY_SIZES);
    return '<div class="nm-card-t nm-chart-t"><span class="nm-ttl"' + lineAttrs(title) + ">" + esc(title.text) + '</span><span class="nm-meta-t"' +
      (waiting ? ' data-pending=""' : "") + metaAttrs(meta) + ">" + esc(meta.text) + '</span></div><div class="nm-chart">' + host + "</div>";
  }

  /* The window's line for the cost card's meta, and the cards' names: the limit's window, or this PC's own when the monitor
   * counts its own (x.own). 5H's is the 5-hour block, the app's word for this PC's 5-hour window, shorter than the session
   * card's "5-hour window", so the note takes the line ALL's takes beside the title (Chris's answer 4 of 2026-12-24). */
  function scopeWindowLine(x) {
    if (x.own) {
      return x.scope === "session" ? tLine("overview.window.session_own") : tLine("overview.window.weekly_own");
    }
    return x.scope === "session" ? tLine("overview.window.session") : tLine("limit.meta.weekly");
  }

  /* The cost card in a window (Chris's answers 5 and 6 on #126, as drawn): the window's cost, its share of the cycle in place
   * of the plan's multiple (scopeShare: "of this cycle" and the cycle's cost so far; when the window began before the cycle, a
   * note under them, where ALL's scale and its note stand, says it is counted from the cycle's first day, so the words beside
   * the share keep their two lines early in a cycle too), the basis, and two tiles: REQUESTS and AVG PER HOUR (5H), TODAY and
   * AVG PER DAY (7D), REQUESTS and OF WEEK'S COST (the scoped tab). The chart half is scopeChart's. The card keeps ALL's box (the
   * plan's critic, H1): the left column of ALL (costCard's, the same words) stands in the same grid cell, hidden (.nm-cost-room,
   * aria-hidden), so the column is as tall as ALL's in every look and language; app.js's structural sheet places the two in
   * one cell. While the cycle's cost is on its way the share holds its slot; when its report failed and no month of the
   * monitor's stands in (a billing day is set), the share is "--" and the line beside it is the card's short failed line
   * (the Overview then draws ALL's failed cards on a tab in place of this one: overviewPage, Chris's answer 8b). */
  function scopeCostCard(x, n, pe) {
    var title = x.scope === "session" ? tLine("overview.cost.title_session") : x.scope === "weekly" ? tLine("overview.cost.title_weekly") :
      tLine("overview.cost.title_scoped", { name: x.name });
    var meta = tLine("overview.cost.meta_window", { window: scopeWindowLine(x).text });
    var left;
    if (x.none) {
      left = '<div class="nm-cost-l"><p class="nm-empty">' + htmlOf(x.none) + "</p></div>";
    } else {
      var heroText = fmtUsdHero(x.cost);
      var failed = x.cycle === null && !n.entry.data && n.entry.error ? n.entry : null;     // nothing will stand in until it answers
      var waiting = !failed && x.share === null && x.cycle === null && x.start !== null;    // the cycle's cost is on its way
      var of = tLine("overview.cost.of_cycle");
      // the cycle's first day, whole on its line (a date split over two lines reads as two)
      var from = x.from !== null ? tLine("overview.cost.counted_from", { date: dayLabel(ymdOf(new Date(x.from))).replace(/ /g, "\u00a0") }) : null;
      var sofar = failed ? statProblemShort(failed) : tLine("overview.cost.so_far", { amount: x.cycle === null ? COST_NOTE_PLACEHOLDER : fmtUsd(x.cycle) });
      // each tile: its label (a line) and its figure as markup (a percent as plain text, as a tile's money is: a look's
      // .nm-tile small is its label)
      var tiles = x.scope === "session"
        ? [[tLine("overview.cost.requests"), esc(fmtInt(x.requests))], [tLine("overview.cost.per_hour"), esc(fmtUsdTile(windowRate(x, 1, 0.25)))]]
        : x.scope === "weekly"
          ? [[tLine("overview.cost.today"), esc(fmtUsdTile(x.today))], [tLine("overview.cost.per_day"), esc(fmtUsdTile(windowRate(x, 24, 1)))]]
          : [[tLine("overview.cost.requests"), esc(fmtInt(x.requests))],
            [tLine("overview.cost.of_week"), esc(fmtShare(x.weekCost > 0 && x.cost !== null ? x.cost / x.weekCost * 100 : null))]];
      var hold = waiting ? ' data-pending=""' : "";
      left = '<div class="nm-cost-l"><div class="nm-hero"><div class="nm-big h" style="--n:' + heroText.length + '">' + esc(heroText) + "</div>" +
        '<div class="nm-plan"><div class="nm-big m"' + hold + ">" + pctHtml(waiting ? FMT.percent("00.0") : fmtShare(x.share)) + '</div><div class="nm-facts"><span' +
        lineAttrs(of) + ">" + esc(of.text) + "</span><span" + hold + attrsOf(sofar) + ">" + htmlOf(sofar) + "</span></div></div></div>" +
        (from ? '<div class="nm-note"' + lineAttrs(from) + ">" + esc(from.text) + "</div>" : "") +
        '<div class="nm-note nm-disc">' + tHtml("overview.cost.basis") + "</div>" +
        '<div class="nm-tiles">' + tiles.map(function (tile) {
          return '<div class="nm-tile"><small' + lineAttrs(tile[0]) + ">" + esc(tile[0].text) + '</small><div class="nm-big m">' + tile[1] + "</div></div>";
        }).join("") + "</div></div>";
    }
    var heads = allHeads(n);
    return '<section class="nm-card wide" id="cost" aria-label="' + esc(cardName(title.text, meta)) + '" data-card="cost" data-scope="' + x.scope +
      '"><div class="nm-card-in"><div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(title) + roomAttr(heads.costTitle) + ">" + esc(title.text) + '</h2><span class="nm-meta-t"' +
      metaAttrs(meta) + roomAttr(heads.costMeta) + ">" + esc(meta.text) + "</span></div>" +
      '<div class="nm-cost is-scope">' + costLeft(n, " nm-cost-room") + left + '<div class="nm-cost-r' + (x.scope === "weekly" ? "" : " is-usage") + '">' +
      scopeChart(x, pe) + "</div></div></div></section>";
  }

  /* The cache and thinking card in a window: the window's (the scoped tab's: its model's requests only). Its meta says the
   * window as ALL's says the cycle, in as few words ("this block" for "this cycle"; the plan's critic, L3, and Chris's
   * answer 4), so it takes the room ALL's took beside the title and the card keeps its box (H1); its name says it in every
   * language (M7). */
  function scopeEfficiencyCard(x, n) {
    var meta = x.scope === "session" ? tLine("overview.efficiency.session") : x.scope === "weekly" ? tLine("overview.efficiency.week") :
      tLine("overview.efficiency.scoped", { name: x.name });
    return efficiencyCard({ hit: x.hit, thinking: x.thinking, saved: x.saved, loaded: true },
      { meta: meta, name: t("overview.card.name", { name: t("overview.efficiency.label"), meta: meta.text }), metaRoom: allHeads(n).efficiency });
  }

  /* The model mix in a window: the window's models by share of its cost, or the scoped tab's model and the other models by
   * share of the week's cost (scopeNumbers). Its meta is ALL's with the window for the cycle ("share of cost, session"), its
   * name says it in every language (M7), and it keeps as many rows as ALL shows (room: n.models), so it keeps its box (H1),
   * also when the window has nothing to show: x.none's line, or "No model mix yet.", across ALL's rows hidden. */
  function scopeModelsCard(x, n) {
    var meta = x.scope === "session" ? tLine("overview.models.session") : tLine("overview.models.week");
    return modelMixCard({ models: x.models, loaded: true }, { meta: meta, name: t("overview.card.name", { name: t("overview.models.title"), meta: meta.text }),
      room: n.models.length, metaRoom: allHeads(n).models, none: x.none });
  }

  // ── Limits: pacing ──────────────────────────────────────────────────────────────

  // The verdicts of the pacing report, by its codes, in words; a code not named here reads as UNKNOWN.
  var SESSION_VERDICT = {
    LIMITED: function () { return tLine("limits.verdict.session.limited"); },
    AT_RISK: function () { return tLine("limits.verdict.session.at_risk"); },
    SAFE: function () { return tLine("limits.verdict.session.safe"); },
    IDLE: function () { return tLine("limits.verdict.session.idle"); },
    UNKNOWN: function () { return tLine("limits.verdict.session.unknown"); }
  };
  var WEEKLY_VERDICT = {
    AHEAD: function () { return tLine("limits.verdict.weekly.ahead"); },
    ON_PACE: function () { return tLine("limits.verdict.weekly.on_pace"); },
    BEHIND: function () { return tLine("limits.verdict.weekly.behind"); },
    UNKNOWN: function () { return tLine("limits.verdict.weekly.unknown"); }
  };
  // The tone of each verdict (data-tone); a verdict not named here is neutral.
  var SESSION_TONE = { LIMITED: "alert", AT_RISK: "warn", SAFE: "ok" };
  var WEEKLY_TONE = { AHEAD: "warn", ON_PACE: "ok", BEHIND: "ok" };

  /* Rows of a label and a value: [[label, value, pending, title, valueClass]]. A row marked pending shows a placeholder where its
   * value will be; a title is the label's tooltip (the full text of a name that is shown short); valueClass is a class of the
   * value's element (nm-data: text that came as it is, which a theme keeps in its own case, #99). The label and the value may
   * be lines (tLine): the value is its element's own text, which a theme's entrance types. */
  function kvGrid(pairs, cls) {
    return '<div class="nm-kv-grid' + (cls ? " " + cls : "") + '">' + pairs.map(function (row) {
      return '<div class="nm-kv"><span' + (row[5] ? ' class="' + esc(row[5]) + '"' : "") + (row[3] ? ' title="' + esc(row[3]) + '"' : "") + lineAttrs(row[0]) + ">" +
        esc(lineText(row[0])) + "</span><b" +
        (row[4] ? ' class="' + esc(row[4]) + '"' : "") + (row[2] ? ' data-pending="" aria-hidden="true"' : "") + lineAttrs(row[1]) + ">" + esc(lineText(row[1])) + "</b></div>";
    }).join("") + "</div>";
  }

  function signed(n, digits) {
    var v = num(n);
    if (v === null) {
      return "--";
    }
    return (v > 0 ? "+" : v < 0 ? "-" : "") + FMT.number(Math.abs(v).toFixed(digits === undefined ? 1 : digits), NO_GROUP);
  }

  /* A pacing card's verdict and the sentence under it: { chip, chipLang, tone, toneId, text, lang }. */
  function story(chip, tone, toneId, line) {
    return { chip: chip.text, chipLang: chip.lang, tone: tone, toneId: toneId, text: line.text, lang: line.lang };
  }

  function sessionStory(blk) {
    var v = blk && Object.prototype.hasOwnProperty.call(SESSION_VERDICT, blk.verdict) ? blk.verdict : "UNKNOWN";
    var reset = blk ? parseTime(blk.resets_at) : null;
    var line;
    if (v === "LIMITED") {
      line = tLine("limits.story.session.limited", { time: clockText(reset) });
    } else if (v === "AT_RISK") {
      line = tLine("limits.story.session.at_risk", { time: clockText(parseTime(blk.projected_limit_at)), reset: clockText(reset) });
    } else if (v === "SAFE") {
      line = tLine("limits.story.session.safe", { time: clockText(reset) });
    } else if (v === "IDLE") {
      line = tLine("limits.story.session.idle");
    } else {
      line = tLine("limits.story.session.unknown");
    }
    return story(SESSION_VERDICT[v](), v === "LIMITED" ? " is-crit" : v === "AT_RISK" ? " is-warn" : "", toneOf(SESSION_TONE, v), line);
  }

  /* A weekly figure of points for a sentence: one decimal ("12.3"), and the number its plural form is chosen by. */
  function storyPoints(delta) {
    var shown = Math.abs(num(delta) || 0).toFixed(1);
    return { text: FMT.number(shown, NO_GROUP), count: Number(shown) };
  }

  function weeklyStory(blk) {
    var v = blk && Object.prototype.hasOwnProperty.call(WEEKLY_VERDICT, blk.verdict) ? blk.verdict : "UNKNOWN";
    var points = storyPoints(blk ? blk.pace_delta_pp : null);
    var line;
    if (v === "AHEAD") {
      line = { text: tPlural("limits.story.weekly.ahead", points.count, { count: points.text }), lang: tLang("limits.story.weekly.ahead") };
    } else if (v === "BEHIND") {
      line = { text: tPlural("limits.story.weekly.behind", points.count, { count: points.text }), lang: tLang("limits.story.weekly.behind") };
    } else if (v === "ON_PACE") {
      line = tLine("limits.story.weekly.on_pace");
    } else {
      line = tLine("limits.story.weekly.unknown");
    }
    return story(WEEKLY_VERDICT[v](), v === "AHEAD" ? " is-warn" : "", toneOf(WEEKLY_TONE, v), line);
  }

  /* The hidden sentence a pacing card holds until its pacing report answers, as long as the one it waits for, in the page's
   * own words and formats (#98's critic 14): the session's with the clock of noon, a weekly one with the language's 00.0. */
  function pendingStory(kind) {
    if (kind === "session") {
      var noon = new Date(stillNow());
      noon.setHours(12, 0, 0, 0);
      return story(SESSION_VERDICT.UNKNOWN(), "", "neutral", tLine("limits.story.session.pending", { time: clockText(noon.getTime()) }));
    }
    var zeros = FMT.number("12.3", NO_GROUP).replace(/\d/g, "0");
    return story(WEEKLY_VERDICT.UNKNOWN(), "", "neutral",
      { text: tPlural("limits.story.weekly.behind", 12.3, { count: zeros }), lang: tLang("limits.story.weekly.behind") });
  }

  /* Time elapsed against usage: the gap between the two bars is the pace. */
  function meterHTML(elapsedPct, usedPct) {
    var label = t("limits.meter.label", { elapsed: fmtPct(elapsedPct, 1), used: fmtPct(usedPct, 1) });
    return '<div class="nm-meter" role="img" aria-label="' + esc(label) + '">' +
      mixRow(tLine("limits.meter.elapsed"), elapsedPct, fmtPct(elapsedPct)) + mixRow(tLine("limits.meter.used"), usedPct, fmtPct(usedPct)) + "</div>";
  }

  function hourTicks(t0, t1) {
    var out = [];
    var d = new Date(t0);
    d.setMinutes(0, 0, 0);
    d.setHours(d.getHours() + 1);
    for (var t = d.getTime(); t < t1 && out.length < 12; t += 3600000) {
      out.push({ t: t, label: hourText(t) });
    }
    return out;
  }

  function dayTicks(t0, t1) {
    var out = [];
    var d = new Date(t0);
    d.setHours(24, 0, 0, 0);
    while (d.getTime() < t1 && out.length < 9) {
      out.push({ t: d.getTime(), label: lookWeekdays()[(d.getDay() + 6) % 7] });
      d.setDate(d.getDate() + 1);
    }
    return out;
  }

  /* The forecast of a weekly or scoped window, drawn from the average rate so far: from now to the moment it reaches 100 % (that
   * moment is marked) or, if it stays under 100 %, to the reset. The line's value at the reset is the pacing report's
   * projected_end_pct, the figure the cards print as "Projected end", so the line and the figure cannot disagree.
   * Returns {points, reaches (ms, or null when it stays under), end} or null when there is nothing to draw: no window, the
   * limit is already reached, or the report has no projection yet (it needs 5 % of the window). */
  function averageRateForecast(blk, nowMs) {
    var pct = num(blk.percent);
    var end = num(blk.projected_end_pct);
    var t1 = parseTime(blk.resets_at);
    if (pct === null || end === null || t1 === null || nowMs >= t1 || pct >= 100) {
      return null;
    }
    if (end >= 100) {
      var reaches = nowMs + (100 - pct) / (end - pct) * (t1 - nowMs);
      return { points: [[nowMs, pct], [reaches, 100]], reaches: reaches, end: end };
    }
    return { points: [[nowMs, pct], [t1, end]], reaches: null, end: end };
  }

  /* The readings in a window as a line with markers, the even-pace diagonal and the forecast. pending draws the frame alone
   * (the axes, the clock and the diagonal), for a card whose pacing report has not answered. o (#126, the Overview's cost card
   * in a sub-tab's window): sizes, what the chart takes from its host instead of the Limits page's 176 px ({height}: the daily
   * chart's DAILY_SIZES, so it is as tall as the chart it stands in for), its host then .nm-daily; thin, its x labels thinned
   * by width in every language (charts.js' line: a narrow half of a card has no room for every hour). */
  function pacingChart(blk, kind, nowMs, digest, pending, o) {
    o = o || {};
    var t0 = parseTime(blk.window_start), t1 = parseTime(blk.resets_at);
    if (t0 === null || t1 === null || t1 <= t0) {
      return "";
    }
    var pts = (blk.points || []).map(function (p) { return [parseTime(p[0]), num(p[1])]; })
      .filter(function (p) { return p[0] !== null && p[1] !== null; });
    var pct = num(blk.percent);
    var top = Math.max.apply(null, pts.map(function (p) { return p[1]; }).concat([pct || 0, 100]));
    var yMax = Math.ceil(top / 10) * 10;
    var yTicks = [0, 25, 50, 75, 100].map(function (v) { return { v: v, label: FMT.percent(String(v)), limit: v === 100 }; });
    if (yMax > 100) {
      yTicks.push({ v: yMax, label: FMT.percent(String(yMax)) });
    }
    var series = [];
    if (kind !== "session") {
      series.push({ kind: "ideal", points: [[t0, 0], [t1, 100]] });
    }
    var forecast = null;                 // {points, reaches}
    if (!pending && kind === "session" && pct !== null) {
      var limitAt = blk.projected_limit_at ? parseTime(blk.projected_limit_at) : null;
      if (limitAt !== null) {
        forecast = { points: [[nowMs, pct], [limitAt, 100]], reaches: limitAt };
      } else if (num(blk.slope_pct_per_hour) !== null && blk.verdict !== "LIMITED") {
        var left = Math.max(0, (t1 - nowMs) / 3600000);
        forecast = { points: [[nowMs, pct], [t1, Math.min(100, pct + Math.max(0, blk.slope_pct_per_hour) * left)]], reaches: null };
      }
    } else if (!pending && kind !== "session") {
      forecast = averageRateForecast(blk, nowMs);
    }
    var forecastText = "";
    var endTip = "";
    if (forecast) {
      var at = forecast.reaches === null ? "" : clockText(forecast.reaches);
      var reaches = function (attr) {
        return t("limits.chart.reaches", { percent: FMT.percent("100"), time: clockText(forecast.reaches, attr) });
      };
      forecastText = forecast.reaches === null ? "" : reaches(true);
      endTip = forecast.reaches === null ? "" : lookTip(reaches);
      series.push({
        kind: "forecast", points: forecast.points,
        endLabel: forecast.reaches === null ? "" : t("limits.chart.end_label", { percent: FMT.percent("100"), time: at }), endTip: endTip
      });
    }
    var every = Math.max(1, Math.ceil(pts.length / 24));
    var marks = [];
    pts.forEach(function (p, i) {
      if (i % every === 0 || i === pts.length - 1) {
        marks.push({ i: i, tip: lookTip(function (attr) { return t("limits.chart.reading", { time: clockText(p[0], attr), percent: fmtPct(p[1], 1) }); }) });
      }
    });
    series.push({ kind: "actual", points: pts, marks: marks });
    var ticks = kind === "session" ? hourTicks(t0, t1) : dayTicks(t0, t1);
    var count = FMT.number(String(pts.length), NO_GROUP);
    var readings = kind === "session" ? tPlural("limits.chart.session", pts.length, { count: count }) : tPlural("limits.chart.weekly", pts.length, { count: count });
    var label = forecastText ? t("limits.chart.label", { readings: readings, forecast: forecastText }) : readings;
    return chartHost(function (w, size) {
      var height = o.sizes ? (size || chartSizes(null, o.sizes).values).height : 176;
      return CHARTS.line({
        width: w, height: height, xMin: t0, xMax: t1, yMin: 0, yMax: yMax, yTicks: yTicks, xTicks: ticks, thin: !!o.thin,
        marks: nowMs >= t0 && nowMs <= t1 ? [{ t: nowMs, label: tUpper("limits.chart.now") }] : [], series: series, label: label
      });
    }, [digest, kind, nowMs - nowMs % 60000, t0, t1, !!pending], o.sizes ? "nm-daily is-pace" : "nm-line", pending, o.sizes || null);
  }

  /* The facts under a limit. pend marks the rows that come from the pacing report as placeholders. */
  function limitFacts(limit, blk, kind, p, pend) {
    var span = windowSeconds(limit);
    var start = p.reset !== null ? p.reset - span * 1000 : null;
    var none = bareLine("--");
    var days = Math.round(span / 86400), hours = Math.round(span / 3600);
    var rows = [
      [tLine("limits.fact.label.resets"), p.reset === null ? "--" : stampText(p.reset)],
      [tLine("limits.fact.label.resets_in"), p.reset === null ? "--" : fmtRemain(p.remain)],
      [tLine("limits.fact.label.started"), start === null ? "--" : stampText(start)],
      [tLine("limits.fact.label.window"), span >= 86400
        ? { text: tPlural("limits.fact.value.days", days, { count: fmtInt(days) }), lang: tLang("limits.fact.value.days") }
        : { text: tPlural("limits.fact.value.hours", hours, { count: fmtInt(hours) }), lang: tLang("limits.fact.value.hours") }]
    ];
    if (kind === "session" && blk) {
      rows.push([tLine("limits.fact.label.rate"), num(blk.slope_pct_per_hour) === null ? none :
        tLine("limits.fact.value.rate", { points: signed(blk.slope_pct_per_hour) }), pend]);
      if (blk.projected_limit_at) {
        rows.push([tLine("limits.fact.label.limit_at"), clockText(parseTime(blk.projected_limit_at))]);
      }
    }
    if (kind !== "session" && blk) {
      rows.push([tLine("limits.fact.label.budget"), num(blk.daily_budget_pct) === null ? none :
        tLine("limits.fact.value.per_day", { percent: fmtPct(blk.daily_budget_pct, 1) }), pend]);
      rows.push([tLine("limits.fact.label.even"), num(blk.even_daily_pct) === null ? none :
        tLine("limits.fact.value.per_day", { percent: fmtPct(blk.even_daily_pct, 1) }), pend]);
      rows.push([tLine("limits.fact.label.end"), num(blk.projected_end_pct) === null ? tLine("limits.fact.value.needs_time") :
        fmtPct(blk.projected_end_pct, 1), pend]);
      rows.push([tLine("limits.fact.label.clock"), num(blk.pace_delta_pp) === null ? none :
        tLine("limits.fact.value.points", { points: signed(blk.pace_delta_pp) }), pend]);
      var forecast = !pend && p.reset !== null ? averageRateForecast(blk, p.reset - p.remain) : null;
      if (forecast && forecast.reaches !== null) {
        rows.push([tLine("limits.fact.label.limit_at"), clockText(forecast.reaches)]);
      }
    }
    if (kind === "scoped") {
      rows.push([tLine("limits.fact.label.allowance"), num(limit.allowance_pct) === null ? none :
        tLine("limits.fact.value.of_weekly", { percent: fmtPct(limit.allowance_pct) })]);
      rows.push([tLine("limits.fact.label.of_weekly"), num(limit.used_pct_of_weekly) === null ? "--" : fmtPct(limit.used_pct_of_weekly, 1)]);
    }
    rows.push([tLine("limits.fact.label.severity"), SEVERITY_WORDS[severityOf(limit)]()]);
    if (limit.locked_reason) {
      // the usage API's own text (in Overseer marked as data, so it keeps its case among the capitals: #80)
      rows.push([tLine("limits.fact.label.locked"), limit.locked_reason, null, null, overseerLook() ? "nm-data" : null]);
    }
    if (limit.dollars) {
      rows.push([tLine("limits.fact.label.used"), fmtUsd(limit.dollars.used)], [tLine("limits.fact.label.limit"), fmtUsd(limit.dollars.limit)]);
    }
    return kvGrid(rows);
  }

  function pacingCard(limit, blk, kind, entry, nowMs) {
    var p = paceOf(limit, nowMs);
    var pct = num(limit.percent) || 0;
    var waiting = !blk && !entry.data && !entry.error;       // the pacing report has not answered yet: its parts are placeholders
    if (waiting) {
      blk = skelPacingBlock(limit);
    }
    var said = waiting
      ? pendingStory(kind)
      : !blk && !entry.data
        ? story(bareLine(""), "", "", tLine("limits.story.unavailable"))
        : kind === "session" ? sessionStory(blk) : weeklyStory(blk);
    var elapsed = !waiting && blk && num(blk.elapsed_pct) !== null ? blk.elapsed_pct : (p.elapsed === null ? null : p.elapsed * 100);
    var tag = limitTag(limit);
    var meta = limit.scope_model ? tLine("limits.meta.scoped", { name: limit.scope_model }) : kind === "session" ? tLine("limit.meta.session") : tLine("limit.meta.weekly");
    var chart;
    if (blk) {
      chart = pacingChart(blk, kind, nowMs, entry.digest + "|" + limitTag(limit, true).text, waiting) || '<p class="nm-empty">' + tHtml("limits.chart.none") + "</p>";
    } else if (entry.error && !entry.data) {
      chart = '<p class="nm-error" role="status">' + htmlOf(statProblem(entry)) + "</p>";
    } else {
      chart = '<p class="nm-empty">' + tHtml("limits.chart.no_data") + "</p>";
    }
    var hold = waiting ? ' data-pending=""' : "";
    var starbase = starbaseLook() || overseerLook();
    var held = heldOf(limit);                              // the usage guard holds on it, as on the Overview (limitCard)
    var body = '<div class="nm-big-row"><div class="nm-big">' + pctHtml(fmtPct(pct)) + '</div><div class="nm-verdict">' +
      (said.chip ? '<span class="nm-chip solid' + said.tone + '" data-tone="' + said.toneId + '"' + hold + lineLangAttr(said.chipLang) + ">" + esc(said.chip) + "</span>" : "") + "</div></div>" +
      '<p class="nm-story"' + hold + lineLangAttr(said.lang) + ">" + esc(said.text) + "</p>" +
      (elapsed === null ? "" : meterHTML(elapsed, pct)) + chart + limitFacts(limit, blk, kind, p, waiting);
    return '<section class="nm-card span-6' + (held ? " is-crit" : sevClass(limit)) + '" data-limit="' + esc(limit.kind) + '"' + (held ? ' data-held=""' : "") +
      ' aria-label="' + esc(limitTag(limit, true).text) + '"><div class="nm-card-in">' +
      '<div class="nm-card-t"><span class="nm-tag"' + lineAttrs(tag) + ">" + esc(tag.text) + "</span>" + starbaseSevWord(limit, held) + capTag(held) +
      '<span class="nm-meta-t"' + lineAttrs(meta) + ">" + esc(meta.text) + "</span>" + (starbase || held ? "" : sevWord(sevClass(limit))) + "</div>" + body + "</div></section>";
  }

  /* The credits card's body. pending is the placeholder, the shape of the common case (credits off). */
  function spendCardBody(spend, pending) {
    if (pending) {
      return '<p class="nm-empty" data-pending="">' + tHtml("limits.credits.off") + "</p>" +
        '<p class="nm-note nm-disc" data-pending="">' + tHtml("limits.credits.when_on") + "</p>";
    }
    if (spend && spend.enabled) {
      return '<div class="nm-big-row"><div class="nm-big m">' + esc(fmtMoney(spend.used, spend.currency)) + '</div><div class="nm-facts"><span>' +
        tHtml("limits.credits.of", { limit: fmtMoney(spend.limit, spend.currency) }) + "</span><span>" + tHtml("limits.credits.used", { percent: fmtPct(spend.percent) }) +
        "</span></div></div>" +
        '<div class="nm-cells" aria-hidden="true">' + cellsHTML(24, num(spend.percent) || 0) + "</div>" +
        '<p class="nm-note nm-disc">' + tHtml("limits.credits.real") + "</p>";
    }
    return '<p class="nm-empty">' + tHtml("limits.credits.off") + "</p>" +
      '<p class="nm-note nm-disc">' + tHtml("limits.credits.when_on") + "</p>";
  }

  function limitsPage() {
    var pe = statEntry("pacing");
    var pd = pe.data;
    var u = usage();
    var s = st();
    var nowMs = (pd && parseTime(pd.now)) || Date.now();
    var waiting = s ? "ready" : "pending";
    var session = limitOf("session"), weekly = limitOf("weekly_all"), scoped = scopedLimits();
    var cards = [];
    if (session) {
      cards.push(cardPart("limit-session", waiting, [pe], function () { return pacingCard(session, pd ? pd.session : null, "session", pe, nowMs); }));
    }
    if (weekly) {
      cards.push(cardPart("limit-weekly", waiting, [pe], function () { return pacingCard(weekly, pd ? pd.weekly : null, "weekly", pe, nowMs); }));
    }
    scoped.forEach(function (limit, i) {
      cards.push(cardPart("limit-scoped-" + i, waiting, [pe], function () {
        return pacingCard(limit, pd ? matchScoped(pd.scoped, limit, i) : null, "scoped", pe, nowMs);
      }));
    });
    if (!cards.length) {
      cards.push(cardPart("limit-none", "ready", [], function () { return emptyLimitCard(tLine("limits.none.tag"), tLine("limits.none.meta"), "limits"); }));
    }
    var spendCard = card({ key: "credits", title: tLine("limits.credits.title"), meta: tLine("limits.credits.meta"), cls: "is-real",
      body: spendCardBody(u && u.spend, !!(u && u.skeleton)) });
    var breakdown = u && u.breakdown ? u.breakdown : [];
    var colours = ["main", "alt", "dim"];
    var stack = breakdown.length
      ? CHARTS.stackedBar(breakdown.map(function (r, i) {
        return { value: r.percent, cls: colours[i % 3], tip: t("limits.surfaces.tip", { name: String(r.name || r.key || ""), percent: fmtPct(r.percent) }) };
      }), { width: 520, height: 16, label: t("limits.surfaces.label") })
      : '<p class="nm-empty">' + tHtml("limits.surfaces.none") + "</p>";
    var legend = breakdown.map(function (r) {
      return mixRow(nameLine(lookUpper(String(r.name || r.key || ""))), r.percent, fmtPct(r.percent));
    }).join("");
    var surfaceCard = card({
      key: "surfaces", title: tLine("limits.surfaces.title"), meta: tLine("limits.surfaces.meta"),
      body: '<div class="nm-stack-wrap">' + stack + '</div><div class="nm-legend">' + legend + "</div>"
    });
    var odd = (cards.length % 2) === 1;
    if (odd) {
      cards.push(cardPart("credits-surfaces", waiting, [], function () { return '<div class="nm-colstack span-6">' + spendCard + surfaceCard + "</div>"; }));
    } else {
      cards.push(cardPart("credits", waiting, [], function () { return spendCard.replace('class="nm-card is-real"', 'class="nm-card span-6 is-real"'); }));
      cards.push(cardPart("surfaces", waiting, [], function () { return surfaceCard.replace('class="nm-card"', 'class="nm-card span-6"'); }));
    }
    return pageModel("limits", "nm-pgrid", cards, { stale: staleBanner([pe]) });
  }

  // ── Cost & value ────────────────────────────────────────────────────────────────

  function cacheHitOf(tokens) {
    var t = tokens || {};
    var prompt = (t.input || 0) + (t.cache_read || 0) + (t.cache_write || 0);
    return prompt > 0 ? t.cache_read / prompt : null;
  }

  /* A row of the windows table: the window's words (Nostromo and Night City set them in capitals, #99's rule) and, in their
   * title, its times. */
  function windowRow(name, w) {
    var label = Object.prototype.hasOwnProperty.call(WINDOW_LABEL, name) ? WINDOW_LABEL[name]() :
      bareLine(gatesLook() ? labelCase(name) : FMT.upper(name, "en"));
    var title = !w.start ? t("cost.windows.since_start")
      : w.end ? t("format.range", { start: stampText(parseTime(w.start), true), end: stampText(parseTime(w.end), true) })
      : t("cost.windows.to_now", { start: stampText(parseTime(w.start), true) });
    var lead = '<td class="lead"' + lineAttrs(label) + ' title="' + esc(title) + '">' + esc(label.text) + "</td>";
    if (w.start && w.end && w.start === w.end) {
      var closed = tLine("cost.windows.not_open");
      return "<tr>" + lead + '<td colspan="5" class="r nm-closed"' + lineAttrs(closed) + ">" + esc(closed.text) + "</td></tr>";
    }
    var tk = w.tokens || {};
    var saved = Math.max(0, (num(w.nocache_cost_usd) || 0) - (num(w.cost_usd) || 0));
    return '<tr class="' + (name === "cycle" ? "is-today" : "") + '">' + lead + '<td class="r">' + esc(fmtInt(w.requests)) +
      '</td><td class="r">' + esc(fmtCount(tk.total)) + '</td><td class="r">' + esc(fmtRate(cacheHitOf(tk))) +
      '</td><td class="r">' + esc(fmtUsd(saved)) + '</td><td class="r v">' + esc(fmtUsd(w.cost_usd)) + "</td></tr>";
  }

  /* "N requests" under a figure, as a line. */
  function requestsLine(count) {
    return { text: tPlural("cost.requests", countOf(count), { count: fmtInt(count) }), lang: tLang("cost.requests") };
  }

  function valueCard(d) {
    var v = d.value, plan = d.plan;
    var price = num(plan.price_usd);
    var mult = num(v.multiplier);
    var projected = num(v.projected_cycle_cost_usd);
    var body;
    if (price === null) {
      // the link's word is the sidebar's; marked with its own language where it is not the sentence's
      var linkLang = tLang("shell.nav.settings");
      var link = markup('<a href="#settings"' + (linkLang !== tLang("cost.value.set_price") ? ' lang="' + esc(linkLang) + '"' : "") + ">" + esc(t("shell.nav.settings")) + "</a>");
      body = '<div class="nm-big-row"><div class="nm-big h">' + esc(fmtUsd(v.cycle_cost_usd)) + '</div><div class="nm-facts"><span>' + tHtml("cost.value.this_cycle") + "</span><span>" +
        tHtml("overview.cost.price_unknown") + "</span></div></div>" +
        '<p class="nm-note">' + tHtml("cost.value.set_price", { settings: link }) + "</p>";
    } else {
      // the note under the bar: what a cell stands for (#98's ratio note, the plan by planWords), then where the price came from
      var scale = ratioNoteLine(mult, planWords(plan));
      var priceNote = lineWith(plan.price_source === "override"
        ? tLine("cost.value.note_override", { scale: scale.text, price: fmtPlanPrice(price) })
        : tLine("cost.value.note_detected", { scale: scale.text, price: fmtPlanPrice(price) }), [scale, planUnknown(plan) ? tLine("plan.unknown") : null]);
      body = '<div class="nm-big-row"><div class="nm-big h">' + esc(fmtMult(mult)) + '</div><div class="nm-facts"><span>' + tHtml("cost.value.this_cycle") + "</span><span>" +
        tHtml("overview.cost.your_plan") + "</span></div></div>" +
        (mult === null ? "" : ratioCells(mult, t("overview.cost.ratio_label", { multiple: fmtMult(mult) }), d.skeleton ? 12 : 0)) +
        '<p class="nm-note"' + lineAttrs(priceNote) + ">" + esc(priceNote.text) + "</p>" +
        kvGrid([
          [tLine("cost.value.cycle_so_far"), fmtUsd(v.cycle_cost_usd)],
          [tLine("cost.value.projected"), projected === null ? tLine("cost.value.needs_hour")
            : tLine("cost.value.projected_value", { amount: fmtUsd(projected), multiple: fmtMult(projected / price) })],
          [tLine("cost.value.cycle"), rangeText(v.cycle_start, v.cycle_end)],
          [tLine("cost.value.plan"), tLine("cost.value.per_month", { price: fmtPlanPrice(price) })]
        ], "is-one");
    }
    return card({ key: "value", title: tLine("cost.value.title"), meta: tLine("cost.value.meta"), cls: "span-5", id: "value",
      body: body + '<p class="nm-note nm-disc">' + tHtml("overview.cost.basis") + "</p>" });
  }

  function monthLabel(ym, attr) {
    var m = /^(\d{4})-(\d{2})$/.exec(String(ym || ""));
    if (!m) {
      return String(ym || "");
    }
    return attr ? FMT.upper(FMT.monthYear(m[1], +m[2] - 1)) : lookUpper(lookFmt().monthYear(m[1], +m[2] - 1));
  }

  function monthlyCard(d, e) {
    var rows = (d.monthly || []).map(function (m, i, all) {
      var last = i === all.length - 1;
      var mult = num(m.multiplier);
      var tip = lookTip(function (attr) {
        var month = last ? t("cost.monthly.so_far", { month: monthLabel(m.month, attr) }) : monthLabel(m.month, attr);
        return mult === null
          ? tPlural("cost.monthly.tip_no_plan", countOf(m.requests), { month: month, cost: fmtUsdExact(m.cost_usd), count: fmtInt(m.requests), tokens: fmtCount(m.tokens) })
          : tPlural("cost.monthly.tip", countOf(m.requests), { month: month, cost: fmtUsdExact(m.cost_usd), multiple: fmtMult(mult), count: fmtInt(m.requests),
            tokens: fmtCount(m.tokens) });
      });
      return { label: monthLabel(m.month), value: num(m.cost_usd) || 0, text: fmtUsdShort(m.cost_usd) + (mult === null ? "" : " · " + fmtMult(mult)), tip: tip, alt: last };
    });
    var body = rows.length
      ? chartHost(function (w) {
        return CHARTS.hbars(rows, { width: w, labelWidth: 64, fitLabels: true, valueWidth: 118, label: t("cost.monthly.label") });
      }, [e.digest, "monthly"], "nm-hbars") + '<p class="nm-note">' + tHtml("cost.monthly.note") + "</p>"
      : '<p class="nm-empty">' + tHtml("cost.monthly.none") + "</p>";
    return card({ key: "monthly", title: tLine("cost.monthly.title"), meta: tLine("cost.monthly.meta"), cls: "span-7", body: body });
  }

  // A row the report names by an id, not a name (#102): the folded rest, a folder unknown or temporary. A word of the page's,
  // never a name, as { text, lang } (lang: English's where the catalog lacks it); one literal key a line.
  var ROW_WORDS = {
    other: function () { return { text: t("cost.breakdown.other"), lang: tLang("cost.breakdown.other") }; },
    "(unknown)": function () { return { text: t("cost.breakdown.unknown"), lang: tLang("cost.breakdown.unknown") }; },
    "(temp)": function () { return { text: t("cost.breakdown.temp"), lang: tLang("cost.breakdown.temp") }; }
  };

  /* The page's word for a breakdown row's id, or null for a row with a name of its own (a model, a folder). */
  function rowWord(r) {
    var id = r.model ? "" : r.folder !== undefined ? r.folder : r.project;
    return typeof id === "string" && Object.prototype.hasOwnProperty.call(ROW_WORDS, id) && (id !== "(unknown)" || r.folder !== undefined)
      ? ROW_WORDS[id]() : null;
  }

  /* A breakdown's rows for the bar chart: a name (a model, a folder: data, as written, marked as a name off English) or the
   * page's own word for a row with none, its cost and share, and its tip. An id row's tip outside English leaves the id out
   * (#102: it is English); English keeps it, as before. */
  function breakdownList(rows, key, noun) {
    var list = rows.slice(0, 12).map(function (r) {
      var share = (num(r.share) || 0) * 100;
      var word = rowWord(r);
      var where = word && I18N.language !== "en" ? "" : r.folder || r.project || "";
      var name = (word && word.text) || r.name || r.model || "";
      var unknown = name ? null : { text: t("cost.breakdown.unknown"), lang: tLang("cost.breakdown.unknown") };
      return {
        label: unknown ? unknown.text : name, value: num(r.cost_usd) || 0, text: fmtUsd(r.cost_usd) + " · " + fmtPct(share),
        tip: where && noun === "folder"
          ? tPlural("cost.breakdown.tip_where", countOf(r.requests), { name: name, cost: fmtUsdExact(r.cost_usd), share: fmtPct(share, 1), count: fmtInt(r.requests),
            tokens: fmtCount(r.tokens), where: where })
          : tPlural("cost.breakdown.tip", countOf(r.requests), { name: name, cost: fmtUsdExact(r.cost_usd), share: fmtPct(share, 1), count: fmtInt(r.requests),
            tokens: fmtCount(r.tokens) }),
        name: !!name && !word && I18N.language !== "en",
        lang: (word || unknown || {}).lang
      };
    });
    return { list: list, more: Math.max(0, rows.length - list.length) };
  }

  function breakdownCard(title, meta, rows, e, key, noun, extraHtml) {
    var b = breakdownList(rows, key, noun);
    var body = b.list.length
      ? chartHost(function (w) {
        return CHARTS.hbars(b.list, { width: w, valueWidth: 124, label: title });
      }, [e.digest, key], "nm-hbars") + (b.more ? '<p class="nm-note">' + tHtmlPlural("cost.breakdown.more", b.more, { count: fmtInt(b.more) }) + "</p>" : "")
      : '<p class="nm-empty">' + tHtml("cost.breakdown.none") + "</p>";
    return body + (extraHtml || "");
  }

  function sessionsTable(list) {
    if (!list.length) {
      return '<p class="nm-empty">' + tHtml("cost.sessions.none") + "</p>";
    }
    var rows = list.slice(0, 5);
    // The folder column is as wide as the longest folder name needs (a column of a fixed table takes its width in percent: a
    // character is about 1.3 % of the 600 px a table has at its narrowest), up to 40 %, so a name is cut with an ellipsis only
    // when the table really has no room; the session title takes what is left. Titles and folders are data: marked as names
    // off English (translate="no"); English keeps its markup.
    var longest = rows.reduce(function (n, r) { return Math.max(n, String(r.project_name || r.project || "").length); }, 0);
    var folderPct = clamp(Math.ceil((longest + 2) * 1.3), 14, 40);
    var mark = lineAttrs(nameLine(""));
    return '<div class="nm-table-wrap"><table class="nm-table nm-fixed"><caption class="nm-sr">' + tHtml("cost.sessions.caption") + "</caption>" +
      '<colgroup><col class="c-rank"><col class="c-title"><col class="c-folder" style="width:' + folderPct + '%"><col class="c-num"><col class="c-num"></colgroup>' +
      '<thead><tr><th scope="col">#</th><th scope="col">' + tHtml("cost.head.session") + '</th><th scope="col">' + tHtml("cost.head.folder") + '</th><th scope="col" class="r">' +
      tHtml("cost.head.api_equiv") + '</th><th scope="col" class="r">' + tHtml("cost.head.requests") + "</th></tr></thead><tbody>" +
      rows.map(function (r, i) {
        var title = r.title || t("cost.sessions.untitled");
        var models = (r.models || []).join(", ");
        var tip = r.prs
          ? tPlural("cost.sessions.tip_prs", countOf(r.prs), { title: title, models: models, count: fmtInt(r.prs), cost: fmtUsd(r.subagent_cost_usd) })
          : t("cost.sessions.tip", { title: title, models: models, cost: fmtUsd(r.subagent_cost_usd) });
        var titleMark = r.title ? mark : lineLangAttr(tLang("cost.sessions.untitled"));
        return "<tr><td>" + (i + 1) + '</td><td class="lead nm-trunc"' + titleMark + ' title="' + esc(tip) + '">' + esc(title) + '</td><td class="nm-trunc"' + mark +
          ' title="' + esc(r.project || "") + '">' + esc(r.project_name || r.project || "") +
          '</td><td class="r v">' + esc(fmtUsd(r.cost_usd)) + '</td><td class="r">' + esc(fmtInt(r.requests)) + "</td></tr>";
      }).join("") + "</tbody></table></div>";
  }

  /* winCost null: the window's report is not in, and the note is a placeholder (hidden text of the length the real note has).
   * failed: the report is not coming (it failed and there is no older one), so the note is settled text, not a placeholder
   * that would wait for ever. */
  function costToolbar(pick, winCost, failed) {
    var gone = failed && winCost === null;
    var waiting = winCost === null && !gone;
    var phrase = entryOf(WINDOW_PHRASE, pick, "cycle")();
    var note = lineWith(gone ? tLine("window.not_loaded", { window: phrase.text })
      : tLine("cost.toolbar.note", { window: phrase.text, amount: waiting ? COST_NOTE_PLACEHOLDER : fmtUsd(winCost) }), [phrase]);
    var lead = tLine("cost.toolbar.lead");
    return '<div class="nm-toolbar wide"><span class="nm-toolbar-k"' + lineAttrs(lead) + ">" + esc(lead.text) + "</span>" +
      seg("cost-window", tLine("cost.toolbar.label"), segLines(WINDOW_SEG), pick) +
      '<span class="nm-toolbar-n"' + (waiting ? ' data-pending="" aria-hidden="true"' : "") + lineAttrs(note) + ">" + esc(note.text) + "</span></div>";
  }

  function costPage() {
    if (limitsOnly()) {
      return noActivityPage("cost");
    }
    var e = statEntry("cost", { window: S.ui.costWindow });
    var d = e.data;
    // The parts that do not depend on the window (the plan multiple, the months, the windows table, the top sessions) are
    // drawn from the newest report of any window while this window's is on its way; the breakdowns wait for their own.
    var src = d ? e : lastGoodEntry("cost");
    var base = src ? src.data : skelCost();
    var whole = src ? "ready" : entryState([e]);
    var broken = d ? "ready" : entryState([e]);
    var skel = !d;
    var b = d ? d.breakdowns : skelCost().breakdowns;
    var pick = S.ui.costWindow;
    var s = st();
    var u = usage();
    var cards = [];
    cards.push(cardPart("value", whole, [e], function () { return valueCard(base); }));
    cards.push(cardPart("monthly", whole, [e], function () { return monthlyCard(base, src || e); }));
    cards.push(cardPart("windows", whole, [e], function () {
      return card({
        key: "windows", title: tLine("cost.windows.title"), meta: tLine("cost.windows.meta"), cls: "wide",
        body: '<div class="nm-table-wrap"><table class="nm-table"><caption class="nm-sr">' + tHtml("cost.windows.caption") + '</caption><thead><tr><th scope="col">' +
          tHtml("cost.head.window") + '</th><th scope="col" class="r">' + tHtml("cost.head.requests") + '</th><th scope="col" class="r">' + tHtml("cost.head.tokens") + "</th>" +
          '<th scope="col" class="r">' + tHtml("cost.head.cache_hit") + '</th><th scope="col" class="r">' + tHtml("cost.head.saved") + '</th><th scope="col" class="r">' +
          tHtml("cost.head.api_equiv") + "</th></tr></thead><tbody>" +
          WINDOW_ORDER.map(function (name) { return windowRow(name, base.windows[name]); }).join("") + "</tbody></table></div>"
      });
    }));
    var winCost = src ? num(base.windows[pick] && base.windows[pick].cost_usd) : null;
    cards.push(part("toolbar", costToolbar(pick, winCost, whole === "error")));
    cards.push(cardPart("by-model", broken, [e], function () {
      return card({ key: "by-model", title: tLine("cost.by_model.title"), meta: tLine("cost.by_model.meta"), cls: "span-6",
        body: breakdownCard(t("cost.by_model.title"), "", b.by_model, e, "model", "model") });
    }));
    var launch = S.ui.folderMode === "launch";
    cards.push(cardPart("by-folder", broken, [e], function () {
      var title = launch ? tLine("cost.by_launch.title") : tLine("cost.by_folder.title");
      return card({
        key: "by-folder", title: title, cls: "span-6",
        metaHtml: seg("folder-mode", tLine("cost.folder_mode.label"), [["folder", tLine("cost.folder_mode.folder")], ["launch", tLine("cost.folder_mode.launch")]],
          S.ui.folderMode),
        body: breakdownCard(title.text, "", launch ? b.by_project : b.by_folder, e, launch ? "launch" : "folder", launch ? "launch" : "folder",
          '<p class="nm-note">' + (launch ? tHtml("cost.by_launch.note", { product: nameInLine(CLAUDE_CODE) }) : tHtml("cost.by_folder.note")) + "</p>")
      });
    }));
    var main = b.by_thread.main, sub = b.by_thread.subagent;
    var threadTotal = (num(main.cost_usd) || 0) + (num(sub.cost_usd) || 0);
    var share = function (v) { return threadTotal > 0 ? (num(v) || 0) / threadTotal * 100 : 0; };
    var threadShare = function (half) {
      return { text: tPlural("cost.threads.share", countOf(half.requests), { percent: fmtPct(share(half.cost_usd)), count: fmtInt(half.requests) }),
        lang: tLang("cost.threads.share") };
    };
    cards.push(cardPart("threads", broken, [e], function () {
      return card({
        key: "threads", title: tLine("cost.threads.title"), meta: tLine("cost.threads.meta"), cls: "span-4",
        body: CHARTS.stackedBar([
          { value: num(main.cost_usd) || 0, cls: "main", tip: t("cost.threads.tip_main", { cost: fmtUsdExact(main.cost_usd) }) },
          { value: num(sub.cost_usd) || 0, cls: "alt", tip: t("cost.threads.tip_sub", { cost: fmtUsdExact(sub.cost_usd) }) }
        ], { width: 300, height: 14, label: t("cost.threads.label") }) +
          '<div class="nm-stats">' +
          statTile("thread-main", tLine("cost.threads.main"), fmtUsd(main.cost_usd), { sub: threadShare(main) }) +
          statTile("thread-sub", tLine("cost.threads.sub"), fmtUsd(sub.cost_usd), { sub: threadShare(sub) }) + "</div>"
      });
    }));
    var haikuCost = (num(b.haiku.main.cost_usd) || 0) + (num(b.haiku.subagent.cost_usd) || 0);
    var haikuReq = (num(b.haiku.main.requests) || 0) + (num(b.haiku.subagent.requests) || 0);
    var chosenCost = d ? num(d.windows[pick] && d.windows[pick].cost_usd) : null;
    var haikuShare = skel ? 0 : chosenCost > 0 ? haikuCost / chosenCost * 100 : null;
    cards.push(cardPart("haiku", broken, [e], function () {
      // the model's name plain in the title, which a theme's entrance types (no span inside it)
      return card({
        key: "haiku", title: tLine("cost.haiku.title", { model: HAIKU }), meta: tLine("cost.haiku.meta"), cls: "span-4",
        body: '<div class="nm-stats">' + statTile("haiku-share", tLine("cost.haiku.share", { model: HAIKU }), haikuShare === null ? "--" : fmtPct(haikuShare, 1), {
          big: true, bar: haikuShare, sub: requestsLine(haikuReq), cls: "is-wide"
        }) + statTile("haiku-main", tLine("cost.threads.main"), fmtUsd(b.haiku.main.cost_usd), { sub: requestsLine(b.haiku.main.requests) }) +
          statTile("haiku-sub", tLine("cost.threads.sub"), fmtUsd(b.haiku.subagent.cost_usd), { sub: requestsLine(b.haiku.subagent.requests) }) + "</div>"
      });
    }));
    var fast = b.fast || { requests: 0, cost_usd: 0 };
    cards.push(cardPart("fast", broken, [e], function () {
      // The note is the same words before the report, with no fast-mode request and with some, so the card is as tall in all
      // three and only its tone changes (a note that said something else per state wrapped to another line count).
      return card({
        key: "fast", title: tLine("cost.fast.title"), meta: tLine("cost.fast.meta"), cls: "span-4" + (fast.requests > 0 ? " is-warn" : ""),
        body: '<div class="nm-stats">' + statTile("fast-mode", tLine("cost.fast.requests"), fmtInt(fast.requests), {
          big: true, sub: tLine("cost.api_equivalent", { amount: fmtUsd(fast.cost_usd) }), cls: "is-wide" }) + "</div>" +
          '<div class="nm-callout' + (fast.requests > 0 ? " is-warn" : "") + '" role="note"' + (skel ? ' data-pending=""' : "") + ">" +
          tHtml("cost.fast.note", { lead: boldLead(tHtml("cost.fast.heads_up")) }) + "</div>"
      });
    }));
    cards.push(cardPart("sessions", whole, [e], function () {
      return card({ key: "sessions", title: tLine("cost.sessions.title"), meta: tLine("cost.sessions.meta"), cls: "span-8", body: sessionsTable(base.top_sessions_week || []) });
    }));
    var spend = (base.spend && !base.skeleton) ? base.spend : (u && u.spend);
    cards.push(cardPart("credits", s ? "ready" : "pending", [], function () {
      return card({
        key: "credits", title: tLine("limits.credits.title"), meta: tLine("limits.credits.meta"), cls: "span-4 is-real",
        body: spendCardBody(spend, !!(u && u.skeleton)) + '<p class="nm-note nm-disc">' + tHtml("cost.credits.only_real") + "</p>"
      });
    }));
    if (s && s.unpriced_models && s.unpriced_models.length) {
      cards.push(cardPart("unpriced", "ready", [], function () {
        return card({ key: "unpriced", title: tLine("cost.unpriced.title"), meta: tLine("cost.unpriced.meta"), cls: "wide",
          body: '<ul class="nm-supp">' + s.unpriced_models.map(function (id) { return "<li" + lineAttrs(nameLine(id)) + ">" + esc(id) + "</li>"; }).join("") + "</ul>" });
      }));
    }
    return pageModel("cost", "nm-pgrid", cards, { problem: problemBanner([e]), stale: staleBanner([e]) });
  }

  // ── Efficiency ──────────────────────────────────────────────────────────────────

  /* A block of any content (a chart, a table) with one explanation, like a stat tile. label may be a line. */
  function statBlock(key, label, inner) {
    var why = whyLine(key);
    return '<div class="nm-stat is-block" role="group" tabindex="0" data-fid="stat-' + key + '" data-tip="' + esc(why.text) + '" title="' + esc(why.text) +
      '" aria-labelledby="stat-k-' + key + '" aria-describedby="why-' + key + '"><div class="nm-stat-k" id="stat-k-' + key + '"' + lineAttrs(label) + ">" +
      esc(lineText(label)) + "</div>" + inner + '<span class="nm-why nm-sr" id="why-' + key + '"' + lineAttrs(why) + ">" + esc(why.text) + "</span></div>";
  }

  function pct100(ratio) {
    var n = num(ratio);
    return n === null ? null : n * 100;
  }

  /* The built-in tools' rows: the ten most used by their names (data, marked as names off English), the rest in one row of the
   * page's own words ("2 other built-in tools"), which keeps the catalog's case (a theme's CSS sets the chart's capitals, #99's
   * critic 10) and its language (charts.js marks it lang="en" where English stands in). Outside English that row is never cut
   * (whole: the label column grows to it, so a translation shows whole); English's is cut in its middle where its column is too
   * narrow, as it always was (#99's review: English draws as before, byte for byte). */
  function toolRows(list) {
    var shown = list.slice(0, 10);
    var rest = list.slice(10);
    var named = I18N.language !== "en";
    var rows = shown.map(function (tool) {
      return { label: tool.name, value: tool.count, text: fmtInt(tool.count), name: named,
        tip: tPlural("efficiency.tool_mix.calls", countOf(tool.count), { name: tool.name, count: fmtInt(tool.count) }) };
    });
    if (rest.length) {
      var sum = rest.reduce(function (a, tool) { return a + tool.count; }, 0);
      var other = tPlural("efficiency.tool_mix.other", rest.length, { count: fmtInt(rest.length) });
      rows.push({ label: other, value: sum, text: fmtInt(sum), alt: true, whole: I18N.language !== "en", lang: tLang("efficiency.tool_mix.other"),
        tip: tPlural("efficiency.tool_mix.calls", countOf(sum), { name: other, count: fmtInt(sum) }) });
    }
    return rows;
  }

  /* The effort mix's rows. The effort levels as Claude Code names them, its setting's own values (low, medium, high, xhigh):
   * names, as written, marked as names off English (#99's owner question 1, its default). The report's own id "default"
   * (requests with no level set) is a word of the page's (#102), never a name, marked English where the catalog lacks it. */
  function effortRows(list) {
    var named = I18N.language !== "en";
    return list.map(function (x) {
      var level = x.effort === "default" ? t("efficiency.effort.default") : x.effort;
      return { label: level, value: num(x.cost_usd) || 0, text: fmtUsd(x.cost_usd), name: named && x.effort !== "default",
        lang: x.effort === "default" ? tLang("efficiency.effort.default") : undefined,
        tip: tPlural("efficiency.effort.tip", countOf(x.requests), { effort: level, cost: fmtUsdExact(x.cost_usd), count: fmtInt(x.requests) }) };
    });
  }

  /* The Efficiency page's cards, one part each. state is how the report is doing; d is the report, or the placeholder shape. */
  function efficiencyCards(d, e, state) {
    var c = d.cache, th = d.thinking, cx = d.context, cp = d.compactions, tools = d.tools, pr = d.productivity, w = d.web;
    var cards = [];
    var prompt = (c.fresh_input_tokens || 0) + (c.read_tokens || 0) + (c.write_tokens || 0);
    var named = I18N.language !== "en";
    function add(key, build) {
      cards.push(cardPart(key, state, [e], build));
    }
    add("cache", function () {
      return card({
        key: "cache", title: tLine("efficiency.cache.title"), meta: tLine("efficiency.cache.meta"), cls: "span-4",
        body: '<div class="nm-stats">' +
          statTile("cache-hit", tLine("efficiency.cache.hit"), fmtRate(c.hit_rate), { big: true, bar: pct100(c.hit_rate), cls: "is-wide" }) +
          statTile("cache-saved", tLine("efficiency.cache.saved"), fmtUsd(c.saved_usd), { big: true, sub: tLine("efficiency.cache.list_prices"), cls: "is-wide" }) +
          statTile("cache-read", tLine("efficiency.cache.reads"), fmtCount(c.read_tokens), { sub: fmtInt(c.read_tokens) }) +
          statTile("cache-fresh", tLine("efficiency.cache.fresh"), fmtCount(c.fresh_input_tokens), { sub: fmtInt(c.fresh_input_tokens) }) +
          statTile("cache-write-5m", tLine("efficiency.cache.writes_5m"), fmtCount(c.write_5m_tokens), { sub: fmtInt(c.write_5m_tokens) }) +
          statTile("cache-write-1h", tLine("efficiency.cache.writes_1h"), fmtCount(c.write_1h_tokens), { sub: fmtInt(c.write_1h_tokens) }) + "</div>" +
          (prompt > 0 ? CHARTS.stackedBar([
            { value: c.read_tokens, cls: "main", tip: t("efficiency.cache.tip_read", { tokens: fmtInt(c.read_tokens) }) },
            { value: c.write_tokens, cls: "alt", tip: t("efficiency.cache.tip_written", { tokens: fmtInt(c.write_tokens) }) },
            { value: c.fresh_input_tokens, cls: "dim", tip: t("efficiency.cache.tip_fresh", { tokens: fmtInt(c.fresh_input_tokens) }) }
          ], { width: 300, height: 12, label: t("efficiency.cache.label") }) +
          '<p class="nm-note">' + tHtml("efficiency.cache.note") + "</p>" : "")
      });
    });
    add("thinking", function () {
      return card({
        key: "thinking", title: tLine("efficiency.thinking.title"), meta: tLine("efficiency.thinking.meta"), cls: "span-4",
        body: '<div class="nm-stats">' +
          statTile("thinking-share", tLine("efficiency.thinking.share"), fmtRate(th.share), { big: true, bar: pct100(th.share), cls: "is-wide" }) +
          statTile("thinking-tokens", tLine("efficiency.thinking.tokens"), fmtCount(th.thinking_tokens), { sub: fmtInt(th.thinking_tokens) }) +
          statTile("output-tokens", tLine("efficiency.thinking.output"), fmtCount(th.output_tokens), { sub: fmtInt(th.output_tokens) }) + "</div>"
      });
    });
    add("compactions", function () {
      return card({
        key: "compactions", title: tLine("efficiency.compactions.title"), meta: tLine("efficiency.compactions.meta"), cls: "span-4",
        body: '<div class="nm-stats">' +
          statTile("compactions", tLine("efficiency.compactions.total"), fmtInt(cp.count), {
            big: true, sub: tLine("efficiency.compactions.split", { auto: fmtInt(cp.auto), manual: fmtInt(cp.manual) }), cls: "is-wide" }) +
          statTile("compactions-day", tLine("efficiency.compactions.per_day"), num(cp.per_active_day) === null ? "--" : FMT.number(cp.per_active_day.toFixed(2), NO_GROUP)) +
          statTile("active-days", tLine("efficiency.compactions.active_days"), fmtInt(d.active_days)) +
          // Claude Code's own count when it compacted, not the API's per-request count under Context size: the two can differ.
          statTile("compact-pre", tLine("efficiency.compactions.size"), cp.avg_pre_tokens === null ? "--" : fmtCount(cp.avg_pre_tokens), {
            sub: tLine("efficiency.compactions.size_note", { product: CLAUDE_CODE }) }) + "</div>"
      });
    });
    var cmax = num(cx.max) || 0;
    var ctxBar = function (v) { return cmax > 0 && num(v) !== null ? v / cmax * 100 : 0; };
    add("context", function () {
      return card({
        key: "context", title: tLine("efficiency.context.title"), meta: tLine("efficiency.context.meta"), cls: "span-6",
        body: '<div class="nm-stats is-quad">' +
          statTile("ctx-avg", tLine("efficiency.context.avg"), cx.avg === null ? "--" : fmtCount(cx.avg), { big: true, bar: ctxBar(cx.avg) }) +
          statTile("ctx-p50", tLine("efficiency.context.p50"), cx.p50 === null ? "--" : fmtCount(cx.p50), { big: true, bar: ctxBar(cx.p50) }) +
          statTile("ctx-p95", tLine("efficiency.context.p95"), cx.p95 === null ? "--" : fmtCount(cx.p95), { big: true, bar: ctxBar(cx.p95) }) +
          statTile("ctx-max", tLine("efficiency.context.max"), cx.max === null ? "--" : fmtCount(cx.max), { big: true, bar: cx.max === null ? 0 : 100 }) + "</div>" +
          '<p class="nm-note">' + tHtmlPlural("efficiency.context.note", countOf(cx.requests), { count: fmtInt(cx.requests), product: nameInLine(CLAUDE_CODE) }) + "</p>"
      });
    });
    add("tools", function () {
      return card({
        key: "tools", title: tLine("efficiency.tools.title"), meta: tLine("efficiency.tools.meta"), cls: "span-6",
        body: '<div class="nm-stats">' +
          statTile("tool-total", tLine("efficiency.tools.total"), fmtInt(tools.total), { big: true }) +
          statTile("tool-errors", tLine("efficiency.tools.errors"), fmtInt(tools.errors), { big: true }) +
          statTile("tool-rate", tLine("efficiency.tools.rate"), tools.error_rate === null ? "--" : fmtRate(tools.error_rate, 1), { big: true, bar: pct100(tools.error_rate) }) + "</div>"
      });
    });
    var builtin = toolRows(tools.builtin || []);
    var mcp = (tools.mcp || []).map(function (m) {
      return { label: m.server, value: m.count, text: fmtInt(m.count), alt: true, name: named,
        tip: t("efficiency.mcp.tip", { server: m.server, calls: tPlural("efficiency.mcp.calls", countOf(m.count), { count: fmtInt(m.count) }),
          tools: tPlural("efficiency.mcp.tools", countOf(m.tools), { count: fmtInt(m.tools) }) }) };
    });
    add("tool-mix", function () {
      return card({
        key: "tool-mix", title: tLine("efficiency.tool_mix.title"), meta: tLine("efficiency.tool_mix.meta"), cls: "span-7",
        body: builtin.length ? statBlock("tool-mix", tLine("efficiency.tool_mix.block"), chartHost(function (width) {
          return CHARTS.hbars(builtin, { width: width, valueWidth: 70, label: t("efficiency.tool_mix.label") });
        }, [e.digest, "builtin"], "nm-hbars")) : '<p class="nm-empty">' + tHtml("efficiency.tool_mix.none") + "</p>"
      });
    });
    add("mcp-mix", function () {
      return card({
        key: "mcp-mix", title: tLine("efficiency.mcp.title"), meta: tLine("efficiency.mcp.meta"), cls: "span-5",
        body: mcp.length ? chartHost(function (width) {
          return CHARTS.hbars(mcp, { width: width, valueWidth: 70, label: t("efficiency.mcp.label") });
        }, [e.digest, "mcp"], "nm-hbars") + '<p class="nm-note">' + tHtml("efficiency.mcp.note") + "</p>" : '<p class="nm-empty">' + tHtml("efficiency.mcp.none") + "</p>"
      });
    });
    add("productivity", function () {
      return card({
        key: "productivity", title: tLine("efficiency.productivity.title"), meta: tLine("efficiency.productivity.meta"), cls: "span-8",
        body: '<div class="nm-stats is-quad">' +
          statTile("lines-added", tLine("efficiency.productivity.lines_added"), (pr.lines_added > 0 ? "+" : "") + fmtInt(pr.lines_added), { big: true }) +
          statTile("lines-removed", tLine("efficiency.productivity.lines_removed"), (pr.lines_removed > 0 ? "-" : "") + fmtInt(pr.lines_removed), { big: true }) +
          statTile("files-created", tLine("efficiency.productivity.files_created"), fmtInt(pr.files_created), { big: true }) +
          statTile("commits", tLine("efficiency.productivity.commits"), fmtInt(pr.commits), { big: true }) +
          statTile("pushes", tLine("efficiency.productivity.pushes"), fmtInt(pr.pushes), { big: true }) +
          statTile("prs", tLine("efficiency.productivity.prs"), fmtInt(pr.prs), { big: true }) +
          statTile("cost-pr", tLine("efficiency.productivity.cost_pr"), pr.cost_per_pr_usd === null ? "--" : fmtUsd(pr.cost_per_pr_usd), {
            big: true, sub: tLine("efficiency.productivity.api_equivalent") }) +
          statTile("cost-100", tLine("efficiency.productivity.cost_100"), pr.cost_per_100_lines_usd === null ? "--" : fmtUsd(pr.cost_per_100_lines_usd), {
            big: true, sub: tLine("efficiency.productivity.api_equivalent") }) + "</div>"
      });
    });
    var effort = effortRows(d.effort || []);
    add("effort", function () {
      return card({
        key: "effort", title: tLine("efficiency.effort.title"), meta: tLine("efficiency.effort.meta"), cls: "span-4",
        body: effort.length ? statBlock("effort-mix", tLine("efficiency.effort.block"), chartHost(function (width) {
          return CHARTS.hbars(effort, { width: width, valueWidth: 80, label: t("efficiency.effort.label") });
        }, [e.digest, "effort"], "nm-hbars")) : '<p class="nm-empty">' + tHtml("efficiency.effort.none") + "</p>"
      });
    });
    var tokenRows = [
      [tLine("efficiency.cache.fresh"), c.fresh_input_tokens], [tLine("efficiency.tokens.output"), th.output_tokens], [tLine("efficiency.cache.reads"), c.read_tokens],
      [tLine("efficiency.cache.writes_5m"), c.write_5m_tokens], [tLine("efficiency.cache.writes_1h"), c.write_1h_tokens],
      [tLine("efficiency.tokens.thinking"), th.thinking_tokens],
      [tLine("efficiency.tokens.total"), (c.fresh_input_tokens || 0) + (th.output_tokens || 0) + (c.read_tokens || 0) + (c.write_tokens || 0), "total"]
    ];
    add("tokens", function () {
      return card({
        key: "tokens", title: tLine("efficiency.tokens.title"), meta: tLine("efficiency.tokens.meta"), cls: "span-4",
        body: '<div class="nm-table-wrap"><table class="nm-table nm-tokens"><caption class="nm-sr">' + tHtml("efficiency.tokens.caption") + "</caption><tbody>" +
          tokenRows.map(function (row) {
            return '<tr class="' + (row[2] === "total" ? "is-today" : "") + '"><th scope="row" class="lead"' + lineAttrs(row[0]) + ">" + esc(row[0].text) + '</th><td class="r v">' +
              esc(fmtInt(row[1])) + "</td></tr>";
          }).join("") + "</tbody></table></div>"
      });
    });
    add("api-web", function () {
      return card({
        key: "api-web", title: tLine("efficiency.api_web.title"), meta: tLine("efficiency.api_web.meta"), cls: "span-4",
        body: '<div class="nm-stats">' +
          statTile("api-errors", tLine("efficiency.api_web.api_errors"), fmtInt(d.api_errors), { big: true }) +
          statTile("web-searches", tLine("efficiency.api_web.searches"), fmtInt(w.searches), { big: true }) +
          statTile("web-fetches", tLine("efficiency.api_web.fetches"), fmtInt(w.fetches), { big: true }) + "</div>"
      });
    });
    return cards;
  }

  /* The pipeline card's plan: the plan's name in the page's capitals, as written (a name, which Gates' script sets in sentence
   * case), or the catalog's word for a plan whose sign-in names no subscription (planWords). */
  function pipelinePlan(s) {
    if (!s || !s.plan || !s.plan.name) {
      return bareLine("--");
    }
    var name = String(s.plan.name);
    return planUnknown(s.plan) ? tLine("plan.unknown") : nameLine(gatesLook() ? labelCase(name) : FMT.upper(name));
  }

  /* The pipeline card: how the monitor's own data is doing. The plan is named by its plan name ("Max 5x"), never by the
   * internal tier id the usage API reports. Its words are natural case: Nostromo and Night City set the card's rows in capitals
   * (#99's rule in nostromo.css), all but the last error, which is Python's own text, shown as it came (nm-data; English, and
   * marked so off English). The link's words are the header's, in Gates its own (linkLine). While the monitor reads its
   * transcripts the card carries data-ingesting (#129: Overseer does not fade its numbers changed in place then). */
  function pipelineCard(s) {
    var ingest = s && s.ingest ? s.ingest : null;
    var ingestLine = !ingest ? bareLine("--")
      : ingest.running ? tLine("efficiency.pipeline.running", { done: fmtInt(ingest.files_done), total: fmtInt(ingest.files_total) })
      : { text: tPlural("efficiency.pipeline.idle", countOf(ingest.files_total), { count: fmtInt(ingest.files_total) }), lang: tLang("efficiency.pipeline.idle") };
    var lasted = ingest && ingest.last_duration_s !== null && ingest.last_duration_s !== undefined;
    var price = effectivePlanPrice();
    var kv = [
      [tLine("efficiency.pipeline.link"), s ? linkLine(s.status) : bareLine("--")],
      [tLine("efficiency.pipeline.fetched"), s && s.usage_fetched_at ? stampText(parseTime(s.usage_fetched_at)) : "--"],
      [tLine("efficiency.pipeline.updated"), s && s.updated_at ? stampText(parseTime(s.updated_at)) : "--"],
      [tLine("efficiency.pipeline.ingest"), ingestLine],
      [tLine("efficiency.pipeline.last_ingest"), lasted ? tLine("efficiency.pipeline.seconds", { seconds: FMT.number(num(ingest.last_duration_s).toFixed(2), NO_GROUP) }) : "--"],
      ingest && ingest.last_error
        ? [tLine("efficiency.pipeline.last_error"), { text: String(ingest.last_error), lang: "en" }, false, "", "nm-data"]
        : [tLine("efficiency.pipeline.last_error"), tLine("efficiency.pipeline.none")],
      [tLine("efficiency.pipeline.plan"), pipelinePlan(s)],
      [tLine("efficiency.pipeline.price"), price !== null ? tLine("efficiency.pipeline.per_month", { price: fmtPlanPrice(price) }) : tLine("efficiency.pipeline.price_unknown")]
    ];
    return card({ key: "pipeline", title: tLine("efficiency.pipeline.title"), meta: tLine("efficiency.pipeline.meta"), cls: "span-6", body: kvGrid(kv),
      ingesting: !!(ingest && ingest.running) });
  }

  /* The models with no price row: their ids (data, marked as names off English), or the catalog's word for none, which
   * Nostromo and Night City set in capitals (nm-none: the list's ids keep their own case). */
  function notPricedCard(s) {
    var none = tLine("efficiency.not_priced.none");
    var unpriced = s && s.unpriced_models && s.unpriced_models.length
      ? s.unpriced_models.map(function (id) { return "<li" + lineAttrs(nameLine(id)) + ">" + esc(id) + "</li>"; }).join("")
      : '<li class="nm-none"' + lineAttrs(none) + ">" + esc(none.text) + "</li>";
    return card({ key: "not-priced", title: tLine("efficiency.not_priced.title"), meta: tLine("efficiency.not_priced.meta"), cls: "span-6",
      body: '<ul class="nm-supp">' + unpriced + "</ul>" });
  }

  function efficiencyPage() {
    if (limitsOnly()) {
      return noActivityPage("efficiency");
    }
    var e = statEntry("efficiency", { window: S.ui.efficiencyWindow });
    var d = e.data;
    var s = st();
    var pick = S.ui.efficiencyWindow;
    var state = entryState([e]);
    var base = d || skelEfficiency();
    var gone = !d && state === "error";                // the report failed: the note says so, it is not a placeholder that waits for ever
    var phrase = entryOf(WINDOW_PHRASE, pick, "cycle")();
    var ranged = pick !== "session" && pick !== "today";
    var note;
    if (d) {
      note = d.start && d.end && ranged
        ? { text: tPlural("efficiency.toolbar.note_range", countOf(d.active_days), { window: phrase.text, range: rangeText(d.start, d.end), count: fmtInt(d.active_days) }),
          lang: tLang("efficiency.toolbar.note_range") }
        : { text: tPlural("efficiency.toolbar.note", countOf(d.active_days), { window: phrase.text, count: fmtInt(d.active_days) }), lang: tLang("efficiency.toolbar.note") };
    } else if (gone) {
      note = tLine("window.not_loaded", { window: phrase.text });
    } else {
      // Hidden: it keeps the note's room. The real note's words in the form a count of ten takes (the form most counts take in
      // every language; a zero would pick French's singular, #99's critic 14), and a range as rangeText writes one, its range's
      // and its count's digits zeroed.
      var zeroed = function (text) { return text.replace(/\d/g, "0"); };
      var span = zeroed(rangeText(new Date(2026, 9, 10, 12).toISOString(), new Date(2026, 10, 10, 12).toISOString()));
      note = ranged
        ? { text: tPlural("efficiency.toolbar.note_range", 10, { window: phrase.text, range: span, count: zeroed(fmtInt(10)) }), lang: tLang("efficiency.toolbar.note_range") }
        : { text: tPlural("efficiency.toolbar.note", 10, { window: phrase.text, count: zeroed(fmtInt(10)) }), lang: tLang("efficiency.toolbar.note") };
    }
    note = lineWith(note, [phrase]);
    var lead = tLine("efficiency.toolbar.lead");
    var toolbar = '<div class="nm-toolbar wide"><span class="nm-toolbar-k"' + lineAttrs(lead) + ">" + esc(lead.text) + "</span>" +
      seg("efficiency-window", tLine("efficiency.toolbar.label"), segLines(WINDOW_SEG), pick) +
      '<span class="nm-toolbar-n"' + (d || gone ? "" : ' data-pending="" aria-hidden="true"') + lineAttrs(note) + ">" + esc(note.text) + "</span></div>";
    var cards = [part("toolbar", toolbar)].concat(efficiencyCards(base, e, state));
    var waiting = s ? "ready" : "pending";
    cards.push(cardPart("pipeline", waiting, [], function () { return pipelineCard(s); }));
    cards.push(cardPart("not-priced", waiting, [], function () { return notPricedCard(s); }));
    return pageModel("efficiency", "nm-pgrid", cards, { problem: problemBanner([e]), stale: staleBanner([e]) });
  }

  // ── History ─────────────────────────────────────────────────────────────────────

  /* placeholder: ODOMETER_PLACEHOLDER, for a total that has not arrived. A separator is the locale's group sign. */
  function odometerHTML(total, placeholder) {
    var text = placeholder ? ODOMETER_PLACEHOLDER : FMT.number(Math.round(Math.max(0, num(total) || 0)));
    var strip = "0123456789".split("").map(function (n) { return "<i>" + n + "</i>"; }).join("");
    return '<div class="nm-odo" role="img" aria-label="' + esc(tPlural("history.odometer.label", countOf(total), { count: fmtInt(total) })) + '">' +
      text.split("").map(function (ch) {
        return ch === FMT.group ? '<span class="nm-od-sep" aria-hidden="true">' + esc(ch) + "</span>"
          : '<span class="nm-od-d" aria-hidden="true" data-d="' + ch + '"><span class="strip" style="--d:' + ch + '">' + strip + "</span></span>";
      }).join("") + "</div>";
  }

  /* A comparison's figure: { text: as shown, count: the number it shows }. A whole number from 100, none after the point from
   * 10, one below; its unit's plural form follows count (1.96 shows as 2.0, which takes the form of 2), not the report's value. */
  function compareFigure(v) {
    var n = num(v);
    if (n === null) {
      return { text: "--", count: null };
    }
    var shown = n >= 100 ? String(Math.round(n)) : n >= 10 ? n.toFixed(0) : n.toFixed(1);
    return { text: n >= 100 ? FMT.number(Math.round(n)) : FMT.number(shown, NO_GROUP), count: Number(shown) };
  }

  function fmtCompare(v) {
    return compareFigure(v).text;
  }

  /* The odometer's comparisons, by the report's keys: { n: the figure, u: its unit, t: a sentence, and the language of each
   * text, uLang and tLang }. A unit takes the plural form of its figure as shown (a language may make it agree with the number;
   * English's forms are the same). A key the page does not know shows as it came, English data (the report sends no label since #102). */
  function comparisonList(od) {
    var out = [];
    ((od && od.comparisons) || []).forEach(function (c) {
      var v = num(c.value);
      if (v === null || v <= 0) {
        return;
      }
      var figure = compareFigure(v);
      if (c.key === "war_and_peace") {
        out.push({ n: figure.text, u: tPlural("history.compare.war_and_peace.unit", figure.count, {}), uLang: tLang("history.compare.war_and_peace.unit"),
          t: t("history.compare.war_and_peace.text"), tLang: tLang("history.compare.war_and_peace.text") });
      } else if (c.key === "britannica") {
        out.push({ n: figure.text, u: tPlural("history.compare.britannica.unit", figure.count, {}), uLang: tLang("history.compare.britannica.unit"),
          t: t("history.compare.britannica.text"), tLang: tLang("history.compare.britannica.text") });
      } else if (c.key === "page_stack_m") {
        // metres: one place below 100, none from it; from 1000, kilometres to one place (no step at 10, unlike compareFigure)
        var km = v >= 1000;
        var height = km ? (v / 1000).toFixed(1) : v >= 100 ? String(Math.round(v)) : v.toFixed(1);
        out.push({ n: FMT.number(height, NO_GROUP),
          u: km ? tPlural("history.compare.pages.unit_km", Number(height), {}) : tPlural("history.compare.pages.unit_m", Number(height), {}),
          uLang: km ? tLang("history.compare.pages.unit_km") : tLang("history.compare.pages.unit_m"),
          t: t("history.compare.pages.text"), tLang: tLang("history.compare.pages.text") });
      } else {
        out.push({ n: figure.text, u: String(c.label || c.key || ""), uLang: "en", t: "", tLang: "" });
      }
    });
    return out;
  }

  /* Fills the comparison box for the current index. Called after a redraw and by the rotation timer;
   * the box is only touched when its content changes, so it does not fade in again for nothing. */
  function updateCompare() {
    var box = $("#compare");
    var list = S.cmpList || [];
    if (!box) {
      return;
    }
    var html;
    if (S.cmpList === null) {
      // The same three parts a real comparison has (the text, and the picker dots, so the box keeps its height), none of them live
      // yet: the first comparison's words, its unit in the form a figure of ten takes.
      html = '<div class="nm-cmp-body"><div class="nm-cmp-n" data-pending="" aria-hidden="true">000</div><div class="nm-cmp-u" data-pending="" aria-hidden="true"' +
        lineLangAttr(tLang("history.compare.war_and_peace.unit")) + ">" + esc(tPlural("history.compare.war_and_peace.unit", 10, {})) + "</div>" +
        '<p class="nm-cmp-t" data-pending="" aria-hidden="true"' + lineLangAttr(tLang("history.compare.war_and_peace.text")) + ">" + esc(t("history.compare.war_and_peace.text")) +
        "</p></div>" +
        '<div class="nm-dots" aria-hidden="true"><button type="button" tabindex="-1" disabled></button><button type="button" tabindex="-1" disabled></button><button type="button" tabindex="-1" disabled></button></div>';
    } else if (!list.length) {
      html = '<p class="nm-empty">' + tHtml("history.compare.none") + "</p>";
    } else {
      var i = S.ui.cmp % list.length;
      var c = list[i];
      html = '<div class="nm-cmp-body' + (reduceMotion() ? "" : " is-in") + '"><div class="nm-cmp-n">' + esc(c.n) + '</div><div class="nm-cmp-u"' + lineLangAttr(c.uLang) + ">" +
        esc(c.u) + "</div>" + (c.t ? '<p class="nm-cmp-t"' + lineLangAttr(c.tLang) + ">" + esc(c.t) + "</p>" : "") + "</div>" +
        (list.length > 1 ? '<div class="nm-dots" role="group" aria-label="' + esc(t("history.compare.group")) + '">' + list.map(function (_, k) {
          return '<button type="button" data-cmp="' + k + '" data-fid="cmp-' + k + '" aria-pressed="' + (k === i ? "true" : "false") + '" aria-label="' +
            esc(t("history.compare.pick", { n: fmtInt(k + 1), total: fmtInt(list.length) })) + '"></button>';
        }).join("") + "</div>" : "");
    }
    if (box.__html !== html) {
      box.__html = html;
      replaceHtml(box, html);
    }
  }

  function stopCompareTimer() {
    if (S.cmpTimer) {
      window.clearInterval(S.cmpTimer);
      S.cmpTimer = 0;
    }
  }

  function syncCompareTimer() {
    var want = S.page === "history" && !reduceMotion() && (S.cmpList || []).length > 1;
    if (!want) {
      stopCompareTimer();
      return;
    }
    if (S.cmpTimer) {
      return;
    }
    S.cmpTimer = window.setInterval(function () {
      var box = $("#compare");
      if (!box || document.visibilityState === "hidden" || box.matches(":hover") || box.matches(":focus-within")) {
        return;
      }
      S.ui.cmp = (S.ui.cmp + 1) % S.cmpList.length;
      updateCompare();
    }, COMPARE_MS);
  }

  function playOdometer(main) {
    var total = S.odoTotal;
    if (total === null || S.odoShown === total) {
      return;
    }
    S.odoShown = total;
    if (reduceMotion()) {
      return;
    }
    var strips = main.querySelectorAll(".nm-od-d .strip");
    for (var i = 0; i < strips.length; i++) {
      var el = strips[i];
      var digit = el.parentNode.getAttribute("data-d");
      el.style.transition = "none";
      el.style.setProperty("--d", "0");
      void el.offsetHeight;
      el.style.transition = "transform 1.5s cubic-bezier(.2,.8,.25,1) " + (i * 80) + "ms";
      el.style.setProperty("--d", digit);
    }
  }

  /* The hour of a column (0 to 23) and the next, local time: "4 PM to 5 PM" (format.range). */
  function hourRange(c, attr) {
    return t("format.range", { start: hourText(new Date(2026, 0, 1, c).getTime(), attr), end: hourText(new Date(2026, 0, 1, c + 1).getTime(), attr) });
  }

  /* A figure in bold inside one of the odometer's facts. */
  function boldFigure(text) {
    return markup("<b>" + esc(text) + "</b>");
  }

  function historyPage() {
    if (limitsOnly()) {
      S.odoTotal = null;                               // no odometer to roll and no comparison to turn on this page
      S.cmpList = [];
      return noActivityPage("history");
    }
    var e = statEntry("history");
    var d = e.data;
    var state = entryState([e]);
    var skel = !d;
    var h = d || skelHistory();
    var od = h.odometer;
    var cards = [];
    // The odometer rolls when the real total arrives, and the comparison box has nothing to say about a placeholder.
    S.odoTotal = skel ? null : num(od.total_tokens) || 0;
    S.cmpList = skel ? null : comparisonList(od);
    // Before the report lands each fact's words are the ones real counts take: French writes one form for 0 and another for
    // 41 911, some 10 px longer, and the facts took a line more when it landed (#164).
    var words = function (value) { return skel ? 2 : countOf(value); };
    cards.push(cardPart("odometer", state, [e], function () {
      return card({
        key: "odometer", title: tLine("history.odometer.title"), meta: tLine("history.odometer.meta"), cls: "wide", id: "odometer",
        body: '<div class="nm-odo-row"><div class="nm-odo-main">' + odometerHTML(od.total_tokens, skel) +
          '<div class="nm-odo-facts"><span>' + tHtmlPlural("history.odometer.requests", words(od.requests), { count: boldFigure(fmtInt(od.requests)) }) +
          "</span><span>" + tHtmlPlural("history.odometer.output", words(od.output_tokens), { count: boldFigure(fmtCount(od.output_tokens)) }) +
          "</span><span>" + tHtml("history.odometer.api_equivalent", { amount: boldFigure(fmtUsd(od.cost_usd)) }) +
          "</span><span>" + tHtmlPlural("history.odometer.active_days", words(h.active_days), { count: boldFigure(fmtInt(h.active_days)) }) + "</span></div></div>" +
          '<div class="nm-compare" id="compare" aria-live="off"></div></div>'
      });
    }));
    var metric = S.ui.calMetric;
    var days = h.days.map(function (x) {
      var has = (num(x.requests) || 0) > 0;
      return {
        date: x.date, value: metric === "cost" ? num(x.cost_usd) || 0 : num(x.tokens) || 0,
        tip: lookTip(function (attr) {
          var day = dayText(x.date, true, attr);
          return has ? tPlural("history.calendar.tip", countOf(x.requests), { day: day, cost: fmtUsd(x.cost_usd), tokens: fmtCount(x.tokens), count: fmtInt(x.requests) })
            : t("history.calendar.tip_none", { day: day });
        })
      };
    });
    cards.push(cardPart("calendar", state, [e], function () {
      // the legend's words are charts.js's own (chart.calendar.*), in the language's capitals
      return card({
        key: "calendar", title: tLine("history.calendar.title"), cls: "wide",
        metaHtml: seg("cal-metric", tLine("history.calendar.seg"), [["cost", tLine("history.metric.cost")], ["tokens", tLine("history.metric.tokens")]], metric),
        body: chartHost(function (w) {
          return CHARTS.calendar(days, { width: w, maxCell: 22, label: metric === "cost"
            ? tPlural("history.calendar.label_cost", days.length, { count: fmtInt(days.length) })
            : tPlural("history.calendar.label_tokens", days.length, { count: fmtInt(days.length) }) });
        }, [e.digest, metric, CHARTS.pips()], "nm-calendar") +
          '<p class="nm-note">' + (metric === "cost" ? tHtml("history.calendar.note_cost") : tHtml("history.calendar.note_tokens")) + "</p>"
      });
    }));
    var mm = S.ui.matrixMetric;
    var grid = mm === "cost" ? h.hour_weekday.cost_usd : h.hour_weekday.requests;
    var colLabels = [];
    for (var hr = 0; hr < 24; hr += 3) {
      colLabels.push({ c: hr, text: pad2(hr) });
    }
    cards.push(cardPart("matrix", state, [e], function () {
      return card({
        key: "matrix", title: tLine("history.matrix.title"), cls: "span-8",
        metaHtml: seg("matrix-metric", tLine("history.matrix.seg"), [["cost", tLine("history.metric.cost")], ["requests", tLine("history.metric.requests")]], mm),
        body: chartHost(function (w) {
          return CHARTS.matrix(grid, {
            width: w, maxCell: 34, rowLabels: lookWeekdays(), colLabels: colLabels, label: t("history.matrix.label"),
            tip: function (r, c, v) {
              return lookTip(function (attr) {
                var when = t("history.matrix.when", { day: attr ? WEEKDAYS_MON[r] : lookWeekdays()[r], hours: hourRange(c, attr) });
                return !(num(v) > 0) ? t("history.matrix.tip_none", { when: when })
                  : mm === "cost" ? t("history.matrix.tip_cost", { when: when, cost: fmtUsd(v) })
                  : tPlural("history.matrix.tip_requests", countOf(v), { when: when, count: fmtInt(v) });
              });
            }
          });
        }, [e.digest, mm], "nm-matrix") + '<p class="nm-note">' + tHtmlPlural("history.matrix.note", h.days.length, { count: fmtInt(h.days.length) }) + "</p>"
      });
    }));
    var sk = h.streaks;
    var first = parseTime(h.first_use);
    var sinceFirst = first === null ? null : Math.max(1, Math.round((Date.now() - first) / 86400000));
    var daysLine = function (n) {
      return { text: tPlural("history.streaks.days", countOf(n), { count: fmtInt(n) }), lang: tLang("history.streaks.days") };
    };
    cards.push(cardPart("streaks", state, [e], function () {
      return card({
        key: "streaks", title: tLine("history.streaks.title"), meta: tLine("history.streaks.meta"), cls: "span-4",
        body: '<div class="nm-stats">' +
          statTile("streak-current", tLine("history.streaks.current"), daysLine(sk.current_days), { big: true }) +
          statTile("streak-longest", tLine("history.streaks.longest"), daysLine(sk.longest_days), {
            big: true, sub: sk.longest_start ? tLine("format.range", { start: dayText(sk.longest_start), end: dayText(sk.longest_end) }) : "" }) +
          statTile("busiest-day", tLine("history.streaks.busiest"), h.busiest_day ? dayText(h.busiest_day.date, true) : "--", { text: true, cls: "is-wide",
            sub: h.busiest_day ? tLine("history.streaks.busiest_sub", { cost: fmtUsd(h.busiest_day.cost_usd), tokens: fmtCount(h.busiest_day.tokens) }) : "" }) +
          statTile("first-use", tLine("history.streaks.first_use"), first === null ? "--" : dateText(first), { text: true, cls: "is-wide",
            sub: sinceFirst === null ? "" : { text: tPlural("history.streaks.ago", countOf(sinceFirst), { count: fmtInt(sinceFirst) }), lang: tLang("history.streaks.ago") } }) +
          statTile("history-active", tLine("history.streaks.days_used"), fmtInt(h.active_days), {
            sub: sinceFirst ? tLine("history.streaks.days_used_sub", { percent: fmtPct(Math.min(100, h.active_days / sinceFirst * 100)) }) : "" }) + "</div>"
      });
    }));
    cards.push(cardPart("export", "ready", [], function () {
      var csv = tLine("history.export.button", { format: "CSV" }), json = tLine("history.export.button", { format: "JSON" });
      var x = S.exportStatus;
      return card({
        key: "export", title: tLine("history.export.title"), meta: tLine("history.export.meta"), cls: "wide",
        body: '<p class="nm-lede">' + tHtml("history.export.lede", { product: nameInLine(CLAUDE_CODE) }) + "</p>" +
          '<div class="nm-actions"><button class="nm-btn" type="button" data-action="export" data-format="csv" data-fid="export-csv"' + lineAttrs(csv) + ">" + esc(csv.text) + "</button>" +
          '<button class="nm-btn" type="button" data-action="export" data-format="json" data-fid="export-json"' + lineAttrs(json) + ">" + esc(json.text) + "</button></div>" +
          '<p class="nm-status' + (x.error ? " is-err" : "") + '" id="export-status" role="status" aria-live="polite"' + lineLangAttr(x.lang) + ">" + x.html + "</p>"
      });
    }));
    return pageModel("history", "nm-pgrid", cards, { problem: problemBanner([e]), stale: staleBanner([e]) });
  }

  /* Work to do after a page is in the DOM. */
  function afterRender(key, main) {
    if (key === "history") {
      updateCompare();
      playOdometer(main);
    }
    syncCompareTimer();
  }

  // ── Settings ────────────────────────────────────────────────────────────────────

  /* A row's words: plain text, escaped, or markup this file built (a catalog text through tHtml, #97's update row). */
  function htmlOf(value) {
    return isMarkup(value) ? value.html : esc(lineText(value));
  }

  /* A row's words' attributes: a line's (lang="en", translate="no" on another language's page); none for markup, which marks itself. */
  function attrsOf(value) {
    return isMarkup(value) ? "" : lineAttrs(value);
  }

  /* Text in the look's case where CSS cannot set it (a list's choices, a box's placeholder, #100): in the line's language's
   * capitals outside Gates, as stored in Gates. */
  function lookCase(line) {
    return gatesLook() ? line.text : FMT.upper(line.text, line.lang);
  }

  // The switches' words (#100), which Nostromo and Night City set in capitals.
  function switchLine(on) {
    return on ? tLine("settings.switch.on") : tLine("settings.switch.off");
  }

  // The Scoped rows list's choices, by value. One literal key a line (the UPDATE_REFUSED pattern).
  var SCOPED_ROWS_WORDS = {
    auto: function () { return tLine("settings.row.show_scoped_rows.auto"); },
    always: function () { return tLine("settings.row.show_scoped_rows.always"); },
    never: function () { return tLine("settings.row.show_scoped_rows.never"); }
  };

  /* A list's choice as a line, by the list's setting and the choice's value: a number of minutes, the calendar month or a day of
   * it, a Scoped rows choice; a value the page has no words for as it is. */
  function optionLine(key, value) {
    value = String(value);
    if (key === "poll_interval_ms") {
      var minutes = Math.round(Number(value) / 60000);
      return tPluralLine("settings.row.poll_interval_ms.minutes", minutes, { count: fmtInt(minutes) });
    }
    if (key === "billing_day") {
      return value === "" ? tLine("settings.row.billing_day.calendar") : tLine("settings.row.billing_day.day", { day: fmtInt(value) });
    }
    if (key === "show_scoped_rows" && Object.prototype.hasOwnProperty.call(SCOPED_ROWS_WORDS, value)) {
      return SCOPED_ROWS_WORDS[value]();
    }
    return bareLine(value);
  }

  /* A list's choices: <option>s in the look's case, an English one marked lang="en" on another language's page. */
  function optionsHtml(key, values) {
    return values.map(function (value) {
      var line = optionLine(key, value);
      return '<option value="' + esc(value) + '"' + lineLangAttr(line.lang) + ">" + esc(lookCase(line)) + "</option>";
    }).join("");
  }

  // The words inside an empty box, by its setting: the detected price, and a cap that is off. One literal key a line.
  var PLACEHOLDERS = {
    plan_price_override: function () { return tLine("settings.row.plan_price_override.placeholder"); },
    guard_session_cap: function () { return tLine("settings.guard.cap_placeholder"); },
    guard_weekly_cap: function () { return tLine("settings.guard.cap_placeholder"); },
    guard_scoped_cap: function () { return tLine("settings.guard.cap_placeholder"); }
  };

  /* What CSS cannot case (#100): a list's choices (the open list is the browser's own popup, which may not take the theme's
   * text-transform) and a box's placeholder (an attribute) are written in the look's case, and again when the look changes:
   * in capitals outside Gates, as stored in Gates. English on another language's page is marked lang="en" (an option, a box).
   * Only what changes is written. The Language list (#87, no data-key) names each language in itself and is left alone. */
  function syncOptions(main) {
    main.querySelectorAll("select[data-key]").forEach(function (select) {
      var key = select.getAttribute("data-key");
      Array.prototype.forEach.call(select.options, function (option) {
        var line = optionLine(key, option.value);
        var text = lookCase(line);
        if (option.textContent !== text) {
          option.textContent = text;
        }
        markLineLang(option, line.lang);
      });
    });
    main.querySelectorAll("input[data-key][placeholder]").forEach(function (input) {
      var key = input.getAttribute("data-key");
      if (Object.prototype.hasOwnProperty.call(PLACEHOLDERS, key)) {
        var line = PLACEHOLDERS[key]();
        var text = lookCase(line);
        if (input.getAttribute("placeholder") !== text) {
          input.setAttribute("placeholder", text);
        }
        markLineLang(input, line.lang);
      }
    });
  }

  function toggleRow(key, title, desc, attrs, descId) {
    var off = switchLine(false);
    return '<label class="nm-row-set"><span><span class="t"' + attrsOf(title) + ">" + htmlOf(title) + '</span><span class="d"' + (descId ? ' id="' + descId + '"' : "") + attrsOf(desc) + ">" + htmlOf(desc) +
      '</span></span><span class="nm-toggle"><input type="checkbox" data-key="' + esc(key) + '" data-kind="bool"' + (attrs || "") + '><span class="box" aria-hidden="true"></span><span class="lbl" data-lbl-for="' +
      esc(key) + '"' + lineAttrs(off) + ">" + esc(off.text) + "</span></span></label>";
  }

  function selectRow(key, title, desc, values) {
    return '<label class="nm-row-set"><span><span class="t"' + attrsOf(title) + ">" + htmlOf(title) + '</span><span class="d"' + attrsOf(desc) + ">" + htmlOf(desc) +
      '</span></span><select class="nm-select" data-key="' + esc(key) + '">' + optionsHtml(key, values) + "</select></label>";
  }

  /* The Language setting (#87). Shown once a second language is offered: with English alone there is nothing to choose
   * (a dev instance that shows a language not offered yet lists that one too). "System default" names what it resolves
   * to; each language is named in itself, with its own lang. The list is applied with its button, not when it changes:
   * the dashboard reloads in the new language, which would get in the way of someone moving through the list. The list and
   * its button sit under the row's words (.is-stack): beside them, where Settings has two columns, they left the words a few
   * px, under the list in a longer language (#108). */
  function languageRow() {
    var languages = (LOCALE.offered || []).filter(function (language) {
      return Object.prototype.hasOwnProperty.call(LANGUAGE_NAMES, language);
    });
    if (languages.indexOf(LOCALE.language) < 0 && Object.prototype.hasOwnProperty.call(LANGUAGE_NAMES, LOCALE.language)) {
      languages.push(LOCALE.language);
    }
    if (languages.length < 2) {
      return "";
    }
    var system = LANGUAGE_NAMES[LOCALE.system] || LANGUAGE_NAMES.en;
    var chosen = typeof LOCALE.setting === "string" ? LOCALE.setting : "system";
    function option(value, label, lang) {
      return '<option value="' + esc(value) + '" lang="' + esc(lang) + '"' + (value === chosen ? " selected" : "") + ">" +
        esc(label) + "</option>";
    }
    return '<div class="nm-row-set is-stack"><span><span class="t" id="language-t">' + tHtml("settings.language.label") +
      '</span><span class="d" id="language-d">' + tHtml("settings.language.help") + "</span></span>" +
      '<span class="nm-quiet"><select class="nm-select" id="set-language" aria-labelledby="language-t" aria-describedby="language-d"' +
      ' data-synced="' + esc(chosen) + '">' +
      option("system", t("settings.language.system", { language: system }), tLang("settings.language.system")) +
      languages.map(function (language) {
        return option(language, LANGUAGE_NAMES[language], language);
      }).join("") +
      '</select><button class="nm-btn" type="button" data-action="language-apply">' + tHtml("settings.language.apply") +
      "</button></span></div>";
  }

  function errLine(key) {
    return '<p class="nm-err" id="err-' + key + '" role="alert" hidden></p>';
  }

  function alertsCard() {
    var dependent = ' data-needs-alerts="1"';
    var title = tLine("settings.alerts.title");
    var meta = tLine("settings.alerts.meta");
    var levels = tLine("settings.alerts.levels.title");
    var levelsHelp = tLine("settings.alerts.levels.help", { min: fmtInt(PERCENT_MIN), max: fmtInt(PERCENT_MAX) });
    var quiet = tLine("settings.alerts.quiet.title");
    var quietHelp = tLine("settings.alerts.quiet.help");
    var off = switchLine(false);
    return '<section class="nm-card wide" aria-label="' + esc(title.text) + '" data-card="alerts"><div class="nm-card-in">' +
      '<div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(title) + ">" + esc(title.text) + '</h2><span class="nm-meta-t"' + lineAttrs(meta) + ">" + esc(meta.text) +
      '</span></div><div class="nm-set" id="alerts-set">' +
      toggleRow("alerts_enabled", tLine("settings.row.alerts_enabled.title"), tLine("settings.row.alerts_enabled.help")) +
      '<div class="nm-row-set is-stack"><span><span class="t"' + lineAttrs(levels) + ">" + esc(levels.text) + '</span><span class="d"' + lineAttrs(levelsHelp) + ">" +
      esc(levelsHelp.text) + "</span></span>" +
      '<div class="nm-levels"><div class="nm-chips" id="alert-chips" role="list" aria-label="' + esc(t("settings.alerts.levels.label")) + '"></div>' +
      '<div class="nm-addlevel"><label class="nm-sr" for="alert-add">' + tHtml("settings.alerts.levels.new") + "</label>" +
      '<input class="nm-input" id="alert-add" type="number" min="1" max="100" step="1" inputmode="numeric" placeholder="95" data-fid="alert-add"' + dependent + ">" +
      '<button class="nm-btn" type="button" data-action="alert-add" data-fid="alert-add-btn"' + dependent + ">" + tHtml("settings.alerts.levels.add") + "</button></div>" +
      errLine("alert_thresholds") + "</div></div>" +
      toggleRow("alert_on_threshold", tLine("settings.row.alert_on_threshold.title"), tLine("settings.row.alert_on_threshold.help"), dependent) +
      toggleRow("alert_on_reset", tLine("settings.row.alert_on_reset.title"), tLine("settings.row.alert_on_reset.help"), dependent) +
      toggleRow("alert_on_credits", tLine("settings.row.alert_on_credits.title"), tLine("settings.row.alert_on_credits.help"), dependent) +
      '<div class="nm-row-set"><span><span class="t"' + lineAttrs(quiet) + ">" + esc(quiet.text) + '</span><span class="d"' + lineAttrs(quietHelp) + ">" +
      esc(quietHelp.text) + "</span></span>" +
      '<span class="nm-quiet"><label class="nm-toggle"><input type="checkbox" data-quiet="on"' + dependent + '><span class="box" aria-hidden="true"></span><span class="lbl" data-lbl-quiet="1"' +
      lineAttrs(off) + ">" + esc(off.text) + "</span></label>" +
      quietRangeHtml('<label class="nm-sr" for="quiet-start">' + tHtml("settings.alerts.quiet.start") + '</label><input class="nm-input is-time" type="time" id="quiet-start" data-quiet="start" value="22:00"' + dependent + ">",
        '<label class="nm-sr" for="quiet-end">' + tHtml("settings.alerts.quiet.end") + '</label><input class="nm-input is-time" type="time" id="quiet-end" data-quiet="end" value="07:00"' + dependent + ">") +
      "</span></div>" +
      errLine("alert_quiet_hours") + "</div></div></section>";
  }

  /* The quiet hours' two time boxes in their sentence (settings.alerts.quiet.range, "{start} to {end}"): each run of words around
   * the boxes in a span.nm-quiet-to of its own, trimmed, so a language may put words before, between or after them. */
  function quietRangeHtml(startHtml, endHtml) {
    var line = tLine("settings.alerts.quiet.range", { start: "\u0001", end: "\u0002" });
    return line.text.split(/(\u0001|\u0002)/).map(function (part) {
      if (part === "\u0001" || part === "\u0002") {
        return part === "\u0001" ? startHtml : endHtml;
      }
      var words = part.trim();
      return words ? '<span class="nm-quiet-to"' + lineLangAttr(line.lang) + ">" + esc(words) + "</span>" : "";
    }).join("");
  }

  function settingsPage(main) {
    if (S.formKey !== "settings") {
      S.formKey = "settings";
      S.sig = "";
      var themeTitle = tLine("settings.theme.title");
      var widgets = tLine("settings.widgets.title");
      var widgetsMeta = tLine("settings.widgets.meta");
      var data = tLine("settings.data.title");
      var dataMeta = tLine("settings.data.meta");
      var system = tLine("settings.system.title");
      var systemMeta = tLine("settings.system.meta");
      var billing = tLine("settings.row.billing_day.title");
      var billingHelp = tLine("settings.row.billing_day.help");
      var price = tLine("settings.row.plan_price_override.title");
      var hint = planHintLine();
      var days = Array.from({ length: 31 }, function (_, i) { return i + 1; });
      main.innerHTML = pageHead("settings") +
        '<div class="nm-pgrid">' +
        '<section class="nm-card wide" aria-label="' + esc(themeTitle.text) + '" data-card="theme"><div class="nm-card-in"><div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(themeTitle) + ">" +
        esc(themeTitle.text) + '</h2><span class="nm-meta-t" id="set-theme-meta"></span></div>' +
        '<div class="nm-themes" id="set-themes"></div><div id="set-mode" class="nm-actions" hidden></div><div class="nm-variants" id="set-accents"></div></div></section>' +
        '<section class="nm-card" aria-label="' + esc(t("settings.widgets.label")) + '" data-card="widgets"><div class="nm-card-in"><div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(widgets) + ">" +
        esc(widgets.text) + '</h2><span class="nm-meta-t"' + lineAttrs(widgetsMeta) + ">" + esc(widgetsMeta.text) + '</span></div><div class="nm-set">' +
        languageRow() +
        toggleRow("show_floating", tLine("settings.row.show_floating.title"), tLine("settings.row.show_floating.help")) +
        toggleRow("show_taskbar", tLine("settings.row.show_taskbar.title"), tLine("settings.row.show_taskbar.help")) +
        toggleRow("float_transparent_bg", tLine("settings.row.float_transparent_bg.title"), tLine("settings.row.float_transparent_bg.help")) +
        toggleRow("float_text_fx", tLine("settings.row.float_text_fx.title"), tLine("settings.row.float_text_fx.help")) +
        toggleRow("taskbar_transparent_bg", tLine("settings.row.taskbar_transparent_bg.title"), tLine("settings.row.taskbar_transparent_bg.help")) +
        toggleRow("taskbar_text_fx", tLine("settings.row.taskbar_text_fx.title"), tLine("settings.row.taskbar_text_fx.help")) +
        toggleRow("hide_floating_in_fullscreen", tLine("settings.row.hide_floating_in_fullscreen.title"), tLine("settings.row.hide_floating_in_fullscreen.help")) +
        selectRow("show_scoped_rows", tLine("settings.row.show_scoped_rows.title"), tLine("settings.row.show_scoped_rows.help"), ["auto", "always", "never"]) +
        toggleRow("reduce_motion", tLine("settings.row.reduce_motion.title"), tLine("settings.row.reduce_motion.help")) +
        "</div></div></section>" +
        '<section class="nm-card" aria-label="' + esc(t("settings.data.label")) + '" data-card="data-plan"><div class="nm-card-in"><div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(data) + ">" +
        esc(data.text) + '</h2><span class="nm-meta-t"' + lineAttrs(dataMeta) + ">" + esc(dataMeta.text) + '</span></div><div class="nm-set">' +
        selectRow("poll_interval_ms", tLine("settings.row.poll_interval_ms.title"), tLine("settings.row.poll_interval_ms.help"), POLL_CHOICES) +
        '<label class="nm-row-set"><span><span class="t"' + lineAttrs(billing) + ">" + esc(billing.text) + '</span><span class="d"' + lineAttrs(billingHelp) + ">" +
        esc(billingHelp.text) + "</span></span>" +
        '<select class="nm-select" data-key="billing_day" aria-describedby="err-billing_day">' + optionsHtml("billing_day", [""].concat(days)) + "</select></label>" + errLine("billing_day") +
        '<label class="nm-row-set"><span><span class="t"' + lineAttrs(price) + ">" + esc(price.text) + '</span><span class="d" id="plan-hint"' + lineAttrs(hint) + ">" + esc(hint.text) + "</span></span>" +
        '<input class="nm-input" type="number" data-key="plan_price_override" min="0.01" max="10000" step="0.01" placeholder="' + esc(lookCase(PLACEHOLDERS.plan_price_override())) +
        '" inputmode="decimal" aria-describedby="plan-hint err-plan_price_override"></label>' + errLine("plan_price_override") +
        '</div><div class="nm-actions"><button class="nm-btn" type="button" data-action="refresh">' + tHtml("settings.data.refresh") + "</button></div></div></section>" +
        alertsCard() +
        guardCard() +
        '<section class="nm-card wide" aria-label="' + esc(system.text) + '" data-card="system"><div class="nm-card-in"><div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(system) + ">" +
        esc(system.text) + '</h2><span class="nm-meta-t"' + lineAttrs(systemMeta) + ">" + esc(systemMeta.text) + '</span></div><div class="nm-set">' +
        toggleRow("launch_on_startup", tLine("settings.row.launch_on_startup.title"), startupHintLine(), "", "startup-hint") +
        toggleRow("check_updates", markup(tHtml("settings.update.row.label")), markup(tHtml("settings.update.row.help"))) +
        '</div><div class="nm-actions" id="set-update-actions"><button class="nm-btn" type="button" data-action="check-update">' +
        tHtml("settings.update.button.check") + "</button>" +
        '<button class="nm-btn" type="button" data-action="install-update" hidden>' + tHtml("settings.update.button.install") +
        '</button><button class="nm-btn" type="button" data-action="skip-update" hidden>' + tHtml("settings.update.button.skip") + "</button></div>" +
        '<div class="nm-uprog" id="set-update-progress" hidden></div>' +
        '<p class="nm-status" id="set-update-status" role="status"></p></div></section>' +
        "</div>" +
        '<p class="nm-status" id="set-status" role="status" aria-live="polite"></p>';
      if (!S.setup.busy) {
        S.setup.result = null;                            // what the last click said belongs to that visit
        S.setup.failure = null;
      }
      S.guardAt = 0;
      syncSettings(main);
      pollGuard();                                        // what was last known shows at once, and is asked for again
      askUpdateStatus();                                  // the same for a running update, while a release is on offer
      return;
    }
    syncSettings(main);
  }

  function syncSettings(main) {
    var settings = S.settings || {};
    main = main || $("#main");
    main.querySelectorAll("[data-key]").forEach(function (el) {
      var key = el.getAttribute("data-key");
      if (!Object.prototype.hasOwnProperty.call(settings, key)) {
        return;
      }
      var value = settings[key];
      var editing = document.activeElement === el;
      if (el.type === "checkbox") {
        // A switch that has just been clicked keeps its own state until the monitor has answered (a state that is already on its
        // way could still carry the old value), but its ON / OFF word always says what the switch shows.
        if (!editing) {
          el.checked = !!value;
        }
        writeLine(main.querySelector('[data-lbl-for="' + key + '"]'), switchLine(el.checked));
      } else if (editing) {
        return;
      } else if (key === "billing_day" || key === "plan_price_override") {
        el.value = value === null || value === undefined ? "" : String(value);
      } else if (key === "poll_interval_ms") {
        var has = Array.prototype.some.call(el.options, function (o) { return o.value === String(value); });
        if (!has) {
          var option = document.createElement("option");     // a value the list does not offer (set by hand): syncOptions words it
          option.setAttribute("value", String(value));
          el.appendChild(option);
        }
        el.value = String(value);
      } else {
        el.value = value === null || value === undefined ? "" : String(value);
      }
    });
    syncOptions(main);
    syncHints(main);
    syncThemePicker(main);
    syncAlerts(main);
    syncGuard(main);
    syncUpdate(main);
    syncLanguage(main);
  }

  /* The Language list follows the stored choice as the monitor reads it (#87; a language that is not offered yet reads
   * as System default), but only when that changes: a pick not applied yet is never undone by the next state. */
  function syncLanguage(main) {
    var select = $("#set-language", main);
    var locale = S.data && S.data.locale;
    if (!select || !locale) {
      return;
    }
    var value = typeof locale.setting === "string" ? locale.setting : "system";
    if (select.getAttribute("data-synced") === value) {
      return;
    }
    select.setAttribute("data-synced", value);
    if (Array.prototype.some.call(select.options, function (o) { return o.value === value; })) {
      select.value = value;
    }
  }

  // ── The language trial ──────────────────────────────────────────────────────────────

  /* A language change that changes what the dashboard shows is a trial (language_trial.py): the monitor reopens the window
   * in the new language, and this page asks to keep it once the theme's opening is over. The prompt speaks the new language
   * and, under it, the previous one in the monitor's words (the page loads one catalog: its own). The countdown is the
   * monitor's and runs only while the prompt can be seen: the page says shown, and hidden while the page is hidden. The page
   * shows what is left and never reverts by itself: Keep, Revert and Esc are the person's. */
  var TRIAL_PHASES = ["showing", "counting"];
  var FOCUS_WAIT_MS = 1000;            // the longest the page waits for allow_focus's answer before it goes on
  // each look's opening overlay while it is drawn; Starbase's is in the page only then (starbase.js takes it out once faded), and
  // Overseer's is "on" from the moment it is up until overseer.js takes it out, 340 ms after its hand-over or a skip (#81)
  var TRIAL_OVERLAYS = "#boot.is-on, .g-boot.is-on, .nc-boot.is-on, .sb-boot, .ov-boot.is-on";
  var TRIAL_OVERLAY_MS = 1500;         // the longest the prompt waits for that overlay to leave once the opening ended
  var TRIAL = { id: null, el: null, view: null, answered: null, asking: false, left: null, at: 0, seconds: null, zero: false, timer: 0,
    overlay: null, overlayLate: false };

  /* The trial the prompt is for: one the monitor waits on (showing or counting) whose new locale is this page's, and that this
   * page has not answered. null otherwise. */
  function trialView() {
    var view = S.data && S.data.language_trial;
    var locale = view && view.chosen && view.chosen.locale;
    if (!view || TRIAL_PHASES.indexOf(view.phase) < 0 || !locale || typeof locale.language !== "string" || localeChanged(locale) ||
        view.id === TRIAL.answered) {
      return null;
    }
    return view;
  }

  /* Whether a theme's opening is up (the curtain that waits for it, its overlay, or that overlay still leaving the screen):
   * the prompt waits for its end. False without motion.js. */
  function trialBootUp() {
    var fx = window.USAGE_MONITOR_FX;
    return document.documentElement.getAttribute("data-fx-boot") !== null || !!(fx && fx.boot && (fx.boot.active || trialOverlayUp()));
  }

  /* An opening's overlay still drawn. Each look's leaves after its opening ended (mon:boot-done): nostromo's tube collapses
   * for 700 ms, gates' screen fades for 373, night_city's collapses for 240, starbase's and overseer's fade for 300; it sits above the
   * prompt. Past TRIAL_OVERLAY_MS (overlayLate) one that never went counts as gone, so the prompt cannot wait for ever. */
  function trialOverlayUp() {
    return !TRIAL.overlayLate && Array.prototype.some.call(document.querySelectorAll(TRIAL_OVERLAYS), function (el) {
      return !el.hidden;
    });
  }

  /* The opening ended with its overlay still drawn: the prompt is tried again a task after the overlay is hidden or taken
   * out, or once TRIAL_OVERLAY_MS has passed. */
  function watchTrialOverlay() {
    if (TRIAL.overlay || !trialOverlayUp()) {
      return;
    }
    var watch = TRIAL.overlay = { observer: null, timer: 0 };
    var gone = function (late) {
      if (TRIAL.overlay !== watch || (late !== true && trialOverlayUp())) {
        return;
      }
      TRIAL.overlay = null;
      TRIAL.overlayLate = late === true;
      window.clearTimeout(watch.timer);
      if (watch.observer) {
        watch.observer.disconnect();
      }
      window.setTimeout(syncTrial, 0);
    };
    if (typeof window.MutationObserver === "function") {
      watch.observer = new window.MutationObserver(function () { gone(false); });
      Array.prototype.forEach.call(document.querySelectorAll(TRIAL_OVERLAYS), function (el) {
        watch.observer.observe(el, { attributes: true, attributeFilter: ["class", "hidden"] });
        if (el.parentNode) {
          watch.observer.observe(el.parentNode, { childList: true });
        }
      });
    }
    watch.timer = window.setTimeout(function () { gone(true); }, TRIAL_OVERLAY_MS);
  }

  /* After each state, and a task after an opening ended (watchTrial): the prompt opens, follows its trial, or closes. */
  function syncTrial() {
    var view = trialView();
    if (!view) {
      closeTrial();
      return;
    }
    if (trialBootUp()) {
      return;                                          // the opening is up: the prompt waits for its end (mon:boot-done)
    }
    if (!TRIAL.el || TRIAL.id !== view.id) {
      openTrial(view);
    }
    takeTrial(view);
    tellTrialSeen();
  }

  /* The prompt's listeners, once (init). The prompt opens a task after the opening ended and its overlay went (#115's critic
   * 1 and its review): a key that ended the opening (Enter, Space, Esc) never answers it, as trialKey says. */
  function watchTrial() {
    document.addEventListener("mon:boot-done", function () {
      TRIAL.overlayLate = false;
      window.setTimeout(syncTrial, 0);
      watchTrialOverlay();
    });
    document.addEventListener("visibilitychange", tellTrialSeen);
    document.addEventListener("keydown", trialKey);
  }

  /* Each language named in itself, marked with its language and never translated or cased by another's rules. */
  function trialLanguageName(language) {
    var id = typeof language === "string" ? language : "en";
    return '<span lang="' + esc(id) + '" translate="no">' + esc(LANGUAGE_NAMES[id] || id) + "</span>";
  }

  /* One of the monitor's words in the previous language ({text, lang}; a plural entry's form for count), as HTML: {named}
   * values filled, escaped unless they are markup(). { html, lang }, or null when the monitor sent none. */
  function trialWord(word, count, values) {
    if (!word || (typeof word.text !== "string" && (!word.text || typeof word.text !== "object"))) {
      return null;
    }
    var lang = typeof word.lang === "string" ? word.lang : "en";
    var text = typeof word.text === "string" ? word.text : word.text[pluralCategory(lang, count)] || word.text.other || "";
    var all = { count: count };
    Object.keys(values || {}).forEach(function (name) {
      all[name] = values[name];
    });
    var html = esc(text).replace(/\{([A-Za-z_][A-Za-z0-9_]*)\}/g, function (whole, name, at, line) {
      if (!Object.prototype.hasOwnProperty.call(all, name) || all[name] === undefined) {
        return whole;
      }
      return isMarkup(all[name]) ? all[name].html : escStop(all[name], line, at + whole.length);
    });
    return { html: html, lang: lang };
  }

  /* The prompt's texts for seconds left: the new language's (this page's catalog) and the previous one's (the monitor's
   * words), each as HTML. {language} is the previous choice as its locale reads it (a stored language that is not offered
   * reads as System): a language's name in itself, or System default naming the language it gave. */
  function trialTexts(view, seconds) {
    var previous = view.previous || {};
    var words = previous.words || {};
    var language = typeof previous.language === "string" ? previous.language : "en";
    var setting = previous.locale && typeof previous.locale.setting === "string" ? previous.locale.setting : previous.setting;
    var system = setting === "system";
    var name = trialLanguageName(system ? language : setting);
    var systemWord = system ? trialWord(words["settings.language.system"], null, { language: markup(name) }) : null;
    var then = {
      title: trialWord(words["language.trial.title"]),
      body: trialWord(words["language.trial.body"], seconds, { language: markup(systemWord ? systemWord.html : name) }),
      keep: trialWord(words["language.trial.keep"]),
      revert: trialWord(words["language.trial.revert"])
    };
    var named = system ? tHtml("settings.language.system", { language: markup(name) }) : name;
    var now = {
      title: tHtml("language.trial.title"),
      body: tHtmlPlural("language.trial.body", seconds, { language: markup(named) }),
      keep: tHtml("language.trial.keep"),
      revert: tHtml("language.trial.revert")
    };
    return { now: now, then: then, language: language };
  }

  /* What a text reads as, without its marks: the previous half and a button's second line are left out where they read the
   * same as the new language's. */
  function trialPlain(html) {
    return String(html || "").replace(/<[^>]*>/g, "");
  }

  /* A previous word as the previous half shows it: marked with its own language where it is not the half's. */
  function trialWordHtml(word, language) {
    return word.lang === language ? word.html : '<span lang="' + esc(word.lang) + '">' + word.html + "</span>";
  }

  /* The prompt's markup for seconds left (an alertdialog: read once when it opens, with no live region, so the ticking
   * sentence is not read again). */
  function trialHtml(view, seconds) {
    var texts = trialTexts(view, seconds);
    var now = texts.now;
    var then = texts.then;
    var both = !!(then.title && then.body) &&
      trialPlain(then.title.html + then.body.html) !== trialPlain(now.title + now.body);
    function button(action, solid, first, second) {
      var line = second && trialPlain(second.html) !== trialPlain(first) ? '<span lang="' + esc(second.lang) + '">' + second.html + "</span>" : "";
      return '<button class="nm-btn' + (solid ? " solid" : "") + '" type="button" data-action="' + action + '"><span>' + first +
        "</span>" + line + "</button>";
    }
    return '<div class="nm-trial-box"><section class="nm-trial-half" data-trial-half="chosen"><h2 class="nm-trial-t" id="trial-t">' +
      now.title + '</h2><p class="nm-trial-d" id="trial-d">' + now.body + "</p></section>" +
      (both ? '<section class="nm-trial-half" data-trial-half="previous" lang="' + esc(texts.language) + '"><h2 class="nm-trial-t" id="trial-t2">' +
        trialWordHtml(then.title, texts.language) + '</h2><p class="nm-trial-d" id="trial-d2">' + trialWordHtml(then.body, texts.language) +
        "</p></section>" : "") +
      '<div class="nm-trial-actions">' + button("trial-keep", true, now.keep, then.keep) + button("trial-revert", false, now.revert, then.revert) +
      "</div></div>";
  }

  /* The prompt opens over the page (inert behind it), with focus on Keep. */
  function openTrial(view) {
    closeTrial();
    var screen = document.getElementById("screen");
    if (!screen) {
      return;
    }
    var seconds = typeof view.countdown_s === "number" ? view.countdown_s : 0;
    var el = document.createElement("div");
    el.className = "nm-trial";
    el.id = "language-trial";
    el.setAttribute("role", "alertdialog");
    el.setAttribute("aria-modal", "true");
    el.setAttribute("tabindex", "-1");
    el.innerHTML = trialHtml(view, seconds);
    var twice = !!el.querySelector("#trial-t2");
    el.setAttribute("aria-labelledby", twice ? "trial-t trial-t2" : "trial-t");
    el.setAttribute("aria-describedby", twice ? "trial-d trial-d2" : "trial-d");
    el.addEventListener("click", trialClick);
    screen.appendChild(el);
    var content = screen.querySelector(".nm-content");
    if (content) {
      content.setAttribute("inert", "");
    }
    if (S.tipApi) {
      S.tipApi.hide();                                 // a tooltip that was up goes; none can open behind the prompt
    }
    TRIAL.el = el;
    TRIAL.id = view.id;
    TRIAL.left = null;
    TRIAL.at = 0;
    TRIAL.seconds = seconds;
    TRIAL.zero = false;
    var keep = el.querySelector('[data-action="trial-keep"]');
    if (keep) {
      keep.focus();
    }
  }

  /* The prompt goes, and the page behind it is live again. */
  function closeTrial() {
    window.clearTimeout(TRIAL.timer);
    TRIAL.timer = 0;
    if (!TRIAL.el) {
      return;
    }
    var el = TRIAL.el;
    TRIAL.el = null;
    TRIAL.id = null;
    TRIAL.view = null;
    if (el.parentNode) {
      el.parentNode.removeChild(el);
    }
    var content = document.querySelector(".nm-content");
    if (content) {
      content.removeAttribute("inert");
    }
  }

  /* The time left as the trial's view says it (remaining_ms while it counts), counted on by the page's clock between states;
   * held while the count waits (showing). null before the count ever ran. */
  function trialLeft() {
    if (TRIAL.left === null) {
      return null;
    }
    return TRIAL.at ? Math.max(0, TRIAL.left - (Date.now() - TRIAL.at)) : TRIAL.left;
  }

  /* A state's (or an answer's) view of the trial the prompt shows: the time left, and the sentence. */
  function takeTrial(view) {
    if (!TRIAL.el || view.id !== TRIAL.id) {
      return;
    }
    if (view.phase === "counting" && typeof view.remaining_ms === "number") {
      TRIAL.left = Math.max(0, view.remaining_ms);
      TRIAL.at = Date.now();
    } else {
      TRIAL.left = trialLeft();
      TRIAL.at = 0;
    }
    TRIAL.view = view;
    drawTrialCount();
  }

  /* The sentence in both halves, once a second while the count runs. At 0 it shows 0, lets the window the monitor opens next
   * take the front, and waits: the monitor reverts. */
  function drawTrialCount() {
    window.clearTimeout(TRIAL.timer);
    TRIAL.timer = 0;
    var view = TRIAL.view;
    if (!TRIAL.el || !view) {
      return;
    }
    var left = trialLeft();
    var seconds = left === null ? (typeof view.countdown_s === "number" ? view.countdown_s : 0) : Math.ceil(left / 1000);
    if (seconds !== TRIAL.seconds) {
      TRIAL.seconds = seconds;
      var texts = trialTexts(view, seconds);
      var mine = TRIAL.el.querySelector("#trial-d");
      var theirs = TRIAL.el.querySelector("#trial-d2");
      if (mine) {
        mine.innerHTML = texts.now.body;
      }
      if (theirs && texts.then.body) {
        theirs.innerHTML = trialWordHtml(texts.then.body, texts.language);
      }
    }
    if (left !== null && TRIAL.at) {
      if (left > 0) {
        TRIAL.timer = window.setTimeout(drawTrialCount, left % 1000 || 1000);
      } else if (!TRIAL.zero) {
        TRIAL.zero = true;
        afterFocus(function () {});
      }
    }
  }

  /* Lets the window the monitor opens next take the front (the bridge's allow_focus, AllowSetForegroundWindow), then then():
   * at once without the bridge (a browser), else on its answer or after FOCUS_WAIT_MS, whichever is first. */
  function afterFocus(then) {
    var bridge = pywebviewBridge();
    if (!bridge || typeof bridge.allow_focus !== "function") {
      then(false);
      return;
    }
    var done = false;
    var wait = 0;
    var finish = function (granted) {
      if (!done) {
        done = true;
        window.clearTimeout(wait);
        then(granted === true);
      }
    };
    wait = window.setTimeout(function () { finish(false); }, FOCUS_WAIT_MS);
    try {
      Promise.resolve(bridge.allow_focus()).then(finish, function () { finish(false); });
    } catch (e) {
      finish(false);
    }
  }

  /* The countdown runs only while the prompt can be seen: shown once it is on screen and the page is visible (after
   * allow_focus's answer, so the window a revert opens may take the front), hidden while the page is hidden as it counts. */
  function tellTrialSeen() {
    var view = S.data && S.data.language_trial;
    if (!TRIAL.el || TRIAL.asking || !view || view.id !== TRIAL.id) {
      return;
    }
    var hidden = document.visibilityState === "hidden";
    var action = hidden ? (view.phase === "counting" ? "hidden" : null) : (view.phase === "showing" ? "shown" : null);
    if (!action) {
      return;
    }
    var id = TRIAL.id;
    TRIAL.asking = true;
    var send = function () {
      if (TRIAL.id !== id || (document.visibilityState === "hidden") !== hidden) {
        TRIAL.asking = false;
        tellTrialSeen();                               // hidden or seen again while the grant was asked: say that instead
        return;
      }
      api("POST", "/api/language/trial", { id: id, action: action }).then(function (res) {
        TRIAL.asking = false;
        if (res.ok && res.data && res.data.ok && S.data) {
          S.data.language_trial = res.data.trial || null;
          syncTrial();
        }
      }, function () {
        TRIAL.asking = false;
      });
    };
    if (hidden) {
      send();
    } else {
      afterFocus(send);
    }
  }

  /* Keep or Revert. The prompt goes at once; one the monitor did not hear comes back. Keep needs no grant (nothing reopens);
   * Revert asks for one first (the monitor reopens the window in the previous language). */
  function answerTrial(action) {
    var id = TRIAL.id;
    if (!TRIAL.el || id === null) {
      return;
    }
    TRIAL.answered = id;
    closeTrial();
    var send = function () {
      api("POST", "/api/language/trial", { id: id, action: action }).then(function (res) {
        if (res.ok && res.data && S.data) {
          S.data.language_trial = res.data.trial || null;
        } else if (!res.ok && TRIAL.answered === id) {
          TRIAL.answered = null;
          syncTrial();
        }
      }, function () {
        if (TRIAL.answered === id) {
          TRIAL.answered = null;
          syncTrial();
        }
      });
    };
    if (action === "keep") {
      var back = $("#set-language") || $("#main");
      if (back) {
        back.focus();
      }
      send();
    } else {
      afterFocus(send);
    }
  }

  function trialClick(event) {
    var button = event.target && event.target.closest ? event.target.closest("button[data-action]") : null;
    var action = button ? button.getAttribute("data-action") : "";
    if (action === "trial-keep" || action === "trial-revert") {
      answerTrial(action === "trial-keep" ? "keep" : "revert");
    }
  }

  /* The prompt's keys: Esc reverts, Enter on the dialog keeps (on a button it is the button's own), Tab and Shift+Tab stay on
   * Keep and Revert. A held key's repeat answers nothing (#115's critic 1). While a trial waits for its prompt (behind an
   * opening, or a task before the prompt opens), Enter, Space and Esc are cancelled as they go down: they still end the
   * opening, and Chromium then makes no keypress of them. That keypress is an input event of its own, which can reach the
   * page after the prompt opened and click Keep, which has focus (#115's review). */
  function trialKey(event) {
    var key = event.key;
    if (!TRIAL.el) {
      if ((key === "Enter" || key === " " || key === "Escape") && trialView()) {
        event.preventDefault();
      }
      return;
    }
    if (event.repeat) {
      if (key === "Enter" || key === " " || key === "Escape") {
        event.preventDefault();
      }
      return;
    }
    if (key === "Escape") {
      event.preventDefault();
      answerTrial("revert");
    } else if (key === "Enter" && event.target === TRIAL.el) {
      event.preventDefault();
      answerTrial("keep");
    } else if (key === "Tab") {
      var buttons = Array.prototype.slice.call(TRIAL.el.querySelectorAll("button[data-action]"));
      var at = buttons.indexOf(document.activeElement);
      var next = buttons[at < 0 ? (event.shiftKey ? buttons.length - 1 : 0) : (at + (event.shiftKey ? buttons.length - 1 : 1)) % buttons.length];
      if (next) {
        event.preventDefault();
        next.focus();
      }
    }
  }

  /* The hint beside the override names the detected price, never the override: that is what a blank field goes back to. */
  function planHintLine() {
    var plan = planFromState();
    var s = st();
    return plan.price !== null
      ? tLine("settings.row.plan_price_override.hint_known", { plan: planWords(s && s.plan), price: fmtPlanPrice(plan.price) })
      : tLine("settings.row.plan_price_override.hint_unknown");
  }

  function startupHintLine() {
    return S.data && S.data.dev ? tLine("settings.row.launch_on_startup.help_dev") : tLine("settings.row.launch_on_startup.help");
  }

  /* Words that follow the state. The page can be drawn before the first state, and a first sign-in or a new plan changes the plan
   * under a page that is open. Each is written only when it changes. */
  function syncHints(main) {
    [["#plan-hint", planHintLine()], ["#startup-hint", startupHintLine()]].forEach(function (pair) {
      var hint = $(pair[0], main);
      if (hint && hint.textContent !== pair[1].text) {
        writeLine(hint, pair[1]);
      }
    });
  }

  function alertLevels() {
    var raw = S.settings && Array.isArray(S.settings.alert_thresholds) ? S.settings.alert_thresholds : [];
    return raw.filter(function (v) { return typeof v === "number"; }).sort(function (a, b) { return a - b; });
  }

  function syncAlerts(main) {
    var enabled = !S.settings || S.settings.alerts_enabled !== false;
    var chips = $("#alert-chips", main);
    if (chips) {
      var none = tLine("settings.alerts.levels.none");
      var html = alertLevels().map(function (v) {
        return '<span class="nm-tchip" role="listitem"><b>' + esc(FMT.percent(String(v))) + '</b><button type="button" data-action="alert-remove" data-level="' + v + '" data-fid="alert-rm-' + v +
          '" aria-label="' + esc(t("settings.alerts.levels.remove", { level: fmtInt(v) })) + '"' + (enabled ? "" : " disabled") + ' data-needs-alerts="1">&times;</button></span>';
      }).join("") || '<span class="nm-note"' + lineAttrs(none) + ">" + esc(none.text) + "</span>";
      if (chips.getAttribute("data-sig") !== html) {
        chips.setAttribute("data-sig", html);
        replaceHtml(chips, html);
      }
    }
    main.querySelectorAll("[data-needs-alerts]").forEach(function (el) { el.disabled = !enabled; });
    var set = $("#alerts-set", main);
    if (set) {
      set.classList.toggle("is-off", !enabled);
    }
    var qh = S.settings ? S.settings.alert_quiet_hours : null;
    var on = $('[data-quiet="on"]', main), start = $("#quiet-start", main), end = $("#quiet-end", main);
    if (on && document.activeElement !== on) {
      on.checked = !!qh;
    }
    writeLine($("[data-lbl-quiet]", main), switchLine(!!qh));
    if (qh && start && document.activeElement !== start) {
      start.value = qh.start;
    }
    if (qh && end && document.activeElement !== end) {
      end.value = qh.end;
    }
    [start, end].forEach(function (el) {
      if (el) {
        el.disabled = !enabled || !qh;
      }
    });
  }

  // ── The usage guard ─────────────────────────────────────────────────────────────

  /* A number setting that may be left blank: a blank field is "off" (guard caps) or the default (the stagger). */
  function capRow(key, title, desc, placeholder, min, max) {
    var hint = typeof placeholder === "string" ? placeholder : lookCase(placeholder);
    return '<label class="nm-row-set"><span><span class="t"' + attrsOf(title) + ">" + htmlOf(title) + '</span><span class="d" id="desc-' + key + '"' + attrsOf(desc) + ">" + htmlOf(desc) +
      '</span></span><input class="nm-input" type="number" data-key="' + key + '" min="' + min + '" max="' + max + '" step="1" placeholder="' + esc(hint) +
      '" inputmode="numeric" aria-describedby="desc-' + key + " err-" + key + '"></label>' + errLine(key);
  }

  /* The Settings card. Its two blocks are filled by syncGuard: the live status and the one-click setup. */
  function guardCard() {
    var title = tLine("settings.guard.title");
    var meta = tLine("settings.guard.meta");
    var status = tLine("settings.guard.status.title");
    var setup = tLine("settings.guard.setup.title");
    return '<section class="nm-card wide" aria-label="' + esc(title.text) + '" data-card="guard"><div class="nm-card-in">' +
      '<div class="nm-card-t"><h2 class="nm-ttl"' + lineAttrs(title) + ">" + esc(title.text) + '</h2><span class="nm-meta-t"' + lineAttrs(meta) + ">" + esc(meta.text) +
      '</span></div><div class="nm-set" id="guard-set">' +
      toggleRow("guard_enabled", tLine("settings.guard.row.guard_enabled.title"), tLine("settings.guard.row.guard_enabled.help")) +
      capRow("guard_session_cap", tLine("settings.guard.row.guard_session_cap.title"), tLine("settings.guard.row.guard_session_cap.help", { min: fmtInt(PERCENT_MIN), max: fmtInt(PERCENT_MAX) }),
        PLACEHOLDERS.guard_session_cap(), PERCENT_MIN, PERCENT_MAX) +
      capRow("guard_weekly_cap", tLine("settings.guard.row.guard_weekly_cap.title"), tLine("settings.guard.row.guard_weekly_cap.help", { min: fmtInt(PERCENT_MIN), max: fmtInt(PERCENT_MAX) }),
        PLACEHOLDERS.guard_weekly_cap(), PERCENT_MIN, PERCENT_MAX) +
      capRow("guard_scoped_cap", tLine("settings.guard.row.guard_scoped_cap.title"),
        markup(tHtml("settings.guard.row.guard_scoped_cap.help", { model: nameInLine(GUARD_MODEL), min: fmtInt(PERCENT_MIN), max: fmtInt(PERCENT_MAX) })),
        PLACEHOLDERS.guard_scoped_cap(), PERCENT_MIN, PERCENT_MAX) +
      capRow("guard_resume_stagger_s", tLine("settings.guard.row.guard_resume_stagger_s.title"),
        tLine("settings.guard.row.guard_resume_stagger_s.help", { min: fmtInt(0), max: fmtInt(STAGGER_MAX) }), "120", 0, STAGGER_MAX) +
      '<div class="nm-row-set is-stack"><span><span class="t"' + lineAttrs(status) + ">" + esc(status.text) + '</span></span><div id="guard-live"></div></div>' +
      '<div class="nm-row-set is-stack"><span><span class="t"' + lineAttrs(setup) + ">" + esc(setup.text) + '</span><span class="d">' +
      tHtml("settings.guard.setup.help", { product: nameInLine(CLAUDE_CODE) }) + "</span></span>" +
      '<div id="guard-setup"></div></div></div></div></section>';
  }

  /* What /api/guard last said, in a shape the card can rely on whatever came back. */
  function guardView() {
    var answer = S.guard && typeof S.guard === "object" ? S.guard : {};
    var guard = answer.guard && typeof answer.guard === "object" ? answer.guard : {};
    return {
      known: !!S.guard,
      state: guard.state === "off" || guard.state === "armed" || guard.state === "holding" ? guard.state : "",
      over: Array.isArray(guard.over) ? guard.over : [],
      resumeAt: parseTime(guard.resume_at),
      policy: guard.policy && typeof guard.policy === "object" && !Array.isArray(guard.policy) ? guard.policy : {},
      told: Array.isArray(answer.told) ? answer.told : [],
      waiting: Array.isArray(answer.waiting) ? answer.waiting : [],
      watching: Array.isArray(answer.watching) ? answer.watching : [],
      setup: answer.setup && typeof answer.setup === "object" && !Array.isArray(answer.setup) ? answer.setup : null
    };
  }

  /* A session id as people say it: its first eight characters. */
  function shortId(id) {
    return id ? String(id).slice(0, 8) : "";
  }

  function folderName(path) {
    var parts = String(path || "").split(/[\\/]+/).filter(Boolean);
    return parts.length ? parts[parts.length - 1] : "";
  }

  function pctWords(value) {
    var n = num(value);
    return n === null ? "--" : n === Math.round(n) ? fmtPct(n) : fmtPct(n, 1);
  }

  /* "X, Y and Z" (English keeps its join, no Oxford comma; other languages join as Intl does: #91). */
  function listWords(items) {
    return FMT.list(items);
  }

  // The limits the guard's caps watch, as the armed story lists them (#100). One literal key a line.
  var WATCHED_WORDS = [
    ["session_cap", function (percent) { return tLine("settings.guard.live.watched.session", { percent: percent }); }],
    ["weekly_cap", function (percent) { return tLine("settings.guard.live.watched.weekly", { percent: percent }); }],
    ["scoped_cap", function (percent) { return tLine("settings.guard.live.watched.scoped", { percent: percent }); }]
  ];

  /* The limits the caps watch, as words: "session at 95%". */
  function watchedWords(policy) {
    var out = [];
    WATCHED_WORDS.forEach(function (pair) {
      if (num(policy[pair[0]]) !== null) {
        out.push(pair[1](pctWords(policy[pair[0]])));
      }
    });
    return out;
  }

  /* The armed story over the limits it watches (lines, from watchedWords): the list joined as the language joins one, each
   * item marked when it is English on another language's page. */
  function watchingHtml(watched) {
    return tHtml("settings.guard.live.watching", { limits: markup(listWords(watched.map(function (line) { return inLine(line).html; }))) });
  }

  /* The status block as it is before the monitor has answered: the shape of the common case, so nothing moves when it does. */
  function guardLivePlaceholder() {
    var chip = tLine("settings.guard.live.chip.armed");
    return '<div class="nm-verdict"><span class="nm-chip" data-pending="" aria-hidden="true" data-tone="neutral"' + lineAttrs(chip) + ">" + esc(chip.text) + "</span></div>" +
      '<p class="nm-story" data-pending="" aria-hidden="true">' + watchingHtml(watchedWords({ session_cap: 95, weekly_cap: 90 })) + "</p>" +
      '<div class="nm-actions"><button class="nm-btn" type="button" data-fid="guard-resume" disabled>' + tHtml("settings.guard.live.resume") + "</button></div>";
  }

  /* Who of a told session heard the notice: its main conversation, and how many of its agents (#41). An entry without
     these fields counts as its conversation, as the card counted before. */
  function toldWho(t) {
    var n = t && typeof t.agents === "number" && isFinite(t.agents) && t.agents > 0 ? Math.round(t.agents) : 0;
    return { main: !t || t.main !== false, agents: n };
  }

  function toldCount(mains, agents, sessions) {
    var talks = mains ? tPluralLine("settings.guard.count.conversations", mains, { count: fmtInt(mains) }) : null;
    var helpers = agents ? tPluralLine("settings.guard.count.agents", agents, { count: fmtInt(agents) }) : null;
    if (talks && helpers) {
      return lineWith(tLine("settings.guard.count.told_both", { conversations: talks.text, agents: helpers.text }), [talks, helpers]);
    }
    return talks || helpers || tPluralLine("settings.guard.count.sessions", sessions, { count: fmtInt(sessions) });
  }

  function whoLine(time, w) {
    var helpers = w.agents ? tPluralLine("settings.guard.count.agents", w.agents, { count: fmtInt(w.agents) }) : null;
    if (w.main && helpers) {
      return lineWith(tLine("settings.guard.told.conversation_agents", { time: time, agents: helpers.text }), [helpers]);
    }
    if (w.main) {
      return tLine("settings.guard.told.conversation", { time: time });
    }
    return helpers ? lineWith(tLine("settings.guard.told.agents_only", { time: time, agents: helpers.text }), [helpers]) :
      tLine("settings.guard.told.session", { time: time });
  }

  // The kinds of background work a watched conversation waits for, by agent/cli.py's SPENDING words (#41), and their words (#100).
  // One literal key a line.
  var WORK_WORDS = {
    workflow: function (n) { return tPluralLine("settings.guard.work.workflow", n, { count: fmtInt(n) }); },
    agent: function (n) { return tPluralLine("settings.guard.work.agent", n, { count: fmtInt(n) }); },
    teammate: function (n) { return tPluralLine("settings.guard.work.teammate", n, { count: fmtInt(n) }); },
    "cloud session": function (n) { return tPluralLine("settings.guard.work.cloud_session", n, { count: fmtInt(n) }); }
  };

  /* The background work a watched conversation waits for, as a line: "1 workflow, 2 agents" (#41), a unit list in the language's
   * join; a kind the page has no words for in the monitor's English word, marked as English. null when it waits for none. */
  function workLine(work) {
    if (!work || typeof work !== "object" || Array.isArray(work)) {
      return null;
    }
    var parts = Object.keys(work).filter(function (word) {
      return typeof work[word] === "number" && isFinite(work[word]) && work[word] >= 1;
    }).map(function (word) {
      var n = Math.round(work[word]);
      if (Object.prototype.hasOwnProperty.call(WORK_WORDS, word)) {
        return WORK_WORDS[word](n);
      }
      return { text: tPlural("settings.guard.work.unknown", n, { count: fmtInt(n), kind: word }), lang: "en" };
    });
    return parts.length ? lineWith({ text: FMT.list(parts.map(lineText), "unit"), lang: I18N.language }, parts) : null;
  }

  // The guard's chips, by state (#100). One literal key a line.
  var GUARD_CHIPS = {
    off: function () { return tLine("settings.guard.live.chip.off"); },
    armed: function () { return tLine("settings.guard.live.chip.armed"); },
    holding: function () { return tLine("settings.guard.live.chip.holding"); }
  };

  /* A limit over its cap, by its name: the session and weekly limits in the catalog's words; a scoped limit's label as the
   * monitor gives it (its English: "Fable weekly", "claude code weekly"), which nostromo and night_city set in capitals; none
   * at all is Limit. On another language's page (#102) a scoped limit is named as its card is (limitTag of the state's limit
   * of that name), else by the model the guard sends (limit.name.scoped), else as the monitor said it; in Gates' English by
   * labelCase ("Claude code weekly"). */
  function overLine(item) {
    var name = item && item.name;
    var label = item && item.label;
    if ((name === "session" || name === "weekly") && (!label || label === name)) {
      return name === "session" ? tLine("limit.name.session") : tLine("limit.name.weekly");
    }
    var said = String(label || name || "");
    if (!said) {
      return tLine("settings.guard.live.limit");
    }
    if (I18N.language !== "en") {
      var s = st();
      var limit = name && s && s.usage && Array.isArray(s.usage.limits) ? s.usage.limits.filter(function (l) {
        return l && l.label === name;
      })[0] : null;
      if (limit) {
        return limitTag(limit);
      }
      if (item.model) {
        return tLine("limit.name.scoped", { name: String(item.model) });
      }
    }
    return { text: I18N.language === "en" && gatesLook() ? labelCase(said, item.model) : said, lang: "en" };
  }

  /* A session id as a row's label (a name: nm-data, as written), or "unknown session" when the monitor gave none. */
  function sessionLabel(id) {
    return id ? nameLine(shortId(id)) : tLine("settings.guard.live.unknown_session");
  }

  /* A session that waits, as a row's label: its folder's name and its id's first eight characters (names: nm-data), or "unknown
   * folder" for a folder the monitor did not give. */
  function waiterLabel(w) {
    var folder = folderName(w.cwd);
    var place = folder ? nameLine(folder) : tLine("settings.guard.live.unknown_folder");
    if (!w.session_id) {
      return place;
    }
    var line = lineWith(tLine("settings.guard.live.folder_session", { folder: place.text, session: shortId(w.session_id) }), [place]);
    return folder ? nameLine(line.text) : line;
  }

  /* When a session started to wait, and what it waits for: "Since 3:47 PM · 1 workflow". */
  function sinceLine(ms, work) {
    var time = clockText(ms);
    return work ? lineWith(tLine("settings.guard.live.since_work", { time: time, work: work.text }), [work]) : tLine("settings.guard.live.since", { time: time });
  }

  /* Off, Armed or Holding. While holding: which limits are over their caps, when the hold ends, the sessions told of it and the
   * sessions that wait. Armed or holding, the conversations the Stop hook watches (#41). "Resume now" is there always and
   * works only while something waits. */
  function guardLiveHtml(v, nowMs) {
    if (!v.known) {
      return S.guardLost ? '<p class="nm-error" role="status">' + tHtml("settings.guard.live.lost") + "</p>" : guardLivePlaceholder();
    }
    if (!v.state) {
      return guardLivePlaceholder();
    }
    var chip = GUARD_CHIPS[v.state]();
    var tone = v.state === "off" ? ' class="nm-chip" data-tone="neutral"' : v.state === "armed" ? ' class="nm-chip is-ok" data-tone="ok"' :
      ' class="nm-chip solid is-crit" data-tone="alert"';
    var story;
    if (v.state === "off") {
      story = tHtml("settings.guard.live.off");
    } else if (v.state === "armed") {
      var watched = watchedWords(v.policy);
      story = watched.length ? watchingHtml(watched) : tHtml("settings.guard.live.no_caps");
    } else {
      story = tHtml("settings.guard.live.holding");
    }
    var hooks = v.setup && v.setup.hooks ? v.setup.hooks.state : "";
    if (v.state !== "off" && (hooks === "missing" || hooks === "partial")) {
      // the guard speaks through the hooks: its own sentence, after the story's
      story += " " + tHtml("settings.guard.live.hooks_missing", { install: t("settings.guard.setup.install") });
    }
    var rows = [];
    var more = function (n) { return [tPluralLine("settings.guard.live.more", n, { count: fmtInt(n) }), ""]; };
    if (v.state === "holding") {
      v.over.forEach(function (item) {
        rows.push([overLine(item), tLine("settings.guard.live.over", { percent: pctWords(item.percent), cap: pctWords(item.cap) })]);
      });
      var left = v.resumeAt === null ? null : v.resumeAt - nowMs;
      rows.push([tLine("settings.guard.live.resumes"), left === null ? tLine("settings.guard.live.resumes_unknown") : left > 60000 ?
        tLine("settings.guard.live.resumes_at", { time: clockText(v.resumeAt), remain: fmtRemain(left, true) }) :
        tLine("settings.guard.live.resumes_now", { time: clockText(v.resumeAt) })]);
      var heard = v.told.map(toldWho);
      var mains = heard.filter(function (w) { return w.main; }).length;
      var agents = heard.reduce(function (sum, w) { return sum + w.agents; }, 0);
      var untold = heard.filter(function (w) { return !w.main && w.agents; }).length;
      rows.push([tLine("settings.guard.live.told"), v.told.length ? toldCount(mains, agents, v.told.length) : tLine("settings.guard.live.told_none")]);
      v.told.slice(0, GUARD_LISTED).forEach(function (t, i) {
        rows.push([sessionLabel(t.session_id), whoLine(clockText(parseTime(t.told_at)), heard[i]), false, "", "", "nm-data"]);
      });
      if (v.told.length > GUARD_LISTED) {
        rows.push(more(v.told.length - GUARD_LISTED));
      }
      if (untold) {    // it waits for its agents, so it hears at its next prompt or tool call (#41)
        rows.push([tLine("settings.guard.live.not_told_label"), tPluralLine("settings.guard.live.not_told", untold, { count: fmtInt(untold) })]);
      }
    }
    if (v.state !== "off" && v.watching.length) {   // they wait for their background work: woken when the guard holds (#41)
      rows.push([tLine("settings.guard.live.watching_label"), tPluralLine("settings.guard.count.conversations", v.watching.length, { count: fmtInt(v.watching.length) })]);
      v.watching.slice(0, GUARD_LISTED).forEach(function (w) {
        rows.push([sessionLabel(w && w.session_id), sinceLine(parseTime(w && w.since), workLine(w && w.work)), false, "", "", "nm-data"]);
      });
      if (v.watching.length > GUARD_LISTED) {
        rows.push(more(v.watching.length - GUARD_LISTED));
      }
    }
    if (v.state === "holding" || v.waiting.length) {
      rows.push([tLine("settings.guard.live.waiting"), v.waiting.length ?
        tPluralLine("settings.guard.count.sessions", v.waiting.length, { count: fmtInt(v.waiting.length) }) : tLine("settings.guard.live.waiting_none")]);
      v.waiting.slice(0, GUARD_LISTED).forEach(function (w) {
        rows.push([waiterLabel(w), sinceLine(parseTime(w.since), null), false, w.cwd || "", "", "nm-data"]);
      });
      if (v.waiting.length > GUARD_LISTED) {
        rows.push(more(v.waiting.length - GUARD_LISTED));
      }
    }
    // While it is sent the button only says it is busy (aria-disabled keeps the keyboard focus on it); it is disabled when nothing waits.
    var state = S.resumeBusy ? ' aria-disabled="true"' : v.waiting.length > 0 ? "" : " disabled";
    return '<div class="nm-verdict"><span' + tone + lineAttrs(chip) + ">" + esc(chip.text) + '</span></div><p class="nm-story" role="status">' + story + "</p>" +
      (rows.length ? kvGrid(rows, "is-one") : "") +
      '<div class="nm-actions"><button class="nm-btn" type="button" data-action="guard-resume" data-fid="guard-resume"' + state + ">" +
      (S.resumeBusy ? tHtml("settings.guard.live.resuming") : tHtml("settings.guard.live.resume")) + "</button></div>";
  }

  // Where the hooks and the MCP tool stand, by the monitor's state codes (#100). One literal key a line.
  var HOOK_WORDS = {
    installed: function () { return tLine("settings.guard.setup.hooks_state.installed"); },
    missing: function () { return tLine("settings.guard.setup.hooks_state.missing"); },
    unknown: function () { return tLine("settings.guard.setup.hooks_state.unknown"); }
  };
  var MCP_WORDS = {
    registered: function () { return tLine("settings.guard.setup.mcp_state.registered"); },
    missing: function () { return tLine("settings.guard.setup.mcp_state.missing"); },
    other: function () { return tLine("settings.guard.setup.mcp_state.other"); },
    unknown: function () { return tLine("settings.guard.setup.mcp_state.unknown"); }
  };

  function hooksWords(hooks) {
    if (!hooks) {
      return HOOK_WORDS.unknown();
    }
    if (hooks.state === "partial") {
      return tLine("settings.guard.setup.hooks_state.partial", { installed: hooks.installed, total: hooks.total });
    }
    return entryOf(HOOK_WORDS, hooks.state, "unknown")();
  }

  function mcpWords(mcp) {
    return entryOf(MCP_WORDS, (mcp || {}).state, "unknown")();
  }

  function claudeWords(claude) {
    if (!claude || !claude.found) {
      return tLine("settings.guard.setup.claude_state.not_found");
    }
    if (!claude.version) {
      return tLine("settings.guard.setup.claude_state.version_unknown");
    }
    return claude.supported === false ? tLine("settings.guard.setup.claude_state.too_old", { version: claude.version, min: claude.min_version }) :
      nameLine(String(claude.version));
  }

  /* What an Install or a Remove did, in the monitor's plain words: a summary of what changed or was already so and where the backup
   * is, the warnings (and the command to run by hand when the monitor could not), and what went wrong, each in a box of its own and
   * only when it has something to say. Nothing here is a token or a secret. */
  function guardResultHtml(r) {
    if (!r || typeof r !== "object") {
      return "";
    }
    var changed = Array.isArray(r.changed) ? r.changed : [];
    var lines = changed.concat(Array.isArray(r.unchanged) ? r.unchanged : []);
    // English, and lines that all came as strings: one run of Python's English, as before (#102); else each line in its words
    var said = I18N.language === "en" || !lines.some(knownNote) ? lines.map(noteText).join(" ") : "";
    var head = r.ok ? (changed.length ? (r.action === "remove" ? tHtml("settings.guard.setup.result.removed") : tHtml("settings.guard.setup.result.installed")) :
      tHtml("settings.guard.setup.result.nothing")) : changed.length ? tHtml("settings.guard.setup.result.partly") : "";
    var summary = (head ? "<b>" + head + "</b> " : "") + (said ? englishData(said).html :
      lines.map(function (line) { return noteLine(line).html; }).join(" "));
    if (r.backup) {
      summary += (summary ? "<br>" : "") + tHtml("settings.guard.setup.result.backup", { path: tPath(r.backup) });
    }
    var notes = (Array.isArray(r.warnings) ? r.warnings : []).map(function (warning) { return noteLine(warning).html; });
    if (r.manual) {
      notes.push(tHtml("settings.guard.setup.result.by_hand", { command: tPath(r.manual) }));
    }
    return (summary ? '<div class="nm-callout" role="status">' + summary + "</div>" : "") +
      (notes.length ? '<div class="nm-callout is-warn" role="note">' + notes.join("<br>") + "</div>" : "") +
      (Array.isArray(r.errors) ? r.errors : []).map(function (error) {
        return '<p class="nm-error" role="alert">' + noteLine(error).html + "</p>";
      }).join("");
  }

  /* The one-click setup block: where setup stands, Install and Remove, what the last click did, and what it costs. When setup
   * cannot run here, why, and where to do it by hand. */
  function guardSetupHtml(v) {
    var s = v.setup;
    var busy = S.setup.busy;
    var hooks = tLine("settings.guard.setup.hooks");
    var mcp = tLine("settings.guard.setup.mcp");
    var claude = nameLine(CLAUDE_CODE);
    var rows;
    var notes = "";
    if (!s) {
      rows = kvGrid([[hooks, HOOK_WORDS.missing(), true], [mcp, MCP_WORDS.missing(), true], [claude, nameLine("2.1.160"), true, "", "nm-data"]], "is-one");
    } else {
      var where = s.claude && s.claude.path ? String(s.claude.path) : "";
      var version = claudeWords(s.claude);
      rows = kvGrid([[hooks, hooksWords(s.hooks)], [mcp, mcpWords(s.mcp)], [claude, version, false, where, version.lang === "" ? "nm-data" : ""]], "is-one");
      if (!s.available) {
        notes += '<div class="nm-callout is-warn" role="note"><b>' + tHtml("settings.guard.setup.unavailable") + "</b> " + (s.reason ? noteLine(s.reason).html : "") + " " +
          tHtml("settings.guard.setup.by_hand_link", { link: markup('<a href="' + esc(LINKS.hooks) + '" data-external="1">docs/AGENT_HOOK.md</a>') }) + "</div>";
      } else if (s.claude && s.claude.supported === false) {
        // Which claude: an old npm copy can come first on the PATH while another one is up to date.
        var update = tPath((s.claude.command || CLAUDE_COMMAND) + " update");
        notes += '<div class="nm-callout is-warn" role="note">' + (where
          ? tHtml("settings.guard.setup.too_old", { product: nameInLine(CLAUDE_CODE), version: s.claude.version, path: tPath(where), min: s.claude.min_version, command: update })
          : tHtml("settings.guard.setup.too_old_no_path", { product: nameInLine(CLAUDE_CODE), version: s.claude.version, min: s.claude.min_version, command: update })) + "</div>";
      }
      (Array.isArray(s.errors) ? s.errors : []).forEach(function (error) {
        notes += '<p class="nm-error" role="alert">' + noteLine(error).html + "</p>";
      });
    }
    // A button that cannot work here is disabled; one waiting on a click is only aria-disabled, so it keeps the keyboard focus.
    // Remove needs no Claude Code: it edits the settings file, and leaves the MCP tool to the manual line when claude is missing.
    var canRemove = !!s && (s.can_remove === undefined ? !!s.available : !!s.can_remove);
    var installState = !s || !s.available ? " disabled" : busy ? ' aria-disabled="true"' : "";
    var removeState = !canRemove ? " disabled" : busy ? ' aria-disabled="true"' : "";
    var failure = S.setup.failure;
    return rows + notes + '<div class="nm-actions">' +
      '<button class="nm-btn solid" type="button" data-action="guard-install" data-fid="guard-install"' + installState + ">" +
      (busy === "install" ? tHtml("settings.guard.setup.installing") : tHtml("settings.guard.setup.install")) + "</button>" +
      '<button class="nm-btn" type="button" data-action="guard-remove" data-fid="guard-remove"' + removeState + ">" +
      (busy === "remove" ? tHtml("settings.guard.setup.removing") : tHtml("settings.guard.setup.remove")) + "</button></div>" +
      guardResultHtml(S.setup.result) +
      (failure ? '<p class="nm-error" role="alert"' + lineLangAttr(failure.lang) + ">" + failure.html + "</p>" : "") +
      '<p class="nm-lede">' + tHtml("settings.guard.setup.cost") + "</p>";
  }

  /* Puts the two blocks in step with what the monitor last said. A block whose markup did not change is left alone, so a poll never
   * drops the focus of whoever is tabbing through its buttons. */
  function syncGuard(main) {
    main = main || $("#main");
    var v = guardView();
    var now = Date.now();
    [["#guard-live", guardLiveHtml(v, now)], ["#guard-setup", guardSetupHtml(v)]].forEach(function (pair) {
      var box = $(pair[0], main);
      if (box && box.getAttribute("data-sig") !== pair[1]) {
        box.setAttribute("data-sig", pair[1]);
        replaceHtml(box, pair[1]);
      }
    });
  }

  /* Asks /api/guard (the state, who was told, who waits, where setup stands). One ask at a time; the Settings page asks again every
   * GUARD_POLL_MS while it is on screen, and at once after a change. */
  function pollGuard() {
    if (S.guardFlight) {
      return;
    }
    S.guardFlight = true;
    S.guardAt = Date.now();
    api("GET", "/api/guard").then(function (res) {
      S.guardFlight = false;
      S.guardLost = !(res.ok && res.data);
      if (!S.guardLost) {
        S.guard = res.data;
      }
      syncGuard();
    }, function () {
      S.guardFlight = false;
      S.guardLost = true;
      syncGuard();
    });
  }

  /* Once a second, from tick(): ask again when it is time, and let the countdown move. */
  function guardTick() {
    if (S.page !== "settings" || S.formKey !== "settings" || document.visibilityState === "hidden") {
      return;
    }
    if (!S.guardFlight && Date.now() - S.guardAt >= GUARD_POLL_MS) {
      pollGuard();
    }
    syncGuard();
  }

  /* "Resume now": every session that waits on the guard is woken at once, whatever the limits say. */
  function guardResume() {
    if (S.resumeBusy) {
      return;
    }
    S.resumeBusy = true;
    syncGuard();
    api("POST", "/api/guard/resume").then(function (res) {
      S.resumeBusy = false;
      setStatus(res.ok ? tHtmlLine("settings.status.resume_requested") : tHtmlLine("settings.status.resume_failed", { reason: failReason(res) }), !res.ok);
      pollGuard();
    }, function () {
      S.resumeBusy = false;
      setStatus(tHtmlLine("settings.status.resume_lost"), true);
      syncGuard();
    });
  }

  /* Install or Remove. The monitor answers with what it did, or why it did not; either way the result stays beside the buttons. */
  function guardSetup(action) {
    if (S.setup.busy) {
      return;
    }
    S.setup = { busy: action, result: null, failure: null };
    syncGuard();
    api("POST", "/api/guard/setup", { action: action }).then(function (res) {
      var done = res.ok && res.data && typeof res.data === "object";
      S.setup = { busy: "", result: done ? res.data : null,
        failure: done ? null : tHtmlLine("settings.guard.setup.result.failed", { reason: failReason(res) }) };
      pollGuard();
      syncGuard();
    }, function () {
      S.setup = { busy: "", result: null, failure: tHtmlLine("settings.guard.setup.result.lost") };
      syncGuard();
    });
  }

  /* The colours a theme's card shows: one per accent, however many modes a theme has (Gates has each of its seven accents in
   * a dark and a light variant, so reading its variants one by one showed the system accent twice). The mode is the one the
   * page is in when it is the chosen theme, else the theme's first. */
  function themeSwatches(theme, current) {
    var mode = current && current.id === theme.id && current.mode ? current.mode : "";
    var order = [];
    var byAccent = {};
    (theme.variants || []).forEach(function (v) {
      var accent = v.accent || accentOf(v.id);
      if (!byAccent[accent]) {
        byAccent[accent] = [];
        order.push(accent);
      }
      byAccent[accent].push(v);
    });
    return order.map(function (accent) {
      var variants = byAccent[accent];
      var chosen = variants.filter(function (v) { return mode && v.mode === mode; })[0] || variants[0];
      return hex6(chosen.colors && (chosen.colors.accent || chosen.colors.text)) || "var(--border)";
    });
  }

  /* The words on a colour button, in capitals. A theme with one variant per colour shows that variant's name (Nostromo's
   * RAY TUBE for amber, Night City's RELIC). Gates has a dark and a light variant of each accent, so it shows the accent. */
  /* The name the theme gives an accent, or null when it gives none: a theme with modes names no accent (its picker shows the id). */
  function accentName(theme, accent) {
    var perMode = theme && theme.modes && theme.modes.length;
    var named = theme && !perMode ? (theme.variants || []).filter(function (v) {
      return (v.accent || accentOf(v.id)) === accent;
    })[0] : null;
    return named && named.name ? String(named.name) : null;
  }

  // Gates' accents on Settings' colour buttons (#100), and its modes. One literal key a line.
  var ACCENT_WORDS = {
    system: function () { return tLine("settings.theme.accent.system"); },
    blue: function () { return tLine("settings.theme.accent.blue"); },
    teal: function () { return tLine("settings.theme.accent.teal"); },
    purple: function () { return tLine("settings.theme.accent.purple"); },
    rose: function () { return tLine("settings.theme.accent.rose"); },
    orange: function () { return tLine("settings.theme.accent.orange"); },
    green: function () { return tLine("settings.theme.accent.green"); }
  };
  var MODE_WORDS = {
    system: function () { return tLine("settings.theme.mode.system"); },
    dark: function () { return tLine("settings.theme.mode.dark"); },
    light: function () { return tLine("settings.theme.mode.light"); }
  };

  /* A colour button's words in Settings (#100): the name the theme gives the colour (Nostromo's RAY TUBE, Night City's Blackwall:
   * a name, which Nostromo and Night City set in capitals), else Gates' word for its accent, else the id as it is. The sidebar's
   * buttons keep accentLabel (#98). */
  function accentButtonLine(theme, accent) {
    var name = accentName(theme, accent);
    if (name !== null) {
      return nameLine(name);
    }
    return Object.prototype.hasOwnProperty.call(ACCENT_WORDS, accent) ? ACCENT_WORDS[accent]() : bareLine(accent);
  }

  /* The words the status line names a colour by (Saved {setting}): the theme's name for it, else the colour's word in lower case
   * (the sidebar's tooltip, nav.colour.title.*: Gates' "Saved teal"), else the id as it is. */
  function accentSettingLine(theme, accent) {
    var name = accentName(theme, accent);
    return name !== null ? nameLine(name) : accentTipLine(accent);
  }

  function accentLabel(theme, accent) {
    var name = accentName(theme, accent);
    return FMT.upper(String(name === null ? accent : name), "en");
  }

  /* A name that is not the colour's id is shown, so the id is kept as the tooltip. */
  function accentTitled(theme, accent) {
    var name = accentName(theme, accent);
    return name !== null && name.toLowerCase() !== accent.toLowerCase();
  }

  // Each theme's tagline (#102), by its id: one literal key a line. A variant's name inside one is a placeholder.
  var TAGLINES = {
    nostromo: function () { return tHtmlLine("settings.theme.tagline.nostromo"); },
    night_city: function (v) { return tHtmlLine("settings.theme.tagline.night_city", { edgerun: v.edgerun, blackwall: v.blackwall }); },
    gates: function () { return tHtmlLine("settings.theme.tagline.gates"); },
    starbase: function (v) {
      return tHtmlLine("settings.theme.tagline.starbase", { federation: v.federation, empire: v.empire, republic: v.republic, dominion: v.dominion });
    },
    overseer: function () { return tHtmlLine("settings.theme.tagline.overseer"); }
  };

  /* A theme's tagline as { html, lang }: the catalog's, its variants' names filled in as names (nameInLine), when the theme is
   * the shipped one (the catalog's English, filled with the theme's variants' names, is the tagline the monitor sent, #102's
   * check finding 1); else the monitor's English, as before. */
  function taglineLine(t) {
    var key = "settings.theme.tagline." + t.id;
    var english = (I18N.fallback || {})[key];
    var names = {};
    (Array.isArray(t.variants) ? t.variants : []).forEach(function (v) {
      names[v.id] = String(v.name);
    });
    if (!Object.prototype.hasOwnProperty.call(TAGLINES, t.id) || typeof english !== "string" || fillText(english, names) !== String(t.tagline || "")) {
      return { html: esc(t.tagline || ""), lang: "en" };
    }
    var marked = {};
    Object.keys(names).forEach(function (id) {
      marked[id] = nameInLine(names[id]);
    });
    return TAGLINES[t.id](marked);
  }

  function syncThemePicker(main) {
    var cards = $("#set-themes", main);
    var accents = $("#set-accents", main);
    var mode = $("#set-mode", main);
    var meta = $("#set-theme-meta", main);
    if (!cards || !accents || !mode) {
      return;
    }
    var current = currentTheme();
    var list = S.themes || [];
    var cardsHtml = list.map(function (t) {
      var on = current && current.id === t.id;
      var swatches = themeSwatches(t, current).map(function (colour) {
        return '<i style="background:' + esc(colour) + '"></i>';
      }).join("");
      // a theme's name is a name; its tagline is the catalog's (taglineLine, #102)
      var tagline = taglineLine(t);
      return '<button type="button" class="nm-theme" data-theme-id="' + esc(t.id) + '" aria-pressed="' + (on ? "true" : "false") + '"><b' + lineAttrs(nameLine(t.name)) + ">" + esc(t.name) +
        "</b><small" + lineLangAttr(tagline.lang) + ">" + tagline.html + '</small><span class="nm-swatches" aria-hidden="true">' + swatches + "</span></button>";
    }).join("");
    if (cards.getAttribute("data-sig") !== cardsHtml) {
      var loading = tLine("settings.theme.loading");
      cards.setAttribute("data-sig", cardsHtml);
      // a card, a colour or a mode chosen from the keyboard keeps the focus, now pressed (#82): each kept by what it chooses
      replaceHtml(cards, cardsHtml || '<p class="nm-empty"' + lineAttrs(loading) + ">" + esc(loading.text) + "</p>", "data-theme-id");
    }
    var theme = current ? findTheme(current.id) : null;
    // the theme's and the colour's names: the element is a name's on another language's page (no inner span, like the metas
    // Nostromo types on other pages; nothing types on Settings)
    writeLine(meta, current ? tLine("settings.theme.meta", { theme: current.name, variant: String(current.variant_name || current.variant) }) : bareLine(""));
    if (I18N.language !== "en") {
      meta.setAttribute("translate", "no");
    }
    var seen = {};
    var accentList = [];
    ((theme && theme.variants) || []).forEach(function (v) {
      var a = v.accent || accentOf(v.id);
      if (!seen[a]) {
        seen[a] = true;
        accentList.push(a);
      }
    });
    var active = current ? accentOf(current.variant) : "";
    // every theme's names in full (buttons that wrap, not a fixed box); a tooltip where a name is not its colour's id, if the
    // theme's switch has tooltips (COLOUR_SWITCHES, #82: Overseer's has none, "hotrod" on Hot Rod saying nothing more)
    var sw = colourSwitch(theme ? theme.id : "");
    var accentHtml = accentList.map(function (a) {
      var label = accentButtonLine(theme, a);
      return '<button type="button" class="nm-btn' + (a === active ? " solid" : "") + '" data-accent="' + esc(a) + '"' +
        (sw.tip && accentTitled(theme, a) ? ' title="' + esc(accentTip(a)) + '"' : "") + ' aria-pressed="' + (a === active ? "true" : "false") + '"' + lineAttrs(label) + ">" +
        esc(label.text) + "</button>";
    }).join("");
    if (accents.getAttribute("data-sig") !== accentHtml) {
      accents.setAttribute("data-sig", accentHtml);
      replaceHtml(accents, accentHtml, "data-accent");
    }
    var modes = theme && theme.modes && theme.modes.length ? theme.modes : [];
    mode.hidden = !modes.length;
    if (modes.length) {
      var currentMode = S.settings.theme_mode || "system";
      var modeLabel = tLine("settings.theme.mode.label");
      var modeHtml = '<span class="nm-status nm-mode-k"' + lineAttrs(modeLabel) + ">" + esc(modeLabel.text) + '</span><span class="nm-seg">' + modes.map(function (m) {
        var words = Object.prototype.hasOwnProperty.call(MODE_WORDS, m) ? MODE_WORDS[m]() : bareLine(m);
        return '<button type="button" data-mode="' + esc(m) + '" class="' + (currentMode === m ? "on" : "") + '" aria-pressed="' + (currentMode === m ? "true" : "false") + '"' +
          lineAttrs(words) + ">" + esc(words.text) + "</button>";
      }).join("") + "</span>";
      if (mode.getAttribute("data-sig") !== modeHtml) {
        mode.setAttribute("data-sig", modeHtml);
        replaceHtml(mode, modeHtml, "data-mode");
      }
    }
  }

  function syncUpdate(main) {
    var u = S.data && S.data.update ? S.data.update : null;
    var install = $('[data-action="install-update"]', main);
    var skip = $('[data-action="skip-update"]', main);
    if (install) {
      install.hidden = !(u && u.available);
    }
    if (skip) {
      skip.hidden = !(u && u.available);
    }
    var status = $("#set-update-status", main);
    if (status) {
      var line = updateLineSaid();
      status.textContent = line.text;
      markLineLang(status, line.lang);                 // syncUpdateProgress writes the same text again, or hides it
    }
    syncUpdateProgress(main);                          // a running update: its block, the line hidden under it, Install busy
  }

  /* The release the state offers, "" for none. */
  function offeredVersion() {
    var u = S.data && S.data.update ? S.data.update : null;
    return u && u.available && u.info && u.info.version ? String(u.info.version) : "";
  }

  /* The line under the update buttons. What a click said stays while nothing is on offer, or while it is about the release that is:
   * "You are up to date." beside an Install button says nothing true. A check keeps `offered`, not `version`, which would also put
   * its words in the banner. */
  function updateLine() {
    return updateLineSaid().text;
  }

  /* The same line with the language it is in: { text, lang }. */
  function updateLineSaid() {
    var offered = offeredVersion();
    var about = S.update.version !== undefined ? S.update.version : S.update.offered;
    if (S.update.text && (!offered || about === offered)) {
      return { text: S.update.text, lang: S.update.lang };
    }
    return offered ? tLine("settings.update.offered", { version: offered }) : { text: "", lang: "" };
  }

  // ── The update banner ───────────────────────────────────────────────────────────

  var PLAIN_VERSION = /^[0-9A-Za-z][0-9A-Za-z._+-]{0,39}$/;

  /* The newer release the monitor has found, as {version, url, self}, or null: none found, or the user skipped exactly this
   * version (in the monitor's settings, or in this window a moment ago). Read from /api/state.update, whose block is
   * {available, version, url, can_self_update, skipped, info, skip_version}. */
  function pendingUpdate() {
    var u = S.data && S.data.update ? S.data.update : null;
    if (!u || !u.available) {
      return null;
    }
    var info = u.info || {};
    var version = String(u.version || info.version || "");
    if (!PLAIN_VERSION.test(version)) {
      return null;
    }
    var skipped = u.skipped === true || (!!u.skip_version && u.skip_version === version) || S.skipped === version;
    if (skipped) {
      return null;
    }
    var url = String(u.url || info.url || "");
    return { version: version, url: /^https:\/\/github\.com\//.test(url) ? url : "", self: u.can_self_update === true || info.can_self_update === true };
  }

  /* "Claude Usage Monitor vX.Y is available", with the three things to do about it. Nothing while no update is waiting. The
   * slot at its end holds a running update (#114): always empty and hidden here, so the banner's markup never changes with the
   * run; syncUpdateProgress draws the run into it after each paint. aria-live="off": only the block's own status line speaks. */
  function updateBanner() {
    var found = pendingUpdate();
    if (!found) {
      return "";
    }
    var said = S.update.version === found.version && S.update.text ? S.update : { text: "", lang: "" };
    return '<div class="nm-update" role="status" aria-label="' + esc(t("banner.update.label")) + '"><div class="nm-update-t"><b>' +
      tHtml("banner.update.title", { app: tName(APP_NAME), version: found.version }) + "</b>" +
      "<span>" + (found.self ? tHtml("banner.update.installs") : tHtml("banner.update.opens")) + "</span></div>" +
      '<div class="nm-actions"><button class="nm-btn solid" type="button" data-action="update-now" data-fid="update-now">' +
      tHtml("banner.update.button.now") + "</button>" +
      (found.url ? '<button class="nm-btn" type="button" data-action="update-notes" data-fid="update-notes">' + tHtml("banner.update.button.notes") + "</button>" : "") +
      '<button class="nm-btn" type="button" data-action="update-skip" data-fid="update-skip">' + tHtml("banner.update.button.skip") + "</button></div>" +
      '<p class="nm-status" role="status"' + lineLangAttr(said.lang) + ">" + esc(said.text) + "</p>" +
      '<div class="nm-uprog" id="update-banner-progress" aria-live="off" hidden></div></div>';
  }

  /* The banner's three buttons. Update now is Install update's twin (#114): while a run goes it is aria-disabled and a click
   * sends nothing, and over a shown failure the block stays while the click is answered. */
  function updateAction(action) {
    var found = pendingUpdate();
    if (action === "update-now") {
      if (!updateRunBusy()) {
        installUpdateFromSettings();
      }
    } else if (action === "update-skip") {
      skipUpdate();
    } else if (action === "update-notes" && found && found.url) {
      openExternal(found.url);
    }
  }

  // ── The sign-in help (#28) ──────────────────────────────────────────────────────

  /* The two states only the user can fix: there is no sign-in (someone who uses Claude on the web or in the app and never ran
   * Claude Code), or the sign-in has expired or was turned down. */
  function needsSignIn(s) {
    return !!s && (s.status === "no_credentials" || s.status === "stale");
  }

  /* A command the user types: it keeps its case in every theme. */
  function codeText(text) {
    return tCode(text).html;
  }

  /* The copy button of one command (a key of COMMANDS). Only the button that was pressed gives the answer. */
  // The copy buttons' names for a screen reader, by command (#100). One literal key a line.
  var COPY_TITLES = {
    install: function () { return t("signin.copy.title.install"); },
    start: function () { return t("signin.copy.title.start", { product: CLAUDE_CODE }); }
  };

  function copyButton(which) {
    var answer = S.copyOf === which ? S.copy : "";
    var label = answer === "copied" ? tLine("signin.copy.copied") : answer === "select" ? tLine("signin.copy.select") : tLine("signin.copy.button");
    var title = answer === "copied" ? t("signin.copy.title.copied") : answer === "select" ? t("signin.copy.title.select") : COPY_TITLES[which]();
    return '<button class="nm-btn" type="button" data-action="copy-command" data-command="' + which + '" data-fid="signin-copy-' + which + '" aria-label="' +
      esc(title) + '"' + lineAttrs(label) + ">" + esc(label.text) + "</button>";
  }

  /* A command to run, with its copy button. */
  function commandRow(which) {
    return '<div class="nm-cmd" data-command="' + which + '">' + codeText(COMMANDS[which]) + copyButton(which) + "</div>";
  }

  /* The status banner for a missing or expired sign-in: what happened, what to do about it, and a button that looks again. With no
   * sign-in the steps start from nothing (installing Claude Code, which also gives the plan's limits to someone who uses Claude on
   * the web or in the app) and start Claude Code by its folder, since the installer leaves the PATH alone (#42); with an expired
   * one the monitor's own reason stays and the one thing to do is added, with the same command for a PC where claude is not
   * found, or opens an older Claude app that took the name. line is the status's words (linkLine), the expired one's heading. */
  function signInHelp(s, line) {
    var missing = s.status === "no_credentials";
    var busy = S.check.busy;
    var found = S.check.failed ? tHtmlLine("signin.check_failed") : S.check.still ?
      (missing ? tHtmlLine("signin.check_none") : tHtmlLine("signin.check_stale")) : null;
    var product = nameInLine(CLAUDE_CODE);
    var check = t("signin.check");                       // the button's words, as the sentences name it
    var body;
    if (missing) {
      var steps = [
        tHtml("signin.missing.step.open"),
        tHtml("signin.missing.step.install", { product: product }) + commandRow("install") + tHtml("signin.missing.step.install_note"),
        tHtml("signin.missing.step.start", { product: product }) + commandRow("start") + tHtml("signin.missing.step.start_note"),
        tHtml("signin.missing.step.back", { check: check })
      ];
      body = "<p>" + tHtml("signin.missing.why", { product: product }) + "</p><ol>" + steps.map(function (step) { return "<li>" + step + "</li>"; }).join("") +
        "</ol><p>" + tHtml("signin.missing.renews", { product: product }) + "</p>";
    } else {
      // An HTTP 403 (#55): Claude turned the sign-in down. Only a new sign-in fixes it, so its help asks for /login instead of
      // a message to Claude Code. The monitor's reason: its detail in the page's words (detailHtml, #102), else its English.
      var refused = s.signin_refused === 403;
      var detail = detailHtml(s);
      body = (detail ? "<p>" + detail.html + "</p>" : s.status_detail ? "<p" + lineLangAttr("en") + ">" + esc(s.status_detail) + "</p>" : "") + "<p>" +
        (refused
          ? tHtml("signin.expired.refused", { command: tCode(CLAUDE_COMMAND), login: tCode(LOGIN_COMMAND), check: check })
          : tHtml("signin.expired.renew", { product: product, command: tCode(CLAUDE_COMMAND), check: check })) +
        "</p><p>" + tHtml("signin.expired.not_found", { command: tCode(CLAUDE_COMMAND) }) + "</p>" + commandRow("start");
    }
    var head = missing ? tLine("signin.missing.title") : line;
    return '<div class="nm-msg nm-help" role="region" aria-label="' + esc(t("signin.label")) + '"><b' + lineLangAttr(head.lang) + ">" +
      esc(head.text) + "</b>" + body +
      '<div class="nm-actions"><button class="nm-btn solid" type="button" data-action="check-again" data-fid="check-again"' + (busy ? ' aria-disabled="true"' : "") + ">" +
      (busy ? tHtml("signin.checking") : tHtml("signin.check")) + "</button>" +
      (missing ? '<span class="nm-links"><a href="' + esc(LINKS.readme) + '" data-external="1">' + tHtml("signin.readme") + "</a></span>" : "") + "</div>" +
      (found ? '<p class="nm-status" role="status"' + lineLangAttr(found.lang) + ">" + found.html + "</p>" : "") + "</div>";
  }

  /* Check again: asks the monitor to read the sign-in now (POST /api/refresh answers at once, the cycle runs after it) and keeps
   * "Checking…" on the button until the state of that cycle is in (syncCheck). One at a time. */
  function checkAgain() {
    if (S.check.busy) {
      return;
    }
    var s = st();
    var lost = function () {
      S.check = { busy: false, sent: true, from: "", at: 0, still: false, failed: true };
      renderPage();
    };
    S.check = { busy: true, sent: false, from: s && s.updated_at ? s.updated_at : "", at: Date.now(), still: false, failed: false };
    renderPage();
    api("POST", "/api/refresh").then(function (res) {
      if (!res.ok) {
        lost();
        return;
      }
      S.check.sent = true;
      poll(true);
    }, lost);
  }

  /* Brings a check to its end and says whether the panel changed. It is over when the monitor has published the cycle it was asked
   * for (the state's updated_at moved) or, whatever has arrived, after CHECK_WAIT_MS; a state that still needs a sign-in then
   * makes the panel say so. When the sign-in is found, or the status is another one, there is nothing left to say. */
  function syncCheck() {
    var c = S.check;
    var s = st();
    if (!needsSignIn(s)) {
      if (c.busy || c.still || c.failed) {
        S.check = { busy: false, sent: false, from: "", at: 0, still: false, failed: false };
        return true;
      }
      return false;
    }
    if (!c.busy || !c.sent || (s.updated_at === c.from && Date.now() - c.at < CHECK_WAIT_MS)) {
      return false;
    }
    S.check = { busy: false, sent: true, from: c.from, at: c.at, still: true, failed: false };
    return true;
  }

  /* The command, selected, so Ctrl+C takes it where the clipboard could not be written. which is a key of COMMANDS. */
  function selectCommand(which) {
    var code = $('.nm-help .nm-cmd[data-command="' + which + '"] code');
    var picked = window.getSelection ? window.getSelection() : null;
    if (code && picked && document.createRange) {
      var range = document.createRange();
      range.selectNodeContents(code);
      picked.removeAllRanges();
      picked.addRange(range);
    }
  }

  /* Copy: one command (a key of COMMANDS; any other does nothing) to the clipboard. Where the page may not write it (no clipboard,
   * or it refuses) the command is selected instead. The answer shows on that command's button for COPY_MS. */
  function copyCommand(which) {
    if (!Object.prototype.hasOwnProperty.call(COMMANDS, which)) {
      return;
    }
    var clip = window.navigator && window.navigator.clipboard;
    var answer = function (ok) {
      S.copy = ok ? "copied" : "select";
      S.copyOf = which;
      renderPage();
      if (!ok) {
        selectCommand(which);
      }
      window.clearTimeout(S.copyTimer);
      S.copyTimer = window.setTimeout(function () {
        S.copy = "";
        S.copyOf = "";
        renderPage();
      }, ok ? COPY_MS : COPY_SELECT_MS);
    };
    if (clip && typeof clip.writeText === "function") {
      try {
        clip.writeText(COMMANDS[which]).then(function () { answer(true); }, function () { answer(false); });
        return;
      } catch (e) {
        /* a clipboard that throws: the command is selected instead */
      }
    }
    answer(false);
  }

  /* The help panel's buttons. which is the copy button's data-command. */
  function helpAction(action, which) {
    if (action === "check-again") {
      checkAgain();
    } else if (action === "copy-command") {
      copyCommand(which);
    }
  }

  // ── About ───────────────────────────────────────────────────────────────────────

  /* The fonts the app bundles, by theme. All are under the SIL Open Font License 1.1, and each family's licence
   * text ships beside its files. Gates reads the fonts Windows already has and bundles none. */
  var BUNDLED_FONTS = [
    { theme: "Nostromo", families: ["Michroma", "IBM Plex Mono", "VT323"] },
    { theme: "Night City", families: ["Chakra Petch", "Rajdhani", "Share Tech Mono"] },
    { theme: "Starbase", families: ["Antonio", "Kufam", "Oxanium", "Titillium Web", "Martian Mono", "IBM Plex Mono"] },
    { theme: "Overseer", families: ["Azeret Mono", "IBM Plex Sans Condensed"] }
  ];
  var FONT_LICENCE = "SIL Open Font License 1.1";  // the fonts' licence: a name, as written
  var AUTHOR = "Chris Carpenter";                  // the credits' names, as written
  var ASSISTANT = "Claude";

  function fontsCardBody() {
    return BUNDLED_FONTS.map(function (group) {
      return '<p class="nm-note nm-tier"' + lineAttrs(nameLine(group.theme)) + ">" + esc(group.theme) + '</p><ul class="nm-supp">' +
        group.families.map(function (name) { return "<li" + lineAttrs(nameLine(name)) + ">" + esc(name) + "</li>"; }).join("") + "</ul>";
    }).join("") +
      '<p class="nm-note nm-disc">' + tHtml("about.fonts.gates") + " " + tHtml("about.fonts.licence") + "</p>";
  }

  /* The About page is built once, not as parts, so its update banner is kept in step by hand: the slot's markup is replaced only
   * when it changed (a banner rebuilt on every poll would drop the focus of whoever is tabbing through its buttons). display:
   * contents keeps the slot out of the layout, so the banner is a child of the page like it is on every other page. */
  function syncAboutBanner(main) {
    var slot = $("#about-update", main);
    if (!slot) {
      return;
    }
    var html = updateBanner();
    if (slot.getAttribute("data-sig") !== html) {
      slot.setAttribute("data-sig", html);
      replaceHtml(slot, html);
    }
  }

  function aboutPage(main) {
    if (S.formKey !== "about") {
      S.formKey = "about";
      S.sig = "";
      if (S.supporters && S.supporters.error) {
        S.supporters = null;                              // a list that failed is asked for again at this visit, not on every state
        S.supportersRequested = false;
      }
      var authors = tLine("about.credits.authors");
      var supporters = tLine("about.supporters.title");
      var thanks = tLine("about.supporters.meta");
      var loading = tLine("about.supporters.loading");
      main.innerHTML = pageHead("about") +
        '<div id="about-update" style="display:contents"></div>' +
        '<div class="nm-pgrid">' +
        card({
          key: "about-app", title: nameLine(APP_NAME), metaHtml: '<span class="nm-meta-t" id="about-version"></span>',
          body: '<p class="nm-lede">' + tHtml("about.app.lede", { product: nameInLine(CLAUDE_CODE) }) + "</p>" +
            '<p class="nm-lede">' + tHtml("about.app.licence") + "</p>" +
            '<p class="nm-note nm-disc">' + tHtml("about.app.basis") + "</p>"
        }) +
        card({
          key: "about-links", title: tLine("about.links.title"), meta: tLine("about.links.meta"),
          body: '<div class="nm-links"><a href="' + esc(LINKS.repo) + '" data-external="1">' + tHtml("about.links.repo") + "</a>" +
            '<a href="' + esc(LINKS.bug) + '" data-external="1">' + tHtml("about.links.bug") + "</a>" +
            '<a href="' + esc(LINKS.patreon) + '" data-external="1">' + tHtml("about.links.patreon") + "</a></div>"
        }) +
        card({
          // Claude Code plain in the meta, never a span, as in the metas Nostromo types on other pages (#98's critic 2); About
          // itself types nothing
          key: "about-credits", title: tLine("about.credits.title"), meta: tLine("about.credits.meta", { product: CLAUDE_CODE }),
          body: '<div class="nm-kv nm-authors"><span' + lineAttrs(authors) + ">" + esc(authors.text) + "</span><b>" +
            tHtml("about.credits.byline", { author: nameInLine(AUTHOR), assistant: nameInLine(ASSISTANT) }) + "</b></div>" +
            '<p class="nm-lede">' + tHtml("about.credits.v2", { product: nameInLine(CLAUDE_CODE) }) + "</p>" +
            '<p class="nm-lede">' + tHtml("about.credits.v1") + "</p>"
        }) +
        card({ key: "about-fonts", title: tLine("about.fonts.title"), meta: nameLine(FONT_LICENCE), body: fontsCardBody() }) +
        '<section class="nm-card wide" aria-label="' + esc(supporters.text) + '" data-card="about-supporters"><div class="nm-card-in"><div class="nm-card-t"><h2 class="nm-ttl"' +
        lineAttrs(supporters) + ">" + esc(supporters.text) + '</h2><span class="nm-meta-t" id="about-supporters-meta"' + lineAttrs(thanks) + ">" + esc(thanks.text) + "</span></div>" +
        '<div id="about-supporters"><p class="nm-empty"' + lineAttrs(loading) + ">" + esc(loading.text) + "</p></div></div></section>" +
        "</div>";
    }
    syncAboutBanner(main);
    syncBannerRun(main);                                  // the run in the update banner
    var version = S.data && S.data.version ? String(S.data.version) : "";
    writeLine($("#about-version", main), !version ? tLine("about.app.version_none") :
      S.data.dev ? tLine("about.app.version_dev", { version: version }) : tLine("about.app.version", { version: version }));
    if (!S.supportersRequested) {
      S.supportersRequested = true;
      // a list the monitor could not read: its reason (the monitor's own words in its 200 answer's error, failReason's for a
      // refusal), or none when the dashboard lost its link
      api("GET", "/api/supporters").then(function (res) {
        S.supporters = res.ok ? res.data : { supporters: [], error: true, reason: failReason(res) };
        renderSupporters(main);
      }, function () {
        S.supporters = { supporters: [], error: true, lost: true };
        renderSupporters(main);
      });
    }
    renderSupporters(main);
  }

  // Why the supporters list could not be had (#102), by Python's code: worded in every language (the owner, 2026-12-03), Python's
  // exception text no longer shown. One literal key a line, each its own code's.
  var SUPPORTERS_REASONS = {
    timed_out: function () { return tHtml("about.supporters.failure.timed_out"); },
    unreachable: function () { return tHtml("about.supporters.failure.unreachable"); },
    http: function (v) { return tHtml("about.supporters.failure.http", { status: String(v.status) }); },
    too_large: function () { return tHtml("about.supporters.failure.too_large"); },
    not_understood: function () { return tHtml("about.supporters.failure.not_understood"); },
    failed: function () { return tHtml("about.supporters.failure.failed"); }
  };
  var SUPPORTERS_VALUES = { http: ["status"] };

  /* The supporters list's failure in the page's words, as markup, or null for an answer without a code the page knows or
   * without the values its words need (then the monitor's English, as before). */
  function supportersReason(data) {
    if (!data || typeof data !== "object" || !Object.prototype.hasOwnProperty.call(SUPPORTERS_REASONS, data.code)) {
      return null;
    }
    var values = data.values && typeof data.values === "object" ? data.values : {};
    if ((SUPPORTERS_VALUES[data.code] || []).some(function (name) { return values[name] === undefined || values[name] === null; })) {
      return null;
    }
    return markup(SUPPORTERS_REASONS[data.code](values));
  }

  function renderSupporters(main) {
    var box = $("#about-supporters", main);
    if (!box) {
      return;
    }
    if (!S.supporters) {
      var loading = tLine("about.supporters.loading");
      box.innerHTML = '<p class="nm-empty"' + lineAttrs(loading) + ">" + esc(loading.text) + "</p>";
      return;
    }
    var groups = S.supporters.tiers && S.supporters.tiers.length
      ? S.supporters.tiers
      : (S.supporters.supporters || []).length ? [{ tier: "", names: S.supporters.supporters }] : [];
    var said = S.supporters.error;
    var reason = S.supporters.lost ? tHtml("about.supporters.reason_lost") : !said ? "" :
      tHtml("about.supporters.reason", { reason: isMarkup(S.supporters.reason) ? S.supporters.reason :
        supportersReason(S.supporters) || englishData(String(said)) });
    var note = reason ? '<p class="nm-note nm-disc">' + reason + "</p>" : "";
    if (groups.length) {
      // the tiers and the names are the list's own (#102's note): names, never translated
      box.innerHTML = groups.map(function (g) {
        return (g.tier ? '<p class="nm-note nm-tier"' + lineAttrs(nameLine(g.tier)) + ">" + esc(g.tier) + "</p>" : "") +
          '<ul class="nm-supp">' + g.names.map(function (n) { return "<li" + lineAttrs(nameLine(n)) + ">" + esc(n) + "</li>"; }).join("") + "</ul>";
      }).join("") + note;
    } else {
      var empty = said ? tLine("about.supporters.unavailable") : tLine("about.supporters.none");
      box.innerHTML = '<p class="nm-empty"' + lineAttrs(empty) + ">" + esc(empty.text) + "</p>" + note;
    }
    writeLine($("#about-supporters-meta", main), said ? tLine("about.supporters.meta_unavailable") : tLine("about.supporters.meta"));
  }

  function openExternal(url) {
    var bridge = window.pywebview && window.pywebview.api;
    if (bridge && typeof bridge.open_external === "function") {
      try {
        bridge.open_external(url);
        return;
      } catch (e) {
        /* fall through to the browser */
      }
    }
    window.open(url, "_blank", "noopener");
  }

  // ── Settings actions ────────────────────────────────────────────────────────────

  /* Settings' status line: the line, written once, the same in every look (#101). */
  function setStatus(line, isError) {
    S.status = { html: line.html, lang: line.lang, error: !!isError };
    var el = $("#set-status");
    if (el) {
      writeHtmlLine(el, line);
      el.className = "nm-status" + (isError ? " is-err" : "");
      startStatusClear(el);
    }
  }

  // Settings' status line clears itself (#123, the owner's answer): STATUS_CLEAR_MS after its last change the line is taken away
  // at once, with no motion, and the slot is today's empty line again. Its words are only removed, so a screen reader, which
  // heard the line once as it was written, hears nothing then. The count runs on the page's clock (Date.now) and waits while the
  // pointer, moved onto the line, rests there or the window is hidden, so a line is not missed; a new line starts it again, every
  // line alike, a refusal too; leaving Settings ends it (stopStatusClear). While the line shows, #main keeps the bar's height
  // (--pin-h), which each look's scroll padding reads, so a control Tab or focus() scrolls to stays above the bar however many
  // lines it takes, and the control a change came from is scrolled above the bar its line raises (keepStatusOffControl).
  var STATUS_CLEAR_MS = 6000;
  var STATUS_STEP_MS = 500;                      // how often the count looks; a longer gap (a PC asleep) counts as two looks
  var statusCount = { timer: 0, shown: 0, at: 0, room: null, roomOf: null, from: null, pointerOn: false, pointerOf: null };

  /* A line was written into el: the count starts again (not held by a pointer until it moves onto the line), #main keeps the
   * line's height from now on, and the control in use is kept out from under the bar. */
  function startStatusClear(el) {
    window.clearTimeout(statusCount.timer);
    statusCount.shown = 0;
    statusCount.at = Date.now();
    statusCount.pointerOn = false;
    statusCount.timer = window.setTimeout(countStatus, STATUS_STEP_MS);
    watchStatusRoom(el);
    watchStatusPointer(el);
    keepStatusOffControl(el);
  }

  /* One look of the count: the time since the last look counts unless the window is hidden or the pointer is on the line. */
  function countStatus() {
    statusCount.timer = 0;
    var el = $("#set-status");
    if (!el || !el.textContent) {
      return;
    }
    var now = Date.now();
    if (document.visibilityState !== "hidden" && !statusCount.pointerOn) {
      statusCount.shown += Math.min(Math.max(now - statusCount.at, 0), 2 * STATUS_STEP_MS);
    }
    statusCount.at = now;
    if (statusCount.shown < STATUS_CLEAR_MS) {
      statusCount.timer = window.setTimeout(countStatus, STATUS_STEP_MS);
      return;
    }
    S.status = { html: "", lang: "", error: false };
    writeHtmlLine(el, { html: "", lang: "" });
    el.className = "nm-status";
    if (statusCount.roomOf === el) {
      keepStatusRoom(el);                         // the scroll padding goes with the bar, at once
    }
  }

  /* Settings left: the count ends, the page keeps no line and #main no bar's height. */
  function stopStatusClear() {
    window.clearTimeout(statusCount.timer);
    statusCount.timer = 0;
    statusCount.from = null;
    statusCount.pointerOn = false;
    statusCount.pointerOf = null;
    S.status = { html: "", lang: "", error: false };
    if (statusCount.room) {
      statusCount.room.disconnect();
      var main = $("#main");
      if (main) {
        main.style.removeProperty("--pin-h");
      }
    }
    statusCount.room = null;
    statusCount.roomOf = null;
  }

  /* The line's height, kept on #main as --pin-h each time the line's box changes size (its words, a wrap, a narrower window, a
   * look), and none once it is empty. */
  function watchStatusRoom(el) {
    if (statusCount.roomOf === el || !window.ResizeObserver) {
      return;
    }
    if (statusCount.room) {
      statusCount.room.disconnect();
    }
    statusCount.roomOf = el;
    statusCount.room = new window.ResizeObserver(function () {
      keepStatusRoom(el);
    });
    statusCount.room.observe(el, { box: "border-box" });
  }

  function keepStatusRoom(el) {
    var main = el.parentNode;
    if (!main || !main.style) {
      return;
    }
    if (el.textContent) {
      main.style.setProperty("--pin-h", Math.ceil(el.getBoundingClientRect().height) + "px");
    } else {
      main.style.removeProperty("--pin-h");
    }
  }

  /* The control a change or a press on Settings came from: the one the bar its line raises keeps clear of when the focus is not
   * in #main (a save that answers after the focus moved on). */
  function noteStatusFrom(control) {
    statusCount.from = control && control.nodeType === 1 ? control : null;
  }

  /* Each line written: #main takes the bar's height at once (not at the observer's next turn), then the control in use (the
   * focused one in #main, else the one the change came from; a switch by its whole switch), if the bar covers it, is scrolled
   * just above the bar at once (block nearest: #main's scroll padding is the bar's height and 8 px). A change made at the
   * window's foot leaves its control in view, for the keyboard and for the pointer's next press. Once a write: a later resize
   * or wrap scrolls nothing. A control taller than the room above the bar cannot be cleared. */
  function keepStatusOffControl(el) {
    if (statusCount.roomOf !== el) {                    // no ResizeObserver: no page laid out to read
      return;
    }
    keepStatusRoom(el);
    var main = el.parentNode;
    var used = document.activeElement;
    if (!used || used === main || !main.contains(used)) {
      used = statusCount.from;
    }
    if (!used || !main.contains(used) || el.contains(used)) {
      return;
    }
    var shown = used.closest(".nm-toggle") || used;
    var box = shown.getBoundingClientRect(), bar = el.getBoundingClientRect();
    if (box.bottom > bar.top + 0.5 && box.top < bar.bottom - 0.5) {
      shown.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "instant" });
    }
  }

  /* The pointer holds the count only once it has moved onto the line: a bar laid out under a resting pointer matches :hover
   * with no move (as main.fx-quiet knows), and would hold a line nobody pointed at. A new line starts unheld. */
  function watchStatusPointer(el) {
    if (statusCount.pointerOf === el || !el.addEventListener) {
      return;
    }
    statusCount.pointerOf = el;
    el.addEventListener("pointermove", function (event) {
      if (event.movementX || event.movementY) {
        statusCount.pointerOn = true;
      }
    }, { passive: true });
    el.addEventListener("pointerleave", function () {
      statusCount.pointerOn = false;
    }, { passive: true });
  }

  /* An inline message under a setting, with the field marked invalid for assistive technology. */
  function fieldError(key, line) {
    var shown = document.getElementById("err-" + key);
    if (shown) {
      writeHtmlLine(shown, line || { html: "", lang: "" });
      shown.hidden = !line;
    }
    var fields = document.querySelectorAll('[data-key="' + key + '"]');
    if (key === "alert_thresholds") {
      fields = document.querySelectorAll("#alert-add");
    } else if (key === "alert_quiet_hours") {
      fields = document.querySelectorAll("#quiet-start, #quiet-end");
    }
    Array.prototype.forEach.call(fields, function (el) {
      if (line) {
        el.setAttribute("aria-invalid", "true");
      } else {
        el.removeAttribute("aria-invalid");
      }
    });
  }

  /* Posts a change. Resolves true when it was saved. setting is the line the status line names the change by (settingLine, a
   * theme's or a colour's name); errKey names the line the server's refusal shows under. */
  function saveSettings(patch, setting, errKey) {
    setStatus(tHtmlLine("settings.status.saving", { setting: inLine(setting) }), false);
    return api("POST", "/api/settings", patch).then(function (res) {
      if (res.ok && res.data) {
        S.settings = res.data.settings || S.settings;
        setStatus(tHtmlLine("settings.status.saved", { setting: inLine(setting) }), false);
        if (errKey) {
          fieldError(errKey, null);
        }
        if (Object.prototype.hasOwnProperty.call(patch, "billing_day") || Object.prototype.hasOwnProperty.call(patch, "plan_price_override")) {
          invalidateStats();
        }
        poll(true);
        if (Object.keys(patch).some(function (k) { return k.indexOf("guard_") === 0; })) {
          pollGuard();                                    // the guard's status follows its settings at once
        }
        syncSettings($("#main"));
        return true;
      }
      // the monitor's own words, as errorText(res) reads them, or its HTTP status: failReason
      var why = failReason(res);
      setStatus(tHtmlLine("settings.status.not_saved", { reason: why }), true);
      if (errKey) {
        fieldError(errKey, tHtmlLine("settings.field.not_saved", { reason: why }));
      }
      syncSettings($("#main"));
      return false;
    }, function () {
      setStatus(tHtmlLine("settings.status.not_saved_lost"), true);
      if (errKey) {
        fieldError(errKey, tHtmlLine("settings.field.lost"));
      }
      return false;
    });
  }

  // The words the status line names each setting by (Saving {setting}…, Saved {setting}), by its id: as before #100, the
  // setting's internal name in plain words (#100's start comment). One literal key a line (the UPDATE_REFUSED pattern). An id the
  // table lacks shows as its words, in English.
  var SETTING_WORDS = {
    show_floating: function () { return tLine("settings.setting.show_floating"); },
    show_taskbar: function () { return tLine("settings.setting.show_taskbar"); },
    float_transparent_bg: function () { return tLine("settings.setting.float_transparent_bg"); },
    float_text_fx: function () { return tLine("settings.setting.float_text_fx"); },
    taskbar_transparent_bg: function () { return tLine("settings.setting.taskbar_transparent_bg"); },
    taskbar_text_fx: function () { return tLine("settings.setting.taskbar_text_fx"); },
    hide_floating_in_fullscreen: function () { return tLine("settings.setting.hide_floating_in_fullscreen"); },
    show_scoped_rows: function () { return tLine("settings.setting.show_scoped_rows"); },
    reduce_motion: function () { return tLine("settings.setting.reduce_motion"); },
    poll_interval_ms: function () { return tLine("settings.setting.poll_interval_ms"); },
    billing_day: function () { return tLine("settings.setting.billing_day"); },
    plan_price_override: function () { return tLine("settings.setting.plan_price_override"); },
    alerts_enabled: function () { return tLine("settings.setting.alerts_enabled"); },
    alert_on_threshold: function () { return tLine("settings.setting.alert_on_threshold"); },
    alert_on_reset: function () { return tLine("settings.setting.alert_on_reset"); },
    alert_on_credits: function () { return tLine("settings.setting.alert_on_credits"); },
    guard_enabled: function () { return tLine("settings.setting.guard_enabled"); },
    guard_session_cap: function () { return tLine("settings.setting.guard_session_cap"); },
    guard_weekly_cap: function () { return tLine("settings.setting.guard_weekly_cap"); },
    guard_scoped_cap: function () { return tLine("settings.setting.guard_scoped_cap"); },
    guard_resume_stagger_s: function () { return tLine("settings.setting.guard_resume_stagger_s"); },
    launch_on_startup: function () { return tLine("settings.setting.launch_on_startup"); },
    check_updates: function () { return tLine("settings.setting.check_updates"); },
    quiet_hours: function () { return tLine("settings.setting.quiet_hours"); },
    alert_levels: function () { return tLine("settings.setting.alert_levels"); },
    language: function () { return tLine("settings.setting.language"); },
    mode_system: function () { return tLine("settings.setting.mode_system"); },
    mode_dark: function () { return tLine("settings.setting.mode_dark"); },
    mode_light: function () { return tLine("settings.setting.mode_light"); }
  };

  function settingLine(key) {
    return Object.prototype.hasOwnProperty.call(SETTING_WORDS, key) ? SETTING_WORDS[key]() : { text: String(key).replace(/_/g, " "), lang: "en" };
  }

  function applyThemeChoice(themeId, variantId) {
    var patch = { theme_id: themeId, theme_variant: variantId };
    var theme = findTheme(themeId);
    saveSettings(patch, nameLine(theme ? theme.name : themeId));
  }

  // A colour button in Settings or the sidebar: save the colour, named on the status line as its button names it.
  function chooseAccent(accent) {
    saveSettings({ theme_variant: accent }, accentSettingLine(findTheme((currentTheme() || {}).id), accent));
  }

  function quietChange(el) {
    var kind = el.getAttribute("data-quiet");
    var main = $("#main");
    var start = $("#quiet-start", main).value, end = $("#quiet-end", main).value;
    if (kind === "on") {
      if (el.checked) {
        saveSettings({ alert_quiet_hours: { start: start || "22:00", end: end || "07:00" } }, settingLine("quiet_hours"), "alert_quiet_hours");
      } else {
        saveSettings({ alert_quiet_hours: null }, settingLine("quiet_hours"), "alert_quiet_hours");
      }
      return;
    }
    if (!S.settings.alert_quiet_hours) {
      return;
    }
    if (!/^\d\d:\d\d$/.test(start) || !/^\d\d:\d\d$/.test(end)) {
      fieldError("alert_quiet_hours", tHtmlLine("settings.field.quiet_times"));
      return;
    }
    saveSettings({ alert_quiet_hours: { start: start, end: end } }, settingLine("quiet_hours"), "alert_quiet_hours");
  }

  function addLevel() {
    var input = $("#alert-add");
    var raw = String(input.value).trim();
    var levels = alertLevels();
    if (!/^\d{1,3}$/.test(raw) || +raw < PERCENT_MIN || +raw > PERCENT_MAX) {
      fieldError("alert_thresholds", tHtmlLine("settings.field.level_range", { min: fmtInt(PERCENT_MIN), max: fmtInt(PERCENT_MAX) }));
      return;
    }
    var n = parseInt(raw, 10);
    if (levels.indexOf(n) >= 0) {
      fieldError("alert_thresholds", tHtmlLine("settings.field.level_duplicate", { level: FMT.percent(String(n)) }));
      return;
    }
    if (levels.length >= LEVELS_MAX) {
      fieldError("alert_thresholds", tHtmlLine("settings.field.level_most"));
      return;
    }
    levels.push(n);
    levels.sort(function (a, b) { return a - b; });
    saveSettings({ alert_thresholds: levels }, settingLine("alert_levels"), "alert_thresholds").then(function (ok) {
      if (ok) {
        input.value = "";
      }
    });
  }

  function removeLevel(level) {
    var levels = alertLevels().filter(function (v) { return v !== level; });
    if (!levels.length) {
      fieldError("alert_thresholds", tHtmlLine("settings.field.level_last", { switch: t("settings.row.alert_on_threshold.title") }));
      return;
    }
    saveSettings({ alert_thresholds: levels }, settingLine("alert_levels"), "alert_thresholds");
  }

  function settingsChange(event) {
    var el = event.target;
    noteStatusFrom(el);
    if (el.getAttribute && el.hasAttribute("data-quiet")) {
      quietChange(el);
      return;
    }
    var key = el.getAttribute && el.getAttribute("data-key");
    if (!key) {
      return;
    }
    var value;
    if (el.type === "checkbox") {
      value = el.checked;
    } else if (key === "billing_day") {
      value = el.value === "" ? null : parseInt(el.value, 10);
    } else if (key === "plan_price_override") {
      if (el.value === "") {
        value = null;
      } else {
        value = Number(el.value);
        if (!isFinite(value) || value <= 0 || value > PRICE_MAX) {
          fieldError(key, tHtmlLine("settings.field.price", { min: fmtInt(0), max: fmtInt(PRICE_MAX) }));
          return;
        }
      }
    } else if (key === "poll_interval_ms") {
      value = parseInt(el.value, 10);
    } else if (key === "guard_session_cap" || key === "guard_weekly_cap" || key === "guard_scoped_cap") {
      var cap = String(el.value).trim();
      var capError = tHtmlLine("settings.field.cap", { min: fmtInt(PERCENT_MIN), max: fmtInt(PERCENT_MAX) });
      if (el.validity && el.validity.badInput) {          // text a number box cannot hold ("9e", "-") reads as "": not a blank
        fieldError(key, capError);
        return;
      } else if (cap === "") {
        value = null;                                     // blank is off: the limit is not watched
      } else if (!/^\d{1,3}$/.test(cap) || +cap < PERCENT_MIN || +cap > PERCENT_MAX) {
        fieldError(key, capError);
        return;
      } else {
        value = parseInt(cap, 10);
      }
    } else if (key === "guard_resume_stagger_s") {
      var stagger = String(el.value).trim();
      if (!/^\d{1,3}$/.test(stagger) || +stagger > STAGGER_MAX) {
        fieldError(key, tHtmlLine("settings.field.stagger", { min: fmtInt(0), max: fmtInt(STAGGER_MAX) }));
        return;
      }
      value = parseInt(stagger, 10);
    } else {
      value = el.value;
    }
    var patch = {};
    patch[key] = value;
    saveSettings(patch, settingLine(key), key);
  }

  function settingsClick(event) {
    var target = event.target.closest ? event.target.closest("button") : null;
    if (!target) {
      return;
    }
    noteStatusFrom(target);
    if (target.hasAttribute("data-theme-id")) {
      var t = findTheme(target.getAttribute("data-theme-id"));
      if (t) {
        applyThemeChoice(t.id, accentOf(t.default_variant));
      }
      return;
    }
    if (target.hasAttribute("data-accent")) {
      chooseAccent(target.getAttribute("data-accent"));
      return;
    }
    if (target.hasAttribute("data-mode")) {
      var mode = target.getAttribute("data-mode");
      saveSettings({ theme_mode: mode }, settingLine("mode_" + mode));
      return;
    }
    var action = target.getAttribute("data-action");
    if (action === "alert-add") {
      addLevel();
    } else if (action === "alert-remove") {
      removeLevel(parseInt(target.getAttribute("data-level"), 10));
    } else if (action === "refresh") {
      api("POST", "/api/refresh").then(function (res) {
        setStatus(res.ok ? tHtmlLine("settings.status.refresh_requested") : tHtmlLine("settings.status.refresh_failed", { reason: failReason(res) }), !res.ok);
        poll(true);
      }, function () {
        setStatus(tHtmlLine("settings.status.refresh_lost"), true);
      });
    } else if (action === "check-update") {
      S.update = updateAnswer(tLine("settings.update.status.checking"), "offered", offeredVersion());
      api("POST", "/api/update/check").then(function (res) {
        S.update = updateAnswer(checkUpdateText(res), "offered", offeredVersion());
        api("GET", "/api/state").then(function (r) { if (r.ok) { S.data = r.data; S.etag = r.etag; } syncSettings($("#main")); });
      }, function () {
        S.update = updateAnswer(updateRefusal("check", null), "offered", offeredVersion());
        syncSettings($("#main"));
      });
    } else if (action === "install-update") {
      if (!updateRunBusy()) {                          // while a run goes the button is aria-disabled and a click sends nothing (#58)
        installUpdateFromSettings();
      }
    } else if (action === "skip-update") {
      skipUpdate();
    } else if (action === "language-apply") {
      applyLanguage();
    } else if (action === "guard-resume") {
      guardResume();
    } else if (action === "guard-install" || action === "guard-remove") {
      guardSetup(action === "guard-install" ? "install" : "remove");
    }
  }

  /* Apply the Language choice (#87). The next state carries the new locale, and onState reloads the page into it; a change
   * that changes what shows is a trial (#115): the monitor reopens the window in it, so the window it opens may first take the
   * front (afterFocus). */
  function applyLanguage() {
    var select = $("#set-language");
    if (select) {
      var value = select.value;
      afterFocus(function () {
        saveSettings({ language: value }, settingLine("language"));
      });
    }
  }

  /* Update now. The monitor says what it did. "browser": it opened the release page (a source run, or a release it will not
   * install silently). "installer": it started the checked silent update, and only restarts if the download passes the check.
   * One sentence per line, as before #97. */
  function installUpdate() {
    var found = pendingUpdate();
    var forVersion = found ? found.version : offeredVersion();  // a skipped release is still on offer here, and the click gets its answer
    S.update = updateAnswer(tLine("settings.update.status.installing"), "version", forVersion);
    refreshUpdateViews();
    api("POST", "/api/update/apply").then(function (res) {
      var mode = res.ok && res.data && res.data.result ? res.data.result.mode : "";
      var line;
      if (!res.ok) {
        line = updateRefusal("install", res);
      } else if (mode === "browser") {
        line = tLine("settings.update.status.browser");
      } else if (mode === "installer") {
        line = tLine("settings.update.status.installer");
        watchUpdateRun();
      } else {
        line = tLine("settings.update.status.not_started");
      }
      S.update = updateAnswer(line, "version", forVersion);
      refreshUpdateViews();
    }, function () {
      S.update = updateAnswer(updateRefusal("install", null), "version", forVersion);
      refreshUpdateViews();
    });
  }

  /* Skip this version: the banner goes at once, and comes back only for a newer one. */
  function skipUpdate() {
    var found = pendingUpdate();
    var forVersion = found ? found.version : offeredVersion();
    if (found) {
      S.skipped = found.version;
    }
    S.update = updateAnswer(tLine("settings.update.status.skipping"), "version", forVersion);
    refreshUpdateViews();
    api("POST", "/api/update/skip").then(function (res) {
      if (!res.ok) {
        S.skipped = "";
        S.update = updateAnswer(updateRefusal("skip", res), "version", forVersion);
      }
      refreshUpdateViews();
      poll(true);
    }, function () {
      S.skipped = "";
      S.update = updateAnswer(updateRefusal("skip", null), "version", forVersion);
      refreshUpdateViews();
    });
  }

  /* The update banner (on every page but Settings) and the Settings buttons say what S.update and the state now say. */
  function refreshUpdateViews() {
    if (S.page === "settings") {
      syncSettings($("#main"));
    } else {
      renderPage();
    }
  }

  // ── The update's progress (#58) ─────────────────────────────────────────────────
  // While an update runs, Settings → System shows its three steps, the limit cards' bar, the sizes and what it is doing, read
  // from GET /api/update/status: the updater's record (update_check.PROGRESS), ids and numbers that the page words. So does the
  // update banner on every other page (#114), with the same block under its line. The page asks every UPDATE_POLL_MS while a
  // run is shown and every UPDATE_IDLE_POLL_MS while Settings is open, or the banner shows, with a release on offer (the tray can
  // start a run too); never while the window is hidden, the page shows neither or nothing is on offer, and not again once the
  // monitor has no such route (404 or 501: an older monitor, or the dev server without --update-demo).

  var UPDATE_STATUS_PATH = "/api/update/status";
  var UPDATE_POLL_MS = 500;                // while a run is shown
  var UPDATE_IDLE_POLL_MS = 3000;          // while Settings or the banner shows a release on offer (the guard card's cadence)
  var UPDATE_LOST_AFTER = 3;               // asks in a row with no answer before a running update counts as lost
  var UPDATE_CLICK_GRACE_MS = 3000;        // after Install update, how long its start shows before the record has the run
  var UPDATE_RUN_APART_MS = 1000;          // two failures whose runs began further apart than this are two runs (age_s is to a tenth)
  // Owner question 1 on #58: how long the Check step stays the current one once the record has passed it. The SHA-256 is worked
  // out as the file arrives, so the check itself is one comparison; at 0 the Check chip shows done as soon as it has passed.
  var UPDATE_CHECK_HOLD_MS = 0;
  var UPDATE_CELLS = 32;                   // the limit cards' bar
  var MB_TENTH = 104857.6;                 // bytes in a tenth of a megabyte (1 MB = 1,048,576 bytes, as Windows counts them)
  // The step of each phase the record names (update_check.ACTIVE_PHASES): 0 Download, 1 Check, 2 Restart.
  var UPDATE_STEP_OF = { downloading: 0, checking: 1, starting: 2, restarting: 2 };
  // How a step chip is drawn, by how the step stands: [classes, data-tone], the guard card's tones.
  var UPDATE_STEP_LOOK = {
    done: ["is-ok", "ok"], now: ["", "acc"], next: ["", "neutral"], stalled: ["solid is-warn", "warn"], failed: ["solid is-crit", "alert"]
  };
  // The status line of an update that failed, by its code (update_check.REASONS), r being the record. Functions, so each text
  // is the catalog's at the moment it is drawn.
  var UPDATE_FAILED = {
    timeout: function (r) { return tHtml("settings.update.progress.failed.timeout", { seconds: FMT.number(String(r.timeout_s)) }); },
    network: function () { return tHtml("settings.update.progress.failed.network"); },
    http: function (r) { return tHtml("settings.update.progress.failed.http", { status: String(r.http_status) }); },
    redirect: function () { return tHtml("settings.update.progress.failed.redirect"); },
    too_large: function (r) { return tHtml("settings.update.progress.failed.too_large", { limit: FMT.number(String(r.limit_mb)) }); },
    cut_short: function () { return tHtml("settings.update.progress.failed.cut_short"); },
    digest: function () { return tHtml("settings.update.progress.failed.digest"); },
    rejected: function () { return tHtml("settings.update.progress.failed.rejected"); },
    helper: function () { return tHtml("settings.update.progress.failed.helper"); },
    local: function () { return tHtml("settings.update.progress.failed.local"); },
    error: function () { return tHtml("settings.update.progress.failed.error"); }
  };

  /* What the page knows of a running update (S.progress). */
  function updateProgressState() {
    return {
      status: null,        // the last record the route answered
      flight: false,       // an ask is on its way
      timer: 0,            // the next quick ask
      askedAt: 0,          // when the last ask went (ms)
      misses: 0,           // asks in a row that got no answer
      none: false,         // the monitor has no status route: nothing more is asked in this page load
      clickedAt: 0,        // when Install update started a run here (ms): the start view and the age rule count from it
      active: "",          // the record's phase after the last answer while it showed a run ("downloading" for the start), else ""
      checkAt: 0,          // when the record was first seen past the download (ms), for UPDATE_CHECK_HOLD_MS
      over: null,          // the S.update the block was drawn over: that line is the run's own, and stays hidden under it
      failOver: null,      // the S.update when the failure was first shown: a click gives S.update a new answer and ends it
      failStart: null,     // when that failure's run began (ms: the answer's time less its age_s), to tell a later run's from it
      failFor: "",         // the release on offer when it was shown: a failure that names no version is that release's only
      applying: null       // Install update clicked over a shown failure: { over, at }, the S.update its start shows over (true
                           // until installUpdate has drawn its own) and when, while the monitor answers the click
    };
  }

  function updateCount(value) {
    return typeof value === "number" && isFinite(value) && value >= 0 ? value : null;
  }

  function isRunPhase(phase) {
    return Object.prototype.hasOwnProperty.call(UPDATE_STEP_OF, phase);
  }

  /* Whether a record is about the release on offer. A failed one may name no version (a link that is not this project's). */
  function updateIsFor(rec, offered) {
    return !!rec && (rec.version === offered || (rec.version === null && rec.phase === "failed"));
  }

  /* Just after Install update started a run, a record with no run in it yet (none answered, idle, or a failure older than the
   * click) is the click's run not begun: the start view shows instead. A running record is shown as it is. */
  function updateStale(p, rec, now) {
    var since = now - p.clickedAt;
    if (!p.clickedAt || since > UPDATE_CLICK_GRACE_MS) {
      return false;
    }
    return !rec || rec.phase === "idle" || (rec.phase === "failed" && (updateCount(rec.age_s) || 0) * 1000 > since + 1000);
  }

  /* Owner question 4 on #58: how long a failure stays. Until the next click on an update button (Check for updates now, Install
   * update, Skip this version, or the banner's), each of which gives S.update a new answer that then shows in its place, or
   * until a new run starts; and only while its release is on offer (a failure that names no version, a link that was not this
   * project's, is the release's that was on offer when it was shown). updateFailureNew says which failures are shown at all. */
  function updateFailureLasts(p, update, offered) {
    return p.failOver !== null && p.failOver === update && ((p.status !== null && p.status.version !== null) || p.failFor === offered);
  }

  /* Part of question 4: whether a failed record whose run began at start (the page's clock) is shown. Yes for the first one
   * since a run was seen going or started here, and for one whose run began later than the shown one's (the tray started
   * another); a failure that a click ended does not come back with the next answer of the same run. */
  function updateFailureNew(p, start) {
    return p.failOver === null || p.failStart === null || start - p.failStart > UPDATE_RUN_APART_MS;
  }

  /* A run was seen going, or was started here: the failure shown before it is over. */
  function endUpdateFailure(p) {
    p.failOver = null;
    p.failStart = null;
    p.failFor = "";
  }

  /* What Settings shows of the update, from what the page knows (p is S.progress), or null for nothing (today's line). kind is
   * "start" (just after Install update, before the record has the run), "run", "failed", "lost" (the monitor stopped answering
   * while the update downloaded or was checked) or "gone" (it stopped answering once it had begun to close for the installer).
   * hold is UPDATE_CHECK_HOLD_MS unless given. */
  function progressView(p, now, offered, update, hold) {
    if (p.none || !offered) {
      return null;
    }
    var rec = p.status;
    var phase = rec ? rec.phase : "";
    if (p.misses >= UPDATE_LOST_AFTER && p.active) {       // never with no run: a monitor that quits keeps today's line
      var last = isRunPhase(phase) && updateIsFor(rec, offered) ? rec : null;
      var going = p.active === "starting" || p.active === "restarting";
      return updateViewOf(going ? "gone" : "lost", going ? "restarting" : p.active, last, offered);
    }
    if (isRunPhase(phase) && updateIsFor(rec, offered)) {
      var waited = hold === undefined ? UPDATE_CHECK_HOLD_MS : hold;
      var held = (phase === "starting" || phase === "restarting") && waited > 0 && p.checkAt > 0 && now - p.checkAt < waited;
      return updateViewOf("run", held ? "checking" : phase, rec, offered);
    }
    var a = p.applying;
    if ((a && (a.over === true || a.over === update) && now - a.at <= UPDATE_CLICK_GRACE_MS) || updateStale(p, rec, now)) {
      return updateViewOf("start", "downloading", null, offered);
    }
    if (phase === "failed" && updateIsFor(rec, offered) && updateFailureLasts(p, update, offered)) {
      return updateViewOf("failed", rec.failed_in, rec, offered);
    }
    return null;
  }

  function updateViewOf(kind, phase, rec, offered) {
    var step = isRunPhase(phase) ? UPDATE_STEP_OF[phase] : 0;        // a failure outside every phase is the download's
    var stalled = kind === "run" && phase === "downloading" && rec.stalled === true;
    return {
      kind: kind, phase: isRunPhase(phase) ? phase : "downloading", step: step,
      state: kind === "failed" || kind === "lost" ? "failed" : stalled ? "stalled" : "now",
      done: rec ? updateCount(rec.done) || 0 : 0, total: rec ? updateCount(rec.total) : null,
      full: step > 0,                                                // past the download: the whole file is in
      stalled: stalled, version: rec && typeof rec.version === "string" ? rec.version : offered, record: rec,
      busy: kind === "start" || kind === "run" || kind === "gone"
    };
  }

  /* A megabyte figure from tenths, in the locale's numbers ("4.2"; French "4,2"). */
  function mbText(tenths) {
    return FMT.number((Math.max(0, tenths) / 10).toFixed(1));
  }

  /* done of total, to a tenth of a megabyte: the total rounded and the done floored, so the done never reads the total's figure
   * before the last byte (it is written a tenth lower where the two would read the same) and reads it at the end. */
  function updateSizes(done, total) {
    var whole = Math.round(total / MB_TENTH);
    var got = done >= total ? whole : Math.floor(done / MB_TENTH);
    if (done < total && got >= whole) {
      got = whole - 1;
    }
    return { done: mbText(got), total: mbText(whole) };
  }

  /* Which sizes line a view has, with its figures: "connecting" (no byte yet and no size), "size" (done of total), "so_far"
   * (the size not known), or "" (nothing to say). A whole file of no announced size reads as done of itself. */
  function updateSizeOf(view) {
    if (view.kind === "start" || (view.kind === "run" && view.phase === "downloading" && view.done === 0 && view.total === null)) {
      return { which: "connecting" };
    }
    if (view.total !== null || (view.full && view.done > 0)) {
      var sizes = updateSizes(view.done, view.total !== null ? view.total : view.done);
      return { which: "size", done: sizes.done, total: sizes.total };
    }
    return view.done > 0 ? { which: "so_far", done: mbText(Math.floor(view.done / MB_TENTH)) } : { which: "" };
  }

  function updateSizeHtml(size) {
    if (size.which === "connecting") {
      return tHtml("settings.update.progress.connecting");
    }
    if (size.which === "size") {
      return tHtml("settings.update.progress.size", { done: size.done, total: size.total });
    }
    return size.which === "so_far" ? tHtml("settings.update.progress.size_unknown", { done: size.done }) : "";
  }

  /* The same as plain text, for what a screen reader says of the bar. */
  function updateSizeText(size) {
    if (size.which === "connecting") {
      return t("settings.update.progress.connecting");
    }
    if (size.which === "size") {
      return t("settings.update.progress.size", { done: size.done, total: size.total });
    }
    return size.which === "so_far" ? t("settings.update.progress.size_unknown", { done: size.done }) : "";
  }

  /* The steps as three chips: those before the current one done, the current one as the view stands, the rest next. */
  function updateStepsHtml(view) {
    var words = [tHtml("settings.update.progress.step.download"), tHtml("settings.update.progress.step.check"),
      tHtml("settings.update.progress.step.restart")];
    return words.map(function (word, i) {
      var stand = i < view.step ? "done" : i === view.step ? view.state : "next";
      var look = UPDATE_STEP_LOOK[stand];
      return '<span class="nm-chip' + (look[0] ? " " + look[0] : "") + '" data-tone="' + look[1] + '" data-step="' + stand + '">' +
        word + "</span>";
    }).join("");
  }

  /* The bar: the share written so far, whole once the download is in, the theme's pending bar while the size is not known
   * (data-pending, which motion.js marks), and hot once the update failed. */
  function updateBar(view) {
    var pending = (view.kind === "start" || view.kind === "run") && !view.full && view.total === null;
    var pct = view.full ? 100 : view.total ? clamp(view.done / view.total * 100, 0, 100) : 0;
    return { pct: pending ? 0 : pct, pending: pending, hot: view.state === "failed" };
  }

  /* What the bar shows, as its data-sig: the lit cells and the part of the next one, to a tenth as cellsHTML writes it, so the
   * bar moves with every block that arrives and not only once a whole cell (a 32nd of the file) is full. */
  function updateBarSig(bar) {
    var x = bar.pct / 100 * UPDATE_CELLS;
    var lit = Math.floor(x);
    return (bar.pending ? "pending:" : "") + (bar.hot ? "hot:" : "") + lit + ":" + ((x - lit) * 100).toFixed(1);
  }

  /* The status line: what the update is doing, or why it stopped. */
  function updateLineHtml(view) {
    if (view.kind === "lost") {
      return tHtml("settings.update.progress.lost");
    }
    if (view.kind === "gone") {
      return tHtml("settings.update.progress.gone");                 // no version: if the installer cannot run, the old one comes back
    }
    if (view.kind === "failed") {
      var r = view.record;
      var code = Object.prototype.hasOwnProperty.call(UPDATE_FAILED, r.reason) ? r.reason : "error";
      var number = { http: r.http_status, timeout: r.timeout_s, too_large: r.limit_mb }[code];
      return UPDATE_FAILED[number === undefined || updateCount(number) !== null ? code : "error"](r);
    }
    if (view.stalled) {
      return tHtml("settings.update.progress.stalled");
    }
    if (view.phase === "checking") {
      return tHtml("settings.update.progress.checking");
    }
    if (view.phase === "starting") {
      return tHtml("settings.update.progress.starting");
    }
    if (view.phase === "restarting") {
      return tHtml("settings.update.progress.restarting", { version: view.version });
    }
    return view.total === null && view.done > 0 ? tHtml("settings.update.progress.downloading_unknown", { version: view.version }) :
      tHtml("settings.update.progress.downloading", { version: view.version });
  }

  /* The parts of the block for a view: its tone, the chips, the bar, the sizes and the status line. */
  function progressParts(view) {
    var bar = updateBar(view);
    var size = updateSizeOf(view);
    return {
      tone: view.state === "failed" ? "is-crit" : view.state === "stalled" ? "is-warn" : "",
      steps: updateStepsHtml(view), bar: bar, barSig: updateBarSig(bar), cells: cellsHTML(UPDATE_CELLS, bar.pct),
      now: bar.pending ? null : Math.floor(bar.pct), text: updateSizeText(size), size: updateSizeHtml(size),
      line: updateLineHtml(view), err: view.state === "failed"
    };
  }

  /* The block's markup as it is first drawn; later answers patch its parts (patchUpdateBlock). */
  function progressHtml(parts) {
    return '<div class="nm-verdict" data-part="steps" data-sig="' + esc(parts.steps) + '">' + parts.steps + "</div>" +
      '<div role="progressbar" data-part="bar" aria-label="' + esc(t("settings.update.progress.label")) + '" aria-valuemin="0" aria-valuemax="100"' +
      (parts.now === null ? "" : ' aria-valuenow="' + parts.now + '"') + (parts.text ? ' aria-valuetext="' + esc(parts.text) + '"' : "") + ">" +
      '<div class="nm-cells' + (parts.bar.hot ? " hot" : "") + '" aria-hidden="true" data-sig="' + esc(parts.barSig) + '"' +
      (parts.bar.pending ? ' data-pending=""' : "") + ">" + parts.cells + "</div></div>" +
      '<p class="nm-story" data-part="size" data-sig="' + esc(parts.size) + '">' + parts.size + "</p>" +
      '<p class="nm-status' + (parts.err ? " is-err" : "") + '" role="status" data-part="line" data-sig="' + esc(parts.line) + '">' +
      parts.line + "</p>";
  }

  /* Draws the block, or patches only the parts that changed (each keeps its data-sig), so an answer every half second leaves
   * alone what did not move: the chips are rebuilt only when a step changes (Gates tones a chip when it is added), the cells
   * when the bar moves, and the status line, a live region, only when its words change. */
  function patchUpdateBlock(box, parts) {
    if (!parts) {
      if (!box.hidden || box.getAttribute("data-sig")) {
        box.hidden = true;
        box.className = "nm-uprog";
        box.removeAttribute("data-sig");
        box.innerHTML = "";
      }
      return;
    }
    var tone = "nm-uprog" + (parts.tone ? " " + parts.tone : "");
    if (box.className !== tone) {
      box.className = tone;
    }
    box.hidden = false;
    var steps = $('[data-part="steps"]', box);
    var bar = $('[data-part="bar"]', box);
    var cells = bar ? $(".nm-cells", bar) : null;
    var size = $('[data-part="size"]', box);
    var line = $('[data-part="line"]', box);
    if (!box.getAttribute("data-sig") || !steps || !cells || !size || !line) {
      box.setAttribute("data-sig", "drawn");
      box.innerHTML = progressHtml(parts);
      return;
    }
    if (steps.getAttribute("data-sig") !== parts.steps) {
      steps.setAttribute("data-sig", parts.steps);
      steps.innerHTML = parts.steps;
    }
    if (parts.now === null) {
      bar.removeAttribute("aria-valuenow");
    } else {
      bar.setAttribute("aria-valuenow", String(parts.now));
    }
    if (parts.text) {
      bar.setAttribute("aria-valuetext", parts.text);
    } else {
      bar.removeAttribute("aria-valuetext");
    }
    if (cells.getAttribute("data-sig") !== parts.barSig) {
      cells.setAttribute("data-sig", parts.barSig);
      cells.className = "nm-cells" + (parts.bar.hot ? " hot" : "");
      cells.innerHTML = parts.cells;
      if (parts.bar.pending) {
        cells.setAttribute("data-pending", "");
      } else {
        cells.removeAttribute("data-pending");                       // the size came: the theme's arrival plays (motion.js)
      }
    }
    if (size.getAttribute("data-sig") !== parts.size) {
      size.setAttribute("data-sig", parts.size);
      size.innerHTML = parts.size;
    }
    var lineClass = "nm-status" + (parts.err ? " is-err" : "");
    if (line.className !== lineClass) {
      line.className = lineClass;
    }
    if (line.getAttribute("data-sig") !== parts.line) {
      line.setAttribute("data-sig", parts.line);
      line.innerHTML = parts.line;
    }
  }

  /* Where the page shows the run: Settings' System card, or else the update banner (#114). box: the block; line: the line under
   * the buttons, hidden while it is the run's own; button: the one that starts a run (Install update, Update now); own: the page
   * writes the line's words here (Settings; the banner's are its markup's, drawn with the banner). null: the page has neither. */
  function updateRunHost(main) {
    main = main || $("#main");
    if (!main) {
      return null;
    }
    var box = $("#set-update-progress", main);
    if (box) {
      return { box: box, line: $("#set-update-status", main), button: $('[data-action="install-update"]', main), own: true };
    }
    box = $("#update-banner-progress", main);
    if (!box) {
      return null;
    }
    return { box: box, line: $(".nm-update > .nm-status", main), button: $('.nm-update [data-action="update-now"]', main), own: false };
  }

  /* Puts the run's place (updateRunHost) in step with what the page knows: the block; the line under the buttons, hidden while
   * it is the run's own (an answer given after the run began shows with the block: under it on Settings, above it in the banner,
   * whose line comes first); and the button that starts a run, aria-disabled while one goes (it keeps the keyboard focus, and a
   * click sends nothing). */
  function syncUpdateProgress(main) {
    var host = updateRunHost(main);
    if (!host) {
      return;
    }
    var p = S.progress;
    var view = progressView(p, Date.now(), offeredVersion(), S.update);
    p.over = view ? (p.over === null ? S.update : p.over) : null;
    patchUpdateBlock(host.box, view ? progressParts(view) : null);
    var hide = !!view && S.update === p.over;
    if (host.line) {
      var text = hide ? "" : updateLine();
      host.line.hidden = hide;
      if (host.own && host.line.textContent !== text) {
        host.line.textContent = text;
      }
    }
    if (host.button) {
      if (view && view.busy) {
        host.button.setAttribute("aria-disabled", "true");
      } else {
        host.button.removeAttribute("aria-disabled");
      }
    }
  }

  /* The update banner's run (#114), each time the banner is drawn (renderPage after its paint, aboutPage): the block into its
   * slot (a banner whose part was rebuilt, or About's slot replaced, has an empty one: this refills it in the same task, before
   * the browser paints), and the page's first ask, at once, when it is wanted. askedAt is 0 until this page has asked: the first
   * state, which brings the offer, comes after the first paint, and a page change sets it back to 0 (stopUpdateAsks). */
  function syncBannerRun(main) {
    syncUpdateProgress(main);
    if (!S.progress.askedAt && !S.progress.flight && updateAsksWanted()) {
      askUpdateStatus();
    }
  }

  /* A run is going, or the monitor is closing for it: Install update and Update now send nothing. */
  function updateRunBusy() {
    var view = progressView(S.progress, Date.now(), offeredVersion(), S.update);
    return !!view && view.busy;
  }

  /* Whether the page has a place for the run: Settings once its form is drawn; any other page while its update banner shows (a
   * release on offer that was not skipped). Owner question 1 on #114: the banner asks as Settings does, so it also shows a run
   * it did not start (the tray menu's, or a failure on record). */
  function updateHostOpen() {
    return S.page === "settings" ? S.formKey === "settings" : pendingUpdate() !== null;
  }

  /* Whether the page asks about an update now: it has a place for the run (updateHostOpen), the window is visible, a release is
   * on offer (without one no run can start: the monitor needs its link) and the monitor has the route. */
  function updateAsksWanted() {
    return !S.progress.none && updateHostOpen() && document.visibilityState !== "hidden" && offeredVersion() !== "";
  }

  /* Asks GET /api/update/status, one ask at a time. */
  function askUpdateStatus() {
    var p = S.progress;
    window.clearTimeout(p.timer);
    p.timer = 0;
    if (p.flight || !updateAsksWanted()) {
      return;
    }
    p.flight = true;
    p.askedAt = Date.now();
    api("GET", UPDATE_STATUS_PATH).then(function (res) {
      p.flight = false;
      if (res.status === 404 || res.status === 501) {
        p.none = true;                                               // an older monitor, or a dev server without the demo
      } else if (res.ok && res.data && typeof res.data.phase === "string") {
        takeUpdateStatus(res.data);
      } else {
        p.misses += 1;
      }
      updateAnswered();
    }, function () {
      p.flight = false;
      p.misses += 1;
      updateAnswered();
    });
  }

  /* A record the monitor answered. A running one for the release on offer ends a failure shown before it; a failure is shown
   * from the first answer that has it (not one older than a click that started a new run), once for its run (updateFailureNew). */
  function takeUpdateStatus(rec) {
    var p = S.progress;
    var now = Date.now();
    var mine = isRunPhase(rec.phase) && updateIsFor(rec, offeredVersion());
    var start = now - (updateCount(rec.age_s) || 0) * 1000;
    p.status = rec;
    p.misses = 0;
    if (mine) {
      endUpdateFailure(p);
    } else if (rec.phase === "failed" && !updateStale(p, rec, now) && updateFailureNew(p, start)) {
      p.failOver = S.update;
      p.failStart = start;
      p.failFor = offeredVersion();
    }
    p.checkAt = mine && rec.phase !== "downloading" ? p.checkAt || now : 0;
    p.active = mine ? rec.phase : updateStale(p, rec, now) ? "downloading" : "";
  }

  /* After an answer, or an ask that got none: the rows follow, and while a run shows the next ask is due in UPDATE_POLL_MS. */
  function updateAnswered() {
    syncUpdateProgress();
    var p = S.progress;
    var view = progressView(p, Date.now(), offeredVersion(), S.update);
    if (view && (view.kind === "start" || view.kind === "run") && updateAsksWanted()) {
      p.timer = window.setTimeout(askUpdateStatus, UPDATE_POLL_MS);
    }
  }

  /* Once a second, from tick(): ask every UPDATE_IDLE_POLL_MS unless the quick asks of a run are going (a tray click can start a
   * run while Settings is open), and let the start view and a lost link follow the clock. Nothing is asked once the monitor has
   * gone to install the update. */
  function updateTick() {
    if (!updateAsksWanted()) {
      return;
    }
    var p = S.progress;
    var view = progressView(p, Date.now(), offeredVersion(), S.update);
    if (!p.flight && !p.timer && !(view && view.kind === "gone") && Date.now() - p.askedAt >= UPDATE_IDLE_POLL_MS) {
      askUpdateStatus();
    }
    syncUpdateProgress();
  }

  /* Another page opened: the quick asks stop, and the new page asks at once if it has a place for the run (askedAt 0: Settings
   * when its form is drawn, any other page through syncBannerRun). */
  function stopUpdateAsks() {
    window.clearTimeout(S.progress.timer);
    S.progress.timer = 0;
    S.progress.askedAt = 0;
  }

  /* Install update started the checked silent update (the monitor answered "installer"): the run shows at once, as its start
   * until the record has it, and is asked for every UPDATE_POLL_MS. Called from installUpdate. */
  function watchUpdateRun() {
    var p = S.progress;
    p.clickedAt = Date.now();
    p.active = "downloading";
    p.misses = 0;
    p.checkAt = 0;
    p.over = null;
    p.status = null;                                                 // what the monitor said before is the run before's
    endUpdateFailure(p);
    askUpdateStatus();
  }

  /* Install update on Settings, and Update now in the banner (#114). Over a failure that shows, the block stays, as the new
   * run's start, while the monitor answers the click, so the card or the banner does not drop to the one line and grow again:
   * if it starts the update, watchUpdateRun takes over; any other answer replaces the S.update the start shows over, and shows
   * in its place. With no failure shown it is installUpdate alone (a source run answers "browser", and the start's
   * "Downloading version" would not be true). */
  function installUpdateFromSettings() {
    var p = S.progress;
    var view = progressView(p, Date.now(), offeredVersion(), S.update);
    if (view && view.kind === "failed") {
      p.applying = { over: true, at: Date.now() };
      p.over = null;                                                 // the INSTALLING… answer is then the block's own, hidden under it
    }
    installUpdate();
    if (p.applying && p.applying.over === true) {
      p.applying.over = S.update;
    }
  }

  // ── Export ──────────────────────────────────────────────────────────────────────

  function pywebviewBridge() {
    return window.pywebview && window.pywebview.api ? window.pywebview.api : null;
  }

  /* The export card's line (S.exportStatus): one sentence of the catalog (line: tHtmlLine's { html, lang }), its file name or
   * path as it came (tPath), and the language of its words, which marks the line's element (#99). Nostromo and Night City set
   * the line in capitals; the path's span keeps its own case in every look. */
  function setExportStatus(line, isError) {
    S.exportStatus = { html: line.html, lang: line.lang, error: !!isError };
    var el = document.getElementById("export-status");
    if (el) {
      el.innerHTML = line.html;
      el.className = "nm-status" + (isError ? " is-err" : "");
      markLineLang(el, line.lang);
    }
  }

  // The save dialog's errors the page words (#102), by Python's code: one literal key a line.
  var EXPORT_REASONS = {
    dialog_open: function () { return tHtmlLine("history.export.reason_dialog_open"); },
    save_failed: function () { return tHtmlLine("history.export.reason_save_failed"); },
    not_ready: function () { return tHtmlLine("history.export.reason_not_ready"); },
    http: function (v) { return tHtmlLine("history.export.reason_http", { status: String(v.status) }); },
    unreachable: function () { return tHtmlLine("history.export.reason_unreachable"); },
    too_large: function () { return tHtmlLine("history.export.reason_too_large"); },
    write_failed: function (v) {
      return tHtmlLine("history.export.reason_write_failed", { name: tPath(String(v.name)), reason: pyData(String(v.reason), false) });
    }
  };
  var EXPORT_VALUES = { http: ["status"], write_failed: ["name", "reason"] };

  /* The save dialog's error in the page's words, as markup for history.export.failed's {reason} (as exportPhrase: shown as
   * written, marked lang when its language is not the sentence's), or null: an English page, an error without a code the page
   * knows or without the values its words need. */
  function exportReason(result, outer) {
    if (I18N.language === "en" || !result || typeof result !== "object" || !Object.prototype.hasOwnProperty.call(EXPORT_REASONS, result.code)) {
      return null;
    }
    var values = result.values && typeof result.values === "object" ? result.values : {};
    if ((EXPORT_VALUES[result.code] || []).some(function (name) { return values[name] === undefined || values[name] === null; })) {
      return null;
    }
    var line = EXPORT_REASONS[result.code](values);
    return markup('<span class="nm-path"' + (line.lang !== outer ? ' lang="' + esc(line.lang) + '"' : "") + ">" + line.html + "</span>");
  }

  /* A phrase of the page's own where the line has a path or a reason (the file the dialog chose, a reason the page words): the
   * path's span, so it shows as written in every look, marked with its language where that is not the line's (outer), and never
   * translate="no": words, not data. */
  function exportPhrase(line, outer) {
    return markup('<span class="nm-path"' + (line.lang !== outer ? ' lang="' + esc(line.lang) + '"' : "") + ">" + esc(line.text) + "</span>");
  }

  /* No bridge (a plain browser): fetch with the token header and hand the file to the browser. A refusal carries the monitor's
   * status, which exportData words. */
  function downloadExport(fmt) {
    return fetch("/api/export?format=" + encodeURIComponent(fmt), {
      headers: { "X-Monitor-Token": TOKEN }, cache: "no-store", credentials: "omit"
    }).then(function (res) {
      if (!res.ok) {
        var refused = new Error("HTTP " + res.status);
        refused.status = res.status;
        throw refused;
      }
      var named = /filename="([A-Za-z0-9._-]+)"/.exec(res.headers.get("Content-Disposition") || "");
      var name = named ? named[1] : "claude-usage-daily." + fmt;
      return res.blob().then(function (blob) {
        var url = URL.createObjectURL(blob);
        var link = document.createElement("a");
        link.href = url;
        link.download = name;
        document.body.appendChild(link);
        link.click();
        link.remove();
        window.setTimeout(function () { URL.revokeObjectURL(url); }, 5000);
        return name;
      });
    });
  }

  function exportData(fmt) {
    if (fmt !== "csv" && fmt !== "json") {
      return;
    }
    var label = fmt.toUpperCase();
    setExportStatus(tHtmlLine("history.export.preparing", { format: label }), false);
    var bridge = pywebviewBridge();
    if (bridge && typeof bridge.save_export === "function") {
      var call;
      try {
        call = Promise.resolve(bridge.save_export(fmt, I18N.language));      // the save dialog's labels in the page's language
      } catch (e) {
        call = Promise.reject(e);
      }
      call.then(function (result) {
        if (result && result.ok) {
          setExportStatus(tHtmlLine("history.export.saved", { format: label,
            path: result.path ? tPath(String(result.path)) : exportPhrase(tLine("history.export.chosen_file"), tLang("history.export.saved")) }), false);
        } else if (result && !result.error) {
          setExportStatus(tHtmlLine("history.export.cancelled"), false);
        } else {
          // the save dialog's own error: its code in the page's words (exportReason, #102), else Python's text, as a path is
          var outer = tLang("history.export.failed");
          setExportStatus(tHtmlLine("history.export.failed", { reason: exportReason(result, outer) || (result && result.error ?
            tPath(String(result.error)) : exportPhrase(tLine("history.export.reason_unknown"), outer)) }), true);
        }
      }, function () {
        setExportStatus(tHtmlLine("history.export.no_dialog"), true);
      });
      return;
    }
    downloadExport(fmt).then(function (name) {
      setExportStatus(tHtmlLine("history.export.downloaded", { name: tPath(name) }), false);
    }, function (err) {
      // the monitor's refusal is worded by its status; a request that could not be made gives the browser's own words
      // ("Failed to fetch" in Chromium and WebView2), shown as they came, as English (#99's decision 6); else the page's
      var outer = tLang("history.export.failed");
      var reason = err && err.status ? exportPhrase(tLine("history.export.reason_http", { status: String(err.status) }), outer)
        : err && err.message ? tPath(String(err.message)) : exportPhrase(tLine("history.export.reason_download"), outer);
      setExportStatus(tHtmlLine("history.export.failed", { reason: reason }), true);
    });
  }

  // ── Theme application ───────────────────────────────────────────────────────────

  function pushChrome(theme) {
    var bridge = pywebviewBridge();
    if (!bridge || typeof bridge.set_chrome !== "function" || !theme) {
      return;
    }
    var css = theme.css_vars || {};
    var caption = hex6(css["--bg"]);
    var text = hex6(css["--text"] || css["--text-bright"]);
    var border = hex6(css["--border"]);
    if (!caption || !text || !border) {
      return;
    }
    try {
      bridge.set_chrome(caption, text, border, theme.mode !== "light");
    } catch (e) {
      /* the native caption is cosmetic */
    }
  }

  /* A theme's stylesheet decides --chart-pips and every size, so what was drawn before it loaded is drawn again. */
  function redrawAfterStyles() {
    S.sig = "";
    S.repaint = true;
    if (S.data) {
      renderPage();
    }
  }

  function loadThemeCss(id, hasCss) {
    var link = document.getElementById("theme-css");
    if (!link || link.getAttribute("data-theme") === id) {
      return;
    }
    link.setAttribute("data-theme", id);
    link.onload = redrawAfterStyles;
    link.onerror = function () {
      link.onerror = null;
      link.setAttribute("href", FALLBACK_CSS);
    };
    link.setAttribute("href", hasCss ? "/static/themes/" + encodeURIComponent(id) + ".css" : FALLBACK_CSS);
  }

  /* Whether a stylesheet link's load failed, asked once it is over: no sheet, or (as Chromium leaves a load that failed) a sheet
   * with no rules or with rules it may not read; a theme's sheet always has rules, and it is the page's own (same origin). A page
   * that cannot tell (no sheet property at all) is taken at its word. */
  function sheetFailed(link) {
    var sheet = link.sheet;
    if (sheet === null) {
      return true;
    }
    if (!sheet) {
      return false;
    }
    try {
      return !sheet.cssRules || !sheet.cssRules.length;
    } catch (e) {
      return true;
    }
  }

  /* The theme's stylesheet the page opened with, when it did not load: the server's link (#theme-css, its data-theme set, so
   * loadThemeCss leaves it alone) carries no onerror (the page allows no inline script), and a page left with no sheet is bare.
   * As loadThemeCss does for a theme chosen later, Nostromo's sheet stands in. A browser runs this script only once the
   * stylesheets above it have loaded or failed, so what the link holds here is how its load ended (#82). */
  function rescueThemeCss() {
    var link = document.getElementById("theme-css");
    if (link && link.getAttribute("href") !== FALLBACK_CSS && sheetFailed(link)) {
      link.onload = redrawAfterStyles;
      link.setAttribute("href", FALLBACK_CSS);
    }
  }

  function startThemeFx(id) {
    var fx = window.USAGE_MONITOR_THEME_FX && window.USAGE_MONITOR_THEME_FX[id];
    if (fx && typeof fx.start === "function" && document.documentElement.getAttribute("data-theme") === id) {
      fx.start();
    }
  }

  function loadThemeScript(id, hasJs) {
    if (!hasJs) {
      return;
    }
    if (S.loadedScripts[id]) {
      startThemeFx(id);
      return;
    }
    S.loadedScripts[id] = "loading";
    var script = document.createElement("script");
    script.src = "/static/themes/" + encodeURIComponent(id) + ".js";
    script.onload = function () {
      S.loadedScripts[id] = "ready";
      startThemeFx(id);
      if (S.enterPending && S.data) {
        renderPage();                                  // an entrance that was waiting for this script
      }
    };
    script.onerror = function () {
      S.loadedScripts[id] = "none";
    };
    document.head.appendChild(script);
  }

  function applyTheme(theme) {
    if (!theme || !theme.css_vars) {
      return;
    }
    var key = [theme.id, theme.variant, theme.mode, JSON.stringify(theme.css_vars)].join("|");
    if (key === S.themeKey) {
      return;
    }
    S.themeKey = key;
    if (S.lastTheme && S.lastTheme.id !== theme.id) {
      // another theme takes the page over: the old one's motion ends, every card is laid again and an entrance is due
      var host = document.getElementById("main");
      if (host) {
        cancelFx(host);
      }
      wantEnter();
      S.repaint = true;
    }
    S.lastTheme = theme;
    var root = document.documentElement;
    S.appliedVars.forEach(function (name) { root.style.removeProperty(name); });
    S.appliedVars = Object.keys(theme.css_vars);
    S.appliedVars.forEach(function (name) { root.style.setProperty(name, String(theme.css_vars[name])); });
    root.setAttribute("data-theme", theme.id);
    root.setAttribute("data-variant", theme.variant);
    root.style.colorScheme = theme.mode === "light" ? "light" : "dark";
    var assets = theme.assets || { css: true, js: false };
    loadThemeCss(theme.id, !!assets.css);
    loadThemeScript(theme.id, !!assets.js);
    pushChrome(theme);
    S.sig = "";
  }

  // ── Rendering ───────────────────────────────────────────────────────────────────

  function currentPage() {
    var key = (window.location.hash || "").replace(/^#/, "");
    key = PAGE_ALIASES[key] || key;
    return PAGE_KEYS.indexOf(key) >= 0 ? key : "overview";
  }

  function renderChrome() {
    var s = st();
    var stale = !!(s && s.status !== "live");
    var info = s ? entryOf(STATUS, s.status, "loading") : STATUS.loading;
    var linkDown = S.linkOk === false;
    var up = document.getElementById("uplink");
    var dot = document.getElementById("uplink-dot");
    var code = linkDown ? "lost" : s ? s.status : "loading";
    writeLine(document.getElementById("uplink-text"), headerLinkLine(code));
    if (up) {
      up.className = "nm-uplink" + (linkDown || !info.ok ? " is-down" : "");
      up.setAttribute("data-status", linkStatus(code));
    }
    if (dot) {
      dot.className = "nm-alive" + (linkDown || !info.ok ? " is-off" : "");
    }
    var screen = document.getElementById("screen");
    if (screen) {
      screen.classList.toggle("is-stale", linkDown || stale && s.status !== "paused");
    }
    renderGuardMark();
    renderOverseerHead(linkDown ? "lost" : code);
    renderAge();
    renderHealth();
    var refresh = document.getElementById("refresh");
    if (refresh) {
      refresh.disabled = linkDown;
    }
  }

  function ageMs() {
    var u = usage();
    var when = parseTime(u && u.fetched_at) || parseTime(st() && st().updated_at);
    return when === null ? null : Date.now() - when;
  }

  function renderAge() {
    var age = fmtAge(ageMs());
    writeLine(document.getElementById("data-age"), ageLine(age));
    var updated = document.querySelector("#health [data-updated]");
    if (updated) {
      writeLine(updated, age === null ? bareLine("--") : tLine("nav.health.ago", { age: ageWords(age, AGE_UNIT_IN_SENTENCE) }));
    }
  }

  /* The header before the monitor has answered: the shell's own words, in the look's (Gates' own from here: init runs this
   * before any state; the served shell holds the shell's words, header.link.loading and header.age_none, until then). Only
   * the words, and the state they say (#uplink's data-status): the link's mark stays as the shell has it until a state or a
   * failed poll says how the link is. The colour switch's word is the look's own (#82: COLOUR_SWITCHES by <html>'s
   * data-theme, which the server writes into the first paint), as renderVariants writes it once a state is in, not the
   * shell's PHOSPHOR, Nostromo's word, in every look. */
  function renderFirstChrome() {
    renderOverseerHead("loading");
    writeLine(document.getElementById("phos-label"), colourSwitch(document.documentElement.getAttribute("data-theme")).label());
    writeLine(document.getElementById("uplink-text"), headerLinkLine("loading"));
    var up = document.getElementById("uplink");
    if (up) {
      up.setAttribute("data-status", linkStatus("loading"));
    }
    renderAge();
  }

  /* The usage guard in Starbase's header (#66; DESIGN_NOTES 2.8): "armed" or "holding" from the state's guard block, which
   * /api/state carries (the page asks nothing more for it), or "" while it is off, missing or there is no usage reading (the
   * widgets show no guard then either: render/model.py's _guard_mark). */
  function guardHeadState() {
    var s = st();
    var guard = s && s.guard && typeof s.guard === "object" ? s.guard : null;
    var state = guard && (guard.state === "armed" || guard.state === "holding") ? guard.state : "";
    return state && s.usage ? state : "";
  }

  /* The time left until the guard resumes as the widgets write it (render/model.py's format_countdown): "2D 3H", "2H 14M",
   * "9M", "<1M" in English and the pseudo-locale; elsewhere CLDR's narrow units in the language's capitals ("2J 3H"). */
  function countdownWords(ms) {
    var minutes = Math.max(0, Math.floor(ms / 60000));
    var days = Math.floor(minutes / 1440), hours = Math.floor((minutes % 1440) / 60), mins = minutes % 60;
    var parts = minutes < 1 ? [] : days ? [[days, "d"], [hours, "h"]] : hours ? [[hours, "h"], [mins, "m"]] : [[mins, "m"]];
    parts = parts.filter(function (part, i) { return i === 0 || part[0] > 0; });      // no zero tail: "2H", "1D"
    if (FMT.english) {
      return parts.length ? parts.map(function (part) { return part[0] + FMT.upper(part[1], "en"); }).join(" ") : "<1M";
    }
    return FMT.upper(parts.length ? FMT.duration(parts) : "<" + FMT.duration([[1, "m"]]));
  }

  /* The guard's words in Starbase's header: GUARD while armed, HOLD and the time left while it holds (HOLD alone when the
   * guard knows no resume time), in the variant's words. */
  function guardHeadLine(state) {
    if (state !== "holding") {
      return starbaseWord("guard.mark");
    }
    var resume = parseTime(st().guard.resume_at);
    return resume === null ? starbaseWord("guard.hold") : starbaseWord("guard.hold_for", countdownWords(resume - Date.now()));
  }

  /* Starbase's guard hooks (#66): #screen's data-guard ("armed" or "holding", none while the guard is off) and #guard-mark,
   * a span after the data age that holds the guard's words as its own text (so they are translated and read aloud), there
   * only while the guard is armed or holding. In every other look there is neither. Each render and each tick (the time left
   * moves); an unchanged line is not written again. */
  function renderGuardMark() {
    var state = starbaseLook() ? guardHeadState() : "";
    var screen = document.getElementById("screen");
    if (screen && state) {
      screen.setAttribute("data-guard", state);
    } else if (screen && screen.getAttribute("data-guard") !== null) {
      screen.removeAttribute("data-guard");
    }
    var mark = document.getElementById("guard-mark");
    if (!state) {
      if (mark && mark.parentNode) {
        mark.parentNode.removeChild(mark);
      }
      return;
    }
    var age = document.getElementById("data-age");
    if (!mark && age && age.parentNode) {
      mark = document.createElement("span");
      mark.id = "guard-mark";
      age.parentNode.insertBefore(mark, age.nextSibling);
    }
    if (!mark) {
      return;
    }
    var line = guardHeadLine(state);
    mark.setAttribute("data-guard", state);
    if (mark.textContent !== line.text || (mark.getAttribute("lang") || "") !== (line.lang !== I18N.language ? line.lang : "")) {
      writeLine(mark, line);
    }
  }

  /* Overseer's header (#80; DESIGN_NOTES 12 and frame/dashboard/frame.css, "Markup the header needs"): while the look is
   * Overseer the header carries the brand's big word (b.nm-brand-k, USAGE) before the product's name, the three needle gauges
   * on their small screens between the brand and the link (div.nm-gap > span > b.nm-gauge + i, the window's caption printed
   * under it), and LINK and DATA AGE printed on the metal (span.nm-lbl before #uplink and #data-age, whose screen then holds
   * the age alone: ageLine). #screen carries data-plate, the worst severity plate of every limit (not only the three the gauges
   * show) while the readings are live or paused ("warning", "critical"; "none" when every limit is normal), so the LINK lamp
   * lights in that plate's colour and the thumb stands beside LIVE only when every limit is normal (DESIGN_NOTES 3.7, kit.py
   * plate_of); none while they are old. #uplink carries data-held while the usage guard holds on a limit, read as the limit
   * cards read it (heldOf, so never while the readings are old), and the sheet lays a live or paused lamp at half its opacity
   * then, as the widget's, the hover card's and the strip's lamps are on a hold (DESIGN_NOTES 3.8, #130). Before the first
   * reading the row holds three empty gauges, so it does not move when the reading comes.
   * A needle turns to a new reading (#127): it is drawn upright and the sheet turns it by its gauge's --ov-a (overseerTurn).
   * The row is written again only when its shape changes, the markup less --ov-a and .fx-rise (a needle that comes or goes, a
   * caption, its fainter letter, a gauge more or less), and a rewritten row stands every needle at its reading. A new reading
   * alone is written in place, on the same elements, so overseer.motion.css turns the needle from where it stood to the new
   * reading over 240 ms (ease-out; none under reduced motion). A gauge marks no severity: its needle stands in the arc's zone,
   * and the plates and the lamp say critical (#131, Chris 2026-12-24: its severity mark went with the faint trefoil the sheet
   * drew by it).
   * In every other look none of this is there: the look's leaving takes it all away. */
  var OV_GAUGE_SCALE = null;
  function overseerScale() {
    if (OV_GAUGE_SCALE) {
      return OV_GAUGE_SCALE;
    }
    // the scale of DESIGN_NOTES 7, the same in every gauge: in a 64 x 50 box, centre (32, 28), radius 23; 0 at -135 degrees
    var at = function (r, deg) {
      var a = deg * Math.PI / 180;
      return (32 + r * Math.sin(a)).toFixed(1) + "," + (28 - r * Math.cos(a)).toFixed(1);
    };
    var arc = function (cls, p0, p1) {
      var a0 = overseerAngle(p0), a1 = overseerAngle(p1);
      return '<path class="' + cls + '" d="M' + at(23, a0) + " A23,23 0 " + (a1 - a0 > 180 ? 1 : 0) + " 1 " + at(23, a1) + '"/>';
    };
    var tick = function (cls, p, r0, r1) {
      var a = overseerAngle(p), from = at(r0, a).split(","), to = at(r1, a).split(",");
      return '<line class="' + cls + '" x1="' + from[0] + '" y1="' + from[1] + '" x2="' + to[0] + '" y2="' + to[1] + '"/>';
    };
    OV_GAUGE_SCALE = arc("ov-g-track", 0, 100) + arc("ov-g-warn", 70, 90) + arc("ov-g-alert", 90, 100) +
      [0, 25, 50, 75, 100].map(function (p) { return tick("ov-g-tick", p, 16, 19); }).join("") +
      [70, 90].map(function (p) { return tick("ov-g-zone", p, 14, 21); }).join("");
    return OV_GAUGE_SCALE;
  }

  function overseerAngle(percent) {
    return -135 + 270 * Math.max(0, Math.min(100, percent)) / 100;
  }

  /* A needle's turn for a reading, as its gauge's --ov-a: the angle to a tenth of a degree, so a change too small to see writes
   * nothing (#127). Just under 50 % rounds to -0.0, which is written 0.0, the upright needle's own turn. */
  function overseerTurn(percent) {
    var a = overseerAngle(percent).toFixed(1);
    return (a === "-0.0" ? "0.0" : a) + "deg";
  }

  /* A gauge's drawing: the scale, the needle (none before there is a reading) and the hub. The needle is drawn upright, from the
   * centre to r-4; its gauge's --ov-a turns it to the reading (#127). */
  function overseerGauge(percent) {
    var needle = percent !== null ? '<line class="ov-g-needle" x1="32" y1="28" x2="32" y2="9"/>' : "";
    return '<svg viewBox="0 0 64 50" aria-hidden="true" focusable="false">' + overseerScale() + needle + '<circle class="ov-g-hub" cx="32" cy="28" r="3"/></svg>';
  }

  /* The one fainter letter of a printed word (DESIGN_NOTES 4): frame/dashboard/demo.css measured where it lies in these English
   * words, so a word is marked (data-ov-fade, which the sheet reads) only while it is one of them. Any other word, in any
   * language, has no numbers and so no fainter letter. */
  var OV_FADE_WORDS = { usage: "USAGE", "fable-7d": "FABLE 7D", "data-age": "DATA AGE", "data-health": "DATA HEALTH", sources: "SOURCES" };
  function overseerFadeOf(text, id) {
    return FMT.upper(String(text || "").trim(), "en") === OV_FADE_WORDS[id] ? id : "";     // the words are English's, cased as English is
  }

  function overseerFade(el, id) {
    var fade = el ? overseerFadeOf(el.textContent, id) : "";
    if (el && fade && el.getAttribute("data-ov-fade") !== fade) {
      el.setAttribute("data-ov-fade", fade);
    } else if (el && !fade && el.getAttribute("data-ov-fade") !== null) {
      el.removeAttribute("data-ov-fade");
    }
  }

  /* The same mark written into markup (the health box's), in Overseer only: " data-ov-fade=..." or "". */
  function overseerFadeAttr(line, id) {
    var fade = overseerLook() ? overseerFadeOf(line.text, id) : "";
    return fade ? ' data-ov-fade="' + fade + '"' : "";
  }

  /* Write a line into an element only when it says something else, so a tick rewrites nothing. */
  function sayOnce(el, line) {
    if (el && (el.textContent !== line.text || (el.getAttribute("lang") || "") !== (line.lang && line.lang !== I18N.language ? line.lang : ""))) {
      writeLine(el, line);
    }
  }

  function renderOverseerHead(code) {
    var bar = document.querySelector(".nm-bar");
    var screen = document.getElementById("screen");
    var brand = bar ? bar.querySelector(".nm-brand") : null;
    var up = document.getElementById("uplink");
    var age = document.getElementById("data-age");
    var made = bar ? bar.querySelectorAll(".nm-brand-k, .nm-gap, .nm-lbl") : [];
    if (!overseerLook() || !brand || !up || !age) {
      Array.prototype.forEach.call(made, function (el) { el.parentNode.removeChild(el); });
      if (screen && screen.getAttribute("data-plate") !== null) {
        screen.removeAttribute("data-plate");
      }
      if (up && up.getAttribute("data-held") !== null) {
        up.removeAttribute("data-held");
      }
      return;
    }
    if (!made.length) {
      brand.insertAdjacentHTML("afterbegin", '<b class="nm-brand-k"></b>');
      brand.insertAdjacentHTML("afterend", '<div class="nm-gap" aria-hidden="true"></div>');
      up.insertAdjacentHTML("beforebegin", '<span class="nm-lbl" data-lbl="link"></span>');
      age.insertAdjacentHTML("beforebegin", '<span class="nm-lbl" data-lbl="age"></span>');
    }
    sayOnce(bar.querySelector(".nm-brand-k"), overseerWord("brand"));
    sayOnce(bar.querySelector('.nm-lbl[data-lbl="link"]'), overseerWord("link"));
    sayOnce(bar.querySelector('.nm-lbl[data-lbl="age"]'), overseerWord("age"));
    overseerFade(bar.querySelector(".nm-brand-k"), "usage");
    overseerFade(bar.querySelector('.nm-lbl[data-lbl="age"]'), "data-age");
    var status = linkStatus(code);
    var old = status !== "live" && status !== "paused";
    var slots = [{ limit: limitOf("session"), word: overseerWord("gauge.session") }, { limit: limitOf("weekly_all"), word: overseerWord("gauge.weekly") }];
    var scoped = scopedLimits()[0];
    if (scoped) {
      var scope = scoped.scope_model || scoped.scope_surface || "";
      slots.push({ limit: scoped, word: scope && !scoped.placeholder ? overseerWord("gauge.scoped", FMT.upper(scope)) : overseerWord("gauge.scoped_unnamed") });
    } else if (!usage()) {
      slots.push({ limit: null, word: overseerWord("gauge.scoped_unnamed") });    // before the first reading: the row keeps its three places
    }
    // a limit the usage guard holds on reads critical, as its card's cap plate and the widget's held row do (#128; DESIGN_NOTES
    // 3.7: the plate, the lamp and the thumb agree with the plates; heldOf is null while the readings are old)
    var reading = function (limit) {
      return limit && !limit.placeholder && num(limit.percent) !== null ? (heldOf(limit) ? "critical" : severityOf(limit)) : "normal";
    };
    // each gauge: what changes in place (its needle's turn) and the rest of its markup, which is the row's shape
    var parts = slots.map(function (slot, i) {
      var percent = slot.limit && !slot.limit.placeholder ? num(slot.limit.percent) : null;
      var fade = i === 2 && overseerFadeOf(slot.word.text, "fable-7d") ? ' data-ov-fade="fable-7d"' : "";
      return { turn: percent !== null ? overseerTurn(percent) : "",
        rest: ">" + overseerGauge(percent) + "</b><i" + lineAttrs(slot.word) + fade + ">" + esc(slot.word.text) + "</i></span>" };
    });
    var shape = parts.map(function (p) { return '<span><b class="nm-gauge"' + p.rest; }).join("");
    var gap = bar.querySelector(".nm-gap");
    var gauges = gap.querySelectorAll(".nm-gauge");
    S.ovTurns = parts.map(function (p) { return p.turn; });
    if (gap.getAttribute("data-sig") !== shape || gauges.length !== parts.length) {
      gap.setAttribute("data-sig", shape);
      gap.innerHTML = parts.map(function (p) {
        return '<span><b class="nm-gauge"' + (p.turn ? ' style="--ov-a:' + p.turn + '"' : "") + p.rest;
      }).join("");
    } else {
      parts.forEach(function (p, i) {                  // the same gauges: a new reading turns the same needle
        overseerTurnTo(gauges[i], p.turn);
      });
    }
    // the plate, the lamp and the thumb take the worst reading of every limit, as the Limits page and the widget's plate do, not
    // only the three the gauges show (DESIGN_NOTES 3.7: no lamp disagrees with another lamp or with the plates)
    var worst = limits().map(reading).reduce(function (a, b) {
      return a === "critical" || b === "critical" ? "critical" : a === "warning" || b === "warning" ? "warning" : "normal";
    }, "normal");
    var plate = old || !usage() ? "" : worst === "normal" ? "none" : worst;
    if (plate && screen) {
      screen.setAttribute("data-plate", plate);
    } else if (screen && screen.getAttribute("data-plate") !== null) {
      screen.removeAttribute("data-plate");
    }
    // the guard's hold lays the lamp at half its opacity, as it does every other lamp (DESIGN_NOTES 3.8, #130): read as the limit
    // cards read it, a limit of the reading the guard holds on (heldOf: never while the readings are old, so the stale shapes
    // keep their full look); the lamp's shape and colour are the sheet's, from data-status and the plate above
    var held = limits().some(function (limit) { return heldOf(limit) !== null; });
    if (held && up.getAttribute("data-held") === null) {
      up.setAttribute("data-held", "");
    } else if (!held && up.getAttribute("data-held") !== null) {
      up.removeAttribute("data-held");
    }
  }

  /* A needle turned in place to its reading (#127): written only when the turn is another, and never while the needle rises (the
   * rise's end turns it, so a reading that came during the rise sweeps after it). */
  function overseerTurnTo(el, turn) {
    if (turn && !el.classList.contains("fx-rise") && el.style.getPropertyValue("--ov-a").trim() !== turn) {
      el.style.setProperty("--ov-a", turn);
    }
  }

  /* Overseer's power-on rise (#127; Chris, 2026-12-22): the header's needles rise from 0 to their readings with the entrance that
   * opens the dashboard, over its 300 ms, so the needles, the bars and the cards land together. That entrance is the first the page
   * decides (an open, a reload, a new language's reload) or one parked under an opening (a theme switch into Overseer that plays
   * the hack): playEnterIfDue says which. A parked entrance plays at the hand-over, when motion.js releases it and, in the same
   * task, dispatches mon:boot-done; its rise waits for that (watchOverseerRise). Never for a page switch or a redraw, never under
   * reduced motion (asked again at the hand-over: the opening may have been ended by it, or by a theme switch). Each gauge with a
   * needle wears .fx-rise for OV_RISE_MS, as long as the entrance's fx-run stays (Overseer's 400 ms and 40): the rise starts with
   * the first frame that draws the entrance, 20 to 50 ms after the mark in a headless Chromium, so the rise's own 300 ms and 40
   * could end it early. A timer takes it off, never animationend (a hidden gauge plays nothing and ends nothing); a gauge drawn
   * later (a first reading, a new caption) has no mark and stands at its reading. The motion sheet's ovx-rise starts the needle at
   * 0 and ends on its own turn, so no rule ever holds a needle at 0. */
  var OV_RISE_MS = 440;

  function overseerGauges() {
    var bar = document.querySelector(".nm-bar");
    var gap = bar ? bar.querySelector(".nm-gap") : null;
    return gap ? gap.querySelectorAll(".nm-gauge") : [];
  }

  function overseerRise(atHandover) {
    S.ovRise.due = false;
    if (!overseerLook() || reduceMotion()) {
      return;
    }
    if (atHandover) {
      S.ovRise.due = true;                             // the entrance is parked under the opening: the needles rise as it plays
      return;
    }
    var rising = 0;
    Array.prototype.forEach.call(overseerGauges(), function (el) {
      if (el.querySelector(".ov-g-needle")) {
        el.classList.add("fx-rise");
        rising += 1;
      }
    });
    if (rising) {
      if (S.ovRise.timer) {
        window.clearTimeout(S.ovRise.timer);
      }
      S.ovRise.timer = window.setTimeout(overseerRiseEnd, OV_RISE_MS);
    }
  }

  function overseerRiseEnd() {
    S.ovRise.timer = 0;
    Array.prototype.forEach.call(overseerGauges(), function (el, i) {
      if (el.classList.contains("fx-rise")) {
        el.classList.remove("fx-rise");
        overseerTurnTo(el, S.ovTurns[i]);              // a reading that came while it rose
      }
    });
  }

  /* Once (init): the opening's hand-over, where a parked entrance has just started, starts the rise that waited for it. */
  function watchOverseerRise() {
    document.addEventListener("mon:boot-done", function () {
      if (S.ovRise.due) {
        overseerRise(false);
      }
    });
  }

  /* Once (init): a needle that ends a move has its gauge drawn again, whole (#148). While a needle moves, the page draws again
   * only the part of its screen the needle passes, and at 100 % display scaling what it drew then kept a faint seam and brighter
   * tick edges once the needle stopped (after the rise 30 px of two screens, after a new reading's turn 107 px of three, by up
   * to 36 levels), until something else drew the gauge. So the end of each move toggles fx-redraw on the needle's gauge, and
   * so does a cancel (the rise's mark taken off by its timer first, a turn that a newer reading replaces): overseer.css gives
   * the mark a shadow of no size and no colour, which nobody sees and which has the gauge's whole box drawn again, as it is at
   * rest. A hidden gauge moves nothing and ends nothing, and needs nothing drawn. */
  function watchOverseerNeedles() {
    var redraw = function (event) {
      var needle = event.target;
      var gauge = needle && needle.classList && needle.classList.contains("ov-g-needle") ? needle.closest(".nm-gauge") : null;
      if (gauge) {
        gauge.classList.toggle("fx-redraw");
      }
    };
    ["transitionend", "transitioncancel", "animationend", "animationcancel"].forEach(function (type) {
      document.addEventListener(type, redraw);
    });
  }

  /* Rebuilt only when its content changes, so the alive dot keeps its blink across the 1 s ticks. */
  function renderHealth() {
    var box = document.getElementById("health");
    if (!box) {
      return;
    }
    var s = st();
    var ingest = s && s.ingest;
    var sources = ingest
      ? (ingest.running
        ? tLine("nav.health.ingest", { percent: FMT.percent(String(Math.floor(100 * (ingest.files_done || 0) / Math.max(1, ingest.files_total || 1)))) })
        : tLine("nav.health.files", { count: fmtInt(ingest.files_total) }))
      : bareLine("--");
    var unpriced = s && s.unpriced_models ? s.unpriced_models.length : 0;
    // a lost link: the look's words for it (in Overseer the widget's, the header's word; #80)
    var link = S.linkOk === false ? (overseerLook() ? healthLinkLine("lost") : linkLine("lost")) : (s ? healthLinkLine(s.status) : bareLine("--"));
    var live = S.linkOk !== false && !!(s && s.status === "live");
    var signature = [link.text, link.lang, sources.text, sources.lang, unpriced, live, gatesLook()].join("|") +    // the look picks words too
      (overseerLook() ? "|overseer" : "");             // (#80: and Overseer's; the other looks' markup is as it was)
    if (box.getAttribute("data-sig") !== signature) {
      box.setAttribute("data-sig", signature);
      box.innerHTML = '<div class="nm-kick"' + overseerFadeAttr(tLine("nav.health.title"), "data-health") + ">" + tHtml("nav.health.title") + "</div>" +
        '<div class="nm-kv"><span>' + tHtml("nav.health.link") + '</span><b class="' + (live ? "ok" : "is-down") + '"' + lineLangAttr(link.lang) + '><i class="nm-alive' +
        (live ? "" : " is-off") + '"></i>' + esc(link.text) + "</b></div>" +
        '<div class="nm-kv"><span>' + tHtml("nav.health.updated") + '</span><b data-updated="1">--</b></div>' +
        '<div class="nm-kv"><span' + overseerFadeAttr(tLine("nav.health.sources"), "sources") + ">" + tHtml("nav.health.sources") + "</span><b" + lineLangAttr(sources.lang) + ">" + esc(sources.text) + "</b></div>" +
        '<div class="nm-kv"><span>' + tHtml("nav.health.unpriced") + "</span><b>" + esc(String(unpriced)) + "</b></div>";
    }
    renderAge();
  }

  function renderVariants() {
    var box = document.getElementById("variants");
    var label = document.getElementById("phos-label");
    if (!box) {
      return;
    }
    var theme = currentTheme();
    var meta = theme ? findTheme(theme.id) : null;
    // the theme's word for the switch, its buttons' words and their tooltips: its entry in COLOUR_SWITCHES (#82)
    var sw = colourSwitch(theme ? theme.id : "");
    if (label) {
      writeLine(label, sw.label());
    }
    if (!meta) {
      box.innerHTML = "";
      return;
    }
    var seen = {};
    var accents = [];
    (meta.variants || []).forEach(function (v) {
      var a = v.accent || accentOf(v.id);
      if (!seen[a]) {
        seen[a] = true;
        accents.push(a);
      }
    });
    var active = theme ? accentOf(theme.variant) : "";
    var html = accents.slice(0, 8).map(function (a) {
      // the button is marked lang="en" while its tooltip, or Gates' letters on it, are English on another language's page;
      // Nostromo's and Overseer's names are their own (accentLabel), English names cased by English's rule. The chosen
      // colour says so to a screen reader (aria-pressed); Overseer's key stays pushed in by it (.on), its knob turned to it
      var tip = sw.tip ? accentTipLine(a) : null;
      var short = sw.names ? null : accentShortLine(a);
      var other = [tip, short].filter(function (line) { return line && line.lang && line.lang !== I18N.language; })[0];
      // a variant's name (nostromo's) or its cut (night_city's, a colour gates' words do not name) is a name outside English (#102)
      var named = I18N.language !== "en" && (sw.names || !Object.prototype.hasOwnProperty.call(ACCENT_SHORT, a));
      return '<button type="button" data-accent="' + esc(a) + '" class="' + (a === active ? "on" : "") + '" aria-pressed="' + (a === active ? "true" : "false") +
        '"' + (tip ? ' title="' + esc(tip.text) + '"' : "") + (other ? lineLangAttr(other.lang) : "") + (named ? ' translate="no"' : "") + ">" +
        esc(sw.names ? accentLabel(meta, a) : short.text) + "</button>";
    }).join("");
    if (box.getAttribute("data-sig") !== html) {
      box.setAttribute("data-sig", html);
      replaceHtml(box, html, "data-accent");          // a key pressed from the keyboard keeps the focus, now pressed (#82)
    }
  }

  function markNav(key) {
    document.querySelectorAll("#menu a").forEach(function (a) {
      var on = a.getAttribute("data-page") === key;
      a.classList.toggle("on", on);
      if (on) {
        a.setAttribute("aria-current", "page");
      } else {
        a.removeAttribute("aria-current");
      }
    });
  }

  /* Sets the markup of a container and puts keyboard focus back on the control that had it (matched by data-fid, or by the
   * attribute named: key). A choice that rewrites its own buttons (a colour, a theme card, a mode: their .on and aria-pressed
   * change) keys them by what they choose, data-accent, data-theme-id or data-mode, so the button pressed from the keyboard
   * keeps the focus and is heard pressed, and the next Tab goes on from it (#82). In a row of tabs (#126) the focus follows
   * the choice: to the chosen tab when the repaint chose another one, or when the focused tab went with it. */
  function replaceHtml(el, html, key) {
    var attr = key || "data-fid";
    var active = document.activeElement;
    var fid = active && el.contains(active) && active.getAttribute ? active.getAttribute(attr) : null;
    var tab = fid && active.getAttribute("role") === "tab";
    var was = tab ? chosenTabOf(el, attr) : null;            // the row's chosen tab before the repaint
    var top = el.scrollTop;
    el.innerHTML = html;
    el.scrollTop = top;
    if (fid) {
      // A repaint that chose another tab while a tab of the row has the focus (no key did: the Overview's scoped tab, its limit
      // reported again, takes back the choice that was kept for it) takes the focus to the chosen tab, so the focus and the
      // choice agree and the next arrow key goes on from it (#126's recheck). A key or a click focused its tab first.
      var now = tab ? el.querySelector('[role="tab"][aria-selected="true"]') : null;
      if (now && now.getAttribute(attr) !== was) {
        now.focus({ preventScroll: true });
        return;
      }
      var again = el.querySelectorAll("[" + attr + "]");
      for (var i = 0; i < again.length; i++) {
        if (again[i].getAttribute(attr) === fid) {
          again[i].focus({ preventScroll: true });
          return;
        }
      }
      // A tab that went with the repaint (the Overview's sub-tab of a limit no longer reported, #126's review): its row's
      // chosen tab takes the focus, so a keyboard or screen-reader user keeps their place in the row.
      if (now) {
        now.focus({ preventScroll: true });
      }
    }
  }

  /* The attribute attr of the chosen tab (role=tab, aria-selected) inside el, or null with none (replaceHtml). */
  function chosenTabOf(el, attr) {
    var on = el.querySelector('[role="tab"][aria-selected="true"]');
    return on ? on.getAttribute(attr) : null;
  }

  var PAGE_MODELS = { overview: overviewPage, limits: limitsPage, cost: costPage, efficiency: efficiencyPage, history: historyPage };

  /* The parts of a page, built from what has arrived and from placeholders for what has not (S.building lets the state
   * accessors stand in for a monitor that has not answered). The charts the parts ask for are kept in S.charts. */
  function buildModel(key) {
    S.nextCharts = {};
    S.building = true;
    try {
      return (PAGE_MODELS[key] || overviewPage)();
    } finally {
      S.building = false;
      S.charts = S.nextCharts;
    }
  }

  /* Draws the page the address names. It opens at once as a full set of cards: a card whose numbers have not arrived is a
   * placeholder (see "Placeholders"), and each card fills in place when its report lands. Opening a page (or the first
   * render, or a new theme) makes an entrance due (playEnterIfDue); a card that fills in later calls the theme's arrive. */
  function renderPage() {
    var key = currentPage();
    var main = document.getElementById("main");
    if (!main) {
      return;
    }
    markNav(key);
    var opened = key !== S.page;
    if (opened) {
      cancelFx(main);
      stopUpdateAsks();                                  // the quick asks stop; the new page asks at once if it shows the run
      stopStatusClear();                                 // Settings' status line goes with its page
      S.page = key;
      S.formKey = null;
      S.sig = "";
      main.innerHTML = "";
      main.scrollTop = 0;
      if (S.tipApi) {
        S.tipApi.hide();
      }
      wantEnter();
      var alias = "#" + key;
      if (window.location.hash && window.location.hash !== alias && PAGE_ALIASES[window.location.hash.slice(1)] === key && window.history && window.history.replaceState) {
        window.history.replaceState(null, "", alias);          // an old link (#nerds) is the page's own address from here on
      }
    }
    ensureStats();
    if (key === "settings" || key === "about") {
      if (key === "settings") {
        settingsPage(main);
      } else {
        aboutPage(main);
      }
      afterRender(key, main);
      playEnterIfDue(main, key);
      return;
    }
    S.formKey = null;
    if (CHARTS) {
      CHARTS.refresh();
    }
    var model = buildModel(key);
    var report = paint(main, model, S.repaint);
    S.repaint = false;
    syncBannerRun(main);                                       // the run in the update banner, before the browser paints
    if (report.updated.length || report.added.length || opened) {
      main.classList.add("fx-quiet");                            // a card that was just replaced under a resting pointer must not play its hover
    }
    hydrateCharts(main);
    syncUpdating(main);
    afterRender(key, main);
    announce(main, key, opened, report);
    playEnterIfDue(main, key);
  }

  function render() {
    renderChrome();
    renderVariants();
    renderPage();
  }

  function addSample(value) {
    var n = num(value);
    if (n === null) {
      return;
    }
    S.samples.push(n);
    if (S.samples.length > 24) {
      S.samples.shift();
    }
  }

  function ensureThemes() {
    if (S.themesRequested) {
      return;
    }
    S.themesRequested = true;
    api("GET", "/api/themes").then(function (res) {
      if (res.ok && res.data && res.data.themes) {
        S.themes = res.data.themes;
        render();
      } else {
        S.themesRequested = false;
      }
    }, function () {
      S.themesRequested = false;
    });
  }

  /* Whether the monitor would now serve the page in another locale than this one's (#87): the Language setting changed, or
   * Windows' regional format or clock did. Only what the page shows counts. */
  function localeChanged(locale) {
    return !!locale && typeof locale.language === "string" &&
      (locale.language !== LOCALE.language || locale.format !== LOCALE.format || locale.clock !== LOCALE.clock);
  }

  /* The mark a reload into locale leaves in the window's name. */
  function localeMark(locale) {
    return LOCALE_RELOAD_MARK + [locale.language, locale.format, locale.clock].join("|");
  }

  /* Reload into the monitor's new locale. Never when this page did not know its own. The window's name carries a mark over
   * the reload (it belongs to this window and ends with it; app.js keeps nothing in browser storage, #54), and a page that
   * arrives in the marked locale clears it. So only a reload that failed to bring the page into its locale holds back the
   * next one for that locale, and a server that kept serving another locale could not loop the page. */
  function reloadForLocale(locale) {
    if (!LOCALE_KNOWN) {
      return false;
    }
    if (S.reloading) {
      return true;
    }
    var mark = localeMark(locale);
    if (window.name === mark) {
      return false;
    }
    window.name = mark;
    S.reloading = true;
    window.location.reload();
    return true;
  }

  /* What a new state does first: reload into the monitor's new locale, if it has one. A language trial (#115) that is closing
   * this window (reopening, reverting) holds the page as it is; one with no window to reopen (a browser, the dev server) reloads
   * it in place and forgets the opening, so it plays as on a first open. */
  function localeReload() {
    var locale = S.data && S.data.locale;
    if (!localeChanged(locale)) {
      return false;
    }
    var phase = S.data.language_trial ? S.data.language_trial.phase : null;
    if (phase === "reopening" || phase === "reverting") {
      return true;                                     // the monitor is closing this window
    }
    var fx = window.USAGE_MONITOR_FX;
    if (phase === "showing" && fx && fx.boot && typeof fx.boot.forget === "function") {
      fx.boot.forget();
    }
    return reloadForLocale(locale);
  }

  function onState() {
    if (localeReload()) {
      return;                                            // the page comes back in the monitor's new locale
    }
    var s = st();
    if (s && s.updated_at && s.updated_at !== S.lastUpdatedAt) {
      S.lastUpdatedAt = s.updated_at;
      if (s.burn) {
        addSample(s.burn.tokens_per_min);
      }
    }
    S.settings = S.data.settings || {};
    var wasReduced = document.documentElement.getAttribute("data-reduce-motion") === "1";
    document.documentElement.setAttribute("data-reduce-motion", S.settings.reduce_motion ? "1" : "0");
    if (S.settings.reduce_motion && !wasReduced) {
      cancelFx(document.getElementById("main"));       // the setting just came on: whatever moves ends in its final state
    }
    applyTheme(S.data.theme);
    ensureThemes();
    syncCheck();                                       // a check of the sign-in ends with the state of the cycle it asked for
    render();
    syncTrial();                                       // the language prompt, once no opening is up
  }

  // ── Polling ─────────────────────────────────────────────────────────────────────

  var pollTimer = null;
  var pollAgain = false;

  function schedule() {
    window.clearTimeout(pollTimer);
    pollTimer = window.setTimeout(poll, POLL_MS);
  }

  /* force: fetch now and ignore the cached ETag. Used after a change, so the new state shows at once.
   * A failed poll draws the header alone, as a lost link (and while it lasts heldOf raises no card at the minute's redraw). The
   * first answer after it draws the header and the page again: a 200 through onState, and a 304 (the state has not changed)
   * here (#134). A 304 that drew nothing left the header saying the link was lost until the state next changed, over the held
   * cards the next minute's redraw raised again. Any other 304 draws nothing. */
  function poll(force) {
    window.clearTimeout(pollTimer);
    if (force === true) {
      S.etag = null;
    }
    if (S.inFlight) {
      if (force === true) {
        pollAgain = true;
      }
      return;
    }
    if (document.visibilityState === "hidden" && force !== true) {
      return;
    }
    S.inFlight = true;
    api("GET", "/api/state", null, S.etag).then(function (res) {
      if (res.status === 304) {
        var back = S.linkOk === false;                 // the first answer after a lost link
        S.linkOk = true;
        if (back) {
          renderChrome();
          renderPage();
        }
      } else if (res.ok && res.data) {
        S.linkOk = true;
        S.etag = res.etag;
        S.data = res.data;
        onState();
      } else {
        S.linkOk = false;
        renderChrome();
      }
      afterRequest();
    }, function () {
      S.linkOk = false;
      renderChrome();
      afterRequest();
    });
  }

  function afterRequest() {
    S.inFlight = false;
    if (pollAgain) {
      pollAgain = false;
      poll(true);
      return;
    }
    schedule();
  }

  function tick() {
    renderAge();
    renderGuardMark();
    renderHealth();
    guardTick();
    updateTick();
    if (syncCheck()) {
      renderPage();                                    // a check that waited too long ends, or the sign-in was found
    }
    if (S.data) {
      ensureStats();
    }
    var minute = String(Math.floor(Date.now() / 60000));
    if (minute !== S.minuteKey) {
      S.minuteKey = minute;
      if (S.data) {
        renderPage();
      }
    }
  }

  // ── Start-up ────────────────────────────────────────────────────────────────────

  function onSegment(name, value) {
    var map = { "cost-window": "costWindow", "folder-mode": "folderMode", "efficiency-window": "efficiencyWindow", "cal-metric": "calMetric", "matrix-metric": "matrixMetric" };
    if (!map[name]) {
      return;
    }
    S.ui[map[name]] = value;
    savePrefs(map[name]);
    renderPage();
  }

  function installBaseStyle() {
    if (document.getElementById("mon-app-style")) {
      return;
    }
    var style = document.createElement("style");
    style.id = "mon-app-style";
    style.textContent = BASE_CSS;
    document.head.insertBefore(style, document.head.firstChild);
  }

  function init() {
    installBaseStyle();
    rescueThemeCss();
    var main = document.getElementById("main");
    var variants = document.getElementById("variants");
    var refresh = document.getElementById("refresh");
    var tipEl = document.getElementById("tip");
    loadPrefs(SAVED_PREFS);
    window.addEventListener("hashchange", function () {
      renderPage();
      if (main) {
        main.focus({ preventScroll: true });
      }
    });
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "visible") {
        if (S.enterPending && S.data) {
          renderPage();                                // a window that was hidden when the page opened: its entrance plays now
        }
        poll();
        ensureStats();
        askUpdateStatus();                             // a running update is asked for again at once (none while hidden)
      }
    });
    window.addEventListener("pywebviewready", function () {
      pushChrome(S.lastTheme);
    });
    if (refresh) {
      refresh.addEventListener("click", refreshAll);
    }
    if (variants) {
      variants.addEventListener("click", function (event) {
        var button = event.target.closest ? event.target.closest("button[data-accent]") : null;
        if (button) {
          chooseAccent(button.getAttribute("data-accent"));
        }
      });
    }
    if (main) {
      if (CHARTS && tipEl) {
        S.tipApi = CHARTS.bind(main, tipEl);
      }
      main.addEventListener("change", function (event) {
        if (S.formKey === "settings") {
          settingsChange(event);
        }
      });
      // A card that is replaced under a resting pointer meets a pointer that is "over" it without having moved: the theme's hover
      // effects wait (main.fx-quiet) for the first movement or scroll after a render.
      var wake = function () { main.classList.remove("fx-quiet"); };
      main.addEventListener("pointermove", wake, { passive: true });
      main.addEventListener("wheel", wake, { passive: true });
      main.addEventListener("keydown", function (event) {
        if (subTabKey(event)) {
          return;                                      // the Overview's sub-tabs: the arrows, Home and End (ticket 126)
        }
        if (event.key === "Enter" && event.target && event.target.id === "alert-add" && S.formKey === "settings") {
          event.preventDefault();
          addLevel();
        }
      });
      main.addEventListener("click", function (event) {
        var from = event.target;
        var closest = function (selector) { return from && from.closest ? from.closest(selector) : null; };
        var link = closest("a[data-external]");
        if (link) {
          event.preventDefault();
          openExternal(link.href);
          return;
        }
        var tab = closest('.nm-subtabs [role="tab"][data-scope]');
        if (tab) {
          chooseScope(tab.getAttribute("data-scope"), true);           // the Overview's sub-tabs (ticket 126)
          return;
        }
        var segment = closest("button[data-seg]");
        if (segment) {
          onSegment(segment.getAttribute("data-seg"), segment.getAttribute("data-value"));
          return;
        }
        var dot = closest("button[data-cmp]");
        if (dot) {
          S.ui.cmp = parseInt(dot.getAttribute("data-cmp"), 10) || 0;
          updateCompare();
          return;
        }
        var exporter = closest('button[data-action="export"]');
        if (exporter) {
          exportData(exporter.getAttribute("data-format"));
          return;
        }
        var banner = closest(".nm-update button[data-action]");
        if (banner) {
          updateAction(banner.getAttribute("data-action"));
          return;
        }
        var help = closest(".nm-help button[data-action]");
        if (help) {
          helpAction(help.getAttribute("data-action"), help.getAttribute("data-command"));
          return;
        }
        if (S.formKey === "settings") {
          settingsClick(event);
        }
      });
      if (window.ResizeObserver) {
        var pending = 0;
        new window.ResizeObserver(function () {
          if (pending) {
            return;
          }
          pending = window.requestAnimationFrame(function () {
            pending = 0;
            hydrateCharts(main);
          });
        }).observe(main);
      }
      if (document.fonts && typeof document.fonts.addEventListener === "function") {
        document.fonts.addEventListener("loadingdone", function () { hydrateCharts(main, true); });
      }
    }
    watchTrial();
    watchOverseerRise();
    watchOverseerNeedles();
    window.setInterval(tick, 1000);
    renderFirstChrome();                               // the shell's words in the look's (the 1 s tick and a failed poll follow it)
    renderPage();                                      // the page opens at once as placeholders; the first state fills it in
    poll();
  }

  /* Test hook. tests/test_webui.py loads this file in node with window.__USAGE_MONITOR_TEST__ set and reads the helpers it
   * needs from there; the page is then not started. Nothing in the app sets it (the page allows no inline script),
   * so in the dashboard this is a no-op. */
  if (window.__USAGE_MONITOR_TEST__) {
    window.__USAGE_MONITOR_TEST__.api = {
      S: S, PACE_BAND: PACE_BAND, esc: esc, num: num, fmtPct: fmtPct, fmtRate: fmtRate, fmtUsd: fmtUsd, fmtMoney: fmtMoney,
      fmtMult: fmtMult, paceOf: paceOf, ratioCells: ratioCells, ratioNote: ratioNote, ratioScale: ratioScale,
      costNumbers: costNumbers, modelMixCard: modelMixCard, spendCardBody: spendCardBody, sessionsTable: sessionsTable,
      renderHealth: renderHealth, weeklyStory: weeklyStory, effectivePlanPrice: effectivePlanPrice,
      planFromState: planFromState, pipelineCard: pipelineCard, topModels: topModels, railHTML: railHTML,
      limitCard: limitCard, remainHTML: remainHTML, buildModel: buildModel, matchScoped: matchScoped, paceChip: paceChip,
      emptyLimitCard: emptyLimitCard, cardName: cardName, sevWord: sevWord, card: card,
      sessionStory: sessionStory, weeklyStory: weeklyStory, fmtAge: fmtAge, ageWords: ageWords, AGE_UNIT: AGE_UNIT,
      AGE_UNIT_IN_SENTENCE: AGE_UNIT_IN_SENTENCE, staleBanner: staleBanner, renderHealth: renderHealth, accentName: accentName,
      accentTitled: accentTitled, entryOf: entryOf, statEntry: statEntry, entryState: entryState,
      averageRateForecast: averageRateForecast, pacingChart: pacingChart, limitFacts: limitFacts, pendingUpdate: pendingUpdate,
      updateBanner: updateBanner, themeSwatches: themeSwatches, accentLabel: accentLabel, renderVariants: renderVariants,
      colourSwitch: colourSwitch, COLOUR_SWITCHES: COLOUR_SWITCHES,
      syncThemePicker: syncThemePicker, chooseAccent: chooseAccent, currentPage: currentPage, skelCost: skelCost,
      skelEfficiency: skelEfficiency, skelHistory: skelHistory, errorSwap: errorSwap, tagCard: tagCard, cardPart: cardPart,
      playEnterIfDue: playEnterIfDue, wantEnter: wantEnter, loadPrefs: loadPrefs, savePrefs: savePrefs, onSegment: onSegment, t: t, tLang: tLang, tHtml: tHtml, tPlural: tPlural,
      LOCALE: LOCALE, I18N: I18N, LANGUAGE_NAMES: LANGUAGE_NAMES, languageRow: languageRow, onState: onState,
      LOCALE_KNOWN: LOCALE_KNOWN, markup: markup, tCode: tCode, tPath: tPath, tName: tName, pluralCategory: pluralCategory,
      localeChanged: localeChanged, reloadForLocale: reloadForLocale, syncLanguage: syncLanguage, applyLanguage: applyLanguage,
      localeReload: localeReload, localeMark: localeMark,
      PREF_CHOICES: PREF_CHOICES, SAVED_PREFS: SAVED_PREFS, PAGE_KEYS: PAGE_KEYS, clockText: clockText,
      errorText: errorText, failReason: failReason, checkUpdateText: checkUpdateText, settingsClick: settingsClick,
      tLine: tLine, updateRefusal: updateRefusal, updateLineSaid: updateLineSaid, toggleRow: toggleRow, APP_NAME: APP_NAME,
      updateAction: updateAction, installUpdate: installUpdate, skipUpdate: skipUpdate, aboutPage: aboutPage,
      settingsPage: settingsPage, settingsChange: settingsChange, settingLine: settingLine, guardCard: guardCard, guardView: guardView,
      guardLiveHtml: guardLiveHtml, guardSetupHtml: guardSetupHtml, guardResultHtml: guardResultHtml, syncGuard: syncGuard,
      pollGuard: pollGuard, guardTick: guardTick, statusBanner: statusBanner, limitsOnly: limitsOnly, pageStats: pageStats,
      checkAgain: checkAgain, syncCheck: syncCheck, copyCommand: copyCommand, helpAction: helpAction, renderPage: renderPage, hydrateCharts: hydrateCharts, poll: poll,
      loadStat: loadStat,
      // Refresh and the reports it marks (#116)
      refreshAll: refreshAll, invalidateStats: invalidateStats, lastGoodEntry: lastGoodEntry,
      // the header's, the sidebar's and the headings' words (#98)
      renderChrome: renderChrome, renderAge: renderAge, renderFirstChrome: renderFirstChrome, linkLine: linkLine,
      healthLinkLine: healthLinkLine, ageLine: ageLine, gatesLook: gatesLook, pageHead: pageHead, accentTip: accentTip,
      accentShort: accentShort, tUpper: tUpper, burnUnitLine: burnUnitLine, writeLine: writeLine,
      // the banners', Overview's and Limits' words (#98)
      statReason: statReason, statProblem: statProblem, statProblemShort: statProblemShort, problemBanner: problemBanner,
      STAT_ERRORS: STAT_ERRORS, STAT_ERROR_STATUS: STAT_ERROR_STATUS, limitTag: limitTag, planWords: planWords, planUnknown: planUnknown, costCard: costCard,
      pacingCard: pacingCard, pendingStory: pendingStory, burnHourLine: burnHourLine, ratioNoteLine: ratioNoteLine,
      tHtmlLine: tHtmlLine, lineAttrs: lineAttrs, nameLine: nameLine,
      // The formatters and the sites tests/webui_formats.js holds to today's English (#91).
      fmtUsdExact: fmtUsdExact, fmtPlanPrice: fmtPlanPrice, fmtUsdShort: fmtUsdShort, fmtUsdTile: fmtUsdTile,
      fmtUsdHero: fmtUsdHero, fmtCount: fmtCount, fmtInt: fmtInt, fmtRemain: fmtRemain, fmtCompare: fmtCompare,
      signed: signed, pctWords: pctWords, plural: plural, listWords: listWords, stampText: stampText, dayText: dayText,
      dateText: dateText, hourText: hourText, rangeText: rangeText, hourRange: hourRange, odometerHTML: odometerHTML,
      comparisonList: comparisonList, efficiencyCard: efficiencyCard, efficiencyCards: efficiencyCards,
      weeklyForecast: weeklyForecast, dailyChart: dailyChart, DAYS: DAYS, WEEKDAYS_MON: WEEKDAYS_MON, MONTHS: MONTHS,
      // and the date, word and case sites of steps 2.3 to 2.7
      dayLabel: dayLabel, monthLabel: monthLabel, whoLine: whoLine, workLine: workLine, surfaceCard: surfaceCard,
      // and #91's review: the alert levels, the pending money notes and the month-by-month chart
      syncAlerts: syncAlerts, addLevel: addLevel, costToolbar: costToolbar, monthlyCard: monthlyCard,
      // the statistics pages' words (#99)
      tHtmlPlural: tHtmlPlural, countOf: countOf, lineWith: lineWith, seg: seg, statTile: statTile, statBlock: statBlock,
      whyLine: whyLine, WHY: WHY, WINDOW_LABEL: WINDOW_LABEL, WINDOW_PHRASE: WINDOW_PHRASE, WINDOW_SEG: WINDOW_SEG,
      noActivityPage: noActivityPage, windowRow: windowRow, valueCard: valueCard, breakdownList: breakdownList,
      breakdownCard: breakdownCard, toolRows: toolRows, effortRows: effortRows, notPricedCard: notPricedCard, efficiencyPage: efficiencyPage,
      costPage: costPage, historyPage: historyPage, updateCompare: updateCompare, exportData: exportData,
      setExportStatus: setExportStatus, kvGrid: kvGrid,
      // and the update's progress (#58)
      progressView: progressView, progressParts: progressParts, progressHtml: progressHtml, patchUpdateBlock: patchUpdateBlock,
      syncUpdateProgress: syncUpdateProgress, askUpdateStatus: askUpdateStatus, takeUpdateStatus: takeUpdateStatus,
      updateTick: updateTick, watchUpdateRun: watchUpdateRun, stopUpdateAsks: stopUpdateAsks, updateRunBusy: updateRunBusy,
      // and the run in the update banner (#114)
      updateHostOpen: updateHostOpen, updateRunHost: updateRunHost, syncBannerRun: syncBannerRun, updateAsksWanted: updateAsksWanted,
      updateSizes: updateSizes, updateProgressState: updateProgressState, syncUpdate: syncUpdate, updateLine: updateLine,
      UPDATE_POLL_MS: UPDATE_POLL_MS, UPDATE_IDLE_POLL_MS: UPDATE_IDLE_POLL_MS, UPDATE_LOST_AFTER: UPDATE_LOST_AFTER,
      UPDATE_CLICK_GRACE_MS: UPDATE_CLICK_GRACE_MS, UPDATE_CHECK_HOLD_MS: UPDATE_CHECK_HOLD_MS,
      // the form pages' words (#100)
      setStatus: setStatus, fieldError: fieldError, saveSettings: saveSettings, SETTING_WORDS: SETTING_WORDS, optionLine: optionLine,
      syncOptions: syncOptions, syncSettings: syncSettings, lookCase: lookCase, accentButtonLine: accentButtonLine,
      accentSettingLine: accentSettingLine, guardLivePlaceholder: guardLivePlaceholder, overLine: overLine, toldCount: toldCount,
      signInHelp: signInHelp, copyButton: copyButton, renderSupporters: renderSupporters, fontsCardBody: fontsCardBody,
      englishData: englishData, inLine: inLine, tPluralLine: tPluralLine, writeHtmlLine: writeHtmlLine, planHintLine: planHintLine,
      startupHintLine: startupHintLine, quietRangeHtml: quietRangeHtml, alertsCard: alertsCard, applyThemeChoice: applyThemeChoice,
      applyTheme: applyTheme, rescueThemeCss: rescueThemeCss,
      // Settings' status line clears itself, and #main keeps its bar's height (#123)
      STATUS_CLEAR_MS: STATUS_CLEAR_MS, STATUS_STEP_MS: STATUS_STEP_MS, countStatus: countStatus, stopStatusClear: stopStatusClear,
      // Python's words (#102)
      noteText: noteText, noteLine: noteLine, claudeName: claudeName, serverReason: serverReason, statReasonHtml: statReasonHtml,
      detailHtml: detailHtml, supportersReason: supportersReason, exportReason: exportReason, taglineLine: taglineLine, FMT: FMT,
      // Gates' case without gates.js (#101)
      FMT_N: FMT_N, lookFmt: lookFmt, lookUpper: lookUpper, labelCase: labelCase, lookTip: lookTip, lookWeekdays: lookWeekdays,
      pipelinePlan: pipelinePlan, accentShortLine: accentShortLine,
      // the language trial
      TRIAL: TRIAL, trialView: trialView, trialBootUp: trialBootUp, syncTrial: syncTrial, trialTexts: trialTexts, trialHtml: trialHtml,
      trialWord: trialWord, afterFocus: afterFocus, FOCUS_WAIT_MS: FOCUS_WAIT_MS,
      // Starbase's hooks (#66)
      starbaseLook: starbaseLook, starbaseWord: starbaseWord, STARBASE_WORDS: STARBASE_WORDS, STARBASE_VARIANTS: STARBASE_VARIANTS,
      linkStatus: linkStatus, headerLinkLine: headerLinkLine, starbaseSevWord: starbaseSevWord, pctHtml: pctHtml,
      chartSizes: chartSizes, DAILY_SIZES: DAILY_SIZES, countdownWords: countdownWords, guardHeadState: guardHeadState,
      renderGuardMark: renderGuardMark,
      // Overseer's needles (#127)
      overseerTurn: overseerTurn, overseerGauge: overseerGauge, watchOverseerRise: watchOverseerRise,
      watchOverseerNeedles: watchOverseerNeedles,
      // a limit card the usage guard holds on (#128)
      heldOf: heldOf,
      // the Overview's sub-tabs (#126)
      OVERVIEW_SCOPES: OVERVIEW_SCOPES, overviewTabs: overviewTabs, overviewScope: overviewScope, scopedTabLimit: scopedTabLimit,
      subTabs: subTabs, chooseScope: chooseScope, subTabKey: subTabKey, scopeNumbers: scopeNumbers, scopeMatch: scopeMatch,
      scopeShare: scopeShare, cycleOf: cycleOf, fmtShare: fmtShare, windowRate: windowRate, scopeCostCard: scopeCostCard,
      scopeChart: scopeChart, weekChart: weekChart, scopeEfficiencyCard: scopeEfficiencyCard, scopeModelsCard: scopeModelsCard,
      costLeft: costLeft, gridAttrs: gridAttrs, overviewPage: overviewPage, paint: paint, reconcile: reconcile
    };
    return;
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
