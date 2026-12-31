"use strict";
/* What tests/browser/page_probe.js (headless Chromium) and the real-web-view tests in tests/test_server.py (WebView2) read
 * from the dashboard, the same way in both (#98). Each function runs in the page and uses nothing outside itself, so Playwright
 * can hand it to page.evaluate and pywebview can evaluate this whole file before calling one of them.
 *
 *   settled()          the page has drawn its cards, nothing in #main is a placeholder (but the burn card's), and no boot
 *                      and no entrance is playing
 *   DESIGNED_CUTS      the elements a look may cut with an ellipsis outside English, where a row keeps one line by design
 *                      (#98's owner question 1, decided on #98); NEVER_CUT the kinds of element never cut; BAR_FLOOR the narrowest
 *                      a meter's bar may be outside English
 *   measure()          everything in the header, the nav and #main that runs past its room (page_probe.js's header says what
 *                      counts); {vw, vh, dpr, lang, over: [{at, kind, ...}], meters, bars, styled}. An element cut with a visible
 *                      ellipsis carries cut: {designed, role, full, title, named, catalog, lang}; one cut by less than a px
 *                      (its words past its content box, which whole-px scroll widths do not show) carries by, to 0.1 px; the
 *                      sidebar wider inside than its inner width is one item, scroll-x, its by in whole px (#124). #145: a wide
 *                      element that matches a selector of lists.drawn (a look that draws its own picture past the element's
 *                      box, which the scroll width counts) carries drawn (that selector) and words: how far its words run past
 *                      its padding box (its client width's room), to 0.01 px (0 or less: inside); the real-web-view tests pass
 *                      no drawn
 *   meterStress(text)  the first meter with each label replaced by text, read and put back: its bars and its labels
 *   burnStress()       the burn card's chip with a word longer than its room beside the title, read and put back: whether it
 *                      moved below the title, the title's lines before and with it, and its right edge against the card's
 *   navStress()        the first nav tab with its label written long enough for two lines, read and put back: its lines, and
 *                      how far its words sit inside the tab's top and bottom
 *   sentenceStress(w)  the first limit card's pace line, verdict and forecast each written as the one word w, read and put
 *                      back: how far each one's words run past the card
 *   guardStress(w)     #102: each box of Settings' guard card (a note, .nm-callout, and a refusal, .nm-error, where Python's
 *                      setup lines show) written as the one word w (GUARD_WORD), read and put back: how far each one's words
 *                      run past the box and past the card, and how many lines they take
 *   odometer(extra)    #122: History's odometer row: its digits against their box and the comparison's words, the columns,
 *                      the comparison's box and words, the row's and card's heights; with extra (ODO_STRESS), the same with
 *                      extra digits put before the total, read and taken out (ODO_LONG: where a long total sits above the
 *                      comparison); with [extra, true] each reading has the comparison's longest figure for its digits
 *   sidebar()          #124: the sidebar (.nm-nav): its client and scroll widths and heights, the room its scrollbars take,
 *                      whether its end can be scrolled to, each tab's and item's box with its words' lines and room, and
 *                      its other blocks' boxes
 *   navJitter(args)    #124: args [i, pointer]: the sidebar's tab i as a pointer's entry leaves it (data-fx-hot and
 *                      data-fx-play; with pointer true a real pointer sets them), the sidebar read on each frame and between
 *                      them for 300 ms; navJitterSeen() gives those reads: {frames, painted, moved, reduced, ch, sw, cw, right}
 *   costCard()         #112: the Overview's cost card as laid out: the cost column, the big figure, the plan block (its
 *                      multiple and lines, its least width, beside or under the figure), each tile (its boxes, its label's and
 *                      figure's words, its least width), the tiles side by side or stacked, the card's height and clip
 *   costStress(args)   #112: args [mode, extra, keep]: the cost card with figures written in (shown: none; widest: the widest
 *                      figure, COST_WIDEST's outside English, in both tiles and the big figure; beside: in the second tile;
 *                      known: English's "$1000.0K"; word: a made-up word in a tile's label and the plan's line; extra: more
 *                      digits, COST_EXTRA's), read by costCard() and put back (with keep, by costStress(["put-back"])).
 *                      It uses costCard() and COST_WIDEST: the stand-in's cost step evaluates the whole file with it, as the
 *                      real-web-view tests do
 *   navTabs()          #155: each nav tab, the open one marked: how far its words' element (with what a look draws beside
 *                      the words) and the words' runs reach past the tab's content box, and their lines
 *   navAge()           #158: the side panel's UPDATED row where it stands at the end of the tabs (a narrow window whose header
 *                      has no room for the data age): its box, its words' lines, how far they run past it, its right end, the
 *                      tabs it touches, and whether it shares the tabs' last row; null where the tabs do not make room for it
 *   rooms()            the room each constrained text has in the window: px, and about how many capitals fit
 *   chartText(tol)     each chart text in #main (#99) that runs past its chart or its card's content box, or over another
 *                      text of its chart, by more than CHART_TOLERANCE (its advance box: decision 1): [{chart, card, text,
 *                      kind, by}]
 *   chartLabels()      each chart in #main as drawn: its card, its class, its name and its texts with their x, y and class
 *                      (#99: English's are held to what 12245c9 drew, tests/fixtures/chart_labels_english.json)
 *   regions(args)      every region tests/page_words.js reads (the header, the sidebar, each top part of #main, the cards
 *                      the record keeps, the form pages' cards by their data-card), each text node in its element's computed
 *                      text-transform, with the attributes people read: args [page, with the header and sidebar, the cards
 *                      kept ("*", a list, or null), and whether each region also gives its parts: its text in runs, each
 *                      chart's text a run of its own]
 *   readCaps(sels)     each element of each selector: shown (innerText), stored (textContent), text-transform, hidden
 *   CSS_CAPS           the elements that have their capitals from the look's stylesheet since #98, and their page
 *   CAPS_STATE_BOUND   the CSS_CAPS selectors a page may show none of (a pattern; CAPS_STATE_BOUND_STATS: the statistics
 *                      pages' too; CAPS_STATE_BOUND_FORMS: Settings' and About's, #100)
 *   exportLines(lines) the export card's lines (EXPORT_LINES, #99) as the page's catalog words them: [{case, text}]; with
 *                      STATUS_LINES (#100), Settings' status lines the same way
 *   writeLines(args)   writes each line into an element (its textContent) and reads it back: args [selector, lines]
 *   readUpdate()       Settings' update row and buttons, and the update banner's heading, sentence and buttons; and the
 *                      run's chips, sizes and status line where one shows (#58 on Settings, #114 in the banner)
 *   header(lists)      the header bar's row at the window's width: {vw, sw, cw, refresh, ageShown, healthShown, link,
 *                      lines, inBar, cut, overlap, drawn, parts, metal, nameLines, linkTall}; lists.metal (#150): the
 *                      elements whose look draws past
 *                      their box and how far ([{sel, reach}], page_probe.js's OVERSEER_DRAWN)
 *   figureFaults()     #167: each figure in #main that does not read as one: a number tile's (.nm-stat-v, but words, is-text)
 *                      on more lines than one, and a percent's sign (.nm-big > small) that stands further from its figure
 *                      than .3 of the figure's size, or lies on it: [{kind: "lines" or "sign", text, size, by}]
 *   chips()            each chip in #main (.nm-chip, .nm-pace > b where a look frames it as one, and since #128 a limit card's
 *                      word after its title: Starbase's and Overseer's plate .nm-sev, a held card's cap .nm-cap): where its
 *                      words' ink sits
 *                      against its box and whether the look draws a frame there, and how far the chip and its words run out
 *                      of its card, and how many lines its words take: [{at, text, top, bottom, h, framed, chip, lines,
 *                      out, wordsOut}]
 *   formChecks()       #100, the form pages' controls measure() cannot judge: each list (a select, as wide as its widest
 *                      choice) against its card's content box, and Gates' colour buttons (ACCENT_WIDTH each): each one's width
 *                      and its words' box against the button: {selects: [{key, left, right, w}], accents: [{accent, text,
 *                      width, out, lines}], swatches, rows} (GATES_ACCENTS: how many Gates shows); rows (#108): each row of
 *                      settings, its words' column and how far its words run past it: [{name, width, out, stack}]
 *
 *   readWords(entries) #101: each CSS word of the record's entries ([host, pseudo]) read as drawn on its host (the page's
 *                      own, else one made for the reading): computed content through the pseudo-element's text-transform
 *   wordHosts(hosts)   #101: each CSS word drawn now (WORD_HOSTS): its words as drawn, lines, widest word against its room,
 *                      how far its host and its box run past
 *   catchBoot()        #101: run before the page's scripts, keeps the boot at the frame its record keeps; bootCaught() gives
 *                      it, with each word element of the boot measured against its room, and outside English night_city's
 *                      heading and link name each written long, read and put back (stress)
 *   metaRows()         #101: each warning or critical card of a page grid (the Overview's too, #118) that draws a severity
 *                      chip after its name (night_city's held card's cap too, #128): where its note (.nm-meta-t) sits
 *                      against its name
 *   metaStress()       #118: each Overview card's note written as its own text again and again, half as wide again as
 *                      the card, read and put back: whether it moved under its title, how far its words run past the card,
 *                      whether it is cut, and its title's lines
 *   factsStress()      #117: each Overview limit card at its widest (critical, 100 %, the week's widest reset time, the
 *                      "ahead of pace" chip), read and put back: whether its facts sit under the figure, how far they run
 *                      past the card, their gap to the figure's box, the chip's words against its frame and their lines,
 *                      the reset time's lines and how far under the figure the facts sit (#117's review; factsStress(true)
 *                      reads the cards as shown)
 *   layout()           #117 and #118: the Overview as laid out: #main's heights, the grid's box and rows, and each card's box
 *                      and the words of each element in it with words of its own, keyed by its path in the card (the
 *                      stand-in's alone: its layout step holds it to tests/fixtures/overview_layout_english.json)
 *   gatesTips()        #101: every chart item and tile hovered: its aria-label, data-tip, data-tip-look and the tooltip shown
 *   oneCase()          #101: the page's month and weekday names in #main as Intl writes them and in capitals
 *
 *   statusPin()        #123: Settings' status line (#set-status) against #main, the page's scroll box: its box and its words
 *                      (in the window and in #main's content), in view or not, the gap under it, the room under its words, the
 *                      lowest card's bottom, the page's height, its computed style and attributes, what is drawn at three
 *                      points of its box, the controls it covers, and any animation or transition on it since statusPinSaved
 *   statusPinScroll(w) #123: scrolls #main to its top, middle or end (w); gives the scroll offset
 *   statusPinSaved(a)  #123: with a true, starts counting the line's writes (and watching it for motion) and gives its text;
 *                      else whether it was written since and shows a line that is no longer "Saving ...": a wait's condition
 *   statusPinLong(n)   #123: writes the catalog's "Not saved: {reason}" into the line with a made-up reason long enough for
 *                      n lines (or as long as 16 reasons make it), keeping what it held; null puts that back
 *   statusPinFocus(s)  #123: s "prepare": scrolls a control under the line's box and focuses the control before it (no
 *                      scroll), for a Tab to reach it; "focus": focuses that control (it scrolls as Tab does); "read": where
 *                      the focused control's box is against the line's
 *   statusPinOver()    #123 (critic 9): what is drawn over the line's box (elementsFromPoint, every part of #main hit-testable
 *                      for the reading), and each part of #main whose z-index puts it in the line's stacking layer
 *   statusPinClock(ms) #123: the page's held clock (Date.now) moved on by ms, as the line's count reads it
 *   statusPinFoot(s)   #123's review: s "prepare": a switch scrolled to #main's visible foot (no line showing) and the control
 *                      before it focused (no scroll), for Tab; "focus": the switch itself focused (no scroll); "read": its
 *                      switch against the line's box, what is drawn at its box's centre, the focus, whether it is checked
 *
 * The real-web-view overflow tests read measure(), chips(), chartText() and formChecks() (and #117's factsStress() on the
 * Overview, which its sweep reads too), and the guard boxes' test guardStress();
 * History's odometer() (#122); the sidebar's test sidebar(), measure(), navJitter() and navJitterSeen() (#124); the cost card's
 * reading costStress() and measure() (#112);
 * #101's read readWords(), wordHosts(), metaRows(), bootCaught() (catchBoot() is a script of the page they serve), gatesTips() and
 * oneCase();
 * header(), meterStress(), burnStress(), metaStress(), navStress(), sentenceStress(), rooms() and chartLabels() are the stand-in's alone (they write words into the page, need its routed
 * states, or compare with a record made in headless Chromium).
 * #123's statusPin functions are the stand-in's pin step's; each takes one argument at most and keeps its state on window,
 * so a real-web-view test can call them one by one too.
 */

function settled() {
  var main = document.getElementById("main");
  var cards = main ? main.querySelectorAll(".nm-card") : [];
  if (!cards.length || main.classList.contains("fx-run")) { return false; }
  // a boot is due or playing (WebView2 without reduced motion, once a session): the entrance waits for it (motion.js)
  var fx = window.USAGE_MONITOR_FX;
  if (document.documentElement.hasAttribute("data-fx-boot") || (fx && fx.boot && fx.boot.active)) { return false; }
  return !Array.prototype.some.call(main.querySelectorAll("[data-pending], .nm-card[data-state=pending]"),
    function (el) { return !el.closest('[data-card="burn"]'); });
}

/* The designed cuts outside English (#98's owner question 1, decided on #98: wrap first, then the translator's short form,
 * an ellipsis last, only where a row keeps one line by design and the whole text can still be read; #118 took the Overview's
 * card metas out: they move under their titles, as the Overview's rows now grow; #117 took Nostromo's pace chip out: a limit
 * card's facts make room for its word, under the figure where it does not fit beside it). Each: its id, the elements
 * (sel), the looks that cut them (by the records' names) and why. A cut of one passes only in one of its looks, with a
 * visible ellipsis (computed text-overflow: ellipsis, overflow hidden, nowrap), its text a whole catalog string (no script
 * cut it), its title that text and an ancestor's aria-label holding it; and, in a real language, never in the default
 * window (#108). One is data, not words ("data": true, #99's critic 17): a table cell that holds a name the report gave
 * (Cost's top sessions: a session's title, a folder), which English cuts too where the table has no room (its markup
 * contract's .nm-trunc). Its rule is the data's own, not #98's: it passes in any look, size and language when its text is
 * not a catalog string and the cell's title holds that text whole (the title is the row's tooltip, the session's title
 * with its models, or the folder's path); no ancestor's aria-label is asked for, since English never gave one, and the
 * cut is no translator's to shorten. tests/test_server.py keeps the same list beside its record of English's own
 * overflows. */
var DESIGNED_CUTS = [
  {"id": "data-cell", "sel": "#main .nm-table td.nm-trunc", "looks": ["nostromo", "night_city", "edgerun", "gates-dark", "gates-light"], "data": true,
   "why": "a table cell that holds a name the report gave (a session's title, a folder), cut as English cuts it when the table has no room: data, whole in the cell's title"}
];

/* The kinds of element never cut, in any language: a nav tab, the header's link words, a sentence line, a figure. Outside
 * English an ellipsis set on one is a fault even where its words fit (measure()'s styled). */
var NEVER_CUT = [
  ["nav tab", ".nm-menu a, .nm-menu a *"], ["header status word", ".nm-uplink, .nm-uplink *"],
  ["sentence line", ".nm-pace, .nm-pace *, .nm-story, .nm-sub"], ["figure", ".nm-big, .nm-facts b, .nm-mrow .v, .nm-kv b, .nm-stat-v"]
];

/* Outside English a meter's bar keeps at least this many px, however long its label (each look's sheet). */
var BAR_FLOOR = 96;

/* Everything in the header, the nav and the page that runs past its room. lists: {cuts, never} (DESIGNED_CUTS and NEVER_CUT,
 * which a caller that hands this function alone to the page passes; with none, the file's own), and #145's drawn (selectors:
 * the elements whose look draws past their box, page_probe.js's OVERSEER_DRAWN). */
function measure(lists) {
  const LISTS = lists || { cuts: DESIGNED_CUTS, never: NEVER_CUT };
  const where = (el) => {
    const parts = [];
    for (let n = el; n && n.nodeType === 1 && parts.length < 6; n = n.parentElement) {
      let p = n.tagName.toLowerCase();
      if (n.id) { p += '#' + n.id; }
      const cls = [...n.classList].filter((c) => /^(nm-|mon-|nc-|k$|v$|l$|fc$|t$|d$)/.test(c)).slice(0, 2);
      if (cls.length) { p += '.' + cls.join('.'); }
      for (const a of ['data-card', 'data-limit', 'data-page']) { if (n.hasAttribute(a)) { p += '[' + a + '=' + n.getAttribute(a) + ']'; } }
      parts.unshift(p);
      if (n.matches('.nm-card, .nm-bar, .nm-nav, .nm-msg, .nm-update')) { break; }
    }
    return parts.join('>');
  };
  const shown = (el) => {
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const cs = getComputedStyle(n);
      if (cs.display === 'none' || cs.visibility === 'hidden' || cs.visibility === 'collapse') { return false; }
    }
    return el.getClientRects().length > 0;
  };
  // the box of the element's own words as drawn, each line as high as its line box (a big figure set at line-height 1 has a
  // glyph box taller than its line, and that overhang is the design), and how many lines they take; parts: each run of
  // its words on a line, so words that wrap (an inline name or path on two lines of a sentence, #100) are compared with
  // other words line by line, not by the box around both lines
  const textRect = (el) => {
    let r = null;
    const tops = [];
    const parts = [];
    const lh = parseFloat(getComputedStyle(el).lineHeight);
    for (const n of el.childNodes) {
      if (n.nodeType !== 3 || !n.nodeValue.trim()) { continue; }
      const range = document.createRange();
      range.selectNodeContents(n);
      for (const q of range.getClientRects()) {
        if (q.width <= 0) { continue; }
        if (!tops.some((t) => Math.abs(t - q.top) < 2)) { tops.push(q.top); }
        const trim = lh > 0 && q.height > lh ? (q.height - lh) / 2 : 0;
        const top = q.top + trim;
        const bottom = q.bottom - trim;
        parts.push({ left: q.left, right: q.right, top, bottom });
        r = r ? { left: Math.min(r.left, q.left), right: Math.max(r.right, q.right), top: Math.min(r.top, top), bottom: Math.max(r.bottom, bottom) }
          : { left: q.left, right: q.right, top, bottom };
      }
    }
    if (r) { r.lines = tops.length; r.parts = parts; }
    return r;
  };
  // the part of r an element cuts off (overflow hidden or clip) leaves no mark: r is clamped to every such box from el up to top
  const visibleRect = (el, top, r) => {
    const out = Object.assign({}, r);
    for (let n = el; n && n !== top; n = n.parentElement) {
      const cs = getComputedStyle(n);
      const b = n.getBoundingClientRect();
      if (/hidden|clip/.test(cs.overflowX)) { out.left = Math.max(out.left, b.left); out.right = Math.min(out.right, b.right); }
      if (/hidden|clip/.test(cs.overflowY)) { out.top = Math.max(out.top, b.top); out.bottom = Math.min(out.bottom, b.bottom); }
    }
    return out;
  };
  const own = (el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.nodeValue.trim());
  const squash = (s) => String(s || '').replace(/\s+/g, ' ').trim();
  const roleOf = (el) => (LISTS.never.find(([, sel]) => el.matches(sel)) || [null])[0];
  const ellipsis = (cs) => cs.textOverflow === 'ellipsis' && /hidden|clip/.test(cs.overflowX);
  // how far an element's words run past its content box, in px: a range over its contents keeps the words' whole width where
  // the element clips them; more than CUT_TOLERANCE (a little over Chromium's 1/64 px layout unit) and "…" is drawn
  const CUT_TOLERANCE = 0.02;
  const wordsPast = (el, cs) => {
    const range = document.createRange();
    range.selectNodeContents(el);
    const box = el.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) -
      parseFloat(cs.borderLeftWidth) - parseFloat(cs.borderRightWidth);
    return range.getBoundingClientRect().width - box;
  };
  // #145: how far an element's words (every text node in it, as laid out, whether or not a box cuts them) run past its padding
  // box at either side (the room its scroll width judges: its client width), to 0.01 px (0 or less: inside). For an element of
  // lists.drawn, whose look draws its own picture past its box (Overseer's collars and rings, its ::before and ::after), so its
  // scroll width counts that picture and not its words
  const wordsOut = (el, cs) => {
    const b = el.getBoundingClientRect();
    const left = b.left + parseFloat(cs.borderLeftWidth);
    const right = b.right - parseFloat(cs.borderRightWidth);
    let out = -Infinity;
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      if (!n.nodeValue.trim() || n.parentElement.closest('svg, script, style, .nm-sr, [aria-hidden="true"]') || !shown(n.parentElement)) { continue; }
      const range = document.createRange();
      range.selectNodeContents(n);
      for (const q of range.getClientRects()) {
        if (q.width > 0) { out = Math.max(out, q.right - right, left - q.left); }
      }
    }
    return out === -Infinity ? null : +out.toFixed(2);
  };
  // the page's catalog strings (its language's, English's behind them), each as a pattern its filled text matches whole; a
  // string with fewer than three letters outside its placeholders ("{name}, {meta}") would match any text and is left out
  let patterns = null;
  const catalog = (text) => {
    if (!patterns) {
      const cat = window.MonitorI18n || {};
      const values = [];
      for (const src of [cat.strings || {}, cat.fallback || {}]) {
        for (const v of Object.values(src)) {
          if (typeof v === 'string') { values.push(v); }
          if (v && typeof v === 'object') { values.push(...Object.values(v).filter((x) => typeof x === 'string')); }
        }
      }
      patterns = values.filter((v) => (v.replace(/\{\w+\}/g, '').match(/\p{L}/gu) || []).length >= 3)
        .map((v) => new RegExp('^' + v.split(/\{\w+\}/).map((s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.+') + '$', 'su'));
    }
    return !text.includes('\u2026') && patterns.some((re) => re.test(text));
  };
  // an element its look cuts with a visible ellipsis: which designed cut it is (if any), what kind of element, its whole
  // text, its title, whether an ancestor's aria-label holds that text, whether the text is a whole catalog string, and its
  // language (en: English's words on another language's page, a key the language has no words for yet)
  const cutOf = (el) => {
    const full = squash(el.textContent);
    let named = false;
    for (let n = el.parentElement; n && !named; n = n.parentElement) { named = squash(n.getAttribute('aria-label')).includes(full); }
    const d = LISTS.cuts.find((c) => el.matches(c.sel));
    const marked = el.closest('[lang]');
    return { designed: d ? d.id : null, role: roleOf(el), full, title: el.hasAttribute('title') ? squash(el.getAttribute('title')) : null,
      named, catalog: catalog(full), lang: marked ? marked.getAttribute('lang') : null };
  };
  // #122: History's odometer too (its digits are aria-hidden, so the words checks below never see them past their box)
  const WIDE = '.nm-menu a, .nm-mrow > *, .nm-chip, .nm-tag, .nm-uplink, #data-age, .nm-refresh, .nm-sw button, .nm-kick, .nm-odo';
  const FIXED = '.nm-mrow, .nm-menu a, .nm-bar, .nm-refresh, .nm-chip, .nm-sw button, .nm-btn, .nm-pill';
  const over = [];
  const styled = [];
  const roots = [document.querySelector('.nm-bar'), document.querySelector('.nm-nav'), document.getElementById('main')].filter(Boolean);
  for (const root of roots) {
    for (const el of [root, ...root.querySelectorAll('*')]) {
      if (el.closest('svg, script, style, .nm-sr, [aria-hidden="true"]') || !shown(el)) { continue; }
      const cs = getComputedStyle(el);
      const inline = cs.display === 'inline';
      const text = (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 90);
      // wider than its box; an element its look cuts with an ellipsis is cut as soon as its words are wider than its content
      // box by more than Chromium's layout unit (1/64 px), which the whole-px scroll widths do not show under about 1 px:
      // such a cut's by is how far its words run past, to 0.1 px (#98's second review)
      const nowrap = /nowrap|pre/.test(cs.whiteSpace);
      const wide = el.scrollWidth > el.clientWidth + 1;
      const fine = !inline && !wide && el.clientWidth > 0 && nowrap && ellipsis(cs) ? wordsPast(el, cs) : 0;
      if (!inline && el.clientWidth > 0 && (nowrap || el.matches(WIDE)) && (wide || fine > CUT_TOLERANCE)) {
        const item = { at: where(el), kind: 'wide', sw: el.scrollWidth, cw: el.clientWidth, text };
        if (!wide) { item.by = Math.ceil(fine * 10) / 10; }
        if (ellipsis(cs) && nowrap) { item.cut = cutOf(el); }      // cut with a visible ellipsis
        const drawn = (LISTS.drawn || []).find((sel) => el.matches(sel));
        if (drawn) { item.drawn = drawn; item.words = wordsOut(el, cs); }
        over.push(item);
      }
      // an ellipsis set on an element that is never cut, whether its words fit or not
      if (!inline && ellipsis(cs) && roleOf(el)) { styled.push({ at: where(el), role: roleOf(el), text }); }
      // taller than a box that cannot grow: one that cuts what runs past it, or one of a fixed height whose words take more
      // lines than it has room for (a figure taller than its row, as Nostromo's model rows draw theirs, is the design)
      const shut = (v) => v === 'hidden' || v === 'clip';
      if (!inline && el !== root && el.clientHeight > 0 && (shut(cs.overflowX) || shut(cs.overflowY)) && el.scrollHeight > el.clientHeight + 1) {
        over.push({ at: where(el), kind: 'tall', sh: el.scrollHeight, ch: el.clientHeight, text });
      } else if (!inline && el.matches(FIXED)) {
        const b = el.getBoundingClientRect();
        for (const d of [el, ...el.querySelectorAll('*')]) {
          const r = own(d) && shown(d) ? textRect(d) : null;
          if (r && r.lines > 1 && (r.bottom > b.bottom + 0.5 || r.top < b.top - 0.5)) {
            over.push({ at: where(el), kind: 'tall', lines: r.lines, by: +Math.max(r.bottom - b.bottom, b.top - r.top).toFixed(1), text });
            break;
          }
        }
      }
      // words that leave their card, the bar, the nav or a banner (.nm-msg: the sign-in help among them, #100's review)
      if (!own(el)) { continue; }
      const r = textRect(el);
      if (!r) { continue; }
      const card = el.closest('.nm-card-in');
      const bar = el.closest('.nm-bar');
      const nav = el.closest('.nm-nav');
      const msg = el.closest('.nm-msg');
      // a theme's card on Settings is a box of its own: its tagline must stay inside it, not only inside the Theme card (#102)
      const theme = el.closest('.nm-theme');
      const box = theme || card || bar || nav || msg;
      if (!box) { continue; }
      const b = box.getBoundingClientRect();
      const v = visibleRect(el, box, r);
      if (v.right <= v.left || v.bottom <= v.top) { continue; }
      const sides = Math.max(v.right - b.right, b.left - v.left);
      const ends = box === nav ? 0 : Math.max(v.bottom - b.bottom, b.top - v.top);
      if (sides > 0.5 || ends > 0.5) {
        over.push({ at: where(el), kind: sides > 0.5 ? 'leaves-side' : 'leaves-end', by: +Math.max(sides, ends).toFixed(1),
          box: theme ? 'theme' : card ? 'card' : bar ? 'bar' : nav ? 'nav' : 'msg', text });
      }
    }
  }
  // #124: the sidebar wider inside than its inner width (whole px: one px past makes a sideways scrollbar, or under
  // overflow-x: hidden a cut), whatever runs past; its words and tabs are judged above
  const sideNav = document.querySelector('.nm-nav');
  if (sideNav && shown(sideNav) && sideNav.scrollWidth > sideNav.clientWidth) {
    over.push({ at: where(sideNav), kind: 'scroll-x', sw: sideNav.scrollWidth, cw: sideNav.clientWidth, by: sideNav.scrollWidth - sideNav.clientWidth });
  }
  // words drawn over other words in the same card, the bar, the nav or a banner (more than 2 px each way: a tall figure's glyph
  // box may touch the line beside it), line by line (textRect's parts)
  for (const box of document.querySelectorAll('.nm-card-in, .nm-bar, .nm-nav, .nm-msg')) {
    if (!shown(box)) { continue; }
    const words = [];
    for (const el of box.querySelectorAll('*')) {
      if (el.closest('svg, script, style, .nm-sr, [aria-hidden="true"]') || !own(el) || !shown(el)) { continue; }
      const r = textRect(el);
      if (!r) { continue; }
      const parts = r.parts.map((q) => visibleRect(el, box, q)).filter((v) => v.right > v.left && v.bottom > v.top);
      if (parts.length) { words.push([el, parts]); }
    }
    for (let i = 0; i < words.length; i++) {
      for (let j = i + 1; j < words.length; j++) {
        const [a, pa] = words[i];
        const [b, pb] = words[j];
        if (a.contains(b) || b.contains(a)) { continue; }
        let most = null;
        for (const ra of pa) {
          for (const rb of pb) {
            const x = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
            const y = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
            if (x > 2 && y > 2 && (!most || x * y > most[0] * most[1])) { most = [x, y]; }
          }
        }
        if (most) {
          over.push({ at: where(a) + ' / ' + where(b), kind: 'words-overlap', by: [+most[0].toFixed(1), +most[1].toFixed(1)],
            text: (a.innerText || '').trim().slice(0, 40) + ' / ' + (b.innerText || '').trim().slice(0, 40) });
        }
      }
    }
  }
  // the nav's blocks, and the header's parts, on top of each other
  const overlap = (a, b) => {
    const x = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return x > 0.5 && y > 0.5;
  };
  const pairs = (els, kind) => {
    const boxes = [...new Set(els)].filter((el) => el && shown(el)).map((el) => [el, el.getBoundingClientRect()]).filter(([, r]) => r.width > 0 && r.height > 0);
    for (let i = 0; i < boxes.length; i++) {
      for (let j = i + 1; j < boxes.length; j++) {
        if (overlap(boxes[i][1], boxes[j][1])) { over.push({ at: where(boxes[i][0]) + ' / ' + where(boxes[j][0]), kind }); }
      }
    }
  };
  pairs(['.nm-nav > .nm-kick', '.nm-menu', '.nm-health', '.nm-phos', '#nc-deco', '.nc-deco'].map((s) => document.querySelector(s)), 'nav-overlap');
  const right = document.querySelector('.nm-bar-r');
  pairs([document.querySelector('.nm-brand'), right], 'bar-overlap');
  if (right) { pairs([...right.children], 'bar-overlap'); }
  // a nav tab's words take at most two lines
  for (const a of document.querySelectorAll('.nm-menu a')) {
    if (!shown(a)) { continue; }
    const lines = Math.max(0, ...[a, ...a.querySelectorAll('*')].map((d) => (own(d) && shown(d) ? (textRect(d) || { lines: 0 }).lines : 0)));
    if (lines > 2) { over.push({ at: where(a), kind: 'nav-lines', lines, text: squash(a.innerText) }); }
  }
  // a meter's two bars start at the same x; how wide each bar is (the judges hold it to BAR_FLOOR outside English)
  const meters = [...document.querySelectorAll('#main .nm-meter')].filter(shown).map((m) => {
    const cells = [...m.querySelectorAll('.nm-cells')].map((c) => c.getBoundingClientRect());
    return { at: where(m), lefts: cells.map((r) => +r.left.toFixed(2)), widths: cells.map((r) => +r.width.toFixed(2)) };
  });
  meters.forEach((m) => {
    if (m.lefts.length >= 2 && Math.max(...m.lefts) - Math.min(...m.lefts) > 0.5) { over.push({ at: m.at, kind: 'meter', lefts: m.lefts }); }
  });
  return { vw: innerWidth, vh: innerHeight, dpr: devicePixelRatio, lang: document.documentElement.lang, over, meters: meters.length,
    bars: meters.map((m) => ({ at: m.at, widths: m.widths })), styled };
}

/* Every region tests/page_words.js reads, as the browser draws it: page_words.js's region and mainParts, with the browser's own
 * cascade for the case. Night City's nav decoration (night_city.js, which the record does not run) is left out. With args[3],
 * each region also gives its parts: its text as runs, a chart's text ({chart: text}) apart from the words around it (#99: a
 * chart lays its text out by the page's measured widths, so the browser may draw a label the small DOM cut or left out). */
function regions(args) {
  const [page, withChrome, kept, apart] = args;
  const ATTRS = ['title', 'aria-label', 'data-tip', 'alt', 'placeholder'];
  const shownIn = (text, tt) => (tt === 'uppercase' ? text.toUpperCase() : tt === 'lowercase' ? text.toLowerCase() : text);
  const region = (root) => {
    let text = '';
    const attrs = [];
    const parts = [''];
    const walk = (node, chart) => {
      if (node.nodeType === 3) {
        const host = node.parentNode;
        const shown = shownIn(node.data, host && host.nodeType === 1 ? getComputedStyle(host).textTransform : 'none');
        text += shown;
        if (chart) { chart.chart += shown; } else { parts[parts.length - 1] += shown; }
        return;
      }
      // the Overview's sub-tabs (#126) are read apart, as page_words.js reads them (its region): the records were made before them
      if (node.nodeType !== 1 || node.localName === 'script' || node.localName === 'style' || node.id === 'nc-deco' ||
          (node.classList && (node.classList.contains('nc-deco') || (node !== root && node.classList.contains('nm-subtabs'))))) { return; }
      ATTRS.forEach((name) => { if (node.hasAttribute(name)) { attrs.push([name, node.getAttribute(name)]); } });
      let inner = chart;
      if (!chart && node.localName === 'svg' && node.classList.contains('mon-chart')) {
        inner = { chart: '' };
        parts.push(inner, '');
      }
      node.childNodes.forEach((n) => walk(n, inner));
    };
    walk(root, null);
    return apart ? { text, attrs, parts: parts.filter((p) => p !== '') } : { text, attrs };
  };
  const out = {};
  if (withChrome) {
    [['brand', '.nm-brand'], ['uplink', '#uplink'], ['age', '#data-age'], ['refresh', '#refresh'], ['nav', 'nav.nm-nav']]
      .forEach(([name, sel]) => { out['chrome:' + name] = region(document.querySelector(sel)); });
  }
  const main = document.getElementById('main');
  [...main.children].forEach((el) => {
    if (el.__key === 'grid') {
      [...el.children].forEach((c) => { if (kept === '*' || (kept && kept.indexOf(c.__key) >= 0)) { out['card:' + c.__key] = region(c); } });
    } else if (kept && !el.__key && el.classList.contains('nm-pgrid')) {
      // the form pages' cards (#100), by their data-card, as page_words.js's mainParts reads them
      [...el.children].forEach((c) => {
        const card = c.getAttribute('data-card');
        if (card && (kept === '*' || kept.indexOf(card) >= 0)) { out['card:' + card] = region(c); }
      });
    } else if (el.__key) {
      out['top:' + el.__key] = region(el);
    } else if (!el.classList.contains('nm-pgrid') && !el.classList.contains('nm-grid')) {
      out['top:' + (el.classList.contains('nm-head') ? 'head' : el.id || el.className)] = region(el);
    }
  });
  return out;
}

/* The elements that have their capitals from the look's stylesheet since #98 (the page used to store them), and the page each
 * is on ("*": every page). Edgerun alone shows the time-left bar; an element hidden in a look is left out by readCaps. #99 adds
 * the statistics pages': Cost's value card facts, every segment button, the windows table's row labels and its "Not open"
 * cell, the pipeline's rows (but LAST ERROR's text, nm-data: data as it came), the not-priced list's "None" item and the
 * export line (whose lines the stand-in and the real-web-view test write in). #100 adds the form pages': the switches' words,
 * the guard card's rows (but a label or a value that is data, nm-data), About's authors line, and the status line, the theme
 * meta and About's version meta by name (#main .nm-meta-t holds the two metas already; the status lines are written in too).
 * #101 adds the brand's mark (.nm-brand em: nostromo's capitals are its sheet's since #101; night_city and gates hide it). */
var CSS_CAPS = [
  ["#uplink-text", "*"], ["#data-age", "*"], ["#refresh", "*"], [".nm-menu a > span", "*"], [".nm-nav > .nm-kick", "*"],
  [".nm-health .nm-kick", "*"], [".nm-health .nm-kv span", "*"], [".nm-health .nm-kv b", "*"], ["#phos-label", "*"], [".nm-h1", "*"],
  ["#main .nm-tag", "*"], ["#main .nm-facts span", "overview"], ["#main .nm-chip", "*"], ["#main .nm-pace", "overview"],
  ["#main .fc", "overview"], ["#main .nm-meta-t", "*"], ["#main .nm-ttl", "*"], ["#main .nm-tile small", "overview"],
  ["#main .nm-msg > b", "*"], ["#main .nm-remain .l", "overview"],
  ["#main .nm-facts span", "cost"], ["#main .nm-seg button", "cost"], ["#main .nm-seg button", "efficiency"], ["#main .nm-seg button", "history"],
  ["#main .nm-card[data-card=\"windows\"] .nm-table td.lead", "cost"], ["#main .nm-card[data-card=\"windows\"] .nm-table td.nm-closed", "cost"],
  ["#main .nm-card[data-card=\"pipeline\"] .nm-kv span", "efficiency"], ["#main .nm-card[data-card=\"pipeline\"] .nm-kv b:not(.nm-data)", "efficiency"],
  ["#main .nm-supp li.nm-none", "efficiency"], ["#export-status", "history"],
  ["#main .nm-toggle .lbl", "settings"], ["#main .nm-card[data-card=\"guard\"] .nm-kv span:not(.nm-data)", "settings"],
  ["#main .nm-card[data-card=\"guard\"] .nm-kv b:not(.nm-data)", "settings"], ["#set-status", "settings"], ["#set-theme-meta", "settings"],
  ["#main .nm-authors span", "about"], ["#main .nm-authors b", "about"], ["#about-version", "about"], [".nm-brand em", "*"]
];

/* The CSS_CAPS selectors a page draws only in some of its states, so a page may show none of them: a banner's message, a
 * limit's time left, a chip, a tile, a forecast and a pace line on any page (CAPS_STATE_BOUND), and on the statistics pages
 * also a tag, a window not open and a list with nothing in it (CAPS_STATE_BOUND_STATS); on Settings and About a tag, which
 * they never draw (CAPS_STATE_BOUND_FORMS, #100). A capitals judge that finds no element
 * of any other selector on its page fails ("no <sel> on the page"): the stand-in's caps step and tests/test_server.py's
 * statistics capitals judge (which keeps a copy of both). */
var CAPS_STATE_BOUND = "nm-msg|nm-remain|nm-chip|nm-tile|\\.fc|nm-pace";
var CAPS_STATE_BOUND_STATS = "nm-tag|nm-closed|nm-none";
var CAPS_STATE_BOUND_FORMS = "nm-tag";

/* Each element of each selector: its text as shown (innerText, which applies text-transform) and as stored (textContent), its
 * text-transform, whether it is hidden (display: none on it or above it), and its language. */
function readCaps(sels) {
  return sels.map(function (sel) {
    return Array.prototype.map.call(document.querySelectorAll(sel), function (el) {
      var hidden = false;
      for (var n = el; n && n.nodeType === 1; n = n.parentElement) {
        if (getComputedStyle(n).display === "none") { hidden = true; }
      }
      var marked = el.closest("[lang]");
      return { sel: sel, shown: el.innerText, stored: el.textContent, tt: getComputedStyle(el).textTransform, hidden: hidden,
        lang: marked ? marked.getAttribute("lang") : null };
    });
  });
}

/* The export card's lines (#99), one for each export case of tests/fixtures/page_words_english_stats.json: [case, key, values],
 * a value "@key" being that key's own text (a phrase of the page's in the line). exportLines() words each one as the page's
 * catalog does (its language's, else English's): [{case, text}]. Written into #export-status, each is stored as the record's
 * natural English (Gates' text of that case ends with it) and shown in capitals in Nostromo, Night City and Edgerun. */
var EXPORT_LINES = [
  ["export-preparing", "history.export.preparing", { format: "CSV" }],
  ["export-saved", "history.export.saved", { format: "CSV", path: "C:\\Users\\demo\\Documents\\claude-usage-daily-2026-10-21.csv" }],
  ["export-saved-unnamed", "history.export.saved", { format: "JSON", path: "@history.export.chosen_file" }],
  ["export-cancelled", "history.export.cancelled", {}],
  ["export-error", "history.export.failed", { reason: "[Errno 13] Permission denied: 'C:\\\\Users\\\\demo\\\\x.csv'" }],
  ["export-no-answer", "history.export.failed", { reason: "@history.export.reason_unknown" }],
  ["export-throws", "history.export.no_dialog", {}],
  ["export-downloaded", "history.export.downloaded", { name: "claude-usage-daily-2026-10-21.csv" }],
  ["export-http-404", "history.export.failed", { reason: "@history.export.reason_http" }],
  ["export-network-failure", "history.export.failed", { reason: "Failed to fetch" }],
  ["export-download-failed", "history.export.failed", { reason: "@history.export.reason_download" }]
];

/* Settings' status line (#100), one for each of these cases of tests/fixtures/page_words_english_forms.json, as EXPORT_LINES
 * (the "@key" values the setting's words; "=theme:<id>" a theme's name as its card on Settings gives it): written into
 * #set-status, each is stored as the catalog words it, which is the record's natural English (Gates' status line of that
 * case: Gates shows the line as written since #101, the owner's change in tests/fixtures/gates_status_approved.json), and
 * shown in capitals in nostromo, night_city and edgerun. */
var STATUS_LINES = [
  ["saved-show_floating", "settings.status.saved", { setting: "@settings.setting.show_floating" }],
  ["saved-guard_resume_stagger_s", "settings.status.saved", { setting: "@settings.setting.guard_resume_stagger_s" }],
  ["saved-level-added", "settings.status.saved", { setting: "@settings.setting.alert_levels" }],
  ["saving", "settings.status.saving", { setting: "@settings.setting.float_transparent_bg" }],
  ["not-saved", "settings.status.not_saved", { reason: "invalid value for billing_day" }],
  ["not-saved-lost", "settings.status.not_saved_lost", {}],
  ["refresh-requested", "settings.status.refresh_requested", {}],
  ["refresh-failed", "settings.status.refresh_failed", { reason: "internal error" }],
  ["refresh-lost", "settings.status.refresh_lost", {}],
  ["guard-resume", "settings.status.resume_requested", {}],
  ["guard-resume-failed", "settings.status.resume_failed", { reason: "could not record the resume request" }],
  ["guard-resume-lost", "settings.status.resume_lost", {}],
  ["saved-theme-nostromo", "settings.status.saved", { setting: "=theme:nostromo" }],
  ["saved-theme-night_city", "settings.status.saved", { setting: "=theme:night_city" }],
  ["saved-theme-gates", "settings.status.saved", { setting: "=theme:gates" }]
];

function exportLines(lines) {
  var cat = window.MonitorI18n || {};
  var text = function (key) {
    var v = cat.strings && cat.strings[key] !== undefined ? cat.strings[key] : (cat.fallback || {})[key];
    return typeof v === "string" ? v : "";
  };
  var fill = function (words, values) {
    return words.replace(/\{(\w+)\}/g, function (all, name) {
      if (!Object.prototype.hasOwnProperty.call(values, name)) { return all; }
      var v = String(values[name]);
      if (v.indexOf("=theme:") === 0) {
        var card = document.querySelector('.nm-theme[data-theme-id="' + v.slice(7) + '"] b');
        return card ? card.firstChild.nodeValue : all;
      }
      return v.charAt(0) === "@" ? fill(text(v.slice(1)), { status: "404" }) : v;
    });
  };
  return (lines || EXPORT_LINES).map(function (line) { return { "case": line[0], text: fill(text(line[1]), line[2]) }; });
}

/* Writes each line into the element (its textContent, as the page writes a line) and reads it back as shown and as stored. */
function writeLines(args) {
  var el = document.querySelector(args[0]);
  if (!el) { return null; }
  el.hidden = false;
  return args[1].map(function (text) {
    el.textContent = text;
    return { shown: el.innerText, stored: el.textContent, tt: getComputedStyle(el).textTransform };
  });
}

/* Settings' update row (its title and help) and its buttons, and the update banner's heading, sentence and buttons: each as
 * shown and as stored. run: where a running update shows (#58: Settings' block; #114: the banner's, .nm-update > .nm-uprog),
 * its chips, sizes and status line the same way; null while the block is hidden. */
function readUpdate() {
  var item = function (el) { return el ? { shown: el.innerText, stored: el.textContent } : null; };
  var run = function (box) {
    return box && !box.hidden ? { chips: Array.prototype.map.call(box.querySelectorAll(".nm-chip"), item), size: item(box.querySelector(".nm-story")),
      line: item(box.querySelector('[data-part="line"]')) } : null;
  };
  var row = document.querySelector('input[data-key="check_updates"]');
  var label = row ? row.closest("label") : null;
  var banner = document.querySelector(".nm-update");
  return {
    settings: label ? { title: item(label.querySelector(".t")), help: item(label.querySelector(".d")),
      buttons: Array.prototype.filter.call(document.querySelectorAll("#set-update-actions .nm-btn"), function (b) { return !b.hidden; }).map(item),
      run: run(document.getElementById("set-update-progress")) } : null,
    banner: banner ? { title: item(banner.querySelector(".nm-update-t > b")), sentence: item(banner.querySelector(".nm-update-t > span")),
      buttons: Array.prototype.map.call(banner.querySelectorAll(".nm-btn"), item),
      run: run(banner.querySelector(".nm-update > .nm-uprog")) } : null
  };
}

/* The header bar's one row at the window's width (#98's review): its scroll width against its width, Refresh's right edge
 * against the window's, whether the data age is shown, the link's words, the bar's elements cut (wider than their box) and
 * whether the brand's words run into the right-hand group.
 * #150: a look may draw its own metal past an element's box (Overseer's collars and rings, each element's ::before or
 * ::after), which the scroll widths count. lists.metal names those elements and how far past their box the metal reaches
 * (page_probe.js's OVERSEER_DRAWN). An element of the bar wider than its box that is one of them goes in drawn, not cut,
 * with how far its words and its parts' boxes run past its padding box (words, parts: 0 or less is inside; null: none), for
 * the step to judge. And for the bar
 * itself: parts, how far the furthest of its elements' boxes and words reaches past its padding box's right edge (0 or less:
 * inside), and metal, how far the furthest metal of lists.metal, the bar's own or an element's in it, reaches past that edge
 * (null: none), each reach from its element's padding box, where a ::before or ::after placed absolutely is anchored.
 * #159: nameLines, how many lines the product's name takes (the brand's own words, not a mark or a big word beside them), and
 * linkTall, how far the link's lines are taller than its own box (a key or a screen drawn there), in px: 0 or less is inside. */
function header(lists) {
  var bar = document.querySelector(".nm-bar");
  var refresh = document.getElementById("refresh");
  var age = document.getElementById("data-age");
  var brand = document.querySelector(".nm-brand");
  var right = document.querySelector(".nm-bar-r");
  if (!bar) { return null; }
  var metals = (lists && lists.metal) || [];
  var metalOf = function (el) {
    for (var i = 0; i < metals.length; i++) { if (el.matches(metals[i].sel)) { return metals[i]; } }
    return null;
  };
  var shown = function (el) { return !!el && getComputedStyle(el).display !== "none" && el.getClientRects().length > 0; };
  // an element by its id, else its first class, else its tag under its parent's name (a gauge's column: ".nm-gap > span")
  var name = function (el) {
    if (el.id) { return "#" + el.id; }
    var cls = String(el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className).trim().split(/\s+/)[0];
    return cls ? "." + cls : (el.parentElement ? name(el.parentElement) + " > " : "") + el.tagName.toLowerCase();
  };
  // how far the words of el (each text node in it as laid out) run past its padding box at either side
  var wordsOut = function (el) {
    var cs = getComputedStyle(el);
    var b = el.getBoundingClientRect();
    var l = b.left + parseFloat(cs.borderLeftWidth), r = b.right - parseFloat(cs.borderRightWidth);
    var out = -Infinity;
    var walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (var n = walk.nextNode(); n; n = walk.nextNode()) {
      if (!n.nodeValue.trim() || !shown(n.parentElement)) { continue; }
      var range = document.createRange();
      range.selectNodeContents(n);
      Array.prototype.forEach.call(range.getClientRects(), function (q) { if (q.width > 0) { out = Math.max(out, q.right - r, l - q.left); } });
    }
    return isFinite(out) ? +out.toFixed(2) : null;
  };
  // how far the boxes of el's own parts in its flow (its descendants, but for one placed absolutely and what it holds: LINK's
  // lamp stands 26.5 px left of its screen by design) run past its padding box at either side (a gauge holds no words: its
  // dial must stay inside)
  var partsOut = function (el) {
    var cs = getComputedStyle(el);
    var b = el.getBoundingClientRect();
    var l = b.left + parseFloat(cs.borderLeftWidth), r = b.right - parseFloat(cs.borderRightWidth);
    var out = -Infinity;
    var placed = function (d) {
      for (var n = d; n && n !== el; n = n.parentElement) { if (/absolute|fixed/.test(getComputedStyle(n).position)) { return true; } }
      return false;
    };
    Array.prototype.forEach.call(el.querySelectorAll("*"), function (d) {
      if (!shown(d) || placed(d)) { return; }
      Array.prototype.forEach.call(d.getClientRects(), function (q) { if (q.width > 0) { out = Math.max(out, q.right - r, l - q.left); } });
    });
    return isFinite(out) ? +out.toFixed(2) : null;
  };
  var cut = [], drawn = [];
  Array.prototype.forEach.call(bar.querySelectorAll("*"), function (el) {
    if (!(shown(el) && getComputedStyle(el).display !== "inline" && el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1)) { return; }
    var metal = metalOf(el);
    if (metal) { drawn.push({ at: name(el), kind: "wide", sw: el.scrollWidth, cw: el.clientWidth, drawn: metal.sel, words: wordsOut(el), parts: partsOut(el) }); }
    else { cut.push(name(el) + " " + el.scrollWidth + ">" + el.clientWidth); }
  });
  // the bar's own parts against its padding box's right edge, and the metal drawn in it
  var bcs = getComputedStyle(bar);
  var edge = bar.getBoundingClientRect().right - parseFloat(bcs.borderRightWidth);
  var parts = -Infinity, metal = null;
  var reachOf = function (el) {
    var m = metalOf(el);
    if (!m) { return; }
    var right = el.getBoundingClientRect().right - parseFloat(getComputedStyle(el).borderRightWidth);
    metal = Math.max(metal === null ? -Infinity : metal, right + m.reach - edge);
  };
  reachOf(bar);
  Array.prototype.forEach.call(bar.querySelectorAll("*"), function (el) {
    if (!shown(el)) { return; }
    Array.prototype.forEach.call(el.getClientRects(), function (q) { if (q.width > 0) { parts = Math.max(parts, q.right - edge); } });
    reachOf(el);
  });
  var allText = document.createTreeWalker(bar, NodeFilter.SHOW_TEXT);
  for (var t = allText.nextNode(); t; t = allText.nextNode()) {
    if (!t.nodeValue.trim() || !shown(t.parentElement)) { continue; }
    var tr = document.createRange();
    tr.selectNodeContents(t);
    Array.prototype.forEach.call(tr.getClientRects(), function (q) { if (q.width > 0) { parts = Math.max(parts, q.right - edge); } });
  }
  // the brand's own words (its text nodes) against the right-hand group's box, on the rows they share: a brand on a row of its
  // own (Starbase's Federation, under the bar) never meets the group
  var words = 0;
  var group = right ? right.getBoundingClientRect() : null;
  if (brand && group) {
    var range = document.createRange();
    range.selectNodeContents(brand);
    Array.prototype.forEach.call(range.getClientRects(), function (q) {
      if (q.width > 0 && q.bottom > group.top + 0.5 && q.top < group.bottom - 0.5) { words = Math.max(words, q.right); }
    });
  }
  var r = refresh ? refresh.getBoundingClientRect() : null;
  // the link's words: how many lines they take, and whether they stay inside the bar
  var text = document.getElementById("uplink-text");
  var tops = [], top = Infinity, bottom = -Infinity;
  if (text) {
    var lr = document.createRange();
    lr.selectNodeContents(text);
    Array.prototype.forEach.call(lr.getClientRects(), function (q) {
      if (q.width <= 0) { return; }
      if (!tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); }
      top = Math.min(top, q.top);
      bottom = Math.max(bottom, q.bottom);
    });
  }
  // #159: the product's name (the brand's own text nodes), its lines; and the link's lines against the box that holds them
  var nameTops = [];
  Array.prototype.forEach.call(brand ? brand.childNodes : [], function (n) {
    if (n.nodeType !== 3 || !n.nodeValue.trim()) { return; }
    var nr = document.createRange();
    nr.selectNodeContents(n);
    Array.prototype.forEach.call(nr.getClientRects(), function (q) {
      if (q.width > 0 && !nameTops.some(function (t) { return Math.abs(t - q.top) < 2; })) { nameTops.push(q.top); }
    });
  });
  var link = document.getElementById("uplink");
  var tall = text && tops.length ? text.getBoundingClientRect().height - link.getBoundingClientRect().height : null;
  var b = bar.getBoundingClientRect();
  return { vw: innerWidth, sw: bar.scrollWidth, cw: bar.clientWidth, refresh: r ? +r.right.toFixed(1) : null,
    ageShown: shown(age), healthShown: shown(document.querySelector(".nm-health [data-updated]")),
    link: text ? text.textContent : "", lines: tops.length, inBar: !tops.length || (top >= b.top - 0.5 && bottom <= b.bottom + 0.5), cut: cut,
    overlap: group && words ? +(words - group.left).toFixed(1) : null, drawn: drawn,
    parts: isFinite(parts) ? +parts.toFixed(2) : null, metal: metal === null ? null : +metal.toFixed(2),
    nameLines: nameTops.length, linkTall: tall === null ? null : +tall.toFixed(2) };
}

/* #167: each figure in #main that does not read as one (see the list at the top): a number tile's figure on more lines than one,
 * and a percent's sign too far from its figure, or on it. A figure still waiting for its report is not read. */
function figureFaults() {
  var far = 0.3;                         // of the figure's size: the widest today, French's "13 %" with its space, is .23
  var out = [];
  var box = function (node) { var r = document.createRange(); r.selectNodeContents(node); return r; };
  Array.prototype.forEach.call(document.querySelectorAll("#main .nm-stat-v:not(.is-text):not([data-pending])"), function (v) {
    var tops = [];
    Array.prototype.forEach.call(box(v).getClientRects(), function (r) {
      if (r.width > 0 && !tops.some(function (t) { return Math.abs(t - r.top) < r.height / 2; })) { tops.push(r.top); }
    });
    if (tops.length > 1) { out.push({ kind: "lines", text: v.textContent, size: parseFloat(getComputedStyle(v).fontSize), by: tops.length }); }
  });
  Array.prototype.forEach.call(document.querySelectorAll("#main .nm-big:not([data-pending]) > small"), function (s) {
    var figure = Array.prototype.filter.call(s.parentElement.childNodes, function (n) { return n.nodeType === 3 && /\d/.test(n.data); })[0];
    if (!figure || !s.getClientRects().length) { return; }
    var digits = /\d(?:.*\d)?/.exec(figure.data), r = document.createRange();
    r.setStart(figure, digits.index);
    r.setEnd(figure, digits.index + digits[0].length);
    var a = r.getBoundingClientRect(), b = box(s).getBoundingClientRect();
    var gap = Math.round((b.left > a.left ? b.left - a.right : a.left - b.right) * 10) / 10;
    var size = parseFloat(getComputedStyle(s.parentElement).fontSize);
    if (gap > size * far || gap < 0) { out.push({ kind: "sign", text: s.parentElement.textContent, size: size, by: gap }); }
  });
  return out;
}

/* Each chip in #main (.nm-chip, and .nm-pace > b where a look frames the verdict as a chip; #128: a limit card's word after its
 * title, Starbase's and Overseer's plate .nm-sev and the other looks' cap .nm-cap, each judged as a chip): where the ink of its
 * words sits against its border box, from the font's own metrics (a canvas's measureText at the chip's computed font), whether
 * the look draws a 1 px frame there (a border, or a ::before ring as Night City's), and how far the chip runs out of its card. */
function chips() {
  var canvas = document.createElement("canvas");
  var ctx = canvas.getContext("2d");
  var out = [];
  Array.prototype.forEach.call(document.querySelectorAll("#main .nm-chip, #main .nm-pace > b, #main .nm-card-t > :is(.nm-sev:not(.nm-sr), .nm-cap)"), function (el) {
    var cs = getComputedStyle(el);
    if (cs.display === "inline" || cs.display === "none" || !el.getClientRects().length || el.closest("[aria-hidden='true']")) { return; }
    var ring = getComputedStyle(el, "::before");
    var framed = parseFloat(cs.borderTopWidth) >= 1 || (ring.content !== "none" && ring.position === "absolute");
    var chip = el.classList.contains("nm-chip") || el.classList.contains("nm-sev") || el.classList.contains("nm-cap");
    if (!framed && !chip) { return; }          // a verdict the look sets as plain words
    for (var n = el; n && n.nodeType === 1; n = n.parentElement) {
      if (getComputedStyle(n).display === "none" || getComputedStyle(n).visibility === "hidden") { return; }
    }
    var text = (el.innerText || "").replace(/\s+/g, " ").trim();
    if (!text) { return; }
    var box = el.getBoundingClientRect();
    ctx.font = cs.fontStyle + " " + cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
    var m = ctx.measureText(text);
    var inkTop = Infinity, inkBottom = -Infinity, left = Infinity, right = -Infinity, tops = [];
    Array.prototype.forEach.call(el.childNodes, function (node) {
      if (node.nodeType !== 3 || !node.nodeValue.trim()) { return; }
      var range = document.createRange();
      range.selectNodeContents(node);
      Array.prototype.forEach.call(range.getClientRects(), function (q) {
        if (q.width <= 0) { return; }
        if (!tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); }
        // a text fragment's box is the font's ascent over its descent, centred on its line: the baseline sits at the box's
        // top plus the font's ascent
        var pad = (q.height - (m.fontBoundingBoxAscent + m.fontBoundingBoxDescent)) / 2;
        var baseline = q.top + pad + m.fontBoundingBoxAscent;
        inkTop = Math.min(inkTop, baseline - m.actualBoundingBoxAscent);
        inkBottom = Math.max(inkBottom, baseline + m.actualBoundingBoxDescent);
        left = Math.min(left, q.left);
        right = Math.max(right, q.right);
      });
    });
    if (!isFinite(inkTop)) { return; }
    var card = el.closest(".nm-card-in");
    var c = card ? card.getBoundingClientRect() : null;
    var host = el.closest("[data-card]");
    out.push({ at: (host ? host.getAttribute("data-card") + " " : "") + el.tagName.toLowerCase() + (el.classList.length ? "." + el.classList[0] : ""),
      text: text.slice(0, 60),
      top: +(inkTop - box.top).toFixed(2), bottom: +(box.bottom - inkBottom).toFixed(2), h: +box.height.toFixed(2), framed: framed,
      chip: chip, lines: tops.length,
      out: c ? +Math.max(box.right - c.right, c.left - box.left, 0).toFixed(1) : 0,
      wordsOut: c ? +Math.max(right - c.right, c.left - left, 0).toFixed(1) : 0 });
  });
  return out;
}

/* The width of each of Gates' colour buttons in Settings (gates.css, html[data-g-swatches] .nm-variants .nm-btn): their words
 * keep inside it, on two lines at most outside English (#100). */
var ACCENT_WIDTH = 86;
/* How many colour buttons Gates' Settings shows: System and its six colours (themes/gates.json's accents). A reading of Gates'
 * Settings with fewer, or none (gates.js draws them once its own /api/themes has come: data-g-swatches), judged nothing. */
var GATES_ACCENTS = 7;
/* The room a Settings row (.nm-row-set) leaves its words beside its control, at least, in px (#108). measure() reads words
 * against other words and their card, not against a list or a button: the Language row's list and button left its sentence
 * 64 px in English in a 1060 px window, and 11 px in French, where the words ran under the list. The narrowest of the other
 * rows is the quiet hours', 100 px in Spanish and in the pseudo-locale in a 720 px window. A row whose control is under its
 * words (.is-stack) has the card's width. */
var ROW_WORDS_MIN = 96;

/* #100: the form pages' controls that measure() cannot judge. Each list (a select), whose box is as wide as its widest choice
 * (the choices themselves are not laid out): how far it runs past its card's content box at the left and the right. In Gates
 * with its swatches, each colour button: its width, and how far its words' box (a range over its text, its swatch being a
 * ::before) runs past the button's, and on how many lines. swatches: whether gates.js had drawn them (data-g-swatches), so a
 * judge can tell a reading of no buttons from a page that has none (#100's review). Each row of settings (#108): the width of
 * its words' column (its first part), and how far the words (a range over their text) run past that column at a side. */
function formChecks() {
  var shown = function (el) {
    for (var n = el; n && n.nodeType === 1; n = n.parentElement) {
      var cs = getComputedStyle(n);
      if (cs.display === "none" || cs.visibility === "hidden") { return false; }
    }
    return el.getClientRects().length > 0;
  };
  var out = { selects: [], accents: [], swatches: document.documentElement.hasAttribute("data-g-swatches"), rows: [] };
  Array.prototype.forEach.call(document.querySelectorAll("#main .nm-row-set"), function (row) {
    var words = row.firstElementChild;
    if (!words || !shown(row)) { return; }
    var box = words.getBoundingClientRect();
    var range = document.createRange();
    range.selectNodeContents(words);
    var past = 0;
    Array.prototype.forEach.call(range.getClientRects(), function (q) {
      if (q.width > 0) { past = Math.max(past, q.right - box.right, box.left - q.left); }
    });
    out.rows.push({ name: (words.querySelector(".t") || words).textContent.slice(0, 40), width: +box.width.toFixed(1),
      out: +past.toFixed(1), stack: row.classList.contains("is-stack") });
  });
  Array.prototype.forEach.call(document.querySelectorAll("#main select"), function (select) {
    var card = select.closest(".nm-card-in");
    if (!card || !shown(select)) { return; }
    var cb = card.getBoundingClientRect();
    var cs = getComputedStyle(card);
    var left = cb.left + parseFloat(cs.paddingLeft) + parseFloat(cs.borderLeftWidth);
    var right = cb.right - parseFloat(cs.paddingRight) - parseFloat(cs.borderRightWidth);
    var r = select.getBoundingClientRect();
    out.selects.push({ key: select.getAttribute("data-key") || select.id, left: +(left - r.left).toFixed(1), right: +(r.right - right).toFixed(1),
      w: +r.width.toFixed(1) });
  });
  if (out.swatches) {
    Array.prototype.forEach.call(document.querySelectorAll("#set-accents .nm-btn"), function (button) {
      if (!shown(button)) { return; }
      var b = button.getBoundingClientRect();
      var range = document.createRange();
      range.selectNodeContents(button);
      var tops = [], left = Infinity, right = -Infinity, top = Infinity, bottom = -Infinity;
      Array.prototype.forEach.call(range.getClientRects(), function (q) {
        if (q.width <= 0) { return; }
        if (!tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); }
        left = Math.min(left, q.left); right = Math.max(right, q.right); top = Math.min(top, q.top); bottom = Math.max(bottom, q.bottom);
      });
      out.accents.push({ accent: button.getAttribute("data-accent"), text: button.textContent, width: +b.width.toFixed(2),
        out: isFinite(left) ? +Math.max(b.left - left, right - b.right, b.top - top, bottom - b.bottom, 0).toFixed(1) : 0, lines: tops.length });
    });
  }
  return out;
}

/* How far a chart's text may run past its chart or its card, or over another text, in px (#99's decision 1). Across, each
 * text is judged by its advance box: its x, its text-anchor and its advance width (getComputedTextLength, letter spacing
 * included), through the svg's scale: the box charts.js lays its text out by. Not the client rect, which Chromium rounds out
 * to whole px (a label at x = 0 reads 1 px past its svg). Up and down, by its ink (the font's own measure of the glyphs as
 * shown, in their case) against its card's content box: a chart's svg lets its text out (overflow: visible), and a line
 * chart's forecast label sits on the chart's top edge by design, its glyph cells 1 px above the svg in English. English at
 * 12245c9, before #99, drew no text past this in any look at 1200 x 780, 1060 x 640 or 720 x 480 on any page with a chart,
 * in any scenario: across, its farthest end at its svg's edge (0 to 0.02 px), its ink at least 2 px inside its card, and no
 * two texts of a chart touching (their glyph cells). */
var CHART_TOLERANCE = 0.5;

/* Each text of each chart in #main that runs past its svg or its card's content box at a side (its advance box), past its
 * card's content box at the top or the bottom (its ink), or over another text of the same chart (advance boxes across,
 * glyph cells up and down), by more than tol (CHART_TOLERANCE, which a caller that hands this function alone to the page
 * passes): [{chart, card, text, kind: "svg" | "card" | "overlap", by}]. A chart that is not shown is left out. */
function chartText(tol) {
  var TOL = typeof tol === "number" ? tol : CHART_TOLERANCE;
  var out = [];
  Array.prototype.forEach.call(document.querySelectorAll("#main svg.mon-chart"), function (svg) {
    if (!svg.getClientRects().length || svg.closest("[aria-hidden='true']")) { return; }
    var sb = svg.getBoundingClientRect();
    var vb = svg.viewBox && svg.viewBox.baseVal;
    var scale = vb && vb.width ? sb.width / vb.width : 1;
    var cardIn = svg.closest(".nm-card-in");
    var host = svg.closest("[data-card], [data-limit]");
    var name = String(svg.getAttribute("class") || "").replace(/\bmon-chart\b/, "").trim();
    var where = host ? (host.getAttribute("data-card") || host.getAttribute("data-limit")) : null;
    var inner = sb;
    if (cardIn) {
      var cb = cardIn.getBoundingClientRect();
      var cs = getComputedStyle(cardIn);
      inner = { left: cb.left + parseFloat(cs.paddingLeft) + parseFloat(cs.borderLeftWidth),
        right: cb.right - parseFloat(cs.paddingRight) - parseFloat(cs.borderRightWidth),
        top: cb.top + parseFloat(cs.paddingTop) + parseFloat(cs.borderTopWidth),
        bottom: cb.bottom - parseFloat(cs.paddingBottom) - parseFloat(cs.borderBottomWidth) };
    }
    var ink = document.createElement("canvas").getContext("2d");
    var boxes = [];
    Array.prototype.forEach.call(svg.querySelectorAll("text"), function (t) {
      var words = t.textContent;
      if (!words.trim()) { return; }
      var ts = getComputedStyle(t);
      var len = t.getComputedTextLength();
      var x = parseFloat(t.getAttribute("x") || "0");
      var y = parseFloat(t.getAttribute("y") || "0");
      var anchor = ts.textAnchor;
      var left = x - (anchor === "end" ? len : anchor === "middle" ? len / 2 : 0);
      var bb = t.getBBox();
      var b = { left: sb.left + left * scale, right: sb.left + (left + len) * scale, top: sb.top + bb.y * scale,
        bottom: sb.top + (bb.y + bb.height) * scale };
      // the glyphs' ink up and down from the baseline (y), in the case the text is shown in
      ink.font = ts.fontStyle + " " + ts.fontWeight + " " + ts.fontSize + " " + ts.fontFamily;
      var m = ink.measureText(ts.textTransform === "uppercase" ? words.toUpperCase() : ts.textTransform === "lowercase" ? words.toLowerCase() : words);
      var top = sb.top + (y - m.actualBoundingBoxAscent) * scale;
      var bottom = sb.top + (y + m.actualBoundingBoxDescent) * scale;
      var past = Math.max(sb.left - b.left, b.right - sb.right);
      if (past > TOL) { out.push({ chart: name, card: where, text: words, kind: "svg", by: +past.toFixed(1) }); }
      var off = Math.max(inner.left - b.left, b.right - inner.right, cardIn ? inner.top - top : 0, cardIn ? bottom - inner.bottom : 0);
      if (off > TOL) { out.push({ chart: name, card: where, text: words, kind: "card", by: +off.toFixed(1) }); }
      boxes.push([words, b]);
    });
    for (var i = 0; i < boxes.length; i++) {
      for (var j = i + 1; j < boxes.length; j++) {
        var a = boxes[i][1], c = boxes[j][1];
        var x = Math.min(a.right, c.right) - Math.max(a.left, c.left);
        var y = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top);
        if (x > TOL && y > TOL) {
          out.push({ chart: name, card: where, text: boxes[i][0] + " / " + boxes[j][0], kind: "overlap", by: [+x.toFixed(1), +y.toFixed(1)] });
        }
      }
    }
  });
  return out;
}

/* Each chart in #main as drawn (not one that is hidden): its card (data-card, or a limit card's data-limit), its class, its
 * name (aria-label), its height (viewBox) and its texts, each [text, x, y, class] as charts.js wrote them. */
function chartLabels() {
  return Array.prototype.filter.call(document.querySelectorAll("#main svg.mon-chart"), function (svg) {
    return svg.getClientRects().length > 0;
  }).map(function (svg) {
    var host = svg.closest("[data-card], [data-limit]");
    var vb = svg.viewBox && svg.viewBox.baseVal;
    return { card: host ? (host.getAttribute("data-card") || host.getAttribute("data-limit")) : null,
      chart: String(svg.getAttribute("class") || "").replace(/\bmon-chart\b/, "").trim(), label: svg.getAttribute("aria-label"),
      h: vb ? vb.height : null,
      texts: Array.prototype.filter.call(svg.querySelectorAll("text"), function (t) { return !!t.textContent.trim(); }).map(function (t) {
        return [t.textContent, t.getAttribute("x"), t.getAttribute("y"), t.getAttribute("class")];
      }) };
  });
}

/* The first meter on the page with each of its labels replaced by text (a label far longer than a translation should be),
 * read, and put back: each bar's left edge and width, the meter's right edge against its card's, and each label's scroll
 * width against its width. Outside English the bar keeps BAR_FLOOR and both bars start at the same x however long the
 * label (#98's owner question 1). */
function meterStress(text) {
  var meter = document.querySelector("#main .nm-meter");
  if (!meter) { return null; }
  var labels = Array.prototype.slice.call(meter.querySelectorAll(".nm-mrow .k"));
  var kept = labels.map(function (k) { return k.textContent; });
  labels.forEach(function (k) { k.textContent = text; });
  var card = meter.closest(".nm-card-in");
  var out = {
    bars: Array.prototype.map.call(meter.querySelectorAll(".nm-cells"), function (c) {
      var r = c.getBoundingClientRect();
      return { left: +r.left.toFixed(2), width: +r.width.toFixed(2) };
    }),
    right: +meter.getBoundingClientRect().right.toFixed(1), card: card ? +card.getBoundingClientRect().right.toFixed(1) : null,
    labels: labels.map(function (k) { return { sw: k.scrollWidth, cw: k.clientWidth }; })
  };
  labels.forEach(function (k, i) { k.textContent = kept[i]; });
  return out;
}

/* The burn card's chip with one word longer than its room beside the title but no wider than the card (#98's second review),
 * read, and put back: outside English the card's title row wraps, so the chip moves to a line of its own below its title
 * (its top past the title's middle: a look's line boxes may overlap by a px or two), the title keeps its lines and the chip
 * stays inside the card. The word is capitals of the chip's own font, one more at a time until the chip is wider than the
 * room beside the title; null without the card, skipped where the card has no room for it. */
function burnStress() {
  var row = document.querySelector("#main #burn .nm-card-t");
  var chip = row && row.querySelector(":scope > .nm-chip");
  var title = row && row.querySelector(":scope > .nm-ttl");
  var card = row && row.closest(".nm-card-in");
  if (!chip || !title || !card || !chip.getClientRects().length) { return null; }
  var inner = function (el) {
    var b = el.getBoundingClientRect();
    var s = getComputedStyle(el);
    return { left: b.left + parseFloat(s.paddingLeft) + parseFloat(s.borderLeftWidth), right: b.right - parseFloat(s.paddingRight) - parseFloat(s.borderRightWidth) };
  };
  var lines = function (el) {
    var range = document.createRange();
    range.selectNodeContents(el);
    var tops = [];
    Array.prototype.forEach.call(range.getClientRects(), function (q) { if (q.width > 0 && !tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); } });
    return tops.length;
  };
  var cs = getComputedStyle(chip);
  var ctx = document.createElement("canvas").getContext("2d");
  ctx.font = cs.fontStyle + " " + cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
  var each = ctx.measureText("ABCDEFGHIJKLMNOPQRSTUVWXYZ").width / 26 + (parseFloat(cs.letterSpacing) || 0);
  var frame = chip.offsetWidth - chip.clientWidth + parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight);
  var beside = inner(row).right - title.getBoundingClientRect().right - (parseFloat(getComputedStyle(row).columnGap) || 0);
  var room = beside - frame;
  var box = inner(card);
  var most = Math.floor((box.right - box.left - frame) / each) - 1;
  var kept = chip.innerHTML;
  var before = lines(title);
  // the word grows a capital at a time from the room's estimate until the chip is wider than the room beside the title
  var count = Math.max(1, Math.floor(room / each) + 1);
  for (; count <= most; count++) {
    chip.textContent = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".repeat(8).slice(0, count);
    if (chip.getBoundingClientRect().width > beside + 0.5) { break; }
  }
  if (count > most) {
    chip.innerHTML = kept;
    return { skipped: true, room: +room.toFixed(1) };
  }
  var t = title.getBoundingClientRect();
  var c = chip.getBoundingClientRect();
  var out = { count: count, room: +room.toFixed(1), below: c.top >= (t.top + t.bottom) / 2, lines: lines(title), before: before,
    right: +c.right.toFixed(1), card: +card.getBoundingClientRect().right.toFixed(1) };
  chip.innerHTML = kept;
  return out;
}

/* The first nav tab with its label written long enough to take two lines (#98's second review: one word at a time is added
 * until it wraps), read, and put back: outside English its words stay inside the tab, which grows where its look lets it. */
function navStress() {
  var a = Array.prototype.filter.call(document.querySelectorAll(".nm-menu a"), function (x) { return x.getClientRects().length > 0; })[0];
  var span = a && a.querySelector("span");
  if (!span) { return null; }
  var words = function () {
    var range = document.createRange();
    range.selectNodeContents(span);
    var tops = [], top = Infinity, bottom = -Infinity;
    Array.prototype.forEach.call(range.getClientRects(), function (q) {
      if (q.width <= 0) { return; }
      if (!tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); }
      top = Math.min(top, q.top);
      bottom = Math.max(bottom, q.bottom);
    });
    return { lines: tops.length, top: top, bottom: bottom };
  };
  var kept = span.textContent;
  var text = kept;
  for (var i = 0; i < 40 && words().lines < 2; i++) {
    text += " Mxw";
    span.textContent = text;
  }
  var w = words();
  var tab = a.getBoundingClientRect();
  var out = { text: text, lines: w.lines, top: +(w.top - tab.top).toFixed(1), bottom: +(tab.bottom - w.bottom).toFixed(1), h: +tab.height.toFixed(1),
    min: parseFloat(getComputedStyle(a).minHeight) || 0 };
  span.textContent = kept;
  return out;
}

/* #155: each shown nav tab, the open one (the page's own, a.on) marked: how far its words' element (its border box, and past
 * its right edge what it holds that has no room in it: Dominion's open tab's wings stand in it beside the words, and it is held
 * to the tab, so wings that did not give way would run out of it, scrollWidth over clientWidth) and the words' own runs reach
 * past the tab's content box on the left and on the right (px; past it when more than 0), and on how many lines the words stand. The stand-in's tabs
 * step opens each page's tab in every language and fails a tab word, or its wings, past its tab. */
function navTabs() {
  var out = [];
  var r1 = function (v) { return Math.round(v * 10) / 10; };
  Array.prototype.forEach.call(document.querySelectorAll(".nm-menu a"), function (a) {
    var span = a.querySelector("span");
    if (!span || !a.getClientRects().length || getComputedStyle(a).display === "none") { return; }
    var b = a.getBoundingClientRect(), cs = getComputedStyle(a);
    var left = b.left + parseFloat(cs.borderLeftWidth) + parseFloat(cs.paddingLeft);
    var right = b.right - parseFloat(cs.borderRightWidth) - parseFloat(cs.paddingRight);
    var s = span.getBoundingClientRect();
    var spill = span.clientWidth ? span.scrollWidth - span.clientWidth : 0;     // two whole numbers: 1 px of it may be rounding
    if (spill <= 1) { spill = 0; }
    var range = document.createRange();
    range.selectNodeContents(span);
    var wl = Infinity, wr = -Infinity, tops = [];
    Array.prototype.forEach.call(range.getClientRects(), function (q) {
      if (q.width <= 0) { return; }
      wl = Math.min(wl, q.left);
      wr = Math.max(wr, q.right);
      if (!tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); }
    });
    out.push({ page: a.getAttribute("data-page"), on: a.classList.contains("on"), text: span.textContent,
      box: [r1(left - s.left), r1(s.right + spill - right)], words: tops.length ? [r1(left - wl), r1(wr - right)] : [0, 0], lines: tops.length });
  });
  return out;
}

/* #158: the UPDATED row at the end of the tabs, which only a look whose narrow header has no room for the data age draws (its
 * tabs then stand in the nav's own row: .nm-menu's display is contents): the box's width (w), the nav's height (nav), the words'
 * lines, how far they run past the box (past), how far the box ends from the nav's content edge (end), how far it covers a
 * tab (over), the room after the last tab in its row (room) and whether the box stands in that row (shares). Null elsewhere. */
function navAge() {
  var nav = document.querySelector(".nm-nav"), menu = document.querySelector(".nm-menu"), box = document.querySelector(".nm-health");
  var words = box && box.querySelector("[data-updated]"), row = words && words.closest(".nm-kv");
  if (!nav || !menu || !row || !row.getClientRects().length || getComputedStyle(menu).display !== "contents") { return null; }
  var r1 = function (v) { return Math.round(v * 10) / 10; };
  var ns = getComputedStyle(nav), n = nav.getBoundingClientRect(), b = box.getBoundingClientRect();
  var edge = n.right - (parseFloat(ns.borderRightWidth) || 0) - (parseFloat(ns.paddingRight) || 0);
  var range = document.createRange(), past = 0, tops = [];
  range.selectNodeContents(row);
  Array.prototype.forEach.call(range.getClientRects(), function (q) {
    if (q.width <= 0) { return; }
    past = Math.max(past, b.left - q.left, q.right - b.right, q.right - edge);
    var mid = (q.top + q.bottom) / 2;
    if (!tops.some(function (t) { return Math.abs(t - mid) < 6; })) { tops.push(mid); }
  });
  var over = 0, items = menu.querySelectorAll("li"), last = items[items.length - 1].getBoundingClientRect();
  Array.prototype.forEach.call(menu.querySelectorAll("a"), function (a) {
    var t = a.getBoundingClientRect();
    over = Math.max(over, Math.min(Math.min(t.right, b.right) - Math.max(t.left, b.left), Math.min(t.bottom, b.bottom) - Math.max(t.top, b.top)));
  });
  var mid = (b.top + b.bottom) / 2;
  return { text: words.textContent, w: r1(b.width), nav: r1(n.height), lines: tops.length, past: r1(past), end: r1(edge - b.right), over: r1(over),
    room: r1(edge - last.right - (parseFloat(ns.columnGap) || 0)), shares: mid > last.top && mid < last.bottom };
}

/* The first limit card's sentences on the page (its pace line, its verdict, its forecast) each written as one word far longer
 * than any line (#98's second review: a word longer than its line breaks), read, and put back: how far each one's words run
 * past the card at either side. */
function sentenceStress(word) {
  var pace = document.querySelector("#main .nm-grid > [data-limit] .nm-pace");
  var card = pace && pace.closest(".nm-card-in");
  if (!card) { return null; }
  var parts = [["pace line", pace.querySelector(":scope > span:first-child")], ["verdict", pace.querySelector(":scope > b")],
    ["forecast", pace.querySelector(":scope > .fc")]].filter(function (p) { return p[1]; });
  var kept = parts.map(function (p) { return p[1].innerHTML; });
  parts.forEach(function (p) { p[1].textContent = word; });
  var c = card.getBoundingClientRect();
  var out = parts.map(function (p) {
    var range = document.createRange();
    range.selectNodeContents(p[1]);
    var left = Infinity, right = -Infinity;
    Array.prototype.forEach.call(range.getClientRects(), function (q) { if (q.width > 0) { left = Math.min(left, q.left); right = Math.max(right, q.right); } });
    return { part: p[0], out: isFinite(left) ? +Math.max(right - c.right, c.left - left, 0).toFixed(1) : 0 };
  });
  parts.forEach(function (p, i) { p[1].innerHTML = kept[i]; });
  return out;
}

/* #102: one word of 160 letters, longer than any guard box's line holds at any of the three windows in any look (night_city's
 * holds 150 at 1200 x 780, gates' 92 at 720 x 480; headless Chromium), and than the pseudo-locale's pad of a 250-letter line. */
var GUARD_WORD = "AbcdefghijklmnopqrstuvwxyzAbcdefghijklmnopqrstuvwxyzAbcdefghijklmnopqrstuvwxyzAbcdefghijklmnopqrstuvwxyzAbcdefghijklmnopqrstuvwxyzAbcdefghijklmnopqrstuvwxyzAbcd";

/* #102: Settings' guard card with each of its boxes (its notes, .nm-callout, and its refusals, .nm-error, where Python's setup
 * lines show) written as one word far longer than a line, read, and put back (#98's rule: a word longer than its line breaks):
 * how far each one's words run past the box and past the card, at either side, and how many lines they take (more than one: the
 * word broke). A kind of box the card shows none of gets one of its own at the end of #guard-setup for the reading, taken out
 * after. null: no guard card. */
function guardStress(word) {
  var card = document.querySelector('#main section[data-card="guard"] .nm-card-in');
  var setup = card && card.querySelector("#guard-setup");
  if (!setup) { return null; }
  var made = [];
  ["nm-callout", "nm-error"].forEach(function (cls) {
    if (!card.querySelector("." + cls)) {
      var el = document.createElement(cls === "nm-error" ? "p" : "div");
      el.className = cls;
      setup.appendChild(el);
      made.push(el);
    }
  });
  var boxes = Array.prototype.slice.call(card.querySelectorAll(".nm-callout, .nm-error"));
  var kept = boxes.map(function (b) { return b.innerHTML; });
  boxes.forEach(function (b) { b.textContent = word; });
  var c = card.getBoundingClientRect();
  var out = boxes.map(function (b) {
    var range = document.createRange();
    range.selectNodeContents(b);
    var left = Infinity, right = -Infinity, tops = [];
    Array.prototype.forEach.call(range.getClientRects(), function (q) {
      if (q.width > 0) {
        left = Math.min(left, q.left);
        right = Math.max(right, q.right);
        if (!tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); }
      }
    });
    var r = b.getBoundingClientRect();
    var past = function (box) { return isFinite(left) ? +Math.max(right - box.right, box.left - left, 0).toFixed(1) : 0; };
    return { box: b.classList.contains("nm-error") ? "error" : "callout", made: made.indexOf(b) >= 0, out: past(r), card: past(c),
      lines: tops.length };
  });
  boxes.forEach(function (b, i) { b.innerHTML = kept[i]; });
  made.forEach(function (el) { el.parentNode.removeChild(el); });
  return out;
}

/* #122: how many digits odometer(ODO_STRESS) puts before History's total for its second reading (stress): the dev server's
 * total has 11. */
var ODO_STRESS = 2;

/* #122: a total of ODO_LONG[0] digits or more sits above the comparison in a page up to ODO_LONG[1] px wide, as in a narrow
 * window (each look's sheet): beside it the comparison would have too little room. */
var ODO_LONG = [13, 1100];

/* #112: the widest tight figure each language's base tag writes in the cost card's boxes, as CLDR 47 writes it: what
 * fmtUsdTile writes at $99,949 (fr-FR, es-ES), and Turkish's at $99,940,000 (tr-TR; CLDR 48 puts its "$" first).
 * costStress writes the widest of them outside English; the cost step fails where the browser writes otherwise. */
var COST_WIDEST = { fr: "99,9\u00a0k$", es: "99,9\u00a0mil$", tr: "99,9\u00a0Mn$" };

/* #112: how many more digits costStress(["widest", COST_EXTRA]) writes before the tile figures' first digit: a figure longer
 * than any real one, so a look whose real figures always fit (Gates) is seen to stack at the narrowest two-column window. */
var COST_EXTRA = 2;

/* #122: History's odometer row as drawn, or null on a page without one. Boxes in CSS px, to 0.01:
 *   narrow, stacked  the window is in the narrow layout (max-width: 1000px); the comparison sits below the odometer
 *   pending          the odometer is the placeholder, before History's report lands
 *   n, chars         the odometer's digits, and its parts with the group signs
 *   box, digits      the odometer's [left, top, width, height]; the width of its digits' run; past: how far the run
 *                    passes the box
 *   over             how far a digit or group sign lies across a line of the comparison's words (0: none)
 *   cols             the row's computed columns
 *   cmp              the comparison's [left, top, width, height]; pad, border: its left padding and border; shadow: a box
 *                    shadow draws its divider; cmpPast: how far its widest line runs past its content box's right edge
 *                    (negative: room left); cmpLines: the lines of its figure, unit and sentence (null: none)
 *   facts            the odometer's facts under it [top, height], and the lines they take
 *   rowH, card       the row's height; the odometer card's [top, height]
 * With extra > 0, stress: the same reading with extra digits put before the total (and the group signs a total that long
 * has), then taken out. With [extra, true] each reading is taken with the comparison's figure written as the longest a total
 * of its digits gives (figure: the text; put back after): the britannica comparison's, the total over 58,700,000
 * (usage_monitor/data/analytics.py), rounded as compareFigure rounds it and written in the page's own number format (11 digits
 * "1,704", 12 "17,036", 13 "170,358"; Spanish groups from five digits: "1704"), or where a page has none (a made-up row)
 * grouped with the odometer's own sign; its unit keeps the form the page gave it (the dev server's figure takes the same
 * plural form in every language the page is built for). */
function odometer(extra) {
  var long = Array.isArray(extra) && extra[1] === true;
  extra = Array.isArray(extra) ? extra[0] : extra;
  var row = document.querySelector("#main .nm-odo-row");
  var odo = row && row.querySelector(".nm-odo");
  var cmp = row && row.querySelector(".nm-compare");
  if (!odo || !cmp || !odo.children.length) { return null; }
  var px = function (v) { return Math.round(v * 100) / 100; };
  // each line of an element's words, as high as its line box (a big figure at a short line height overhangs it, by design)
  var lineRects = function (el) {
    var lh = parseFloat(getComputedStyle(el).lineHeight);
    var range = document.createRange();
    range.selectNodeContents(el);
    return Array.prototype.filter.call(range.getClientRects(), function (q) { return q.width > 0 && q.height > 0; }).map(function (q) {
      var trim = lh > 0 && q.height > lh ? (q.height - lh) / 2 : 0;
      return { left: q.left, right: q.right, top: q.top + trim, bottom: q.bottom - trim };
    });
  };
  var lines = function (el) {
    if (!el) { return null; }
    var tops = [];
    lineRects(el).forEach(function (q) { if (!tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); } });
    return tops.length;
  };
  // the rows of the facts (each fact a box of its own in a wrapping row)
  var factLines = function (el) {
    var tops = [];
    Array.prototype.forEach.call(el.children, function (s) {
      var top = s.getBoundingClientRect().top;
      if (!tops.some(function (t) { return Math.abs(t - top) < 2; })) { tops.push(top); }
    });
    return tops.length;
  };
  var read = function () {
    var parts = Array.prototype.slice.call(odo.children);
    var box = odo.getBoundingClientRect();
    var first = parts[0].getBoundingClientRect();
    var last = parts[parts.length - 1].getBoundingClientRect();
    var c = cmp.getBoundingClientRect();
    var cs = getComputedStyle(cmp);
    var inRight = c.left + cmp.clientLeft + cmp.clientWidth - parseFloat(cs.paddingRight);
    var over = 0, cmpPast = null;
    cmp.querySelectorAll(".nm-cmp-n, .nm-cmp-u, .nm-cmp-t, .nm-empty").forEach(function (el) {
      lineRects(el).forEach(function (q) {
        cmpPast = cmpPast === null ? q.right - inRight : Math.max(cmpPast, q.right - inRight);
        parts.forEach(function (p) {
          var r = p.getBoundingClientRect();
          var x = Math.min(r.right, q.right) - Math.max(r.left, q.left);
          var y = Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top);
          if (x > 0 && y > 0) { over = Math.max(over, x); }
        });
      });
    });
    var card = row.closest(".nm-card");
    var k = card ? card.getBoundingClientRect() : null;
    var facts = row.querySelector(".nm-odo-facts");
    var f = facts ? facts.getBoundingClientRect() : null;
    var one = function (sel) { return lines(cmp.querySelector(sel)); };
    // #164: the room between a group sign's own ink and the digits' boxes beside it, the least of them all (a space has no ink)
    var signs = null, pen = document.createElement("canvas").getContext("2d");
    Array.prototype.forEach.call(odo.querySelectorAll(".nm-od-sep"), function (s) {
      if (!s.textContent.trim() || !s.previousElementSibling || !s.nextElementSibling) { return; }
      var words = document.createRange(), look = getComputedStyle(s);
      words.selectNodeContents(s);
      pen.font = look.fontStyle + " " + look.fontWeight + " " + look.fontSize + " " + look.fontFamily;
      var ink = pen.measureText(s.textContent), at = words.getBoundingClientRect().left;
      var room = Math.min(at - ink.actualBoundingBoxLeft - s.previousElementSibling.getBoundingClientRect().right,
        s.nextElementSibling.getBoundingClientRect().left - at - ink.actualBoundingBoxRight);
      signs = signs === null ? room : Math.min(signs, room);
    });
    return {
      narrow: window.matchMedia("(max-width: 1000px)").matches, stacked: !(c.top < box.bottom && c.bottom > box.top),
      pending: odo.hasAttribute("data-pending"), n: odo.querySelectorAll(".nm-od-d").length, chars: parts.length,
      box: [px(box.left), px(box.top), px(box.width), px(box.height)], digits: px(last.right - first.left),
      past: px(last.right - box.right), over: px(over), signs: signs === null ? null : px(signs),
      cols: getComputedStyle(row).gridTemplateColumns, cmp: [px(c.left), px(c.top), px(c.width), px(c.height)],
      pad: parseFloat(cs.paddingLeft), border: parseFloat(cs.borderLeftWidth), shadow: cs.boxShadow !== "none",
      cmpPast: cmpPast === null ? null : px(cmpPast), cmpLines: [one(".nm-cmp-n"), one(".nm-cmp-u"), one(".nm-cmp-t")],
      facts: f ? [px(f.top), px(f.height), factLines(facts)] : null,
      rowH: px(row.getBoundingClientRect().height), card: k ? [px(k.top), px(k.height)] : null
    };
  };
  var fig = long ? cmp.querySelector(".nm-cmp-n") : null;
  var kept = fig ? fig.textContent : null;
  var longest = function () {
    if (!fig) { return read(); }
    var sign = odo.querySelector(".nm-od-sep");
    var most = String(Math.round((Math.pow(10, odo.querySelectorAll(".nm-od-d").length) - 1) / 58700000));
    var formats = window.MonitorFormats && window.MonitorFormats.active ? window.MonitorFormats.active() : null;
    fig.textContent = formats ? formats.number(Number(most)) : sign ? most.replace(/\B(?=(\d{3})+(?!\d))/g, sign.textContent) : most;
    var r;
    try { r = read(); r.figure = fig.textContent; } finally { fig.textContent = kept; }
    return r;
  };
  var out = longest();
  if (extra > 0) {
    // digits before the first, and a group sign before them wherever the leading group is full (threes; none without signs)
    var digit = odo.querySelector(".nm-od-d");
    var sign = odo.querySelector(".nm-od-sep");
    var lead = 0;
    while (lead < odo.children.length && !odo.children[lead].classList.contains("nm-od-sep")) { lead += 1; }
    var added = [];
    for (var i = 0; i < extra; i++) {
      if (sign && lead === 3) { added.push(odo.insertBefore(sign.cloneNode(true), odo.firstChild)); lead = 0; }
      added.push(odo.insertBefore(digit.cloneNode(true), odo.firstChild));
      lead += 1;
    }
    try { out.stress = longest(); } finally { added.forEach(function (el) { el.parentNode.removeChild(el); }); }
  }
  return out;
}

/* #124: the sidebar (.nm-nav) as drawn, or null without one. Boxes [left, top, width, height] in CSS px, to 0.01, read with
 * the sidebar scrolled to its start:
 *   dir            its flex direction (column beside the page; row in the narrow layout)
 *   w, cw, sw      its width, its client width and its scroll width; ch, sh: its client and scroll heights
 *   bar, hbar      the room its vertical and its horizontal scrollbar take (0: none shows, or a browser's scrollbars take
 *                  no room)
 *   end            scrolled to its end, how far the last block it shows ends below its client box (negative: inside);
 *                  scrolled back after
 *   lines          the most lines a tab's words take
 *   tabs           each tab: its box (a), its item's (li), the lines its words take and the room they leave (room: from
 *                  their right end to the tab's padding; negative: into it)
 *   blocks         its heading (.nm-kick), the health box, the colour picker (.nm-phos) and night_city's decoration
 *                  (.nc-deco): each one's box, or null where it is not shown */
function sidebar() {
  var nav = document.querySelector(".nm-nav");
  if (!nav) { return null; }
  var px = function (v) { return Math.round(v * 100) / 100; };
  var box = function (el) { var b = el.getBoundingClientRect(); return [px(b.left), px(b.top), px(b.width), px(b.height)]; };
  var shown = function (el) { return !!el && el.getClientRects().length > 0; };
  var lines = function (el) {
    var range = document.createRange();
    range.selectNodeContents(el);
    var tops = [];
    Array.prototype.forEach.call(range.getClientRects(), function (q) {
      if (q.width > 0 && !tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); }
    });
    return tops.length;
  };
  var cs = getComputedStyle(nav);
  var side = function (a, b) { return (parseFloat(cs[a]) || 0) + (parseFloat(cs[b]) || 0); };
  var kept = [nav.scrollTop, nav.scrollLeft];
  nav.scrollTop = 0;
  nav.scrollLeft = 0;
  var tabs = Array.prototype.map.call(nav.querySelectorAll(".nm-menu a"), function (a) {
    var words = a.querySelector("span") || a;
    var range = document.createRange();
    range.selectNodeContents(words);
    var right = Math.max.apply(null, Array.prototype.map.call(range.getClientRects(), function (q) { return q.right; }).concat([-1e9]));
    var acs = getComputedStyle(a);
    var inner = a.getBoundingClientRect().right - parseFloat(acs.paddingRight) - parseFloat(acs.borderRightWidth);
    return { a: box(a), li: box(a.parentElement), lines: lines(words), room: px(inner - right) };
  });
  var blocks = [":scope > .nm-kick", ":scope > .nm-health", ":scope > .nm-phos", ":scope > .nc-deco"].map(function (sel) {
    var el = nav.querySelector(sel);
    return shown(el) ? box(el) : null;
  });
  var out = { dir: cs.flexDirection, w: px(nav.getBoundingClientRect().width), cw: nav.clientWidth, sw: nav.scrollWidth,
    ch: nav.clientHeight, sh: nav.scrollHeight, bar: nav.offsetWidth - nav.clientWidth - side("borderLeftWidth", "borderRightWidth"),
    hbar: nav.offsetHeight - nav.clientHeight - side("borderTopWidth", "borderBottomWidth"), end: null,
    lines: Math.max.apply(null, tabs.map(function (x) { return x.lines; }).concat([0])), tabs: tabs, blocks: blocks };
  nav.scrollTop = nav.scrollHeight;
  var kids = Array.prototype.filter.call(nav.children, shown);
  if (kids.length) {
    var r = nav.getBoundingClientRect();
    out.end = px(kids[kids.length - 1].getBoundingClientRect().bottom - (r.top + nav.clientTop + nav.clientHeight));
  }
  nav.scrollTop = kept[0];
  nav.scrollLeft = kept[1];
  return out;
}

/* #112: the Overview's cost card as laid out, or null on a page without one. Px from the card's top left, to 0.1; a box or
 * a text is [left, top, width, height] (a text: the union of its lines' rects):
 *   vw, vh, lang     the window's inner size and the page's language
 *   n, heroPx        the big figure's --n (the length the markup gives it) and its font size
 *   costL            [left, right] of the cost column's content box (.nm-cost-l)
 *   hero             the big figure's text
 *   multiple, plan   the plan block's multiple (.nm-big.m) and its lines (.nm-facts) as texts; null without a plan block
 *   planMin          the plan block's least width: its multiple or the longest word of its lines, whichever is wider
 *   planUnder        the plan block's top is under the big figure's bottom (their boxes)
 *   heroBox, planBox the big figure's and the plan block's own boxes (#112, stage b: a text's box can reach past its element's
 *                    where the line is lower than the font's, so the plan block under the figure is measured by these)
 *   tiles            each tile: box; inner, its content box's [left, right]; label and figure, each {rect: its text, sw, cw:
 *                    its scroll and client widths, text}; minW, the tile's least width: its figure or its label's longest word,
 *                    whichever is wider, with its padding
 *   stacked          the second tile's top is under the first's bottom
 *   colGap, need     the tiles' column gap; the two tiles' minW and that gap
 *   room             the tiles' content width
 *   card, clip       the card's height; how far its content runs past its inner box (.nm-card-in: scrollHeight - clientHeight)
 *   bottom           from the lowest tile figure's bottom to the inner box's bottom (the clip test's 4 px)
 * A least width is read with the element's width set to min-content and flex to none, its style attribute then put back
 * (taken off where it had none). */
function costCard() {
  var card = document.querySelector("#main #cost");
  var left = card && card.querySelector(".nm-cost-l");
  var heroEl = left && left.querySelector(".nm-hero > .nm-big.h");
  var tileEls = left ? Array.prototype.slice.call(left.querySelectorAll(".nm-tiles > .nm-tile")) : [];
  if (!heroEl || tileEls.length !== 2) { return null; }
  var k = card.getBoundingClientRect();
  var px = function (v) { return Math.round(v * 10) / 10; };
  var box = function (left, top, right, bottom) { return [px(left - k.left), px(top - k.top), px(right - left), px(bottom - top)]; };
  var text = function (el) {
    var range = document.createRange();
    range.selectNodeContents(el);
    var r = null;
    Array.prototype.forEach.call(range.getClientRects(), function (q) {
      if (q.width > 0 && q.height > 0) {
        r = r ? [Math.min(r[0], q.left), Math.min(r[1], q.top), Math.max(r[2], q.right), Math.max(r[3], q.bottom)] : [q.left, q.top, q.right, q.bottom];
      }
    });
    return r ? box(r[0], r[1], r[2], r[3]) : null;
  };
  var content = function (el) {
    var r = el.getBoundingClientRect();
    var cs = getComputedStyle(el);
    return [r.left + parseFloat(cs.borderLeftWidth) + parseFloat(cs.paddingLeft), r.right - parseFloat(cs.borderRightWidth) - parseFloat(cs.paddingRight)];
  };
  var least = function (el) {
    var kept = el.getAttribute("style");
    el.style.width = "min-content";
    el.style.flex = "none";
    var w = el.getBoundingClientRect().width;
    if (kept === null) { el.removeAttribute("style"); } else { el.setAttribute("style", kept); }
    return px(w);
  };
  var words = function (el) { return el ? { rect: text(el), sw: el.scrollWidth, cw: el.clientWidth, text: el.textContent } : null; };
  var tiles = tileEls.map(function (t) {
    var r = t.getBoundingClientRect();
    var c = content(t);
    return { box: box(r.left, r.top, r.right, r.bottom), inner: [px(c[0] - k.left), px(c[1] - k.left)], label: words(t.querySelector("small")),
      figure: words(t.querySelector(".nm-big")) };
  });
  var plan = left.querySelector(".nm-hero > .nm-plan");
  var mult = plan && plan.querySelector(".nm-big.m");
  var facts = plan && plan.querySelector(".nm-facts");
  var hb = heroEl.getBoundingClientRect();
  var t0 = tileEls[0].getBoundingClientRect();
  var t1 = tileEls[1].getBoundingClientRect();
  var row = left.querySelector(".nm-tiles");
  var rc = content(row);
  var colGap = parseFloat(getComputedStyle(row).columnGap) || 0;
  var col = content(left);
  var inner = card.querySelector(".nm-card-in");
  var lowest = Math.max.apply(null, tileEls.map(function (t) { var f = t.querySelector(".nm-big"); return f ? f.getBoundingClientRect().bottom : -1e9; }));
  // framed: the same against the card's own frame (its padding box's foot), for a look whose inner box clips nothing (#150,
  // the stand-in's CLIP_FRAMED): what the inner box holds past the frame, the frame below the lowest figure, how far the
  // glyph boxes of the figures inside the inner box run past its foot, and whether the inner box clips
  var framed = null;
  if (inner) {
    var ib = inner.getBoundingClientRect();
    var edge = k.bottom - parseFloat(getComputedStyle(card).borderBottomWidth);
    var foot = ib.top + inner.clientTop + inner.clientHeight;
    var glyphs = 0;
    tileEls.forEach(function (t) {
      var f = t.querySelector(".nm-big");
      if (!f || f.getBoundingClientRect().bottom > foot + 0.5) { return; }
      var range = document.createRange();
      range.selectNodeContents(f);
      Array.prototype.forEach.call(range.getClientRects(), function (q) { glyphs = Math.max(glyphs, q.bottom - foot); });
    });
    framed = { over: px(ib.top + inner.clientTop + inner.scrollHeight - edge), bottom: px(edge - lowest), glyphs: px(glyphs),
      clips: getComputedStyle(inner).overflowY !== "visible" };
  }
  var out = {
    vw: window.innerWidth, vh: window.innerHeight, lang: document.documentElement.lang,
    n: parseFloat(heroEl.style.getPropertyValue("--n")) || null, heroPx: parseFloat(getComputedStyle(heroEl).fontSize),
    costL: [px(col[0] - k.left), px(col[1] - k.left)], hero: text(heroEl), multiple: mult ? text(mult) : null,
    plan: facts ? text(facts) : null, planMin: null, planUnder: plan ? plan.getBoundingClientRect().top >= hb.bottom - 0.5 : null,
    heroBox: box(hb.left, hb.top, hb.right, hb.bottom), planBox: plan ? (function (q) { return box(q.left, q.top, q.right, q.bottom); })(plan.getBoundingClientRect()) : null,
    tiles: tiles, stacked: t1.top >= t0.bottom - 0.5, colGap: colGap, need: null, room: px(rc[1] - rc[0]), card: px(k.height),
    clip: inner ? inner.scrollHeight - inner.clientHeight : null, bottom: inner ? px(inner.getBoundingClientRect().bottom - lowest) : null,
    framed: framed
  };
  // the least widths last: each one sets a width for the moment it is read
  tileEls.forEach(function (t, i) { tiles[i].minW = least(t); });
  out.planMin = plan ? least(plan) : null;
  out.need = px(tiles[0].minW + colGap + tiles[1].minW);
  return out;
}

/* #112: costStress([mode, extra, keep]): the Overview's cost card with figures written in, read by costCard() and put back
 * as it was (the figures' words and the big figure's --n); with keep true left written until costStress(["put-back"]), which
 * puts it back and gives costCard(). null on a page without the card. The modes:
 *   shown    nothing written
 *   widest   the widest figure by its drawn width in the first tile, written into both tiles and the big figure (its --n its
 *            length), and the multiple the page's number("99.9") and "×". In English the page's own widest (usd("99.9") in
 *            thousands and in millions, tight); outside English the widest of those and COST_WIDEST's (a tie goes to the
 *            first: the page's own, then fr, es, tr). The reading also has widths (each of them drawn in the first tile,
 *            COST_WIDEST's in English too: the real web view's widths for the owner) and writes (what fr-FR's, es-ES's and
 *            tr-TR's formats write in the browser at $99,949 and $99,940,000, for the step's check of COST_WIDEST)
 *   beside   that widest figure in the second tile only, and the page's own usd("5.96", tight) in the first (widths too)
 *   known    English's known overrun "$1000.0K" (tests/budgets.py's KNOWN_ENGLISH_OVERRUNS) in both tiles and the big figure
 *   word     (outside English; in English the card as shown) a made-up word of accented capitals in the first tile's label, as wide as the tile's half
 *            and 10 px more or a letter past that, at most the cost column less 10 px; in Nostromo, where the plan block
 *            sits beside the big figure (#112 moves only Nostromo's), another in its second line, as wide as the room beside the figure and 10 px more
 *            or a letter past that. The figures stay the page's own; the reading's word has the texts written
 * extra (outside English): that many more "9"s before the tile figures' first digit (the big figure keeps the widest), so a
 * figure longer than any real one; 0 reads the figures as written. It uses costCard() and COST_WIDEST, so it is evaluated
 * with the whole file. */
function costStress(args) {
  var a = Array.isArray(args) ? args : [args];
  var mode = a[0];
  var keep = a[2] === true;
  if (mode === "put-back") {
    var back = window.__costStressBack;
    window.__costStressBack = null;
    if (back) { back(); }
    return costCard();
  }
  var left = document.querySelector("#main #cost .nm-cost-l");
  var hero = left && left.querySelector(".nm-hero > .nm-big.h");
  var figs = left ? Array.prototype.map.call(left.querySelectorAll(".nm-tiles > .nm-tile"), function (t) { return t.querySelector(".nm-big"); }) : [];
  var mult = left && left.querySelector(".nm-hero > .nm-plan .nm-big.m");
  if (!hero || figs.length !== 2 || !figs[0] || !figs[1]) { return null; }
  var F = window.MonitorFormats.active();
  var outside = document.documentElement.lang !== "en";
  var extra = outside ? Number(a[1]) || 0 : 0;
  var label = left.querySelector(".nm-tiles > .nm-tile small");
  var plan = left.querySelector(".nm-hero > .nm-plan");
  var line2 = plan && plan.querySelector(".nm-facts > span:nth-child(2)");
  var kept = [hero, figs[0], figs[1]].concat(mult ? [mult] : [], label ? [label] : [], line2 ? [line2] : [])
    .map(function (el) { return [el, el.innerHTML]; });
  var style = hero.getAttribute("style");
  var putBack = function () {
    kept.forEach(function (k) { k[0].innerHTML = k[1]; });
    if (style === null) { hero.removeAttribute("style"); } else { hero.setAttribute("style", style); }
  };
  var drawn = function (el) {
    var range = document.createRange();
    range.selectNodeContents(el);
    return range.getBoundingClientRect().width;
  };
  var written = false;
  try {
    var widths = null, writes = null, pick = null;
    if (mode === "widest" || mode === "beside") {
      var own = [F.usd("99.9", { scale: 3, tight: true }), F.usd("99.9", { scale: 6, tight: true })];
      var best = -1;
      widths = {};
      written = true;
      own.concat([COST_WIDEST.fr, COST_WIDEST.es, COST_WIDEST.tr]).forEach(function (s, i) {
        figs[0].textContent = s;
        var w = drawn(figs[0]);
        widths[s] = Math.round(w * 10) / 10;
        if ((i < own.length || outside) && w > best) { best = w; pick = s; }
      });
      figs[0].innerHTML = kept[1][1];
    }
    if (mode === "widest") {
      writes = {};
      [["fr", "fr-FR"], ["es", "es-ES"], ["tr", "tr-TR"]].forEach(function (p) {
        var G = window.MonitorFormats.make({ language: p[0], format: p[1] });
        writes[p[0]] = [G.usd("99.9", { scale: 3, tight: true }), G.usd("99.9", { scale: 6, tight: true })];
      });
      [hero, figs[0], figs[1]].forEach(function (el) { el.textContent = pick; });
      hero.style.setProperty("--n", String(pick.length));
      if (mult) { mult.textContent = F.number("99.9") + "\u00d7"; }
      if (extra > 0) {
        var longer = pick.replace(/\d/, new Array(extra + 1).join("9") + "$&");
        figs[0].textContent = longer;
        figs[1].textContent = longer;
      }
    } else if (mode === "word") {
      written = outside;                       // in English nothing is written: the card as shown, with word null
      // a word of accented capitals (the pseudo-locale's kind of letters), grown a letter at a time in the element it is
      // written into until it is at least `least` px wide; null when even that is wider than `most`
      var grow = function (el, least, most) {
        var letters = "\u0174\u00c4\u0158\u00d0\u0174\u00d6\u0158\u00d0\u015c\u00c9\u0174\u00c2", s = "";
        var range = document.createRange();
        for (var i = 0; i < 60; i++) {
          s += letters.charAt(i % letters.length);
          el.textContent = s;
          range.selectNodeContents(el);
          var w = range.getBoundingClientRect().width;
          if (w >= least) { return w <= most ? s : null; }
        }
        return null;
      };
      var first = costCard();
      var colW = first.costL[1] - first.costL[0];
      var half = (first.room - first.colGap) / 2;
      var wrote = outside ? { label: label ? grow(label, half + 10, colW - 10) : null, plan: null } : null;
      if (outside && label && wrote.label === null) { label.innerHTML = kept[3 + (mult ? 1 : 0)][1]; }
      if (outside && line2 && !first.planUnder && document.documentElement.getAttribute("data-theme") === "nostromo") {
        var heroW = first.hero ? first.hero[2] : 0;
        var gap = parseFloat(getComputedStyle(hero.parentNode).columnGap) || 0;
        wrote.plan = grow(line2, colW - heroW - gap + 10, colW - 10);
        if (wrote.plan === null) { line2.innerHTML = kept[kept.length - 1][1]; }
      }
      var outWord = costCard();
      outWord.mode = mode;
      outWord.word = wrote;
      return outWord;
    } else if (mode === "beside") {
      figs[0].textContent = F.usd("5.96", { tight: true });
      figs[1].textContent = pick;
    } else if (mode === "known") {
      written = true;
      [hero, figs[0], figs[1]].forEach(function (el) { el.textContent = "$1000.0K"; });
      hero.style.setProperty("--n", "8");
    } else if (mode !== "shown") {
      throw new Error("costStress: no mode " + mode);
    }
    var out = costCard();
    out.mode = mode;
    if (extra > 0 && mode === "widest") { out.extra = extra; }
    if (widths) { out.widths = widths; }
    if (writes) { out.writes = writes; }
    return out;
  } finally {
    if (written && keep) { window.__costStressBack = putBack; } else if (written) { putBack(); }
  }
}

/* #124: each look's tab moves on a pointer's entry (night_city's one-shot jitter steps it 3 px right, then 2 px left and 1 px
 * right in 160 ms; nostromo's and gates' hover move it 1 and 2 px right). navJitter([i, pointer]) does to tab i what a
 * pointer's entry does (data-fx-hot and data-fx-play, as motion.js sets them; with pointer true a real pointer is about to,
 * so it sets nothing) and reads the sidebar on every frame and between frames (a timer: a window that draws no frame still
 * lays out) for 300 ms, then takes off what it set. navJitterSeen(), once that time has passed: frames (the reads), painted
 * (those on a frame), moved (a read where the tab's transform was not none), reduced (the page asks for reduced motion: no
 * tab moves), ch [least, most] and sw (most) of the sidebar, its cw, and right: how far the tab's right edge ran past the
 * sidebar's inner right edge at most (more than 0: cut, or past into a sideways scrollbar). */
function navJitter(args) {
  var i = args[0];
  var pointer = args[1];
  var MS = 300;
  var nav = document.querySelector(".nm-nav");
  var tab = nav ? nav.querySelectorAll(".nm-menu a")[i] : null;
  var seen = window.__navJitter = { frames: 0, painted: 0, moved: false, ch: null, sw: 0, cw: null, right: null, done: false,
    reduced: window.matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.getAttribute("data-reduce-motion") === "1" };
  if (!tab) { seen.done = true; return false; }
  var start = window.performance.now();
  var read = function (painted) {
    var r = nav.getBoundingClientRect();
    var edge = r.left + nav.clientLeft + nav.clientWidth;
    var right = Math.round((tab.getBoundingClientRect().right - edge) * 100) / 100;
    seen.frames += 1;
    seen.painted += painted ? 1 : 0;
    seen.moved = seen.moved || getComputedStyle(tab).transform !== "none";
    seen.ch = seen.ch ? [Math.min(seen.ch[0], nav.clientHeight), Math.max(seen.ch[1], nav.clientHeight)] : [nav.clientHeight, nav.clientHeight];
    seen.sw = Math.max(seen.sw, nav.scrollWidth);
    seen.cw = nav.clientWidth;
    seen.right = seen.right === null ? right : Math.max(seen.right, right);
    return window.performance.now() - start < MS;
  };
  var set = !pointer && !tab.hasAttribute("data-fx-hot");
  if (set) {
    tab.setAttribute("data-fx-hot", "");
    tab.setAttribute("data-fx-play", "");
  }
  var frame = function () { if (!seen.done && read(true)) { window.requestAnimationFrame(frame); } };
  var timer = function () {
    if (read(false)) { window.setTimeout(timer, 4); return; }
    seen.done = true;
    if (set) {
      tab.removeAttribute("data-fx-play");
      tab.removeAttribute("data-fx-hot");
    }
  };
  read(false);
  window.requestAnimationFrame(frame);
  window.setTimeout(timer, 4);
  return true;
}

function navJitterSeen() {
  var seen = window.__navJitter;
  return seen && seen.done ? { frames: seen.frames, painted: seen.painted, moved: seen.moved, reduced: seen.reduced, ch: seen.ch,
    sw: seen.sw, cw: seen.cw, right: seen.right } : null;
}

/* The room each constrained text has in the window, as en.json's notes give it to translators (#98's owner question 1):
 * px, and about how many capitals of the element's font fit (its letter spacing included). nav: a tab's words, from their
 * left edge to the tab's padding; metas: an Overview card's meta beside its title (the row's width less the title and the
 * gap); facts: a limit card's facts column beside its figure written as 100 % at its widest (as English, French, Spanish
 * or Turkish writes it), and at most 60 % of the row as outside English (a look whose facts are not a column of their own is
 * left out), with its chip's words' own room (chipRoom: the column less the chip's frame and padding); burn: the burn
 * card's chip beside its title; meter: a meter's label column. #99's, on the statistics pages: windows and sessions (Cost's two
 * tables: each header's content box by column, the windows table's row label and its "Not open" cell), toolMix (the tool
 * mix chart's label column) and calendarMore (the calendar legend's "more" word). #100's, on Settings: accent (Gates' colour
 * buttons, each one's content box, in Gates alone: elsewhere a colour button holds the theme's name for it) and switch (a
 * switch's word, its least width: a longer word widens it). #101 adds the words night_city's stylesheet draws: chip and
 * chipCrit (the severity chip after a limit card's title on the Overview, its card made warning or critical for the reading),
 * active (the chip after the chosen theme's name on Settings) and update (the update banner's plate, on a banner made for the
 * reading), each from its pseudo-element's own font. #141: a nav tab or a cost tile that grows with its words (written
 * longer, its words widen it instead of wrapping: Overseer's tabs share one row across the screen and its tiles one row in
 * the card, each as wide as its words) has no room of its own to give; it is left out and named in free. A tab's words have
 * its room less their own padding. #155: the tabs are read as a page in another language lays them out, where Dominion's
 * open tab's wings give way to a longer word down to nothing: its words have the tab's room less the gap each wing keeps. */
function rooms() {
  var canvas = document.createElement("canvas");
  var ctx = canvas.getContext("2d");
  var caps = function (el, room) {
    var cs = getComputedStyle(el);
    ctx.font = cs.fontStyle + " " + cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
    var spacing = parseFloat(cs.letterSpacing) || 0;
    var each = ctx.measureText("ABCDEFGHIJKLMNOPQRSTUVWXYZ").width / 26 + spacing;
    return Math.floor(room / each);
  };
  var px = function (n) { return +n.toFixed(1); };
  var inner = function (el) {          // the content box's left and right edges
    var b = el.getBoundingClientRect();
    var cs = getComputedStyle(el);
    return { left: b.left + parseFloat(cs.paddingLeft) + parseFloat(cs.borderLeftWidth),
      right: b.right - parseFloat(cs.paddingRight) - parseFloat(cs.borderRightWidth) };
  };
  var shown = function (el) { return !!el && getComputedStyle(el).display !== "none" && el.getClientRects().length > 0; };
  var out = { nav: [], metas: [], facts: [], burn: [], meter: [], costTile: [], free: [] };
  var grows = function (box, words) {      // #141: the box widens when its words are written longer
    var kept = words.innerHTML, w0 = box.getBoundingClientRect().width;
    words.textContent = words.textContent + " WWWWWW";
    var w1 = box.getBoundingClientRect().width;
    words.innerHTML = kept;
    return w1 - w0 > 1;
  };
  // #155: outside English Dominion's open tab's wings give way to a longer word (each shortens from its outer end, down to
  // nothing, before the word takes a second line), so the tabs give the room a translation has: they are read with the page
  // laid out as in another language (the root's lang "und" for the reading, then put back)
  var root = document.documentElement, lang = root.getAttribute("lang");
  root.setAttribute("lang", "und");
  Array.prototype.forEach.call(document.querySelectorAll(".nm-menu a"), function (a) {
    var words = a.querySelector("span");
    if (!shown(a) || !words) { return; }
    if (grows(a, words)) { out.free.push({ part: "nav", page: a.getAttribute("data-page") }); return; }
    // the free width the words may take: from the tab's content box, or past the number before them on their line and its gap,
    // to the tab's right. A look may push its words to the tab's end or centre them (Starbase's Federation and Dominion), where
    // the words' own left gives their width, not their room
    var w = words.getBoundingClientRect(), start = inner(a).left, before = words.previousElementSibling;
    if (shown(before)) {
      var b = before.getBoundingClientRect();
      if (b.bottom > w.top && b.top < w.bottom && b.right <= w.left + 0.5) {
        start = Math.max(start, b.right + (parseFloat(getComputedStyle(before).marginRight) || 0) +
          (parseFloat(getComputedStyle(a).columnGap) || 0) + (parseFloat(getComputedStyle(words).marginLeft) || 0));
      }
    }
    // less the words' own padding and frame, which they cannot take (#141: Dominion's open tab held its two wings there), and
    // the gap a wing that gives way keeps beside them (#155: the words' flex gap, for each ::before or ::after in their row)
    var ws = getComputedStyle(words);
    var room = inner(a).right - Math.min(w.left, start) - parseFloat(ws.paddingLeft) - parseFloat(ws.paddingRight) -
      parseFloat(ws.borderLeftWidth) - parseFloat(ws.borderRightWidth);
    if (/flex/.test(ws.display)) {
      ["::before", "::after"].forEach(function (pseudo) {
        var p = getComputedStyle(words, pseudo);
        if (p.content !== "none" && p.display !== "none" && p.position !== "absolute") { room -= parseFloat(ws.columnGap) || 0; }
      });
    }
    out.nav.push({ page: a.getAttribute("data-page"), room: px(room), caps: caps(words, room) });
  });
  if (lang === null) { root.removeAttribute("lang"); } else { root.setAttribute("lang", lang); }
  Array.prototype.forEach.call(document.querySelectorAll("#main .nm-grid .nm-card"), function (card) {
    var row = card.querySelector(".nm-card-t:not(.nm-chart-t)");
    var meta = row && row.querySelector(":scope > .nm-meta-t");
    var title = row && row.querySelector(":scope > .nm-tag, :scope > .nm-ttl");
    if (!meta || !title || !shown(meta)) { return; }
    var room = inner(row).right - title.getBoundingClientRect().right - (parseFloat(getComputedStyle(row).columnGap) || 0);
    out.metas.push({ card: card.getAttribute("data-card"), room: px(room), caps: caps(meta, room) });
  });
  Array.prototype.forEach.call(document.querySelectorAll("#main .nm-grid > [data-limit] .nm-row2"), function (row) {
    var facts = row.querySelector(":scope > .nm-facts");
    var figure = row.querySelector(":scope > .nm-big");
    if (!facts || !figure || getComputedStyle(facts).display !== "flex") { return; }
    // the figure at its widest: 100 % as any language the page is built for writes it (English 100%, French and Spanish with
    // a no-break space, Turkish %100; #98's second review), the widest of them
    var kept = figure.innerHTML;
    var wide = 0;
    ["100%", "100\u00a0%", "100\u202f%", "%100"].forEach(function (form) {
      figure.textContent = form;
      wide = Math.max(wide, figure.getBoundingClientRect().width);
    });
    figure.innerHTML = kept;
    var box = inner(row);
    var room = Math.min(box.right - box.left - wide - (parseFloat(getComputedStyle(row).columnGap) || 0), 0.6 * (box.right - box.left));
    var label = facts.querySelector(":scope > span:not(.nm-chip)") || facts;
    var chip = facts.querySelector(":scope > .nm-chip");
    var host = row.closest("[data-card]");
    // a chip's word has the column less the chip's own frame and padding
    var chipRoom = chip ? room - (chip.offsetWidth - chip.clientWidth) - parseFloat(getComputedStyle(chip).paddingLeft) -
      parseFloat(getComputedStyle(chip).paddingRight) : 0;
    out.facts.push({ card: host ? host.getAttribute("data-card") : "?", room: px(room), row: px(box.right - box.left), figure: px(wide),
      caps: caps(label, room), chipRoom: chip ? px(chipRoom) : null, chipCaps: chip ? caps(chip, chipRoom) : null });
  });
  var burn = document.querySelector("#main #burn .nm-card-t");
  var chip = burn && burn.querySelector(":scope > .nm-chip");
  var title = burn && burn.querySelector(":scope > .nm-ttl");
  if (chip && title) {
    var cs = getComputedStyle(chip);
    var room = inner(burn).right - title.getBoundingClientRect().right - (parseFloat(getComputedStyle(burn).columnGap) || 0) -
      parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - parseFloat(cs.borderLeftWidth) - parseFloat(cs.borderRightWidth);
    out.burn.push({ card: "burn", room: px(room), caps: caps(chip, room) });
  }
  // #112: the Overview's cost tiles' labels: each tile's content box, side by side (each has half the cost column, less
  // where the other tile's figure is wider)
  Array.prototype.forEach.call(document.querySelectorAll("#main #cost .nm-tiles > .nm-tile > small"), function (small) {
    if (shown(small) && grows(small.parentElement, small)) { out.free.push({ part: "cost:tile" }); return; }
    if (shown(small)) { var box = inner(small); out.costTile.push({ card: "cost", room: px(box.right - box.left), caps: caps(small, box.right - box.left) }); }
  });
  Array.prototype.forEach.call(document.querySelectorAll("#main .nm-meter .nm-mrow .k"), function (k) {
    if (shown(k)) { out.meter.push({ room: px(k.clientWidth), caps: caps(k, k.clientWidth) }); }
  });
  // #99, the statistics pages. A table's columns (Cost's windows and top sessions tables): each header's content box, by its
  // column; the windows table's row labels (its first column) and its "Not open" cell, which spans the five columns after
  // the first, less a cell's padding
  var content = function (el) {
    var cs = getComputedStyle(el);
    return el.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) -
      parseFloat(cs.borderLeftWidth) - parseFloat(cs.borderRightWidth);
  };
  out.windows = [];
  out.sessions = [];
  ["windows", "sessions"].forEach(function (key) {
    var table = document.querySelector('#main .nm-card[data-card="' + key + '"] table.nm-table');
    if (!table || !shown(table)) { return; }
    var heads = Array.prototype.slice.call(table.querySelectorAll("thead th"));
    heads.forEach(function (th, i) { out[key].push({ part: "head", col: i, room: px(content(th)), caps: caps(th, content(th)) }); });
    if (key === "windows") {
      var lead = table.querySelector("tbody td.lead");
      if (lead) { out.windows.push({ part: "label", col: 0, room: px(content(lead)), caps: caps(lead, content(lead)) }); }
      var cell = table.querySelector("tbody td.r");
      if (cell && heads.length > 1) {
        var cs = getComputedStyle(cell);
        var span = heads[heads.length - 1].getBoundingClientRect().right - heads[1].getBoundingClientRect().left -
          parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
        out.windows.push({ part: "closed", col: 1, room: px(span), caps: caps(cell, span) });
      }
    }
  });
  // a chart's own room, in the chart's own px (its viewBox: charts.js lays a chart out in them and measures its words at
  // the font's own size; a theme may scale the drawn chart to its card, the calendar by a few per cent): the tool mix's label
  // column (the bars start 10 px after it; a label has the column less 2 px, the most charts.js's fitLabel leaves a name),
  // and the calendar legend's "more" word (from its x to the chart's edge less 4 px: a longer word moves the shades left)
  out.toolMix = [];
  out.calendarMore = [];
  var mix = document.querySelector('#main [data-card="tool-mix"] svg.mon-hbars');
  if (mix && shown(mix)) {
    var bars = Array.prototype.filter.call(mix.querySelectorAll("g.mon-row rect"), function (r) {
      return !/mon-hit|mon-ring-focus/.test(r.getAttribute("class") || "");
    }).map(function (r) { return parseFloat(r.getAttribute("x")); });
    var label = mix.querySelector("g.mon-row text.mon-t");
    if (bars.length && label) {
      var room = Math.min.apply(null, bars) - 12;
      out.toolMix.push({ room: px(room), caps: caps(label, room) });
    }
  }
  var cal = document.querySelector("#main svg.mon-calendar");
  if (cal && shown(cal)) {
    var texts = cal.querySelectorAll("text.mon-t");
    var more = texts[texts.length - 1];
    var vbox = cal.viewBox && cal.viewBox.baseVal;
    if (more && vbox) {
      var moreRoom = vbox.width - parseFloat(more.getAttribute("x")) - 4;
      out.calendarMore.push({ room: px(moreRoom), caps: caps(more, moreRoom) });
    }
  }
  // #100, Settings: Gates' colour buttons (their words are Gates' own; elsewhere a button holds a name) and a switch's word at
  // its least width
  out.accent = [];
  out.switch = [];
  if (document.documentElement.hasAttribute("data-g-swatches")) {
    Array.prototype.forEach.call(document.querySelectorAll("#set-accents .nm-btn"), function (b) {
      if (shown(b)) { out.accent.push({ accent: b.getAttribute("data-accent"), room: px(content(b)), caps: caps(b, content(b)) }); }
    });
  }
  Array.prototype.forEach.call(document.querySelectorAll("#main .nm-toggle .lbl"), function (l) {
    var least = parseFloat(getComputedStyle(l).minWidth) || 0;
    if (shown(l) && least > 0) { out.switch.push({ key: l.getAttribute("data-lbl-for") || "quiet", room: px(least), caps: caps(l, least) }); }
  });
  // #101, the words a look's stylesheet draws (night_city's): a capital's width from the pseudo-element's own font
  var capsOf = function (cs, room) {
    ctx.font = cs.fontStyle + " " + cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
    return Math.floor(room / (ctx.measureText("ABCDEFGHIJKLMNOPQRSTUVWXYZ").width / 26 + (parseFloat(cs.letterSpacing) || 0)));
  };
  var drawsWord = function (cs) { return cs.content !== "none" && cs.content !== "normal" && /[A-Za-z]/.test(cs.content); };
  var padX = function (cs) { return parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight); };
  // the severity chip after a limit card's title on the Overview (each card made warning, then critical, for the reading and
  // put back): the title row's content box after the card's name and a gap, less the chip's padding (the card's meta gives way
  // first: it is cut, or outside English it takes a line of its own; the chip keeps one line and must not leave the row)
  out.chip = [];
  out.chipCrit = [];
  [["is-warn", out.chip], ["is-crit", out.chipCrit]].forEach(function (pair) {
    Array.prototype.forEach.call(document.querySelectorAll("#main .nm-grid > [data-limit]"), function (card) {
      var row = card.querySelector(":scope > .nm-card-in > .nm-card-t");
      var name = row && row.querySelector(":scope > .nm-tag, :scope > .nm-ttl");
      if (!row || !name || !shown(row)) { return; }
      var had = card.className;
      card.classList.remove("is-warn", "is-crit");
      card.classList.add(pair[0]);
      var cs = getComputedStyle(row, "::after");
      if (drawsWord(cs)) {
        var room = inner(row).right - name.getBoundingClientRect().right - (parseFloat(getComputedStyle(row).columnGap) || 0) - padX(cs);
        pair[1].push({ card: card.getAttribute("data-card"), room: px(room), caps: capsOf(cs, room) });
      }
      card.className = had;
    });
  });
  // the chip after the chosen theme's name on Settings: the button's content box after the name, less the chip's margin and
  // padding
  out.active = [];
  Array.prototype.forEach.call(document.querySelectorAll('#main .nm-theme[aria-pressed="true"] b'), function (b) {
    var cs = getComputedStyle(b, "::after");
    if (!drawsWord(cs) || !shown(b) || !b.firstChild) { return; }
    var range = document.createRange();
    range.selectNodeContents(b.firstChild);
    var room = inner(b.closest(".nm-theme")).right - range.getBoundingClientRect().right - parseFloat(cs.marginLeft) - padX(cs);
    out.active.push({ theme: b.closest(".nm-theme").getAttribute("data-theme-id"), room: px(room), caps: capsOf(cs, room) });
  });
  // the update banner's plate: a banner made at the end of #main for the reading (the plate may take the banner's row), its
  // content box less the plate's padding
  out.update = [];
  var main = document.getElementById("main");
  if (main) {
    var banner = document.createElement("div");
    banner.className = "nm-update";
    main.appendChild(banner);
    var ucs = getComputedStyle(banner, "::before");
    if (drawsWord(ucs)) {
      var ub = inner(banner);
      out.update.push({ room: px(ub.right - ub.left - padX(ucs)), caps: capsOf(ucs, ub.right - ub.left - padX(ucs)) });
    }
    banner.remove();
  }
  return out;
}

/* #101: the words the looks' stylesheets draw with CSS content, as drawn. entries: [[host, pseudo], ...], each a rule's host as
 * its selector names it and its pseudo-element (tests/fixtures/css_words_english.json's, the look's own). Each is read on the
 * page's own element where it has one, else on a chain of elements made from the selector's compounds under #main (as the
 * record was made, tests/css_case.js) and taken out again: the computed content (its strings before an alt text's "/"), the
 * pseudo-element's computed text-transform, and the words as drawn: [{host, pseudo, content, text, alt, case, drawn, built}]. */
function readWords(entries) {
  var strings = function (content) {
    var out = "";
    var i = 0;
    while (i < content.length) {
      var ch = content.charAt(i);
      if (ch === '"' || ch === "'") {
        i += 1;
        while (i < content.length && content.charAt(i) !== ch) {
          if (content.charAt(i) === "\\") {
            var hex = /^[0-9a-fA-F]{1,6} ?/.exec(content.slice(i + 1));
            if (hex) { out += String.fromCodePoint(parseInt(hex[0], 16)); i += 1 + hex[0].length; continue; }
            out += content.charAt(i + 1);
            i += 2;
            continue;
          }
          out += content.charAt(i);
          i += 1;
        }
        i += 1;
      } else if (ch === "/") {
        return { text: out, alt: true };
      } else {
        i += 1;
      }
    }
    return { text: out, alt: false };
  };
  var made = [];
  var hostOf = function (host) {
    var own = document.querySelector(host);
    if (own) { return own; }
    var parts = host.replace(/\s*>\s*/g, " ").trim().split(/\s+/);
    if (/^(html|:root)(\[|$)/.test(parts[0])) { parts.shift(); }
    var parent = document.getElementById("main");
    parts.forEach(function (part) {
      var tag = /^[a-z][a-z0-9]*/.exec(part);
      var el = document.createElement(tag ? tag[0] : "div");
      (part.replace(/\[[^\]]*\]/g, "").match(/\.[\w-]+/g) || []).forEach(function (c) { el.classList.add(c.slice(1)); });
      var attr = /\[([\w-]+)(?:="([^"]*)")?\]/g;
      var a;
      while ((a = attr.exec(part))) { el.setAttribute(a[1], a[2] || ""); }
      parent.appendChild(el);
      if (parent.id === "main") { made.push(el); }
      parent = el;
    });
    return parent;
  };
  var out = entries.map(function (entry) {
    var el = hostOf(entry[0]);
    var cs = getComputedStyle(el, entry[1]);
    var got = strings(cs.content);
    var tt = cs.textTransform;
    return { host: entry[0], pseudo: entry[1], content: cs.content, text: got.text, alt: got.alt, "case": tt,
      drawn: tt === "uppercase" ? got.text.toUpperCase() : tt === "lowercase" ? got.text.toLowerCase() : got.text,
      built: made.length > 0 && made.some(function (m) { return m.contains(el); }) };
  });
  made.forEach(function (m) { m.remove(); });
  return out;
}

/* #101: each CSS word the page draws now (WORD_HOSTS: its rule's host, pseudo-element and the box it must stay in), measured:
 * its words as drawn, how many lines they take, the widest of its words against the room it has (the pseudo-element's
 * content box, else its host's), how far its host's content runs past the host (a host that cuts) and how far the host runs
 * past the box's inner edges (its client area, so a scrollbar the box draws is not the word's: Night City's nav, in WebView2,
 * at a short window): [{word, at, text, lines, one, widest, room, out, past}]. one: the word must keep one line (a
 * chip or a plate). */
var WORD_HOSTS = [
  ["chip", ".nm-card.is-warn > .nm-card-in > .nm-card-t, .nm-card.is-crit > .nm-card-in > .nm-card-t", "::after", ".nm-card", true],
  ["active", '.nm-theme[aria-pressed="true"] b', "::after", ".nm-theme", true],
  ["update", ".nm-update", "::before", ".nm-update", true],
  ["brand", ".nm-brand", "::before", ".nm-bar", true],
  ["nav-top", ".nm-nav > .nm-kick", "::before", ".nm-nav", false],
  ["nav-bottom", ".nm-nav > .nm-kick", "::after", ".nm-nav", false],
  ["error", ".nm-err", "::before", ".nm-err", false],
  ["chart", '.nm-chart-host[data-fx-pend="chart"]', "::before", ".nm-chart-host", false]
];

function wordHosts(hosts) {
  var canvas = document.createElement("canvas");
  var ctx = canvas.getContext("2d");
  var num = function (v) { return parseFloat(v) || 0; };
  var px = function (n) { return +n.toFixed(1); };
  var words = function (content) {
    var m = /^\s*"((?:[^"\\]|\\.)*)"/.exec(content);
    return m ? m[1].replace(/\\(.)/g, "$1") : "";
  };
  var shown = function (el) {
    for (var n = el; n && n.nodeType === 1; n = n.parentElement) {
      var cs = getComputedStyle(n);
      if (cs.display === "none" || cs.visibility === "hidden") { return false; }
    }
    return el.getClientRects().length > 0;
  };
  var out = [];
  (hosts || WORD_HOSTS).forEach(function (h) {
    Array.prototype.forEach.call(document.querySelectorAll(h[1]), function (el) {
      var cs = getComputedStyle(el, h[2]);
      if (cs.content === "none" || cs.content === "normal" || cs.display === "none" || !shown(el)) { return; }
      var tt = cs.textTransform;
      var raw = words(cs.content);
      if (!/\p{L}/u.test(raw)) { return; }      // a mark of punctuation (another look's "! "), not a word
      var text = tt === "uppercase" ? raw.toUpperCase() : tt === "lowercase" ? raw.toLowerCase() : raw;
      ctx.font = cs.fontStyle + " " + cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
      var spacing = num(cs.letterSpacing);
      var widest = 0;
      text.split(/\s+/).forEach(function (w) { if (w) { widest = Math.max(widest, ctx.measureText(w).width + spacing * w.length); } });
      var padX = num(cs.paddingLeft) + num(cs.paddingRight);
      var room = cs.width !== "auto" && cs.position !== "absolute" ? num(cs.width) - padX :
        el.clientWidth - num(getComputedStyle(el).paddingLeft) - num(getComputedStyle(el).paddingRight);
      var lh = num(cs.lineHeight) || num(cs.fontSize) * 1.2;
      var lines = cs.height !== "auto" && cs.position !== "absolute" ?
        Math.round((num(cs.height) - num(cs.paddingTop) - num(cs.paddingBottom)) / lh) : null;
      var box = el.closest(h[3]) || el;
      var br = box.getBoundingClientRect(), hr = el.getBoundingClientRect();
      var inLeft = br.left + box.clientLeft, inRight = inLeft + box.clientWidth;
      out.push({ word: h[0], at: (el.closest("[data-card]") || box).getAttribute("data-card") || box.className.split(" ")[0],
        text: text, lines: lines, one: h[4], widest: px(widest), room: px(room),
        out: el.clientWidth > 0 ? Math.max(0, el.scrollWidth - el.clientWidth) : 0, past: box === el ? 0 : px(Math.max(0, hr.right - inRight, inLeft - hr.left)) });
    });
  });
  return out;
}

/* #101: the boots. Runs before the page's own scripts (an init script in the stand-in; a script of its own, before formats.js,
 * in the real-web-view test's copy of the page) and keeps each look's boot at the frame tests/fixtures/
 * page_words_english_boots.json keeps: nostromo's once its log is typed (when #boot takes is-done), night_city's at access
 * granted (when .nc-b-grant takes is-on), gates' before it leaves (when .g-boot takes is-out), and (#81) overseer's once its
 * code is accepted (page_words_english_boots_b.json, option B's). The frame (bootCaught()):
 * {theme, text: each text node as drawn (its element's computed text-transform), words: each word element of the boot with
 * its words as drawn, its language, how many lines its words take and how far they run past their room (the room its entry
 * names, #81's review: Overseer's prompt its own column, TRIES the lamps' row; else the box that cuts them, else the boot's
 * panel, else the window): [{sel, text, lang, lines, past}], stress: outside English, each element
 * of the look's stress list shown (night_city's heading and link name, which wrap there) with words far longer than its
 * room added (LONG), measured the same way and put back, one at a time: [{sel, lines, past}]}. */
function catchBoot() {
  if (window.__bootCatch) { return; }
  var state = window.__bootCatch = { frame: null, began: false };
  var BOOTS = [
    ["nostromo", "#boot", function (o) { return o.classList.contains("is-done"); }, "#boot",
      ["#boot-text", "#boot-text > :not(.nm-boot-cur)"], []],
    ["night_city", ".nc-boot", function (o) { var g = o.querySelector(".nc-b-grant"); return !!g && g.classList.contains("is-on"); }, ".nc-b-pan",
      [".nc-b-head .nc-b-plate", ".nc-b-title", ".nc-b-rev", ".nc-b-log .ln", ".nc-b-side .mh", ".nc-b-lab", ".nc-b-grant .nc-b-plate", ".nc-b-grant .tag"],
      [".nc-b-title", ".nc-b-rev"]],
    ["gates", ".g-boot", function (o) { return o.classList.contains("is-out"); }, ".g-boot", [".g-b-title", ".g-b-status"], []],
    // #81 (option B): overseer's once its code is accepted (the small screen's last line, .ov-r-ok), before its fade. Its lines
    // never wrap (they are laid out once, whole) but the prompt's, in its column, so it has no stress list: each part of the
    // head, dump word and line of the small screen is measured in its screen's text box; the prompt, printed on the metal, in
    // its own 112 px column (":self": a word wider than the column runs past it), and TRIES over the four lamps' 102 px (the
    // row .ov-b-lamps beside it: a longer word would run over the knob group), neither of which cuts what runs past; and the
    // prompt's lines are counted (boot_problems: four fit its row). [selector, the room]: a room given by its selector is
    // looked for beside the element (in its parent)
    ["overseer", ".ov-boot", function (o) { return !!o.querySelector(".ov-r-ok"); }, ".ov-boot",
      [".ov-h-hd > span", ".ov-h-w", ".ov-r > div", [".ov-b-ask", ":self"], [".ov-b-lbl", ".ov-b-lamps"]], []]
  ];
  // twenty words of eight letters: far wider than any boot's panel, each word narrower than its line
  var LONG = new Array(21).join(" Wxyzabcd");
  var shownIn = function (text, tt) { return tt === "uppercase" ? text.toUpperCase() : tt === "lowercase" ? text.toLowerCase() : text; };
  var drawn = function (root) {
    var text = "";
    var walk = function (n) {
      if (n.nodeType === 3) { text += shownIn(n.data, getComputedStyle(n.parentNode).textTransform); return; }
      if (n.nodeType === 1) { Array.prototype.forEach.call(n.childNodes, walk); }
    };
    walk(root);
    return text;
  };
  var inner = function (el) {
    var b = el.getBoundingClientRect();
    var cs = getComputedStyle(el);
    return { left: b.left + parseFloat(cs.paddingLeft), right: b.right - parseFloat(cs.paddingRight), bottom: b.bottom };
  };
  var clipOf = function (el, panel) {
    for (var n = el.parentElement; n && n !== panel; n = n.parentElement) {
      if (getComputedStyle(n).overflowX !== "visible") { return n; }
    }
    return panel;
  };
  // an element's runs of ink (not white space, which pre-wrap lets hang past a line's end) as drawn: how many lines they take
  // and how far they run past its room (room: the box whose content box it is, else the box that cuts it); null when none is
  // drawn
  var measured = function (el, panel, room) {
    var rects = [];
    var walk = function (n) {
      if (n.nodeType === 1) { Array.prototype.forEach.call(n.childNodes, walk); return; }
      if (n.nodeType !== 3) { return; }
      var run = /\S+/g;
      var m;
      while ((m = run.exec(n.data))) {
        var range = document.createRange();
        range.setStart(n, m.index);
        range.setEnd(n, m.index + m[0].length);
        Array.prototype.forEach.call(range.getClientRects(), function (r) { if (r.width > 0) { rects.push(r); } });
      }
    };
    walk(el);
    if (!rects.length) { return null; }
    var clip = inner(room || clipOf(el, panel));
    var right = Math.max.apply(null, rects.map(function (r) { return r.right; }));
    var left = Math.min.apply(null, rects.map(function (r) { return r.left; }));
    var tops = [];
    rects.forEach(function (r) { if (!tops.some(function (t) { return Math.abs(t - r.top) < 2; })) { tops.push(r.top); } });
    return { lines: tops.length, past: +Math.max(0, right - Math.min(clip.right, window.innerWidth), clip.left - left).toFixed(1) };
  };
  var frame = function (boot, overlay) {
    var panel = overlay.querySelector(boot[3]) || overlay;
    var words = [];
    boot[4].forEach(function (entry) {
      var sel = typeof entry === "string" ? entry : entry[0];
      Array.prototype.forEach.call(overlay.querySelectorAll(sel), function (el) {
        var room = typeof entry === "string" ? null : entry[1] === ":self" ? el : el.parentElement.querySelector(entry[1]);
        if (typeof entry !== "string" && !room) {
          // the room it is held to is not beside it: a word measured against nothing passes nothing (a million px past it)
          words.push({ sel: sel, text: drawn(el), lang: null, lines: 0, past: 1e6 });
          return;
        }
        var m = measured(el, panel, room);
        if (!m) { return; }
        var marked = el.closest("[lang]");
        words.push({ sel: sel, text: drawn(el), lang: marked ? marked.getAttribute("lang") : null, lines: m.lines, past: m.past });
      });
    });
    var out = { theme: boot[0], text: drawn(overlay), words: words, stress: [] };
    if (!/^en(-|$)/i.test(document.documentElement.lang || "")) {
      boot[5].forEach(function (sel) {
        var el = overlay.querySelector(sel);
        if (!el || !el.getClientRects().length) { return; }
        var added = document.createTextNode(LONG);
        el.appendChild(added);
        var m = measured(el, panel);
        el.removeChild(added);
        if (m) { out.stress.push({ sel: sel, lines: m.lines, past: m.past }); }
      });
    }
    return out;
  };
  var look = function () {
    if (state.frame) { return; }
    BOOTS.forEach(function (boot) {
      var overlay = document.querySelector(boot[1]);
      if (!overlay || state.frame) { return; }
      if (overlay.classList.contains("is-on")) { state.began = true; }
      if (boot[2](overlay)) { state.frame = frame(boot, overlay); }
    });
  };
  new MutationObserver(look).observe(document, { subtree: true, childList: true, attributes: true, attributeFilter: ["class"] });
}

/* #101: each chart item and stat tile of #main hovered (a bubbling mouseover, as a pointer gives charts.js' bind), and what the
 * tooltip (#tip) then shows, with the item's aria-label, data-tip and data-tip-look (Gates' own case for a dated tip, which its
 * aria-label keeps in today's capitals): [{aria, tip, look, shown}]; null without a tooltip. */
function gatesTips() {
  var tip = document.getElementById("tip");
  if (!tip) { return null; }
  return Array.prototype.map.call(document.querySelectorAll("#main [data-tip], #main .mon-item"), function (el) {
    el.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
    var shown = tip.textContent;
    el.dispatchEvent(new MouseEvent("mouseout", { bubbles: true }));
    return { aria: el.getAttribute("aria-label"), tip: el.getAttribute("data-tip"), look: el.getAttribute("data-tip-look"), shown: shown };
  });
}

/* #101: the page's month and weekday names (Intl's short ones in the page's language, as formats.js writes them) in #main's
 * text: those found as Intl writes them (natural) and those found in capitals (upper), which a look that writes what the page
 * stores (Gates) never shows: {lang, natural, upper}. */
function oneCase() {
  var lang = document.documentElement.lang || "en";
  var month = new Intl.DateTimeFormat(lang, { month: "short", timeZone: "UTC" });
  var day = new Intl.DateTimeFormat(lang, { weekday: "short", timeZone: "UTC" });
  var names = [];
  for (var m = 0; m < 12; m++) { names.push(month.format(new Date(Date.UTC(2026, m, 15, 12)))); }
  for (var d = 0; d < 7; d++) { names.push(day.format(new Date(Date.UTC(2026, 0, 5 + d, 12)))); }
  var main = document.getElementById("main");
  var text = main ? main.textContent : "";
  var found = function (word) {
    var pattern = word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    return new RegExp("(^|[^\\p{L}])" + pattern + "(?![\\p{L}])", "u").test(text);
  };
  var out = { lang: lang, natural: [], upper: [] };
  names.forEach(function (name) {
    var upper = name.toLocaleUpperCase(lang);
    if (found(name)) { out.natural.push(name); }
    if (upper !== name && found(upper)) { out.upper.push(upper); }
  });
  return out;
}

/* #101: each warning or critical card of a page grid (.nm-pgrid, and since #118 the Overview's .nm-grid, whose rows grow)
 * whose look draws a word after its
 * name (the title row's ::after: night_city's severity chip; #128: on a card the usage guard holds on, its cap, .nm-cap, in the
 * chip's place) and whose title row holds a note (.nm-meta-t): how far the note's
 * top sits below its name's foot (by) and whether it is on a line of its own (own: its top past the name's middle, as a look's
 * line boxes may overlap by a px or two; outside English night_city gives it one, so the chip never moves it), and whether the
 * guard holds on the card (held): [{at, own, by, held}]. */
function metaRows() {
  var out = [];
  var rows = document.querySelectorAll("#main :is(.nm-pgrid, .nm-grid) > :is(.nm-card.is-warn, .nm-card.is-crit) > .nm-card-in > .nm-card-t");
  var night = document.documentElement.getAttribute("data-theme") === "night_city";
  Array.prototype.forEach.call(rows, function (row) {
    var meta = row.querySelector(":scope > .nm-meta-t");
    var name = row.querySelector(":scope > :is(.nm-ttl, .nm-tag)");
    var word = /^\s*"((?:[^"\\]|\\.)*)"/.exec(getComputedStyle(row, "::after").content);     // none or normal: no word
    // #128: on a card the usage guard holds on, night_city's chip is the cap, an element of its own (.nm-cap) in the place of
    // the CSS word; the other looks' caps sit in a title row that wraps where both do not fit
    var cap = night ? row.querySelector(":scope > .nm-cap") : null;
    if (cap && cap.getClientRects().length) { word = [null, cap.textContent]; }
    if (!meta || !name || !meta.getClientRects().length || !word || !/\p{L}/u.test(word[1])) { return; }
    var m = meta.getBoundingClientRect(), n = name.getBoundingClientRect();
    out.push({ at: (row.closest("[data-card]") || row).getAttribute("data-card"), own: m.top >= (n.top + n.bottom) / 2,
      by: +(m.top - n.bottom).toFixed(1), held: !!row.closest("[data-held]") });
  });
  return out;
}

/* #118: each Overview card's note (.nm-meta-t beside a card's title, not a chart's) written as its own text again and again
 * (at least four times) until it is half as wide again as the card's content box, read, and put back: outside English it
 * moves under its title (below: its top past the title's middle) and wraps inside the card (past: how far its words run
 * past the card's content box at either side), it is not cut (cut: an ellipsis set on it, or its words wider than its box),
 * and its title keeps its lines (lines, before). [{card, below, past, cut, lines, before}] for each note shown. */
function metaStress() {
  var out = [];
  Array.prototype.forEach.call(document.querySelectorAll("#main .nm-grid > [data-card] > .nm-card-in > .nm-card-t:not(.nm-chart-t)"), function (row) {
    var meta = row.querySelector(":scope > .nm-meta-t");
    var title = row.querySelector(":scope > :is(.nm-ttl, .nm-tag)");
    var card = row.closest(".nm-card-in");
    if (!meta || !title || !meta.getClientRects().length || !meta.textContent.trim()) { return; }
    var lines = function (el) {
      var range = document.createRange();
      range.selectNodeContents(el);
      var tops = [];
      Array.prototype.forEach.call(range.getClientRects(), function (q) { if (q.width > 0 && !tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); } });
      return tops.length;
    };
    var kept = meta.innerHTML;
    var text = meta.textContent.trim();
    var before = lines(title);
    var cs = getComputedStyle(card);
    var box = card.getBoundingClientRect();
    var inner = { left: box.left + parseFloat(cs.paddingLeft), right: box.right - parseFloat(cs.paddingRight) };
    var ms0 = getComputedStyle(meta);
    var ctx = document.createElement("canvas").getContext("2d");
    ctx.font = ms0.fontStyle + " " + ms0.fontWeight + " " + ms0.fontSize + " " + ms0.fontFamily;
    var once = ctx.measureText(text + " ").width + (parseFloat(ms0.letterSpacing) || 0) * (text.length + 1);
    var count = Math.max(4, Math.ceil(1.5 * (inner.right - inner.left) / Math.max(once, 1)));
    meta.textContent = new Array(count).fill(text).join(" ");
    var range = document.createRange();
    range.selectNodeContents(meta);
    var left = Infinity, right = -Infinity;
    Array.prototype.forEach.call(range.getClientRects(), function (q) { if (q.width > 0) { left = Math.min(left, q.left); right = Math.max(right, q.right); } });
    var t = title.getBoundingClientRect();
    var m = meta.getBoundingClientRect();
    var ms = getComputedStyle(meta);
    out.push({ card: row.closest("[data-card]").getAttribute("data-card"), below: m.top >= (t.top + t.bottom) / 2,
      past: isFinite(left) ? +Math.max(right - inner.right, inner.left - left, 0).toFixed(1) : 0,
      cut: ms.textOverflow === "ellipsis" || meta.scrollWidth > meta.clientWidth + 1, lines: lines(title), before: before });
    meta.innerHTML = kept;
  });
  return out;
}

/* #117: each Overview limit card at its widest, read and put back: made critical, its figure 100 % as the page writes it, its
 * reset time the widest the page writes for a weekday at 22:59 (10:59 PM on a 12-hour clock: English's "SAT 10:59 PM"), its
 * chip the widest of the catalog's six pace words (PACE_WORDS, solid: English's is "Ahead of pace", limit.pace.ahead; since
 * #108, as another language's may be another: Turkish's is "unused"). Then: how far its facts' words and the chip's frame run past
 * the card (its inner box, as measure() judges words that leave a card) at either side (past); the least gap between the
 * figure's box (its critical highlight included) and a fact's words or the chip's frame beside it, negative where they cross
 * (gap; null when every fact sits under the figure, under); how far the chip's words run out of its frame (out) and how many
 * lines they take (lines); how far the card cuts its content off at the bottom (clip), and the card's height so (h). A
 * look that hides the chip (night_city) gives no chip frame and no lines. The review added: how many lines the reset time's
 * words take (timeLines; 0 where the look hides the time, edgerun), and where every fact sits under the figure the least
 * distance from the figure's box down to a fact's words or the chip's frame (drop; null beside). factsStress(true) reads
 * each card as the page shows it, nothing changed (the probe's normal look at 1200 and 1060 px). [{card, figure, time,
 * chip, under, past, gap, out, lines, clip, h, timeLines, drop}] for each limit card shown. */
function factsStress(asShown) {
  var PACE_WORDS = ["limit.pace.ahead", "limit.pace.unused", "limit.pace.no_draw", "limit.pace.under", "limit.pace.on", "limit.pace.no_clock"];
  var out = [];
  var F = window.MonitorFormats && window.MonitorFormats.active ? window.MonitorFormats.active() : null;
  var words = window.USAGE_MONITOR_WORDS;
  var r1 = function (v) { return Math.round(v * 10) / 10; };
  var rects = function (el) {
    var range = document.createRange();
    range.selectNodeContents(el);
    return Array.prototype.filter.call(range.getClientRects(), function (q) { return q.width > 0 && q.height > 0; });
  };
  Array.prototype.forEach.call(document.querySelectorAll("#main .nm-grid > [data-limit]"), function (card) {
    var inner = card.querySelector(":scope > .nm-card-in");
    var big = card.querySelector(".nm-row2 > .nm-big");
    var facts = card.querySelector(".nm-row2 > .nm-facts");
    if (!inner || !big || !facts || !big.getClientRects().length) { return; }
    var time = facts.querySelector("b");
    var chip = facts.querySelector(".nm-chip");
    var kept = { cls: card.className, big: big.innerHTML, time: time ? time.innerHTML : null,
      chip: chip ? [chip.className, chip.innerHTML, chip.getAttribute("lang"), chip.getAttribute("data-tone")] : null };
    if (!asShown) {
      card.classList.remove("is-warn");
      card.classList.add("is-crit");
      big.textContent = F ? F.percent("100") : "100%";
      // Starbase writes a figure's sign as an element of its own, set smaller (#66): so the widest figure is written too
      if (kept.big.indexOf("<small>") >= 0) { big.innerHTML = big.innerHTML.replace("%", "<small>%</small>"); }
    }
    if (time && !asShown) {
      // the widest of the week's days at 22:59, in the case the page shows (English's are capitals already)
      var caps = time.textContent === time.textContent.toUpperCase();
      var widest = "SAT 10:59 PM", most = -1;
      for (var day = 19; day <= 25 && F; day++) {
        var text = F.dayClock(new Date(2026, 9, day, 22, 59));
        time.textContent = caps ? F.upper(text) : text;
        if (time.getBoundingClientRect().width > most) { most = time.getBoundingClientRect().width; widest = time.textContent; }
      }
      time.textContent = widest;
    }
    if (chip && !asShown) {
      chip.className = "nm-chip solid";
      chip.setAttribute("data-tone", "warn");
      var ruler = document.createRange();
      var say = function (line) {
        if (line.lang !== document.documentElement.lang) { chip.setAttribute("lang", line.lang); } else { chip.removeAttribute("lang"); }
        chip.textContent = line.text;
      };
      var longest = null, span = -1;
      (words ? PACE_WORDS.map(function (key) { return words.line(key); }) : [{ text: "Ahead of pace", lang: "en" }]).forEach(function (line) {
        say(line);
        ruler.selectNodeContents(chip);
        var run = Array.prototype.reduce.call(ruler.getClientRects(), function (sum, q) { return sum + q.width; }, 0);
        if (run > span) { span = run; longest = line; }
      });
      say(longest);
    }
    var room = inner.getBoundingClientRect();
    var fig = big.getBoundingClientRect();
    var boxes = [];
    Array.prototype.forEach.call(facts.children, function (el) { boxes = boxes.concat(rects(el)); });
    var shown = chip && chip.getClientRects().length > 0;
    if (shown) { boxes.push(chip.getBoundingClientRect()); }
    var past = 0, gap = null, under = true, stacked = [];
    boxes.forEach(function (q) {
      past = Math.max(past, q.right - room.right, room.left - q.left);
      if (q.top < fig.bottom - 0.5 && q.bottom > fig.top + 0.5) {
        var apart = Math.max(q.left - fig.right, fig.left - q.right);
        // a note stacked under (or over) the figure, in its columns, whose line box (not its words) reaches less than half its
        // height into the figure's: Starbase's share under its plate when the figure is wide. Neither a fact beside the figure
        // nor one the drop under it is measured to (#73's QA, pages-21)
        if (apart < 0 && Math.min(q.bottom, fig.bottom) - Math.max(q.top, fig.top) < (q.bottom - q.top) / 2) { stacked.push(q); return; }
        under = false;
        gap = gap === null ? apart : Math.min(gap, apart);
      }
    });
    var chipOut = 0, chipLines = 0;
    if (shown) {
      var frame = chip.getBoundingClientRect();
      var tops = [];
      rects(chip).forEach(function (q) {
        chipOut = Math.max(chipOut, q.right - frame.right, frame.left - q.left);
        if (!tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); }
      });
      chipLines = tops.length;
      chipOut = Math.max(chipOut, chip.scrollWidth - chip.clientWidth);
    }
    // the review: the reset time's lines, and how far under the figure the facts sit where they all sit under it
    var timeTops = [];
    if (time) { rects(time).forEach(function (q) { if (!timeTops.some(function (t) { return Math.abs(t - q.top) < 2; })) { timeTops.push(q.top); } }); }
    var drop = null;
    if (under) { boxes.forEach(function (q) { if (stacked.indexOf(q) < 0) { drop = drop === null ? q.top - fig.bottom : Math.min(drop, q.top - fig.bottom); } }); }
    out.push({ card: card.getAttribute("data-card"), figure: big.textContent, time: time ? time.textContent : null,
      chip: chip ? chip.textContent : null, under: under, past: r1(Math.max(past, 0)), gap: gap === null ? null : r1(gap),
      out: r1(Math.max(chipOut, 0)), lines: chipLines, clip: inner.scrollHeight - inner.clientHeight, h: r1(card.getBoundingClientRect().height),
      timeLines: timeTops.length, drop: drop === null ? null : r1(drop) });
    if (asShown) { return; }
    card.className = kept.cls;
    big.innerHTML = kept.big;
    if (time) { time.innerHTML = kept.time; }
    if (chip) {
      chip.className = kept.chip[0];
      chip.innerHTML = kept.chip[1];
      if (kept.chip[2] === null) { chip.removeAttribute("lang"); } else { chip.setAttribute("lang", kept.chip[2]); }
      if (kept.chip[3] === null) { chip.removeAttribute("data-tone"); } else { chip.setAttribute("data-tone", kept.chip[3]); }
    }
  });
  return out;
}

/* #117 and #118: the Overview as it is laid out, which tests/fixtures/overview_layout_english.json records (the stand-in's
 * layout step): #main's client and scroll heights, the grid's box and rows, and each card of the grid (by its data-card) with
 * its box and the words of every element in it that has words of its own, each line as high as its line box (as measure()'s
 * textRect reads them). A chart's texts and words marked aria-hidden count too: they take room. Each element is keyed by its
 * path in the card, each step its tag, at most two of its classes and its place among its parent's elements (1: the first),
 * so no two elements share a key. Boxes are [left, top, right, bottom] in px from #main's top left (its scroll added), to
 * 0.1 px, and the words' fifth number is their lines: {main: [ch, sh], grid, rows, cards: {name: {box, words: {path: [l, t,
 * r, b, lines]}}}}; null without a grid. */
function layout() {
  var main = document.getElementById("main");
  var grid = main ? main.querySelector(".nm-grid") : null;
  if (!grid) { return null; }
  var origin = main.getBoundingClientRect();
  var dx = main.scrollLeft - origin.left, dy = main.scrollTop - origin.top;
  var r1 = function (v) { return Math.round(v * 10) / 10; };
  var box = function (b) { return [r1(b.left + dx), r1(b.top + dy), r1(b.right + dx), r1(b.bottom + dy)]; };
  var hidden = function (el) {
    for (var n = el; n && n.nodeType === 1; n = n.parentElement) {
      var cs = getComputedStyle(n);
      if (cs.display === "none" || cs.visibility === "hidden" || cs.visibility === "collapse") { return true; }
    }
    return false;
  };
  var words = function (el) {
    var r = null, tops = [];
    var lh = parseFloat(getComputedStyle(el).lineHeight);
    Array.prototype.forEach.call(el.childNodes, function (n) {
      if (n.nodeType !== 3 || !n.nodeValue.trim()) { return; }
      var range = document.createRange();
      range.selectNodeContents(n);
      Array.prototype.forEach.call(range.getClientRects(), function (q) {
        if (q.width <= 0) { return; }
        if (!tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); }
        var trim = lh > 0 && q.height > lh ? (q.height - lh) / 2 : 0;
        var top = q.top + trim, bottom = q.bottom - trim;
        r = r ? { left: Math.min(r.left, q.left), right: Math.max(r.right, q.right), top: Math.min(r.top, top), bottom: Math.max(r.bottom, bottom) }
          : { left: q.left, right: q.right, top: top, bottom: bottom };
      });
    });
    return r ? box(r).concat([tops.length]) : null;
  };
  var step = function (el) {
    var cls = Array.prototype.filter.call(el.classList, function (c) { return /^(nm-|mon-|nc-|k$|v$|l$|fc$|t$|d$)/.test(c); }).slice(0, 2);
    return el.tagName.toLowerCase() + (cls.length ? "." + cls.join(".") : "") + ":" + (Array.prototype.indexOf.call(el.parentElement.children, el) + 1);
  };
  var cards = {};
  Array.prototype.forEach.call(grid.querySelectorAll(":scope > [data-card]"), function (card) {
    var own = {};
    Array.prototype.forEach.call(card.querySelectorAll("*"), function (el) {
      if (el.closest("script, style, .nm-sr") || hidden(el)) { return; }
      var w = words(el);
      if (!w) { return; }
      var path = [];
      for (var n = el; n !== card; n = n.parentElement) { path.unshift(step(n)); }
      own[path.join(">")] = w;
    });
    cards[card.getAttribute("data-card")] = { box: box(card.getBoundingClientRect()), words: own };
  });
  return { main: [main.clientHeight, main.scrollHeight], grid: box(grid.getBoundingClientRect()),
    rows: getComputedStyle(grid).gridTemplateRows.split(" ").map(function (v) { return r1(parseFloat(v)); }), cards: cards };
}

/* The boot catchBoot() kept, and whether one began and whether the page asks for reduced motion (no boot plays then). */
function bootCaught() {
  var state = window.__bootCatch || null;
  return { installed: !!state, began: !!state && state.began, frame: state ? state.frame : null,
    reduced: window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    lang: document.documentElement.lang };
}

/* #115: ten words of ten letters, longer on a button than any translation of Keep or Revert (trialChecks' stress). */
var TRIAL_STRESS = new Array(11).join("Wwwwwwwwww ").trim();

/* #115: the language prompt (#language-trial) as it is drawn now, for the stand-in's trial step and the real-web-view tests.
 * shown: the prompt is on screen; bootUp: an opening is up (html[data-fx-boot] or FX.boot.active) or its overlay is still
 * drawn as it leaves (#115's review), when the prompt must not be; box: the prompt's box and the window; inside: the box
 * inside the window; problems: an element of the prompt wider or taller than its box where the box cannot grow, a text
 * that leaves the box, words drawn over other words, a button's line outside its button; focus: the focused element's
 * data-action; halves: each half's data-trial-half and lang; titles: each title as stored (textContent), as shown
 * (innerText) and its text-transform; buttons: each button's lines and height; modal: role, aria-modal and the page
 * behind inert; keys (#140): what each button draws past its box (reach: its plate and, where drawn, its focus ring, before
 * its own clip), the clip's margin, and where its drawing ends on the screen (drawn), each a problem where it reaches the
 * prompt's frame or, on a button of one or two lines (every real one), where its own clip cuts it.
 * With stress (a text of many words), each button's first line is written as it for the reading and put back after:
 * the buttons must wrap and grow inside the box, never run past it (#98's long-text rule). Uses nothing outside itself. */
function trialChecks(stress) {
  var root = document.getElementById("language-trial");
  var fx = window.USAGE_MONITOR_FX;
  var overlay = Array.prototype.some.call(document.querySelectorAll("#boot.is-on, .g-boot.is-on, .nc-boot.is-on, .sb-boot, .ov-boot.is-on"), function (el) {
    return !el.hidden && el.getClientRects().length > 0;
  });
  var bootUp = document.documentElement.hasAttribute("data-fx-boot") || !!(fx && fx.boot && fx.boot.active) || overlay;
  var out = { shown: false, bootUp: bootUp, window: [window.innerWidth, window.innerHeight], problems: [] };
  if (!root || !root.getClientRects().length || getComputedStyle(root).display === "none") {
    return out;
  }
  var boxEl = root.querySelector(".nm-trial-box");
  if (!boxEl) {
    out.problems.push("no .nm-trial-box");
    return out;
  }
  var kept = [];
  if (typeof stress === "string") {
    Array.prototype.forEach.call(boxEl.querySelectorAll(".nm-trial-actions .nm-btn > span:first-child"), function (s) {
      kept.push([s, s.innerHTML]);
      s.textContent = stress;
    });
  }
  try {
    var r = function (q) { return { left: +q.left.toFixed(1), top: +q.top.toFixed(1), right: +q.right.toFixed(1), bottom: +q.bottom.toFixed(1) }; };
    var box = boxEl.getBoundingClientRect();
    out.shown = true;
    out.box = r(box);
    out.inside = box.left >= -0.5 && box.top >= -0.5 && box.right <= window.innerWidth + 0.5 && box.bottom <= window.innerHeight + 0.5;
    var name = function (el) {
      var cls = Array.prototype.filter.call(el.classList, function (c) { return /^nm-/.test(c); }).slice(0, 2);
      return el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") + (cls.length ? "." + cls.join(".") : "") +
        (el.hasAttribute("data-action") ? "[" + el.getAttribute("data-action") + "]" : "");
    };
    // How far an element's own content, its words and the elements in it (each by its margin box, the place the layout gave
    // it), runs past its padding box at a side. scrollWidth counts a look's drawn plate too (a pseudo-element set inside a
    // button, a slanted key's corners) and a button's box round its plate (Empire's, whose negative margins keep the plate
    // on the line), which is not content (#73's QA, pages-13)
    var spill = function (el) {
      var b = el.getBoundingClientRect();
      var left = b.left + el.clientLeft, right = left + el.clientWidth, most = 0;
      var walk = function (node) {
        Array.prototype.forEach.call(node.childNodes, function (n) {
          var rects = [];
          if (n.nodeType === 3 && n.nodeValue.trim()) {
            var range = document.createRange();
            range.selectNodeContents(n);
            rects = range.getClientRects();
          } else if (n.nodeType === 1 && n.getClientRects().length) {
            var q = n.getBoundingClientRect(), m = getComputedStyle(n);
            rects = [{ left: q.left - (parseFloat(m.marginLeft) || 0), right: q.right + (parseFloat(m.marginRight) || 0), width: q.width }];
            walk(n);
          }
          Array.prototype.forEach.call(rects, function (q) { if (q.width > 0) { most = Math.max(most, q.right - right, left - q.left); } });
        });
      };
      walk(el);
      return most;
    };
    var runs = [];
    Array.prototype.forEach.call(boxEl.querySelectorAll("*"), function (el) {
      if (!el.getClientRects().length) { return; }
      var cs = getComputedStyle(el);
      var keeps = cs.overflowY !== "visible" || el.tagName === "BUTTON" || /^H\d$/.test(el.tagName);   // a box that does not grow with its words
      if (el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0 && spill(el) > 1) {
        out.problems.push(name(el) + " runs " + Math.round(spill(el)) + " px wider than its box");
      }
      if (keeps && el.scrollHeight > el.clientHeight + 1 && el.clientHeight > 0) {
        out.problems.push(name(el) + " runs " + (el.scrollHeight - el.clientHeight) + " px taller than its box");
      }
      Array.prototype.forEach.call(el.childNodes, function (n) {
        if (n.nodeType !== 3 || !n.nodeValue.trim()) { return; }
        var range = document.createRange();
        range.selectNodeContents(n);
        Array.prototype.forEach.call(range.getClientRects(), function (q) {
          if (q.width <= 0) { return; }
          runs.push({ el: el, q: q });
          if (q.left < box.left - 0.5 || q.right > box.right + 0.5 || q.top < box.top - 0.5 || q.bottom > box.bottom + 0.5) {
            out.problems.push(name(el) + " \"" + n.nodeValue.trim().slice(0, 40) + "\" leaves the prompt's box");
          }
          var button = el.closest("button");
          if (button) {
            var b = button.getBoundingClientRect();
            if (q.left < b.left - 0.5 || q.right > b.right + 0.5 || q.top < b.top - 0.5 || q.bottom > b.bottom + 0.5) {
              out.problems.push(name(button) + "'s line \"" + n.nodeValue.trim().slice(0, 40) + "\" leaves the button");
            }
          }
        });
      });
    });
    for (var i = 0; i < runs.length; i++) {
      for (var j = i + 1; j < runs.length; j++) {
        var a = runs[i].q, b2 = runs[j].q;
        var w = Math.min(a.right, b2.right) - Math.max(a.left, b2.left);
        var h = Math.min(a.bottom, b2.bottom) - Math.max(a.top, b2.top);
        if (w > 1 && h > Math.min(a.height, b2.height) / 3 && runs[i].el !== runs[j].el && !runs[i].el.contains(runs[j].el) && !runs[j].el.contains(runs[i].el)) {
          out.problems.push(name(runs[i].el) + " and " + name(runs[j].el) + " are drawn over each other");
        }
      }
    }
    // #140: what each button draws besides its words: a plate or an edge a look sets in its ::before or ::after (placed
    // absolutely, with its transform: Republic's leans 35 degrees) and, where it is drawn, that one's outline (Republic's focus
    // ring), each corner of it moved by the transform about its origin; then as much of it as the button's own clip shows
    // (overflow: clip and its margin, or hidden). None of it may reach the prompt's frame (the box's padding box: past it, the
    // box cuts it or it lies on the line). A button of one or two lines, every real one, is drawn whole: its clip leaves its
    // drawing AA px more for a slanted edge's anti-aliasing (a clip 1 px past Republic's ring cut a pixel of it, #140's critic)
    var AA = 1.5;
    var frame = { left: box.left + boxEl.clientLeft, top: box.top + boxEl.clientTop };
    frame.right = frame.left + boxEl.clientWidth;
    frame.bottom = frame.top + boxEl.clientHeight;
    var r2 = function (v) { return Math.round(v * 10) / 10; };
    out.keys = Array.prototype.map.call(boxEl.querySelectorAll(".nm-trial-actions .nm-btn"), function (btn) {
      var kb = btn.getBoundingClientRect(), bs = getComputedStyle(btn);
      var pad = { left: kb.left + btn.clientLeft, top: kb.top + btn.clientTop };
      pad.right = pad.left + btn.clientWidth;
      pad.bottom = pad.top + btn.clientHeight;
      var reach = { left: 0, right: 0, top: 0, bottom: 0 };
      ["::before", "::after"].forEach(function (which) {
        var ps = getComputedStyle(btn, which);
        if (ps.content === "none" || ps.content === "normal" || ps.display === "none" || ps.position !== "absolute") { return; }
        var x0 = pad.left + parseFloat(ps.left), y0 = pad.top + parseFloat(ps.top);
        var x1 = ps.right === "auto" ? x0 + parseFloat(ps.width) : pad.right - parseFloat(ps.right);
        var y1 = ps.bottom === "auto" ? y0 + parseFloat(ps.height) : pad.bottom - parseFloat(ps.bottom);
        if (!isFinite(x0 + x1 + y0 + y1)) { return; }
        var grow = ps.outlineStyle !== "none" ? Math.max(0, (parseFloat(ps.outlineWidth) || 0) + (parseFloat(ps.outlineOffset) || 0)) : 0;
        var m2 = /^matrix\(([^)]+)\)/.exec(ps.transform), m3 = /^matrix3d\(([^)]+)\)/.exec(ps.transform);
        var t = m2 ? m2[1].split(",").map(parseFloat) : [1, 0, 0, 1, 0, 0];
        if (m3) { var v = m3[1].split(",").map(parseFloat); t = [v[0], v[1], v[4], v[5], v[12], v[13]]; }
        var o = ps.transformOrigin.split(" ").map(parseFloat), ox = x0 + o[0], oy = y0 + o[1];
        [[x0 - grow, y0 - grow], [x1 + grow, y0 - grow], [x0 - grow, y1 + grow], [x1 + grow, y1 + grow]].forEach(function (c) {
          var dx = c[0] - ox, dy = c[1] - oy, X = ox + t[0] * dx + t[2] * dy + t[4], Y = oy + t[1] * dx + t[3] * dy + t[5];
          reach.left = Math.max(reach.left, pad.left - X);
          reach.right = Math.max(reach.right, X - pad.right);
          reach.top = Math.max(reach.top, pad.top - Y);
          reach.bottom = Math.max(reach.bottom, Y - pad.bottom);
        });
      });
      var clipped = bs.overflowX !== "visible" || bs.overflowY !== "visible";
      var margin = clipped && bs.overflowX === "clip" ? parseFloat(bs.overflowClipMargin) || 0 : 0;
      var shown = function (side) { return clipped ? Math.min(reach[side], margin) : reach[side]; };
      var drawn = { left: pad.left - shown("left"), right: pad.right + shown("right"), top: pad.top - shown("top"), bottom: pad.bottom + shown("bottom") };
      var tops = [];
      Array.prototype.forEach.call(btn.querySelectorAll("span"), function (sp) {
        var q = sp.getBoundingClientRect();
        if (q.height > 0) {
          var range = document.createRange();
          range.selectNodeContents(sp);
          Array.prototype.forEach.call(range.getClientRects(), function (l) { if (l.width > 0 && !tops.some(function (t0) { return Math.abs(t0 - l.top) < 2; })) { tops.push(l.top); } });
        }
      });
      var past = Math.max(frame.left - drawn.left, drawn.right - frame.right, frame.top - drawn.top, drawn.bottom - frame.bottom);
      if (past > 0.5) {
        out.problems.push(name(btn) + "'s drawing (its plate or its ring) reaches " + r2(past) + " px past the prompt's frame");
      }
      var most = Math.max(reach.left, reach.right, reach.top, reach.bottom);
      if (clipped && tops.length <= 2 && most > 0 && most + AA > margin) {
        out.problems.push(name(btn) + " (" + tops.length + " lines) is cut by its own clip: its drawing reaches " + r2(most) + " px past its box, the clip " + margin + " px");
      }
      return { action: btn.getAttribute("data-action"), lines: tops.length, margin: clipped ? margin : null,
        reach: { left: r2(reach.left), right: r2(reach.right), top: r2(reach.top), bottom: r2(reach.bottom) },
        drawn: { left: r2(drawn.left - frame.left), right: r2(frame.right - drawn.right) } };
    });
    var focused = document.activeElement;
    out.focus = focused && focused.getAttribute ? (focused.getAttribute("data-action") || focused.id || focused.tagName.toLowerCase()) : null;
    out.halves = Array.prototype.map.call(root.querySelectorAll("[data-trial-half]"), function (h) {
      return { half: h.getAttribute("data-trial-half"), lang: h.closest("[lang]").getAttribute("lang") };
    });
    out.titles = Array.prototype.map.call(root.querySelectorAll(".nm-trial-t"), function (t) {
      return { stored: t.textContent, shown: t.innerText, transform: getComputedStyle(t).textTransform };
    });
    out.buttons = Array.prototype.map.call(root.querySelectorAll(".nm-trial-actions .nm-btn"), function (b) {
      var tops = [];
      Array.prototype.forEach.call(b.querySelectorAll("span"), function (s) {
        var q = s.getBoundingClientRect();
        if (q.height > 0 && !tops.some(function (t) { return Math.abs(t - q.top) < 2; })) { tops.push(q.top); }
      });
      return { action: b.getAttribute("data-action"), spans: b.querySelectorAll("span").length, lines: tops.length,
        height: +b.getBoundingClientRect().height.toFixed(1) };
    });
    var content = document.querySelector("#screen > .nm-content");
    out.modal = { role: root.getAttribute("role"), ariaModal: root.getAttribute("aria-modal"), inert: !!(content && content.inert) };
  } finally {
    kept.forEach(function (k) { k[0].innerHTML = k[1]; });
  }
  return out;
}

if (typeof module !== "undefined") {
  module.exports = { settled: settled, DESIGNED_CUTS: DESIGNED_CUTS, NEVER_CUT: NEVER_CUT, BAR_FLOOR: BAR_FLOOR, measure: measure,
    regions: regions, readCaps: readCaps, CSS_CAPS: CSS_CAPS, CAPS_STATE_BOUND: CAPS_STATE_BOUND,
    CAPS_STATE_BOUND_STATS: CAPS_STATE_BOUND_STATS, CAPS_STATE_BOUND_FORMS: CAPS_STATE_BOUND_FORMS, writeLines: writeLines,
    readUpdate: readUpdate, header: header, figureFaults: figureFaults, chips: chips, meterStress: meterStress, burnStress: burnStress, navStress: navStress, navTabs: navTabs, navAge: navAge,
    sentenceStress: sentenceStress, GUARD_WORD: GUARD_WORD, guardStress: guardStress, rooms: rooms, CHART_TOLERANCE: CHART_TOLERANCE, chartText: chartText, chartLabels: chartLabels,
    EXPORT_LINES: EXPORT_LINES, exportLines: exportLines, STATUS_LINES: STATUS_LINES, ACCENT_WIDTH: ACCENT_WIDTH, GATES_ACCENTS: GATES_ACCENTS,
    ROW_WORDS_MIN: ROW_WORDS_MIN, formChecks: formChecks,
    readWords: readWords, WORD_HOSTS: WORD_HOSTS, wordHosts: wordHosts, metaRows: metaRows, catchBoot: catchBoot, bootCaught: bootCaught, gatesTips: gatesTips,
    oneCase: oneCase };
}

/* #123: Settings' status line (#set-status, #main's last part) where it sits in #main, the page's scroll box. Px are the
 * window's (box, words: top, bottom) and #main's content's (inTop, inBottom: from the content's top edge, whatever the
 * scroll). inView: its words inside #main's visible part (0.5 px); gap: from the line's bottom to that part's bottom edge;
 * room: from its words' bottom to its own; lastCard: the lowest card's bottom (content). hits: at three points of its box
 * (where the box is inside the window), whether the element drawn there is the line; covered: the controls its box covers
 * (a switch by its whole switch). fx: each animation or transition on the line, in it or on #main since statusPinSaved(true). */
function statusPin() {
  var main = document.getElementById("main");
  var line = document.getElementById("set-status");
  if (!main || !line) { return null; }
  var r2 = function (v) { return Math.round(v * 100) / 100; };
  var mr = main.getBoundingClientRect();
  var visTop = mr.top + main.clientTop;
  var visBottom = visTop + main.clientHeight;
  var inContent = function (y) { return r2(y - visTop + main.scrollTop); };
  var b = line.getBoundingClientRect();
  var range = document.createRange();
  range.selectNodeContents(line);
  var rects = Array.prototype.filter.call(range.getClientRects(), function (q) { return q.width > 0 && q.height > 0; });
  var words = null, lines = 0;
  if (rects.length) {
    var top = Math.min.apply(null, rects.map(function (q) { return q.top; }));
    var bottom = Math.max.apply(null, rects.map(function (q) { return q.bottom; }));
    words = { top: r2(top), bottom: r2(bottom), h: r2(bottom - top), inTop: inContent(top), inBottom: inContent(bottom) };
    var tops = rects.map(function (q) { return q.top; }).sort(function (x, y) { return x - y; });
    lines = 1 + tops.filter(function (t, i) { return i > 0 && t - tops[i - 1] > 4; }).length;
  }
  var last = 0;
  Array.prototype.forEach.call(main.querySelectorAll(".nm-card"), function (card) {
    if (card.getClientRects().length) { last = Math.max(last, card.getBoundingClientRect().bottom); }
  });
  var st = getComputedStyle(line);
  var style = {};
  ["position", "z-index", "flex-shrink", "background-color", "padding-top", "padding-bottom", "margin-top", "margin-bottom",
    "box-shadow", "text-transform", "color", "font", "letter-spacing", "min-height"].forEach(function (p) { style[p] = st.getPropertyValue(p); });
  var alpha = (function (c) {
    var m = /\/\s*([\d.]+)(%?)\s*\)$/.exec(c);
    if (m) { return m[2] ? +m[1] / 100 : +m[1]; }
    m = /^rgba\([^,]+,[^,]+,[^,]+,\s*([\d.]+)\)$/.exec(c);
    if (m) { return +m[1]; }
    return c === "transparent" ? 0 : 1;
  })(st.backgroundColor);
  var name = function (el) {
    if (!el) { return null; }
    if (el.id) { return "#" + el.id; }
    var cls = typeof el.className === "string" && el.className.trim() ? "." + el.className.trim().split(/\s+/).join(".") : "";
    return el.tagName.toLowerCase() + cls;
  };
  var hits = null;
  if (b.height > 3 && b.top >= 0 && b.bottom <= innerHeight + 0.5 && b.left >= 0 && b.right <= innerWidth + 0.5) {
    hits = [[b.left + 3, b.bottom - 2], [(b.left + b.right) / 2, (b.top + b.bottom) / 2], [b.right - 3, b.top + 1]].map(function (p) {
      var el = document.elementFromPoint(p[0], p[1]);
      return { on: !!el && (el === line || line.contains(el)), at: name(el) };
    });
  }
  var covered = [];
  Array.prototype.forEach.call(main.querySelectorAll('input:not([type="hidden"]), select, textarea, button, a[href], summary, [tabindex]:not([tabindex="-1"])'), function (el) {
    if (el.disabled || line.contains(el) || !el.getClientRects().length) { return; }
    var r = (el.closest(".nm-toggle") || el).getBoundingClientRect();
    if (r.bottom > b.top + 0.5 && r.top < b.bottom - 0.5 && r.right > b.left && r.left < b.right && r.top < visBottom && r.bottom > visTop) {
      covered.push(el.getAttribute("data-key") || el.getAttribute("data-action") || el.getAttribute("data-theme-id") ||
        el.getAttribute("data-accent") || el.getAttribute("data-mode") || name(el));
    }
  });
  var ms = getComputedStyle(main);
  // #144: the page's end before #main's scroll height rounds it to a whole px: the lowest bottom of #main's parts in its flow
  // (the empty line is the last), each with its bottom margin, then #main's bottom padding. Read for the empty line, where
  // nothing in #main is stuck to its foot (a stuck line's box is drawn where it sticks, not where its flow ends)
  var flowEnd = -Infinity;
  Array.prototype.forEach.call(main.children, function (el) {
    var cs = getComputedStyle(el);
    if (cs.display === "none" || cs.position === "absolute" || cs.position === "fixed" || !el.getClientRects().length) { return; }
    flowEnd = Math.max(flowEnd, el.getBoundingClientRect().bottom + (parseFloat(cs.marginBottom) || 0));
  });
  var themes = [];
  Array.prototype.forEach.call(main.querySelectorAll(".nm-theme[data-theme-id]"), function (el) {
    var id = el.getAttribute("data-theme-id");
    if (themes.indexOf(id) < 0) { themes.push(id); }
  });
  return {
    vw: innerWidth, vh: innerHeight, dpr: devicePixelRatio, scrollTop: r2(main.scrollTop), scrollHeight: main.scrollHeight,
    exactEnd: isFinite(flowEnd) ? Math.round((flowEnd - visTop + main.scrollTop + parseFloat(ms.paddingBottom)) * 1000) / 1000 : null,
    themes: themes,
    clientHeight: main.clientHeight, visTop: r2(visTop), visBottom: r2(visBottom), padBottom: parseFloat(ms.paddingBottom),
    scrollPadBottom: ms.scrollPaddingBottom,
    box: { top: r2(b.top), bottom: r2(b.bottom), left: r2(b.left), right: r2(b.right), h: r2(b.height), inTop: inContent(b.top),
      inBottom: inContent(b.bottom) },
    words: words, lines: lines, lastCard: inContent(last),
    inView: words ? words.top >= visTop - 0.5 && words.bottom <= visBottom + 0.5 : null,
    gap: r2(visBottom - b.bottom), room: words ? r2(b.bottom - words.bottom) : null,
    style: style, alpha: alpha, role: line.getAttribute("role"), live: line.getAttribute("aria-live"), cls: line.className,
    lang: line.getAttribute("lang"), stored: line.textContent, shown: line.innerText, hits: hits, covered: covered,
    fx: (window.__statusPinFx || []).slice()
  };
}

/* #123: #main scrolled to its top, middle or end (where); the scroll offset it took. */
function statusPinScroll(where) {
  var main = document.getElementById("main");
  if (!main) { return null; }
  var most = main.scrollHeight - main.clientHeight;
  main.scrollTop = where === "end" ? most : where === "middle" ? Math.round(most / 2) : 0;
  return main.scrollTop;
}

/* #123: arm true: counts the status line's writes from now (and, once a page, records each animation or transition that
 * starts on the line, in it or on #main itself, for statusPin's fx); gives the line's text. Otherwise: whether the line was
 * written since and shows a line that is not "Saving ..." (its ellipsis): a save's last word, saved or not. */
function statusPinSaved(arm) {
  var line = document.getElementById("set-status");
  if (!line) { return false; }
  if (arm) {
    window.__statusPinWrites = 0;
    if (window.__statusPinWatch) { window.__statusPinWatch.disconnect(); }
    window.__statusPinWatch = new MutationObserver(function () { window.__statusPinWrites += 1; });
    window.__statusPinWatch.observe(line, { childList: true, characterData: true, subtree: true });
    if (!window.__statusPinFx) {
      window.__statusPinFx = [];
      ["animationstart", "transitionrun"].forEach(function (type) {
        document.addEventListener(type, function (e) {
          var on = document.getElementById("set-status");
          if (e.target === document.getElementById("main") || (on && (e.target === on || on.contains(e.target)))) {
            window.__statusPinFx.push(type + ":" + (e.animationName || e.propertyName) + "@" + (e.target.id || e.target.tagName.toLowerCase()));
          }
        }, true);
      });
    }
    return line.textContent;
  }
  var text = line.textContent;
  return window.__statusPinWrites > 0 && text !== "" && !/…|\.\.\./.test(text);
}

/* #123: the catalog's "Not saved: {reason}" written into the status line (its text, as an English page writes a line),
 * its reason a made-up one in English (the monitor's reasons are), repeated until the line takes at least want lines or
 * 16 times; what the line held is kept. want null: the kept line put back. Gives the lines, the repeats and the text. */
function statusPinLong(want) {
  var line = document.getElementById("set-status");
  if (!line) { return null; }
  var count = function () {
    var range = document.createRange();
    range.selectNodeContents(line);
    var tops = Array.prototype.filter.call(range.getClientRects(), function (q) { return q.width > 0 && q.height > 0; })
      .map(function (q) { return q.top; }).sort(function (x, y) { return x - y; });
    return tops.length ? 1 + tops.filter(function (t, i) { return i > 0 && t - tops[i - 1] > 4; }).length : 0;
  };
  if (want === null || want === undefined) {
    if (window.__statusPinKept !== undefined) { line.innerHTML = window.__statusPinKept; }
    window.__statusPinKept = undefined;
    return { lines: count(), repeats: 0, text: line.textContent };
  }
  if (window.__statusPinKept === undefined) { window.__statusPinKept = line.innerHTML; }
  var cat = window.MonitorI18n || {};
  var key = "settings.status.not_saved";
  var words = cat.strings && typeof cat.strings[key] === "string" ? cat.strings[key] : (cat.fallback || {})[key] || "Not saved: {reason}";
  var reason = "invalid value for setting 'quiet_hours_start': the monitor could not read it as a time of day";
  var k = 0;
  do {
    k += 1;
    line.textContent = words.replace("{reason}", new Array(k + 1).join(reason + "; ").slice(0, -2));
  } while (count() < want && k < 16);
  return { lines: count(), repeats: k, text: line.textContent };
}

/* #123: Tab past the status line. step "prepare": each control of #main in turn (after the first; one taller than the room
 * between #main's visible top and the line's top is skipped: no scroll can clear it) scrolled so its middle sits at the
 * middle of the line's box, until one reaches under the box; the control before it is focused without a scroll, so a Tab
 * moves to it. "focus": that control focused (focus() scrolls as Tab does). "read": the focused control's box (a switch: its
 * whole switch) against the line's and #main's visible part. */
function statusPinFocus(step) {
  var main = document.getElementById("main");
  var line = document.getElementById("set-status");
  if (!main || !line) { return null; }
  var r1 = function (v) { return Math.round(v * 10) / 10; };
  var shown = function (el) { return (el.closest(".nm-toggle") || el).getBoundingClientRect(); };
  var keyOf = function (el) {
    return el.getAttribute("data-key") || el.getAttribute("data-action") || el.getAttribute("data-theme-id") ||
      el.getAttribute("data-accent") || el.getAttribute("data-mode") || el.id || el.tagName.toLowerCase();
  };
  if (step === "prepare") {
    window.__statusPinTarget = null;
    var all = Array.prototype.filter.call(main.querySelectorAll('input:not([type="hidden"]), select, textarea, button, a[href], summary, [tabindex]:not([tabindex="-1"])'),
      function (el) { return !el.disabled && !line.contains(el) && el.getClientRects().length && getComputedStyle(el).visibility !== "hidden"; });
    var top0 = main.getBoundingClientRect().top + main.clientTop, skipped = 0;
    for (var i = 1; i < all.length; i++) {
      var r = shown(all[i]), bar = line.getBoundingClientRect();
      if (r.height > bar.top - top0 - 1) { skipped += 1; continue; }
      main.scrollTop += (r.top + r.bottom) / 2 - (bar.top + bar.bottom) / 2;
      r = shown(all[i]);
      bar = line.getBoundingClientRect();
      if (r.bottom > bar.top + 0.5 && r.top < bar.bottom - 0.5) {
        all[i - 1].focus({ preventScroll: true });
        window.__statusPinTarget = all[i];
        return { found: true, key: keyOf(all[i]), before: keyOf(all[i - 1]), tried: i, skipped: skipped, scrollTop: main.scrollTop,
          focused: document.activeElement === all[i - 1] };
      }
    }
    return { found: false, tried: all.length - 1, skipped: skipped };
  }
  if (step === "focus") {
    if (window.__statusPinTarget) { window.__statusPinTarget.focus(); }
    return !!window.__statusPinTarget;
  }
  var a = document.activeElement;
  if (!a || a === document.body || !main.contains(a)) { return { focused: false }; }
  var box = shown(a), bar2 = line.getBoundingClientRect(), mr = main.getBoundingClientRect();
  var visTop = mr.top + main.clientTop;
  return { focused: true, same: a === window.__statusPinTarget, key: keyOf(a), top: r1(box.top), bottom: r1(box.bottom),
    barTop: r1(bar2.top), visTop: r1(visTop), clear: box.bottom <= bar2.top + 0.5, inView: box.top >= visTop - 0.5 };
}

if (typeof module !== "undefined") {
  Object.assign(module.exports, { statusPin: statusPin, statusPinScroll: statusPinScroll, statusPinSaved: statusPinSaved,
    statusPinLong: statusPinLong, statusPinFocus: statusPinFocus });
}

/* #123 (critic 9): what could be drawn over Settings' status line, which has no z-index of its own. over: at points along its box
 * (its top and bottom edges and its middle, every 12 px; where the box is inside the window), each element that
 * elementsFromPoint finds above the line, with every part of #main made hit-testable for the reading (a decoration the pointer
 * passes through, pointer-events: none, included). raised: each element of #main, or its ::before or ::after, whose positive
 * z-index puts it in the line's own stacking layer (no stacking context between it and #main), so it would paint over the
 * bar wherever it scrolled under it. */
function statusPinOver() {
  var main = document.getElementById("main");
  var line = document.getElementById("set-status");
  if (!main || !line) { return null; }
  var name = function (el) {
    if (el.id) { return "#" + el.id; }
    var cls = typeof el.className === "string" && el.className.trim() ? "." + el.className.trim().split(/\s+/).join(".") : "";
    return el.tagName.toLowerCase() + cls;
  };
  var over = [];
  var b = line.getBoundingClientRect();
  var probe = document.createElement("style");
  probe.textContent = "#main *, #main *::before, #main *::after { pointer-events: auto !important; }";
  document.head.appendChild(probe);
  try {
    if (b.height > 3 && b.top >= 0 && b.bottom <= innerHeight + 0.5) {
      for (var x = b.left + 2; x < b.right - 1; x += 12) {
        [b.top + 1, (b.top + b.bottom) / 2, b.bottom - 2].forEach(function (y) {
          var all = document.elementsFromPoint(x, y);
          for (var i = 0; i < all.length && all[i] !== line && !line.contains(all[i]); i++) {
            if (over.indexOf(name(all[i])) < 0) { over.push(name(all[i])); }
          }
        });
      }
    }
  } finally {
    probe.remove();
  }
  var flexOrGrid = function (el) { return !!el && /flex|grid/.test(getComputedStyle(el).display); };
  var stacks = function (el) {
    var s = getComputedStyle(el);
    return (s.zIndex !== "auto" && (s.position !== "static" || flexOrGrid(el.parentElement))) || s.position === "fixed" ||
      s.position === "sticky" || +s.opacity < 1 || s.transform !== "none" || s.translate !== "none" || s.rotate !== "none" ||
      s.scale !== "none" || s.filter !== "none" || s.backdropFilter !== "none" || s.clipPath !== "none" ||
      (s.maskImage || "none") !== "none" || s.isolation === "isolate" || s.mixBlendMode !== "normal" ||
      /paint|layout|strict|content/.test(s.contain) || /transform|opacity|filter|z-index/.test(s.willChange) ||
      (s.containerType || "normal") !== "normal";
  };
  var raised = [];
  Array.prototype.forEach.call(main.querySelectorAll("*"), function (el) {
    if (el === line || line.contains(el)) { return; }
    [null, "::before", "::after"].forEach(function (pseudo) {
      var s = getComputedStyle(el, pseudo);
      if (pseudo && (s.content === "none" || s.content === "normal")) { return; }
      var host = pseudo ? el : el.parentElement;
      if (!(parseInt(s.zIndex, 10) > 0) || (s.position === "static" && !flexOrGrid(host))) { return; }
      for (var a = host; a && a !== main; a = a.parentElement) {
        if (stacks(a)) { return; }
      }
      raised.push(name(el) + (pseudo || "") + " z-index " + s.zIndex);
    });
  });
  return { over: over, raised: raised };
}

/* #123: the page's held clock moved on by ms: Date.now, which Settings' status line counts its seconds by, answers ms later
 * from now on (the stand-in holds the page's clock with Playwright's, the real-web-view tests with their held-clock script).
 * Gives the new time. */
function statusPinClock(ms) {
  var t = Date.now() + ms;
  Date.now = function () { return t; };
  return t;
}

if (typeof module !== "undefined") {
  Object.assign(module.exports, { statusPinOver: statusPinOver, statusPinClock: statusPinClock });
}

/* #123's review: a switch changed at #main's visible foot, before any line shows. step "prepare" (or "focus"): the switch kept
 * from the last call, else the first of a few switches whose saves change nothing else on the page, scrolled so its switch
 * ends 4 px above #main's visible bottom (one #main cannot scroll there is passed over); then the control before it in #main
 * focused without a scroll, for a Tab to reach it ("focus": the switch itself). Gives its key, its box's centre (where a
 * pointer clicks it), where a pointer can rest on the bar to come (rest), whether it is checked. "read": the switch against
 * the line's box (clear: its bottom at the line's top or above, 0.5 px; inView: its top in #main's visible part), what is
 * drawn at its box's centre (onBox: the switch), whether it has the focus and is checked, and whether the line matches
 * :hover. */
function statusPinFoot(step) {
  var main = document.getElementById("main");
  var line = document.getElementById("set-status");
  if (!main || !line) { return null; }
  var r1 = function (v) { return Math.round(v * 10) / 10; };
  var name = function (el) {
    if (!el) { return null; }
    if (el.id) { return "#" + el.id; }
    var cls = typeof el.className === "string" && el.className.trim() ? "." + el.className.trim().split(/\s+/).join(".") : "";
    return el.tagName.toLowerCase() + cls;
  };
  var visible = function () {
    var top = main.getBoundingClientRect().top + main.clientTop;
    return { top: top, bottom: top + main.clientHeight };
  };
  var boxOf = function (sw) { var t = sw.closest(".nm-toggle"); return t.querySelector(".box") || t; };
  if (step === "prepare" || step === "focus") {
    var all = Array.prototype.filter.call(main.querySelectorAll('input:not([type="hidden"]), select, textarea, button, a[href], summary, [tabindex]:not([tabindex="-1"])'),
      function (el) { return !el.disabled && !line.contains(el) && el.getClientRects().length && getComputedStyle(el).visibility !== "hidden"; });
    var keys = ["taskbar_text_fx", "taskbar_transparent_bg", "hide_floating_in_fullscreen", "float_text_fx", "float_transparent_bg"];
    var candidates = (window.__statusPinFoot ? [window.__statusPinFoot] : []).concat(keys.map(function (k) {
      return main.querySelector('.nm-toggle input[type="checkbox"][data-key="' + k + '"]');
    }));
    for (var i = 0; i < candidates.length; i++) {
      var sw = candidates[i];
      if (!sw || sw.disabled || all.indexOf(sw) < 1) { continue; }
      var t = sw.closest(".nm-toggle"), v = visible();
      main.scrollTop += t.getBoundingClientRect().bottom - (v.bottom - 4);
      var r = t.getBoundingClientRect();
      if (Math.abs(r.bottom - (v.bottom - 4)) > 1 || r.top < v.top + 40) { continue; }
      window.__statusPinFoot = sw;
      (step === "focus" ? sw : all[all.indexOf(sw) - 1]).focus({ preventScroll: true });
      var b = boxOf(sw).getBoundingClientRect(), mr = main.getBoundingClientRect();
      return { found: true, key: sw.getAttribute("data-key"), x: r1((b.left + b.right) / 2), y: r1((b.top + b.bottom) / 2),
        rest: { x: r1((mr.left + mr.right) / 2), y: r1(v.bottom - 10) }, checked: sw.checked, scrollTop: main.scrollTop };
    }
    return { found: false };
  }
  var kept = window.__statusPinFoot;
  if (!kept) { return { found: false }; }
  var toggle = kept.closest(".nm-toggle"), box = boxOf(kept);
  var tr = toggle.getBoundingClientRect(), br = box.getBoundingClientRect(), bar = line.getBoundingClientRect(), vis = visible();
  var hit = document.elementFromPoint((br.left + br.right) / 2, (br.top + br.bottom) / 2);
  var shows = line.textContent !== "";
  return { key: kept.getAttribute("data-key"), top: r1(tr.top), bottom: r1(tr.bottom), barTop: shows ? r1(bar.top) : null,
    visTop: r1(vis.top), visBottom: r1(vis.bottom), clear: !shows || tr.bottom <= bar.top + 0.5, inView: tr.top >= vis.top - 0.5,
    onBox: !!hit && toggle.contains(hit), hit: name(hit), focused: document.activeElement === kept, checked: kept.checked,
    hovered: line.matches(":hover"), stored: line.textContent, scrollTop: main.scrollTop };
}

if (typeof module !== "undefined") {
  Object.assign(module.exports, { statusPinFoot: statusPinFoot });
}

/* #122 and #124: their readers, kept apart from the list above. */
if (typeof module !== "undefined") {
  Object.assign(module.exports, { ODO_STRESS: ODO_STRESS, ODO_LONG: ODO_LONG, odometer: odometer, sidebar: sidebar });
  Object.assign(module.exports, { navJitter: navJitter, navJitterSeen: navJitterSeen });
}
if (typeof module !== "undefined") { Object.assign(module.exports, { COST_WIDEST: COST_WIDEST, COST_EXTRA: COST_EXTRA, costCard: costCard, costStress: costStress }); }    // #112
if (typeof module !== "undefined") { module.exports.layout = layout; }        // #117 and #118's layout step
if (typeof module !== "undefined") { module.exports.metaStress = metaStress; }        // #118's long notes on the Overview
if (typeof module !== "undefined") { module.exports.factsStress = factsStress; }        // #117's limit facts at their widest
if (typeof module !== "undefined") {
  module.exports.trialChecks = trialChecks;              // #115
  module.exports.TRIAL_STRESS = TRIAL_STRESS;
}

/* #126: the Overview's sub-tabs as the subtabs step reads them (page_probe.js): the head's box and its content box (headIn), the title's,
 * the sentence's (and its lines), the row's and each tab's (its word, whether it is cut, chosen, focused), every card's box in #main's coordinates, whether
 * the row overlaps the title or the sentence, and whether the head runs past its own box; and since Chris's answer 6 (2026-12-24)
 * the three re-counted cards' title lines (titles: cost, efficiency and models, each its title's and its note's [top in the card's
 * title row, height] and words), where a note under its title on one tab and beside it on another shows though the card keeps its
 * box; and since the review of that answer the cost card's figure (hero: the shown column's big figure, its words' middle in the
 * card, which is the middle of their line box whatever their size, their font size, and its plan, the share and its words: its
 * top and height in the card and whether it stands beside the figure). With today (args: true) the row is taken out of the page
 * for the reading and put back after it: the head as it was before #126. */
function subTabsRead(today) {
  var main = document.getElementById("main");
  var head = main ? main.querySelector(".nm-head") : null;
  if (!head) { return null; }
  var row = head.querySelector(".nm-subtabs");
  var next = row ? row.nextSibling : null;
  if (today && row) { row.remove(); }
  var origin = main.getBoundingClientRect();
  var dx = main.scrollLeft - origin.left, dy = main.scrollTop - origin.top;
  var r1 = function (v) { return Math.round(v * 10) / 10; };
  var box = function (el) { var b = el.getBoundingClientRect(); return [r1(b.left + dx), r1(b.top + dy), r1(b.right + dx), r1(b.bottom + dy)]; };
  var sub = head.querySelector(".nm-sub");
  var h1 = head.querySelector(".nm-h1");
  var lh = sub ? parseFloat(getComputedStyle(sub).lineHeight) : 0;
  var cards = {};
  Array.prototype.forEach.call(main.querySelectorAll(".nm-grid > [data-card]"), function (c) { cards[c.getAttribute("data-card")] = box(c); });
  // the re-counted cards' title lines: each part's top in its card's title row and its height (a note that goes under its title,
  // or takes another line, changes one of them), with its words for the step's message
  var titles = {};
  ["cost", "efficiency", "models"].forEach(function (key) {
    var card = main.querySelector('.nm-grid > [data-card="' + key + '"]');
    var t = card ? card.querySelector(".nm-card-in > .nm-card-t") : null;
    if (!t) { return; }
    var tb = t.getBoundingClientRect();
    var part = function (el) {
      if (!el) { return null; }
      var b = el.getBoundingClientRect();
      return { at: [r1(b.top - tb.top), r1(b.height)], words: el.textContent };
    };
    titles[key] = { title: part(t.querySelector(":scope > .nm-ttl")), note: part(t.querySelector(":scope > .nm-meta-t")) };
  });
  // the cost card's figure: on a tab the window's own column (ALL's stands hidden in the same cell, .nm-cost-room), on ALL its
  // only one; its words' middle and its plan's box in the card (null without a figure and a plan: a tab with nothing to count)
  var hero = null;
  var costCard = main.querySelector('.nm-grid > [data-card="cost"]');
  var col = costCard ? costCard.querySelector(".nm-cost.is-scope > .nm-cost-l:not(.nm-cost-room)") || costCard.querySelector(".nm-cost > .nm-cost-l") : null;
  var fig = col ? col.querySelector(":scope > .nm-hero > .nm-big.h") : null;
  var plan = col ? col.querySelector(":scope > .nm-hero > .nm-plan") : null;
  if (fig && plan && fig.firstChild) {
    var cb = costCard.getBoundingClientRect(), fb = fig.getBoundingClientRect(), pb = plan.getBoundingClientRect();
    var range = document.createRange();
    range.selectNodeContents(fig);
    var rects = Array.prototype.slice.call(range.getClientRects());
    if (rects.length) {
      var top = Math.min.apply(null, rects.map(function (r) { return r.top; })), bottom = Math.max.apply(null, rects.map(function (r) { return r.bottom; }));
      hero = { mid: r1((top + bottom) / 2 - cb.top), size: parseFloat(getComputedStyle(fig).fontSize), words: fig.textContent,
        plan: [r1(pb.top - cb.top), r1(pb.height)], beside: pb.top < fb.bottom - 1 && pb.bottom > fb.top + 1 };
    }
  }
  var over = function (a, b) {
    if (!a || !b) { return false; }
    var p = a.getBoundingClientRect(), q = b.getBoundingClientRect();
    return Math.min(p.right, q.right) - Math.max(p.left, q.left) > 0.5 && Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top) > 0.5;
  };
  var shown = row && !today;
  var hs = getComputedStyle(head), hb = box(head);
  var out = {
    head: hb, headH: r1(head.getBoundingClientRect().height), h1: h1 ? box(h1) : null, sub: sub ? box(sub) : null,
    // the head's content box (Chris's answer 3: its contents stand at its middle; a look's padding under its hairline is not head)
    headIn: [hb[0], r1(hb[1] + parseFloat(hs.borderTopWidth) + parseFloat(hs.paddingTop)), hb[2], r1(hb[3] - parseFloat(hs.borderBottomWidth) - parseFloat(hs.paddingBottom))],
    subLines: sub && lh > 0 ? Math.round(sub.getBoundingClientRect().height / lh) : null, row: shown ? box(row) : null,
    tabs: shown ? Array.prototype.map.call(row.querySelectorAll('[role="tab"]'), function (t) {
      return { scope: t.getAttribute("data-scope"), word: t.textContent, box: box(t), cut: t.scrollWidth > t.clientWidth + 1 || t.scrollHeight > t.clientHeight + 1,
        on: t.getAttribute("aria-selected") === "true", focused: document.activeElement === t };
    }) : [],
    overTitle: shown ? over(row, h1) : false, overSub: shown ? over(row, sub) : false, wide: head.scrollWidth > head.clientWidth + 1,
    cards: cards, titles: titles, hero: hero
  };
  if (today && row) { head.insertBefore(row, next); }
  return out;
}

/* The chosen tab's and an unchosen tab's colours (#126's subtabs step, under forced colours): [chosen, other], each
 * [background, color, border-left-color]. */
function subTabsColours() {
  var pick = function (sel) {
    var t = document.querySelector(sel);
    if (!t) { return null; }
    var cs = getComputedStyle(t);
    return [cs.backgroundColor, cs.color, cs.borderLeftColor];
  };
  return [pick('#main .nm-subtabs [aria-selected="true"]'), pick('#main .nm-subtabs [aria-selected="false"]')];
}
/* #126's subtabs step (the plan's critic, M8): the cost card with the widest figures the chosen sub-tab's window can show, as
 * costStress writes ALL's: the hero and each money tile the widest money figure costStress picks (in English the wider of
 * "$99.9K" and "$99.9M"; elsewhere of those and COST_WIDEST's three), the share of the cycle and a share tile the wider of
 * 9.9 % and 100 %, a count of requests 99,999 (a week of very heavy use); on ALL its multiple 99.9x, as costStress writes
 * it, so that the two are read alike. "put-back" writes back what was there. Returns what was written, or null with no
 * card. Evaluated with this file's source (costAsk), as costStress is. */
function subTabsStress(mode) {
  if (mode === "put-back") {
    var back = window.__subTabsStressBack;
    window.__subTabsStressBack = null;
    if (back) { back(); }
    return null;
  }
  var tab = document.querySelector('#main .nm-subtabs [aria-selected="true"]');
  var scope = tab ? tab.getAttribute("data-scope") : "all";
  var left = document.querySelector("#main #cost .nm-cost-l:not(.nm-cost-room)");
  var hero = left && left.querySelector(".nm-hero > .nm-big.h");
  var plan = left && left.querySelector(".nm-hero > .nm-plan > .nm-big.m");
  var figs = left ? Array.prototype.map.call(left.querySelectorAll(".nm-tiles > .nm-tile"), function (t) { return t.querySelector(".nm-big"); }) : [];
  if (!hero || figs.length !== 2 || !figs[0] || !figs[1]) { return null; }
  var F = window.MonitorFormats.active();
  var outside = document.documentElement.lang !== "en";
  var kept = [hero, figs[0], figs[1]].concat(plan ? [plan] : []).map(function (el) { return [el, el.innerHTML]; });
  var style = hero.getAttribute("style");
  window.__subTabsStressBack = function () {
    kept.forEach(function (k) { k[0].innerHTML = k[1]; });
    if (style === null) { hero.removeAttribute("style"); } else { hero.setAttribute("style", style); }
  };
  var widest = function (el, list) {
    var best = -1, pick = null;
    var range = document.createRange();
    list.forEach(function (s) {
      el.textContent = s;
      range.selectNodeContents(el);
      var w = range.getBoundingClientRect().width;
      if (w > best) { best = w; pick = s; }
    });
    return pick;
  };
  var money = widest(figs[0], [F.usd("99.9", { scale: 3, tight: true }), F.usd("99.9", { scale: 6, tight: true })]
    .concat(outside ? [COST_WIDEST.fr, COST_WIDEST.es, COST_WIDEST.tr] : []));
  var share = function (el) { return widest(el, [F.percent("9.9"), F.percent("100")]); };
  var kinds = scope === "session" ? ["count", "money"] : scope === "scoped" ? ["count", "share"] : ["money", "money"];
  var out = { scope: scope, hero: money, plan: null, tiles: [] };
  hero.textContent = money;
  hero.style.setProperty("--n", String(money.length));
  if (plan) { out.plan = scope === "all" ? F.number("99.9") + "\u00d7" : share(plan); plan.textContent = out.plan; }
  figs.forEach(function (el, i) {
    var s = kinds[i] === "count" ? F.number(99999) : kinds[i] === "share" ? share(el) : money;
    el.textContent = s;
    out.tiles.push(s);
  });
  return out;
}
/* #126's review: the chosen limit card's edge and an unchosen limit card's ([chosen, other], each [outline-style, outline-width,
 * outline-color, border-left-color, border-left-width]), under forced colours, where a look's fill, glow or rail is forced away. */
function subTabsCardEdges() {
  var pick = function (el) {
    if (!el) { return null; }
    var cs = getComputedStyle(el);
    return [cs.outlineStyle, cs.outlineWidth, cs.outlineColor, cs.borderLeftColor, cs.borderLeftWidth];
  };
  var cards = Array.prototype.slice.call(document.querySelectorAll('#main .nm-grid > .nm-card[data-limit]'));
  return [pick(cards.filter(function (c) { return c.hasAttribute("data-chosen"); })[0]), pick(cards.filter(function (c) { return !c.hasAttribute("data-chosen"); })[0])];
}
/* #126's review: how the cost card's pace line is drawn (5H, the scoped tab), or null with none: its stroke, and the opacity
 * and filter of the line and of the card's chart half (a look greys it with the limits by any of these when the reading is
 * old). */
function subTabsPace() {
  var half = document.querySelector('#main #cost .nm-cost-r.is-usage');
  var line = half ? half.querySelector('polyline.mon-line') : null;
  if (!half || !line) { return null; }
  var h = getComputedStyle(half), l = getComputedStyle(line);
  return { stroke: l.stroke, lineOpacity: l.opacity, lineFilter: l.filter, opacity: h.opacity, filter: h.filter };
}
/* #126 (Chris's answer 2 of 2026-12-24): what an element draws besides its words, and its words' colour, for the subtabs step's
 * hover check: {color, background, shadow, outline, each border (its width and style, and its colour where it is drawn), the
 * content of ::before and ::after, and what else would draw on its word or move it: its underline or other line, its words'
 * glow (text-shadow), filter, opacity and weight, and its box (left, top, width, height, as text)}, or null with no element.
 * The last six since a review of the answer found an underline or a glow passing the hover check (#126, 2026-12-24). */
function subTabsDrawn(sel) {
  var el = document.querySelector(sel);
  if (!el) { return null; }
  var cs = getComputedStyle(el);
  var side = function (s) {
    var w = cs.getPropertyValue("border-" + s + "-width"), style = cs.getPropertyValue("border-" + s + "-style");
    return w + " " + style + (parseFloat(w) > 0 && style !== "none" ? " " + cs.getPropertyValue("border-" + s + "-color") : "");
  };
  var b = el.getBoundingClientRect();
  var r1 = function (v) { return Math.round(v * 10) / 10; };
  return { color: cs.color, background: cs.backgroundColor + " " + cs.backgroundImage, shadow: cs.boxShadow,
    outline: cs.outlineStyle === "none" ? "none" : cs.outlineStyle + " " + cs.outlineWidth + " " + cs.outlineColor,
    top: side("top"), right: side("right"), bottom: side("bottom"), left: side("left"),
    before: getComputedStyle(el, "::before").content, after: getComputedStyle(el, "::after").content,
    line: cs.textDecorationLine, glow: cs.textShadow, filter: cs.filter, opacity: cs.opacity, weight: cs.fontWeight,
    box: [r1(b.left), r1(b.top), r1(b.width), r1(b.height)].join(" ") };
}
if (typeof module !== "undefined") {                                                                              // #126
  module.exports.subTabsRead = subTabsRead; module.exports.subTabsColours = subTabsColours; module.exports.subTabsStress = subTabsStress;
  module.exports.subTabsCardEdges = subTabsCardEdges; module.exports.subTabsPace = subTabsPace;                  // #126's review
  module.exports.subTabsDrawn = subTabsDrawn;                                                                       // Chris's answer 2
}
