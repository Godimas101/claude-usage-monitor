// Real-browser check of the shell, the header, the sidebar, Overview and Limits (#98), and Cost & value, Efficiency, History
// and the charts (#99), in every language the page is built for: the headless stand-in for the real-web-view tests in
// tests/test_server.py (the overflow probes, the CSS capitals, the clip test and the cost cards' heights), which builders
// cannot run because they open a WebView2 window.
//
// Not part of the pytest run (it needs Playwright for node and a Chromium). It starts dev servers itself (ui/devserver.py's
// make_server, in a Python of their own, with its made-up supporters list, #121), on throwaway settings folders
// (USAGE_MONITOR_DEV_INSTANCE=1, USAGE_MONITOR_APPDATA_DIR under --data: never your real settings or data), their clock held
// at MOMENT, the record's moment; the page's clock is held there too (Playwright's clock) and its time zone is UTC, so every
// run draws the same dates. Every request the page makes goes to such a server on 127.0.0.1, or is answered by the probe.
// What it reads from the page is tests/browser/page_checks.js, which the real-web-view tests evaluate in WebView2 too.
//
//   NODE_PATH=<folder with node_modules/playwright> node tests/browser/page_probe.js [options]
//
//   --repo <dir>        the checkout to run (default: this one)
//   --out <dir>         where the screenshots and page_probe.json go (default: a new temp folder)
//   --data <dir>        where the dev servers keep their settings (default: a new temp folder)
//   PYTHON              the Python that runs the dev servers (default: python)
//   --port <n>          the port each dev server takes, one at a time (default 0: any free port; one of your own where
//                       other runs share the machine)
//   --looks a,b         nostromo,night_city,edgerun,gates-dark,gates-light by default; Starbase's four by name (#73:
//                       starbase-federation, starbase-empire, starbase-republic, starbase-dominion; the English records
//                       hold no Starbase view, so its English charts are noted, not judged; #128's held limit cards take
//                       them too); also overseer (#81; in Boy, its default, since #145) and overseer-pip (its Pip), which
//                       the records know not (below: which steps judge Overseer). An unknown name is refused before any
//                       page opens, with the names the probe knows (#145)
//   --langs a,b         en,pseudo,fr,es,tr by default: the languages the steps run in (the trial step has its own,
//                       TRIAL_CASES)
//   --sizes a,b         the windows, as WxH (default 1200x780,1060x640,720x480; the page is 16 x 39 px smaller, as in WebView2)
//   --scenarios a,b     the dev server's scenarios the widths step shows (default normal,warning,critical,stale; guard: the
//                       usage guard holding on the session, 96 % of a cap of 95)
//   --routed a,b        the states the probe makes by answering the page itself (default status-offline,link-lost,
//                       reports-failed,reports-stale; "none": none; #128's guard-held: the guard holding on every limit, each
//                       at 100 % of a cap of 100 and of the API's normal severity)
//   --scoped a,b        #118: the scoped limit card's states the widths step shows on Night City's Overview, and since
//                       #117 Nostromo's (default scoped-warning,scoped-critical; "none": none)
//   --steps a,b         widths,header,tabs,clip,caps,record,update,motion,rooms,charts,shift,words,layout by default
//   --pages a,b         the pages the steps open (default every one a step has: overview,limits,cost,efficiency,history,
//                       settings,about, and help: the sign-in help, which #100's steps show on Limits)
//   --shots all|narrow|none   which views of the widths step are shot (default narrow: the narrowest size; all: every size)
//   --forms a,b         #100: only these of the forms record's cases in the widths and caps steps (default: each step's own list)
//   --python a,b        #102: only these of #102's cases in the widths and record steps (default: PYTHON_WIDTH_CASES and
//                       PYTHON_RECORD_CASES)
//   --zone <tz>         the page's time zone (default UTC, where the records were made; another one shows which regions hang
//                       on the zone, as WebView2 keeps the machine's)
//   --record-charts <file>    the charts step writes English's charts as drawn to <file> (refused once it exists) in
//                       place of judging them: run on a copy of the code at 12245c9 (git archive) with --repo, it made
//                       tests/fixtures/chart_labels_english.json
//   --record-odometer <file>  #122: the odometer step writes History's odometer row as laid out to <file> (refused once it
//                       exists, and unless every look in English, the pseudo-locale and French was read): run on a copy of
//                       the code at c07f51d (git archive) with --repo, it made tests/fixtures/odometer_layout.json
//   --record-sidebar <file>   #124: the sidebar step writes every look's sidebar as laid out to <file> (refused as
//                       --record-odometer is): run on that copy with --repo, it made tests/fixtures/sidebar_layout.json
//   --record-cost <file>      #112: the cost step writes the Overview's cost card as laid out to <file> (refused as
//                       --record-odometer is): run on a copy of the code at 7b9aab7 (git archive) with --repo, it made
//                       tests/fixtures/cost_card_layout.json
//   CHROMIUM_PATH      a Chromium to launch instead of Playwright's own
//
// The steps (each view: one page load, then the window's sizes one after the other):
//   widths  Overview and Limits in each language, look, scenario and routed state, at each size. Fails on: an element that
//           runs wider than its box (a nowrap or pre element, a nav item, a meter or model row's cell, the header's words, a
//           chip or a tag, History's odometer since #122: scrollWidth > clientWidth + 1); an element taller than its box where the box cannot grow (its
//           overflow is not visible, or its height is fixed: a model row, a nav item, the header bar, a chip, a button:
//           scrollHeight > clientHeight + 1); text that leaves its card, the header bar or a banner (.nm-msg, the sign-in
//           help among them: #100's review) at a side, the top or the bottom, or the nav at a side (the nav scrolls); words
//           drawn over other words in a card, the bar, the nav or a banner; the sidebar wider inside than its inner width
//           (#124: measure()'s scroll-x, a sideways scrollbar or a cut); the nav's
//           blocks or the header's parts on top of each other; the two rows of a Limits meter whose bars do not start at the
//           same x; a chip (a box of its own: .nm-chip, .nm-pace > b) whose words' ink reaches its 1 px frame at the top or
//           the bottom (an accented capital, a cedilla: chips() measures the ink from the font's metrics), or whose frame runs
//           out of its card at a side while its words stay in (words that leave are the check above); outside English, until
//           #136 gives them room, an accent or a cedilla that touches the frame of a chip, plate or key, no more than 1 px past
//           its box, is counted and printed, not failed, in every look alike (marksLater: Chris's choice on #145, 2026-12-26). English has exactly the overflows tests/fixtures/page_overflow_english.json names (#98's
//           owner question 3 decided two; made from an English run of this step), each no more than 1 px past its English
//           width; anything else fails. Another language (#98's owner question 1, as decided) has none but the designed cuts
//           (DESIGNED_CUTS, page_checks.js), of which no words cut is left (#118 took the Overview's card metas out of the
//           list: they move under their titles; #117 Nostromo's pace chip: its limit card's facts make room for it); a
//           words cut would pass only with its whole catalog text in the element, in its title and in an ancestor's
//           aria-label, and in a real language (not the pseudo-locale) never in the default window. Also outside English: an ellipsis set on
//           a nav tab, the header's link words, a sentence line or a figure (NEVER_CUT), a nav tab over two lines, a chip
//           whose word wraps, and a meter's bar narrower than BAR_FLOOR fail; on Limits the first meter is read again with
//           each label far longer than a translation should be (meterStress): its bars keep BAR_FLOOR and start at the same
//           x, and nothing leaves the card. On the Overview, outside English (#98's second review: rules the real words never
//           reach): the burn card's chip written longer than its room moves below its title, leaves the title's lines and
//           stays in the card (burnStress); a nav tab written for two lines keeps its words in the tab (navStress); one
//           word far longer than a line in the pace line, the verdict or the forecast breaks inside the card
//           (sentenceStress); and each card's note written wider than its card moves under its title (but one a look keeps
//           beside its title by design, META_BESIDE, #139), wraps inside the card, is never cut and leaves its title's lines
//           (#118, metaStress). An element cut with an ellipsis is cut once its words run past its content box by more than
//           Chromium's 1/64 px (measure(): its by to 0.1 px), however little. In English every overflow the record names
//           for a view must be measured in that view: an entry the page, or the measure, no longer shows fails (#98's third
//           review: a cut under a px that measure() stops seeing). And before the step, measure() is checked on a page of
//           its own (measureSelfCheck): an ellipsis whose words run a third of a px past its box is one item, wide, its by
//           under 1 px and its cut read; the same element 1 px wider is none; a sidebar 6 px wider inside than its inner
//           width is one scroll-x item, by 6, whether it scrolls or cuts (#124).
//   header  The header bar in each language and look, with each link word (live, loading, stale, offline, rate_limited,
//           no_credentials, paused, and lost: the monitor stops answering), at every page width from 704 to 1184 px (most
//           20 px apart): the bar's one row never runs past the window (its scroll width), Refresh's right edge stays inside
//           it, nothing in the bar is cut, and the brand's words never run into the right-hand group (#98's review: outside
//           English the data age gives way first). The data age can be read at every width: in the header, or in the health
//           box's UPDATED row. Where the header has no room for it and the side panel is hidden, that row stands at the end of
//           the tabs (#158: judgeNavAge holds it to one line in its box at the nav's right end, clear of every tab, in the
//           tabs' last row where it fits; and an age that grows moves nothing). Outside English the link's words are then written twice as long as the longest: they wrap to at
//           most two lines inside the bar, and the bar still holds its row. #140: in Starbase's looks, whose header marks the
//           usage guard, every link word again with the guard armed (headerGuards: the probe answers the state so); in
//           Dominion, whose name's wings give way to them then (Chris's call 3, A), the words take one line, two only in the
//           test language. #154: in Empire again with the guard holding (HOLD 2H 14M), its age keeping its place beside the
//           plate from 801 px, before Refresh (chosen, option B); #159: and so in all four Starbase looks. There, and in
//           Overseer (#160), every link word is written twice in its turn, not only offline's (doubledWord). #159: in every
//           look the product's name takes at most two lines (a third stood across Republic's keystone, in English too, and in
//           Empire's band), and the link's lines stand inside the link's own box, a key or a screen (linkTall). In a page
//           under 704 px (NARROW_WIDTHS: Windows' larger text size makes one) only the age is held: readable, and in Nostromo,
//           Gates and Starbase's looks at the end of the tabs, where it takes no room from Refresh.
//   tabs    #155: every page of the sidebar opened in turn in each language and look, so that its own tab is the open one, at
//           each size: the page's tab is the open one (a.on), and no tab's words, nor what its look draws beside them (its words'
//           element, where Dominion's open tab holds its wings), reach past the tab's content box (navTabs(), TAB_TOLERANCE).
//           Spanish Configuración ran 2 px past each side of Dominion's open Settings tab until its wings gave way.
//   clip   tests/test_server.py's clip test (test_overview_cards_never_clip_their_content_in_the_real_web_view) at its four
//           sizes, in every language the run is given (#104's a0; the window test runs English and the pseudo-locale): no
//           Overview card cuts its content off, the cost tiles' numerals keep 4 px off the card's edge, and the plan block's
//           two lines are the catalog's, the price as the page's formats write it ("$100" in English, "100 $" in fr-FR).
//   caps    English, with a release on offer (the dev server's update demo), as tests/test_server.py's capitals test has it:
//           every element that has its capitals from the look's stylesheet since #98 (CSS_CAPS) shows them (innerText) in
//           Nostromo, Night City and Edgerun and stores the natural case (textContent), and in Gates shows what it stores,
//           with no text-transform; and the regions that do not hang on the clock's zone (the header, the sidebar, the
//           heading) equal tests/fixtures/page_words_english.json's live view. Then the same judge in the states the normal
//           scenario does not draw (#98's review), each answered as tests/page_words.js answers its case (--worlds): the
//           status banners (Auth lost, No carrier, Rate limited, Paused), the stale and problem banners' headings, every
//           pace verdict and chip and every burn velocity; where the record's view has a banner, its heading
//           (#main .nm-msg > b) must be there, and every region of Overview and Limits equals the record's view of that case.
//   record  English, every look, every page: the probe answers the page with tests/fixtures/page_words_inputs.json (the
//           dev server's answers, frozen) at its moment (the page's clock is held there, the time zone UTC), and every region
//           tests/page_words.js reads (the header, the sidebar, each page's top parts and the cards the record keeps), read
//           here by the browser's own cascade (each text node in its element's computed text-transform) with its attributes,
//           equals tests/fixtures/page_words_english.json's "live" view. Night City's nav decoration (night_city.js, which
//           the record does not run) is left out, and a date the daily chart's axis leaves out at the browser's width (the
//           small DOM's is not a browser's) is a note, not a failure.
//   update  English, the dev server's update demo: each of tests/fixtures/update_lines_english.json's 28 lines, as the catalog
//           words it (its key filled with its values), is written into
//           Settings' line under the update buttons and into the update banner's line, and read back: shown in capitals in
//           Nostromo, Night City and Edgerun (the line's "today"), as stored in Gates; the buttons, the row's title and the
//           banner's heading likewise, the banner's sentence in capitals in Nostromo only, the row's help as written.
//   rooms   English, the default window, every look: the room each constrained text has (rooms() in page_checks.js: a nav
//           tab, an Overview card's meta, a limit card's facts and chip, the burn card's chip, a meter's label), in px and
//           in capitals of its font; each key ROOM_KEYS names must say the narrowest look's room in its en.json note
//           ("room about N px, about C capitals"), within 1 px and 1 capital. It reads every look when --looks is left out, and
//           judges only when it read them all (with some of them it prints their rooms and says so); a nav tab or a cost
//           tile that grows with its words gives no room (#141: Overseer's).
//   motion  With motion (not reduced), English and French: every element a theme's entrance takes on Overview and Limits
//           (its director's selectors, the elements there when the entrance starts) is typed or decoded by the time it ends,
//           which it can only be when its words are its own text (#98's critic 2: no inner span in an animated element; on the
//           French page the English fallbacks carry lang="en" on the element itself, and so that every French view keeps one
//           to check once fr.json has every word, the step answers the page's fr.js without a card title of each view:
//           MOTION_FALLBACKS, #104's a0).
//
// #99 adds Cost & value, Efficiency and History (STATS_PAGES) and the charts:
//   widths  also those three pages, in the normal and stale scenarios and every routed state (STATS_STATES; their reports
//           do not hang on the limits, so the limit scenarios draw them as normal does; in reports-stale Refresh asks for
//           their longer-lived reports again), each state's flags afresh; English's record names their own overflows too.
//           In every view of every page, every language, English's included: no chart text past its chart or its card, or
//           over another text of its chart (chartText(): each text's advance box and ink, CHART_TOLERANCE, decision 1). A data cut
//           (DESIGNED_CUTS' data-cell: a session's title or folder) passes in any look, size and language when its text is
//           no catalog string and its cell's title holds it whole.
//   charts  Every look and page with a chart, each size, the normal scenario: chartText() finds nothing, in each language;
//           in English every chart is as the code at 12245c9 drew it in this browser (tests/fixtures/chart_labels_english.json,
//           made by this step's --record-charts on a copy of that code): its card, class and name, its line chart's x labels
//           (decision 2: the same set in every look and size) and every text with its x, y and class. #99's review: charts.js's
//           own words and the tool mix's other row (Efficiency again, with more tools than it names) in the language they come
//           from (lang="en" where English stands in), none marked in English; Gates' calendar legend "Less" and "More" in
//           each language's words as its catalog writes them (#101: Gates writes what the page stores).
//   caps    also the three pages: their CSS_CAPS (Cost's facts, the segments, the windows table's row labels and "Not open",
//           the pipeline's rows but LAST ERROR's text, the not-priced list's "None", the export line), their heading against
//           the statistics record's live view, and the export card's lines (EXPORT_LINES, as the catalog words them) written
//           into its line: each stored as the record's natural English, in every look (critic 19), shown in capitals where the
//           look sets them. Then six of the statistics record's cases the live page does not draw (STATS_CAPS_CASES), each
//           page's CSS capitals and every region against the record's view of the case.
//   record  also every card of the three pages against tests/fixtures/page_words_english_stats.json's live view; a chart's
//           text is a part of its own there (the browser lays it out by measured widths: a note where it differs, held by
//           the charts step instead), the rest of each region and its attributes equal.
//   rooms   also the statistics pages' constrained keys: Cost's windows table at the narrowest window (its headers, its row
//           labels, its "Not open" cell), the top sessions table's number headers, the tool mix chart's label column at the
//           narrowest window and the calendar legend's "more" word (both in the chart's own px).
//   motion  also the three pages, and the stat values (.nm-stat-v), which both directors take.
//   shift   Every language the run is given, every look (#104's a0; the window test runs English and the pseudo-locale):
//           tests/test_server.py's cost-card height test (Cost, every report held back 5 s, at 1200 x 780 and 1000 x 700): no
//           card's height moves by more than 1 px when its report lands.
//
// #100 adds Settings, About and the sign-in help (FORM_PAGES, HELP: the help on Limits), and the forms record's cases, each
// answered in the browser as tests/page_words.js answers it (formsRoutes, formsSteps; --worlds forms:<name>):
//   widths  Settings and About in the normal scenario, Settings in the guard one, the help in no_login and refused (stale is
//           the step's own scenario), and each of FORM_WIDTH_CASES; every view also judged by formChecks() (each list inside
//           its card; each of Gates' colour buttons ACCENT_WIDTH wide, its words inside it, one line in English, two at most
//           outside it; each row of settings leaves its words ROW_WORDS_MIN, and they keep to their column, #108).
//   caps    Settings' and About's CSS_CAPS, the status lines (STATUS_LINES, as the catalog words them) written into
//           Settings' line, and every region of each of FORM_CAPS_CASES against the forms record's view of the case.
//   record  Settings and About, every card, against the forms record's live view. A theme added since the records were made has
//           its card in the Theme card and its fonts in About taken out first, and each must be there once (withoutAddedThemes).
//   rooms   Gates' colour buttons (accent) and the switches' words (switch).
//   motion  Settings with the guard holding, About, and the help with no sign-in and an expired one. Settings and About take
//           the card entrance only (motion.js: nothing types on a control): there the step holds that none of their words is
//           typed or decoded; the help is typed as Limits is.
//   --zone  shows which regions hang on the time zone (the record step in another zone): the real-web-view test, in the
//           machine's zone, compares the others.
//
// #102 adds Python's words, which the page now words by their codes outside English, and the answers tests/python_words.py
// makes from every branch of the code that words them (run once a run, under tests/net_guard.py, into the output folder; each
// case answered in the browser as tests/page_words.js answers it, --worlds python:<name>):
//   widths  the routed status-offline state sends the data layer's detail (its code and values) beside its English, as the
//           monitor does: outside English its banner words the detail (English's words where the language has none yet, with
//           the language's clock), never shows the English it came with. Settings, in
//           every language, also with the guard card holding Python's longest setup lines (PYTHON_WIDTH_CASES); and outside
//           English each of the guard card's boxes (its notes and refusals) written as one word of 160 letters
//           (guardStress) keeps it inside the box and the card.
//   record  also PYTHON_RECORD_CASES, a case or more of each part of the page that reads Python's words (the guard card,
//           the status line, the update lines, the statistics banners, the export line, About's supporters, the status
//           detail, the theme cards and the sidebar, Cost's folders, the effort card, the odometer), every region the case
//           keeps against tests/fixtures/page_words_english_python.json (text and attributes; its markup is the gated
//           test_webui.py tests' to hold).
//
// #101 adds the looks' own words (the boots, gates' loading line, night_city's decoration and the ten words the stylesheets
// draw with CSS content, now the catalog's) and Gates' case without gates.js' re-casing:
//   words   Each look's boot at each size in each language, the page opened with motion on and catchBoot() (page_checks.js)
//           before the page's scripts: the frame its record keeps (nostromo's once typed, night_city's at access granted,
//           gates' before it leaves), every word element of the boot inside its room (the box that cuts it, else the boot's
//           panel and the window: WORD_TOLERANCE), outside English night_city's heading and link name written far longer
//           than their room wrapping inside it (catchBoot's stress), and in English its words as drawn equal to
//           tests/fixtures/page_words_english_boots.json's. Then the CSS words of the looks that draw them (WORDS_DRAWN): the
//           warning and critical scenarios' chips on Overview and Limits, Settings' chosen theme, a field's error (the forms
//           record's field-cap-high), the charts held before their reports (Overview, Cost, History: the reports never
//           answered) and the update banner, at each size: each word inside its room, its host and its box (a card, the
//           banner, the theme card, the header bar, the nav), a chip or a plate on one line (wordHosts()); outside English a
//           warning or critical card of a page grid with a chip after its name has its note on a line of its own (metaRows(),
//           Limits and since #118 the Overview; a look that draws the chip must show one such card on each, NOTE_ROWS, and
//           since #128 one the usage guard holds on, the routed guard-held state on both pages, whose chip is its cap); in
//           English each
//           word of tests/fixtures/css_words_english.json read as drawn (readWords(): computed content through the
//           pseudo-element's text-transform) equals the record's. A word a look draws that no view showed fails.
//   rooms   also night_city's chips (chip, chipCrit: on the Overview's limit cards, each made warning or critical for the
//           reading), the chosen theme's chip (active) and the update banner's plate (update, on a banner made for it).
//   record, caps  Gates' status line as the owner's change has it (tests/fixtures/gates_status_approved.json: approve101, the
//           table the record tests read): the forms record's not-saved-capitals and #102's http-settings-refused and
//           http-settings-theme in the Gates looks; the caps step also writes the three themes' saved lines (STATUS_LINES).
//   charts  Gates' calendar legend: each word as its catalog writes it.
//
// #123 adds the pin step (not among the default steps: --steps pin; about 12 minutes for its 183 views): Settings' status
// line in view wherever the page is scrolled, read by page_checks.js's statusPin functions:
//   pin     Settings in each language and look, the normal scenario, at each window at each display scaling of --pin-scales
//           (default 100,125,150: the page laid out at the window's size over the scaling, the frame taken off first, at
//           that device pixel ratio, as WebView2 lays it out) with reduced motion, and at 100 % with motion too. In each
//           window the empty line is read, then (in the first window) a real save: the floating widget's text effect
//           switched twice, each to its saved line. Then in each window, at the page's top, middle and end: the line's
//           words in #main's visible part, its bar on #main's bottom edge (1 px), as much room under its words as #main's
//           bottom padding (1 px), the line drawn at three points of its box, its background opaque; at the end nothing
//           covered, its words where today's sit (1 px: English against the record, every language against the empty
//           line's slot read in the same run and the record's place of the words in it), the cards where they were (1 px)
//           and the page as tall as with no line (2 px, either way). Its words, case, role, aria-live, class and lang
//           against the record in English; no animation or transition on the line or #main at the write or 400 ms later.
//           A control scrolled under the bar (one taller than the room above the bar is passed over) and reached with Tab
//           stays clear of the bar and in view; the same with the catalog's "Not saved" line written four lines long, which
//           stays in view and inside its bar. Once a language, a theme card pressed: the "Saved" line in view in the new
//           look. Prints the bar's share of #main's visible part in each view (one line, and four). In English the empty
//           line (its style, attributes, height and slot: below the lowest card and at the page's end) is today's:
//           tests/fixtures/status_line_english.json, made from a copy of the code at c07f51d (git archive) by --record-pin
//           <file> (refused once the file exists), never re-recorded; tests/test_webui.py holds it by its sha256. #144's
//           named difference from it (PIN_END_ROUNDING, Chris's choice, 2026-12-26): the line's distance to the page's end
//           is read to the page's exact end, the scroll height's whole-px rounding taken out, because Overseer's and
//           Starbase's theme cards, added since the record, made the page taller by a fraction of a px; its height and its
//           gap below the lowest card are held as before (0.5 px).
//           #123's b1: at each reading nothing of #main drawn over the bar (statusPinOver: elementsFromPoint along its box,
//           every part of #main hit-testable) or raised into its layer (critic 9); a Tab where every control is taller than
//           the room above the bar is a note (nothing could be kept clear). The line clears itself (the owner's answer):
//           its count runs on the page's clock, which the stand-in holds, so it stays while it is read; then, in each look
//           with motion on, the clock moved on a second at a time (statusPinClock): still there after 5 s, gone after 6 to
//           10, the empty page again (the line's style, the page's height, the cards, #main's scroll padding) and nothing
//           moving as it clears; and once a language with the pointer on the bar: it stays 8 s, then clears.
//   pin-foot (#123's review; run by --steps pin too, or alone) Settings in each language and look at 1200 x 780 and 720 x 480
//           (100 %, reduced motion), no line showing: a switch scrolled to #main's visible foot, changed with Tab then Space
//           (the pointer resting where the bar appears), then, the line cleared, with a click of the pointer, which stays where
//           it clicked. After each line: the switch clear of the bar and in view, drawn at its box's centre (not the bar),
//           changed, the focus kept (Tab); then the line clears 6 to 10 s of the page's clock after it was written though the
//           pointer rests on the bar (it never moved onto it), and the switch ends as it was.
//
// #122 adds History's odometer row (a step of its own, not among the default steps):
//   odometer  History in each language and look at each of ODO_SIZES (every 10 px from 720 to 1200 and the widths where the
//           row changes today, 640 px tall; the default and the narrow window): odometer() (page_checks.js) with History's
//           report held back (the placeholder: from 1000 px up and in those two windows), then again once it has landed.
//           Each reading goes to page_probe.json and the windows where the digits run past their box are printed. With
//           --record-odometer every reading is written down in place of judging them; otherwise (judgeOdometer) it fails
//           the comparison beside the odometer in a narrow window or below it in a wider one (but with a total of
//           ODO_LONG[0] digits or more, below it in a page up to ODO_LONG[1] px); the digits past their box or over the
//           comparison's words, or the odometer's box into the comparison's, with ODO_STRESS more too; a group sign less
//           than half a pixel from the digit beside it (#164); an item of measure() on the odometer card; anything that moves
//           when the report lands (odometerLanding: the facts under the odometer too; but ODO_LANDING_KNOWN's), and a 12-digit total that would move the
//           columns; a reading with ODO_STRESS or one more digit that has another count; a comparison's word past its
//           column or its figure on two lines (each comparison at ODO_COMPARE_SIZES, with 12 and 13 digits at
//           ODO_LONG_SIZE), and with the longest figure a total of 11, 12 and 13 digits gives (every window, and each
//           comparison at ODO_COMPARE_SIZES) a word past its column, its figure on three lines, or on two outside
//           ODO_FIGURE_EDGE; and where today's row was right and its column held 12 digits, a reading other than
//           tests/fixtures/odometer_layout.json's (ODO_TOLERANCE; before the report only where today's row did not move
//           when it landed; the card lower where #158 gave the age a line, ODO_CARD_LOWER), in English and the pseudo-locale only
//           (RECORD_HOLDS; a look made after the record is judged by the rules alone, #164): the record's French was read with
//           English's words standing in, so since #104's a0 French, as any other language, is judged by the rules alone.
//           It prints where the odometer's room for 12 digits changed a row that fitted and where the
//           longest figure takes two lines, reads the three windows once more with motion after the roll, and first
//           checks odometer() on made-up rows (odometerSelfCheck).
//
// #124 adds the sidebar (a step of its own, not among the default steps):
//   sidebar  The Overview in each language and look at each of SIDEBAR_SIZES (720 x 480, and 1017, 1060 and 1200 px wide
//           windows from 480 to 780 px tall), in two browsers: this one (hidden: its scrollbars take no room) and one launched
//           without --hide-scrollbars, whose scrollbars take room as WebView2's do (classic: checked first to draw them, else
//           FAIL): sidebar() (page_checks.js) at each; each reading goes to page_probe.json, the windows where the sidebar is
//           wider inside than its inner width are printed, and with --record-sidebar every reading is written down in place
//           of judging them. Otherwise (judgeSidebar) it fails the sidebar wider inside than its inner width or a sideways
//           scrollbar; in the classic browser a column sidebar taller than its box with no scrollbar, and an item of
//           measure() in the sidebar; its end out of reach; a tab's words on two lines in English, three elsewhere, or into
//           its padding; and wherever the record's view shows no scrollbar (every hidden view), a reading other than
//           tests/fixtures/sidebar_layout.json's (SIDE_TOLERANCE), in English and the pseudo-locale only (RECORD_HOLDS, as
//           the odometer's), with the data age's row at the end of the tabs where #158 put it (SIDEBAR_AGE). It prints
//           where a tab is narrower than the record's (its scrollbar shows). Then in the classic browser with motion, at SIDEBAR_JITTER_SIZES, each tab hovered by the
//           pointer, the sidebar read for 300 ms (navJitter): read in 5 frames or more, the tab moved, the sidebar's inner
//           height never dropping (a sideways scrollbar for a moment), never wider inside than its inner width, the tab
//           never past its inner edge (jitterProblem). Of the looks made after the record (#164) Overseer has no sidebar and
//           is not read, the hover of Starbase's tabs need not move them (SIDEBAR_STILL), and SIDEBAR_KNOWN names two faults
//           left to #166.
//
// #126 adds the Overview's sub-tabs (a step of its own, not among the default steps; its languages are SUBTAB_LANGS, each the
// app has and the pseudo-locale, and its looks SUBTAB_LOOKS, Overseer's and Starbase's four with the others, unless --langs or
// --looks name them):
//   subtabs  The Overview in the dev server's fable scenario (its FABLE tab has requests), with reduced motion, at each size,
//           every tab chosen in turn (subTabsRead(), page_checks.js): on ALL the head as tall as with the row taken out of the
//           page (as before #126) and every card's box as then; on every tab no tab cut, the row over neither the title nor
//           the sentence, the head no wider than its box and as tall as on ALL, the tabs on one line, and the row's foot where
//           its look puts it on the title's line (SUBTAB_FOOT: the title's foot, or 1 or 2 px above it, or the title's top),
//           or where a SUBTAB_KNOWN head entry says so (under), whole under the title (#126's recheck: Republic's and Dominion's
//           rows coming undone); outside English (subtabCentred, Chris's answer 3 of 2026-12-24: the heading's contents stay
//           centred as it grows), where the sentence beside the title's line takes more room than the title, the title at the
//           middle of the head's content box, and where the sentence or the row has a line of its own, the three together
//           there; on ALL, where the head keeps its height with the row, its title where it stood before #126, or where a
//           SUBTAB_KNOWN title entry says the centring moved it (outside English it also stands the title at the middle of a
//           head that did not grow: Nostromo's of 36 px, which English's same head keeps on the sentence's foot; Chris kept
//           it, his answer 7 of 2026-12-24); and at SUBTAB_WIDE (the multi-column windows:
//           Chris, 2026-12-23, accepted moves at 720 x 480) every card's box as on ALL (B's promise, the plan's critic H1).
//           What a language or a look moves all the same is named in SUBTAB_KNOWN (each must move where it is named, or the
//           step fails). At each size, on every tab, nothing in the Overview's cards runs past its room (measure()) that does
//           not on ALL, as shown and with the widest figures in the cost card (subTabsStress, page_checks.js: the hero and
//           money tiles costStress's widest figure, a share 9.9 % or 100 %, 99,999 requests; ALL read with costStress's
//           widest too): the cost card's fit checks for each tab (the plan's critic, M8); and on 5H, 7D and the scoped tab the
//           cost card's own chart's text past nothing and over nothing (chartText(), #126's recheck: the pace line's hours
//           thinned). In English at the default window, once a look: in Overseer (SUBTAB_HOVER) the pointer on an unchosen
//           tab changes its word's colour alone, to a page tab's under the pointer, and draws no line, edge, plate, ring,
//           underline or glow, and neither fades, blurs, thickens nor moves (subTabsDrawn; Chris's answer 2 of 2026-12-24;
//           LOOKS opens Overseer in Boy since #145); Right from ALL chooses 5H and keeps the keyboard's
//           focus on it through the repaint, and the focused tab is drawn otherwise than when it is not (its ring); under
//           forced colours the chosen tab's colours are not an unchosen one's and the chosen limit card is edged otherwise
//           than an unchosen one (#126's review); with the focus on FABLE, a reading without its limit (the probe answers the
//           page's state without it) leaves the focus on the row's chosen tab, ALL, never on the page's body (#126's review),
//           and once the limit is back the choice kept for it chooses FABLE again and the focus goes with it (#126's recheck).
//           English's views are saved at every size, the others at 1200 x 780 (<out>/subtabs/<lang>-<look>-<size>-<scope>.png).
//           #126's review adds, in every language and look:
//           the first paint, at each size (at 1200 x 780 alone before #126's recheck): with 5H saved and the first state held
//           back, the head and every card's box before
//           the state lands and after, where a move must be one SUBTAB_KNOWN names (the head entries: before the first reading
//           the head has no row; 5H's own card entries); and the states the fable scenario at the records' moment never draws
//           (SUBTAB_STATES: no Fable request this week, an old reading, a week that began before the cycle, and since #126's
//           recheck ALL with one model row, at every size), at SUBTAB_WIDE: every card's box on their tabs as on ALL, and
//           nothing new past its room (the held state at every size: a tab's line across ALL's one row grows its card, never
//           runs out of it); in the old reading 5H's pace line is drawn otherwise than at the records' moment in the live
//           reading (its look greys it with the limits; English).
//           Chris's answer 6 of 2026-12-24 ("fix them") adds, at SUBTAB_WIDE in English, French, Spanish and Turkish
//           (SUBTAB_LINE_LANGS), on every tab and in every state: the cost, cache and model mix cards' titles and notes on the
//           lines ALL's take (subtabLines: each one's top in its card's title row and its height within SUBTAB_TOLERANCE of
//           ALL's, so a note that goes under its title or takes another line fails even where its card keeps its box), and
//           in French, Spanish and Turkish the own state (an old reading past its windows, the probe moving the session's and
//           the week's resets a day earlier: the cost card's note names this PC's own block or 7 days, subtabOwnWords).
//           The review of answer 6 adds: in every language, look, size and state, where on ALL and on a tab the cost card's
//           share stands beside its figure, as tall, and the figure's words are as large, the figure where ALL's stands
//           (subtabFigure: its words' middle in the card within SUBTAB_TOLERANCE); the old reading and early in a cycle on
//           every tab; and in French, Spanish and Turkish a scoped model named Sonnet, mid-cycle and early in one (the
//           sonnet states: the probe names the page's scoped limit so; the cache card's note names it, subtabNameWords).
//           Chris's answers of 2026-12-24 to question 8 add the own state in English (8a), whose note has shorter words
//           since, so it keeps ALL's line; the sonnet states in English (8c), whose cache note is the model's name alone
//           since; and the failed state in every language (8b: the cost report failed with a billing day set, where on ALL
//           and on every tab the cost, cache and model mix cards are ALL's short failed cards, subtabFailedCards).
//           Overseer runs in Boy alone (#145: its default since #132; Pip before): its five colours (Boy, Pip, Rocket, Hot
//           Rod, Tesla) change its colours only (themes/overseer.json's variants differ only in their colors;
//           tests/test_webui.py holds it), so the other four draw Boy's boxes. --looks overseer-pip runs Pip.
//
// #112 adds the Overview's cost card (a step of its own, not among the default steps; its languages are COST_LANGS unless
// --langs names them):
//   cost     The Overview in each language and look, the normal scenario, with reduced motion, at each of COST_SIZES (every
//           10 px from 1010 to 1200 px wide and 1017, 640 px tall; the default window, the narrow one and 1400 x 900):
//           costStress() (page_checks.js) as shown, with the widest figure (widest), with it in the second tile only
//           (beside) and in English with English's known "$1000.0K" (known), then as shown again, which must equal the first
//           reading (the figures put back). It fails where the browser writes French's, Spanish's or Turkish's widest
//           figure otherwise than COST_WIDEST (Turkish's "$" on either side), and in English and the pseudo-locale where a
//           reading is not tests/fixtures/cost_card_layout.json's (COST_TOLERANCE). French is not held to the record: its
//           words change as its catalog fills (#104); French, Spanish and Turkish are #112's rules' to judge. With
//           --record-cost every reading is written down in place of comparing them. Each reading goes to page_probe.json;
//           where the widest figure runs past its tile is printed, and the card with it is saved at 1200 x 780, 1060 x 640
//           and 720 x 480 (<out>/cost/<look>-<lang>-<size>.png).
//           Stage b (#112, the owner's Q1 (a): outside English the card grows when a figure does not fit): before any page
//           opens, judgeCost's self-check on tests/fixtures/cost_judge_cases.json (the cases test_server.py's cost_problems
//           reads too). Outside English every reading, with two more (word: a made-up word in a tile's label and in
//           Nostromo's plan line; widest+COST_EXTRA: a figure longer than any real one), is judged by the rules, and at
//           1017 x 640 the extra reading must stack in every look; the pseudo-locale is held to the record only in its shown
//           views and where the record's widest and beside views fit. Then two routed states, every look: cost-widest (the
//           state and the cost report agree on a $200 plan, a $19,980 cycle, today and the week at $99,949, $99,940,000 in
//           Turkish) at 1200 x 780, 1060 x 640 and 720 x 480, whose first frame with figures must show the texts that land,
//           judged by the rules and by measure() (an item in the cost card fails, another is said for a ticket), saved as
//           <out>/cost/routed-<look>-<lang>-<size>.png; and in es, fr and tr cost-billing (a billing day, the cost report held
//           until the card has waited 1 s) at 1200 x 780 and 1060 x 640, read on every frame from the first drawn with the
//           state in: the tiles, the plan block and the card's height must not change (once with motion in Nostromo es).
//           In es and fr, with motion (the openings counted as played), cost-widest read on every frame from the first whose
//           figures show: the same.
//           The looks made after the record (#73, #81) are judged by the rules alone, in English too (as shown and with the
//           widest figure), each reading as its look draws the card (costAsDrawn: Overseer's own frame, Republic's big figure
//           2 px left of its column). COST_KNOWN names what is left to #168, COST_MOVES_KNOWN the jump Chris kept (#139),
//           COST_CARD_SHORTER the one view #126's heading made shorter than the record's.
//
// #117 and #118 add the Overview's layout as English drew it before them:
//   layout  English, the Overview in every look, in the widths step's scenarios and routed states, at 1200 x 780 and
//           720 x 480 (LAYOUT_SIZES, whatever --sizes says): each card's box, the words of each element in it with words of
//           its own (layout(), page_checks.js: keyed by its path in the card, each step with its place among its
//           siblings), the grid's box and rows and #main's heights, each within LAYOUT_TOLERANCE (1 px) of
//           tests/fixtures/overview_layout_english.json, with the same lines; a card or an element the record has that the
//           page lacks, or the reverse, fails. LAYOUT_CHANGED names what a ticket moves on purpose (each must move in every
//           view it names). With --record-layout <file> the step writes its views to <file> in place of judging (refused
//           once the file exists): run with --repo on a copy of the code at c07f51d (git archive), it made the record.
//
// #118 moves an Overview card's note that does not fit under its title, and Night City's rows grow alone:
//   widths  also, in Night City and Edgerun, the Overview with its scoped limit card warned and critical (SCOPED_STATES,
//           --scoped: the probe answers the normal scenario's state), each size beside the normal Overview: judged as every
//           view is, and no card outside the scoped card's row taller than in the normal view (#117's critic, finding 2).
//   shift   also the Overview at each size, every report held back 5 s, in every language the run is given (#104's a0): in
//           Nostromo, Night City and Edgerun, and since #139 Starbase's four looks, no card's note moves to or from a line of
//           its own when its report lands (#117's critic, finding 3) but as OVERVIEW_NOTE_KNOWN names it, and since #117's
//           review no card's height or top moves by more than 1 px but as OVERVIEW_SHIFT_KNOWN names it (by look, language
//           and size); in Gates and Overseer both are notes. (--sizes 1200x600 is judged for Starbase's looks only: their
//           moves at it are named, no other look's are.)
//   motion  also the Overview at each size, English and French: each card's height on every frame of the entrance with
//           its reports in stays within 0.5 px of where it settles (#117's critic, finding 9: a note typed into a row that
//           grows must not hop between lines).
//
// #167 (the release checks of the looks added in v2.4):
//   widths  also, in every view, each figure reads as one (figureFaults(), page_checks.js): a number tile's figure on one line,
//           a percent's sign no further from its figure than .3 of the figure's size; the subtabs step reads the same on each tab.
//
// #117 gives Nostromo's limit facts their room (a label wraps over its time; where the time or the chip does not fit beside
// the figure the facts move under it), and Gates' the same:
//   widths  also, on the Overview in every language, look, state and size, each limit card at its widest (factsStress(),
//           page_checks.js: critical, 100 %, the week's widest reset time at 22:59, the "ahead of pace" chip): its facts and
//           chip inside the card, at least 2 px off the figure's box, the chip's word on one line in its frame, the card not
//           cutting its content (judgeFacts; since #117's review also the reset time on one line, and facts under the
//           figure at least 2 px below it); and the same at every window width from 1000 to 1200 px, 10 apart, 640 px tall
//           (FACTS_WIDTHS, the normal scenario: #117's critic, finding 1). The scoped card's states show in Nostromo too.
//           English's normal Overview in Nostromo and Gates at 1200 x 780 and 1060 x 640 keeps its facts beside the
//           figure and, at 1060 x 640, the plan's rows (factsNormalLook, #117's review).
//
// #115 adds the language trial's prompt (its own step, run by default and with --steps trial; its own dev servers, one a
// language, each with a demo trial: ui/devserver.py's make_server(language_trial=, trial_countdown_s=600)):
//   trial   Settings in every look, in each of TRIAL_CASES (the page's language and the previous one, each in its catalog's own
//           words since #108), with motion and with reduced motion, at each size: the prompt inside the window, nothing in it
//           wider or taller than its box, no words over words, each button's lines inside it (trialChecks(), page_checks.js,
//           which the real-web-view tests evaluate too; since #140 also what each button draws, its plate and its focus ring,
//           never reaching the prompt's frame, and a button of one or two lines never cut by its own clip), and so again with
//           each button's first line written long (TRIAL_STRESS: the buttons wrap and grow inside the box); two halves, the
//           previous one in its language, each button's two languages on two lines; the title in capitals
//           in nostromo, night_city and edgerun and as stored in gates. With motion a boot plays first: the prompt never shows
//           while it or its overlay is up, and Enter pressed during it ends it but neither keeps nor reverts (#115's F1), nor
//           does a second key pressed while the overlay leaves (Enter, Space or Esc by case), each key's keydown and char
//           sent apart through the DevTools protocol, the second's char once the prompt shows (#115's review); focus on
//           Keep; then Esc reverts. With reduced motion no boot plays and the prompt comes with the first state; Enter
//           keeps. The page's shown goes through to the server (its demo trial has no show limit and a 600 s countdown);
//           keep and revert are answered by the probe, which records them. A screenshot of each view and size.
//
// #145 teaches the probe Overseer (--looks overseer: Boy, its default since #132; overseer-pip: Pip, read against overseer's
// lists and records). Which steps judge it:
//   widths  every view, as every look's; in English by the rules another language has (English's record holds no Overseer
//           view, as no Starbase view: designed cuts only, the data cut naming its looks too). Two things pass that would
//           fail elsewhere. Its drawn metal (OVERSEER_DRAWN): a screen's collar or a key's ring is the element's own ::before
//           or ::after, drawn past its box, and the scroll width counts it; such an element passes when it runs past by no
//           more than its metal reaches and its words stay inside its box (measure()'s words), so a real cut cannot hide under
//           the metal. And outside English #136's marks (marksLater), as in every look: an accent or a cedilla that reaches the
//           frame of one of its 14 to 16 px chips and plates, never more than 1 px past it, until #136 gives them room. Its guard boxes' long
//           word is twice GUARD_WORD, as Starbase's (guardWord).
//   words, trial, subtabs, update, motion, rooms (with every look), pin: as every look's (words: its boot against the B
//           record; pin: English's record holds no Overseer view, so its rules alone); shift: notes, as every look outside
//           OVERVIEW_NOTE_LOOKS.
//   caps, record, layout, charts: their English records were made before Overseer and are never re-recorded: each step says
//           so once a step, look and record (a note), as for Starbase (#73, unrecorded()), and judges the rest of the view.
//   header  #150: its drawn metal, as the widths step's (OVERSEER_DRAWN, with the header's own since #150: the mud on the
//           bar's ledge, drawn out to the window's edges 19 px past the bar; the bare header's marks; each gauge's collar
//           and the gauge's column it reaches past). The bar passes running past its box when every one of its parts' boxes
//           and words stays inside it and it runs past by no more than the furthest metal drawn by it or in it (header()'s
//           parts and metal); a part of the bar wider than its box passes as in the widths step, its words and the boxes of
//           its parts in its flow inside its box (judgeHeaderRow). Anything else fails, as in every look.
//   clip    #150: Overseer's card is edged by the frame it draws (CLIP_FRAMED): its inner box clips nothing, so a card cuts
//           its content off past the frame's inside edge, or past its inner box by more than the glyph boxes of the figures
//           inside it (what was measured), and the cost card's figures keep 4 px from the frame (judgeClip), as every other
//           look's from its inner box, which is its clipping frame.
//
// Its limits: headless Chromium is not WebView2. It draws at a device pixel ratio of 1 (WebView2 at 125 or 150 % display
// scaling rounds text widths otherwise) and, but for the motion step, with reduced motion (it measures the settled page).
// Exit code 1 and "VERDICT: FAIL" when any check fails.
'use strict';
const { chromium } = require('playwright');
const { spawn, spawnSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const CHECKS = require('./page_checks.js');            // what is read from the page, as tests/test_server.py reads it too

const args = process.argv.slice(2);
const opt = (name, def) => { const i = args.indexOf('--' + name); return i >= 0 ? args[i + 1] : def; };
const list = (name, def) => opt(name, def).split(',').filter((x) => x && x !== 'none');
const REPO = path.resolve(opt('repo', path.join(__dirname, '..', '..')));
const OUT = path.resolve(opt('out', '') || fs.mkdtempSync(path.join(os.tmpdir(), 'usage-monitor-page-probe-')));
const DATA = path.resolve(opt('data', '') || fs.mkdtempSync(path.join(os.tmpdir(), 'usage-monitor-page-data-')));
const LOOKS = list('looks', 'nostromo,night_city,edgerun,gates-dark,gates-light');
const LANGS = list('langs', 'en,pseudo,fr,es,tr');
const SIZES = list('sizes', '1200x780,1060x640,720x480').map((s) => s.split('x').map(Number));
const SCENARIOS = list('scenarios', 'normal,warning,critical,stale');
const ROUTED = list('routed', 'status-offline,link-lost,reports-failed,reports-stale');
const STEPS = list('steps', 'widths,header,tabs,clip,caps,record,update,motion,rooms,charts,shift,words,layout');
const TRIAL_STEP = !args.includes('--steps') || STEPS.includes('trial');        // #115: the language trial's prompt
const SHOTS = opt('shots', 'narrow');
const RECORD_CHARTS = opt('record-charts', '');
const ZONE = opt('zone', 'UTC');
const PORT = String(Number(opt('port', '0')) || 0);
const FRAME = [16, 39];               // a WebView2 window's frame: a 1200 x 780 window holds a 1184 x 741 page
const ONLY = list('pages', 'overview,limits,cost,efficiency,history,settings,about,help');
const PAGES = ['overview', 'limits'].filter((p) => ONLY.includes(p));                       // #98's
const STATS_PAGES = ['cost', 'efficiency', 'history'].filter((p) => ONLY.includes(p));      // #99's
const ALL_PAGES = [...PAGES, ...STATS_PAGES];
const FORM_PAGES = ['settings', 'about'].filter((p) => ONLY.includes(p));                  // #100's
const HELP = ONLY.includes('help') && ONLY.includes('limits');                                 // #100's sign-in help, on Limits
// The states the statistics pages are measured in (#99): their reports do not hang on the limits, so the limit scenarios
// (warning, critical) draw them as normal does; the routed ones change their banners and figures.
const STATS_STATES = ['normal', 'stale', 'status-offline', 'link-lost', 'reports-failed', 'reports-stale'];
fs.mkdirSync(OUT, { recursive: true });
fs.mkdirSync(DATA, { recursive: true });

// Starbase's four looks (#73), each a variant of the theme starbase
const STARBASE_LOOKS = ['starbase-federation', 'starbase-empire', 'starbase-republic', 'starbase-dominion'];
const LOOK = {
  nostromo: { settings: { theme_id: 'nostromo', theme_variant: 'amber' }, caps: true },
  night_city: { settings: { theme_id: 'night_city', theme_variant: 'blackwall' }, caps: true },
  edgerun: { settings: { theme_id: 'night_city', theme_variant: 'edgerun' }, caps: true },
  'gates-dark': { settings: { theme_id: 'gates', theme_variant: 'blue', theme_mode: 'dark' }, caps: false },
  'gates-light': { settings: { theme_id: 'gates', theme_variant: 'blue', theme_mode: 'light' }, caps: false },
  // #73: Starbase's four variants; also the widths step's held limit cards (#128: --looks starbase-federation,starbase-empire,
  // starbase-republic,starbase-dominion --routed guard-held)
  ...Object.fromEntries(STARBASE_LOOKS.map((name) => [name, { settings: { theme_id: 'starbase', theme_variant: name.slice('starbase-'.length) }, caps: true }])),
  // #81: Overseer, since #145 in Boy, its default colour since #132 (the colours change its colours only: its other four draw
  // Boy's boxes); and Pip by its own name (kin: the look whose records, lists and boot it reads), for a run that wants it
  overseer: { settings: { theme_id: 'overseer', theme_variant: 'boy' }, caps: true },
  'overseer-pip': { settings: { theme_id: 'overseer', theme_variant: 'pip' }, caps: true, kin: 'overseer' },
};
// The look whose records and lists a look reads (overseer-pip reads overseer's)
const kin = (look) => LOOK[look].kin || look;
// #145: an unknown look name (an old short name such as federation, whose look is starbase-federation since #73) is refused
// before any page opens, with the names the probe knows
const UNKNOWN_LOOKS = LOOKS.filter((look) => !Object.prototype.hasOwnProperty.call(LOOK, look));
if (UNKNOWN_LOOKS.length) {
  console.error(`page_probe: unknown look ${UNKNOWN_LOOKS.join(', ')}; the looks: ${Object.keys(LOOK).join(', ')}`);
  process.exit(2);
}
// What a look that sets capitals shows in its own case by design: Empire's usage guard rows on Settings keep the value as
// written ("96% of a 95% cap", "Not installed"), the label in capitals, as its controls board draws them (#66)
LOOK['starbase-empire'].ownCase = ['#main .nm-card[data-card="guard"] .nm-kv b:not(.nm-data)'];

// #73: the English records the record, caps and layout steps read (page_words_english*.json, the layout, forms and #102 records)
// were made before Starbase and hold none of its looks, and a record is never re-recorded to make room for one. Where a step
// compares a Starbase look with such a record it says so once a step, look and record, and judges the rest of the view.
// #145: the same for Overseer's looks, made after the records too (newer).
const newer = (look) => STARBASE_LOOKS.includes(look) || LOOK[look].settings.theme_id === 'overseer';
const UNRECORDED = new Set();
function unrecorded(where, look, record) {
  if (!newer(look)) { return false; }
  const key = `${where.split('/')[0]}|${look}|${record}`;
  if (!UNRECORDED.has(key)) {
    UNRECORDED.add(key);
    notes.push(`${where}: ${record} holds no ${STARBASE_LOOKS.includes(look) ? 'Starbase view (#73)' : 'Overseer view (#145)'}: not compared`);
  }
  return true;
}

// English's own overflows, as English draws them today, each with the owner's decision that keeps it (owner), as Chris made
// them on #98 (owner question 3 on 2026-11-26, then all of them looked at one by one on 2026-11-27). Each is named with the
// views it shows in and how far it runs past its box (wide: scrollWidth - clientWidth, or to 0.1 px for a cut under a px;
// leaves-side: px past its card); in English a known one may run at most 1 px further, each must be measured in every view
// it names, and anything else fails. Another language has none but the designed cuts (DESIGNED_CUTS below): it wraps.
//   heading   Night City's page heading: its slanted cursor runs 3 px past the heading's box (nothing is cut): "decided,
//             kept (Chris 2026-11-26)".
//   ellipsis  none since #118 (approved 2026-11-27), which moved an Overview card subtitle that does not fit under its
//             title: its 13 entries (cut with an ellipsis by the theme's own rule, Edgerun's surfaces meta in the default
//             window and more at 1060 x 640) left the record.
//   find      none since #117, which gave Nostromo's limit facts their room: its six entries (at 1060 x 640 the weekly and
//             scoped Overview cards cut their reset lines and chip off when the figure had two digits) left the record.
//   data      #99: at 720 x 480 Nostromo's top sessions table cuts a long session title (a name the report gave) with its
//             ellipsis, the whole title in the cell's title: "designed" (DESIGNED_CUTS' data-cell). And Night City's heading
//             on the three statistics pages, as on #98's (heading).
// Made from an English run of the widths step (all its scenarios and states) with the clocks held at MOMENT.
const KNOWN = JSON.parse(fs.readFileSync(path.join(REPO, 'tests', 'fixtures', 'page_overflow_english.json'), 'utf8')).known;
// Outside English: the designed cuts (#98's owner question 1, decided on #98), and what is never cut. The lists are
// page_checks.js's, which measure() reads in the page; the judge below holds each cut to the brief's rules. Starbase's looks
// cut a table's data cell as every look does (#73), and so do Overseer's (#145), so here the data cut names them too
// (page_checks.js's own list is the real web view's, which tests/test_server.py holds to its looks).
const DESIGNED_CUTS = CHECKS.DESIGNED_CUTS.map((cut) => (cut.data ? Object.assign({}, cut, { looks: cut.looks.concat(STARBASE_LOOKS, ['overseer', 'overseer-pip']) }) : cut));
// #145: Overseer draws its screens' collars and its keys' rings with each element's own ::before and ::after, past the
// element's box (overseer.css: "A screen's box", "The small screens", "The keys"; pointer-events none). That metal is the
// design and holds no words, but the scroll width counts it, so the widths step read every such element as wider than its box
// (3,610 English lines before #145, these six elements in every view). Each entry: the element (sel, as measure() matches
// it), the px its metal reaches past the box's right edge (reach: the CSS's own inset), and why. Such an element passes when it
// runs past by no more than its reach and its words stay inside its box (measure()'s words: its padding box, the room the
// scroll width judges for every other element), so a real cut cannot hide under the metal. A DATA HEALTH screen narrower
// than its collar's two end pieces (62 to 66 px) would have them reach further, its collar wider than the screen, and fails:
// since #153 none is (outside English a screen keeps a 66 px floor and the cells stand 4 px apart, overseer.css).
const OVERSEER_DRAWN = [
  { sel: ':root[data-theme="overseer"] .nm-sw button', reach: 8,
    why: 'a colour key: its ring is drawn 8 px round the key (::before, inset -8px)' },
  { sel: ':root[data-theme="overseer"] .nm-refresh', reach: 12,
    why: 'the Refresh key: its ring and the soot under it are drawn 12 px round it (::before, inset -12px -12px -20px)' },
  { sel: ':root[data-theme="overseer"] .nm-uplink', reach: 60,
    why: 'the LINK screen: the hair and the flake on the plate are drawn up to 60 px right of it (::before, right -60px)' },
  { sel: ':root[data-theme="overseer"] #data-age', reach: 13,
    why: 'the DATA AGE screen: its collar is drawn 13 px right of it (::after, right -13px)' },
  { sel: ':root[data-theme="overseer"] .nm-health .nm-kv b', reach: 11,
    why: 'a DATA HEALTH screen: its collar is drawn 11 px round it (::before, inset -15px -11px -16px)' },
  { sel: ':root[data-theme="overseer"] .nm-bar-r', reach: 12,
    why: "the header's right-hand group: its last part, the Refresh key, has its ring 12 px past it (above)" },
  // #150: the header step meets the rest of the header's metal, which the widths step never reads (no words of their own)
  { sel: ':root[data-theme="overseer"] .nm-bar', reach: 19,
    why: 'the header: the mud on its ledge is drawn out to the window\'s edges, 19 px past the bar at each side (::before, inset -13px -19px)' },
  { sel: ':root[data-theme="overseer"] .nm-gap', reach: 20,
    why: 'the bare header between the brand and LINK: its marks are drawn 20 px past its right end (::before, right -20px)' },
  { sel: ':root[data-theme="overseer"] .nm-gauge', reach: 15,
    why: 'a gauge: its collar is drawn 15 px round it (::after, inset -11px -15px -15px)' },
  { sel: ':root[data-theme="overseer"] .nm-gap > span', reach: 9,
    why: "a gauge's column (72 px): the 66 px gauge in its middle has its collar 15 px out, 9 px past the column (above)" },
];
const LISTS = { cuts: DESIGNED_CUTS, never: CHECKS.NEVER_CUT, drawn: OVERSEER_DRAWN.map((d) => d.sel) };
// #150: the header step reads the same metal (page_checks.js's header(): the bar's elements that draw it, and how far)
const HEADER_LISTS = { metal: OVERSEER_DRAWN.map((d) => ({ sel: d.sel, reach: d.reach })) };
const DEFAULT_SIZE = '1200x780';              // the default window: a designed cut never fires there in a real language

const failures = [];
const fail = (msg) => { failures.push(msg); console.log('FAIL', msg); };
const notes = [];
const sizeName = ([w, h]) => w + 'x' + h;

// ── the dev server ───────────────────────────────────────────────────────────────────────────────────────────────────

// The moment every view is shown at: the record's (tests/fixtures/page_words_inputs.json), as tests/test_server.py pins its dev
// servers. The dev server's clock (its state, its invented history, every report) and the page's (Date) are both held there,
// in UTC, so each run draws the same dates and English's known widths stay comparable.
const MOMENT = '2026-10-21T16:12:00Z';
// A version given (the sixth argument) is the one the dev server shows in place of the repo's VERSION file, as
// tests/test_server.py's pin_record_version holds it: a record made at one version is read at it after a release's bump.
const SERVE = [
  'import sys, threading',
  'from datetime import datetime',
  'from usage_monitor.ui import devserver',
  'scenario, lang, demo, moment, port = sys.argv[1:6]',
  'version = sys.argv[6] if len(sys.argv) > 6 else ""',
  'if version:',
  '    devserver._app_version = lambda: version',
  'now = datetime.fromisoformat(moment.replace("Z", "+00:00"))',
  'server, settings = devserver.make_server(scenario, int(port), lang=lang, warm=True, clock=lambda: now, update_demo=demo or None)',
  'server.start()',
  'print("devserver url=" + server.url, flush=True)',
  'try:',
  '    threading.Event().wait()',
  'finally:',
  '    server.stop()',
  '    settings.close()',
].join(String.fromCharCode(10));

let serial = 0;
/* A dev server (ui/devserver.py's make_server, on 127.0.0.1) for a scenario and a language, with or without its update
 * demo, its clock held at MOMENT. */
// offer (#107): the languages it offers in place of the app's (USAGE_MONITOR_OFFER); 'en' for the English steps held to records
// made while English was the only one, whose Settings has no Language row. version (#81's review): the version it shows, else
// the repo's.
function startServer(scenario, lang, demo, offer, version, moment) {
  return new Promise((resolve, reject) => {
    const data = path.join(DATA, 'server-' + (++serial));
    fs.mkdirSync(data, { recursive: true });
    const env = Object.assign({}, process.env, { USAGE_MONITOR_DEV_INSTANCE: '1', USAGE_MONITOR_APPDATA_DIR: data, PYTHONUNBUFFERED: '1' });
    delete env.USAGE_MONITOR_OFFER;                      // #115: a shell's dev offer would change Settings' Language row
    if (offer) { env.USAGE_MONITOR_OFFER = offer; }
    const child = spawn(process.env.PYTHON || 'python', ['-c', SERVE, scenario, lang, demo || '', moment || MOMENT, PORT, version || ''], { cwd: REPO, env, windowsHide: true });
    let buf = '';
    const timer = setTimeout(() => { child.kill(); reject(new Error('dev server did not print its address: ' + buf)); }, 90000);
    child.stdout.on('data', (d) => {
      buf += d.toString();
      const m = /url=(\S+)/.exec(buf);
      if (m) { clearTimeout(timer); resolve({ child, url: m[1].replace(/#.*$/, '') }); }
    });
    child.stderr.on('data', (d) => { buf += d.toString(); });
    child.on('exit', (code) => { clearTimeout(timer); reject(new Error('dev server exited early (' + code + '): ' + buf)); });
  });
}

function stopServer(server) {
  return new Promise((resolve) => {
    if (server.child.exitCode !== null || server.child.signalCode !== null) { resolve(); return; }
    server.child.removeAllListeners('exit');
    server.child.once('exit', () => resolve());
    server.child.kill();
  });
}

// ── opening a page ───────────────────────────────────────────────────────────────────────────────────────────────────

/* A page in a look: the look is set through the server's settings route (as the theme picker sets it), then the page is
 * loaded afresh at hash. opts: size, reduced (default true), routes (page => Promise), clock (a fixed time), init (a script
 * before the page's own), clipboard (#100: the page's clipboard, as a forms case of tests/page_words.js has it: null takes
 * the text, "refuse" refuses it, "throw" throws, "none" is none). */
async function openPage(browser, server, look, hash, opts) {
  const size = opts.size || SIZES[0];
  const context = await browser.newContext({ viewport: { width: size[0] - FRAME[0], height: size[1] - FRAME[1] }, deviceScaleFactor: 1,
    reducedMotion: opts.reduced === false ? 'no-preference' : 'reduce', timezoneId: ZONE, locale: 'en-US' });
  if (opts.init) { await context.addInitScript(opts.init[0], opts.init[1]); }
  if (opts.clipboard !== undefined) { await context.addInitScript(CLIPBOARD, opts.clipboard); }
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('console', (m) => {
    if (m.type() === 'error' && !/Failed to load resource|ERR_FAILED|ERR_CONNECTION_REFUSED|net::/.test(m.text())) { errors.push(m.text()); }
  });
  const token = decodeURIComponent((/[?&]k=([^&#]+)/.exec(server.url) || [])[1] || '');
  const base = server.url.replace(/\/\?.*$/, '');
  const set = await context.request.post(base + '/api/settings', { headers: { 'X-Monitor-Token': token, 'Content-Type': 'application/json' },
    data: Object.assign({}, LOOK[look].settings, opts.settings || {}) });
  if (!set.ok()) { throw new Error(look + ': settings ' + set.status() + ' ' + (await set.text())); }
  await page.clock.setFixedTime(new Date(opts.clock || MOMENT));
  if (opts.routes) { await opts.routes(page); }
  await page.goto(server.url + '#' + hash, { waitUntil: 'load', timeout: 30000 });
  await page.waitForFunction((id) => document.documentElement.getAttribute('data-theme') === id, LOOK[look].settings.theme_id, { timeout: 15000 });
  if (LOOK[look].settings.theme_id === 'starbase') {          // a Starbase variant changes only data-variant
    await page.waitForFunction((v) => document.documentElement.getAttribute('data-variant') === v, LOOK[look].settings.theme_variant, { timeout: 15000 });
  }
  if (opts.wait !== false) { await settle(page, opts.reduced === false); }
  return { context, page, errors, base, token };
}

async function settle(page, motion) {
  await page.waitForFunction(CHECKS.settled, null, { timeout: 30000 }).catch(() => { /* measured as it is: a check below says what is wrong */ });
  await page.waitForTimeout(motion ? 1800 : 700);
}

async function resize(page, size) {
  await page.setViewportSize({ width: size[0] - FRAME[0], height: size[1] - FRAME[1] });
  await page.waitForTimeout(500);
  await page.waitForFunction(CHECKS.settled, null, { timeout: 10000 }).catch(() => {});
  await page.waitForTimeout(250);
}

// ── step widths: what runs past its room ─────────────────────────────────────────────────────────────────────────────

// how far an item runs past its box: a wide one by its scroll width, but a cut under a px, which measure() gives to 0.1 px
const pastBy = (item) => (item.kind === 'wide' && item.by === undefined ? item.sw - item.cw : item.by);

/* English's own overflow of this item in this view, as tests/fixtures/page_overflow_english.json names it. */
function englishKnown(item, look, state, page, size) {
  return KNOWN.find((k) => k.kind === item.kind && k.at === item.at && k.page === page && k.looks.includes(look) &&
    k.sizes.includes(sizeName(size)) && (k.states === '*' || k.states.includes(state)));
}

/* Every entry English's record names for this view: each must be measured there. */
function englishKnownHere(look, state, page, size) {
  return KNOWN.filter((k) => k.page === page && k.looks.includes(look) && k.sizes.includes(sizeName(size)) &&
    (k.states === '*' || k.states.includes(state)));
}

/* Why a cut with a visible ellipsis outside English is not a designed cut that passes, or null when it is one. In a real
 * language a designed cut never fires in the default window (#108), English's words standing in included: since #118
 * English's record names no cut there to stand in for. */
function cutProblem(item, look, lang, state, page, size) {
  const c = item.cut;
  const d = DESIGNED_CUTS.find((x) => x.id === c.designed);
  if (!d) { return 'an ellipsis not in DESIGNED_CUTS' + (c.role ? ` (on a ${c.role})` : ''); }
  if (!d.looks.includes(look)) { return `a designed cut (${d.id}) in a look that does not cut it`; }
  if (d.data) {
    // a name the report gave, cut as English cuts it (#99's critic 17): never a catalog string, whole in the cell's title
    if (c.catalog) { return `a data cut (${d.id}) whose text is a catalog string ("${c.full}")`; }
    if (c.title === null || !c.title.includes(c.full)) { return `a data cut (${d.id}) whose title does not hold its whole text (title ${JSON.stringify(c.title)})`; }
    return null;
  }
  if (!c.catalog) { return `a designed cut (${d.id}) whose text is not a whole catalog string ("${c.full}")`; }
  if (c.title !== c.full) { return `a designed cut (${d.id}) without its whole text in its title (title ${JSON.stringify(c.title)})`; }
  if (!c.named) { return `a designed cut (${d.id}) whose whole text is in no ancestor's aria-label`; }
  if (lang !== 'pseudo' && sizeName(size) === DEFAULT_SIZE) { return `a designed cut (${d.id}) in a real language in the default window`; }
  return null;
}

/* #145: Overseer's drawn metal (OVERSEER_DRAWN): the entry of an item that runs past its box by no more than its metal's reach,
 * its words inside its box; null for any other item, which is judged as every look's is. */
function drawnMetal(item) {
  const d = item.kind === 'wide' && item.drawn ? OVERSEER_DRAWN.find((x) => x.sel === item.drawn) : null;
  if (!d || item.by !== undefined || item.sw - item.cw > d.reach || item.words === null || item.words > 0.02) { return null; }
  return d;
}

// #136 (Chris, 2026-12-23: ship v2.4 as it is; in the next version every plate and chip gets room for its marks): outside
// English an accent over a capital (É, İ, Ü, Ñ, Ğ) or a mark under a letter (Ş, Ç) may reach the frame of a chip, plate or
// key: Overseer's 14 to 16 px chips and plates (#145 met them on the widths step's first Overseer runs in French, Spanish,
// Turkish and the pseudo-locale) and Republic's framed 16 px plate (#128 met Turkish EŞİK's cedilla and the pseudo-locale's
// marks on it). Chris (2026-12-26, on #145): counted, not failed, in every look alike, until #136 is built. An ink item passes
// so only outside English, on each side it fails with a mark of the word on that side, and never more than 1 px past the
// chip's box; each is counted and printed by look, and #136 takes the rule out ("no exception for marks").
const MARK_ABOVE = /[\u0300-\u0315\u031A\u031B\u033D-\u0344\u0346\u034A-\u034C\u0350-\u0352\u0357\u035B\u0363-\u036F]/u;
const MARK_BELOW = /[\u0316-\u0319\u031C-\u0333\u0339-\u033C\u0345\u0347-\u0349\u034D\u034E\u0353-\u0356\u0359\u035A]/u;
function marksLater(item, lang) {
  if (item.kind !== 'ink' || lang === 'en') { return false; }
  const word = item.text.normalize('NFD');
  const side = (value, mark) => value >= item.room || (value >= -1 && mark.test(word));
  return side(item.top, MARK_ABOVE) && side(item.bottom, MARK_BELOW);
}

/* #167: a page's figures each read as one, in every look and language: figureFaults() finds none. */
function judgeFigures(where, faults) {
  faults.forEach((f) => fail(`${where}: the figure "${f.text}" (${f.size} px) ` +
    (f.kind === 'lines' ? `stands on ${f.by} lines` : `has its percent sign ${f.by} px away (under 0, over it)`)));
}

function judgeWidths(where, lang, look, state, page, size, m) {
  for (const item of m.over) {
    const metal = drawnMetal(item);
    if (metal) { result.drawn[metal.sel] = (result.drawn[metal.sel] || 0) + 1; continue; }
    if (marksLater(item, lang)) { result.marksLater.push({ where, look, at: item.at, top: item.top, bottom: item.bottom, text: item.text }); continue; }
    const known = lang === 'en' ? englishKnown(item, look, state, page, size) : null;
    if (known) {
      if (pastBy(item) > known.by + 1) { fail(`${where}: ${item.at} runs ${pastBy(item)} px past its box, English's known ${known.by} px (${known.why})`); }
      continue;
    }
    // English's record holds no Starbase view (#73) and no Overseer view (#145), so there its cuts are held to the designed
    // cuts' rules, as elsewhere
    if ((lang !== 'en' || newer(look)) && item.cut) {
      const why = cutProblem(item, look, lang, state, page, size);
      if (!why) { result.cuts.push({ where, at: item.at, by: pastBy(item), full: item.cut.full }); continue; }
      fail(`${where}: ${why}: ${item.at} "${item.cut.full}"`);
      continue;
    }
    fail(`${where}: ${item.kind} ${item.at} ${JSON.stringify(Object.fromEntries(Object.entries(item).filter(([k]) => !['at', 'kind'].includes(k))))}`);
  }
  if (lang === 'en') {
    // each overflow the record names for this view is measured here (#98's third review): one the page no longer shows, or
    // the measure no longer sees (a cut under a px), means the record and the page have parted ways
    for (const k of englishKnownHere(look, state, page, size)) {
      if (!m.over.some((item) => item.kind === k.kind && item.at === k.at)) {
        fail(`${where}: English's known ${k.why} ${k.at} (${k.kind}, ${k.by} px) is not measured here`);
      }
    }
    return;
  }
  for (const s of m.styled) { fail(`${where}: an ellipsis on a ${s.role}: ${s.at} "${s.text}"`); }
  for (const b of m.bars) {
    if (b.widths.some((w) => w < CHECKS.BAR_FLOOR - 0.5)) {
      fail(`${where}: a meter's bar narrower than ${CHECKS.BAR_FLOOR} px: ${b.at} ${JSON.stringify(b.widths)}`);
    }
  }
}

/* The first meter on Limits with each label far longer than a translation should be: its bars keep BAR_FLOOR and start at the
 * same x, the meter stays inside its card and no label runs past its box. */
function judgeStress(where, s) {
  if (!s) { return; }
  const lefts = s.bars.map((b) => b.left);
  if (s.bars.some((b) => b.width < CHECKS.BAR_FLOOR - 0.5)) {
    fail(`${where}: a long label leaves the bar under ${CHECKS.BAR_FLOOR} px: ${JSON.stringify(s.bars)}`);
  }
  if (Math.max(...lefts) - Math.min(...lefts) > 0.5) { fail(`${where}: with a long label the bars start at ${JSON.stringify(lefts)}`); }
  if (s.card !== null && s.right > s.card + 0.5) { fail(`${where}: with a long label the meter ends at ${s.right}, past its card's ${s.card}`); }
  if (s.labels.some((l) => l.sw > l.cw + 1)) { fail(`${where}: a long label runs past its box: ${JSON.stringify(s.labels)}`); }
}

// One word far longer than any line, as a sentence line may hold in a language of long compounds (#98's second review).
const LONG_WORD = 'Abcdefghijklmnopqrstuvwxyz'.repeat(2) + 'ab';

/* Outside English, on the Overview (#98's second review, owner question 1's rules that the real words never reach): the burn
 * card's chip written longer than its room beside the title moves below the title, leaves the title's lines as they were and
 * stays inside the card (burnStress); a nav tab written long enough for two lines keeps its words inside the tab (navStress);
 * the first limit card's pace line, verdict and forecast, each one word longer than its line, break inside the card
 * (sentenceStress); and (#118) each card's note written wider than its card moves under its title, wraps inside the card,
 * is never cut and leaves its title's lines (metaStress). */
async function judgeLongText(page, where, look) {
  const burn = await page.evaluate(CHECKS.burnStress);
  if (burn && !burn.skipped) {
    if (!burn.below) { fail(`${where}/long chip: the burn card's chip (${burn.count} capitals, room ${burn.room} px) stays beside its title`); }
    if (burn.lines !== burn.before) { fail(`${where}/long chip: the burn card's title takes ${burn.lines} lines with it (${burn.before} without)`); }
    if (burn.right > burn.card + 0.5) { fail(`${where}/long chip: the burn card's chip ends at ${burn.right}, past its card's ${burn.card}`); }
  }
  const nav = await page.evaluate(CHECKS.navStress);
  if (nav) {
    if (nav.lines !== 2) { fail(`${where}/long tab: a nav label written for two lines takes ${nav.lines} ("${nav.text}")`); }
    if (nav.top < -0.5 || nav.bottom < -0.5) { fail(`${where}/long tab: a two-line nav label runs out of its ${nav.h} px tab (top ${nav.top}, bottom ${nav.bottom})`); }
  }
  for (const s of (await page.evaluate(CHECKS.sentenceStress, LONG_WORD)) || []) {
    if (s.out > 0.5) { fail(`${where}/long word: one long word in the ${s.part} runs ${s.out} px past its card`); }
  }
  judgeMetaStress(where, look, await page.evaluate(CHECKS.metaStress));
}

// #139: the notes a look keeps beside their titles by design, however long: Dominion's cost card is two screens side by side,
// its title on the left one and its note on the right, each wrapping on its own screen (starbase.css)
const META_BESIDE = [{ look: 'starbase-dominion', card: 'cost' }];

/* #118: metaStress()'s notes, each written wider than its card: under its title (but as META_BESIDE names), inside the card,
 * not cut, its title's lines as they were. */
function judgeMetaStress(where, look, notes) {
  if (!notes || !notes.length) { fail(`${where}/long note: no card's note was written long`); return; }
  for (const s of notes) {
    const beside = META_BESIDE.some((k) => k.look === look && k.card === s.card);
    if (!s.below && !beside) { fail(`${where}/long note: ${s.card}'s note written wider than its card stays beside its title`); }
    if (s.past > 0.5) { fail(`${where}/long note: ${s.card}'s note written wider than its card runs ${s.past} px past its card`); }
    if (s.cut) { fail(`${where}/long note: ${s.card}'s note written wider than its card is cut`); }
    if (s.lines !== s.before) { fail(`${where}/long note: ${s.card}'s title takes ${s.lines} lines with its long note (${s.before} without)`); }
  }
}

// What the probe answers for a routed state (route), and what it does once the page has loaded (then).
const DETAIL = 'Usage API unreachable (timed out); next try at 4:20 PM';
// #102: DETAIL's code and values, as /api/state sends them beside it (the next try as the monitor's local clock)
const DETAIL_CODE = { code: 'offline', values: { reason: 'timed_out', next_try: '16:20:00' } };
const ROUTES = {
  'status-offline': {
    route: async (page) => {
      await page.route('**/api/state*', async (r) => {
        try {
          const res = await r.fetch();
          if (res.status() !== 200) { return await r.fulfill({ response: res }); }
          const body = await res.json();
          body.state.status = 'offline';
          body.state.status_detail = DETAIL;
          body.state.detail = DETAIL_CODE;
          return await r.fulfill({ response: res, body: JSON.stringify(body), headers: Object.assign({}, res.headers(), { etag: '' }) });
        } catch (e) {
          return undefined;                         // the page closed while the answer was on its way
        }
      });
    },
  },
  'link-lost': {
    route: async (page, flags) => {
      await page.route('**/api/state*', (r) => (flags.lost ? r.abort() : r.continue()));
    },
    then: async (page, flags) => {
      flags.lost = true;
      await page.waitForFunction(() => /\S/.test(document.getElementById('uplink-text').textContent) &&
        document.getElementById('uplink').classList.contains('is-down'), null, { timeout: 20000 }).catch(() => {});
      await page.waitForTimeout(800);
    },
  },
  'reports-failed': {
    route: async (page) => {
      await page.route('**/api/analytics/**', (r) => r.fulfill({ status: 503, contentType: 'application/json',
        body: JSON.stringify({ error: 'statistics are not available right now' }) }));
    },
  },
  // #128: the usage guard holding on every limit, each at 100 % of a cap of 100 (the widest cap words: SEUIL 100%, EŞİK %100)
  // and of the API's normal severity, so the hold alone raises its card; each over entry named as agent/guard.py names it,
  // the hold resuming in 3 hours. Only the state is answered: Limits' story, chart, meter and facts are still the normal
  // scenario's pacing report's (13 %)
  'guard-held': {
    route: async (page) => {
      await page.route('**/api/state*', async (r) => {
        try {
          const res = await r.fetch();
          if (res.status() !== 200) { return await r.fulfill({ response: res }); }
          const body = await res.json();
          const usage = body.state && body.state.usage;
          if (usage) {
            const over = usage.limits.map((l) => {
              l.percent = 100;
              l.severity = 'normal';
              const label = l.kind === 'session' ? 'session' : l.kind === 'weekly_all' ? 'weekly'
                : l.scope_model ? l.scope_model + ' weekly' : String(l.label || 'scoped').toLowerCase();
              const name = l.kind === 'session' || l.kind === 'weekly_all' ? label : String(l.label || label);
              return Object.assign({ name, label, percent: 100, cap: 100, resets_at: l.resets_at }, l.scope_model ? { model: l.scope_model } : {});
            });
            body.state.guard = { state: 'holding', over, resume_at: new Date(Date.parse(MOMENT) + 3 * 3600000).toISOString().replace('.000Z', 'Z'),
              policy: { enabled: true, session_cap: 100, weekly_cap: 100, scoped_cap: 100, stagger_s: 120 } };
          }
          return await r.fulfill({ response: res, body: JSON.stringify(body), headers: Object.assign({}, res.headers(), { etag: '' }) });
        } catch (e) {
          return undefined;                         // the page closed while the answer was on its way
        }
      });
    },
  },
  'reports-stale': {
    route: async (page, flags) => {
      await page.route('**/api/analytics/**', (r) => (flags.failing ? r.fulfill({ status: 503, contentType: 'application/json',
        body: JSON.stringify({ error: 'the statistics database could not be opened' }) }) : r.continue()));
    },
    then: async (page, flags, hash) => {
      flags.failing = true;
      // the pacing report is 20 s old by then: the next poll asks again, and fails. A statistics page's reports live 30 s to
      // 2 min (STAT_TTL), so there Refresh asks for them again, and they fail (#99)
      if (STATS_PAGES.includes(hash)) { await page.click('#refresh').catch(() => {}); }
      await page.waitForFunction(() => !!document.querySelector('#main .nm-msg'), null, { timeout: 40000 }).catch(() => {});
      await page.waitForTimeout(800);
    },
  },
};

/* measure()'s own check (#98's third review), on a page of its own: an element cut with an ellipsis whose words run a third
 * of a px past its content box is one item, wide, its by under 1 px and its cut read (whole-px scroll widths do not show
 * it); the same element 1 px wider than its words is none. So a measure that stops seeing a cut under a px fails here,
 * whatever English's record holds. And (#100) words over words are judged line by line: two names in a sentence, each
 * wrapped across the same two lines (their boxes around both lines cross), are none; the same two names drawn over each
 * other on one line are one words-overlap. And (#124) a sidebar 190 px wide inside holding a block 196 px wide is one
 * scroll-x item, by 6, whether it scrolls sideways (overflow: auto) or cuts (overflow: hidden auto); holding a 190 px block,
 * none. */
async function measureSelfCheck(browser) {
  const context = await browser.newContext({ viewport: { width: 800, height: 300 }, deviceScaleFactor: 1, reducedMotion: 'reduce' });
  try {
    const page = await context.newPage();
    await page.setContent('<!doctype html><html lang="en"><body><main id="main"><span id="cut" style="display: inline-block; ' +
      'white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font: 16px sans-serif">Share of cost, cycle</span></main></body></html>');
    const room = (past) => page.evaluate((by) => {
      const el = document.getElementById('cut');
      el.style.width = '';
      const range = document.createRange();
      range.selectNodeContents(el);
      el.style.width = (range.getBoundingClientRect().width - by) + 'px';
      return el.getBoundingClientRect().width;
    }, past);
    await room(0.3);
    const cut = (await page.evaluate(CHECKS.measure, LISTS)).over;
    await room(-1);
    const fits = (await page.evaluate(CHECKS.measure, LISTS)).over;
    result.selfCheck = { cut, fits };
    const one = cut.length === 1 ? cut[0] : null;
    if (!one || one.kind !== 'wide' || !(one.by > 0 && one.by < 1) || !one.cut) {
      fail(`measure: an ellipsis cut by 0.3 px is not one wide item with its by under 1 px and its cut: ${JSON.stringify(cut)}`);
    }
    if (fits.length) { fail(`measure: an element 1 px wider than its words is measured: ${JSON.stringify(fits)}`); }
    // #100: two spans that each wrap across two lines of one sentence, the second starting on the first's last line
    await page.setContent('<!doctype html><html lang="en"><body><main id="main"><div class="nm-card-in" style="width: 230px; ' +
      'font: 16px/20px sans-serif"><p style="margin: 0">Words <span id="a">Claude Code Claude Code</span> and ' +
      '<span id="b">Claude Code Claude Code</span> end</p></div></main></body></html>');
    const wrapped = await page.evaluate(() => ['a', 'b'].map((id) => document.getElementById(id).getClientRects().length));
    const apart = (await page.evaluate(CHECKS.measure, LISTS)).over.filter((o) => o.kind === 'words-overlap');
    await page.evaluate(() => { document.getElementById('b').style.cssText = 'position: relative; left: -60px'; document.querySelector('p').style.whiteSpace = 'nowrap'; });
    const over = (await page.evaluate(CHECKS.measure, LISTS)).over.filter((o) => o.kind === 'words-overlap');
    result.selfCheck.lines = { wrapped, apart, over };
    if (wrapped.some((n) => n < 2)) { fail(`measure: the line check's spans did not wrap (${JSON.stringify(wrapped)})`); }
    if (apart.length) { fail(`measure: two names wrapped across the same lines are read as words over words: ${JSON.stringify(apart)}`); }
    if (over.length !== 1) { fail(`measure: two names drawn over each other on one line are ${over.length} words-overlap items`); }
    // #124: the sidebar wider inside than its inner width
    await page.setContent('<!doctype html><html lang="en"><body><nav class="nm-nav" style="width: 190px; height: 100px">' +
      '<div id="wide" style="height: 20px"></div></nav><main id="main"></main></body></html>');
    const sideways = (overflow, width) => page.evaluate(([o, w]) => {
      document.querySelector('.nm-nav').style.overflow = o;
      document.getElementById('wide').style.width = w + 'px';
    }, [overflow, width]).then(() => page.evaluate(CHECKS.measure, LISTS)).then((m) => m.over);
    const scrolls = await sideways('auto', 196);
    const cuts = await sideways('hidden auto', 196);
    const inside = await sideways('auto', 190);
    result.selfCheck.sidebar = { scrolls, cuts, inside };
    for (const [how, got] of [['overflow: auto', scrolls], ['overflow: hidden auto', cuts]]) {
      if (got.length !== 1 || got[0].kind !== 'scroll-x' || got[0].by !== 6) {
        fail(`measure: a sidebar 190 px wide inside holding a 196 px block (${how}) is not one scroll-x item by 6: ${JSON.stringify(got)}`);
      }
    }
    if (inside.length) { fail(`measure: a sidebar holding a block as wide as it is measured: ${JSON.stringify(inside)}`); }
  } finally {
    await context.close();
  }
}

/* Each chart text past its chart or its card, or over another, by more than CHECKS.CHART_TOLERANCE (chartText(): #99's
 * decision 1): a failure in every language, English's included (English at 12245c9 had none). */
function judgeCharts(where, found) {
  for (const c of found) { fail(`${where}: chart text ${c.kind === 'overlap' ? 'over chart text' : 'past its ' + c.kind} by ${JSON.stringify(c.by)} px: ${c.card || '?'} ${c.chart} "${c.text}"`); }
}

/* The chips chips() read, as the widths step judges them: their words' ink clear of a 1 px frame (#98's review: accented
 * capitals on Night City's 14 px chips), their frame inside their card, and outside English their word on one line; each a
 * problem added to m.over. */
function chipItems(m, lang, chips) {
  for (const c of chips) {
    const room = c.framed ? 1 : 0;              // clear of a 1 px frame, or inside an unframed chip's box
    if (c.top < room || c.bottom < room) { m.over.push({ at: c.at, kind: 'ink', top: c.top, bottom: c.bottom, h: c.h, room, text: c.text }); }
    // a chip whose frame leaves its card while its words stay in (words that leave are measure()'s leaves-side, which
    // English's record judges)
    if (c.out > 0.5 && c.wordsOut <= 0.5) { m.over.push({ at: c.at, kind: 'chip-out', by: c.out, text: c.text }); }
    // outside English a chip's own word stays on one line (#98's owner question 1)
    if (lang !== 'en' && c.chip && c.lines > 1) { m.over.push({ at: c.at, kind: 'chip-wraps', lines: c.lines, text: c.text }); }
  }
}

async function widthsView(browser, server, lang, look, state, routed) {
  const flags = {};
  const spec = routed ? ROUTES[state] : null;
  for (const hash of [...PAGES, ...(STATS_STATES.includes(state) ? STATS_PAGES : [])]) {
    // Overview and Limits share the state's flags, as #98 measured them (Limits opens with the link already lost, the
    // reports already failing); each statistics page starts the state afresh (#99)
    const own = STATS_PAGES.includes(hash) ? {} : flags;
    const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0], routes: spec && spec.route ? (p) => spec.route(p, own) : null });
    try {
      if (spec && spec.then) { await spec.then(page, own, hash); }
      if (state === 'status-offline' && lang !== 'en') {
        // #102: outside English the banner words the detail's code (a language without the keys yet in English's words, its
        // own clock), never the English it came with
        const shown = await page.evaluate(() => [...document.querySelectorAll('#main .nm-msg')].map((m) => m.textContent).join(' | '));
        if (!shown || shown.includes(DETAIL)) { fail(`widths/${lang}/${look}/${state}/${hash}: the offline banner reads "${shown}"`); }
      }
      for (const size of SIZES) {
        await resize(page, size);
        const where = `widths/${lang}/${look}/${state}/${hash}/${sizeName(size)}`;
        const m = await page.evaluate(CHECKS.measure, LISTS);
        judgeCharts(where, await page.evaluate(CHECKS.chartText, CHECKS.CHART_TOLERANCE));
        // a chip's words clear of its frame, and inside its card (chipItems)
        chipItems(m, lang, await page.evaluate(CHECKS.chips));
        judgeWidths(where, lang, look, state, hash, size, m);
        judgeFigures(where, await page.evaluate(CHECKS.figureFaults));                              // #167
        if (lang !== 'en' && hash === 'limits') {
          const label = await page.evaluate(() => { const k = document.querySelector('#main .nm-meter .nm-mrow .k'); return k ? k.textContent : null; });
          if (label) { judgeStress(where + '/long label', await page.evaluate(CHECKS.meterStress, (label + ' ').repeat(4).trim() + ' ' + 'W'.repeat(40))); }
        }
        if (lang !== 'en' && hash === 'overview' && !routed) { await judgeLongText(page, where, look); }
        if (hash === 'overview') { judgeFacts(where + '/widest facts', await page.evaluate(CHECKS.factsStress)); }    // #117
        if (hash === 'limits' && !m.meters && !routed) { fail(`${where}: no meter on Limits`); }
        if (SHOTS === 'all' || (SHOTS === 'narrow' && size === SIZES[SIZES.length - 1])) {
          await page.screenshot({ path: path.join(OUT, `widths-${lang}-${look}-${state}-${hash}-${sizeName(size)}.png`) });
        }
        result.widths[where] = { over: m.over, vw: m.vw };
      }
    } catch (e) {
      fail(`widths/${lang}/${look}/${state}/${hash}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`widths/${lang}/${look}/${state}/${hash}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
}

// ── #118, step widths: the Overview with its scoped limit card warned and critical ───────────────────────────────────

// No dev scenario warns the scoped limit (the Fable weekly card), so the probe answers the normal scenario's state with it
// warned or critical (SCOPED_ROUTES: its severity and percent, as the warning and critical scenarios draw the session and
// weekly limits). Night City's chip after the card's name then leaves its note no room beside it (Edgerun's in the default
// window, both looks at 1060 x 640): the note moves under its title, and only the limit cards' row may grow (#117's critic,
// finding 2). SCOPED_LOOKS: Night City's two looks, and since #117 Nostromo's (no chip there, but its facts make room: they
// may move under the figure, and only the limit cards' row may grow with them).
const SCOPED_STATES = list('scoped', 'scoped-warning,scoped-critical');
const SCOPED_LOOKS = ['night_city', 'edgerun', 'nostromo'];
const SCOPED_ROUTES = { 'scoped-warning': ['warning', 74], 'scoped-critical': ['critical', 93] };
// Each Overview card's top and height, the scoped card's classes and its note's line, and #main's heights.
const SCOPED_CARDS = () => {
  const main = document.getElementById('main');
  const cards = {};
  main.querySelectorAll('.nm-grid > [data-card]').forEach((c) => {
    const b = c.getBoundingClientRect();
    cards[c.getAttribute('data-card')] = { top: +b.top.toFixed(1), h: +b.height.toFixed(1) };
  });
  const scoped = main.querySelector('.nm-grid > [data-card="limit-scoped"]');
  const meta = scoped && scoped.querySelector(':scope > .nm-card-in > .nm-card-t > .nm-meta-t');
  const tag = scoped && scoped.querySelector(':scope > .nm-card-in > .nm-card-t > :is(.nm-tag, .nm-ttl)');
  const t = tag && tag.getBoundingClientRect();
  return { main: [main.clientHeight, main.scrollHeight], cards, cls: scoped ? scoped.className : '',
    own: !!(meta && t && meta.getBoundingClientRect().top >= (t.top + t.bottom) / 2) };
};

/* The Overview in a look with its scoped limit card warned or critical, at each size, beside the same look's normal Overview:
 * measured and judged as the widths step judges every view (English's record names nothing of these states but Night City's
 * heading), and no card outside the scoped card's row taller than in the normal view by more than 0.5 px (only the row that
 * holds the card grows). #main's heights of both, and whether the note moved, are kept (page_probe.json's scoped). */
async function scopedView(browser, server, lang, look, state) {
  const [severity, percent] = SCOPED_ROUTES[state];
  const routes = async (page) => {
    await page.route('**/api/state*', async (r) => {
      try {
        const res = await r.fetch();
        if (res.status() !== 200) { return await r.fulfill({ response: res }); }
        const body = await res.json();
        ((body.state.usage && body.state.usage.limits) || []).filter((l) => l.kind === 'weekly_scoped').forEach((l) => {
          Object.assign(l, { severity, percent, used_pct_of_weekly: percent });
        });
        return await r.fulfill({ response: res, body: JSON.stringify(body), headers: Object.assign({}, res.headers(), { etag: '' }) });
      } catch (e) {
        return undefined;                         // the page closed while the answer was on its way
      }
    });
  };
  result.scoped = result.scoped || {};
  const plain = await openPage(browser, server, look, 'overview', { size: SIZES[0] });
  const held = await openPage(browser, server, look, 'overview', { size: SIZES[0], routes });
  try {
    for (const size of SIZES) {
      await resize(plain.page, size);
      await resize(held.page, size);
      const where = `widths/${lang}/${look}/${state}/overview/${sizeName(size)}`;
      const m = await held.page.evaluate(CHECKS.measure, LISTS);
      chipItems(m, lang, await held.page.evaluate(CHECKS.chips));
      judgeWidths(where, lang, look, state, 'overview', size, m);
      const was = await plain.page.evaluate(SCOPED_CARDS);
      const now = await held.page.evaluate(SCOPED_CARDS);
      if (!now.cls.includes(severity === 'warning' ? 'is-warn' : 'is-crit')) { fail(`${where}: the scoped card is not ${severity} (${now.cls})`); }
      const row = now.cards['limit-scoped'].top;
      const grown = Object.keys(now.cards).filter((k) => Math.abs(now.cards[k].top - row) > 0.5 && was.cards[k] && now.cards[k].h > was.cards[k].h + 0.5);
      if (grown.length) {
        fail(`${where}: a row the scoped card is not in grew with it: ${grown.map((k) => `${k} ${was.cards[k].h} -> ${now.cards[k].h}`).join(', ')}`);
      }
      result.scoped[where] = { main: now.main, normal: was.main, own: now.own, scoped: [was.cards['limit-scoped'].h, now.cards['limit-scoped'].h] };
    }
  } catch (e) {
    fail(`widths/${lang}/${look}/${state}/overview: ${String(e).split('\n')[0]}`);
  }
  for (const v of [plain, held]) {
    if (v.errors.length) { fail(`widths/${lang}/${look}/${state}/overview: page errors: ${v.errors.slice(0, 3).join(' | ')}`); }
    await v.context.close();
  }
}

// ── #117, step widths: the Overview's limit facts at their widest ──────────────────────────────────────────────────

/* factsStress()'s cards (page_checks.js; tests/test_server.py's facts_problems judges the same): each limit card's facts
 * and chip inside the card (past), at least 2 px off the figure's box where they sit beside it (gap; crossing it is
 * negative) or under it (drop), the chip's words inside its frame (out) and on one line, the reset time on one line, and no
 * content cut off at the card's foot (clip). */
function judgeFacts(where, facts) {
  if (!facts || !facts.length) { fail(`${where}: no limit card was read`); return; }
  for (const c of facts) {
    const name = `${where}: ${c.card} at ${c.figure}, "${c.time}", "${c.chip}"`;
    if (c.past > 0.5) { fail(`${name}: its facts run ${c.past} px past the card`); }
    if (c.gap !== null && c.gap < 2) { fail(`${name}: its facts sit ${c.gap} px from the figure`); }
    if (c.out > 0.5) { fail(`${name}: the chip's words run ${c.out} px out of its frame`); }
    if (c.lines > 1) { fail(`${name}: the chip's word takes ${c.lines} lines`); }
    if (c.clip > 1) { fail(`${name}: the card cuts ${c.clip} px of its content off`); }
    if (c.timeLines > 1) { fail(`${name}: the reset time takes ${c.timeLines} lines`); }    // #117's review
    if (c.drop !== null && c.drop < 2) { fail(`${name}: its facts sit ${c.drop} px under the figure`); }    // #117's review
  }
}

// #117's critic, finding 1: the three-column Overview from its narrowest to the default window's width, where a facts column
// that only shrinks ran the reset time over the figure (1020 and 1040 px among them), 640 px tall.
const FACTS_WIDTHS = Array.from({ length: 21 }, (_, i) => [1000 + 10 * i, 640]);

/* The Overview in a look at every width of FACTS_WIDTHS, each limit card at its widest (judgeFacts); how many cards' facts
 * sit under the figure, and their heights, are kept (page_probe.json's facts). */
async function factsSweepLook(browser, server, lang, look) {
  result.facts = result.facts || {};
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size: FACTS_WIDTHS[0] });
  try {
    for (const size of FACTS_WIDTHS) {
      await resize(page, size);
      const where = `facts/${lang}/${look}/${sizeName(size)}`;
      const facts = await page.evaluate(CHECKS.factsStress);
      judgeFacts(where, facts);
      result.facts[where] = (facts || []).map((c) => [c.card, c.under ? 'under' : 'beside', c.h]);
    }
  } catch (e) {
    fail(`facts/${lang}/${look}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`facts/${lang}/${look}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

// #117's review: English's normal Overview keeps the plan's layout at the default window and at 1060 x 640 (the decision on
// #117): in the looks whose limit facts sit beside the figure, each card's facts stay beside it, at least 2 px off, and at
// 1060 x 640 the grid's rows are the plan's (FACTS_NORMAL_ROWS, within LAYOUT_TOLERANCE). Nostromo: the cost row and the
// last row as the plan and its critic measured them (finding 1: 303 and 157, the cost card's note on its own line); the
// limit row c07f51d's 188 px and finding 8's sub-px growth, since at the stand-in's clock (7:39 PM) RESETS keeps its line
// beside the time (the plan's 202.1 px is a reset that wrapped over its time, at another clock). Gates as the code at
// c07f51d laid it out (#117 does not move it). A rule that moved the facts under the figure there would grow the limit
// row. The 1200 x 780 rows are the layout record's.
const FACTS_NORMAL_LOOKS = ['nostromo', 'gates-dark', 'gates-light'];
const FACTS_NORMAL_SIZES = [[1200, 780], [1060, 640]];
const FACTS_NORMAL_ROWS = {
  'nostromo|1060x640': [188.9, 303, 157],
  'gates-dark|1060x640': [179, 251, 156],
  'gates-light|1060x640': [179, 251, 156],
};

/* The normal scenario's Overview in English in a look of FACTS_NORMAL_LOOKS at FACTS_NORMAL_SIZES: its limit cards as shown
 * (factsStress(true), judgeFacts), each with its facts beside the figure, and the grid's rows (page_probe.json's
 * factsNormal). */
async function factsNormalLook(browser, server, look) {
  result.factsNormal = result.factsNormal || {};
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size: FACTS_NORMAL_SIZES[0] });
  try {
    for (const size of FACTS_NORMAL_SIZES) {
      await resize(page, size);
      const where = `facts normal/en/${look}/${sizeName(size)}`;
      const facts = await page.evaluate(CHECKS.factsStress, true);
      const rows = await page.evaluate(() => {
        const grid = document.querySelector('#main .nm-grid');
        return grid ? getComputedStyle(grid).gridTemplateRows.split(' ').map((v) => Math.round(parseFloat(v) * 10) / 10) : null;
      });
      judgeFacts(where, facts);
      for (const c of facts || []) { if (c.under) { fail(`${where}: ${c.card}'s facts sit under its figure, not beside it`); } }
      const want = FACTS_NORMAL_ROWS[`${look}|${sizeName(size)}`];
      if (want && !(rows && rows.length === want.length && rows.every((v, i) => Math.abs(v - want[i]) <= LAYOUT_TOLERANCE))) {
        fail(`${where}: the grid's rows are ${rows && rows.join(' / ')} px, the plan's ${want.join(' / ')}`);
      }
      result.factsNormal[where] = { rows, facts: (facts || []).map((c) => [c.card, c.under ? 'under' : 'beside', c.gap, c.h]) };
    }
  } catch (e) {
    fail(`facts normal/en/${look}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`facts normal/en/${look}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

// ── step layout: the Overview as English laid it out before #117 and #118 ───────────────────────────────────────────

// tests/fixtures/overview_layout_english.json: English's Overview as the code at c07f51d laid it out in this browser (a copy
// made with git archive, before #117 and #118 changed its rows), every look, the widths step's scenarios and routed states, at
// LAYOUT_SIZES: made by this step with --record-layout, never re-recorded. There those tickets move only what LAYOUT_CHANGED
// names.
const RECORD_LAYOUT = opt('record-layout', '');
const LAYOUT_FILE = path.join(REPO, 'tests', 'fixtures', 'overview_layout_english.json');
const LAYOUT_RECORD = !RECORD_LAYOUT && fs.existsSync(LAYOUT_FILE) ? JSON.parse(fs.readFileSync(LAYOUT_FILE, 'utf8')) : null;
const LAYOUT_SIZES = [[1200, 780], [720, 480]];
const LAYOUT_TOLERANCE = 1;                   // px a reading may be from the record's
// What a ticket moves on purpose, each {looks, states ('*' or a list), sizes, part, at, why}: part is 'main', 'grid', 'rows'
// or a card's name, at '*' (all of the part) or a list of what in the card ('box', or a words key). Each must move by more
// than LAYOUT_TOLERANCE in every view it names, or the step fails.
const LAYOUT_CHANGED = [];
// #118: Edgerun's surfaces note ("share, 7 days"), cut with "…" beside its title in the default window, moves under it, and
// the card's two rows under it with it (the card's box and the grid's rows stay: the card had the room).
LAYOUT_CHANGED.push({ looks: ['edgerun'], states: '*', sizes: ['1200x780'], part: 'surfaces',
  at: ['div.nm-card-in:1>div.nm-card-t:1>span.nm-meta-t:2', 'div.nm-card-in:1>div.nm-mix:2>div.nm-mrow:1>span.k:1',
    'div.nm-card-in:1>div.nm-mix:2>div.nm-mrow:1>span.v:3', 'div.nm-card-in:1>div.nm-mix:2>div.nm-mrow:2>span.k:1',
    'div.nm-card-in:1>div.nm-mix:2>div.nm-mrow:2>span.v:3'], why: '#118: the surfaces note under its title' });
// #117's critic, finding 2 (decided on #117: a taller card grows its own row, not every row): Night City's rows share the
// grid's height by their proportions but each takes what its cards need, where fr rows grew every row by the row that needed
// most. Where the window is too short for the grid (the banner states, and Edgerun's critical heading, 2 px taller), the
// limit cards' row needs 6 px more than its share: it no longer stretches the cost row (by 9 to 11 px) and the last row (4 to
// 5 px), so the page scrolls 14 to 16 px less, and Edgerun's critical Overview fits the default window (it scrolled 2 px).
// So in every window too short for the grid, not only these recorded views (#117's review; English, the normal state, both
// looks): at 1060 x 640 the cost row 16 to 17 px shorter and the last row 3 to 4 px, at 1200 x 700 9 to 11 and 4.5 to
// 5.3 px, at 1017 x 700 (night_city) 46 and 20 px, at 1100 x 640 the limit row 5.5 to 6.5 px and the last row up to
// 10.5 px; the page scrolls 13 to 66 px less. The record's sizes (1200 x 780, 720 x 480) hold none of these.
LAYOUT_CHANGED.push(...['main', 'grid', 'rows', 'cost', 'efficiency', 'models', 'surfaces', 'burn'].flatMap((part) => [
  { looks: ['night_city', 'edgerun'], states: ['stale', 'status-offline'], sizes: ['1200x780'], part, at: '*', why: "#117's critic, finding 2: rows grow alone" },
  { looks: ['edgerun'], states: ['critical'], sizes: ['1200x780'], part, at: '*', why: "#117's critic, finding 2: rows grow alone" }]));
const layoutMade = {};

/* One view's layout against the record's: every reading within LAYOUT_TOLERANCE and the words' lines equal, nothing the
 * record has missing and nothing it lacks added, but what LAYOUT_CHANGED names here, of which something must have moved.
 * Returns the largest difference of what it held to the record. */
function judgeLayout(where, key, got, look, state, size) {
  const want = LAYOUT_RECORD.views[key];
  if (!want) { if (!unrecorded(where, look, 'the layout record')) { fail(`${where}: the layout record has no view ${key}`); } return 0; }
  if (!got) { fail(`${where}: no Overview grid`); return 0; }
  const here = LAYOUT_CHANGED.filter((c) => c.looks.includes(look) && (c.states === '*' || c.states.includes(state)) &&
    c.sizes.includes(sizeName(size)));
  const named = (part, at) => here.filter((c) => c.part === part && (c.at === '*' || c.at.includes(at)));
  const moved = new Set();
  const problems = [];
  let most = 0;
  // a reading against the record's: each number within the tolerance, and a words reading's fifth number (its lines) equal
  const compare = (part, at, a, b, words) => {
    let off = a.length !== b.length || (words && a[4] !== b[4]) ? Infinity : 0;
    for (let i = 0; i < (words ? 4 : b.length) && off !== Infinity; i++) { off = Math.max(off, Math.abs(a[i] - b[i])); }
    const changes = named(part, at);
    if (changes.length) {
      if (off > LAYOUT_TOLERANCE) { changes.forEach((c) => moved.add(c)); }
      return;
    }
    if (off > LAYOUT_TOLERANCE) { problems.push(`${part}${at ? ' ' + at : ''} is ${JSON.stringify(a)}, the record's ${JSON.stringify(b)}`); }
    most = Math.max(most, off);
  };
  compare('main', null, got.main, want.main);
  compare('grid', null, got.grid, want.grid);
  compare('rows', null, got.rows, want.rows);
  for (const name of new Set([...Object.keys(want.cards), ...Object.keys(got.cards)])) {
    const g = got.cards[name], w = want.cards[name];
    if (!g || !w) { problems.push(`the card ${name} is ${g ? 'not in the record' : 'not on the page'}`); continue; }
    compare(name, 'box', g.box, w.box);
    for (const at of new Set([...Object.keys(w.words), ...Object.keys(g.words)])) {
      if (g.words[at] && w.words[at]) { compare(name, at, g.words[at], w.words[at], true); continue; }
      if (named(name, at).length) { named(name, at).forEach((c) => moved.add(c)); continue; }
      problems.push(`${name} ${at} is ${g.words[at] ? 'not in the record' : 'not on the page'}`);
    }
  }
  here.filter((c) => !moved.has(c)).forEach((c) => problems.push(`LAYOUT_CHANGED's ${c.part} (${c.why}) moved nothing here`));
  problems.slice(0, 5).forEach((p) => fail(`${where}: ${p}`));
  if (problems.length > 5) { fail(`${where}: and ${problems.length - 5} more readings off the record`); }
  return +most.toFixed(2);
}

/* The Overview in one look and state, at each of LAYOUT_SIZES: its layout() judged against the record, or kept for it. */
async function layoutView(browser, server, look, state, routed) {
  const flags = {};
  const spec = routed ? ROUTES[state] : null;
  const where = `layout/en/${look}/${state}/overview`;
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size: LAYOUT_SIZES[0], routes: spec && spec.route ? (p) => spec.route(p, flags) : null });
  try {
    if (spec && spec.then) { await spec.then(page, flags, 'overview'); }
    for (const size of LAYOUT_SIZES) {
      await resize(page, size);
      const key = `${look}|${state}|${sizeName(size)}`;
      const got = await page.evaluate(CHECKS.layout);
      if (RECORD_LAYOUT) { layoutMade[key] = got; continue; }
      result.layout[`${where}/${sizeName(size)}`] = { most: judgeLayout(`${where}/${sizeName(size)}`, key, got, look, state, size) };
    }
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

/* The layout step: English's Overview in every look, scenario and routed state against the record, or with --record-layout
 * written to its file once. */
async function layoutStep(browser, t0) {
  result.layout = {};
  const file = RECORD_LAYOUT ? path.resolve(RECORD_LAYOUT) : '';
  if (file && fs.existsSync(file)) { fail(`--record-layout: ${file} exists; it is never made again`); return; }
  if (!file && !LAYOUT_RECORD) { fail(`layout: no record at ${LAYOUT_FILE}`); return; }
  const before = failures.length;
  for (const scenario of SCENARIOS) {
    const server = await startServer(scenario, 'en');
    try {
      for (const look of LOOKS) {
        await layoutView(browser, server, look, scenario, false);
        if (scenario === 'normal') { for (const state of ROUTED) { await layoutView(browser, server, look, state, true); } }
      }
      console.log('layout', scenario, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
    } finally {
      await stopServer(server);
    }
  }
  if (file) { writeLayoutRecord(file, failures.length > before); return; }
  const most = Math.max(0, ...Object.values(result.layout).map((v) => v.most));
  console.log(`layout: ${Object.keys(result.layout).length} views against the record, the largest difference ${most} px`);
}

/* --record-layout: the views layoutView kept, one card a line. Not written once the file exists, after a failure in the step,
 * or with a view missing or without a grid. */
function writeLayoutRecord(file, failed) {
  const want = LOOKS.length * (SCENARIOS.length + (SCENARIOS.includes('normal') ? ROUTED.length : 0)) * LAYOUT_SIZES.length;
  const views = Object.keys(layoutMade).sort();
  if (fs.existsSync(file)) { fail(`--record-layout: ${file} exists; it is never made again`); return; }
  if (failed || views.length !== want || views.some((key) => !layoutMade[key])) {
    fail(`--record-layout: ${views.length} views of ${want}, or a failure on the way: ${file} not written`);
    return;
  }
  const about = 'English\'s Overview as the dashboard laid it out before #117 and #118 (the code at c07f51d, a copy made with git ' +
    'archive), in headless Chromium at a device pixel ratio of 1, by tests/browser/page_probe.js\'s layout step with ' +
    '--record-layout: the dev server\'s ' + SCENARIOS.join(', ') + ' scenarios and the routed ' + ROUTED.join(', ') + ' states, ' +
    'its clock and the page\'s held at ' + MOMENT + ', the page in UTC with reduced motion, the looks ' + LOOKS.join(', ') +
    ', at the ' + LAYOUT_SIZES.map((s) => s.join(' x ')).join(' and ') + ' windows (views: look|state|size). Each view: #main\'s ' +
    'client and scroll heights (main), the grid\'s box and rows, and each card by its data-card with its box and the words of ' +
    'each element in it that has words of its own (layout() in tests/browser/page_checks.js: each line as high as its line box), ' +
    'keyed by the element\'s path in the card, each step its tag, classes and place among its siblings. Boxes are [left, top, ' +
    'right, bottom] in px from #main\'s top left, to 0.1 px; the words\' fifth number is their lines. Never re-recorded.';
  const lines = views.map((key) => {
    const v = layoutMade[key];
    const cards = Object.keys(v.cards).map((name) => '  ' + JSON.stringify(name) + ': ' + JSON.stringify(v.cards[name]));
    return ' ' + JSON.stringify(key) + ': {"main": ' + JSON.stringify(v.main) + ', "grid": ' + JSON.stringify(v.grid) + ', "rows": ' +
      JSON.stringify(v.rows) + ', "cards": {\n' + cards.join(',\n') + '\n }}';
  });
  fs.writeFileSync(file, '{"_about": ' + JSON.stringify(about) + ',\n"views": {\n' + lines.join(',\n') + '\n}}\n');
  console.log('layout record written: ' + file + ' (' + views.length + ' views)');
}

// ── step subtabs (#126): the Overview's sub-tabs ────────────────────────────────────────────────────────────────────────

// Overseer in Boy (LOOK's overseer, #145): its colours change colours only, so its other four draw Boy's boxes (the step's comment)
const SUBTAB_LOOKS = ['nostromo', 'night_city', 'edgerun', 'gates-dark', 'gates-light', ...STARBASE_LOOKS, 'overseer'];
const SUBTAB_LANGS = ['en', 'pseudo', 'fr', 'es', 'tr'];        // every language the app has, and the pseudo-locale
const SUBTAB_WIDE = ['1200x780', '1060x640'];
const SUBTAB_TOLERANCE = 1;                    // px a card's box may be from ALL's, or from before #126
// What moves all the same, each {kind, langs, looks, sizes, scopes, states, why}: kind 'head' (on ALL the head is taller than
// without the row, so every card under it moves; and as much when the first reading lands, before which the head has no row),
// 'cards' (at a wide size a tab moves a card from where it stands on ALL) or 'title' (on ALL the head keeps its height with the
// row, but its title stands more than SUBTAB_TOLERANCE from where it stood without it: no card moves; Chris's answer 3's
// centring outside English, where the head did not grow). states: the SUBTAB_STATES it is seen in (none: any,
// as words move it whatever the state). Each must be seen in every view it names (each of its langs, looks and sizes; for
// 'cards' on one of its scopes at least), or the step fails. under (a head entry): the row stands on a line of its own under
// the title there; everywhere else it stands on the title's line (SUBTAB_FOOT).
// English's head holds in every look at every size, and since Chris's answer 4 (2026-12-24) English's cards hold at both
// wide sizes too: on a tab the three re-counted cards keep ALL's words as the room of their own title and note (app.js:
// data-room), and 5H's English words are no longer than ALL's ("this block" for "this cycle"), so no English entry is
// named and a move there fails. Since Chris's answer 6 (2026-12-24, "fix them") the same holds in French, Spanish and
// Turkish: a card's title or note whose words on a tab were longer than ALL's, so that in a narrow card it went under its
// title (or took another line) on one tab and not the other, has shorter words (docs/l10n, for the native check), and each
// note keeps its line on every tab (subtabLines), so no card entry of theirs is named and a move there fails. What is named:
// a longer language's sentence that needs another line beside the row, the heads whose title the centring moves, and the
// pseudo-locale's longer words. Listed for Chris (#126); the 720 x 480 card moves are his answer 2 and are not checked.
// Early in a cycle the week began before it: 7D's share is the whole cycle (100 %, wider than a share mid-cycle), so the words
// beside a share have less room in a narrow card, and a tile's label (AVG PER DAY, OF WEEK'S COST) shares a tile's room with
// ALL's (TODAY, 7 DAYS); the note that says from when it counts takes one line, where ALL's scale and its note stand. Since
// Chris's answer 5 (2026-12-24) French, Spanish and Turkish use shorter words there (docs/l10n, for the native check), each on
// one line at 1060 x 640, and since his answer 6 Gates stands a scoped tab's share under its window's cost with no gap (its
// sheet: Turkish Fable's $41,02 leaves the share no room beside it), so no early entry is named.
const SUBTAB_KNOWN = [
  { kind: 'head', langs: ['fr'], looks: ['nostromo', 'night_city', 'edgerun', 'starbase-empire', 'starbase-republic'], sizes: ['1060x640'],
    why: "#126: French's sentence needs another line beside the row" },
  { kind: 'head', langs: ['fr'], looks: ['starbase-dominion'], sizes: ['720x480'], under: true,
    why: "#126: the French row does not fit beside the title in the crown, so it stands on a line of its own under it" },
  { kind: 'head', langs: ['pseudo'], looks: ['nostromo', 'starbase-empire', 'starbase-republic'], sizes: ['1200x780'],
    why: "#126: the pseudo-locale's sentence needs another line beside the row" },
  { kind: 'head', langs: ['pseudo'], looks: ['nostromo', 'night_city', 'edgerun', 'starbase-empire', 'starbase-republic'], sizes: ['1060x640'],
    why: "#126: the pseudo-locale's sentence needs another line beside the row" },
  { kind: 'head', langs: ['pseudo'], looks: ['nostromo'], sizes: ['720x480'], under: true,
    why: "#126: the pseudo-locale's head needs another line for the row, under the title" },
  { kind: 'head', langs: ['pseudo'], looks: ['starbase-dominion'], sizes: ['1060x640', '720x480'], under: true,
    why: "#126: the pseudo-locale's row does not fit beside the title in the crown, so it stands on a line of its own under it" },
  { kind: 'head', langs: ['es', 'tr'], looks: ['nostromo'], sizes: ['1200x780'],
    why: "#126: the sentence's two lines beside the row are 12 px each, as English's are in a short window, where they were 18: the head is shorter" },
  { kind: 'head', langs: ['es', 'tr'], looks: ['starbase-republic'], sizes: ['1200x780'], why: "#126: the sentence needs another line beside the row" },
  { kind: 'head', langs: ['tr'], looks: ['starbase-republic'], sizes: ['1060x640'], why: "#126: the sentence needs another line beside the row" },
  // Chris's answer 3 (2026-12-24): outside English the title stands at the middle of a taller sentence beside the row, not on
  // its first line's baseline, from where French's second line hung 13 px below the title, as it did before #126
  { kind: 'head', langs: ['fr'], looks: ['starbase-republic'], sizes: ['1200x780'],
    why: "#126: the title stands at the middle of the sentence's two lines (Chris's answer 3), which no longer hang below its baseline: the head is shorter" },
  // ... and where the head keeps its height: Nostromo's sentence takes three lines of 12 px beside the row where it took two of
  // 18 without it (36 px both ways), and the title, on the sentence's foot before #126 as on English's same head at
  // 1060 x 640, stands 5 px higher, at the middle. Chris kept it so (his answer 7 on #126, 2026-12-24)
  { kind: 'title', langs: ['fr'], looks: ['nostromo'], sizes: ['1200x780'],
    why: "#126: the head keeps its 36 px, and the title stands at the middle of the sentence's three lines (Chris's answer 3), 5 px above its foot, where English's same head keeps it" },
  { kind: 'title', langs: ['es', 'tr'], looks: ['nostromo'], sizes: ['1060x640'],
    why: "#126: the head keeps its 36 px, and the title stands at the middle of the sentence's three lines (Chris's answer 3), 5 px above its foot, where English's same head keeps it" },
  { kind: 'cards', langs: ['pseudo'], looks: ['gates-dark', 'gates-light'], sizes: ['1060x640'], scopes: ['scoped'],
    why: "#126: in the pseudo-locale the scoped tab's cost title takes one line fewer than ALL's" },
  { kind: 'cards', langs: ['pseudo'], looks: ['overseer'], sizes: ['1060x640'], scopes: ['session'],
    why: "#126: in the pseudo-locale 5H's notes take another line than ALL's" },
];
const subtabSeen = new Map();                  // an entry -> the views (lang|look|size) it was seen in
// #126's recheck: where the row stands on the title's line, its foot minus the title's foot, px (SUBTAB_TOLERANCE either way):
// the title's foot, but 1 px above it in Gates and Empire, which centre a row 1 px shorter in its title's line, 2 px above
// it in Federation, which lines them up by their last baselines, and in Empire at 720 x 480, whose row stands at the title's
// top, 10 px above it. Each is what the looks measured in every language (named, so a rounding of a tenth of a pixel never
// fails a row that did not move). A row on more than one line, or whose foot leaves this, fails (the review's R5 and R6
// coming undone in Republic, Federation or Dominion: the row below the title's line, or the crown's row on two or three lines).
const SUBTAB_FOOT = { 'starbase-federation': { all: -2 }, 'starbase-empire': { all: -1, '720x480': -10 }, 'gates-dark': { all: -1 },
  'gates-light': { all: -1 } };
const subtabFoot = (look, size) => { const f = SUBTAB_FOOT[look] || {}; return f[sizeName(size)] !== undefined ? f[sizeName(size)] : f.all || 0; };
// Chris's answer 2 on #126 (2026-12-24): the looks where the pointer on an unchosen tab changes its word's colour alone, to a page
// tab's under the pointer ('word'): Overseer, whose side lines mark the chosen tab alone. The other looks draw their own segments.
const SUBTAB_HOVER = { overseer: 'word' };

/* Chris's answer 3 on #126 (2026-12-24): the heading's contents stay centred as it grows. Outside English (English's head never
 * grows with the row, and keeps its look's own alignment: Nostromo's title on the sentence's foot), where the sentence stands
 * beside the title's line and takes more room than the title, the title stands at the middle of the head's content box (its
 * row on its line, as SUBTAB_FOOT says), whether or not the head grew (SUBTAB_KNOWN's title entries name where it did not);
 * where the sentence or the row stands on a line of its own, the title, the row and the sentence together stand at its middle.
 * Each within SUBTAB_TOLERANCE. */
function subtabCentred(got, tag, lang) {
  if (lang === 'en' || !got || !got.h1 || !got.sub || !got.headIn) { return; }
  const mid = (got.headIn[1] + got.headIn[3]) / 2;
  const off = (top, bottom) => Math.round(((top + bottom) / 2 - mid) * 10) / 10;
  const beside = Math.min(got.h1[3], got.sub[3]) - Math.max(got.h1[1], got.sub[1]) > SUBTAB_TOLERANCE;
  if (beside) {
    if (got.sub[3] - got.sub[1] > got.h1[3] - got.h1[1] + SUBTAB_TOLERANCE && Math.abs(off(got.h1[1], got.h1[3])) > SUBTAB_TOLERANCE) {
      fail(`${tag}: the title stands ${off(got.h1[1], got.h1[3])} px from the head's middle beside a sentence of ${Math.round((got.sub[3] - got.sub[1]) * 10) / 10} px (Chris's answer 3: centred)`);
    }
    return;
  }
  const parts = [got.h1, got.sub].concat(got.row ? [got.row] : []);
  const top = Math.min(...parts.map((b) => b[1])), bottom = Math.max(...parts.map((b) => b[3]));
  if (Math.abs(off(top, bottom)) > SUBTAB_TOLERANCE) { fail(`${tag}: the head's title, row and sentence stand ${off(top, bottom)} px from its middle (Chris's answer 3: centred)`); }
}

function subtabKnown(kind, lang, look, size, scope, state) {
  return SUBTAB_KNOWN.filter((k) => k.kind === kind && k.langs.includes(lang) && k.looks.includes(kin(look)) && k.sizes.includes(sizeName(size)) &&
    (!scope || !k.scopes || k.scopes.includes(scope)) && (!k.states || k.states.includes(state || 'fable')));
}

function subtabSaw(known, lang, look, size) {
  known.forEach((k) => { if (!subtabSeen.has(k)) { subtabSeen.set(k, new Set()); } subtabSeen.get(k).add(`${lang}|${kin(look)}|${sizeName(size)}`); });
}

const sameBox = (a, b) => !!a && !!b && a.length === b.length && a.every((v, i) => Math.abs(v - b[i]) <= SUBTAB_TOLERANCE);

// Chris's answer 6 on #126 (2026-12-24, "fix them"): in these languages, at SUBTAB_WIDE, the cost, cache and model mix cards'
// titles and notes keep on every tab the line ALL's take: each one's top in its card's title row and its height within
// SUBTAB_TOLERANCE of ALL's (subTabsRead's titles). A note that goes under its title on a tab where ALL's stands beside it, or
// that takes another number of lines, fails even where the card keeps its box (before, inside the card what stood under it
// went 16 to 20 px lower); English's notes have kept their lines since Chris's answer 4. Never named in SUBTAB_KNOWN: the
// words are shortened instead (docs/l10n, for the native check). The pseudo-locale's longer words move cards that
// SUBTAB_KNOWN names, and are not held here.
const SUBTAB_LINE_LANGS = ['en', 'fr', 'es', 'tr'];
const SUBTAB_LINE_CARDS = { cost: "the cost card's", efficiency: "the cache card's", models: "the model mix's" };
function subtabLines(all, got, tag, lang, size) {
  if (!SUBTAB_LINE_LANGS.includes(lang) || !SUBTAB_WIDE.includes(sizeName(size))) { return; }
  if (!all.titles || !got.titles) { fail(`${tag}: no title lines read`); return; }
  for (const key of Object.keys(SUBTAB_LINE_CARDS)) {
    if (!all.titles[key] && !got.titles[key]) { continue; }
    if (!all.titles[key] || !got.titles[key]) { fail(`${tag}: ${SUBTAB_LINE_CARDS[key]} title line is ${got.titles[key] ? 'drawn' : 'gone'} where ALL's is ${all.titles[key] ? 'drawn' : 'gone'}`); continue; }
    for (const part of ['title', 'note']) {
      const a = all.titles[key][part], g = got.titles[key][part];
      if (!a && !g) { continue; }
      if (!a || !g) { fail(`${tag}: ${SUBTAB_LINE_CARDS[key]} ${part} is ${g ? 'drawn' : 'gone'} where ALL's is ${a ? 'drawn' : 'gone'}`); continue; }
      if (Math.abs(g.at[0] - a.at[0]) > SUBTAB_TOLERANCE || Math.abs(g.at[1] - a.at[1]) > SUBTAB_TOLERANCE) {
        fail(`${tag}: ${SUBTAB_LINE_CARDS[key]} ${part} "${g.words}" stands ${g.at[0]} px into its title row, ${g.at[1]} px tall, ` +
          `where ALL's "${a.words}" stands ${a.at[0]} px, ${a.at[1]} px tall (Chris's answer 6: each note keeps its line on every tab)`);
      }
    }
  }
}

// The review of Chris's answer 6 on #126: Gates stands a tab's share under the window's cost with no gap, on a line box of the
// figure's own size (its sheet), which must change nothing where the share stands beside the figure: there the figure keeps
// its line box, and stands where ALL's does (it stood 2 px higher on every tab, and what is under it 4 px, outside English
// where the share and its words sit side by side: at 720 x 480 and from about 1280 px wide). In every language, look and
// size, where on ALL and on the tab the plan (the share and its words) stands beside the figure, as tall on both, and the
// figure's words are as large (else where they stand follows the words, not the tab): their middle in the card within
// SUBTAB_TOLERANCE of ALL's.
function subtabFigure(all, got, tag) {
  const a = all.hero, g = got.hero;
  if (!a || !g || !a.beside || !g.beside || Math.abs(a.plan[1] - g.plan[1]) > SUBTAB_TOLERANCE || Math.abs(a.size - g.size) > 0.5) { return; }
  if (Math.abs(g.mid - a.mid) > SUBTAB_TOLERANCE) {
    fail(`${tag}: the cost card's figure "${g.words}" stands ${g.mid} px into the card (its words' middle), where ALL's "${a.words}" stands ` +
      `${a.mid} px, its share beside it on both, ${g.plan[1]} px tall (the review of Chris's answer 6: nothing moves where the share stands beside it)`);
  }
}

/* One look in one language: every size, every tab. */
async function subtabsLook(browser, server, lang, look) {
  const where = `subtabs/${lang}/${look}`;
  result.subtabs = result.subtabs || {};
  const shots = path.join(OUT, 'subtabs');
  fs.mkdirSync(shots, { recursive: true });
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size: SIZES[0], settings: { dashboard_prefs: { overviewScope: 'all' } } });
  try {
    for (const size of SIZES) {
      await resize(page, size);
      const at = `${where}/${sizeName(size)}`;
      const choose = async (scope) => { await page.click(`#main .nm-subtabs [data-scope="${scope}"]`); await settle(page, false); };
      if (!(await page.$('#main .nm-subtabs'))) { fail(`${at}: no sub-tabs`); continue; }
      await choose('all');
      const all = await page.evaluate(CHECKS.subTabsRead, false);
      const today = await page.evaluate(CHECKS.subTabsRead, true);
      const view = { headToday: today.headH, head: all.headH, tabs: all.tabs.map((t) => t.scope), moved: {} };
      const under = subtabKnown('head', lang, look, size).some((k) => k.under);
      const judge = (got, scope) => {
        const tag = `${at}/${scope}`;
        got.tabs.filter((t) => t.cut).forEach((t) => fail(`${tag}: the tab ${t.word} is cut`));
        if (got.overTitle || got.overSub) { fail(`${tag}: the row is over ${got.overTitle ? 'the title' : 'the sentence'}`); }
        if (got.wide) { fail(`${tag}: the head runs past its box`); }
        if (Math.abs(got.headH - all.headH) > 0.5) { fail(`${tag}: the head is ${got.headH} px, ${all.headH} on ALL`); }
        // #126's recheck: the tabs on one line, and the row on the title's line with its foot where the look puts it, or
        // where SUBTAB_KNOWN says so, whole under the title
        const tops = got.tabs.map((t) => t.box[1]).sort((a, b) => a - b);
        const lines = 1 + tops.filter((v, i) => i > 0 && v - tops[i - 1] > SUBTAB_TOLERANCE).length;
        if (tops.length && lines > 1) { fail(`${tag}: the tabs stand on ${lines} lines`); }
        if (got.row && got.h1) {
          const foot = Math.round((got.row[3] - got.h1[3]) * 10) / 10;
          if (under) {
            if (got.row[1] < got.h1[3] - SUBTAB_TOLERANCE) { fail(`${tag}: the row should stand under the title (SUBTAB_KNOWN), but its top is ${got.row[1]} px, the title's foot ${got.h1[3]}`); }
          } else if (Math.abs(foot - subtabFoot(look, size)) > SUBTAB_TOLERANCE) {
            fail(`${tag}: the row's foot is ${foot} px from the title's foot, ${subtabFoot(look, size)} in this look`);
          }
        }
        subtabCentred(got, tag, lang);
      };
      judge(all, 'all');
      // the plan's critic, M8: what runs past its room in the Overview's cards (measure()) on ALL, as shown and with the widest
      // figures in the cost card (subTabsStress, as costStress writes ALL's), which a tab may show too; anything more on a tab fails
      const cardOver = async () => (await page.evaluate(CHECKS.measure, LISTS)).over.filter((o) => o.at.includes('[data-card='));
      const stressed = async () => {
        const wrote = await costAsk(page, 'subTabsStress("widest")');
        const over = wrote ? (await cardOver()).filter((o) => o.at.includes('[data-card=cost]')) : [];
        await costAsk(page, 'subTabsStress("put-back")');
        return { wrote, over };
      };
      const fresh = (list, base) => list.filter((o) => !base.some((b) => b.at === o.at && b.kind === o.kind));
      const allOver = await cardOver();
      const allStress = await stressed();
      if (!allStress.wrote) { fail(`${at}: no cost card to write the widest figures into`); }
      const headMoved = Math.abs(all.headH - today.headH) > 0.5;
      const cardsMoved = Object.keys(today.cards).filter((c) => !sameBox(today.cards[c], all.cards[c]));
      if (headMoved || cardsMoved.length) {
        const known = subtabKnown('head', lang, look, size);
        if (known.length) { subtabSaw(known, lang, look, size); notes.push(`${at}: ALL's head ${today.headH} -> ${all.headH} px (${known[0].why})`); }
        else { fail(`${at}: on ALL the head is ${all.headH} px, ${today.headH} before #126${cardsMoved.length ? '; cards moved: ' + cardsMoved.join(' ') : ''}`); }
      }
      // a head that keeps its height with the row keeps its title where it stood before #126 (its middle against the head's
      // content box's), unless a SUBTAB_KNOWN title entry names the view (answer 3's centring where the head did not grow)
      if (!headMoved && all.h1 && today.h1 && all.headIn && today.headIn) {
        const titleOff = (got) => ((got.h1[1] + got.h1[3]) - (got.headIn[1] + got.headIn[3])) / 2;
        const shift = Math.round((titleOff(all) - titleOff(today)) * 10) / 10;
        if (Math.abs(shift) > SUBTAB_TOLERANCE) {
          const known = subtabKnown('title', lang, look, size);
          if (known.length) { subtabSaw(known, lang, look, size); notes.push(`${at}: ALL's title ${shift} px from where it stood before #126, the head ${all.headH} px both ways (${known[0].why})`); }
          else { fail(`${at}: on ALL the head keeps its ${all.headH} px with the row, but its title stands ${shift} px from where it stood before #126`); }
        }
      }
      if (lang === 'en' || sizeName(size) === '1200x780') { await page.screenshot({ path: path.join(shots, `${lang}-${look}-${sizeName(size)}-all.png`) }); }
      for (const scope of all.tabs.map((t) => t.scope).filter((s) => s !== 'all')) {
        await choose(scope);
        const got = await page.evaluate(CHECKS.subTabsRead, false);
        judge(got, scope);
        judgeFigures(`${at}/${scope}`, await page.evaluate(CHECKS.figureFaults));                   // #167
        subtabLines(all, got, `${at}/${scope}`, lang, size);              // Chris's answer 6: each note keeps its line
        subtabFigure(all, got, `${at}/${scope}`);                         // ... and the cost card's figure, where its share is beside it
        if (lang === 'en' && scope === 'session' && sizeName(size) === '1200x780') { subtabPaceLive.set(look, await page.evaluate(CHECKS.subTabsPace)); }
        if (!got.tabs.some((t) => t.scope === scope && t.on)) { fail(`${at}/${scope}: the tab is not chosen after a click`); }
        const moved = Object.keys(all.cards).filter((c) => !sameBox(all.cards[c], got.cards[c]));
        view.moved[scope] = moved;
        fresh(await cardOver(), allOver).forEach((o) => fail(`${at}/${scope}: ${o.kind} ${o.at}${o.text ? ' (' + o.text + ')' : ''}`));
        // #126's recheck: the tab's own chart in the cost card (the pace line on 5H and the scoped tab, the week's days on 7D):
        // no text past its chart or its card, or over another (chartText(), as the charts step judges every chart)
        judgeCharts(`${at}/${scope}`, (await page.evaluate(CHECKS.chartText, CHECKS.CHART_TOLERANCE)).filter((c) => c.card === 'cost'));
        const tight = await stressed();
        if (!tight.wrote) { fail(`${at}/${scope}: no cost card to write the widest figures into`); }
        fresh(tight.over, allStress.over).forEach((o) => fail(`${at}/${scope}: with the widest figures (${JSON.stringify(tight.wrote)}) ${o.kind} ${o.at}`));
        view.widest = Object.assign(view.widest || {}, { [scope]: tight.wrote });
        if (moved.length && SUBTAB_WIDE.includes(sizeName(size))) {
          const known = subtabKnown('cards', lang, look, size, scope);
          if (known.length) { subtabSaw(known, lang, look, size); notes.push(`${at}/${scope}: moves ${moved.join(' ')} (${known[0].why})`); }
          else { fail(`${at}/${scope}: moves ${moved.map((c) => `${c} ${JSON.stringify(all.cards[c])} -> ${JSON.stringify(got.cards[c])}`).join('; ')}`); }
        }
        if (lang === 'en' || sizeName(size) === '1200x780') { await page.screenshot({ path: path.join(shots, `${lang}-${look}-${sizeName(size)}-${scope}.png`) }); }
      }
      await choose('all');
      result.subtabs[at] = view;
    }
    if (lang === 'en' && SUBTAB_HOVER[kin(look)]) {
      // Chris's answer 2 (2026-12-24): the pointer on an unchosen tab (5H, ALL chosen) changes its word's colour alone, to a
      // page tab's under the pointer, as it does a page tab's: no line, edge, plate, ring, underline or glow drawn, and no fade,
      // filter, weight or move (subTabsDrawn), so the side lines mark the chosen tab alone
      await resize(page, [1200, 780]);
      const nav = '.nm-menu a:not(.on)';
      const park = async () => { await page.mouse.move(2, 2); await page.waitForTimeout(250); };
      const drawn = async (sel, hot) => { if (hot) { await page.hover(sel); await page.waitForTimeout(250); } else { await park(); } return page.evaluate(CHECKS.subTabsDrawn, sel); };
      const [tabRest, tabHot, navRest, navHot] = [await drawn('#main #ov-tab-session', false), await drawn('#main #ov-tab-session', true),
        await drawn(nav, false), await drawn(nav, true)];
      await park();
      if (!tabRest || !navRest) { fail(`${where}: no unchosen tab or page tab to point at`); }
      else {
        Object.keys(tabRest).filter((k) => k !== 'color' && tabHot[k] !== tabRest[k])
          .forEach((k) => fail(`${where}: the pointer on an unchosen tab changes its ${k} (${tabRest[k]} -> ${tabHot[k]}); only its word may brighten (Chris's answer 2)`));
        if (tabHot.color === tabRest.color) { fail(`${where}: the pointer on an unchosen tab leaves its word ${tabRest.color}, where a page tab's turns ${navHot.color}`); }
        else if (tabHot.color !== navHot.color) { fail(`${where}: the pointer turns an unchosen tab's word ${tabHot.color}, a page tab's ${navHot.color}`); }
      }
    }
    if (lang === 'en') {
      // the keyboard: Right from ALL chooses 5H, which keeps the focus through the repaint, and the focus is drawn
      await resize(page, [1200, 780]);
      await page.focus('#main #ov-tab-all');
      await page.keyboard.press('ArrowRight');
      await settle(page, false);
      const focus = await page.evaluate(() => ({ id: document.activeElement && document.activeElement.id,
        chosen: (document.querySelector('#main .nm-subtabs [aria-selected="true"]') || {}).id }));
      if (focus.id !== 'ov-tab-session' || focus.chosen !== 'ov-tab-session') { fail(`${where}: Right from ALL left the focus on ${focus.id}, ${focus.chosen} chosen`); }
      const clip = await page.evaluate(() => {
        const r = document.getElementById('ov-tab-session').getBoundingClientRect();
        return { x: Math.max(0, r.left - 6), y: Math.max(0, r.top - 6), width: r.width + 12, height: r.height + 12 };
      });
      const focused = await page.screenshot({ clip });
      await page.evaluate(() => document.activeElement && document.activeElement.blur());
      await page.waitForTimeout(150);
      const blurred = await page.screenshot({ clip });
      if (focused.equals(blurred)) { fail(`${where}: the focused tab is drawn as the unfocused one (no ring)`); }
      // forced colours: the chosen tab is not drawn in an unchosen one's colours
      await page.emulateMedia({ forcedColors: 'active' });
      await page.waitForTimeout(250);
      const [chosen, other] = await page.evaluate(CHECKS.subTabsColours);
      if (!chosen || !other || chosen[0] === other[0]) { fail(`${where}: under forced colours the chosen tab's ground is an unchosen one's (${JSON.stringify([chosen, other])})`); }
      // ... and the chosen limit card (5H's) is edged otherwise than an unchosen one (#126's review: a look's fill or rail is
      // forced away there)
      const [edge, plain] = await page.evaluate(CHECKS.subTabsCardEdges);
      if (!edge || !plain || JSON.stringify(edge) === JSON.stringify(plain)) { fail(`${where}: under forced colours the chosen limit card is edged as an unchosen one (${JSON.stringify([edge, plain])})`); }
      await page.screenshot({ path: path.join(shots, `${lang}-${look}-forced.png`) });
      await page.emulateMedia({ forcedColors: 'none' });
      // with the focus on FABLE, a reading without its limit: the focus stays in the row, on the chosen tab ALL (#126's review)
      await page.click('#main [data-scope="scoped"]');
      await settle(page, false);
      await page.focus('#main #ov-tab-scoped');
      const drop = async (route) => {
        let res, body;
        try {
          res = await route.fetch({ headers: Object.assign({}, route.request().headers(), { 'if-none-match': '' }) });
          body = await res.json();
        } catch (e) { return; }
        if (body && body.state && body.state.usage && Array.isArray(body.state.usage.limits)) {
          body.state.usage.limits = body.state.usage.limits.filter((l) => l.kind !== 'weekly_scoped');
        }
        try { await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(body) }); } catch (e) { /* closed */ }
      };
      await page.route('**/api/state*', drop);
      await page.waitForFunction(() => !document.querySelector('#main #ov-tab-scoped'), null, { timeout: 20000 });
      await settle(page, false);
      const gone = await page.evaluate(() => ({ id: document.activeElement ? document.activeElement.id || document.activeElement.tagName : null,
        chosen: (document.querySelector('#main .nm-subtabs [aria-selected="true"]') || {}).id }));
      if (gone.id !== 'ov-tab-all' || gone.chosen !== 'ov-tab-all') { fail(`${where}: with FABLE's limit gone the focus is on ${gone.id}, ${gone.chosen} chosen`); }
      await page.unroute('**/api/state*', drop);
      await page.waitForFunction(() => !!document.querySelector('#main #ov-tab-scoped'), null, { timeout: 20000 });
      await settle(page, false);
      // ... and when it is back, the choice kept for it chooses FABLE again, and the focus goes with it (#126's recheck: it
      // stayed on ALL, an unchosen tab, and the next arrow went on from there)
      const back = await page.evaluate(() => ({ id: document.activeElement ? document.activeElement.id || document.activeElement.tagName : null,
        chosen: (document.querySelector('#main .nm-subtabs [aria-selected="true"]') || {}).id }));
      if (back.id !== 'ov-tab-scoped' || back.chosen !== 'ov-tab-scoped') { fail(`${where}: with FABLE's limit back the focus is on ${back.id}, ${back.chosen} chosen`); }
      await page.click('#main [data-scope="all"]');
      await settle(page, false);
    }
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

// The live pace line on 5H at the records' moment (English, 1200 x 780), each look's: the old reading's must be drawn otherwise.
const subtabPaceLive = new Map();

/* The first paint (#126's review, the plan's critic M1): 5H saved, the first state held back until the page has drawn without
 * it, at each size (#126's recheck: the first paint read 1200 x 780 alone, where the views the review measured the jump in
 * were French at 1060 x 640 and Dominion at 720 x 480). The head's height when the state lands must be as before it, unless
 * a SUBTAB_KNOWN head entry names the view (before the first reading the head has no row), and the saved 5H is then chosen.
 * The cards are not judged here: the limit cards' placeholders are another height than their reading in some languages before
 * #126 too (without the row, French Night City's move 16 px when its first state lands), which is not the row's; their moves
 * are noted. */
async function subtabsFirstPaint(browser, server, lang, look) {
  for (const size of SIZES) { await subtabsFirstPaintAt(browser, server, lang, look, size); }
}

async function subtabsFirstPaintAt(browser, server, lang, look, size) {
  const where = `subtabs/${lang}/${look}/${sizeName(size)}/first-paint`;
  let release = null;
  let holding = true;
  const held = new Promise((resolve) => { release = resolve; });
  const routes = async (page) => {
    await page.route('**/api/state*', async (route) => {
      if (holding) { await held; }
      try { await route.continue(); } catch (e) { /* closed */ }
    });
  };
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size, settings: { dashboard_prefs: { overviewScope: 'session' } }, routes, wait: false });
  try {
    await page.waitForFunction(() => document.querySelectorAll('#main .nm-grid > [data-card]').length > 0, null, { timeout: 30000 });
    await page.waitForTimeout(1200);
    const before = await page.evaluate(CHECKS.subTabsRead, false);
    holding = false;
    release();
    await page.waitForSelector('#main .nm-subtabs', { timeout: 30000 });
    await settle(page, false);
    const after = await page.evaluate(CHECKS.subTabsRead, false);
    if (!after.tabs.some((t) => t.scope === 'session' && t.on)) { fail(`${where}: the saved 5H is not chosen once the state lands`); }
    const moved = Object.keys(after.cards).filter((c) => !sameBox(before.cards[c], after.cards[c]));
    if (Math.abs(after.headH - before.headH) > 0.5) {
      const known = subtabKnown('head', lang, look, size);
      if (known.length) { notes.push(`${where}: head ${before.headH} -> ${after.headH} px (${known[0].why})`); }
      else { fail(`${where}: the head is ${before.headH} px before the first state and ${after.headH} after it`); }
    }
    if (moved.length) { notes.push(`${where}: when the first state lands, the cards move as their placeholders give way: ${moved.join(' ')}`); }
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

// #126's review: the states the fable scenario at the records' moment never draws, each on every tab (since the review of
// Chris's answer 6: the old reading and early in a cycle on every tab too, as each tab's words and figures change with them).
const SUBTAB_EARLY = '2026-12-03T16:12:00Z';
const SUBTAB_STATES = [
  { name: 'normal', scenario: 'normal', moment: MOMENT, scopes: ['session', 'weekly', 'scoped'],
    why: 'no Fable request this week (FABLE says so across the model mix\'s room), and the made-up session and week' },
  { name: 'stale', scenario: 'stale', moment: MOMENT, scopes: ['session', 'weekly', 'scoped'], why: 'an old reading: the pace line greys with the limits' },
  { name: 'early', scenario: 'fable', moment: SUBTAB_EARLY, scopes: ['session', 'weekly', 'scoped'],
    why: 'early in a cycle: the week began before it, and a note under its share says from when it counts' },
  // #126's recheck: ALL with one model row (the cycle's cost report answered with its first model alone), the room each tab's
  // line stands across. At every size: a line longer than that room grows its card (at 720 x 480 the cards may move), never
  // runs out of it
  { name: 'held', scenario: 'normal', moment: MOMENT, scopes: ['session', 'weekly', 'scoped'], modelRows: 1, everySize: true,
    why: "ALL with one model row: each tab's model mix says why it has none across that one row's room" },
  // Chris's answer 6 (2026-12-24): an old reading whose windows have ended, as an expired sign-in's last reading outlives them
  // (the probe answers the page's state with the session's and the week's resets a day earlier): the cost card's note names
  // this PC's own block or 7 days (overview.window.session_own, .weekly_own; subtabOwnWords checks that it does), whose French
  // and Spanish took a line more than ALL's dates in Gates at 1060 x 640 and Dominion at 1200 x 780, and moved every card under
  // it, and whose Turkish took a second line in Dominion. English's took the note under the title at 1060 x 640 in Night City,
  // Edgerun and Republic (the cards under it moving) and two lines in Dominion, until Chris's answer 8a (2026-12-24) gave it
  // shorter words ("block, this PC", "7 days, this PC"), so the state runs in English too (langs). Not in the pseudo-locale,
  // whose longer words are not held to ALL's lines (subtabLines)
  { name: 'own', scenario: 'fable', moment: MOMENT, scopes: ['session', 'weekly', 'scoped'], ownWindows: true, langs: ['en', 'fr', 'es', 'tr'],
    why: "an old reading past its windows: the cost card's note names this PC's own block or 7 days" },
  // The review of Chris's answer 6: a scoped model with a longer name than Fable's (the probe names the page's scoped limit
  // Sonnet, as the usage API's seven_day_<model> windows name a model: Opus, Sonnet), mid-cycle and early in one, on the
  // scoped tab, where the name stands in the cost card's title and the cache card's note (its words count only that model's
  // requests; subtabNameWords checks that the note names it). Turkish's "sadece {name}" went under its title with it at
  // 1200 x 780 in Night City, Empire and Republic, and English's "{name} only" in Republic at 1060 x 640, until Chris's
  // answer 8c (2026-12-24) made English's the name alone ("{name}"), so these states run in English too (langs). Not in the
  // pseudo-locale, whose longer words are not held to ALL's lines (subtabLines)
  { name: 'sonnet', scenario: 'fable', moment: MOMENT, scopes: ['scoped'], scopedName: 'Sonnet', langs: ['en', 'fr', 'es', 'tr'],
    why: 'a scoped model named Sonnet: a six-letter name in the scoped tab\'s words' },
  { name: 'sonnet-early', scenario: 'fable', moment: SUBTAB_EARLY, scopes: ['scoped'], scopedName: 'Sonnet', langs: ['en', 'fr', 'es', 'tr'],
    why: 'a scoped model named Sonnet, early in a cycle' },
  // Chris's answer 8b (2026-12-24): the cycle's cost report failed with a billing day set (the probe answers the report 500
  // and sets billing_day), so no month of the monitor's stands in and ALL's cost, cache and model mix cards are their short
  // failed cards. Every tab draws ALL's three (subtabFailedCards checks that each is failed, on ALL and on every tab), so no
  // card moves between tabs; before, a tab drew its whole cards from the state's windows, and the cards moved in every
  // language (97 px in Gates at 1200 x 780). In every language
  { name: 'failed', scenario: 'fable', moment: MOMENT, scopes: ['session', 'weekly', 'scoped'], costFailed: true,
    why: "the cost report failed with a billing day set: ALL's cost, cache and model mix cards are their short failed cards" },
];

/* The routes of a state that answers the page itself: the cycle's cost report with only its first modelRows models, or
 * failed (costFailed: answered 500); the page's state with, for ownWindows, the session's and the week's resets a day
 * earlier, so their windows have ended, and for scopedName, the scoped limit's model (Fable) named so, its label too. */
const subtabStateRoutes = (state) => (!state.modelRows && !state.costFailed && !state.ownWindows && !state.scopedName ? null : async (page) => {
  if (state.costFailed) {
    await page.route('**/api/analytics/cost*', async (route) => {
      try { await route.fulfill({ status: 500, contentType: 'application/json', body: '{"error": "made up"}' }); } catch (e) { /* closed */ }
    });
  }
  if (state.modelRows) {
    await page.route('**/api/analytics/cost*', async (route) => {
      let body;
      try { body = await (await route.fetch()).json(); } catch (e) { try { await route.continue(); } catch (e2) { /* closed */ } return; }
      if (body && body.breakdowns && Array.isArray(body.breakdowns.by_model)) { body.breakdowns.by_model = body.breakdowns.by_model.slice(0, state.modelRows); }
      try { await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(body) }); } catch (e) { /* closed */ }
    });
  }
  if (state.ownWindows || state.scopedName) {
    await page.route('**/api/state*', async (route) => {
      let body;
      try {
        body = await (await route.fetch({ headers: Object.assign({}, route.request().headers(), { 'if-none-match': '' }) })).json();
      } catch (e) { try { await route.continue(); } catch (e2) { /* closed */ } return; }
      if (state.ownWindows && body && body.state && body.state.usage && Array.isArray(body.state.usage.limits)) {
        body.state.usage.limits.filter((l) => l.resets_at && (l.kind === 'session' || l.kind === 'weekly_all'))
          .forEach((l) => { l.resets_at = new Date(Date.parse(l.resets_at) - 86400000).toISOString(); });
      }
      // every value that names the model (the limit's scope_model, and wherever else the state repeats it), and its label
      const text = !state.scopedName ? JSON.stringify(body) : JSON.stringify(body).replace(/"Fable"/g, JSON.stringify(state.scopedName))
        .replace(/FABLE WEEKLY/g, state.scopedName.toUpperCase() + ' WEEKLY');
      try { await route.fulfill({ status: 200, contentType: 'application/json', body: text }); } catch (e) { /* closed */ }
    });
  }
});

/* A state with scopedName draws what it is for: the scoped tab is that model's (its cache card's note names it, in the
 * language's words: overview.efficiency.scoped, read as the page wrote it). */
function subtabNameWords(got, tag, name) {
  const note = got.titles && got.titles.efficiency && got.titles.efficiency.note ? got.titles.efficiency.note.words : '';
  if (!note.includes(name)) { fail(`${tag}: the cache card's note "${note}" does not name ${name}, which the state is for`); }
}

/* The own state draws what it is for: on 5H the cost card's note names this PC's own block, on 7D and the scoped tab its own
 * 7 days (the catalog's words, overview.window.session_own and .weekly_own; the pseudo-locale's are made from English's when
 * the page loads, and not read here). */
const subtabOwnCatalogs = new Map();
function subtabOwnWords(got, tag, lang, scope) {
  if (lang === 'pseudo') { return; }
  if (!subtabOwnCatalogs.has(lang)) {
    subtabOwnCatalogs.set(lang, JSON.parse(fs.readFileSync(path.join(REPO, 'usage_monitor', 'webui', 'i18n', lang + '.json'), 'utf8')));
  }
  const words = subtabOwnCatalogs.get(lang)[scope === 'session' ? 'overview.window.session_own' : 'overview.window.weekly_own'] || '';
  const note = got.titles && got.titles.cost && got.titles.cost.note ? got.titles.cost.note.words : '';
  if (!words || !note.toLocaleLowerCase(lang).includes(words.toLocaleLowerCase(lang))) {
    fail(`${tag}: the cost card's note "${note}" does not name this PC's own window ("${words}"), which the state is for`);
  }
}

/* The failed state draws what it is for, and Chris's answer 8b: on ALL and on every tab the cost, cache and model mix cards
 * are failed (data-state="error": their short failed cards, a tab's ALL's). */
const SUBTAB_REPORT_CARDS = ['cost', 'efficiency', 'models'];
async function subtabFailedCards(page, tag) {
  const states = await page.evaluate((keys) => keys.map((key) => {
    const card = document.querySelector(`#main .nm-grid > [data-card="${key}"]`);
    return card ? card.getAttribute('data-state') : 'gone';
  }), SUBTAB_REPORT_CARDS);
  const wrong = SUBTAB_REPORT_CARDS.map((key, i) => [key, states[i]]).filter(([, state]) => state !== 'error');
  if (wrong.length) {
    fail(`${tag}: ${wrong.map(([key, state]) => `${key} is ${state}`).join(', ')}, where the cost report failed (Chris's answer 8b: a tab shows ALL's failed cards)`);
  }
}

/* One look in one state and language: at each of SUBTAB_WIDE (a state with everySize: at every size), every card's box on the
 * state's tabs as on ALL at SUBTAB_WIDE (moves named in SUBTAB_KNOWN pass), the cards' titles and notes on ALL's lines there
 * (subtabLines), nothing new past its room in the cards; in the old reading (English) 5H's pace line drawn otherwise than in
 * the live one; with modelRows, ALL's model mix that many rows and each tab's held (.nm-mix.is-held), with ownWindows the
 * cost card's note naming this PC's own window (subtabOwnWords), and with costFailed the cost, cache and model mix cards
 * failed on ALL and on every tab (subtabFailedCards), so the state draws what it is for. */
async function subtabsStateLook(browser, server, state, lang, look) {
  const where = `subtabs/${state.name}/${lang}/${look}`;
  const shots = path.join(OUT, 'subtabs');
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size: SIZES[0], clock: state.moment,
    settings: Object.assign({ dashboard_prefs: { overviewScope: 'all' } }, state.costFailed ? { billing_day: 1 } : {}), routes: subtabStateRoutes(state) });
  try {
    for (const size of state.everySize ? SIZES : SIZES.filter((z) => SUBTAB_WIDE.includes(sizeName(z)))) {
      await resize(page, size);
      const at = `${where}/${sizeName(size)}`;
      const choose = async (scope) => { await page.click(`#main .nm-subtabs [data-scope="${scope}"]`); await settle(page, false); };
      if (!(await page.$('#main .nm-subtabs'))) { fail(`${at}: no sub-tabs`); continue; }
      await choose('all');
      const all = await page.evaluate(CHECKS.subTabsRead, false);
      const cardOver = async () => (await page.evaluate(CHECKS.measure, LISTS)).over.filter((o) => o.at.includes('[data-card='));
      const allOver = await cardOver();
      const mix = () => page.evaluate(() => ({ rows: document.querySelectorAll('#main #models .nm-mrow:not(.nm-room)').length,
        held: !!document.querySelector('#main #models .nm-mix.is-held') }));
      if (state.modelRows && (await mix()).rows !== state.modelRows) { fail(`${at}: ALL's model mix has ${(await mix()).rows} rows, not ${state.modelRows}`); }
      if (state.costFailed) { await subtabFailedCards(page, `${at}/all`); }
      for (const scope of state.scopes.filter((s) => all.tabs.some((t) => t.scope === s))) {
        await choose(scope);
        const got = await page.evaluate(CHECKS.subTabsRead, false);
        if (Math.abs(got.headH - all.headH) > 0.5) { fail(`${at}/${scope}: the head is ${got.headH} px, ${all.headH} on ALL`); }
        subtabLines(all, got, `${at}/${scope}`, lang, size);              // Chris's answer 6: each note keeps its line
        subtabFigure(all, got, `${at}/${scope}`);                         // ... and the cost card's figure, where its share is beside it
        if (state.ownWindows) { subtabOwnWords(got, `${at}/${scope}`, lang, scope); }
        if (state.scopedName && scope === 'scoped') { subtabNameWords(got, `${at}/${scope}`, state.scopedName); }
        if (state.costFailed) { await subtabFailedCards(page, `${at}/${scope}`); }
        (await cardOver()).filter((o) => !allOver.some((b) => b.at === o.at && b.kind === o.kind))
          .forEach((o) => fail(`${at}/${scope}: ${o.kind} ${o.at}${o.text ? ' (' + o.text + ')' : ''}`));
        if (state.modelRows && !(await mix()).held) { fail(`${at}/${scope}: the model mix is not held (nothing to show was the state's point)`); }
        const moved = Object.keys(all.cards).filter((c) => !sameBox(all.cards[c], got.cards[c]));
        if (moved.length && SUBTAB_WIDE.includes(sizeName(size))) {
          const known = subtabKnown('cards', lang, look, size, scope, state.name);
          if (known.length) { subtabSaw(known, lang, look, size); notes.push(`${at}/${scope}: moves ${moved.join(' ')} (${known[0].why})`); }
          else { fail(`${at}/${scope}: moves ${moved.map((c) => `${c} ${JSON.stringify(all.cards[c])} -> ${JSON.stringify(got.cards[c])}`).join('; ')}`); }
        }
        if (state.name === 'stale' && scope === 'session' && lang === 'en' && sizeName(size) === '1200x780') {
          const live = subtabPaceLive.get(look);
          const old = await page.evaluate(CHECKS.subTabsPace);
          if (!live || !old) { fail(`${at}/${scope}: no pace line to compare (live ${JSON.stringify(live)}, old ${JSON.stringify(old)})`); }
          else if (JSON.stringify(live) === JSON.stringify(old)) { fail(`${at}/${scope}: the old reading's pace line is drawn as the live one's (${JSON.stringify(old)})`); }
        }
        if (sizeName(size) === '1200x780' || lang === 'en') { await page.screenshot({ path: path.join(shots, `${state.name}-${lang}-${look}-${sizeName(size)}-${scope}.png`) }); }
      }
      await choose('all');
    }
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

/* After the step: each SUBTAB_KNOWN entry seen in every view it names that the run showed. */
function judgeSubtabKnown(langs, looks) {
  const sizes = SIZES.map(sizeName);
  for (const k of SUBTAB_KNOWN) {
    const seen = subtabSeen.get(k) || new Set();
    for (const lang of k.langs.filter((l) => langs.includes(l))) {
      for (const look of k.looks.filter((l) => looks.map(kin).includes(l))) {
        for (const size of k.sizes.filter((z) => sizes.includes(z))) {
          if (!seen.has(`${lang}|${look}|${size}`)) { fail(`SUBTAB_KNOWN's ${k.kind} (${k.why}) moved nothing in ${lang}/${look}/${size}`); }
        }
      }
    }
  }
}

// ── step charts: chart text in its chart, and English's charts as 12245c9 drew them ──────────────────────────────────

// English's charts as the code before #99 drew them in this browser (#99's decision 2), every look, page and size of the
// normal scenario: made by this step with --record-charts on a copy of the code at 12245c9 (git archive), never re-recorded.
const CHART_RECORD_FILE = path.join(REPO, 'tests', 'fixtures', 'chart_labels_english.json');
const CHART_RECORD = !RECORD_CHARTS && fs.existsSync(CHART_RECORD_FILE) ? JSON.parse(fs.readFileSync(CHART_RECORD_FILE, 'utf8')) : null;
const chartsMade = {};

/* A line chart's x labels (its texts on the bottom row, y = height - 8): what decision 2 holds English to. */
const xLabels = (chart) => (/\bmon-linechart\b/.test(chart.chart) ? chart.texts.filter((t) => Number(t[2]) === chart.h - 8).map((t) => t[0]) : null);

/* English's charts in one view against the record: each chart's card, class and name, its line chart's x labels, and every
 * text with its place. */
function judgeChartRecord(where, key, got) {
  const want = CHART_RECORD.views[key];
  if (!want && newer(key.split('|')[0])) {
    notes.push(`${where}: no English chart record for ${STARBASE_LOOKS.includes(key.split('|')[0]) ? 'Starbase' : 'Overseer (#145)'} (not judged)`);
    return;
  }
  if (!want) { fail(`${where}: the chart record has no view ${key}`); return; }
  const name = (c) => `${c.card || '?'} ${c.chart}`;
  if (JSON.stringify(got.map(name)) !== JSON.stringify(want.map(name))) {
    fail(`${where}: charts ${JSON.stringify(got.map(name))}, the record ${JSON.stringify(want.map(name))}`);
    return;
  }
  got.forEach((c, i) => {
    const w = want[i];
    const gx = xLabels(c), wx = xLabels(w);
    if (JSON.stringify(gx) !== JSON.stringify(wx)) { fail(`${where}: ${name(c)} draws the x labels ${JSON.stringify(gx)}, 12245c9 ${JSON.stringify(wx)}`); }
    if (c.label !== w.label || c.h !== w.h || JSON.stringify(c.texts) !== JSON.stringify(w.texts)) {
      const k = c.texts.findIndex((t, j) => JSON.stringify(t) !== JSON.stringify(w.texts[j]));
      fail(`${where}: ${name(c)} is not as 12245c9 drew it: ${JSON.stringify([c.label, c.h, c.texts[k]])}, the record ${JSON.stringify([w.label, w.h, w.texts[k]])}`);
    }
  });
}

/* The language of charts.js's own words and of the tool mix's other row as drawn (#99's review), in the page: how many
 * elements of #main's charts carry a lang attribute, and the calendar legend's two words and the tool mix's other row
 * (the row of the second colour), each with the language its words come from (the page's, where its catalog has the key;
 * English's otherwise) and the language it is in (its closest lang). */
const CHART_LANGS = () => {
  const I = window.MonitorI18n || {};
  const from = (key) => (I.language !== 'en' && Object.prototype.hasOwnProperty.call(I.strings || {}, key) ? I.language : 'en');
  const inLang = (el) => { const marked = el.closest('[lang]'); return marked ? marked.getAttribute('lang') : null; };
  const out = { marked: document.querySelectorAll('#main svg [lang], #main svg[lang]').length, legend: [], other: [] };
  const cal = document.querySelector('#main svg.mon-calendar');
  const texts = cal ? [...cal.querySelectorAll('text.mon-t')] : [];
  if (texts.length >= 2) {                     // the legend's words are the calendar's last two texts: less, then more
    [[texts[texts.length - 2], 'chart.calendar.less'], [texts[texts.length - 1], 'chart.calendar.more']].forEach(([el, key]) => {
      const words = (I.strings || {})[key] !== undefined ? I.strings[key] : (I.fallback || {})[key];
      out.legend.push({ key, text: el.textContent, want: from(key), got: inLang(el), words });
    });
  }
  document.querySelectorAll('#main [data-card="tool-mix"] svg.mon-hbars g.mon-row').forEach((row) => {
    const label = row.querySelector('text.mon-t');
    if (row.querySelector('rect.mon-mark-2') && label) {
      out.other.push({ key: 'efficiency.tool_mix.other', text: label.textContent, want: from('efficiency.tool_mix.other'), got: inLang(label) });
    }
  });
  return out;
};
// More built-in tools than the ten the tool mix names, so it draws its other row (the dev server's report has nine).
const MORE_TOOLS = ['NotebookEdit', 'MultiEdit', 'BashOutput', 'KillShell', 'ExitPlanMode', 'SlashCommand', 'Skill', 'LS'];

/* charts.js's own words and the tool mix's other row in their language (#99's review): in English no chart element carries a
 * lang attribute (as 12245c9 drew them); in another language each of these words is in the language it comes from
 * (lang="en" where English stands in). The calendar legend in Gates: each word as its catalog writes it, in that language's
 * own case (#101: Gates writes what the page stores; the other looks set the legend in capitals). */
function judgeChartLangs(where, lang, look, hash, got) {
  if (lang === 'en' && got.marked) { fail(`${where}: ${got.marked} chart elements carry a lang attribute in English`); }
  if (hash === 'history' && got.legend.length !== 2) { fail(`${where}: the calendar legend not found`); }
  if (hash === 'efficiency-other' && got.other.length !== 1) { fail(`${where}: ${got.other.length} tool mix other rows`); }
  got.legend.concat(got.other).forEach((t) => {
    if (t.got !== t.want) { fail(`${where}: "${t.text}" (${t.key}) is in ${t.got}, its words are ${t.want}`); }
  });
  if (look.startsWith('gates')) {
    got.legend.forEach((t) => {
      if (t.text !== t.words) { fail(`${where}: Gates' calendar legend shows "${t.text}" (${t.key}), its catalog's words are "${t.words}"`); }
    });
  }
  result.chartLangs[where] = got;
}

/* Every page with a chart, at each size: chartText() finds nothing (every language), and in English each chart is as
 * 12245c9 drew it (its x labels first), or with --record-charts it is written down. Each page's charts' own words in their
 * language (judgeChartLangs), and Efficiency once more with more tools than the tool mix names. */
async function chartsLook(browser, server, lang, look) {
  for (const hash of ALL_PAGES) {
    const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0] });
    try {
      judgeChartLangs(`charts/${lang}/${look}/${hash}`, lang, look, hash, await page.evaluate(CHART_LANGS));
      for (const size of SIZES) {
        await resize(page, size);
        const where = `charts/${lang}/${look}/${hash}/${sizeName(size)}`;
        const key = `${look}|${hash}|${sizeName(size)}`;
        judgeCharts(where, await page.evaluate(CHECKS.chartText, CHECKS.CHART_TOLERANCE));
        const got = await page.evaluate(CHECKS.chartLabels);
        if (lang === 'en' && RECORD_CHARTS) {
          chartsMade[key] = got;
        } else if (lang === 'en') {
          judgeChartRecord(where, key, got);
        }
        result.charts[where] = { charts: got.length, x: got.map(xLabels).filter(Boolean) };
      }
    } catch (e) {
      fail(`charts/${lang}/${look}/${hash}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`charts/${lang}/${look}/${hash}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
  if (!STATS_PAGES.includes('efficiency')) { return; }
  const routes = async (page) => {
    await page.route('**/api/analytics/efficiency*', async (r) => {
      const answer = await r.fetch();
      const body = await answer.json();
      MORE_TOOLS.forEach((name, i) => body.tools.builtin.push({ name, count: 9 - i }));
      await r.fulfill({ response: answer, body: JSON.stringify(body), headers: Object.assign({}, answer.headers(), { etag: '' }) });
    });
  };
  const where = `charts/${lang}/${look}/efficiency-other`;
  const { context, page, errors } = await openPage(browser, server, look, 'efficiency', { size: SIZES[0], routes });
  try {
    judgeChartLangs(where, lang, look, 'efficiency-other', await page.evaluate(CHART_LANGS));
    judgeCharts(where, await page.evaluate(CHECKS.chartText, CHECKS.CHART_TOLERANCE));
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

/* --record-charts: English's charts as drawn, every look, page and size. */
function writeChartRecord() {
  const file = path.resolve(RECORD_CHARTS);
  if (fs.existsSync(file)) { fail(`--record-charts: ${file} exists; it is never made again`); return; }
  const about = 'English\'s charts as the dashboard drew them before #99 (the code at 12245c9, a copy made with git archive), in ' +
    'headless Chromium at a device pixel ratio of 1, by tests/browser/page_probe.js\'s charts step with --record-charts: the ' +
    'dev server\'s normal scenario, its clock and the page\'s held at ' + MOMENT + ', the page in UTC, every look, every page with ' +
    'a chart, at the 1200 x 780, 1060 x 640 and 720 x 480 windows (views: look|page|size). Each chart: its card, its class, its ' +
    'name (aria-label), its height and its texts, each [text, x, y, class] as charts.js wrote it. #99 holds English to it ' +
    '(decision 2): a line chart\'s x labels are the texts on its bottom row (y = height - 8), and every other text keeps its ' +
    'place, so the measured gutters and the x-label drop change nothing in English. Never re-recorded.';
  // one chart a line
  const views = Object.keys(chartsMade).sort().map((key) => ' ' + JSON.stringify(key) + ': [\n' +
    chartsMade[key].map((c) => '  ' + JSON.stringify(c)).join(',\n') + '\n ]');
  fs.writeFileSync(file, '{"_about": ' + JSON.stringify(about) + ',\n"views": {\n' + views.join(',\n') + '\n}}\n');
  console.log('chart record written: ' + file + ' (' + Object.keys(chartsMade).length + ' views)');
}

// ── step shift: no Cost card changes height when its report lands ───────────────────────────────────────────────────

// tests/test_server.py's test_no_cost_card_changes_height_when_its_report_lands_in_the_real_web_view, in English and the
// pseudo-locale (#99): its two windows, every report held back 5 s.
const SHIFT_SIZES = [[1200, 780], [1000, 700]];
const CARDS = () => {
  const cards = {};
  document.querySelectorAll('#main [data-card]').forEach((card) => {
    cards[card.getAttribute('data-card')] = { state: card.getAttribute('data-state'), h: card.offsetHeight };
  });
  return { vw: innerWidth, vh: innerHeight, cards };
};
const SETTLED_CARDS = () => {
  const cards = [...document.querySelectorAll('#main [data-card]')];
  return cards.length > 0 && cards.every((c) => c.getAttribute('data-state') === 'ready') &&
    !document.querySelector('#main [data-pending]') && !document.getElementById('main').classList.contains('fx-run');
};

async function shiftLook(browser, server, lang, look) {
  for (const size of SHIFT_SIZES) {
    const where = `shift/${lang}/${look}/${sizeName(size)}`;
    const routes = async (page) => {
      await page.route('**/api/analytics/**', async (r) => {
        await new Promise((resolve) => setTimeout(resolve, 5000));
        try { await r.continue(); } catch (e) { /* the page closed while the answer was held */ }
      });
    };
    const { context, page, errors } = await openPage(browser, server, look, 'cost', { size, routes, wait: false });
    try {
      await page.waitForFunction(() => document.querySelectorAll('#main [data-card]').length > 0, null, { timeout: 30000 });
      const before = await page.evaluate(CARDS);
      const settled = await page.waitForFunction(SETTLED_CARDS, null, { timeout: 60000 }).then(() => true, () => false);
      await page.waitForTimeout(1500);
      const after = await page.evaluate(CARDS);
      result.shift[where] = { before, after, settled };
      if (!settled) { fail(`${where}: the page did not settle`); }
      const was = before.cards, now = after.cards;
      if (JSON.stringify(Object.keys(was).sort()) !== JSON.stringify(Object.keys(now).sort())) { fail(`${where}: cards came or went`); }
      ['by-model', 'threads', 'fast'].forEach((key) => {
        if (!was[key] || was[key].state !== 'pending') { fail(`${where}: ${key} was not measured while its report was held`); }
      });
      const moved = Object.keys(was).filter((key) => now[key] && Math.abs(was[key].h - now[key].h) > 1)
        .map((key) => `${key} ${was[key].h} -> ${now[key].h}`);
      if (moved.length) { fail(`${where}: cards changed height when their report landed: ${moved.join(', ')}`); }
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
}

// ── step odometer: History's odometer row (#122) ─────────────────────────────────────────────────────────────────────

// The windows History's odometer row is read at: every 10 px from 720 to 1200, and 1001 and 1016 (the narrow layout's last),
// 1017 (two columns' first), 1101 and 1125 (where the digits come to fit today), 640 px tall; then the default and the
// narrow window. The placeholder (History's report held back) is read from 1000 px up and in those two windows.
const ODO_SIZES = (() => {
  const widths = [1001, 1016, 1017, 1101, 1125];
  for (let w = 720; w <= 1200; w += 10) { widths.push(w); }
  return [...new Set(widths)].sort((a, b) => a - b).map((w) => [w, 640]).concat([[1200, 780], [720, 480]]);
})();
const odometerBefore = (size) => size[0] >= 1000 || size[1] !== 640;
const RECORD_ODOMETER = opt('record-odometer', '');
const ODOMETER_LANGS = ['en', 'pseudo', 'fr'];                 // the record's languages
// #104's a0: the languages a reading is held to the records in (odometer and sidebar). French's view in each record was
// made with English's words standing in, so once fr.json has words French is judged by the rules alone, as any other
// language; the records stay as they are.
const RECORD_HOLDS = ['en', 'pseudo'];
// a view a record must hold: its language is one RECORD_HOLDS names and its look is in the record. The looks made after it
// (Starbase's and Overseer) have none, and are judged by the step's other rules alone
const recorded = (views, look, lang) => !!views && RECORD_HOLDS.includes(lang) && Object.keys(views).some((k) => k.split('|').includes(look));
const odometerMade = {};

/* A window's size, with no wait for the page to settle (a page with its report held back never does). */
async function odometerResize(page, size) {
  await page.setViewportSize({ width: size[0] - FRAME[0], height: size[1] - FRAME[1] });
  await page.waitForTimeout(250);
}

// #122's judge: the record the odometer step holds the page to (none while it is being made), how far a reading may differ
// from it (px), the windows where each comparison (each of its dots pressed) is read, the one where it is read with longer
// totals too (12 and 13 digits: odometer(1) and odometer(ODO_STRESS)), and the windows read once with motion after the roll.
const ODO_RECORD_FILE = path.join(REPO, 'tests', 'fixtures', 'odometer_layout.json');
const ODO_RECORD = !RECORD_ODOMETER && fs.existsSync(ODO_RECORD_FILE) ? JSON.parse(fs.readFileSync(ODO_RECORD_FILE, 'utf8')).views : null;
const ODO_TOLERANCE = 0.05;
const ODO_STRESS = CHECKS.ODO_STRESS;
const ODO_LONG = CHECKS.ODO_LONG;
const ODO_COMPARE_SIZES = [[720, 640], [1017, 640], [1060, 640]];
const ODO_LONG_SIZE = '1017x640';
const ODO_MOTION_SIZES = [[1200, 780], [1060, 640], [720, 480]];
const odometerReserved = {};             // look|lang: the windows where the odometer's room for 12 digits moves today's row
// #122: where the longest figure a total of 11, 12 or 13 digits gives (odometer([extra, true])) may take two lines beside the
// odometer: in a window up to these widths (px), by look and the total's digits, measured in headless Chromium in English,
// the pseudo-locale and French (the last window it took two lines in, and one px). There the odometer's room for 12 digits
// leaves the comparison less than its figure ("1,704" from 58.7 billion tokens, "17,036" from 587 billion), and a total of 13
// digits beside it (from a page of ODO_LONG[1] px) leaves less than "170,358"; gates' figure always fits. A known edge, named
// for the owner (docs/UI_ARCHITECTURE.md, the odometer step); never more than two lines, never stacked.
const ODO_FIGURE_EDGE = { nostromo: { 11: 1024, 12: 1050, 13: 1139 }, night_city: { 11: 1030, 12: 1063, 13: 1165 },
  'starbase-republic': { 12: 1017 } };
ODO_FIGURE_EDGE.edgerun = ODO_FIGURE_EDGE.night_city;
const odometerFigureEdge = (key, c, size) => !c.stacked && size[0] <= ((ODO_FIGURE_EDGE[key.split('|')[0]] || {})[c.n] || 0);
// #158 (the owner's choice, 2026-12-29): in a small window the data's age stands at the tabs' end, and where the test language's
// tabs leave it no room there it takes a line of its own over the page. The record was made before that line: in these windows
// the whole card stands px lower than it says, by that much exactly and with nothing else changed, and in no other.
const ODO_CARD_LOWER = { looks: ['night_city', 'edgerun'], lang: 'pseudo', to: 750, px: 29.19 };
const odometerLower = (key, size) => (ODO_CARD_LOWER.looks.includes(key.split('|')[0]) && key.split('|')[1] === ODO_CARD_LOWER.lang &&
  size[0] <= ODO_CARD_LOWER.to ? ODO_CARD_LOWER.px : 0);
const odometerFigureBroken = {};         // look|lang: the windows where the longest figure takes two lines (the step's report)

/* Whether two odometer() readings differ (each field; numbers, the columns' among them, to ODO_TOLERANCE px): the names of
 * the fields that do. */
function odometerDiffers(got, want) {
  const nums = (v) => (typeof v === 'string' ? (v.match(/-?[\d.]+/g) || []).map(Number) : [].concat(v));
  return Object.keys(want).filter((field) => {
    const a = nums(got[field]);
    const b = nums(want[field]);
    return a.length !== b.length || a.some((x, i) => (typeof x === 'number' && typeof b[i] === 'number' ? Math.abs(x - b[i]) > ODO_TOLERANCE : x !== b[i]));
  });
}

// #164: where the facts may take a line more before the report lands than after, by look, language and window: the test
// language's thousands sign is a narrow space, so Federation's placeholder figures are 5 px wider than its real ones there.
const ODO_LANDING_KNOWN = [{ look: 'starbase-federation', lang: 'pseudo', size: '720x480', fields: 'cmp, facts, rowH, card' }];

/* An odometer() reading with its card px lower on the page: the tops of its boxes moved, nothing else. */
function odometerAtTop(r, px) {
  const down = (box, i) => box && box.map((v, k) => (k === i ? v + px : v));
  return px ? Object.assign({}, r, { box: down(r.box, 1), cmp: down(r.cmp, 1), facts: down(r.facts, 0), card: down(r.card, 0) }) : r;
}

/* What changes in History's odometer row when its report lands, from reading b (the placeholder) to a (the total): the
 * names of the fields that differ (odometerDiffers) of those that must not (#122, F1, the owner's answer of 2026-12-09:
 * nothing moves): the columns, the odometer's box and the comparison's, the comparison's lines, the facts' top, height and
 * lines, the row's height and the card's top and height. */
function odometerLanding(b, a) {
  const at = (r) => ({ cols: r.cols, box: r.box, cmp: r.cmp, cmpLines: r.cmpLines, facts: r.facts, rowH: r.rowH, card: r.card });
  return odometerDiffers(at(a), at(b));
}

/* Whether the comparison should sit below the odometer in a reading at a window's size: in a narrow window, and with a total
 * of ODO_LONG[0] digits or more in a page up to ODO_LONG[1] px wide (#122). */
const odometerStacks = (r, size) => r.narrow || (r.n >= ODO_LONG[0] && size[0] - FRAME[0] <= ODO_LONG[1]);

/* The odometer step's judge (#122) for one window: the comparison below the odometer exactly where it should be (odometerStacks); the digits
 * inside their box and off the comparison's words, and the box clear of the comparison's, with ODO_STRESS more digits too
 * (read with ODO_STRESS more: a reading with any other count fails); nothing of measure()'s on the odometer card; when the
 * report lands, nothing moves (odometerLanding; but ODO_LANDING_KNOWN's), and a 12-digit total would move the columns no more; where today's row was
 * right and its column held 12 digits, the reading equal to the record's (ODO_TOLERANCE) after the report, and before it
 * where today's row did not move when it landed (where it did, #122 holds it still), the card as much lower on the page as
 * #158's line for the age puts it (ODO_CARD_LOWER); where today's digits fit in less, the
 * odometer as wide as its room for 12 digits (the window kept for the step's report); each comparison's words inside its
 * column and its figure on one line, with 12 and 13 digits at ODO_LONG_SIZE too; and with the longest figure a total of 11,
 * 12 and 13 digits gives (odometer([extra, true])), the words inside the column and the figure on one line but in the
 * known edge (odometerFigureEdge: printed, never more than two lines). */
function judgeOdometer(where, key, v, reserve, size) {
  const a = v.after;
  if (!a) { fail(`${where}: History's odometer was not read`); return; }
  const say = (r, what) => {
    if (r.stacked !== odometerStacks(r, size)) { fail(`${where}${what}: the comparison sits ${r.stacked ? 'below' : 'beside'} the odometer (${r.n} digits, ${r.narrow ? 'a narrow' : 'a two-column'} window)`); }
    if (r.past > 0.5) { fail(`${where}${what}: the odometer's digits run ${r.past} px past their box`); }
    if (r.over > 0.5) { fail(`${where}${what}: the odometer's digits lie ${r.over} px across the comparison's words`); }
    if (r.signs !== null && r.signs < 0.5) { fail(`${where}${what}: a group sign stands ${r.signs} px from the digit beside it (under 0, over its box)`); }
    if (!r.stacked && r.box[0] + r.box[2] > r.cmp[0] + 0.5) { fail(`${where}${what}: the odometer's box runs ${Math.round((r.box[0] + r.box[2] - r.cmp[0]) * 100) / 100} px into the comparison's`); }
  };
  say(a, '');
  if (!v.stress) { fail(`${where}: the odometer was not read with ${ODO_STRESS} more digits`); } else { say(v.stress, ` (${ODO_STRESS} more digits)`); }
  if (v.stress && v.stress.n !== a.n + ODO_STRESS) { fail(`${where}: read with ${ODO_STRESS} more digits, the odometer has ${v.stress.n}, not ${a.n + ODO_STRESS}`); }
  (v.items || []).forEach((item) => fail(`${where}: measure() finds ${item.kind} on the odometer card: ${item.at} ${JSON.stringify(item).slice(0, 160)}`));
  if (v.before) {
    const b = v.before;
    const moved = odometerLanding(b, a);
    const known = ODO_LANDING_KNOWN.find((k) => `${k.look}|${k.lang}|${k.size}` === key);
    if (moved.length && !(known && moved.join(', ') === known.fields)) { fail(`${where}: when History's report lands, ${moved.join(', ')} change`); }
    if (known && !moved.length) { fail(`${where}: nothing moves any more: take it off ODO_LANDING_KNOWN`); }
    if (!v.twelve || odometerDiffers({ cols: v.twelve.cols, w: v.twelve.box[2] }, { cols: b.cols, w: b.box[2] }).length) {
      fail(`${where}: a 12-digit total would move the columns when it lands (${v.twelve ? v.twelve.cols : 'not read'} against ${b.cols})`);
    }
    if (v.twelve && v.twelve.n !== a.n + 1) { fail(`${where}: read with one more digit, the odometer has ${v.twelve.n}, not ${a.n + 1}`); }
  }
  const rec = RECORD_HOLDS.includes(key.split('|')[1]) && ODO_RECORD && ODO_RECORD[key];
  if (rec) {
    const right = rec.after.stacked === rec.after.narrow && rec.after.past <= 0 && rec.after.over === 0;
    if (right && rec.after.box[2] >= reserve - ODO_TOLERANCE) {
      const still = rec.before && !odometerLanding(rec.before, rec.after).length;
      ['after', 'before'].filter((state) => rec[state] && (state === 'after' || still)).forEach((state) => {
        const differs = v[state] ? odometerDiffers(v[state], odometerAtTop(rec[state], odometerLower(key, size))) : ['all'];
        if (differs.length) { fail(`${where}: ${state} the report lands, ${differs.join(', ')} differ from the record (today's row, which fits)`); }
      });
    } else if (right) {
      if (Math.abs(a.box[2] - reserve) > ODO_TOLERANCE) { fail(`${where}: the odometer is ${a.box[2]} px wide, not its room for 12 digits (${reserve} px)`); }
      (odometerReserved[key.split('|').slice(0, 2).join('|')] = odometerReserved[key.split('|').slice(0, 2).join('|')] || []).push(key.split('|')[2]);
    }
  } else if (recorded(ODO_RECORD, ...key.split('|'))) {
    fail(`${where}: not in the record`);
  }
  (v.compare || []).forEach((c) => {
    const what = `comparison ${c.dot}` + (c.extra ? ` with ${c.extra} more digits` : '');
    if (c.n !== a.n + c.extra) { fail(`${where}: ${what}: the odometer has ${c.n} digits, not ${a.n + c.extra}`); }
    if (c.cmpPast === null || c.cmpPast > 0.5) { fail(`${where}: ${what}: its words run ${c.cmpPast} px past its column`); }
    if (c.cmpLines[0] !== 1) { fail(`${where}: ${what}: its figure takes ${c.cmpLines[0]} lines`); }
  });
  if (!v.figure || !v.figure.length) { fail(`${where}: the comparison was not read with the longest figures`); }
  (v.figure || []).forEach((c) => {
    const what = `comparison ${c.dot} with its figure ${JSON.stringify(c.figure)} (${c.n} digits)`;
    if (c.n !== a.n + c.extra) { fail(`${where}: ${what}: the odometer has ${c.n} digits, not ${a.n + c.extra}`); }
    if (c.cmpPast === null || c.cmpPast > 0.5) { fail(`${where}: ${what}: its words run ${c.cmpPast} px past its column`); }
    if (c.cmpLines[0] > 2 || (c.cmpLines[0] === 2 && !odometerFigureEdge(key, c, size))) { fail(`${where}: ${what}: its figure takes ${c.cmpLines[0]} lines`); }
    if (c.cmpLines[0] === 2) { (odometerFigureBroken[key.split('|').slice(0, 2).join('|')] = odometerFigureBroken[key.split('|').slice(0, 2).join('|')] || []).push(`${sizeName(size)} (${c.n})`); }
  });
}

/* The odometer step's own check (#122): odometer() reads a made-up row whose digits run 100 px past their box as past (about
 * 100), beside the comparison and over its words, and the same row in one column as stacked and inside its box; with
 * ODO_STRESS more digits it reads 12 (10 and 2), and a row grouped in threes (9 digits, 2 signs) with 2 more reads 11
 * digits and a third sign, its longest figure (odometer([ODO_STRESS, true])) "1,704", the row's own figure put back. */
async function odometerSelfCheck(browser) {
  const context = await browser.newContext({ viewport: { width: 800, height: 400 }, deviceScaleFactor: 1, reducedMotion: 'reduce' });
  try {
    const page = await context.newPage();
    const digit = '<span class="nm-od-d" style="flex: none; width: 30px; height: 40px"></span>';
    await page.setContent('<!doctype html><html lang="en"><body style="margin: 0"><main id="main"><div class="nm-card"><div class="nm-odo-row" ' +
      'style="display: grid; grid-template-columns: 200px 200px; gap: 20px; width: 420px; align-items: center"><div class="nm-odo-main" ' +
      'style="min-width: 0"><div class="nm-odo" style="display: flex; max-width: 100%">' + digit.repeat(10) + '</div><div class="nm-odo-facts">' +
      '<span>facts</span></div></div><div class="nm-compare" style="min-width: 0"><div class="nm-cmp-n" style="font: 30px/40px sans-serif">' +
      '287</div><div class="nm-cmp-u" style="font: 16px/20px sans-serif">copies</div><p class="nm-cmp-t" style="margin: 0; font: 16px/20px ' +
      'sans-serif">of a book</p></div></div></div></main></body></html>');
    const beside = await page.evaluate(CHECKS.odometer, 0);
    await page.evaluate(() => { document.querySelector('.nm-odo-row').style.gridTemplateColumns = '420px'; });
    const stacked = await page.evaluate(CHECKS.odometer, 0);
    const twelve = (await page.evaluate(CHECKS.odometer, ODO_STRESS)).stress;
    await page.evaluate(() => {
      const sign = '<span class="nm-od-sep">,</span>';
      const digit = document.querySelector('.nm-od-d').outerHTML;
      document.querySelector('.nm-odo').innerHTML = [digit.repeat(3), digit.repeat(3), digit.repeat(3)].join(sign);
    });
    const grouped = await page.evaluate(CHECKS.odometer, [ODO_STRESS, true]);
    const kept = await page.evaluate(() => document.querySelector('.nm-cmp-n').textContent);
    result.odometerSelfCheck = { beside, stacked, twelve, grouped, kept };
    if (!beside || Math.abs(beside.past - 100) > 1 || beside.stacked || !(beside.over > 0)) {
      fail(`odometer: a row whose digits run 100 px past their box beside the comparison is read ${JSON.stringify(beside)}`);
    }
    if (!stacked || !stacked.stacked || stacked.past > 0) { fail(`odometer: the row in one column is read ${JSON.stringify(stacked)}`); }
    if (!twelve || twelve.n !== 10 + ODO_STRESS) { fail(`odometer: with ${ODO_STRESS} more digits the 10-digit row is read ${JSON.stringify(twelve)}`); }
    const long = grouped && grouped.stress;
    if (!long || grouped.n !== 9 || long.n !== 9 + ODO_STRESS || long.chars !== 9 + ODO_STRESS + 3 || long.figure !== '1,704' || kept !== '287') {
      fail(`odometer: the grouped 9-digit row with ${ODO_STRESS} more digits and its longest figure is read ${JSON.stringify(grouped)}, its figure put back as ${kept}`);
    }
  } finally {
    await context.close();
  }
}

/* The comparison shown (dot) with the longest figure a total of its digits, one more and ODO_STRESS more gives
 * (odometer([extra, true]), #122): each reading's digits, figure, words and lines, for judgeOdometer. */
async function odometerFigures(page, dot) {
  const one = await page.evaluate(CHECKS.odometer, [1, true]);
  const more = await page.evaluate(CHECKS.odometer, [ODO_STRESS, true]);
  if (!one || !more) { return [{ dot, extra: 0, n: null, figure: null, stacked: null, cmpPast: null, cmpLines: [null] }]; }
  return [[0, one], [1, one.stress], [ODO_STRESS, more.stress]].map(([extra, c]) => (
    { dot, extra, n: c.n, figure: c.figure, stacked: c.stacked, cmpPast: c.cmpPast, cmpLines: c.cmpLines }));
}

/* History in a look at each of ODO_SIZES: odometer() with History's report held back (before), then once it has landed
 * (after). Each reading goes to page_probe.json and is kept for --record-odometer; where the digits run past their box (by
 * more than half a px) is printed. Unless the record is being made, each window is judged (judgeOdometer): read too are
 * the odometer with ODO_STRESS more digits and, where the placeholder was read, with one more (12), measure()'s items on
 * the odometer card, and each comparison at ODO_COMPARE_SIZES (with 12 and 13 digits at ODO_LONG_SIZE). */
async function odometerLook(browser, server, lang, look) {
  const at = `odometer/${lang}/${look}`;
  let release = () => {};
  const held = new Promise((resolve) => { release = resolve; });
  const routes = async (page) => {
    await page.route('**/api/analytics/history*', async (r) => {
      await held;
      try { await r.continue(); } catch (e) { /* the page closed while the answer was held */ }
    });
  };
  const { context, page, errors } = await openPage(browser, server, look, 'history', { size: ODO_SIZES[0], routes, wait: false });
  const got = {};
  const more = {};
  let reserve = null;
  try {
    await page.waitForFunction(() => !!document.querySelector('#main .nm-odo[data-pending]'), null, { timeout: 30000 });
    await page.evaluate(() => document.fonts.ready.then(() => true));
    await page.waitForTimeout(700);
    for (const size of ODO_SIZES.filter(odometerBefore)) {
      await odometerResize(page, size);
      got[sizeName(size)] = { before: await page.evaluate(CHECKS.odometer, 0) };
    }
    release();
    await page.waitForFunction(() => !!document.querySelector('#main .nm-odo:not([data-pending])'), null, { timeout: 30000 });
    await settle(page, false);
    for (const size of ODO_SIZES) {
      await odometerResize(page, size);
      if (RECORD_ODOMETER) {
        got[sizeName(size)] = Object.assign({ after: await page.evaluate(CHECKS.odometer, 0) }, got[sizeName(size)]);
        continue;
      }
      const read = await page.evaluate(CHECKS.odometer, ODO_STRESS);
      const stress = read.stress;
      delete read.stress;
      got[sizeName(size)] = Object.assign({ after: read }, got[sizeName(size)]);
      more[sizeName(size)] = { stress, items: (await page.evaluate(CHECKS.measure, LISTS)).over.filter((item) => /\[data-card=odometer\]/.test(item.at)) };
      if (odometerBefore(size)) { more[sizeName(size)].twelve = (await page.evaluate(CHECKS.odometer, 1)).stress; }
      more[sizeName(size)].figure = await odometerFigures(page, 'shown');
    }
    if (!RECORD_ODOMETER) {
      reserve = await page.evaluate(() => parseFloat(getComputedStyle(document.querySelector('#main .nm-odo')).minWidth));
      const dots = await page.$$eval('#compare .nm-dots button[data-cmp]', (b) => b.map((x) => x.getAttribute('data-cmp')));
      for (const size of ODO_COMPARE_SIZES) {
        await odometerResize(page, size);
        for (const dot of dots.length ? dots : [null]) {
          if (dot !== null) { await page.click(`#compare .nm-dots button[data-cmp="${dot}"]`); await page.waitForTimeout(250); }
          const extras = sizeName(size) === ODO_LONG_SIZE ? [0, 1, ODO_STRESS] : [0];
          for (const extra of extras) {
            const r = await page.evaluate(CHECKS.odometer, extra);
            const c = extra ? r.stress : r;
            (more[sizeName(size)].compare = more[sizeName(size)].compare || []).push({ dot, extra, n: c.n, cmpPast: c.cmpPast, cmpLines: c.cmpLines, cmp: c.cmp });
          }
          more[sizeName(size)].figure.push(...await odometerFigures(page, dot));
        }
      }
    }
  } catch (e) {
    fail(`${at}: ${String(e).split('\n')[0]}`);
  }
  release();
  if (errors.length) { fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
  (result.odometer = result.odometer || {})[at] = got;
  Object.keys(got).forEach((size) => { odometerMade[`${look}|${lang}|${size}`] = got[size]; });
  const past = ODO_SIZES.map(sizeName).filter((size) => got[size] && got[size].after && got[size].after.past > 0.5);
  const most = past.reduce((m, size) => (got[size].after.past > got[m].after.past ? size : m), past[0]);
  console.log(`${at}: the digits run past their box in ${past.length} of ${ODO_SIZES.length} windows` +
    (past.length ? ` (${past.join(' ')}; most ${got[most].after.past} px at ${most})` : ''));
  if (RECORD_ODOMETER) { return; }
  (result.odometerMore = result.odometerMore || {})[at] = { reserve, more };
  ODO_SIZES.forEach((size) => judgeOdometer(`${at} ${sizeName(size)}`, `${look}|${lang}|${sizeName(size)}`, Object.assign({}, got[sizeName(size)], more[sizeName(size)]), reserve, size));
  const kept = odometerReserved[`${look}|${lang}`] || [];
  console.log(`${at}: room for 12 digits (${reserve} px) moves today's fitting row at ${kept.length ? kept.join(' ') : 'no window'}`);
  const broken = [...new Set(odometerFigureBroken[`${look}|${lang}`] || [])];
  console.log(`${at}: the longest figure takes two lines (the known edge) at ${broken.length ? broken.join(' ') : 'no window'}`);
  await odometerMotion(browser, server, lang, look);
}

/* History in a look with motion (reduced motion off): once the total has rolled in, at each of ODO_MOTION_SIZES the digits
 * inside their box and off the comparison's words, the comparison below them exactly in a narrow window. */
async function odometerMotion(browser, server, lang, look) {
  const at = `odometer/${lang}/${look}/motion`;
  const { context, page, errors } = await openPage(browser, server, look, 'history', { size: ODO_MOTION_SIZES[0], reduced: false });
  const got = {};
  try {
    await page.waitForFunction(() => !!document.querySelector('#main .nm-odo:not([data-pending])'), null, { timeout: 30000 });
    await page.waitForTimeout(3000);                    // the roll: 1.5 s and 80 ms a digit
    for (const size of ODO_MOTION_SIZES) {
      await odometerResize(page, size);
      const r = await page.evaluate(CHECKS.odometer, 0);
      got[sizeName(size)] = r;
      if (!r) { fail(`${at} ${sizeName(size)}: History's odometer was not read`); continue; }
      if (r.stacked !== odometerStacks(r, size)) { fail(`${at} ${sizeName(size)}: the comparison sits ${r.stacked ? 'below' : 'beside'} the odometer`); }
      if (r.past > 0.5 || r.over > 0.5) { fail(`${at} ${sizeName(size)}: the digits run ${r.past} px past their box, ${r.over} px across the words`); }
      if (!r.stacked && r.box[0] + r.box[2] > r.cmp[0] + 0.5) { fail(`${at} ${sizeName(size)}: the odometer's box runs into the comparison's`); }
    }
  } catch (e) {
    fail(`${at}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
  (result.odometerMotion = result.odometerMotion || {})[at] = got;
}

/* --record-odometer: every look's odometer row in English, the pseudo-locale and French at each of ODO_SIZES. */
function writeOdometerRecord() {
  const file = path.resolve(RECORD_ODOMETER);
  if (fs.existsSync(file)) { fail(`--record-odometer: ${file} exists; it is never made again`); return; }
  const keys = [];
  Object.keys(LOOK).forEach((look) => ODOMETER_LANGS.forEach((lang) => ODO_SIZES.forEach((size) => keys.push(`${look}|${lang}|${sizeName(size)}`))));
  const missing = keys.filter((key) => {
    const made = odometerMade[key];
    return !made || !made.after || (odometerBefore(key.split('|')[2].split('x').map(Number)) && !made.before);
  });
  if (missing.length || failures.length) {
    fail(`--record-odometer: ${file} not written: ${missing.length} views not read (every look in en, pseudo and fr is), ` +
      `${failures.length} failures`);
    return;
  }
  const about = 'History\'s odometer row as the dashboard laid it out before #122 (the code at c07f51d, a copy made with git ' +
    'archive), in headless Chromium at a device pixel ratio of 1 with reduced motion, by tests/browser/page_probe.js\'s odometer ' +
    'step with --record-odometer: the dev server\'s normal scenario (its total has 11 digits), its clock and the page\'s held at ' +
    MOMENT + ', the page in UTC, every look, in English, the pseudo-locale and French, at each window of sizes (views: ' +
    'look|lang|WxH; the page is 16 x 39 px smaller). after: odometer() (tests/browser/page_checks.js, which names its fields) ' +
    'once History\'s report has landed; before: the same with the report held back (the placeholder), at the windows from 1000 ' +
    'px up and the two that are not 640 px tall. Never re-recorded.';
  fs.writeFileSync(file, '{"_about": ' + JSON.stringify(about) + ',\n"sizes": ' + JSON.stringify(ODO_SIZES.map(sizeName)) +
    ',\n"views": {\n' + keys.map((key) => ' ' + JSON.stringify(key) + ': ' + JSON.stringify(odometerMade[key])).join(',\n') + '\n}}\n');
  console.log('odometer record written: ' + file + ' (' + keys.length + ' views)');
}

// ── step sidebar: the sidebar's widths and scrollbars (#124) ─────────────────────────────────────────────────────────

// The windows the sidebar is read at: the narrow one, and 1017 (two columns' first), 1060 and 1200 px wide windows from 480 to
// 780 px tall (every 40 px, and 700), where the sidebar scrolls or not.
const SIDEBAR_SIZES = [[720, 480]].concat(...[1017, 1060, 1200].map((w) => [480, 520, 560, 600, 640, 680, 700, 720, 760, 780].map((h) => [w, h])));
const SIDEBAR_MODES = ['hidden', 'classic'];
const RECORD_SIDEBAR = opt('record-sidebar', '');
const SIDEBAR_LANGS = ['en', 'pseudo', 'fr'];                  // the record's languages
const sidebarMade = {};

// #124's judge: the record the sidebar step holds each view to where no scrollbar shows (none while it is being made), how far a
// reading may differ from it (px), and the windows where each tab's hover is played in the classic browser with motion.
const SIDE_RECORD_FILE = path.join(REPO, 'tests', 'fixtures', 'sidebar_layout.json');
const SIDE_RECORD = !RECORD_SIDEBAR && fs.existsSync(SIDE_RECORD_FILE) ? JSON.parse(fs.readFileSync(SIDE_RECORD_FILE, 'utf8')).views : null;
const SIDE_TOLERANCE = 0.05;
const SIDEBAR_JITTER_SIZES = [[1060, 640], [1200, 560]];
// #164: the sidebar step on the looks made after #124. Overseer has no sidebar (its tabs are keys over the page), so the step
// says so and leaves it out. The hover of Starbase's tabs changes their colour and moves nothing, so its play is not asked for.
const hasSidebar = (look) => LOOK[look].settings.theme_id !== 'overseer';
const SIDEBAR_STILL = STARBASE_LOOKS;
// The two faults the step found in those looks when it first read them, left to a later release (#166), each in the classic
// browser's windows from 1017 px wide up to a height (px; to: by language, all: the others). Each must be there in every
// window it names, or it fails as one to take off the list; anywhere else the fault fails.
const SIDEBAR_KNOWN = [
  { look: 'starbase-federation', what: 'no-bar', to: { all: 640, pseudo: 700 }, why: "#166: Federation hides its sidebar's scrollbar" },
  { look: 'starbase-empire', what: 'two-lines', to: { en: 560 }, why: "#166: the scrollbar's room takes the Cost tab to two lines" },
];
// #158: in a narrow window whose header has no room for the data age, the UPDATED row stands at the end of the tabs, which the
// record was made before. In the pseudo-locale's longer words these looks show it at 720 x 480, and must; the header step
// judges the row itself (judgeNavAge).
const SIDEBAR_AGE = { looks: ['nostromo', 'night_city', 'edgerun'], lang: 'pseudo', size: '720x480' };
const sidebarSeen = {};                  // a known fault's why: the views it was seen in (the step's report)
const sidebarKnown = (key, what) => {
  const [mode, look, lang, size] = key.split('|');
  const [w, h] = size.split('x').map(Number);
  return mode === 'classic' && w >= 1017 && SIDEBAR_KNOWN.find((k) => k.look === look && k.what === what && h <= (k.to[lang] || k.to.all || 0));
};
const sidebarNarrowed = {};              // look|lang: the classic windows where a tab is narrower than the record's (its scrollbar shows)

/* Where two sidebar() readings differ: the paths of the fields (numbers to SIDE_TOLERANCE px). */
function sidebarDiffers(got, want, at) {
  const here = at || '';
  if (Array.isArray(want) || (want && typeof want === 'object')) {
    if (!got || typeof got !== 'object' || Array.isArray(got) !== Array.isArray(want) || Object.keys(got).length !== Object.keys(want).length) { return [here || 'all']; }
    return [].concat(...Object.keys(want).map((k) => sidebarDiffers(got[k], want[k], here + (Array.isArray(want) ? `[${k}]` : `.${k}`))));
  }
  if (typeof want === 'number' && typeof got === 'number') { return Math.abs(got - want) > SIDE_TOLERANCE ? [here] : []; }
  return got === want ? [] : [here];
}

/* The record's view as #158 has it (SIDEBAR_AGE): the tabs as they were, then the UPDATED row where the reading has it, and
 * the box taller by the row and its gap (in the inner heights' whole px, the end by what is left of one). Any other view, and
 * one that lost the row, is the record's own. */
function sidebarWithAge(rec, key, v) {
  const [, look, lang, size] = key.split('|');
  const age = v.blocks[1];
  if (!SIDEBAR_AGE.looks.includes(look) || lang !== SIDEBAR_AGE.lang || size !== SIDEBAR_AGE.size || !age) { return rec; }
  const last = rec.tabs[rec.tabs.length - 1].li;
  const more = age[1] + age[3] - (last[1] + last[3]);
  return Object.assign({}, rec, { ch: rec.ch + Math.round(more), sh: rec.sh + Math.round(more), end: rec.end + more - Math.round(more),
    blocks: rec.blocks.map((b, i) => (i === 1 ? age : b)) });
}

/* The sidebar step's judge (#124) for one view: the sidebar never wider inside than its inner width (no sideways scrollbar,
 * nothing cut) and no sideways scrollbar; in the classic browser a scrollbar wherever a column sidebar is taller than its box;
 * its end reachable; a tab's words on one line in English, two at most in another language, never into its padding (to
 * SIDE_TOLERANCE); the two faults of SIDEBAR_KNOWN where it names them, and nowhere else; nothing
 * of measure()'s in the sidebar (classic: items); and wherever the record's view shows no scrollbar (every hidden view, and a
 * classic one where the sidebar does not scroll), the reading equal to the record's (SIDE_TOLERANCE), with #158's row where
 * SIDEBAR_AGE has it (sidebarWithAge). */
function judgeSidebar(where, key, mode, lang, v, items) {
  if (!v) { fail(`${where}: the sidebar was not read`); return; }
  if (v.sw > v.cw || v.hbar) { fail(`${where}: the sidebar is ${v.sw - v.cw} px wider inside than its inner width (${v.sw} / ${v.cw}, its scrollbar ${v.bar} px), a sideways scrollbar ${v.hbar} px`); }
  const faults = {
    'no-bar': mode === 'classic' && v.dir === 'column' && v.sh > v.ch + 1 && !v.bar && `the sidebar is taller than its box (${v.sh} / ${v.ch}) and shows no scrollbar`,
    'two-lines': v.lines > (lang === 'en' ? 1 : 2) && `a tab's words take ${v.lines} lines`,
  };
  Object.keys(faults).forEach((what) => {
    const known = sidebarKnown(key, what);
    if (faults[what] && !known) { fail(`${where}: ${faults[what]}`); }
    if (faults[what] && known) { sidebarSeen[known.why] = (sidebarSeen[known.why] || 0) + 1; }
    if (!faults[what] && known) { fail(`${where}: a known fault is gone: take it off SIDEBAR_KNOWN (${known.why})`); }
  });
  if (v.end === null || v.end > 0.5) { fail(`${where}: the sidebar's end cannot be scrolled to (${v.end} px past)`); }
  v.tabs.forEach((tab, i) => { if (tab.room < -SIDE_TOLERANCE) { fail(`${where}: tab ${i}'s words run ${-tab.room} px into its padding`); } });
  (items || []).forEach((item) => fail(`${where}: measure() finds ${item.kind} in the sidebar: ${JSON.stringify(item).slice(0, 180)}`));
  const rec = RECORD_HOLDS.includes(lang) && SIDE_RECORD && SIDE_RECORD[key];
  if (rec && !rec.bar) {
    if (SIDEBAR_AGE.looks.includes(key.split('|')[1]) && lang === SIDEBAR_AGE.lang && key.endsWith('|' + SIDEBAR_AGE.size) && !v.blocks[1]) {
      fail(`${where}: the data age is not at the end of the tabs (#158: SIDEBAR_AGE)`);
    }
    const differs = sidebarDiffers(v, sidebarWithAge(rec, key, v));
    if (differs.length) { fail(`${where}: where no scrollbar shows, ${differs.slice(0, 6).join(', ')} differ from the record`); }
  } else if (rec && v.tabs.some((tab, i) => tab.a[2] < rec.tabs[i].a[2] - SIDE_TOLERANCE)) {
    const at = key.split('|');
    (sidebarNarrowed[`${at[1]}|${at[2]}`] = sidebarNarrowed[`${at[1]}|${at[2]}`] || []).push(`${at[3]} ${rec.tabs[0].a[2]} -> ${v.tabs[0].a[2]}`);
  } else if (!rec && recorded(SIDE_RECORD, key.split('|')[1], lang)) {
    fail(`${where}: not in the record`);
  }
}

/* One tab's hover, as the sidebar step and the window test judge it (#124; null where it holds): read in at least 5 frames,
 * the tab moved (unless the page asks for reduced motion, or still: the look's hover moves nothing), the sidebar's inner height never dropping below its height at rest
 * (a sideways scrollbar showing for a moment), never wider inside than its inner width, the tab's right edge never past its
 * inner right edge. */
function jitterProblem(seen, rest, still) {
  if (!seen) { return 'its hover was not read'; }
  const why = [];
  if (seen.frames < 5) { why.push(`read in ${seen.frames} frames`); }
  if (!seen.moved && !seen.reduced && !still) { why.push('the tab did not move (its hover did not play)'); }
  if (!seen.frames) { return why.join('; '); }
  if (seen.ch[0] < rest.ch) { why.push(`the sidebar's inner height dropped from ${rest.ch} to ${seen.ch[0]} px (a sideways scrollbar showed)`); }
  if (seen.sw > seen.cw) { why.push(`the sidebar ran ${seen.sw - seen.cw} px wider inside than its inner width (${seen.sw} / ${seen.cw})`); }
  if (seen.right > 0.5) { why.push(`the tab ran ${seen.right} px past the sidebar's inner edge`); }
  return why.length ? why.join('; ') : null;
}

/* Each tab of a look's sidebar hovered by the pointer, in the classic browser with motion (reduced motion off), at each of
 * SIDEBAR_JITTER_SIZES: navJitter (page_checks.js) reads the sidebar for 300 ms from just before the pointer enters the tab,
 * judged by jitterProblem. */
async function sidebarJitter(browser, server, lang, look) {
  const at = `sidebar/jitter/${lang}/${look}`;
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size: SIDEBAR_JITTER_SIZES[0], reduced: false });
  const got = {};
  try {
    for (const size of SIDEBAR_JITTER_SIZES) {
      await page.setViewportSize({ width: size[0] - FRAME[0], height: size[1] - FRAME[1] });
      await page.waitForTimeout(400);
      const rest = await page.evaluate(CHECKS.sidebar);
      const tabs = await page.$$('.nm-menu a');
      got[sizeName(size)] = { rest: { ch: rest.ch, cw: rest.cw, bar: rest.bar }, tabs: [] };
      for (const [i, tab] of tabs.entries()) {
        await page.mouse.move(size[0] - FRAME[0] - 40, size[1] - FRAME[1] - 40);        // off the sidebar, then a fresh entry
        await page.waitForTimeout(500);
        const box = await tab.boundingBox();
        await page.evaluate(CHECKS.navJitter, [i, true]);
        await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
        await page.waitForTimeout(400);
        const seen = await page.evaluate(CHECKS.navJitterSeen);
        got[sizeName(size)].tabs.push(seen);
        const why = jitterProblem(seen, rest, SIDEBAR_STILL.includes(look));
        if (why) { fail(`${at} ${sizeName(size)}: tab ${i}: ${why}`); }
      }
    }
  } catch (e) {
    fail(`${at}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
  (result.sidebarJitter = result.sidebarJitter || {})[at] = got;
  const frames = [].concat(...Object.values(got).map((s) => s.tabs.map((x) => (x ? x.frames : 0))));
  console.log(`${at}: ${frames.length} hovers, ${Math.min(...frames)}-${Math.max(...frames)} frames each`);
}

/* A Chromium that draws classic scrollbars, which take room as WebView2's do (Playwright's headless launch adds
 * --hide-scrollbars, so this one leaves it out), or null and a failure where its scrollbars still take no room. */
async function classicBrowser() {
  const browser = await chromium.launch(Object.assign(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {},
    { ignoreDefaultArgs: ['--hide-scrollbars'] }));
  const page = await browser.newPage();
  await page.setContent('<div id="box" style="width: 100px; height: 50px; overflow-y: scroll"><div style="height: 200px"></div></div>');
  const room = await page.evaluate(() => { const b = document.getElementById('box'); return b.offsetWidth - b.clientWidth; });
  await page.close();
  if (room > 0) { return browser; }
  fail(`sidebar: the classic browser draws overlay scrollbars (a scrolling box's scrollbar takes ${room} px)`);
  await browser.close();
  return null;
}

/* The sidebar of a look on the Overview at each of SIDEBAR_SIZES, in a browser of a mode (hidden or classic). Each reading
 * goes to page_probe.json and is kept for --record-sidebar; where the sidebar is wider inside than its inner width is printed.
 * Unless the record is being made, each is judged (judgeSidebar), in the classic browser with measure()'s items in the
 * sidebar. */
async function sidebarLook(browser, mode, server, lang, look) {
  const at = `sidebar/${mode}/${lang}/${look}`;
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size: SIDEBAR_SIZES[0] });
  const got = {};
  const items = {};
  try {
    for (const size of SIDEBAR_SIZES) {
      await page.setViewportSize({ width: size[0] - FRAME[0], height: size[1] - FRAME[1] });
      await page.waitForTimeout(300);
      got[sizeName(size)] = await page.evaluate(CHECKS.sidebar);
      if (!RECORD_SIDEBAR && mode === 'classic') {
        items[sizeName(size)] = (await page.evaluate(CHECKS.measure, LISTS)).over.filter((item) => /nm-nav/.test(item.at));
      }
    }
  } catch (e) {
    fail(`${at}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
  (result.sidebar = result.sidebar || {})[at] = got;
  Object.keys(got).forEach((size) => { sidebarMade[`${mode}|${look}|${lang}|${size}`] = got[size]; });
  const sizes = Object.keys(got).filter((size) => got[size]);
  const wide = sizes.filter((size) => got[size].sw > got[size].cw);
  console.log(`${at}: a scrollbar in ${sizes.filter((size) => got[size].bar > 0).length} of ${SIDEBAR_SIZES.length} windows; wider ` +
    `inside than its inner width in ${wide.length}` + (wide.length ? ` (${wide.map((size) => `${size} ${got[size].sw}/${got[size].cw}`).join(', ')})` : ''));
  if (RECORD_SIDEBAR) { return; }
  SIDEBAR_SIZES.forEach((size) => judgeSidebar(`${at} ${sizeName(size)}`, `${mode}|${look}|${lang}|${sizeName(size)}`, mode, lang,
    got[sizeName(size)], items[sizeName(size)]));
  const narrowed = sidebarNarrowed[`${look}|${lang}`] || [];
  if (mode === 'classic') { console.log(`${at}: tabs narrower than the record's where the scrollbar shows: ${narrowed.length ? narrowed.join(', ') : 'none'}`); }
}

/* --record-sidebar: every look's sidebar in English, the pseudo-locale and French at each of SIDEBAR_SIZES, in both browsers. */
function writeSidebarRecord() {
  const file = path.resolve(RECORD_SIDEBAR);
  if (fs.existsSync(file)) { fail(`--record-sidebar: ${file} exists; it is never made again`); return; }
  const keys = [];
  SIDEBAR_MODES.forEach((mode) => Object.keys(LOOK).forEach((look) => SIDEBAR_LANGS.forEach((lang) =>
    SIDEBAR_SIZES.forEach((size) => keys.push(`${mode}|${look}|${lang}|${sizeName(size)}`)))));
  const missing = keys.filter((key) => !sidebarMade[key]);
  if (missing.length || failures.length) {
    fail(`--record-sidebar: ${file} not written: ${missing.length} views not read (every look in en, pseudo and fr, in both ` +
      `browsers, is), ${failures.length} failures`);
    return;
  }
  const about = 'The sidebar as the dashboard laid it out before #124 (the code at c07f51d, a copy made with git archive), in ' +
    'headless Chromium at a device pixel ratio of 1 with reduced motion, by tests/browser/page_probe.js\'s sidebar step with ' +
    '--record-sidebar: the Overview of the dev server\'s normal scenario, its clock and the page\'s held at ' + MOMENT + ', the ' +
    'page in UTC, every look, in English, the pseudo-locale and French, at each window of sizes (the page is 16 x 39 px ' +
    'smaller), in two browsers (views: mode|look|lang|WxH): hidden, Playwright\'s headless launch, whose scrollbars take no ' +
    'room; classic, the same shell launched without --hide-scrollbars, whose scrollbars take room as WebView2\'s do. Each view ' +
    'is sidebar() (tests/browser/page_checks.js, which names its fields). Never re-recorded.';
  fs.writeFileSync(file, '{"_about": ' + JSON.stringify(about) + ',\n"modes": ' + JSON.stringify(SIDEBAR_MODES) + ',\n"sizes": ' +
    JSON.stringify(SIDEBAR_SIZES.map(sizeName)) + ',\n"views": {\n' +
    keys.map((key) => ' ' + JSON.stringify(key) + ': ' + JSON.stringify(sidebarMade[key])).join(',\n') + '\n}}\n');
  console.log('sidebar record written: ' + file + ' (' + keys.length + ' views)');
}

// #118 (#117's critic, finding 3): the Overview with every report held back 5 s, at each size. A card's note that moves to or
// from a line of its own when its report lands (the cost card's "At list prices", then the billing cycle's dates) grows or
// shrinks its card and drops or lifts every card below it. Each card's note, its line, and its top and height, as the page
// shows them.
const OVERVIEW_NOTES = () => {
  const cards = {};
  document.querySelectorAll('#main .nm-grid > [data-card]').forEach((card) => {
    const b = card.getBoundingClientRect();
    const meta = card.querySelector(':scope > .nm-card-in > .nm-card-t > .nm-meta-t');
    const title = card.querySelector(':scope > .nm-card-in > .nm-card-t > :is(.nm-ttl, .nm-tag)');
    const t = title && title.getBoundingClientRect();
    cards[card.getAttribute('data-card')] = { top: +b.top.toFixed(1), h: +b.height.toFixed(1), note: meta ? meta.textContent : null,
      own: !!(meta && t && meta.getBoundingClientRect().top >= (t.top + t.bottom) / 2) };
  });
  return cards;
};

// The looks whose Overview notes #118 moves under their titles (Gates moved its own before it, and its sheet is not #118's),
// and since #139 Starbase's four, which move theirs the same way.
const OVERVIEW_NOTE_LOOKS = ['nostromo', 'night_city', 'edgerun', ...STARBASE_LOOKS];

// #117's review: the cards of OVERVIEW_NOTE_LOOKS whose height or top still moves by more than 1 px when the reports land, each
// {look, lang, size, cards, h: [held, landed], top: [held, landed], why}, matched within 1 px; any other such move fails.
const OVERVIEW_SHIFT_LIMIT_CARDS = ['limit-session', 'limit-weekly', 'limit-scoped'];
const OVERVIEW_SHIFT_LOWER_CARDS = ['models', 'surfaces', 'burn'];
const OVERVIEW_SHIFT_HELD_COST = 'as at c07f51d: the held cost card\'s placeholder is taller than the landed card';
const OVERVIEW_SHIFT_HELD_FORECAST = 'new with #118 (outside English the limit cards grow with their words; at c07f51d their row kept one ' +
  'height): the session card\'s held forecast placeholder takes a line more than the landed forecast (its pace block 56.8 -> 43.6 px)';
const OVERVIEW_SHIFT_FR_FORECAST = '#104\'s French: each limit card\'s landed forecast (Sans risque jusqu’à la remise à zéro, Fin à ~3 % · ' +
  'budget de 33 % par jour) takes a line more than its held placeholder (Pas assez de relevés pour prévoir), 13.8 px, and ' +
  'the cards below follow; under the owner\'s Q3 (a) (2026-12-10) the natural words are kept (RAZ and 33 %/jour not taken), ' +
  'a question for the reviewer in docs/l10n/fr.md';
// #139: Starbase's moves, which Chris kept (his call B in each look, 2026-12-25: each card keeps its look). In Empire and
// Republic the dev scenario's demo numbers make them: the waiting card shows the state's made-up month (16.6×) and the report
// brings the invented year's count (5.1×); in real use the waiting card already shows the report's figure.
const OVERVIEW_SHIFT_EMPIRE_RATIO = '#139, kept (Chris, B): Empire\'s waiting cost card draws the demo 16.6× in 17 small triangles, ' +
  'a 17 px row; the landed 5.1× draws 6 large ones, 25.73 px';
const OVERVIEW_SHIFT_REPUBLIC_KEY = '#139, kept (Chris, B): Republic\'s waiting multiplier key holds the demo 16,6×, 11.2 px wider ' +
  'than the landed 5,1×, so the plan\'s price line beside it takes a second line until the report lands';
const OVERVIEW_SHIFT_DOMINION_FORECAST = '#139, kept (Chris, B): Dominion\'s landed forecast takes a line more (French) or less ' +
  '(the test language) than its waiting stand-in, 16 px, as OVERVIEW_SHIFT_FR_FORECAST and OVERVIEW_SHIFT_HELD_FORECAST in the older looks';
const OVERVIEW_SHIFT_KNOWN = [
  { look: 'nostromo', lang: 'en', size: '1200x780', cards: OVERVIEW_SHIFT_LIMIT_CARDS, h: [188.9, 194.3], top: [88.1, 88.1], why: OVERVIEW_SHIFT_HELD_COST },
  { look: 'nostromo', lang: 'en', size: '1200x780', cards: ['cost', 'efficiency'], h: [287, 273.9], top: [291, 296.4], why: OVERVIEW_SHIFT_HELD_COST },
  { look: 'nostromo', lang: 'en', size: '1200x780', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [144, 144.7], top: [592.1, 584.3], why: OVERVIEW_SHIFT_HELD_COST },
  { look: 'nostromo', lang: 'pseudo', size: '1200x780', cards: OVERVIEW_SHIFT_LIMIT_CARDS, h: [290.1, 276.9], top: [98, 98], why: OVERVIEW_SHIFT_HELD_FORECAST },
  { look: 'nostromo', lang: 'pseudo', size: '1200x780', cards: ['cost', 'efficiency'], h: [330.8, 330.8], top: [402.1, 388.9], why: OVERVIEW_SHIFT_HELD_FORECAST },
  { look: 'nostromo', lang: 'pseudo', size: '1200x780', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [166.6, 166.6], top: [747, 733.8], why: OVERVIEW_SHIFT_HELD_FORECAST },
  { look: 'nostromo', lang: 'pseudo', size: '1060x640', cards: ['cost', 'efficiency'], h: [344, 330.8], top: [433.3, 433.3], why: OVERVIEW_SHIFT_HELD_COST },
  { look: 'nostromo', lang: 'pseudo', size: '1060x640', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [195.8, 195.8], top: [791.3, 778.1], why: OVERVIEW_SHIFT_HELD_COST },
  // #106's b2, Turkish's words: the cost row's 13.1 px, English's own held-cost move, at 1060x640 (on #104's stubs it was
  // at 1200x780), with no limit row move beside it. Spanish has none, with its own words too (#105's b2).
  { look: 'nostromo', lang: 'tr', size: '1060x640', cards: ['cost', 'efficiency'], h: [303, 289.9], top: [330.1, 330.1], why: OVERVIEW_SHIFT_HELD_COST },
  { look: 'nostromo', lang: 'tr', size: '1060x640', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [166.6, 166.6], top: [647.2, 634], why: OVERVIEW_SHIFT_HELD_COST },
  // #104's b2, French's words: English's own held-cost move in Nostromo, and in Night City and Edgerun at 1060x640 a landed
  // forecast a line taller than its held placeholder (OVERVIEW_SHIFT_FR_FORECAST)
  { look: 'nostromo', lang: 'fr', size: '1200x780', cards: ['cost', 'efficiency'], h: [303, 289.9], top: [330.1, 330.1], why: OVERVIEW_SHIFT_HELD_COST },
  { look: 'nostromo', lang: 'fr', size: '1200x780', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [182.6, 182.6], top: [647.2, 634], why: OVERVIEW_SHIFT_HELD_COST },
  { look: 'night_city', lang: 'fr', size: '1060x640', cards: OVERVIEW_SHIFT_LIMIT_CARDS, h: [241.1, 254.9], top: [103.8, 103.8], why: OVERVIEW_SHIFT_FR_FORECAST },
  { look: 'night_city', lang: 'fr', size: '1060x640', cards: ['cost', 'efficiency'], h: [285.7, 285.7], top: [356.9, 370.7], why: OVERVIEW_SHIFT_FR_FORECAST },
  { look: 'night_city', lang: 'fr', size: '1060x640', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [155, 155], top: [654.6, 668.4], why: OVERVIEW_SHIFT_FR_FORECAST },
  { look: 'edgerun', lang: 'fr', size: '1060x640', cards: OVERVIEW_SHIFT_LIMIT_CARDS, h: [221.1, 234.9], top: [103.8, 103.8], why: OVERVIEW_SHIFT_FR_FORECAST },
  { look: 'edgerun', lang: 'fr', size: '1060x640', cards: ['cost', 'efficiency'], h: [285.7, 285.7], top: [336.9, 350.7], why: OVERVIEW_SHIFT_FR_FORECAST },
  { look: 'edgerun', lang: 'fr', size: '1060x640', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [155, 155], top: [634.6, 648.4], why: OVERVIEW_SHIFT_FR_FORECAST },
  // #126: the same moves, every card lower by as much as the head that the Overview's sub-tabs make taller there (the
  // subtabs step's SUBTAB_KNOWN head entries: the pseudo-locale's Nostromo at 1200 x 780, 38.1 px, and at 1060 x 640, 20.1 px;
  // French Night City and Edgerun at 1060 x 640, 11.2 px). The heights are as above.
  { look: 'nostromo', lang: 'pseudo', size: '1200x780', cards: OVERVIEW_SHIFT_LIMIT_CARDS, h: [290.1, 276.9], top: [136.1, 136.1], why: OVERVIEW_SHIFT_HELD_FORECAST },
  { look: 'nostromo', lang: 'pseudo', size: '1200x780', cards: ['cost', 'efficiency'], h: [330.8, 330.8], top: [440.2, 427], why: OVERVIEW_SHIFT_HELD_FORECAST },
  { look: 'nostromo', lang: 'pseudo', size: '1200x780', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [166.6, 166.6], top: [785, 771.8], why: OVERVIEW_SHIFT_HELD_FORECAST },
  { look: 'nostromo', lang: 'pseudo', size: '1060x640', cards: ['cost', 'efficiency'], h: [344, 330.8], top: [453.4, 453.4], why: OVERVIEW_SHIFT_HELD_COST },
  { look: 'nostromo', lang: 'pseudo', size: '1060x640', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [195.8, 195.8], top: [811.4, 798.2], why: OVERVIEW_SHIFT_HELD_COST },
  { look: 'night_city', lang: 'fr', size: '1060x640', cards: OVERVIEW_SHIFT_LIMIT_CARDS, h: [241.1, 254.9], top: [115, 115], why: OVERVIEW_SHIFT_FR_FORECAST },
  { look: 'night_city', lang: 'fr', size: '1060x640', cards: ['cost', 'efficiency'], h: [285.7, 285.7], top: [368.1, 381.9], why: OVERVIEW_SHIFT_FR_FORECAST },
  { look: 'night_city', lang: 'fr', size: '1060x640', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [155, 155], top: [665.9, 679.6], why: OVERVIEW_SHIFT_FR_FORECAST },
  { look: 'edgerun', lang: 'fr', size: '1060x640', cards: OVERVIEW_SHIFT_LIMIT_CARDS, h: [221.1, 234.9], top: [115, 115], why: OVERVIEW_SHIFT_FR_FORECAST },
  { look: 'edgerun', lang: 'fr', size: '1060x640', cards: ['cost', 'efficiency'], h: [285.7, 285.7], top: [348.1, 361.9], why: OVERVIEW_SHIFT_FR_FORECAST },
  { look: 'edgerun', lang: 'fr', size: '1060x640', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [155, 155], top: [645.9, 659.6], why: OVERVIEW_SHIFT_FR_FORECAST },
  // #139: Starbase's four looks (OVERVIEW_SHIFT_EMPIRE_RATIO and the two after it), read with #126's sub-tabs at the default
  // sizes and at 1200 x 600, where Turkish Empire and the test language's Dominion move as at 1200 x 780
  { look: 'starbase-dominion', lang: 'fr', size: '1060x640', cards: OVERVIEW_SHIFT_LIMIT_CARDS, h: [241, 257], top: [121, 121], why: OVERVIEW_SHIFT_DOMINION_FORECAST },
  { look: 'starbase-dominion', lang: 'fr', size: '1060x640', cards: ['cost', 'efficiency'], h: [287.8, 287.8], top: [370, 386], why: OVERVIEW_SHIFT_DOMINION_FORECAST },
  { look: 'starbase-dominion', lang: 'fr', size: '1060x640', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [171, 171], top: [665.8, 681.8], why: OVERVIEW_SHIFT_DOMINION_FORECAST },
  { look: 'starbase-dominion', lang: 'pseudo', size: '1200x780', cards: OVERVIEW_SHIFT_LIMIT_CARDS, h: [236, 220], top: [121, 121], why: OVERVIEW_SHIFT_DOMINION_FORECAST },
  { look: 'starbase-dominion', lang: 'pseudo', size: '1200x780', cards: ['cost', 'efficiency'], h: [287.8, 287.8], top: [365, 349], why: OVERVIEW_SHIFT_DOMINION_FORECAST },
  { look: 'starbase-dominion', lang: 'pseudo', size: '1200x780', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [171, 171], top: [660.8, 644.8], why: OVERVIEW_SHIFT_DOMINION_FORECAST },
  { look: 'starbase-dominion', lang: 'pseudo', size: '1200x600', cards: OVERVIEW_SHIFT_LIMIT_CARDS, h: [236, 220], top: [121, 121], why: OVERVIEW_SHIFT_DOMINION_FORECAST },
  { look: 'starbase-dominion', lang: 'pseudo', size: '1200x600', cards: ['cost', 'efficiency'], h: [287.8, 287.8], top: [365, 349], why: OVERVIEW_SHIFT_DOMINION_FORECAST },
  { look: 'starbase-dominion', lang: 'pseudo', size: '1200x600', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [171, 171], top: [660.8, 644.8], why: OVERVIEW_SHIFT_DOMINION_FORECAST },
  { look: 'starbase-empire', lang: 'en', size: '720x480', cards: ['cost'], h: [505.6, 514.3], top: [811.1, 811.1], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'en', size: '720x480', cards: ['efficiency'], h: [239, 239], top: [1328.7, 1337.4], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'en', size: '720x480', cards: ['models'], h: [140, 140], top: [1579.7, 1588.4], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'en', size: '720x480', cards: ['surfaces'], h: [118, 118], top: [1731.7, 1740.4], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'en', size: '720x480', cards: ['burn'], h: [112, 112], top: [1861.7, 1870.4], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'es', size: '720x480', cards: ['cost'], h: [523.6, 532.3], top: [827.3, 827.3], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'es', size: '720x480', cards: ['efficiency'], h: [239, 239], top: [1362.9, 1371.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'es', size: '720x480', cards: ['models'], h: [140, 140], top: [1613.9, 1622.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'es', size: '720x480', cards: ['surfaces'], h: [118, 118], top: [1765.9, 1774.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'es', size: '720x480', cards: ['burn'], h: [112, 112], top: [1895.9, 1904.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'fr', size: '720x480', cards: ['cost'], h: [523.6, 532.3], top: [827.3, 827.3], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'fr', size: '720x480', cards: ['efficiency'], h: [239, 239], top: [1362.9, 1371.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'fr', size: '720x480', cards: ['models'], h: [140, 140], top: [1613.9, 1622.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'fr', size: '720x480', cards: ['surfaces'], h: [118, 118], top: [1765.9, 1774.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'fr', size: '720x480', cards: ['burn'], h: [112, 112], top: [1895.9, 1904.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'pseudo', size: '1060x640', cards: ['cost', 'efficiency'], h: [320.4, 329.1], top: [409.8, 409.8], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'pseudo', size: '1060x640', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [142, 142], top: [742.1, 750.8], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  // #158: the same moves in the test language, every card 29 px lower: its tabs fill their last row, so the data age has one of its own
  { look: 'starbase-empire', lang: 'pseudo', size: '720x480', cards: ['cost'], h: [523.6, 532.3], top: [856.3, 856.3], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'pseudo', size: '720x480', cards: ['efficiency'], h: [239, 239], top: [1391.9, 1400.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'pseudo', size: '720x480', cards: ['models'], h: [140, 140], top: [1642.9, 1651.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'pseudo', size: '720x480', cards: ['surfaces'], h: [118, 118], top: [1794.9, 1803.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'pseudo', size: '720x480', cards: ['burn'], h: [112, 112], top: [1924.9, 1933.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'tr', size: '1200x780', cards: ['cost', 'efficiency'], h: [275, 283.7], top: [302.8, 302.8], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'tr', size: '1200x780', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [142, 142], top: [589.8, 598.5], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'tr', size: '720x480', cards: ['cost'], h: [523.6, 532.3], top: [827.3, 827.3], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'tr', size: '720x480', cards: ['efficiency'], h: [239, 239], top: [1362.9, 1371.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'tr', size: '720x480', cards: ['models'], h: [140, 140], top: [1613.9, 1622.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'tr', size: '720x480', cards: ['surfaces'], h: [118, 118], top: [1765.9, 1774.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'tr', size: '720x480', cards: ['burn'], h: [112, 112], top: [1895.9, 1904.6], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'tr', size: '1200x600', cards: ['cost', 'efficiency'], h: [275, 283.7], top: [302.8, 302.8], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-empire', lang: 'tr', size: '1200x600', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [142, 142], top: [589.8, 598.5], why: OVERVIEW_SHIFT_EMPIRE_RATIO },
  { look: 'starbase-republic', lang: 'es', size: '1060x640', cards: ['cost', 'efficiency'], h: [308.1, 293.8], top: [334, 334], why: OVERVIEW_SHIFT_REPUBLIC_KEY },
  { look: 'starbase-republic', lang: 'es', size: '1060x640', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [168.2, 168.2], top: [652.1, 637.8], why: OVERVIEW_SHIFT_REPUBLIC_KEY },
  { look: 'starbase-republic', lang: 'fr', size: '1060x640', cards: ['cost', 'efficiency'], h: [308.1, 293.8], top: [381, 381], why: OVERVIEW_SHIFT_REPUBLIC_KEY },
  { look: 'starbase-republic', lang: 'fr', size: '1060x640', cards: OVERVIEW_SHIFT_LOWER_CARDS, h: [186.2, 186.2], top: [699.1, 684.8], why: OVERVIEW_SHIFT_REPUBLIC_KEY },
];

// #139: the notes of OVERVIEW_NOTE_LOOKS that still move to or from a line of their own when the reports land, each {look,
// lang, size, card, own: [held, landed], why}; any other such move fails.
const OVERVIEW_NOTE_FEDERATION = '#139, kept (Chris, B): Federation\'s waiting efficiency note (this month, the demo state\'s window) ' +
  'does not fit beside its title in the test language at 1060 x 640, and the landed one (this cycle) does; the card keeps its height';
const OVERVIEW_NOTE_KNOWN = [
  { look: 'starbase-federation', lang: 'pseudo', size: '1060x640', card: 'efficiency', own: [true, false], why: OVERVIEW_NOTE_FEDERATION },
];

/* The Overview in a look, at each size, read while its reports are held and again once they land: in OVERVIEW_NOTE_LOOKS no
 * card's note moves to or from a line of its own, and no card's height or top moves by more than 1 px but as
 * OVERVIEW_SHIFT_KNOWN names it (#117's review: a note that keeps its line but wraps when its report lands drops the cards
 * below it too). In Gates both are notes, not failures (its sheet is not #118's; the code at c07f51d already changed heights
 * there); the readings are kept (page_probe.json's shift). */
async function shiftOverviewLook(browser, server, lang, look) {
  for (const size of SIZES) {
    const where = `shift/${lang}/${look}/overview/${sizeName(size)}`;
    const routes = async (page) => {
      await page.route('**/api/analytics/**', async (r) => {
        await new Promise((resolve) => setTimeout(resolve, 5000));
        try { await r.continue(); } catch (e) { /* the page closed while the answer was held */ }
      });
    };
    const { context, page, errors } = await openPage(browser, server, look, 'overview', { size, routes, wait: false });
    try {
      await page.waitForFunction(() => document.querySelectorAll('#main .nm-grid > [data-card]').length > 0, null, { timeout: 30000 });
      await page.waitForTimeout(1500);
      const before = await page.evaluate(OVERVIEW_NOTES);
      const cost = before.cost ? before.cost.note : null;
      const landed = await page.waitForFunction((was) => {
        const meta = document.querySelector('#main .nm-grid > [data-card="cost"] > .nm-card-in > .nm-card-t > .nm-meta-t');
        return !!meta && meta.textContent !== was;
      }, cost, { timeout: 30000 }).then(() => true, () => false);
      await page.waitForTimeout(1500);
      const after = await page.evaluate(OVERVIEW_NOTES);
      result.shift[where] = { before, after, landed };
      if (!landed) { fail(`${where}: the cost card's note did not change when its report landed (still "${cost}")`); }
      for (const key of Object.keys(before)) {
        const was = before[key], now = after[key];
        if (!now) { fail(`${where}: the card ${key} went`); continue; }
        if (was.note !== null && was.own !== now.own) {
          const said = `${where}: ${key}'s note moves ${was.own ? 'up beside' : 'under'} its title when its report lands ("${was.note}" -> "${now.note}")`;
          const known = OVERVIEW_NOTE_KNOWN.some((k) => k.look === look && k.lang === lang && k.size === sizeName(size) &&
            k.card === key && k.own[0] === was.own && k.own[1] === now.own);
          if (OVERVIEW_NOTE_LOOKS.includes(look) && !known) { fail(said); } else { notes.push(said); }
        }
        if (Math.abs(was.h - now.h) > 1 || Math.abs(was.top - now.top) > 1) {
          const said = `${where}: ${key} ${was.h} -> ${now.h} px tall, its top ${was.top} -> ${now.top}, when its report lands`;
          const near = (pair, a, b) => Math.abs(pair[0] - a) <= 1 && Math.abs(pair[1] - b) <= 1;
          const known = OVERVIEW_SHIFT_KNOWN.some((k) => k.look === look && k.lang === lang && k.size === sizeName(size) &&
            k.cards.includes(key) && near(k.h, was.h, now.h) && near(k.top, was.top, now.top));
          if (OVERVIEW_NOTE_LOOKS.includes(look) && !known) { fail(said); } else { notes.push(said); }
        }
      }
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
}

// ── step cost: the Overview's cost card (#112) ───────────────────────────────────────────────────────────────────────

// The windows the cost card is read at: every 10 px from 1010 to 1200 px wide and 1017 (the first two-column page), 640 px
// tall; then the default window, the narrow one and 1400 x 900.
const COST_SIZES = (() => {
  const widths = [1017];
  for (let w = 1010; w <= 1200; w += 10) { widths.push(w); }
  return [...new Set(widths)].sort((a, b) => a - b).map((w) => [w, 640]).concat([[1200, 780], [720, 480], [1400, 900]]);
})();
const COST_LANGS = ['en', 'pseudo', 'fr', 'es', 'tr'];
const COST_RECORD_LANGS = ['en', 'pseudo', 'fr'];               // the record's languages
// The languages held to the record: English, and the pseudo-locale, whose words are en.json's (English's rule keeps them).
// French's words change as its catalog fills (#104): its readings are #112's rules' to judge, not the record's.
const COST_COMPARED = ['en', 'pseudo'];
const costModes = (lang) => (lang === 'en' ? ['shown', 'widest', 'beside', 'known'] : ['shown', 'widest', 'beside']);
// #112, stage b: the readings outside English that the record does not hold, judged by the rules alone: a made-up word in a
// tile's label and the plan's line, and the widest figure with COST_EXTRA more digits in the tiles
const COST_EXTRA_MODE = `widest+${CHECKS.COST_EXTRA}`;
const costJudged = (lang) => (lang === 'en' ? [] : ['word', COST_EXTRA_MODE]);
const costExpression = (mode) => (mode === COST_EXTRA_MODE ? `costStress(['widest', ${CHECKS.COST_EXTRA}])` : `costStress(['${mode}', 0])`);
const COST_SHOTS = ['1200x780', '1060x640', '720x480'];        // the windows the card is saved at with the widest figure
const RECORD_COST = opt('record-cost', '');
const COST_RECORD_FILE = path.join(REPO, 'tests', 'fixtures', 'cost_card_layout.json');
const COST_RECORD = !RECORD_COST && fs.existsSync(COST_RECORD_FILE) ? JSON.parse(fs.readFileSync(COST_RECORD_FILE, 'utf8')).views : null;
const COST_TOLERANCE = 0.15;      // px: grid and flex lay a row out in 1/64 px steps (#112's critic, finding 19)
const costMade = {};
// costStress() uses costCard() and COST_WIDEST beside it: the step evaluates the whole file, as the real-web-view tests do.
const CHECKS_SOURCE = fs.readFileSync(path.join(__dirname, 'page_checks.js'), 'utf8');
const costAsk = (page, expression) => page.evaluate('(function () {\n' + CHECKS_SOURCE + '\nreturn ' + expression + ';\n})()');

/* The fields of a costCard() reading that differ from the record's (numbers by more than COST_TOLERANCE px, anything else at
 * all), by path: each field the record has (a field a later reader adds is not the record's to hold). */
function costDiffers(got, want, at = '') {
  if (typeof want === 'number' && typeof got === 'number') { return Math.abs(got - want) > COST_TOLERANCE ? [at] : []; }
  if (want === null || got === null || typeof want !== 'object' || typeof got !== 'object' || Array.isArray(want) !== Array.isArray(got)) {
    return got === want ? [] : [at];
  }
  if (Array.isArray(want) && want.length !== got.length) { return [at]; }
  return Object.keys(want).flatMap((k) => (k in got ? costDiffers(got[k], want[k], at ? `${at}.${k}` : k) : [at ? `${at}.${k}` : k]));
}

/* Where the browser writes French's, Spanish's or Turkish's widest figure (a widest reading's writes: [at $99,949, at
 * $99,940,000] in fr-FR, es-ES and tr-TR) otherwise than COST_WIDEST has it, or null. Turkish's "$" may sit on either side. */
function costWidestProblem(writes) {
  for (const [lang, at] of [['fr', 0], ['es', 0], ['tr', 1]]) {
    const got = writes && writes[lang] ? writes[lang][at] : null;
    const want = CHECKS.COST_WIDEST[lang];
    if (got !== want && !(lang === 'tr' && got === '$' + want.replace(/\$$/, ''))) {
      return `the browser writes ${lang}'s widest figure ${JSON.stringify(got)} where COST_WIDEST has ${JSON.stringify(want)}: ` +
        'update COST_WIDEST and PAGE_MONEY and run the cost step again';
    }
  }
  return null;
}

/* #112, stage b: what is wrong with a cost card reading outside English, by the rules tests/test_server.py's cost_problems
 * holds too (its docstring names them), on the same cases (tests/fixtures/cost_judge_cases.json): a tile's figure or label
 * past its tile; anything past the cost column; side by side, the tiles' figures closer than their gap less 1 px; stacked
 * though they fit; (Nostromo) the plan block under the figure though it fits beside; the plan block closer than COST_CLEAR
 * to the big figure (beside it their texts, under it their own boxes); the card cutting its content or its lowest tile figure under 4 px from its edge. One problem each. */
const COST_CLEAR = 2;
const COST_JUDGE_CASES = path.join(REPO, 'tests', 'fixtures', 'cost_judge_cases.json');
function judgeCost(r, look) {
  if (!r) { return []; }
  const r1 = (v) => Math.round(v * 10) / 10;
  const problems = [];
  const [left, right] = r.costL;
  r.tiles.forEach((tile, i) => {
    for (const part of ['figure', 'label']) {
      const words = tile[part];
      if (!words || !words.rect) { continue; }
      const past = r1(words.rect[0] + words.rect[2] - tile.inner[1]);
      if (past > 0.5) { problems.push(`tile ${i + 1}'s ${part} runs ${past} px past its tile`); }
      if (words.sw > words.cw + 1) { problems.push(`tile ${i + 1}'s ${part} is wider than its box (${words.sw} > ${words.cw})`); }
    }
  });
  const boxes = [['the big figure', r.hero], ['the multiple', r.multiple], ["the plan's lines", r.plan]];
  r.tiles.forEach((tile, i) => { boxes.push([`tile ${i + 1}`, tile.box], [`tile ${i + 1}'s figure`, tile.figure && tile.figure.rect]); });
  for (const [what, rect] of boxes) {
    if (!rect) { continue; }
    const past = r1(Math.max(rect[0] + rect[2] - right, left - rect[0]));
    if (past > 0.5) { problems.push(`${what} runs ${past} px past the cost column`); }
  }
  const [first, second] = r.tiles.map((tile) => tile.figure && tile.figure.rect);
  if (!r.stacked && first && second) {
    const gap = r1(second[0] - (first[0] + first[2]));
    if (gap < r.colGap - 1) { problems.push(`the tiles' figures sit ${gap} px apart (their gap is ${r.colGap})`); }
  }
  if (r.stacked && r1(r.need) <= r1(r.room - 0.5)) {
    problems.push(`the tiles are stacked though they fit side by side (need ${r.need} of ${r.room})`);
  }
  const hero = r.hero;
  if (look === 'nostromo' && r.planUnder && hero && r.planMin !== null && r.planMin !== undefined) {
    const need = r1(hero[2] + 20 + r.planMin);
    if (need <= r1(right - left - 0.5)) { problems.push(`the plan block is under the figure though it fits beside it (need ${need} of ${r1(right - left)})`); }
  }
  const rects = [r.multiple, r.plan].filter(Boolean);
  if (r.planUnder && r.heroBox && r.planBox) {            // under the figure: their own boxes (cost_problems says why)
    const apart = r1(r.planBox[1] - (r.heroBox[1] + r.heroBox[3]));
    if (apart < COST_CLEAR) { problems.push(`the plan block sits ${apart} px from the big figure`); }
  } else if (hero && rects.length) {
    const x0 = Math.min(...rects.map((q) => q[0])), y0 = Math.min(...rects.map((q) => q[1]));
    const x1 = Math.max(...rects.map((q) => q[0] + q[2])), y1 = Math.max(...rects.map((q) => q[1] + q[3]));
    const apart = r1(Math.max(Math.max(x0 - (hero[0] + hero[2]), hero[0] - x1), Math.max(y0 - (hero[1] + hero[3]), hero[1] - y1)));
    if (apart < COST_CLEAR) { problems.push(`the plan block sits ${apart} px from the big figure`); }
  }
  if (r.clip !== null && r.clip !== undefined && r.clip > 0) { problems.push(`the card cuts ${r.clip} px of its content`); }
  if (r.bottom !== null && r.bottom !== undefined && r.bottom < 4) { problems.push(`the lowest tile figure is ${r.bottom} px from the card's edge`); }
  return problems;
}

/* A reading as its look draws the card, for judgeCost, whose rules are the first five looks' (and cost_problems'):
 * - in a look of CLIP_FRAMED (Overseer) whose inner box clips nothing, the card's edge is the frame it draws: the cut and the
 *   lowest figure's distance are read against it, and the inner box may be run past by its figures' glyph boxes only (#150);
 * - in Republic the big figure starts COST_HERO_OUT px left of its column, by design (starbase.css: .nm-hero > .nm-big.h,
 *   margin-left -2px, as its sheet sets the other big figures too), so exactly that much is taken off its left side. */
const COST_HERO_OUT = { 'starbase-republic': 2 };
function costAsDrawn(r, look) {
  if (!r) { return r; }
  const out = Object.assign({}, r);
  if (CLIP_FRAMED[LOOK[look].settings.theme_id] && r.framed && !r.framed.clips) {
    if (r.clip <= Math.ceil(r.framed.glyphs)) { out.clip = r.framed.over > 0.5 ? r.framed.over : 0; }
    out.bottom = r.framed.bottom;
  }
  const by = COST_HERO_OUT[look];
  if (by && r.hero && Math.abs(r.costL[0] - r.hero[0] - by) <= COST_TOLERANCE) { out.hero = [r.hero[0] + by, r.hero[1], r.hero[2] - by, r.hero[3]]; }
  return out;
}

// What the step found in the looks made after #112 when it first read them, left as it is and named here: only in these
// views, no further than by (px), and there in each of them, or the entry is to be taken off. In Republic, outside English,
// in windows 1017 to 1030 px wide, the widest big figure and the plan's lines beside it run up to 7.7 px past the cost
// column, into the 22 px between it and the chart, over nothing (#168).
const COST_KNOWN = [{ look: 'starbase-republic', modes: ['widest', COST_EXTRA_MODE], sizes: ['1017x640', '1020x640', '1030x640'], by: 7.7,
  what: /^(?:the big figure|the plan's lines) runs ([\d.]+) px past the cost column$/, why: '#168' }];
const costSeen = {};                    // a COST_KNOWN entry's why: the views it was seen in (the step's report)

/* A cost card reading outside English, or in English in a look the record does not hold, judged by the rules as its look draws
 * the card (costAsDrawn), less what COST_KNOWN names. */
function judgeCostView(at, key, reading, look, lang) {
  const [mode, size] = key.split('|');
  const known = lang === 'en' ? null : COST_KNOWN.find((k) => k.look === look && k.modes.includes(mode) && k.sizes.includes(size));
  const named = (why) => { const m = known && known.what.exec(why); return !!m && Number(m[1]) <= known.by; };
  const found = judgeCost(costAsDrawn(reading, look), look);
  found.filter((why) => !named(why)).forEach((why) => fail(`${at} ${key}: ${why}`));
  if (known && found.some(named)) { costSeen[known.why] = (costSeen[known.why] || 0) + 1; }
  if (known && reading && !found.some(named)) { fail(`${at} ${key}: a known fault is gone: take it off COST_KNOWN (${known.why})`); }
}

/* judgeCost's self-check, before any page opens: on every shared case it finds what cost_problems must find (each want's
 * words, one problem each, none where want is empty); the cases where it does not, or [] when it does. */
function costJudgeSelfCheck() {
  const cases = JSON.parse(fs.readFileSync(COST_JUDGE_CASES, 'utf8'));
  const wrong = [];
  for (const c of cases.cases) {
    const reading = JSON.parse(JSON.stringify(cases.base));
    for (const [where, value] of Object.entries(c.set)) {
      const keys = where.split('.');
      let node = reading;
      for (const key of keys.slice(0, -1)) { node = node[key]; }
      node[keys[keys.length - 1]] = value;
    }
    const got = judgeCost(reading, c.look);
    if (got.length !== c.want.length || c.want.some((words, i) => !got[i].includes(words))) { wrong.push(`${c.name}: ${JSON.stringify(got)}`); }
  }
  return wrong;
}

/* Whether a reading's tile figure runs past its tile's content box (0.5 px) or its own box (sw > cw + 1). */
const costTilePast = (r, i) => {
  const t = r.tiles[i];
  return !!t.figure.rect && (t.figure.rect[0] + t.figure.rect[2] > t.inner[1] + 0.5 || t.figure.sw > t.figure.cw + 1);
};

// #126: beside the sub-tabs' row the pseudo-locale's longer sentence takes a third line in Nostromo (the heading 54 px tall, 36
// before), so in the one window of COST_SIZES tall enough for the cards to share out the page's spare height the cost card is
// this much shorter than the record's (px), its tiles at its foot.
const COST_CARD_SHORTER = { 'nostromo|pseudo|1400x900': 9.9 };
function costRecorded(look, lang, key) {
  const want = COST_RECORD[`${look}|${lang}|${key}`];
  const by = COST_CARD_SHORTER[`${look}|${lang}|${key.split('|')[1]}`];
  if (!want || !by) { return want; }
  const up = (r) => (r ? [r[0], r[1] - by, r[2], r[3]] : r);
  const words = (w) => (w ? Object.assign({}, w, { rect: up(w.rect) }) : w);
  return Object.assign({}, want, { card: want.card - by,
    tiles: want.tiles.map((t) => Object.assign({}, t, { box: up(t.box), label: words(t.label), figure: words(t.figure) })) });
}

/* The Overview in a look at each of COST_SIZES: costStress() in each of its modes, then as shown again (the put-back
 * check); in the widest mode the browser's figures against COST_WIDEST; with --record-cost each reading is kept for the
 * record, otherwise English's and the pseudo-locale's are held to it. Prints where the widest figure runs past its tile. */
async function costLook(browser, server, lang, look) {
  const at = `cost/${lang}/${look}`;
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size: COST_SIZES[0] });
  const got = {};
  try {
    for (const size of COST_SIZES) {
      await resize(page, size);
      const name = sizeName(size);
      const first = await costAsk(page, "costStress(['shown', 0])");
      if (!first) { fail(`${at} ${name}: the cost card was not read`); continue; }
      got[`shown|${name}`] = first;
      for (const mode of costModes(lang).slice(1).concat(RECORD_COST ? [] : costJudged(lang))) {
        const r = await costAsk(page, costExpression(mode));
        got[`${mode}|${name}`] = r;
        const why = mode === 'widest' ? costWidestProblem(r && r.writes) : null;
        if (why) { fail(`${at} ${name}: ${why}`); }
      }
      if (COST_SHOTS.includes(name)) {
        fs.mkdirSync(path.join(OUT, 'cost'), { recursive: true });
        await costAsk(page, "costStress(['widest', 0, true])");
        try {
          await page.locator('#cost').screenshot({ path: path.join(OUT, 'cost', `${look}-${lang}-${name}.png`) });
        } finally {
          await costAsk(page, "costStress(['put-back'])");
        }
      }
      const again = await costAsk(page, "costStress(['shown', 0])");
      if (JSON.stringify(again) !== JSON.stringify(first)) {
        fail(`${at} ${name}: the card is not as it was once the figures are put back (${costDiffers(again, first).slice(0, 6).join(', ') || 'its fields'})`);
      }
    }
  } catch (e) {
    fail(`${at}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
  (result.cost = result.cost || {})[at] = got;
  Object.keys(got).forEach((key) => { costMade[`${look}|${lang}|${key}`] = got[key]; });
  const past = COST_SIZES.map(sizeName).filter((name) => got[`widest|${name}`] && costTilePast(got[`widest|${name}`], 0));
  const w = got['widest|1200x780'];
  console.log(`${at}: the widest figure ${w ? JSON.stringify(w.tiles[0].figure.text) : '?'} runs past its tile in ${past.length} of ` +
    `${COST_SIZES.length} windows${past.length ? ` (${past.join(' ')})` : ''}` +
    (w ? `; 1200x780: column ${Math.round((w.costL[1] - w.costL[0]) * 10) / 10} px, tiles ${w.tiles.map((t) => Math.round((t.inner[1] - t.inner[0]) * 10) / 10).join(' + ')}, ` +
      `need ${w.need} of ${w.room}` : ''));
  if (RECORD_COST) { return; }
  const held = !!COST_RECORD && Object.keys(COST_RECORD).some((key) => key.split('|')[0] === look);       // a look the record has
  if (lang === 'en' && !held) {
    // a look made after the record (#73, #81): English judged by the rules as shown and with the widest figure; its known
    // "$1000.0K", which runs past its tile in the record's looks too, is read and not judged
    for (const [key, reading] of Object.entries(got)) {
      if (key.split('|')[0] !== 'known') { judgeCostView(at, key, reading, look, lang); }
    }
  }
  if (lang !== 'en') {
    // #112, stage b: outside English every reading is judged by the rules; at the narrowest two-column window the extra
    // reading (a figure longer than any real one) must stack in every look, so each look's rule is seen to work
    for (const [key, reading] of Object.entries(got)) { judgeCostView(at, key, reading, look, lang); }
    const extra = got[`${COST_EXTRA_MODE}|1017x640`];
    if (COST_SIZES.some((size) => sizeName(size) === '1017x640') && !(extra && extra.stacked)) {
      fail(`${at}: the 1017 x 640 extra reading does not stack`);
    }
  }
  if (!COST_COMPARED.includes(lang)) { return; }
  if (!COST_RECORD) { fail(`${at}: no record to hold the card to (${COST_RECORD_FILE})`); return; }
  if (!held) { return; }
  for (const [key, reading] of Object.entries(got)) {
    const want = costRecorded(look, lang, key);
    // English: every view as the record has it. The pseudo-locale (whose words are English's): its shown views, and its
    // widest and beside views where the record shows them fitting (#112's rules find nothing in them); where the record's
    // figures ran past, the card makes room now and the rules judge it
    if (lang !== 'en' && (!want || (key.split('|')[0] !== 'shown' && judgeCost(want, look).length))) { continue; }
    const differs = want ? costDiffers(reading, want) : ['the view'];
    if (differs.length) { fail(`${at} ${key}: not the record's reading (${differs.slice(0, 6).join(', ')})`); }
  }
}

/* #112, stage b: the cost card's routed states. cost-widest: the state and the cost report agree on a $200 plan (Max 20x)
 * with a $19,980 cycle (a 99.9× multiple) and today and the week at $99,949 ($99,940,000 in Turkish), the report's saved
 * figure that much more again; cost-billing: the same with a billing day (15) and the state's own cycle window, the cost
 * report held until the card has been drawn waiting and 1 s more. */
const COST_ROUTED_SIZES = [[1200, 780], [1060, 640], [720, 480]];
const COST_BILLING_SIZES = [[1200, 780], [1060, 640]];
const COST_BILLING_LANGS = ['es', 'fr', 'tr'];
const COST_MOTION_LANGS = ['es', 'fr'];
const COST_CYCLE = 19980;
const costBig = (lang) => (lang === 'tr' ? 99940000 : 99949);
async function costRoutes(page, lang, billing) {
  const big = costBig(lang);
  let release = null;
  const held = billing ? new Promise((resolve) => { release = resolve; }) : null;
  const answer = async (r, change) => {
    try {
      const res = await r.fetch();
      if (res.status() !== 200) { return await r.fulfill({ response: res }); }
      const body = await res.json();
      change(body);
      return await r.fulfill({ response: res, body: JSON.stringify(body), headers: Object.assign({}, res.headers(), { etag: '' }) });
    } catch (e) {
      return undefined;                         // the page closed while the answer was on its way
    }
  };
  await page.route('**/api/state*', (r) => answer(r, (body) => {
    const s = body.state;
    s.plan = Object.assign({}, s.plan, { subscription_type: 'max', rate_limit_tier: 'default_claude_max_20x', name: 'Max 20x', monthly_price_usd: 200 });
    s.windows.month.totals.cost_usd = COST_CYCLE;
    s.windows.today.totals.cost_usd = big;
    s.windows.week.totals.cost_usd = big;
    if (billing) {
      body.settings = Object.assign({}, body.settings, { billing_day: 15 });
      s.windows.cycle = JSON.parse(JSON.stringify(s.windows.month));
    }
  }));
  await page.route('**/api/analytics/cost*', async (r) => {
    if (held) { await held; }
    return answer(r, (body) => {
      body.windows.cycle.cost_usd = COST_CYCLE;
      body.windows.cycle.nocache_cost_usd = COST_CYCLE + big;
      body.windows.today.cost_usd = big;
      body.windows.week.cost_usd = big;
      body.plan = Object.assign({}, body.plan, { subscription_type: 'max', name: 'Max 20x', price_usd: 200 });
      body.value.multiplier = 99.9;
    });
  });
  return () => { if (release) { release(); } };
}

// Before the page's own scripts: the cost card on every animation frame (consecutive equal frames counted, not repeated):
// waiting (data-state pending), stacked, the plan block under the figure, the card's height, the figures' texts and the plan
// block's lines (in the routed states they name Max 20x once the page has its state). With
// skipBoot the looks' openings count as played this session (motion.js's flags), so with motion the page enters at once.
const COST_WATCH = (skipBoot) => {
  if (skipBoot) {
    try { ['nm-boot-session', 'nc-boot-session', 'g-boot-session', 'sb-boot-session', 'ov-boot-session'].forEach((key) => window.sessionStorage.setItem(key, '1')); } catch (e) { /* none */ }
  }
  window.__costFrames = [];
  const tick = () => {
    const card = document.querySelector('#main #cost');
    const left = card && card.querySelector('.nm-cost-l');
    const hero = left && left.querySelector('.nm-hero > .nm-big.h');
    const tiles = left ? [...left.querySelectorAll('.nm-tiles > .nm-tile')] : [];
    if (hero && tiles.length === 2) {
      const plan = left.querySelector('.nm-hero > .nm-plan');
      const mult = plan && plan.querySelector('.nm-big.m');
      const t0 = tiles[0].getBoundingClientRect();
      const t1 = tiles[1].getBoundingClientRect();
      const hb = hero.getBoundingClientRect();
      const facts = plan && plan.querySelector('.nm-facts');
      const f = { pending: card.getAttribute('data-state') === 'pending', stacked: t1.top >= t0.bottom - 0.5, plan: facts ? facts.textContent : null,
        planUnder: plan ? plan.getBoundingClientRect().top >= hb.bottom - 0.5 : null, card: Math.round(card.getBoundingClientRect().height * 10) / 10,
        texts: [hero.textContent, mult ? mult.textContent : null].concat(tiles.map((t) => { const b = t.querySelector('.nm-big'); return b ? b.textContent : null; })) };
      const frames = window.__costFrames;
      const last = frames[frames.length - 1];
      const same = last && JSON.stringify(Object.assign({}, last, { n: 0 })) === JSON.stringify(Object.assign({}, f, { n: 0 }));
      if (same) { last.n += 1; } else if (frames.length < 4000) { f.n = 1; frames.push(f); }
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};

/* The frames of COST_WATCH from the first one whose figures show, or with from 'state' from the first one drawn with the
 * page's state in (its plan block names the routed plan, Max 20x: before the first state every look draws the card's
 * zeros, in every language, and no card can know the figures then): where stacked, the plan block's place or the card's
 * height (0.5 px) is not as the last frame has it, said once each. */
function costMoves(frames, from) {
  const start = frames.findIndex((f) => (from === 'state' ? /20x/i.test(f.plan || '') : !f.pending));
  if (start < 0) { return [from === 'state' ? 'the card was never drawn with the state in' : 'the figures never showed']; }
  const end = frames[frames.length - 1];
  const out = new Set();
  frames.slice(start).forEach((f) => {
    if (f.stacked !== end.stacked) { out.add(`the tiles ${f.stacked ? 'stacked' : 'side by side'} before they settle ${end.stacked ? 'stacked' : 'side by side'}`); }
    if (f.planUnder !== end.planUnder) { out.add(`the plan block ${f.planUnder ? 'under' : 'beside'} the figure before it settles ${end.planUnder ? 'under' : 'beside'}`); }
    if (Math.abs(f.card - end.card) > 0.5) { out.add(`the card ${f.card} px tall before it settles at ${end.card}`); }
  });
  return [...out];
}

/* cost-widest in a look and language, with reduced motion, at COST_ROUTED_SIZES: the first frame its figures show has the
 * texts that land (else the routed state is not self-consistent); then, outside English, costCard() judged by the rules;
 * and measure() on the Overview: an item inside the cost card's left column fails, another is said (outside #112, for a
 * ticket). The card is saved as <out>/cost/routed-<look>-<lang>-<size>.png. */
async function costRoutedLook(browser, server, lang, look) {
  for (const size of COST_ROUTED_SIZES) {
    const at = `cost/routed/${lang}/${look}/${sizeName(size)}`;
    const { context, page, errors } = await openPage(browser, server, look, 'overview', { size, wait: false, init: [COST_WATCH, false],
      routes: (p) => costRoutes(p, lang, false) });
    try {
      await settle(page, false);
      const frames = await page.evaluate(() => window.__costFrames);
      const shown = frames.filter((f) => !f.pending);
      const landed = shown.length ? JSON.stringify(shown[shown.length - 1].texts) : null;
      if (!shown.length || JSON.stringify(shown[0].texts) !== landed) {
        fail(`${at}: the routed state is not self-consistent (first shown ${shown.length ? JSON.stringify(shown[0].texts) : 'never'}, landed ${landed})`);
      }
      const reading = await costAsk(page, "costStress(['shown', 0])");
      if (lang !== 'en') { judgeCost(costAsDrawn(reading, look), look).forEach((why) => fail(`${at}: ${why}`)); }
      const over = (await page.evaluate(CHECKS.measure, LISTS)).over;
      over.filter((o) => o.at.includes('nm-cost-l')).forEach((o) => fail(`${at}: in the cost card: ${JSON.stringify(o)}`));
      const outside = over.filter((o) => !o.at.includes('nm-cost-l'));
      if (outside.length) { console.log(`${at}: outside #112, for a ticket: ${outside.map((o) => `${o.kind} ${o.at}`).join('; ')}`); }
      fs.mkdirSync(path.join(OUT, 'cost'), { recursive: true });
      await page.locator('#cost').screenshot({ path: path.join(OUT, 'cost', `routed-${look}-${lang}-${sizeName(size)}.png`) });
      (result.costRouted = result.costRouted || {})[at] = { reading, frames: frames.length, outside };
    } catch (e) {
      fail(`${at}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
}

// The jump of Empire's ratio row that Chris chose to keep (#139, answer B; OVERVIEW_SHIFT_EMPIRE_RATIO is the same row), here
// the other way round: the waiting row holds 12 large triangles, 25.73 px, and this state's 99.9x lands as 20 small ones,
// 17 px. Each view's card heights (px), waiting and landed (in French at 1200 x 780 the grid's row stays 282.8 px tall, so the
// card gives back .9 px only); it must be there.
const COST_MOVES_KNOWN = {
  'cost/billing/es/starbase-empire/1060x640': [321.9, 313.2],
  'cost/billing/fr/starbase-empire/1200x780': [283.7, 282.8],
  'cost/billing/tr/starbase-empire/1200x780': [283.7, 275],
  'cost/billing/tr/starbase-empire/1060x640': [332.7, 324],
};
const costMoveKnown = (at, why) => {
  const m = /^the card ([\d.]+) px tall before it settles at ([\d.]+)$/.exec(why);
  return !!m && !!COST_MOVES_KNOWN[at] && COST_MOVES_KNOWN[at].every((h, i) => Math.abs(Number(m[i + 1]) - h) <= 0.5);
};

/* The waiting card (cost-billing) and the entrance with motion (cost-widest): the card read on every animation frame, from
 * the first frame it is drawn with the page's state in (billing) or the first its figures show (motion) until it settles;
 * it fails where the tiles, the plan block's place or the card's height (0.5 px) change on the way, but for the jump of
 * COST_MOVES_KNOWN. */
async function costFramesLook(browser, server, lang, look, kind, size, motion) {
  const at = `cost/${kind}/${lang}/${look}/${sizeName(size)}${motion ? '/motion' : ''}`;
  let release = null;
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size, wait: false, reduced: !motion,
    init: [COST_WATCH, motion], routes: async (p) => { release = await costRoutes(p, lang, kind === 'billing'); } });
  try {
    if (kind === 'billing') {
      await page.waitForFunction(() => { const c = document.querySelector('#main #cost'); return !!c && c.getAttribute('data-state') === 'pending'; },
        null, { timeout: 30000 });
      await page.waitForTimeout(1000);
      release();
    }
    await page.waitForFunction(() => { const c = document.querySelector('#main #cost'); return !!c && c.getAttribute('data-state') !== 'pending'; },
      null, { timeout: 30000 });
    await settle(page, motion);
    const frames = await page.evaluate(() => window.__costFrames);
    const moves = costMoves(frames, kind === 'billing' ? 'state' : 'shown');
    moves.filter((why) => !costMoveKnown(at, why)).forEach((why) => fail(`${at}: ${why}`));
    if (COST_MOVES_KNOWN[at] && !moves.some((why) => costMoveKnown(at, why))) { fail(`${at}: a known jump is gone: take it off COST_MOVES_KNOWN (#139)`); }
    (result.costFrames = result.costFrames || {})[at] = frames;
  } catch (e) {
    fail(`${at}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

/* --record-cost: every look's cost card in English, the pseudo-locale and French, in each mode, at each of COST_SIZES. */
function writeCostRecord() {
  const file = path.resolve(RECORD_COST);
  if (fs.existsSync(file)) { fail(`--record-cost: ${file} exists; it is never made again`); return; }
  const keys = [];
  Object.keys(LOOK).forEach((look) => COST_RECORD_LANGS.forEach((lang) => costModes(lang).forEach((mode) => COST_SIZES.forEach((size) =>
    keys.push(`${look}|${lang}|${mode}|${sizeName(size)}`)))));
  const missing = keys.filter((key) => !costMade[key]);
  if (missing.length || failures.length) {
    fail(`--record-cost: ${file} not written: ${missing.length} views not read (every look in en, pseudo and fr is), ` +
      `${failures.length} failures`);
    return;
  }
  const about = 'The Overview\'s cost card as the dashboard laid it out before #112 (the code at 7b9aab7, a copy made with git ' +
    'archive), in headless Chromium at a device pixel ratio of 1 with reduced motion, by tests/browser/page_probe.js\'s cost step ' +
    'with --record-cost: the dev server\'s normal scenario (the plan Max 5x at $100 a month; at that moment English shows $11.84 ' +
    'today and $211 for the week), its clock and the page\'s held at ' + MOMENT + ', the page in UTC, every look, in English, the ' +
    'pseudo-locale and French, at ' +
    'each window of sizes (the page is 16 x 39 px smaller), in each mode of modes (views: look|lang|mode|WxH): ' +
    'costStress([mode, 0]) (tests/browser/page_checks.js, which names its modes and costCard()\'s fields). Never re-recorded.';
  const modes = Object.fromEntries(COST_RECORD_LANGS.map((lang) => [lang, costModes(lang)]));
  fs.writeFileSync(file, '{"_about": ' + JSON.stringify(about) + ',\n"sizes": ' + JSON.stringify(COST_SIZES.map(sizeName)) +
    ',\n"modes": ' + JSON.stringify(modes) + ',\n"views": {\n' + keys.map((key) => ' ' + JSON.stringify(key) + ': ' +
    JSON.stringify(costMade[key])).join(',\n') + '\n}}\n');
  console.log('cost record written: ' + file + ' (' + keys.length + ' views)');
}

// ── step header: the header's one row at every width, with every link word ───────────────────────────────────────────

// #158: the data age can be read at every width in every look: in the header, or in the health box's UPDATED row, which in a
// narrow window whose header has no room for the age stands at the end of the tabs (page_checks.js's navAge()). Held here: the
// row on one line inside its box, the box at the nav's right end and clear of every tab, in the tabs' last row where that has
// the room and on a row of its own where not.
function judgeNavAge(at, a) {
  if (a.lines !== 1 || a.past > 0.5) { fail(`${at}: the data age beside the tabs ("${a.text}") takes ${a.lines} lines and runs ${a.past} px past its box`); }
  if (Math.abs(a.end) > 1) { fail(`${at}: the data age ends ${a.end} px from the nav's right end`); }
  if (a.over > 0.5) { fail(`${at}: the data age covers a tab by ${a.over} px`); }
  if (a.shares !== (a.room >= a.w - 0.5)) {
    fail(`${at}: the data age ${a.shares ? 'shares the tabs\' last row' : 'has a row of its own'}, which has ${a.room} px for its ${a.w}`);
  }
}
// An age that grows (48 s, 48 min, 47 h) moves nothing: each look's box is as wide as the widest age in the app's four
// languages, so the row does not come and go under the page. (The test language's longer label may take more, and so may es-AR's
// and es-CO's longest ages, by up to 14 px: a region's own units are not run here.)
const NAV_AGES = [48e3, 48 * 60e3, 47 * 3600e3];
async function navAgeGrows(page, at) {
  const was = await page.evaluate(CHECKS.navAge);
  if (!was) { return; }
  for (const ms of NAV_AGES) {
    const said = await page.evaluate(() => document.querySelector('#health [data-updated]').textContent);
    await page.clock.setFixedTime(new Date(Date.parse(MOMENT) + ms));
    await page.waitForFunction((t) => document.querySelector('#health [data-updated]').textContent !== t, said, { timeout: 8000 });
    const now = await page.evaluate(CHECKS.navAge);
    if (!now || now.w !== was.w || now.nav !== was.nav || now.shares !== was.shares) {
      fail(`${at}: an age of "${now && now.text}" moves the nav: its box ${was.w} to ${now && now.w} px, the nav ${was.nav} to ${now && now.nav} px`);
    }
  }
  await page.clock.setFixedTime(new Date(MOMENT));
}
const HEADER_WIDTHS = [704, 744, 784, 801, 820, 840, 860, 880, 900, 920, 940, 960, 980, 1000, 1020, 1044, 1064, 1084, 1104, 1124, 1144, 1164, 1184];
// A 720 px window's page with Windows' text size at 125 and 150 % (the web view adds it to the display's scale; the window's
// smallest size follows the display's scale alone). What else has no room in a bar there was so before #158 and is not judged.
const NARROW_WIDTHS = [563, 469];
const NARROW_AT_TABS = ['nostromo', 'gates-dark', 'gates-light'].concat(STARBASE_LOOKS);
const LINK_STATES = ['live', 'loading', 'stale', 'offline', 'rate_limited', 'no_credentials', 'paused', 'lost'];
const LINK_DETAIL = { offline: DETAIL, rate_limited: 'Usage API rate limited', paused: 'Paused', loading: 'Loading usage',
  stale: 'The sign-in has expired. Claude Code renews it when you use it.' };

// #140: the usage guard's states the header step shows each link word in: off, as the dev server answers (its guard is off),
// and armed, the probe answering the page's state with the guard armed. Only Starbase's looks mark the guard in the header
// (app.js, renderGuardMark: #screen's data-guard and the guard's plate), so only they take both. #154: Empire, whose age keeps
// its place beside the hold's plate from 801 to 1000 px, also holding, its resume time HOLD_FOR ahead of the page's clock
// (HOLD 2H 14M); #159: and so all four, each with its own hold (Federation's red block, Republic's key, Dominion's plate).
const headerGuards = (look) => (STARBASE_LOOKS.includes(look) ? ['off', 'armed', 'holding'] : ['off']);
const HOLD_FOR = (2 * 60 + 14) * 60000;
// Which link words are written twice outside English: offline's in every look (#98's review), and every one where the bar has
// steps of its own for them: in Starbase's looks while the guard holds (#159) and in Overseer (#160)
const doubledWord = (look, guard, code) => code === 'offline' || guard === 'holding' || look.startsWith('overseer');

/* One reading of the header's row (page_checks.js's header()): the bar inside the window, Refresh inside it, nothing cut in
 * the bar, the brand's words clear of the right-hand group, the product's name on at most two lines (#159) and the link's
 * words on at most lines lines, inside the bar and inside the link's own box (#159: linkTall). */
function judgeHeaderRow(at, h, lines = 2) {
  const problem = (why) => fail(`${at}: ${why}`);
  // #150: Overseer's drawn metal (OVERSEER_DRAWN), as the widths step judges it since #145. The bar runs past the window
  // by its metal alone when every one of its elements' boxes and words stays inside it (parts) and it runs past by no
  // more than the furthest metal drawn by it or in it reaches (metal: the mud on its ledge, drawn out to the window's edges);
  // an element of the bar wider than its box by its own metal passes as in the widths step (drawnMetal: no further than its
  // reach, its words inside its box). Anything else is a cut, as in every look.
  if (h.sw > h.cw + 1) {
    if (h.metal !== null && h.parts !== null && h.parts <= 0.5 && h.sw - h.cw <= Math.max(0, h.metal) + 1) {
      result.headerDrawn['.nm-bar'] = (result.headerDrawn['.nm-bar'] || 0) + 1;
    } else {
      problem(`the bar runs ${h.sw - h.cw} px past the window ("${h.link}")` +
        (h.metal !== null ? ` (its parts ${h.parts} px past it, its drawn metal ${h.metal} px)` : ''));
    }
  }
  if (h.refresh !== null && h.refresh > h.vw + 0.5) { problem(`Refresh ends at ${h.refresh}, past the window's ${h.vw} ("${h.link}")`); }
  if (h.cut.length) { problem(`cut in the bar: ${h.cut.join(', ')}`); }
  for (const item of h.drawn || []) {
    // its words and its parts' boxes held together (a gauge has no words, only its dial), as the widths step holds words
    const inside = [item.words, item.parts].filter((v) => v !== null && v !== undefined);
    if (drawnMetal(Object.assign({}, item, { words: inside.length ? Math.max(...inside) : 0 }))) {
      result.headerDrawn[item.at] = (result.headerDrawn[item.at] || 0) + 1;
      continue;
    }
    const d = OVERSEER_DRAWN.find((x) => x.sel === item.drawn);
    problem(`cut in the bar: ${item.at} ${item.sw}>${item.cw} (its drawn metal reaches ${d ? d.reach : '?'} px; its words ${item.words} px ` +
      `and its parts ${item.parts} px past its box)`);
  }
  if (h.overlap !== null && h.overlap > 0.5) { problem(`the brand's words run ${h.overlap} px into the bar's right-hand group`); }
  if (h.nameLines > 2) { problem(`the product's name takes ${h.nameLines} lines beside "${h.link}"`); }
  if (h.lines > lines || !h.inBar) { problem(`the link's words take ${h.lines} lines${h.inBar ? '' : ', past the bar'} ("${h.link}")`); }
  if (h.linkTall !== null && h.linkTall > 0.5) { problem(`the link's ${h.lines} lines are ${h.linkTall} px taller than its own box ("${h.link}")`); }
}

async function headerLook(browser, server, lang, look) {
  for (const guard of headerGuards(look)) {
    for (const code of LINK_STATES) { await headerView(browser, server, lang, look, guard, code); }
  }
}

async function headerView(browser, server, lang, look, guard, code) {
  const flags = {};
  const armed = guard === 'armed';
  const guarded = guard !== 'off';
  const routes = async (page) => {
    await page.route('**/api/state*', async (r) => {
      try {
        if (flags.lost) { return await r.abort(); }
        const res = await r.fetch();
        if (res.status() !== 200 || ((code === 'live' || code === 'lost') && !guarded)) { return await r.fulfill({ response: res }); }
        const body = await res.json();
        if (guarded) {
          body.state.guard = Object.assign({}, body.state.guard || {}, { state: guard },
            guard === 'holding' ? { resume_at: new Date(Date.parse(MOMENT) + HOLD_FOR).toISOString() } : {});
        }
        if (code !== 'live' && code !== 'lost') {
          body.state.status = code;
          body.state.status_detail = LINK_DETAIL[code] || '';
        }
        return await r.fulfill({ response: res, body: JSON.stringify(body), headers: Object.assign({}, res.headers(), { etag: '' }) });
      } catch (e) {
        return undefined;                         // the page closed while the answer was on its way
      }
    });
  };
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size: SIZES[0], routes });
  const where = `header/${lang}/${look}/${guarded ? guard + '/' : ''}${code}`;
  try {
    if (code === 'lost') { await ROUTES['link-lost'].then(page, flags); }
    if (guarded && !(await page.evaluate((g) => !!document.querySelector(`#screen[data-guard="${g}"]`), guard))) {
      fail(`${where}: the guard is not ${guard} (#screen has no data-guard="${guard}")`);
    }
    const seen = [];
    // the link's words on two lines at most; #140 (Chris's call 3, A): with the guard armed in Dominion, where the name's wings
    // give way to them, on one, two only for the test language's longest words (the doubled words below keep two)
    const most = armed && look === 'starbase-dominion' && lang !== 'pseudo' ? 1 : 2;
    for (const width of HEADER_WIDTHS) {
      await page.setViewportSize({ width, height: 601 });
      await page.waitForTimeout(120);
      const h = await page.evaluate(CHECKS.header, HEADER_LISTS);
      seen.push([width, h.sw, h.refresh, h.ageShown, h.healthShown]);
      const at = `${where}/${width}`;
      judgeHeaderRow(at, h, most);
      // the data age readable somewhere: in the header, or in the health box's UPDATED row
      if (!h.ageShown && !h.healthShown) { fail(`${at}: the data age is in neither the header nor the health box`); }
      // #154, option B: beside the guard's plate Empire's age keeps the place it has with no guard, before Refresh
      if (look === 'starbase-empire' && guarded && h.ageShown && width <= 1000) {
        const [mark, age, refresh] = await page.evaluate(() => ['guard-mark', 'data-age', 'refresh'].map((id) => {
          const b = document.getElementById(id).getBoundingClientRect();
          return b.width ? [b.left, b.right] : null;
        }));
        if (mark && !(mark[1] <= age[0] + 0.5 && age[1] <= refresh[0] + 0.5)) {
          fail(`${at}: the data age (${age.map(Math.round).join(' to ')} px) is not between the guard's plate (${mark.map(Math.round).join(' to ')}) and Refresh (from ${Math.round(refresh[0])})`);
        }
      }
      const beside = await page.evaluate(CHECKS.navAge);
      if (beside) {
        judgeNavAge(at, beside);
        result.navAges[`${lang}/${look}`] = (result.navAges[`${lang}/${look}`] || 0) + 1;
        if (code === 'live' && guard === 'off' && lang !== 'pseudo' && (width === 704 || width === 1000)) { await navAgeGrows(page, at); }
      }
    }
    for (const width of NARROW_WIDTHS) {
      await page.setViewportSize({ width, height: 601 });
      await page.waitForTimeout(120);
      const h = await page.evaluate(CHECKS.header, HEADER_LISTS);
      const beside = await page.evaluate(CHECKS.navAge);
      seen.push([width, h.sw, h.refresh, h.ageShown, h.healthShown]);
      if (!h.ageShown && !h.healthShown) { fail(`${where}/${width}: the data age is in neither the header nor the health box`); }
      if (NARROW_AT_TABS.includes(look) && (h.ageShown || !beside)) { fail(`${where}/${width}: the data age is not at the end of the tabs, so it takes Refresh's room in the bar`); }
      if (beside) { judgeNavAge(`${where}/${width}`, beside); }
    }
    result.header[where] = seen;
    // outside English, the link's words far longer than any (doubledWord's, written twice): they wrap inside the bar, and the
    // bar holds its row at every width (#98's owner question 1: the status word wraps, never cut)
    if (lang !== 'en' && doubledWord(look, guard, code)) {
      await page.evaluate(`window.__probeHeader = ${CHECKS.header.toString()}`);
      for (const width of HEADER_WIDTHS) {
        await page.setViewportSize({ width, height: 601 });
        await page.waitForTimeout(80);
        const h = await page.evaluate((lists) => {
          const el = document.getElementById('uplink-text');
          const kept = el.textContent;
          el.textContent = kept + ' ' + kept;
          const got = window.__probeHeader(lists);
          el.textContent = kept;
          return got;
        }, HEADER_LISTS);
        judgeHeaderRow(`${where}/long words/${width}`, h);
      }
    }
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

// ── step tabs: each page's own tab, open, in every language (#155) ─────────────────────────────────────────────────────

// The sidebar's pages, each opened in turn so that its own tab is the open one; how far a tab's words, or what its look draws
// beside them, may reach past the tab's content box (0.5 px: Spanish Configuración ran 2 px past each side of Dominion's
// open Settings tab before its wings gave way, #155).
const TAB_PAGES = ['overview', 'limits', 'cost', 'efficiency', 'history', 'settings', 'about'];
const TAB_TOLERANCE = 0.5;

async function tabsLook(browser, server, lang, look) {
  for (const hash of TAB_PAGES) {
    const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0] });
    const where = `tabs/${lang}/${look}/${hash}`;
    try {
      for (const size of SIZES) {
        if (size !== SIZES[0]) { await resize(page, size); }
        const at = `${where}/${sizeName(size)}`;
        const tabs = await page.evaluate(CHECKS.navTabs);
        const open = tabs.filter((t) => t.on);
        if (open.length !== 1 || open[0].page !== hash) { fail(`${at}: the open tab is ${open.map((t) => t.page).join(', ') || 'none'}, not ${hash}'s`); }
        for (const t of tabs) {
          if (Math.max(...t.box, ...t.words) > TAB_TOLERANCE) {
            fail(`${at}: ${t.on ? 'the open' : 'a'} tab's words (${t.page}, "${t.text}") run past the tab: their element ${t.box[0]} px left, ` +
              `${t.box[1]} px right, their words ${t.words[0]} and ${t.words[1]} px`);
          }
        }
        result.tabs[at] = open.map((t) => ({ page: t.page, box: t.box, words: t.words, lines: t.lines }));
      }
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
}

// ── step clip: tests/test_server.py's clip test ──────────────────────────────────────────────────────────────────────

const CLIP_SIZES = [[1200, 780], [1200, 700], [1100, 780], [1060, 640]];
// #150: the looks whose card is edged by a frame the card draws, not by its inner box. Overseer's card (overseer.css: .nm-card,
// padding 8px 10px 9px, a 1 px border) draws its frame at its border; its inner box (.nm-card-in) has no padding and clips
// nothing (overflow visible), and the cost card's TODAY and 7 DAYS figures stand at its foot (.nm-tiles, margin-top auto).
// Measured at the four sizes (#150): nothing runs past the inner box but the figures' glyph boxes, 2 px taller than their
// 20 px line boxes, which the inner box's scroll height counts ("cut 2"); their ink ends 1 px above its foot, and the frame
// is 9 px further down ("touch 0" read against the inner box). So in these looks the step reads both against the frame:
// a card cuts its content off when what it holds (its inner box's scroll height) runs past the frame's inside edge, and the
// figures keep 4 px from it, as every other look's from its inner box, which there is its clipping frame. And it lets the
// inner box be run past by no more than was measured: the glyph boxes of figures whose own boxes end inside it (framed.glyphs,
// how far those glyph boxes run past its foot, in the scroll height's whole px); anything else past it, in any card, is a cut
// as in every look, though the frame is still 9 px below.
const CLIP_FRAMED = {
  overseer: "the card's frame is its 1 px border, 9 px below its inner box, which clips nothing (overflow visible)",
};
const CLIP = () => {
  const cards = [...document.querySelectorAll('.nm-grid > .nm-card')].map((card) => {
    const inner = card.querySelector('.nm-card-in');
    const tile = card.querySelector('.nm-tile .nm-big');
    const ib = inner.getBoundingClientRect();
    const cb = card.getBoundingClientRect();
    const cs = getComputedStyle(card);
    // the frame's inside edge at the card's foot (its padding box), and the foot of what the inner box holds (its scroll height)
    const frame = cb.bottom - parseFloat(cs.borderBottomWidth);
    const held = ib.top + inner.clientTop + inner.scrollHeight;
    // how far the glyph boxes of the figures whose own boxes end inside the inner box run past its foot (0 when none do)
    const foot = ib.top + inner.clientTop + inner.clientHeight;
    let glyphs = 0;
    for (const big of card.querySelectorAll('.nm-tile .nm-big')) {
      if (big.getBoundingClientRect().bottom > foot + 0.5) { continue; }
      const range = document.createRange();
      range.selectNodeContents(big);
      for (const r of range.getClientRects()) { glyphs = Math.max(glyphs, r.bottom - foot); }
    }
    return { name: card.id || card.getAttribute('data-limit') || card.getAttribute('data-card') || '?', over: inner.scrollHeight - inner.clientHeight,
      tiles: tile ? +(ib.bottom - tile.getBoundingClientRect().bottom).toFixed(2) : null,
      framed: { over: +(held - frame).toFixed(2), tiles: tile ? +(frame - tile.getBoundingClientRect().bottom).toFixed(2) : null,
        glyphs: +glyphs.toFixed(2), clips: getComputedStyle(inner).overflowY !== 'visible' } };
  });
  const plan = [...document.querySelectorAll('#cost .nm-plan .nm-facts > span')].map((span) => span.textContent);   // the lines, not the name's own span
  // the plan block's two lines as the page's catalog writes them, for the cost card's plan and price; the price as the
  // page's formats write it (app.js' fmtPlanPrice: "$100" in English, "100 $" with a no-break space in fr-FR and es-ES)
  const cat = window.MonitorI18n || {};
  const text = (key) => (cat.strings && cat.strings[key] !== undefined ? cat.strings[key] : (cat.fallback || {})[key]);
  const fmt = window.MonitorFormats.active();
  const price = fmt.english ? '$' + fmt.number(100) : fmt.usd(100, { digits: 0 });
  return { vw: innerWidth, cards, plan, price, want: [text('overview.cost.your_plan'), text('overview.cost.plan_price')] };
};

/* The clip step's cards (CLIP) in one view: none cuts its content off, and the cost card's figures keep 4 px from its edge: its
 * inner box, or in a look of CLIP_FRAMED (framed: its reason) the frame the card draws, wherever the inner box clips nothing
 * (one that clips is the edge, as in every other look), and there its inner box run past by no more than the glyph boxes of
 * the figures inside it (framed.glyphs, to the scroll height's whole px: what #150 measured). */
function judgeClip(where, m, framed) {
  const byFrame = (c) => !!framed && !c.framed.clips;
  const read = (c) => (byFrame(c) ? c.framed : c);
  const pastGlyphs = (c) => c.over > Math.ceil(c.framed.glyphs || 0);
  const cut = m.cards.filter((c) => (byFrame(c) ? c.framed.over > 0.5 || pastGlyphs(c) : c.over > 0));
  if (cut.length) {
    fail(`${where}: cards cut their content off: ${JSON.stringify(cut.map((c) => (byFrame(c) && c.framed.over <= 0.5
      ? [c.name, c.over, `past its inner box by more than its figures' glyph boxes (${c.framed.glyphs || 0})`] : [c.name, read(c).over])))}` +
      (framed ? ` (read against the frame where the inner box clips nothing: ${framed})` : ''));
  }
  const cost = m.cards.find((c) => c.name === 'cost');
  const tiles = cost ? read(cost).tiles : null;
  if (tiles === null || tiles < 4) { fail(`${where}: the tile numerals touch the card edge (${tiles})` + (framed ? ` (${framed})` : '')); }
  for (const c of m.cards.filter((x) => byFrame(x) && x.over > 0)) { result.clipDrawn[c.name] = (result.clipDrawn[c.name] || 0) + 1; }
}

async function clipLook(browser, server, lang, look) {
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size: CLIP_SIZES[0] });
  try {
    await page.waitForFunction(() => !!document.querySelector('#cost .nm-tile') && document.querySelectorAll('#cost .nm-plan .nm-facts > span').length >= 2,
      null, { timeout: 20000 });
    const framed = CLIP_FRAMED[LOOK[look].settings.theme_id];
    for (const size of CLIP_SIZES) {
      await resize(page, size);
      const where = `clip/${lang}/${look}/${sizeName(size)}`;
      const m = await page.evaluate(CLIP);
      result.clip[where] = m;
      if (m.vw <= 1000) { fail(`${where}: the page is in the one column layout`); }
      judgeClip(where, m, framed);
      const want = [m.want[0], m.want[1].replace('{plan}', 'MAX 5X').replace('{price}', m.price)].map((s) => s.toUpperCase());
      if (JSON.stringify(m.plan.map((s) => s.toUpperCase())) !== JSON.stringify(want)) { fail(`${where}: plan lines ${JSON.stringify(m.plan)} (want ${JSON.stringify(want)})`); }
    }
  } catch (e) {
    fail(`clip/${lang}/${look}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`clip/${lang}/${look}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

// ── step caps: the capitals that come from the stylesheets ───────────────────────────────────────────────────────────

const squash = (s) => String(s).replace(/\s+/g, ' ').trim();

function judgeCaps(where, look, items) {
  const caps = LOOK[look].caps;
  let seen = 0;
  for (const it of items) {
    if (it.hidden) { continue; }
    seen++;
    // compared without white space: innerText puts a line break between the blocks an element holds, textContent nothing
    const stored = it.stored.replace(/\s+/g, '');
    const shown = it.shown.replace(/\s+/g, '');
    if (caps && (LOOK[look].ownCase || []).includes(it.sel)) {
      if (it.tt !== 'none' || shown !== stored) { fail(`${where}: ${it.sel} "${squash(it.stored)}" is not in its own case (text-transform ${it.tt}, shows "${squash(it.shown)}")`); }
    } else if (caps) {
      if (it.tt !== 'uppercase') { fail(`${where}: ${it.sel} "${squash(it.stored)}" has text-transform ${it.tt}`); }
      if (shown !== stored.toUpperCase()) { fail(`${where}: ${it.sel} shows "${squash(it.shown)}" (want "${squash(it.stored).toUpperCase()}")`); }
    } else {
      if (it.tt !== 'none') { fail(`${where}: ${it.sel} "${squash(it.stored)}" has text-transform ${it.tt} in Gates`); }
      if (shown !== stored) { fail(`${where}: ${it.sel} shows "${squash(it.shown)}", stores "${squash(it.stored)}"`); }
    }
  }
  return seen;
}

/* The export card's lines written into #export-status (#99): each stored as the catalog words it, which is the record's
 * natural English (Gates' text of its case ends with it: critic 19, so a line stored in capitals fails in every look), shown
 * in capitals in Nostromo, Night City and Edgerun and as stored in Gates. */
function judgeExportLines(where, look, lines, said) {
  if (!said || said.length !== lines.length) { fail(`${where}: ${said ? said.length : 0} of ${lines.length} export lines read`); return; }
  lines.forEach((line, i) => {
    const got = said[i];
    const view = STATS_RECORD.views[line.case + '|gates-dark|history'];
    const gates = view && view['card:export'] ? STATS_RECORD.strings[view['card:export'][0]] : null;
    if (gates === null) { fail(`${where}: the statistics record has no Gates view of ${line.case}`); return; }
    if (got.stored !== line.text) { fail(`${where}/${line.case}: stores "${got.stored}" (want "${line.text}")`); }
    if (!gates.endsWith(line.text)) { fail(`${where}/${line.case}: "${line.text}" is not the record's natural English (Gates: "...${gates.slice(-60)}")`); }
    const want = LOOK[look].caps ? line.text.toUpperCase() : line.text;
    if (squash(got.shown) !== squash(want)) { fail(`${where}/${line.case}: shows "${squash(got.shown)}" (want "${squash(want)}")`); }
  });
}

async function capsLook(browser, server, look) {
  for (const hash of ALL_PAGES) {
    const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0] });
    const where = `caps/${look}/${hash}`;
    const stats = STATS_PAGES.includes(hash);
    try {
      const sels = CHECKS.CSS_CAPS.filter(([, p]) => p === '*' || p === hash).map(([s]) => s);
      const found = await page.evaluate(CHECKS.readCaps, sels);
      found.forEach((items, i) => {
        // (CAPS_STATE_BOUND: what a page draws only in some states; the statistics pages draw no tag, and a window not open
        // or a list with nothing in it only in their own states)
        if (!items.length && !new RegExp(CHECKS.CAPS_STATE_BOUND).test(sels[i]) && !(stats && new RegExp(CHECKS.CAPS_STATE_BOUND_STATS).test(sels[i]))) {
          fail(`${where}: no ${sels[i]} on the page`);
        }
      });
      const seen = judgeCaps(where, look, found.flat());
      // the regions that do not hang on the clock's zone (the header, the sidebar, the heading) against the record's live
      // view, on the update demo's live page, as tests/test_server.py's capitals test reads them in WebView2 (the statistics
      // pages: their top parts against the statistics record's)
      const record = stats ? STATS_RECORD : RECORD;
      const got = await page.evaluate(CHECKS.regions, [hash, !stats, null]);
      const want = record.views['live|' + look + '|' + hash] || (unrecorded(where, look, stats ? 'the statistics record' : 'the record') ? {} : null);
      if (!want) { fail(`${where}: the record has no live view`); }
      Object.keys(want || {}).filter((name) => /^(chrome|top):/.test(name)).forEach((name) => {
        const text = record.strings[want[name][0]];
        const attrs = record.strings[want[name][1]];
        if (!got[name]) { fail(`${where}: no region ${name}`); return; }
        if (got[name].text !== text || JSON.stringify(got[name].attrs) !== attrs) {
          fail(`${where}: ${name} shows ${JSON.stringify(got[name].text).slice(0, 300)}, the record ${JSON.stringify(text).slice(0, 300)}`);
        }
      });
      if (hash === 'history') {
        const lines = await page.evaluate(CHECKS.exportLines, CHECKS.EXPORT_LINES);
        const said = await page.evaluate(CHECKS.writeLines, ['#export-status', lines.map((l) => l.text)]);
        judgeExportLines(where + '/export line', look, lines, said);
      }
      result.caps[where] = { seen, items: found.flat() };
      // a page heading's sentence: in capitals in Nostromo only; the others as written
      const sub = await page.evaluate(() => { const s = document.querySelector('.nm-sub'); return s ? [s.innerText, s.textContent] : null; });
      if (sub && look === 'nostromo' && squash(sub[0]) !== squash(sub[1]).toUpperCase()) { fail(`${where}: the heading's sentence is not in capitals`); }
      if (sub && look !== 'nostromo' && squash(sub[0]) !== squash(sub[1])) { fail(`${where}: the heading's sentence is re-cased ("${squash(sub[0])}")`); }
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
}

// ── step caps, in the states the normal scenario does not draw ──────────────────────────────────────────────────────

const CAPS_CASES = ['status-stale', 'status-offline', 'status-rate-limited', 'status-paused', 'reports-stale', 'cost-failed-billing-day',
  'reports-501', 'verdicts-limited-ahead', 'verdicts-at-risk-on-pace', 'verdicts-idle-unknown', 'verdicts-unknown-behind',
  'chips-unused-on-pace-ahead', 'chips-no-clock-ahead', 'velocity-idle', 'velocity-slow', 'velocity-fast', 'velocity-very-fast'];
// #99: the statistics record's cases whose words the live page does not draw (a window not open, LAST ERROR, the
// no-activity page, a failed report, unpriced models, usage credits), each on its pages.
const STATS_CAPS_CASES = [['windows-closed-and-open', ['cost']], ['ingest-error', ['efficiency']], ['no-activity', ['cost', 'efficiency', 'history']],
  ['reports-503-busy', ['cost', 'efficiency', 'history']], ['unpriced', ['cost', 'efficiency']], ['credits-on', ['cost']]];
let WORLDS = null;
/* Each case's world as tests/page_words.js builds it (what its small server answers, and its steps). */
function worlds() {
  if (!WORLDS) {
    const names = [...new Set([...CAPS_CASES, ...STATS_CAPS_CASES.map(([name]) => name), ...FORMS_ALL.map((name) => 'forms:' + name)])];
    const run = spawnSync(process.execPath, [path.join(REPO, 'tests', 'page_words.js'), path.join(REPO, 'usage_monitor', 'webui'), '--worlds',
      names.join(',')], { cwd: REPO, env: Object.assign({}, process.env, { TZ: 'UTC' }), encoding: 'utf8', windowsHide: true,
      maxBuffer: 256 * 1024 * 1024 });
    if (run.status !== 0) { throw new Error('page_words.js --worlds: ' + run.stderr); }
    WORLDS = JSON.parse(run.stdout);
  }
  return WORLDS;
}

/* Answers a route as the case's world has it: undefined (the report as the inputs have it), "hang", "fail" or {status, body}. */
function answerWith(r, spec, body) {
  if (spec === 'hang') { return undefined; }
  if (spec === 'fail') { return r.abort(); }
  if (spec && spec.status) {
    return r.fulfill({ status: spec.status, contentType: 'application/json', body: spec.body === null || spec.body === undefined ? '' : JSON.stringify(spec.body) });
  }
  return r.fulfill({ status: 200, contentType: 'application/json', headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify(body) });
}

/* A statistics page's region as the browser draws it against the statistics record's (#99): equal; or equal outside its
 * charts, each chart's text a part of its own (regions() with its parts), where the browser's measured widths may cut, keep
 * or leave out a label the small DOM did not (a note: English's charts in the browser are held by the charts step's
 * record). Its attributes equal. */
function judgeStatsRegion(where, name, got, text, attrs) {
  if (!got) { fail(`${where}: no region ${name}`); return; }
  if (JSON.stringify(got.attrs) !== attrs) { fail(`${where}: ${name}'s attributes ${JSON.stringify(got.attrs).slice(0, 300)}, the record ${attrs.slice(0, 300)}`); }
  if (got.text === text) { return; }
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const charts = got.parts.filter((p) => typeof p !== 'string');
  const m = charts.length ? new RegExp('^' + got.parts.map((p) => (typeof p === 'string' ? esc(p) : '([\\s\\S]*?)')).join('') + '$').exec(text) : null;
  if (!m) {
    fail(`${where}: ${name} shows ${JSON.stringify(got.text).slice(0, 400)}, the record ${JSON.stringify(text).slice(0, 400)}`);
    return;
  }
  charts.forEach((c, k) => {
    if (c.chart !== m[k + 1]) { notes.push(`${where}: ${name}: a chart draws "${c.chart.slice(0, 120)}" where the small DOM drew "${m[k + 1].slice(0, 120)}"`); }
  });
}

/* The statistics pages in the states the live page does not draw (#99), English, every look: the capitals from the
 * stylesheets (CSS_CAPS) and every region against the statistics record's view of the case. */
async function capsStatsStatesLook(browser, server, look) {
  const all = worlds();
  for (const [name, casePages] of STATS_CAPS_CASES) {
    for (const hash of casePages.filter((p) => STATS_PAGES.includes(p))) {
      const w = JSON.parse(JSON.stringify(all[name]));
      const answers = JSON.parse(JSON.stringify(w.answers));
      const flags = { state: w.stateAnswer };
      const routes = async (page) => {
        await page.route('**/api/state*', async (r) => {
          try {
            if (flags.state) { return await answerWith(r, flags.state, null); }
            const res = await r.fetch();
            if (res.status() !== 200) { return await r.fulfill({ response: res }); }
            const live = await res.json();
            const body = JSON.parse(JSON.stringify(w.state));
            body.theme = live.theme;
            Object.assign(body.settings, { theme_id: live.settings.theme_id, theme_variant: live.settings.theme_variant, theme_mode: live.settings.theme_mode });
            return await r.fulfill({ status: 200, contentType: 'application/json', headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify(body) });
          } catch (e) {
            return undefined;                       // the page closed while the answer was on its way
          }
        });
        await page.route('**/api/analytics/**', (r) => {
          const report = new URL(r.request().url()).pathname.split('/').pop();
          return w.reports[report] ? answerWith(r, answers[report], w.reports[report]) : r.continue();
        });
      };
      const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0], routes, clock: w.now });
      const where = `caps/${look}/${name}/${hash}`;
      try {
        for (const s of w.steps) {
          if (s.state !== undefined) { flags.state = s.state; }
          if (s.reports !== undefined) { Object.keys(w.reports).forEach((k) => { answers[k] = s.reports; }); }
        }
        await settle(page, false);
        const sels = CHECKS.CSS_CAPS.filter(([, p]) => p === '*' || p === hash).map(([sel]) => sel);
        const found = await page.evaluate(CHECKS.readCaps, sels);
        const seen = judgeCaps(where, look, found.flat());
        const want = STATS_RECORD.views[name + '|' + look + '|' + hash];
        if (!want) { if (!unrecorded(where, look, 'the statistics record')) { fail(`${where}: the statistics record has no view of it`); } } else {
          const got = await page.evaluate(CHECKS.regions, [hash, false, '*', true]);
          for (const region of Object.keys(want)) {
            judgeStatsRegion(where, region, got[region], STATS_RECORD.strings[want[region][0]], STATS_RECORD.strings[want[region][1]]);
          }
          const extra = Object.keys(got).filter((n) => !want[n]);
          if (extra.length) { fail(`${where}: regions the record does not have: ${extra}`); }
        }
        result.caps[where] = { seen, items: found.flat().length };
      } catch (e) {
        fail(`${where}: ${String(e).split('\n')[0]}`);
      }
      if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
      await context.close();
    }
  }
}

async function capsStatesLook(browser, server, look) {
  const all = worlds();
  for (const name of CAPS_CASES) {
    const w = JSON.parse(JSON.stringify(all[name]));
    const pages = w.pages.filter((p) => PAGES.includes(p));
    for (const [i, hash] of pages.entries()) {
      const answers = JSON.parse(JSON.stringify(w.answers));
      const flags = { state: w.stateAnswer };
      const routes = async (page) => {
        await page.route('**/api/state*', async (r) => {
          try {
            if (flags.state) { return await answerWith(r, flags.state, null); }
            const res = await r.fetch();
            if (res.status() !== 200) { return await r.fulfill({ response: res }); }
            const live = await res.json();
            const body = JSON.parse(JSON.stringify(w.state));
            body.theme = live.theme;
            Object.assign(body.settings, { theme_id: live.settings.theme_id, theme_variant: live.settings.theme_variant, theme_mode: live.settings.theme_mode });
            return await r.fulfill({ status: 200, contentType: 'application/json', headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify(body) });
          } catch (e) {
            return undefined;                       // the page closed while the answer was on its way
          }
        });
        await page.route('**/api/analytics/**', (r) => {
          const report = new URL(r.request().url()).pathname.split('/').pop();
          return w.reports[report] ? answerWith(r, answers[report], w.reports[report]) : r.continue();
        });
      };
      const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0], routes, clock: w.now });
      const where = `caps/${look}/${name}/${hash}`;
      try {
        for (const s of w.steps) {
          if (s.state !== undefined) { flags.state = s.state; }
          if (s.reports !== undefined) { Object.keys(w.reports).forEach((k) => { answers[k] = s.reports; }); }
          if (s.advance) {
            // the page's timers run on: its clock moves on and its next polls ask again
            await page.clock.setFixedTime(new Date(Date.parse(w.now) + s.advance));
            await page.waitForTimeout(4500);
          }
        }
        await settle(page, false);
        const want = RECORD.views[name + '|' + look + '|' + hash] || (unrecorded(where, look, 'the record') ? {} : null);
        if (!want) { throw new Error('the record has no view of it'); }
        const banner = Object.keys(want).some((r) => /^top:(status|stale|problem)$/.test(r));
        const sels = CHECKS.CSS_CAPS.filter(([, p]) => p === '*' || p === hash).map(([sel]) => sel);
        const found = await page.evaluate(CHECKS.readCaps, sels);
        found.forEach((items, k) => {
          if (sels[k] === '#main .nm-msg > b' && banner && !items.length) { fail(`${where}: no banner heading (${sels[k]})`); }
        });
        const seen = judgeCaps(where, look, found.flat());
        const got = await page.evaluate(CHECKS.regions, [hash, i === 0, KEPT_CARDS[hash] || null]);
        for (const region of Object.keys(want)) {
          const text = RECORD.strings[want[region][0]];
          const attrs = RECORD.strings[want[region][1]];
          if (!got[region]) { fail(`${where}: no region ${region}`); continue; }
          const axis = region === 'card:cost' && text.startsWith(got[region].text) && /^[A-Z][A-Za-z]{2} \d{1,2}$/.test(text.slice(got[region].text.length));
          if (axis) {
            notes.push(`${where}: ${region}: the daily chart's axis leaves out "${text.slice(got[region].text.length)}" at this width`);
          } else if (got[region].text !== text) {
            fail(`${where}: ${region} shows ${JSON.stringify(got[region].text).slice(0, 300)}, the record ${JSON.stringify(text).slice(0, 300)}`);
          }
          if (JSON.stringify(got[region].attrs) !== attrs) { fail(`${where}: ${region}'s attributes ${JSON.stringify(got[region].attrs).slice(0, 300)}, the record ${attrs.slice(0, 300)}`); }
        }
        result.caps[where] = { seen, banner, items: found.flat().length };
      } catch (e) {
        fail(`${where}: ${String(e).split('\n')[0]}`);
      }
      if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
      await context.close();
    }
  }
}

// ── step record: the page against the page-words record, in a real browser ──────────────────────────────────────────

const RECORD = JSON.parse(fs.readFileSync(path.join(REPO, 'tests', 'fixtures', 'page_words_english.json'), 'utf8'));
// The statistics pages' English as 12245c9 drew it (#99), every card (none on a copy of the code from before it)
const STATS_RECORD_FILE = path.join(REPO, 'tests', 'fixtures', 'page_words_english_stats.json');
const STATS_RECORD = fs.existsSync(STATS_RECORD_FILE) ? JSON.parse(fs.readFileSync(STATS_RECORD_FILE, 'utf8')) : { views: {}, strings: [] };
const INPUTS = JSON.parse(fs.readFileSync(path.join(REPO, 'tests', 'fixtures', 'page_words_inputs.json'), 'utf8'));
const RECORD_PAGES = ['overview', 'limits', 'cost', 'efficiency', 'history', 'settings', 'about'];
const KEPT_CARDS = { overview: '*', limits: '*', cost: ['value', 'credits'], efficiency: ['pipeline'] };

async function recordLook(browser, server, look) {
  const routes = async (page) => {
    await page.route('**/api/state*', async (r) => {
      try {
        const res = await r.fetch();
        if (res.status() !== 200) { return await r.fulfill({ response: res }); }
        const live = await res.json();
        const body = JSON.parse(JSON.stringify(INPUTS.state));
        body.theme = live.theme;
        Object.assign(body.settings, { theme_id: live.settings.theme_id, theme_variant: live.settings.theme_variant, theme_mode: live.settings.theme_mode });
        return await r.fulfill({ status: 200, contentType: 'application/json', headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify(body) });
      } catch (e) {
        return undefined;                         // the page closed while the answer was on its way
      }
    });
    await page.route('**/api/analytics/**', (r) => {
      const name = new URL(r.request().url()).pathname.split('/').pop();
      return INPUTS[name] ? r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(INPUTS[name]) }) : r.continue();
    });
  };
  for (const [i, hash] of (PAGES.length ? RECORD_PAGES : []).entries()) {        // #98's record (not on a --pages run without its pages)
    const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0], routes, clock: INPUTS.now });
    const where = `record/${look}/${hash}`;
    try {
      if (hash === 'settings' || hash === 'about') { await page.waitForTimeout(1200); }
      const got = await page.evaluate(CHECKS.regions, [hash, i === 0, KEPT_CARDS[hash] || null]);
      const want = RECORD.views['live|' + look + '|' + hash];
      if (!want) { if (!unrecorded(where, look, 'the record')) { fail(`${where}: the record has no live view`); } } else {
        for (const name of Object.keys(want)) {
          const text = RECORD.strings[want[name][0]];
          const attrs = RECORD.strings[want[name][1]];
          if (!got[name]) { fail(`${where}: no region ${name}`); continue; }
          // the daily chart draws as many date labels on its axis as its drawn width has room for (charts.js), and the small
          // DOM's width is not a browser's: a label the record has past the browser's last one is noted, not failed
          const axis = name === 'card:cost' && text.startsWith(got[name].text) && /^[A-Z][A-Za-z]{2} \d{1,2}$/.test(text.slice(got[name].text.length));
          if (axis) {
            notes.push(`${where}: ${name}: the daily chart's axis leaves out "${text.slice(got[name].text.length)}" at this width`);
          } else if (got[name].text !== text) {
            fail(`${where}: ${name} shows ${JSON.stringify(got[name].text).slice(0, 400)}, the record ${JSON.stringify(text).slice(0, 400)}`);
          }
          if (JSON.stringify(got[name].attrs) !== attrs) { fail(`${where}: ${name}'s attributes ${JSON.stringify(got[name].attrs).slice(0, 300)}, the record ${attrs.slice(0, 300)}`); }
        }
        const extra = Object.keys(got).filter((n) => !want[n]);
        if (extra.length) { fail(`${where}: regions the record does not have: ${extra}`); }
        result.record[where] = Object.keys(want).length;
      }
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
  // #100: Settings and About, every card, against the forms record's live view (answered as the record was made)
  for (const hash of FORM_PAGES) { await formsCaseLook(browser, server, look, 'live', hash, 'record'); }
  // #99: every card of the statistics pages against the statistics record's live view (its charts' text apart)
  for (const hash of STATS_PAGES) {
    const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0], routes, clock: INPUTS.now });
    const where = `record/${look}/${hash}`;
    try {
      const got = await page.evaluate(CHECKS.regions, [hash, false, '*', true]);
      const want = STATS_RECORD.views['live|' + look + '|' + hash];
      if (!want) { if (!unrecorded(where, look, 'the statistics record')) { fail(`${where}: the statistics record has no live view`); } } else {
        for (const name of Object.keys(want)) {
          judgeStatsRegion(where, name, got[name], STATS_RECORD.strings[want[name][0]], STATS_RECORD.strings[want[name][1]]);
        }
        const extra = Object.keys(got).filter((n) => !want[n]);
        if (extra.length) { fail(`${where}: regions the record does not have: ${extra}`); }
        result.record[where] = Object.keys(want).length;
      }
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
}

// ── step update: #97's update texts as each look shows them ──────────────────────────────────────────────────────────

const UPDATE_LINES = JSON.parse(fs.readFileSync(path.join(REPO, 'tests', 'fixtures', 'update_lines_english.json'), 'utf8')).lines;
const EN_CATALOG = JSON.parse(fs.readFileSync(path.join(REPO, 'usage_monitor', 'webui', 'i18n', 'en.json'), 'utf8'));
const SENTENCE_CAPS = { nostromo: true, night_city: false, edgerun: false, 'gates-dark': false, 'gates-light': false };

function judgeShown(where, item, want, caps) {
  if (!item) { fail(`${where}: not drawn`); return; }
  if (squash(item.stored) !== want) { fail(`${where}: stores "${squash(item.stored)}" (want "${want}")`); }
  const shown = caps ? want.toUpperCase() : want;
  if (squash(item.shown) !== shown) { fail(`${where}: shows "${squash(item.shown)}" (want "${shown}")`); }
}

async function updateLook(browser, server, look) {
  const caps = LOOK[look].caps;
  // each line as the page writes it: the catalog's English for its key, filled with its values
  const lines = UPDATE_LINES.map((l) => EN_CATALOG[l.key].replace(/\{(\w+)\}/g, (all, name) => (name in l.values ? String(l.values[name]) : all)));
  // the line as Nostromo and Night City showed it before #97: the record's "today" (the offered line's is as app.js wrote it,
  // which the line's stylesheet set in capitals then as now)
  const today = UPDATE_LINES.map((l) => l.today.toUpperCase());
  for (const [hash, sel] of [['settings', '#set-update-status'], ['overview', '.nm-update .nm-status']]) {
    const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0], wait: false });
    const where = `update/${look}/${hash}`;
    try {
      await page.waitForSelector(hash === 'settings' ? '[data-action="install-update"]:not([hidden])' : '.nm-update', { timeout: 30000 });
      await page.waitForTimeout(900);
      const first = await page.evaluate(CHECKS.readUpdate);
      if (hash === 'settings') {
        ['Check for updates now', 'Install update', 'Skip this version'].forEach((w, i) => judgeShown(`${where}/button ${i + 1}`, first.settings.buttons[i], w, caps));
        judgeShown(`${where}/row title`, first.settings.title, 'Check for updates', caps);
        judgeShown(`${where}/row help`, first.settings.help, 'Look for a newer release once in a while.', false);
      } else {
        judgeShown(`${where}/heading`, first.banner.title, 'Claude Usage Monitor v9.9.9 is available', caps);
        judgeShown(`${where}/sentence`, first.banner.sentence, 'Update now installs it and restarts the monitor.', SENTENCE_CAPS[look]);
        ['Update now', 'Release notes', 'Skip this version'].forEach((w, i) => judgeShown(`${where}/button ${i + 1}`, first.banner.buttons[i], w, caps));
      }
      // the line element of each place, written with each line in turn
      const said = await page.evaluate(CHECKS.writeLines, [sel, lines]);
      if (!said) { fail(`${where}: no ${sel}`); } else {
        said.forEach((got, i) => {
          // stored as the record's natural English (the text Gates showed before #97), shown as each look showed it then
          if (squash(got.stored) !== UPDATE_LINES[i].gates) { fail(`${where}/${UPDATE_LINES[i].said}: stores "${got.stored}" (want "${UPDATE_LINES[i].gates}")`); }
          const want = caps ? today[i] : UPDATE_LINES[i].gates;
          if (squash(got.shown) !== want) { fail(`${where}/${UPDATE_LINES[i].said}: shows "${squash(got.shown)}" (want "${want}")`); }
        });
      }
      result.update[where] = { first, said };
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
}

// ── step rooms: each constrained text's room, against its note ───────────────────────────────────────────────────────

// The keys whose en.json note gives translators a room, by what rooms() measures for them: nav (a nav tab), meta:<card>
// (an Overview card's meta; limit.meta.weekly and overview.limit.no_scoped sit on the weekly and scoped cards), facts (a
// limit card's facts column beside its figure at its widest, 100 % as any of the page's languages writes it; its chip's
// words, limit.pace.*, in the column less the chip's frame and padding, in caps of the chip's font), burn (the burn card's
// chip) and meter (a meter's label). #99's, on the statistics pages: windows:* (Cost's windows table at the narrowest
// window, 720 x 480, where it has least room: its first column's header, its row labels, its "Not open" cell over the
// other five columns), heads:* (a number column's header, in the windows table at 720 x 480 and, for requests and
// API-equiv., the top sessions table's 104 px columns too), toolMix (the tool mix chart's label column at the narrowest
// window, 720 x 480, where the chart is narrowest: a longer row widens it outside English) and calendarMore (the calendar
// legend's "more" word, the same at every width: a longer one moves the shades left). #100's, on Settings: accent (Gates' colour
// buttons: each one's content box, ACCENT_WIDTH wide; a longer word wraps inside it) and switch (a switch's word at its least
// width: a longer one widens the switch). The guard card's row labels have none: each row spans the card, so a label has
// 373 px or more beside its value even at 720 x 480 (measured), and a longer one wraps there. #101's, the words night_city's
// stylesheet draws: chip and chipCrit (the severity chip after a limit card's title on the Overview: it keeps one line), active
// (the chip after the chosen theme's name) and update (the update banner's plate). The boots' lines wrap outside English and
// their leaders shrink (their notes give the column), so they have no px room.
const ROOM_KEYS = {
  nav: ['shell.nav.overview', 'shell.nav.limits', 'shell.nav.cost', 'shell.nav.efficiency', 'shell.nav.history', 'shell.nav.settings', 'shell.nav.about'],
  'meta:limit-session': ['limit.meta.session'],
  'meta:limit-weekly,limit-scoped': ['limit.meta.weekly', 'overview.limit.no_scoped'],
  'meta:cost': ['overview.cost.meta', 'overview.cost.meta_range'],
  'meta:efficiency': ['overview.efficiency.cycle', 'overview.efficiency.month'],
  'meta:models': ['overview.models.cycle', 'overview.models.month'],
  'meta:surfaces': ['overview.surfaces.meta'],
  'cost:tile': ['overview.cost.today', 'overview.cost.week'],                // #112
  facts: ['limit.fact.share', 'limit.fact.resets', 'limit.fact.in'],
  'facts:chip': ['limit.pace.unused', 'limit.pace.no_draw', 'limit.pace.ahead', 'limit.pace.under', 'limit.pace.on', 'limit.pace.no_clock'],
  burn: ['overview.burn.velocity.idle', 'overview.burn.velocity.slow', 'overview.burn.velocity.normal', 'overview.burn.velocity.fast',
    'overview.burn.velocity.very_fast'],
  meter: ['limits.meter.elapsed', 'limits.meter.used'],
  'windows:head0': ['cost.head.window'],
  'windows:label': ['window.session.label', 'window.today.label', 'window.week.label', 'window.month.label', 'window.cycle.label',
    'window.all.label'],
  'windows:closed': ['cost.windows.not_open'],
  'heads:requests': ['cost.head.requests'],
  'heads:tokens': ['cost.head.tokens'],
  'heads:cache_hit': ['cost.head.cache_hit'],
  'heads:saved': ['cost.head.saved'],
  'heads:api_equiv': ['cost.head.api_equiv'],
  toolMix: ['efficiency.tool_mix.other'],
  calendarMore: ['chart.calendar.more'],
  accent: ['settings.theme.accent.system', 'settings.theme.accent.blue', 'settings.theme.accent.teal', 'settings.theme.accent.purple',
    'settings.theme.accent.rose', 'settings.theme.accent.orange', 'settings.theme.accent.green'],
  switch: ['settings.switch.on', 'settings.switch.off'],
  chip: ['page.night_city.chip.warn'],
  chipCrit: ['page.night_city.chip.crit'],
  active: ['page.night_city.theme.active'],
  update: ['page.night_city.update.mark'],
};
// The windows table's columns: which head group each one's header is in (its first column's is windows:head0), and the
// top sessions table's number columns'.
const WINDOWS_HEADS = ['windows:head0', 'heads:requests', 'heads:tokens', 'heads:cache_hit', 'heads:saved', 'heads:api_equiv'];
const SESSIONS_HEADS = { 3: 'heads:api_equiv', 4: 'heads:requests' };
const ROOM_NOTE = /room about (\d+) px, about (\d+) capitals/;

async function roomsLook(browser, server, look) {
  const found = {};
  const add = (group, item) => { (found[group] = found[group] || []).push(item); };
  for (const hash of ALL_PAGES) {
    const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0] });
    try {
      const r = await page.evaluate(CHECKS.rooms);
      if (hash === 'overview') {
        found.nav = r.nav;
        r.metas.forEach((m) => { found['meta:' + m.card] = [m]; });
        found.facts = r.facts;
        found['facts:chip'] = r.facts.filter((f) => f.chipCaps !== null).map((f) => ({ card: f.card, room: f.chipRoom, caps: f.chipCaps }));
        found.burn = r.burn;
        found['cost:tile'] = r.costTile;          // #112: the cost tiles' labels
        found.chip = r.chip;                     // #101: night_city's chips and the update banner's plate
        found.chipCrit = r.chipCrit;
        found.update = r.update;
        if (r.free.length) { found.free = r.free; }    // #141: what grows with its words (no room of its own)
      } else if (hash === 'limits') {
        found.meter = r.meter;
      } else if (hash === 'cost') {
        r.sessions.filter((c) => SESSIONS_HEADS[c.col]).forEach((c) => add(SESSIONS_HEADS[c.col], Object.assign({ table: 'sessions' }, c)));
        // the windows table where it has least room: the narrowest window
        await resize(page, SIZES[SIZES.length - 1]);
        const narrow = await page.evaluate(CHECKS.rooms);
        narrow.windows.forEach((c) => {
          const group = c.part === 'head' ? WINDOWS_HEADS[c.col] : c.part === 'label' ? 'windows:label' : 'windows:closed';
          if (group) { add(group, Object.assign({ table: 'windows', size: sizeName(SIZES[SIZES.length - 1]) }, c)); }
        });
      } else if (hash === 'efficiency') {
        // the tool mix's label column where it has least room: the narrowest window (a third of the chart's width, at most 230)
        await resize(page, SIZES[SIZES.length - 1]);
        const narrow = await page.evaluate(CHECKS.rooms);
        narrow.toolMix.forEach((c) => add('toolMix', Object.assign({ size: sizeName(SIZES[SIZES.length - 1]) }, c)));
      } else if (hash === 'history') {
        r.calendarMore.forEach((c) => add('calendarMore', c));
      }
    } catch (e) {
      fail(`rooms/${look}/${hash}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`rooms/${look}/${hash}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
  if (FORM_PAGES.includes('settings')) { await formsRoomsLook(browser, server, look, found); }
  result.rooms[look] = found;
}

/* Each ROOM_KEYS group's narrowest room over the looks that have it (px, and capitals), against the note of each of its keys. */
function judgeRooms(every) {
  const least = {};
  const say = every ? fail : () => {};           // some of the looks: their rooms are printed, the notes not judged
  for (const [group, keys] of Object.entries(ROOM_KEYS)) {
    const items = [];
    for (const [look, found] of Object.entries(result.rooms)) {
      for (const part of group.split(':')[0] === 'meta' ? group.slice(5).split(',').map((c) => 'meta:' + c) : [group]) {
        (found[part] || []).forEach((x) => items.push(Object.assign({ look }, x)));
      }
    }
    if (!items.length) { say(`rooms: nothing measured for ${group}`); continue; }
    const px = Math.floor(Math.min(...items.map((x) => x.room)));
    const caps = Math.min(...items.map((x) => x.caps));
    least[group] = { px, caps, pxLook: items.find((x) => x.room === Math.min(...items.map((y) => y.room))).look,
      capsLook: items.find((x) => x.caps === caps).look };
    for (const key of keys) {
      const note = EN_CATALOG['_note.' + key] || '';
      const m = ROOM_NOTE.exec(note);
      if (!m) { say(`rooms: the note of ${key} gives no room ("room about N px, about C capitals"); measured ${px} px, ${caps} capitals`); continue; }
      if (Math.abs(Number(m[1]) - px) > 1 || Math.abs(Number(m[2]) - caps) > 1) {
        say(`rooms: the note of ${key} says ${m[1]} px, ${m[2]} capitals; measured ${px} px (${least[group].pxLook}), ${caps} capitals (${least[group].capsLook})`);
      }
    }
  }
  result.roomsLeast = least;
  console.log('rooms', JSON.stringify(least));
  if (!every) { console.log("rooms: read, not judged: a note gives the narrowest room of every look (leave --looks out, or name them all)"); }
}

// ── step motion: every animated element is animated ──────────────────────────────────────────────────────────────────

// The words each theme's entrance animates: its director's head selectors (outside the cards) and card selectors (inside
// them), as themes/nostromo.js and themes/night_city.js set them; Gates animates figures only.
// The statistics pages' stat values (.nm-stat-v, #99) are words as often as figures (a date, a model, "None"): both
// directors take them.
const ANIMATED = {
  nostromo: { head: ['.nm-h1', '.nm-sub'], card: ['.nm-tag, .nm-ttl', '.nm-meta-t', '.nm-mrow .k', '.nm-kv-grid .nm-kv b', '.nm-stat-v'] },
  night_city: { head: ['.nm-h1'], card: ['.nm-tag, .nm-ttl', '.nm-kv-grid .nm-kv b', '.nm-stat-v'] },
};
// Before the page's own scripts. While the entrance plays (#main.fx-run), every element whose own children a script changes
// (a typer puts its typed and untyped halves in place of the element's text node) or that a decoder marks (data-fx) is noted
// (app.js draws an element with its words in it, so drawing one changes its parent's children, not its own). When fx-run
// comes on, the words the director takes are listed; when it goes, each is judged: animated, or gone from the page. Typed
// (#100) is narrower than moved: a typer's span (fx-t) put in (Nostromo's go before fx-run comes on) or a decoder's mark (data-fx)
// set, before the entrance ends; never a text app.js sets in place.
const WATCH = (animated) => {
  const moved = new WeakSet();
  const typed = new WeakSet();
  let targets = null;
  window.__fxResult = null;
  const pending = (el) => !!el.closest('[data-pending], .nm-card[data-state=pending]');
  const list = (main) => {
    const set = animated[document.documentElement.getAttribute('data-theme')];
    if (!set) { return []; }
    const out = [];
    set.head.forEach((sel) => main.querySelectorAll(sel).forEach((el) => { if (!el.closest('.nm-card')) { out.push([sel, el]); } }));
    main.querySelectorAll('.nm-card').forEach((card) => set.card.forEach((sel) => card.querySelectorAll(sel).forEach((el) => out.push([sel, el]))));
    return out.filter(([, el]) => el.textContent.trim() && !pending(el));
  };
  new MutationObserver((records) => {
    for (const r of records) {
      const el = r.target;
      if (!el || el.nodeType !== 1) { continue; }
      if (!window.__fxResult && ((r.type === 'attributes' && r.attributeName === 'data-fx' && el.hasAttribute('data-fx'))
        || [...r.addedNodes].some((n) => n.nodeType === 1 && n.classList.contains('fx-t')))) { typed.add(el); }
      if (r.type === 'attributes' && r.attributeName === 'class' && el.id === 'main') {
        const on = el.classList.contains('fx-run');
        if (on && !targets) { targets = list(el); }
        if (!on && targets && !window.__fxResult) {
          window.__fxResult = targets.map(([sel, t]) => ({ sel, text: t.textContent.trim().slice(0, 60), moved: moved.has(t),
            typed: typed.has(t), gone: !t.isConnected, lang: t.getAttribute('lang'),
            inner: ![...t.childNodes].some((n) => n.nodeType === 3 && n.nodeValue.trim()) }));
        }
        continue;
      }
      moved.add(el);
    }
  }).observe(document, { subtree: true, childList: true, attributes: true, attributeFilter: ['data-fx', 'class'] });
};

async function motionLook(browser, server, lang, look) {
  const theme = LOOK[look].settings.theme_id;
  if (!ANIMATED[theme]) { return; }
  for (const hash of ALL_PAGES) { await motionView(browser, server, lang, look, hash, null, `motion/${lang}/${look}/${hash}`); }
  // #100: Settings with the guard holding, About, and the sign-in help (on Limits), each a forms case of the record
  for (const [name, hash] of FORMS_MOTION) {
    if (hash === 'limits' ? HELP : FORM_PAGES.includes(hash)) {
      await motionView(browser, server, lang, look, hash, worlds()['forms:' + name], `motion/${lang}/${look}/forms:${name}/${hash}`);
    }
  }
}

// #104's a0: on a French page the step holds that an English fallback carries lang="en" on its own element, which needs a
// word French lacks. Once fr.json has every word, none would be left, so in this step only the page's fr.js is answered
// without these keys: a card title (.nm-ttl or .nm-tag, which both directors take) of each view the step judges, so every
// view keeps one English fallback to check. Missing keys take nothing out.
const MOTION_FALLBACKS = [
  'limit.name.session',                 // overview and limits (and the forms case signin-stale): the session limit's card
  'cost.windows.title',                 // cost
  'efficiency.cache.title',             // efficiency
  'history.calendar.title',             // history
  'settings.guard.title',               // settings, the forms case guard-holding
  'about.links.title',                  // about, the forms case live
  'limits.none.tag',                    // limits with no reading: the forms case signin-none (the sign-in help's own head is no card's)
];

async function motionFallbacks(page) {
  await page.route('**/static/i18n/fr.js', async (route) => {
    const response = await route.fetch();
    const out = JSON.stringify(MOTION_FALLBACKS) + '.forEach(function (key) { delete window.MonitorI18n.strings[key]; });';
    await route.fulfill({ response, body: (await response.text()) + String.fromCharCode(10) + out });
  });
}

/* One page's entrance (motionLook), with a forms case's answers when w is given. Settings and About take the card entrance
 * only (motion.js's enter: nothing types on a control, since v2): there every word the director's selectors find must stay
 * as it is, none typed or decoded. On a French page the step's fr.js lacks MOTION_FALLBACKS (#104's a0). */
async function motionView(browser, server, lang, look, hash, w, where) {
  const form = hash === 'settings' || hash === 'about';
  const opts = { size: SIZES[0], reduced: false, wait: false, init: [WATCH, ANIMATED] };
  if (w) { Object.assign(opts, { routes: formsRoutes(w), clipboard: w.clipboard, clock: w.now }); }
  if (lang === 'fr') {
    const routes = opts.routes;
    opts.routes = async (page) => {
      if (routes) { await routes(page); }
      await motionFallbacks(page);
    };
  }
  const { context, page, errors } = await openPage(browser, server, look, hash, opts);
  try {
    // the boot (once a browser session) plays first, and the page enters as it goes
    await page.waitForFunction(() => !!window.__fxResult, null, { timeout: 30000 });
    const found = await page.evaluate(() => window.__fxResult);
    const still = found.filter((f) => !f.moved && !f.gone);
    if (!found.length) { fail(`${where}: nothing the entrance ${form ? 'plays over' : 'animates'}`); }
    if (form) {
      found.filter((f) => f.typed).forEach((f) => fail(`${where}: the entrance typed ${f.sel} "${f.text}" on a form page`));
    } else {
      still.forEach((f) => fail(`${where}: the entrance did not animate ${f.sel} "${f.text}"${f.inner ? ' (its words are in an inner element)' : ''}`));
    }
    if (lang === 'fr' && !found.some((f) => f.lang === 'en')) { fail(`${where}: no English fallback marked on its own element to check`); }
    result.motion[where] = { found: found.length, still: still.length, gone: found.filter((f) => f.gone).length,
      typed: found.filter((f) => f.typed).length, marked: found.filter((f) => f.lang).length };
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

// #118 (#117's critic, finding 9): the Overview's rows grow with their cards, so a note that hopped between lines while
// Nostromo's entrance types it (its cursor adds 0.04 em) would move every card below it for as long as the typing lasts.
// Before the page's scripts: on every frame of the entrance (#main.fx-run) in which no card but the burn card waits for its
// report, each Overview card's height is read; the least and the most of each are kept when the entrance ends.
const HEIGHTS_WATCH = () => {
  window.__fxHeights = null;
  const seen = {};
  let frames = 0;
  let began = false;
  const tick = () => {
    const main = document.getElementById('main');
    const grid = main && main.querySelector('.nm-grid');
    if (main && grid && main.classList.contains('fx-run')) {
      began = true;
      const waiting = [...grid.querySelectorAll('[data-pending], .nm-card[data-state=pending]')].some((el) => !el.closest('[data-card="burn"]'));
      if (!waiting) {
        frames += 1;
        grid.querySelectorAll(':scope > [data-card]').forEach((card) => {
          const h = card.getBoundingClientRect().height;
          const s = seen[card.getAttribute('data-card')] = seen[card.getAttribute('data-card')] || [h, h];
          s[0] = Math.min(s[0], h);
          s[1] = Math.max(s[1], h);
        });
      }
    } else if (began) {
      window.__fxHeights = { frames, cards: seen };
      return;
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};

/* The Overview's entrance in a look that animates one (ANIMATED), with motion, at each size: every card's height through the
 * entrance within 0.5 px of where it settles, and some frame read with every report in. */
async function motionHeightsLook(browser, server, lang, look) {
  if (!ANIMATED[LOOK[look].settings.theme_id]) { return; }
  result.motionHeights = result.motionHeights || {};
  for (const size of SIZES) {
    const where = `motion/${lang}/${look}/overview/${sizeName(size)}/heights`;
    const { context, page, errors } = await openPage(browser, server, look, 'overview', { size, reduced: false, wait: false, init: [HEIGHTS_WATCH] });
    try {
      await page.waitForFunction(() => !!window.__fxHeights, null, { timeout: 30000 });
      await page.waitForTimeout(1200);
      const read = await page.evaluate(() => window.__fxHeights);
      const settled = await page.evaluate(() => Object.fromEntries([...document.querySelectorAll('#main .nm-grid > [data-card]')].map((c) => [c.getAttribute('data-card'), c.getBoundingClientRect().height])));
      if (!read.frames) { fail(`${where}: no frame of the entrance was read with every report in`); }
      for (const [card, [least, most]] of Object.entries(read.cards)) {
        const off = Math.max(Math.abs(most - settled[card]), Math.abs(least - settled[card]));
        if (off > 0.5) { fail(`${where}: ${card} is ${least.toFixed(1)} to ${most.toFixed(1)} px tall during the entrance, ${settled[card].toFixed(1)} once settled`); }
      }
      result.motionHeights[where] = { frames: read.frames, cards: read.cards, settled };
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
}

// ── #100: Settings, About and the sign-in help ───────────────────────────────────────────────────────────────────────

// The page's clipboard (openPage's opts.clipboard), before the page's own scripts: as a forms case of tests/page_words.js has
// it, null takes the text, "refuse" refuses it, "throw" throws and "none" is no clipboard at all.
const CLIPBOARD = (kind) => {
  const board = kind === 'none' ? undefined : { writeText: kind === 'refuse' ? () => Promise.reject(new Error('Write permission denied.'))
    : kind === 'throw' ? () => { throw new Error('Document is not focused.'); } : () => Promise.resolve() };
  Object.defineProperty(Navigator.prototype, 'clipboard', { get: () => board, configurable: true });
};

// The form pages' English as the code at 70a1783 drew it (#100's record, made on the small DOM: every card of Settings and
// About, the status line, and the sign-in help on Overview), and the cards it keeps (page_words.js's FORMS_CARDS).
const FORMS_RECORD_FILE = path.join(REPO, 'tests', 'fixtures', 'page_words_english_forms.json');
const FORMS_RECORD = fs.existsSync(FORMS_RECORD_FILE) ? JSON.parse(fs.readFileSync(FORMS_RECORD_FILE, 'utf8')) : { views: {}, strings: [] };
// #104, the owner's change (tests/fixtures/english_approved_104.json): Settings' language help, old sentence for new, in exactly the
// strings that hold it (the record itself is never edited)
const APPROVED_104_FILE = path.join(REPO, 'tests', 'fixtures', 'english_approved_104.json');
for (const [was, now] of fs.existsSync(APPROVED_104_FILE) ? JSON.parse(fs.readFileSync(APPROVED_104_FILE, 'utf8')).forms : []) {
  const held = FORMS_RECORD.strings.filter((text) => text.includes(was)).length;
  if (FORMS_RECORD.strings.length && held !== 3) throw new Error(`english_approved_104.json: the forms record holds "${was}" ${held} times, not 3`);
  FORMS_RECORD.strings = FORMS_RECORD.strings.map((text) => text.split(was).join(now));
}
const FORMS_KEPT = { settings: '*', about: '*', overview: [] };
// The forms record's cases the widths step shows besides the dev server's scenarios, each answered as tests/page_words.js
// answers it (--worlds forms:<name>): what the scenarios never draw, with the longest data each part holds (the guard's states,
// every setup answer with its paths and commands, the status line and the lines under a field, About's supporters list in
// each answer) and the sign-in help with its buttons pressed. The help's cases are shown on Limits, not Overview, where they
// were recorded: Overview's own English entries are #117's (and were #118's), and the help is one function on every page.
const FORM_WIDTH_CASES = ['live', 'dev-instance', 'themes-pending', 'plan-unknown', 'poll-odd', 'quiet-on', 'alerts-off', 'levels-none',
  'levels-five', 'guard-off', 'guard-lost', 'guard-armed-no-caps', 'guard-armed-three-caps', 'guard-watching-many', 'guard-watching-odd',
  'guard-holding', 'guard-holding-weekly', 'guard-holding-agents', 'guard-holding-odd', 'guard-resume-failed', 'setup-partial',
  'setup-too-old', 'setup-too-old-command', 'setup-not-found', 'setup-from-source', 'setup-unreadable', 'setup-installing',
  'setup-done-installed', 'setup-done-partly', 'setup-done-by-hand', 'setup-done-http-500', 'saving', 'not-saved-capitals',
  'refresh-failed', 'field-price-high', 'field-cap-high', 'field-stagger', 'field-quiet-times', 'field-level-last', 'field-level-six',
  'about-no-version', 'about-flat', 'about-none', 'about-loading', 'about-unavailable', 'about-lost',
  'signin-none', 'signin-stale', 'signin-refused', 'signin-copy-start', 'signin-copy-none', 'signin-check-busy', 'signin-check-failed',
  'signin-check-lost'];
// The forms record's cases the caps step holds every region of to the record (English, every look, the page where they were
// recorded), with the CSS capitals of the page.
const FORM_CAPS_CASES = ['guard-off', 'guard-armed-no-caps', 'guard-watching-two', 'guard-holding', 'guard-holding-weekly',
  'guard-holding-agents', 'setup-installed', 'setup-too-old', 'setup-done-partly', 'setup-done-by-hand', 'saved-show_floating', 'not-saved',
  'not-saved-capitals', 'refresh-failed', 'field-cap-high', 'field-level-last', 'quiet-on', 'about-flat', 'about-unavailable',
  'signin-none', 'signin-stale', 'signin-refused', 'signin-copy-start', 'signin-check-failed'];
// The motion step's form views (as page_words.js's entrance check): Settings with the guard holding, About, and the help with no
// sign-in and with an expired one (on Limits).
const FORMS_MOTION = [['guard-holding', 'settings'], ['live', 'about'], ['signin-none', 'limits'], ['signin-stale', 'limits']];
const FORMS_ONLY = list('forms', '');
if (FORMS_ONLY.length) {
  [FORM_WIDTH_CASES, FORM_CAPS_CASES].forEach((cases) => cases.splice(0, cases.length, ...cases.filter((name) => FORMS_ONLY.includes(name))));
}
const FORMS_ALL = [...new Set([...FORM_WIDTH_CASES, ...FORM_CAPS_CASES, ...FORMS_MOTION.map(([name]) => name)])];
// The dev server's scenarios the widths step shows the form pages in besides normal (Settings, About): guard (Settings, the
// guard holding) and no_login and refused (the help on Limits; stale is the widths step's own scenario, Limits among its pages).
const FORM_SCENARIOS = [...(FORM_PAGES.includes('settings') ? ['guard'] : []), ...(HELP ? ['no_login', 'refused'] : [])];

/* Routes that answer the page as tests/page_words.js's small server answers a forms case: the case's state, with the look's
 * theme and the page's language from the dev server; the reports, the themes, the guard, its resume and its setup, the
 * supporters list, Refresh, and a change saved (merged into the settings the next state carries), each as the case says. */
function formsRoutes(w) {
  const settings = JSON.parse(JSON.stringify(w.state.settings));
  const answers = JSON.parse(JSON.stringify(w.answers || {}));
  return async (page) => {
    await page.route('**/api/**', async (r) => {
      const where = new URL(r.request().url()).pathname;
      const post = r.request().method() === 'POST';
      try {
        if (where === '/api/state') {
          const res = await r.fetch();
          if (res.status() !== 200) { return await r.fulfill({ response: res }); }
          const live = await res.json();
          const body = JSON.parse(JSON.stringify(w.state));
          body.theme = live.theme;
          body.locale = live.locale;
          body.settings = Object.assign(JSON.parse(JSON.stringify(settings)), { theme_id: live.settings.theme_id,
            theme_variant: live.settings.theme_variant, theme_mode: live.settings.theme_mode });
          return await r.fulfill({ status: 200, contentType: 'application/json', headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify(body) });
        }
        if (where === '/api/themes') { return w.themesAnswer ? await answerWith(r, w.themesAnswer, null) : await r.continue(); }
        if (where.startsWith('/api/analytics/')) {
          const report = where.split('/').pop();
          return w.reports && w.reports[report] ? await answerWith(r, answers[report], w.reports[report]) : await r.continue();
        }
        if (where === '/api/refresh' && post) { return await answerWith(r, w.refreshAnswer, { ok: true }); }
        if (where === '/api/guard') { return await answerWith(r, w.guardAnswer, w.guard); }
        if (where === '/api/guard/resume' && post) { return await answerWith(r, w.resumeAnswer, { ok: true }); }
        if (where === '/api/guard/setup' && post) { return await answerWith(r, w.setupAnswer, w.setupResult); }
        if (where === '/api/supporters') { return await answerWith(r, w.supportersAnswer, w.supporters); }
        if (where === '/api/settings' && post) {
          if (w.settingsAnswer) { return await answerWith(r, w.settingsAnswer, null); }
          const patch = JSON.parse(r.request().postData() || '{}');
          Object.assign(settings, patch);
          return await r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true, applied: patch, settings }) });
        }
        return await r.continue();
      } catch (e) {
        return undefined;                         // the page closed while the answer was on its way
      }
    });
  };
}

/* A forms case's steps in the page, as tests/page_words.js takes them: a field's value set (fill), a change the page hears
 * (a value, or checked; "flip" the other way), a click (nth: the nth match, counted round; optional: nothing when there is
 * none), time moved on (the page's timers run in real time here). */
async function formsSteps(page, steps) {
  for (const s of steps) {
    if (s.fill) {
      await page.evaluate(([sel, value]) => { document.querySelector(sel).value = value; }, [s.fill.sel, s.fill.value]);
    }
    if (s.change) {
      await page.evaluate(([sel, value, checked]) => {
        const el = document.querySelector(sel);
        if (checked === null) { el.value = value; } else { el.checked = checked === 'flip' ? !el.checked : checked; }
        el.dispatchEvent(new Event('change', { bubbles: true }));
      }, [s.change.sel, s.change.value === undefined ? null : s.change.value, s.change.checked === undefined ? null : s.change.checked]);
    }
    if (s.click) {
      await page.evaluate(([sel, nth, optional]) => {
        const all = document.querySelectorAll(sel);
        if (!all.length) {
          if (optional) { return; }
          throw new Error('nothing matches ' + sel);
        }
        all[(nth || 0) % all.length].click();
      }, [s.click, s.nth === undefined ? null : s.nth, !!s.optional]);
    }
    if (s.advance) { await page.waitForTimeout(s.advance + 500); }
    await page.waitForTimeout(500);
  }
}

/* A forms page: settled, or as it is after a few seconds (a case whose answer never comes keeps a placeholder). */
async function formsSettle(page) {
  await page.waitForFunction(CHECKS.settled, null, { timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(700);
}

/* Outside measure(): each list inside its card, and in Gates each colour button ACCENT_WIDTH wide with its words inside it, on
 * one line in English and at most two outside it (a longer word wraps inside its button, never cut). A reading of Settings
 * that holds no list, or in Gates not GATES_ACCENTS colour buttons, judged nothing and fails (#100's review), but where the
 * case holds /api/themes back (themesAnswer: themes-pending), and gates.js with it, by design. */
function judgeForms(where, lang, look, hash, w, f) {
  if (hash === 'settings') {
    if (!f.selects.length) { fail(`${where}: no list of Settings was read`); }
    if (!f.rows.length) { fail(`${where}: no row of Settings was read`); }
    if (look.startsWith('gates') && !(w && w.themesAnswer) && (!f.swatches || f.accents.length !== CHECKS.GATES_ACCENTS)) {
      fail(`${where}: ${f.accents.length} of Gates' ${CHECKS.GATES_ACCENTS} colour buttons read (swatches ${f.swatches ? 'drawn' : 'not drawn'})`);
    }
  }
  for (const s of f.selects) {
    if (s.left > 0.5 || s.right > 0.5) { fail(`${where}: the ${s.key} list runs ${Math.max(s.left, s.right)} px past its card (${s.w} px wide)`); }
  }
  for (const r of f.rows) {
    if (r.width < CHECKS.ROW_WORDS_MIN) { fail(`${where}: the "${r.name}" row leaves its words ${r.width} px, under ${CHECKS.ROW_WORDS_MIN}`); }
    if (r.out > 0.5) { fail(`${where}: the words of the "${r.name}" row run ${r.out} px past their column (${r.width} px wide)`); }
  }
  for (const a of f.accents) {
    if (Math.abs(a.width - CHECKS.ACCENT_WIDTH) > 0.5) { fail(`${where}: Gates' ${a.accent} button is ${a.width} px wide, not ${CHECKS.ACCENT_WIDTH}`); }
    if (a.out > 0.5) { fail(`${where}: the words of Gates' ${a.accent} button ("${a.text}") run ${a.out} px past it`); }
    if (a.lines > (lang === 'en' ? 1 : 2)) { fail(`${where}: the words of Gates' ${a.accent} button ("${a.text}") take ${a.lines} lines`); }
  }
  result.forms[where] = f;
}

/* One form view (a dev server's page, or a forms case answered by formsRoutes) at each size: measure() and chips() as the
 * widths step judges them, and formChecks(); the narrowest size shot whole. */
async function formsView(browser, server, lang, look, state, hash, w) {
  const opts = { size: SIZES[0], wait: false };
  const py = w && w.keep ? { answers: JSON.parse(JSON.stringify(w.answers)) } : null;        // a case of #102's
  if (w) { Object.assign(opts, { routes: py ? pythonRoutes(w, py) : formsRoutes(w), clipboard: w.clipboard, clock: w.now }); }
  const { context, page, errors } = await openPage(browser, server, look, hash, opts);
  const at = `widths/${lang}/${look}/${state}/${hash}`;
  try {
    await formsSettle(page);
    if (w) {
      await (py ? pythonSteps(page, w, hash, py) : formsSteps(page, w.steps));
      await formsSettle(page);
    }
    if (hash === 'settings' && look.startsWith('gates') && !(w && w.themesAnswer)) {
      // gates.js draws its colour buttons once its own /api/themes has come (data-g-swatches): a late answer must not read none
      await page.waitForFunction(() => document.documentElement.hasAttribute('data-g-swatches'), null, { timeout: 15000 }).catch(() => {});
      await page.waitForTimeout(250);
    }
    for (const size of SIZES) {
      await page.setViewportSize({ width: size[0] - FRAME[0], height: size[1] - FRAME[1] });
      await page.waitForTimeout(500);
      await page.waitForFunction(CHECKS.settled, null, { timeout: 3000 }).catch(() => {});
      await page.waitForTimeout(250);
      const where = `${at}/${sizeName(size)}`;
      const m = await page.evaluate(CHECKS.measure, LISTS);
      chipItems(m, lang, await page.evaluate(CHECKS.chips));
      judgeWidths(where, lang, look, state, hash, size, m);
      judgeForms(where, lang, look, hash, w, await page.evaluate(CHECKS.formChecks));
      if (lang !== 'en' && hash === 'settings') { judgeGuardStress(where, await page.evaluate(CHECKS.guardStress, guardWord(look))); }
      if (SHOTS === 'all' || (SHOTS === 'narrow' && size === SIZES[SIZES.length - 1])) {
        await page.screenshot({ path: path.join(OUT, `widths-${lang}-${look}-${state.replace(':', '-')}-${hash}-${sizeName(size)}.png`), fullPage: true });
      }
      result.widths[where] = { over: m.over, vw: m.vw };
    }
  } catch (e) {
    fail(`${at}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

/* The widths step's form views in one look and scenario: in normal, Settings and About as the dev server draws them, then each
 * of FORM_WIDTH_CASES on its page (the help's on Limits); in guard, Settings; in no_login and refused, the help on Limits. */
async function formsWidthsLook(browser, server, lang, look, scenario) {
  if (scenario !== 'normal') {
    await formsView(browser, server, lang, look, scenario, scenario === 'guard' ? 'settings' : 'limits', null);
    return;
  }
  for (const hash of FORM_PAGES) { await formsView(browser, server, lang, look, 'normal', hash, null); }
  const all = worlds();
  for (const name of FORM_WIDTH_CASES) {
    const w = all['forms:' + name];
    for (const recorded of w.pages) {
      const hash = recorded === 'overview' ? 'limits' : recorded;
      if (hash === 'limits' ? !HELP : !FORM_PAGES.includes(hash)) { continue; }
      await formsView(browser, server, lang, look, 'forms:' + name, hash, w);
    }
  }
  if (FORM_PAGES.includes('settings')) {
    for (const name of PYTHON_WIDTH_CASES) { await formsView(browser, server, lang, look, 'python:' + name, 'settings', pythonWorlds()['python:' + name]); }
  }
}

let ADDED_THEMES = null;
/* What the themes added since the records were made show in the regions that list the themes (Settings' Theme card, About's
 * fonts), by region: tests/added_themes.py's report(), from the theme files, so this and the pytest side take out the same words. */
function addedThemes() {
  if (!ADDED_THEMES) {
    const made = spawnSync(process.env.PYTHON || 'python', [path.join(REPO, 'tests', 'net_guard.py'), '-m', 'tests.added_themes'],
      { cwd: REPO, env: Object.assign({}, process.env, { PYTHONIOENCODING: 'utf-8' }), encoding: 'utf8', windowsHide: true });
    if (made.status !== 0) { throw new Error('tests/added_themes.py: ' + made.stderr.slice(-2000)); }
    ADDED_THEMES = JSON.parse(made.stdout);
  }
  return ADDED_THEMES;
}

/* A region's text without the added themes' words, to hold to the record's text. Where the record's region lists the themes,
 * each added one must be there, once. */
function withoutAddedThemes(where, region, text, recorded) {
  const said = addedThemes()[region];
  if (!said || !said.recorded.some((piece) => recorded.includes(piece))) { return text; }
  for (const pieces of said.added) {
    const held = pieces.filter((piece) => text.includes(piece));
    if (held.length !== 1 || text.split(held[0]).length !== 2) { fail(`${where}: ${region} does not show once ${JSON.stringify(pieces[0])}`); continue; }
    text = text.replace(held[0], '');
  }
  return text;
}

/* A forms region as the browser draws it against the forms record's (or #102's record's): text and attributes equal, but for
 * the themes the records do not know. */
function judgeRecordRegions(where, got, want, record, approved) {
  for (const name of Object.keys(want)) {
    const text = approved ? approved(name, record.strings[want[name][0]]) : record.strings[want[name][0]];
    const attrs = record.strings[want[name][1]];
    if (!got[name]) { fail(`${where}: no region ${name}`); continue; }
    const shown = withoutAddedThemes(where, name, got[name].text, text);
    if (shown !== text) { fail(`${where}: ${name} shows ${JSON.stringify(shown).slice(0, 400)}, the record ${JSON.stringify(text).slice(0, 400)}`); }
    if (JSON.stringify(got[name].attrs) !== attrs) { fail(`${where}: ${name}'s attributes ${JSON.stringify(got[name].attrs).slice(0, 300)}, the record ${attrs.slice(0, 300)}`); }
  }
  const extra = Object.keys(got).filter((n) => !want[n]);
  if (extra.length) { fail(`${where}: regions the record does not have: ${extra}`); }
}

// #101, the owner's change (Q1, 2026-12-04): Gates shows Settings' status line as written. The records keep the line gates.js
// made; tests/fixtures/gates_status_approved.json names each case whose Gates line moved (letter case only), old for new, as the
// record tests in tests/test_webui.py read it (M1-M3). approve101(kind, name, look) gives the judges the line Gates shows now.
const APPROVED_101 = JSON.parse(fs.readFileSync(path.join(REPO, 'tests', 'fixtures', 'gates_status_approved.json'), 'utf8'));
const approve101 = (kind, name, look) => (region, text) => {
  const pair = look.startsWith('gates') && region === 'top:set-status' ? APPROVED_101[kind][name] : null;
  if (!pair) { return text; }
  if (text !== pair[0]) { fail(`${kind}:${name}/${look}: the record's status line ${JSON.stringify(text)} is not the approved change's old one ${JSON.stringify(pair[0])}`); }
  return pair[1];
};

/* The forms record's case in a look, on one of its pages, answered as the record was made: every region the record keeps
 * (Settings' and About's cards, the help's parts above Overview's cards) and, on the form pages, the CSS capitals. */
async function formsCaseLook(browser, server, look, name, recorded, step) {
  const w = worlds()['forms:' + name];
  const { context, page, errors } = await openPage(browser, server, look, recorded, { size: SIZES[0], wait: false, routes: formsRoutes(w),
    clipboard: w.clipboard, clock: w.now });
  const where = `${step}/${look}/forms:${name}/${recorded}`;
  try {
    await formsSettle(page);
    await formsSteps(page, w.steps);
    await formsSettle(page);
    const want = FORMS_RECORD.views[name + '|' + look + '|' + recorded];
    if (!want) { if (!unrecorded(where, look, 'the forms record')) { fail(`${where}: the forms record has no view of it`); } } else {
      judgeRecordRegions(where, await page.evaluate(CHECKS.regions, [recorded, false, FORMS_KEPT[recorded]]), want, FORMS_RECORD,
        approve101('forms', name, look));
    }
    if (FORM_PAGES.includes(recorded)) {
      const sels = CHECKS.CSS_CAPS.filter(([, p]) => p === '*' || p === recorded).map(([sel]) => sel);
      result.caps[where] = { seen: judgeCaps(where, look, (await page.evaluate(CHECKS.readCaps, sels)).flat()) };
    }
    result.record[where] = want ? Object.keys(want).length : 0;
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

/* The status lines written into Settings' line (#100: STATUS_LINES, as the catalog words them): each stored as that, which is
 * the forms record's natural English (Gates' status line of the case, as Gates shows it since #101: approve101), shown in
 * capitals where the look sets them. */
function judgeStatusLines(where, look, lines, said) {
  if (!said || said.length !== lines.length) { fail(`${where}: ${said ? said.length : 0} of ${lines.length} status lines read`); return; }
  lines.forEach((line, i) => {
    const got = said[i];
    const view = FORMS_RECORD.views[line.case + '|gates-dark|settings'];
    const gates = view && view['top:set-status'] ? approve101('forms', line.case, 'gates-dark')('top:set-status', FORMS_RECORD.strings[view['top:set-status'][0]]) : null;
    if (gates === null) { fail(`${where}: the forms record has no Gates status line of ${line.case}`); return; }
    if (got.stored !== line.text) { fail(`${where}/${line.case}: stores "${got.stored}" (want "${line.text}")`); }
    if (gates !== line.text) { fail(`${where}/${line.case}: "${line.text}" is not the record's natural English (Gates: "${gates}")`); }
    const want = LOOK[look].caps ? line.text.toUpperCase() : line.text;
    if (squash(got.shown) !== squash(want)) { fail(`${where}/${line.case}: shows "${squash(got.shown)}" (want "${squash(want)}")`); }
  });
}

/* The caps step's form pages on the dev server (a release on offer, as capsLook): every CSS_CAPS element of Settings and About,
 * and STATUS_LINES written into Settings' line. */
async function formsCapsLook(browser, server, look) {
  for (const hash of FORM_PAGES) {
    const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0] });
    const where = `caps/${look}/${hash}`;
    try {
      const sels = CHECKS.CSS_CAPS.filter(([, p]) => p === '*' || p === hash).map(([s]) => s);
      const found = await page.evaluate(CHECKS.readCaps, sels);
      found.forEach((items, i) => {
        if (!items.length && !new RegExp(CHECKS.CAPS_STATE_BOUND).test(sels[i]) && !new RegExp(CHECKS.CAPS_STATE_BOUND_FORMS).test(sels[i])) {
          fail(`${where}: no ${sels[i]} on the page`);
        }
      });
      const seen = judgeCaps(where, look, found.flat());
      if (hash === 'settings') {
        const lines = await page.evaluate(CHECKS.exportLines, CHECKS.STATUS_LINES);
        judgeStatusLines(where + '/status line', look, lines, await page.evaluate(CHECKS.writeLines, ['#set-status', lines.map((l) => l.text)]));
      }
      result.caps[where] = { seen, items: found.flat() };
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
}

/* The rooms step's form view (English, the default window): Settings, for Gates' colour buttons and the switches' words. */
async function formsRoomsLook(browser, server, look, found) {
  const { context, page, errors } = await openPage(browser, server, look, 'settings', { size: SIZES[0] });
  try {
    const r = await page.evaluate(CHECKS.rooms);
    found.accent = r.accent;
    found.switch = r.switch;
    found.active = r.active;                     // #101
  } catch (e) {
    fail(`rooms/${look}/settings: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`rooms/${look}/settings: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

// ── #102: Python's words ─────────────────────────────────────────────────────────────────────────────────────────────

// The cases of #102's record (tests/fixtures/page_words_english_python.json, made on the small DOM from the code at ff2fa46)
// the widths step shows on Settings in every language: the guard card with Python's longest setup lines (an unknown MCP entry
// off the PATH, a cmd shim, another tool that would not go, Claude Code too old off the PATH, a settings file too large to
// write back, an unknown entry left, a remove that failed, no claude with a broken settings file).
const PYTHON_WIDTH_CASES = ['install-exists-unknown-off-path', 'install-cmd-shim', 'install-other-stuck', 'install-too-old-off-path',
  'install-too-large', 'remove-too-large', 'remove-mcp-unknown-off-path', 'remove-mcp-failed', 'status-no-claude-invalid-json'];
// The record step's: a case or more of each part of the page that reads Python's words. Not here: the three supporters
// failures whose English the owner changed (#102's one approved difference: the gated G1 test applies it to the record).
const PYTHON_RECORD_CASES = ['status-dev-instance', 'status-no-claude-invalid-json', 'install-fresh', 'install-updated', 'install-cmd-shim',
  'install-exists-unknown-off-path', 'install-too-large', 'remove-mcp-failed', 'remove-no-claude', 'remove-other-left', 'guard-over',
  'http-settings-refused', 'http-settings-theme', 'http-refresh-unavailable', 'http-resume-failed', 'http-setup-install-failed',
  'http-internal@settings', 'http-update-check-failed', 'http-update-apply-unavailable', 'http-internal@update-skip',
  'http-token@update-apply', 'http-stats-busy', 'http-stats-closed', 'http-stats-busy@stale', 'http-token@analytics', 'http-query-bad',
  'export-saved-csv', 'export-write-failed', 'export-unreachable', 'http-export-busy', 'http-internal@supporters',
  'detail-offline-timed-out', 'detail-offline-next', 'detail-refused-login', 'detail-rate-limited-next', 'detail-expired',
  'detail-no-sign-in', 'themes', 'report-folders@folded', 'report-launch-folders', 'report-effort', 'report-comparisons@1'];
const PYTHON_ONLY = list('python', '');
if (PYTHON_ONLY.length) {
  [PYTHON_WIDTH_CASES, PYTHON_RECORD_CASES].forEach((cases) => cases.splice(0, cases.length, ...cases.filter((name) => PYTHON_ONLY.includes(name))));
}
const PY_RECORD_FILE = path.join(REPO, 'tests', 'fixtures', 'page_words_english_python.json');
const PY_RECORD = fs.existsSync(PY_RECORD_FILE) ? JSON.parse(fs.readFileSync(PY_RECORD_FILE, 'utf8')) : { views: {}, strings: [] };

let PY_WORLDS = null;
/* #102's cases as tests/page_words.js answers them (--worlds python:<name>), from the answers tests/python_words.py makes now
 * (under tests/net_guard.py: 127.0.0.1 only), written once a run to the output folder. */
function pythonWorlds() {
  if (!PY_WORLDS) {
    const names = [...new Set([...PYTHON_WIDTH_CASES, ...PYTHON_RECORD_CASES])];
    if (!names.length) { return (PY_WORLDS = {}); }
    const answers = path.join(OUT, 'python_answers.json');
    const made = spawnSync(process.env.PYTHON || 'python', [path.join(REPO, 'tests', 'net_guard.py'), '-m', 'tests.python_words', '--answers'],
      { cwd: REPO, env: Object.assign({}, process.env, { PYTHONIOENCODING: 'utf-8' }), encoding: 'utf8', windowsHide: true, maxBuffer: 64 * 1024 * 1024 });
    if (made.status !== 0) { throw new Error('tests/python_words.py --answers: ' + made.stderr.slice(-2000)); }
    fs.writeFileSync(answers, made.stdout);
    const run = spawnSync(process.execPath, [path.join(REPO, 'tests', 'page_words.js'), path.join(REPO, 'usage_monitor', 'webui'), '--worlds',
      names.map((name) => 'python:' + name).join(','), '--python', answers], { cwd: REPO, env: Object.assign({}, process.env, { TZ: 'UTC' }),
      encoding: 'utf8', windowsHide: true, maxBuffer: 256 * 1024 * 1024 });
    if (run.status !== 0) { throw new Error('page_words.js --worlds python: ' + run.stderr); }
    PY_WORLDS = JSON.parse(run.stdout);
  }
  return PY_WORLDS;
}

/* Routes that answer the page as tests/page_words.js's small server answers one of #102's cases: the case's state (the look's
 * theme and the language from the dev server), each report (its answer in live.answers, which a step may change), the form
 * pages' routes where the case has them (else the dev server's), the update buttons' answers, the export route's and the update
 * status a 404 as the small server's. */
function pythonRoutes(w, live) {
  const settings = JSON.parse(JSON.stringify(w.state.settings));
  return async (page) => {
    await page.route('**/api/**', async (r) => {
      const where = new URL(r.request().url()).pathname;
      const post = r.request().method() === 'POST';
      try {
        if (where === '/api/state') {
          const res = await r.fetch();
          if (res.status() !== 200) { return await r.fulfill({ response: res }); }
          const got = await res.json();
          const body = JSON.parse(JSON.stringify(w.state));
          body.theme = got.theme;
          body.locale = got.locale;
          body.settings = Object.assign(JSON.parse(JSON.stringify(settings)), { theme_id: got.settings.theme_id,
            theme_variant: got.settings.theme_variant, theme_mode: got.settings.theme_mode });
          return await r.fulfill({ status: 200, contentType: 'application/json', headers: { 'Cache-Control': 'no-store' }, body: JSON.stringify(body) });
        }
        if (where.startsWith('/api/analytics/')) {
          const report = where.split('/').pop();
          return w.reports[report] ? await answerWith(r, live.answers[report], w.reports[report]) : await r.continue();
        }
        if (where === '/api/themes') { return w.themesAnswer ? await answerWith(r, w.themesAnswer, null) : await r.continue(); }
        if (where === '/api/refresh' && post) { return await answerWith(r, w.refreshAnswer, { ok: true }); }
        if (where.startsWith('/api/update/') && post && w.python) {
          return await answerWith(r, w.updateAnswers[where.split('/').pop()], { ok: true, result: {} });
        }
        if (where === '/api/update/status') { return await answerWith(r, { status: 404, body: { error: 'not found' } }, null); }
        if (where === '/api/export') { return await answerWith(r, w.exportAnswer || { status: 404, body: { error: 'not found' } }, null); }
        if (where === '/api/guard' && w.guard) { return await answerWith(r, w.guardAnswer, w.guard); }
        if (where === '/api/guard/resume' && post && w.guard) { return await answerWith(r, w.resumeAnswer, { ok: true }); }
        if (where === '/api/guard/setup' && post && w.guard) { return await answerWith(r, w.setupAnswer, w.setupResult); }
        if (where === '/api/supporters' && w.supporters) { return await answerWith(r, w.supportersAnswer, w.supporters); }
        if (where === '/api/settings' && post && w.settingsAnswer) { return await answerWith(r, w.settingsAnswer, null); }
        if (where === '/api/settings' && post) {
          const patch = JSON.parse(r.request().postData() || '{}');
          Object.assign(settings, patch);
          return await r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true, applied: patch, settings }) });
        }
        return await r.continue();
      } catch (e) {
        return undefined;                         // the page closed while the answer was on its way
      }
    });
  };
}

/* One of #102's cases' steps on page hash, as tests/page_words.js takes them: the save dialog's answer (the app window's
 * bridge, before the steps), every report's answer changed, the steps for this page, time moved on (the page's clock, as
 * capsStatesLook moves it), and fills, changes and clicks as formsSteps does them. */
async function pythonSteps(page, w, hash, live) {
  if (Object.prototype.hasOwnProperty.call(w, 'bridge')) {
    await page.evaluate((answer) => { window.pywebview = { api: { save_export: () => Promise.resolve(answer) } }; }, w.bridge);
  }
  const run = async (steps) => {
    for (const s of steps) {
      if (s.reports !== undefined) { Object.keys(w.reports).forEach((k) => { live.answers[k] = s.reports; }); }
      if (s.byPage) { await run(s.byPage[hash] || []); }
      if (s.advance) {
        await page.clock.setFixedTime(new Date(Date.parse(w.now) + s.advance));
        await page.waitForTimeout(4500);
      }
      if (s.fill || s.change || s.click) { await formsSteps(page, [s]); }
    }
  };
  await run(w.steps);
}

/* Outside English, the guard card's boxes, each written as one word of 160 letters (guardStress): the word breaks (more than one
 * line) and stays inside its box and the card (#98's rule: a word longer than its line breaks). A reading of no card, or of no
 * note or no refusal, judged nothing and fails. */
/* The one long word guardStress() writes into each guard box: GUARD_WORD (160 letters), and in Starbase twice as long, as
 * Federation's narrow Antonio holds 160 letters on one line of the box at 1200 px (QA of #73, pages-18); in Overseer too (#145:
 * its narrow face holds them on one line of the box at 1200 and 1060 px, so the word never had to break). */
const guardWord = (look) => (STARBASE_LOOKS.includes(look) || LOOK[look].settings.theme_id === 'overseer' ? CHECKS.GUARD_WORD.repeat(2) : CHECKS.GUARD_WORD);

function judgeGuardStress(where, boxes) {
  if (!boxes) { fail(`${where}/long word: no guard card was read`); return; }
  for (const kind of ['callout', 'error']) {
    if (!boxes.some((b) => b.box === kind)) { fail(`${where}/long word: no ${kind} box was read`); }
  }
  for (const b of boxes) {
    if (b.out > 0.5 || b.card > 0.5) {
      fail(`${where}/long word: one long word in a guard ${b.box} box${b.made ? ' (made for the reading)' : ''} runs ${b.out} px past it and ${b.card} px past the card`);
    } else if (b.lines < 2) {
      fail(`${where}/long word: one long word in a guard ${b.box} box takes ${b.lines} line: it did not break`);
    }
  }
  result.guard[where] = boxes;
}

/* The record step's #102 cases in a look (English, the default window): each of a case's pages afresh, answered as the record
 * was made, and every region the case keeps against #102's record, text and attributes (a chart's text as the statistics
 * record's is judged: the browser may cut a label the small DOM did not, a note). */
async function pythonRecordLook(browser, server, look) {
  const all = pythonWorlds();
  for (const name of PYTHON_RECORD_CASES) {
    const w = all['python:' + name];
    for (const hash of w.pages.filter((p) => ONLY.includes(p))) {
      const live = { answers: JSON.parse(JSON.stringify(w.answers)) };
      const { context, page, errors } = await openPage(browser, server, look, hash, { size: SIZES[0], wait: false, routes: pythonRoutes(w, live),
        clipboard: w.clipboard, clock: w.now });
      const where = `record/${look}/python:${name}/${hash}`;
      try {
        await formsSettle(page);
        await pythonSteps(page, w, hash, live);
        await formsSettle(page);
        if (look.startsWith('gates')) {
          await page.waitForFunction(() => !!window.USAGE_MONITOR_THEME_FX, null, { timeout: 15000 }).catch(() => {});
          await page.waitForTimeout(250);
        }
        const want = PY_RECORD.views[name + '|' + look + '|' + hash];
        if (!want) { if (!unrecorded(where, look, "#102's record")) { fail(`${where}: #102's record has no view of it`); } } else {
          const keep = w.keep[hash];
          const kept = (region) => keep.some((k) => (k.endsWith('*') ? region.startsWith(k.slice(0, -1)) : region === k));
          // on a statistics page each chart's text is a part of its own, judged as the statistics record's (judgeStatsRegion)
          const stats = ['cost', 'efficiency', 'history'].includes(hash);
          const got = Object.fromEntries(Object.entries(await page.evaluate(CHECKS.regions, [hash, !!w.chrome, '*', stats])).filter(([region]) => kept(region)));
          if (!stats) { judgeRecordRegions(where, got, want, PY_RECORD, approve101('python', name, look)); } else {
            Object.keys(want).forEach((region) => judgeStatsRegion(where, region, got[region], PY_RECORD.strings[want[region][0]], PY_RECORD.strings[want[region][1]]));
            const extra = Object.keys(got).filter((region) => !want[region]);
            if (extra.length) { fail(`${where}: regions the record does not have: ${extra}`); }
          }
        }
        result.record[where] = want ? Object.keys(want).length : 0;
      } catch (e) {
        fail(`${where}: ${String(e).split('\n')[0]}`);
      }
      if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
      await context.close();
    }
  }
}

// ── step words (#101): the boots and the CSS words ──────────────────────────────────────────────────────────────────

// English's boots and CSS words as the code at 923f04d drew them (tests/page_words.js --record-boots and tests/css_case.js
// --record-words made them on the small DOM; tests/test_motion.py and tests/test_webui.py hold the code to them there).
const BOOTS_RECORD = Object.assign(JSON.parse(fs.readFileSync(path.join(REPO, 'tests', 'fixtures', 'page_words_english_boots.json'), 'utf8')).boots,
  JSON.parse(fs.readFileSync(path.join(REPO, 'tests', 'fixtures', 'page_words_english_boots_b.json'), 'utf8')).boots);   // #81: Overseer's, option B
const CSS_WORDS = JSON.parse(fs.readFileSync(path.join(REPO, 'tests', 'fixtures', 'css_words_english.json'), 'utf8')).words;
const WORD_TOLERANCE = 0.5;                  // px a word may run past its room (a rounding of the browser's)
// The CSS words each look draws (by WORD_HOSTS' names), which the step must find drawn somewhere in its views.
const WORDS_DRAWN = { nostromo: ['chart'], night_city: ['chip', 'active', 'update', 'brand', 'nav-top', 'nav-bottom', 'error', 'chart'] };
WORDS_DRAWN.edgerun = WORDS_DRAWN.night_city;
// The looks whose warning and critical cards on a page grid (Limits) and on the Overview (#118) draw a chip after the name:
// some view of each page must read one with its note (metaRows()), and the boots whose heading is written long outside
// English (catchBoot's stress).
const NOTE_ROWS = ['night_city', 'edgerun'];
// The boots whose words follow the window (#81, option B: Overseer's dump has 20 rows on a tall big screen, 12 on a short
// one): read as their record in the default window only, where it was made.
const SIZED_BOOTS = ['overseer'];
// #81 (option B): Overseer's prompt wraps in its column; four of its lines fit the access panel's row (test_server.py's
// PROMPT_LINES)
const PROMPT_LINES = 4;

/* A look's boot in a language at a size: the page opened afresh with motion (a new session: the boot is due) and catchBoot()
 * before the page's scripts; its kept frame (bootCaught()). Every word element of the boot inside its room (WORD_TOLERANCE),
 * outside English each element written long (the frame's stress: night_city's heading, and its link name where it shows) on
 * more than one line and inside its room, and in English the frame's words as drawn equal the boots record's. */
async function bootView(browser, server, lang, look, size) {
  const where = `words/${lang}/${look}/boot/${sizeName(size)}`;
  if (LOOK[look].settings.theme_id === 'starbase') {        // its opening flies the header's glyph and one flash: it has no words (#68)
    if (!UNRECORDED.has(`boot|${look}`)) { UNRECORDED.add(`boot|${look}`); notes.push(`${where}: Starbase's opening draws no words (#68): no boot to read`); }
    return;
  }
  const { context, page, errors } = await openPage(browser, server, look, 'overview', { size, reduced: false, wait: false, init: [CHECKS.catchBoot] });
  try {
    await page.waitForFunction(() => !!(window.__bootCatch && window.__bootCatch.frame), null, { timeout: 15000 }).catch(() => {});
    const caught = await page.evaluate(CHECKS.bootCaught);
    const frame = caught.frame;
    if (!frame) {
      fail(`${where}: no boot was caught (began: ${caught.began}, reduced motion: ${caught.reduced})`);
    } else {
      if (frame.theme !== LOOK[look].settings.theme_id) { fail(`${where}: the boot caught is ${frame.theme}'s`); }
      if (lang === 'en' && frame.text !== BOOTS_RECORD[kin(look)].text && (SIZED_BOOTS.indexOf(kin(look)) < 0 || sizeName(size) === sizeName(SIZES[0]))) {
        fail(`${where}: the boot reads ${JSON.stringify(frame.text).slice(0, 300)}, the record ${JSON.stringify(BOOTS_RECORD[kin(look)].text).slice(0, 300)}`);
      }
      if (!frame.words.length) { fail(`${where}: no word element of the boot was measured`); }
      frame.words.filter((w) => w.past > WORD_TOLERANCE).forEach((w) => fail(`${where}: ${w.sel} "${w.text.slice(0, 60)}" runs ${w.past} px past its room`));
      frame.words.filter((w) => w.sel === '.ov-b-ask' && w.lines > PROMPT_LINES).forEach((w) =>
        fail(`${where}: the prompt "${w.text.slice(0, 60)}" takes ${w.lines} lines; ${PROMPT_LINES} fit its row`));
      if (lang !== 'en') {
        frame.stress.filter((w) => w.lines < 2 || w.past > WORD_TOLERANCE).forEach((w) =>
          fail(`${where}: ${w.sel} written long takes ${w.lines} line(s) and runs ${w.past} px past its room (it wraps inside it)`));
        if (frame.theme === 'night_city' && !frame.stress.some((w) => w.sel === '.nc-b-title')) {
          fail(`${where}: the heading was not written long`);
        }
      }
    }
    result.words[where] = frame ? { words: frame.words.length, lines: frame.words.map((w) => w.lines), stress: frame.stress } : null;
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

/* The CSS words a view draws, at each size: each word's widest word inside its room, its host and its box (a card, the banner,
 * the theme card, the header bar, the nav) not run past, a chip's or a plate's word on one line (wordHosts()). In English,
 * the look's words as drawn equal the CSS words record's (readWords(), on its hosts or ones made for the reading). */
async function wordsView(browser, server, lang, look, state, hash, opts, seen) {
  const at = `words/${lang}/${look}/${state}/${hash}`;
  const { context, page, errors } = await openPage(browser, server, look, hash, Object.assign({ size: SIZES[0] }, opts.open || {}));
  try {
    if (opts.world) {
      await formsSettle(page);
      await formsSteps(page, opts.world.steps);
      await formsSettle(page);
    }
    if (opts.ready) { await page.waitForFunction(opts.ready, null, { timeout: 15000 }).catch(() => {}); await page.waitForTimeout(400); }
    if (lang === 'en' && opts.record) {
      const entries = CSS_WORDS.filter((w) => w.look === look);
      const got = await page.evaluate(CHECKS.readWords, entries.map((w) => [w.host, w.pseudo]));
      entries.forEach((w, i) => {
        if (got[i].drawn !== w.drawn || got[i].case !== w.case) {
          fail(`${at}: ${w.selector} draws "${got[i].drawn}" (${got[i].case}), the record "${w.drawn}" (${w.case})`);
        }
      });
    }
    for (const size of SIZES) {
      await page.setViewportSize({ width: size[0] - FRAME[0], height: size[1] - FRAME[1] });
      await page.waitForTimeout(400);
      const where = `${at}/${sizeName(size)}`;
      const found = await page.evaluate(CHECKS.wordHosts, CHECKS.WORD_HOSTS);
      found.forEach((w) => {
        (seen[look] = seen[look] || new Set()).add(w.word);
        const what = `${where}: ${w.word} "${w.text}" (${w.at})`;
        if (w.widest > w.room + WORD_TOLERANCE) { fail(`${what}: a word ${w.widest} px wide in ${w.room} px`); }
        if (w.out > 1) { fail(`${what}: runs ${w.out} px past its host`); }
        if (w.past > 1) { fail(`${what}: its host runs ${w.past} px past the box`); }
        if (w.one && w.lines !== null && w.lines > 1) { fail(`${what}: takes ${w.lines} lines (it keeps one)`); }
      });
      const rows = await page.evaluate(CHECKS.metaRows);
      rows.forEach((row) => {
        (seen[look] = seen[look] || new Set()).add('note row');
        if (hash === 'overview') { seen[look].add('note row on the Overview'); }          // #118
        if (row.held) { seen[look].add('held note row'); }                                // #128
        if (lang !== 'en' && !row.own) {
          fail(`${where}: ${row.at}'s note sits beside its name (${row.by} px from its foot; it takes a line of its own)`);
        }
      });
      result.words[where] = rows.length ? { hosts: found, rows } : found;
    }
  } catch (e) {
    fail(`${at}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

/* A scenario's views of the CSS words in a look (the looks that draw some): warning and critical, the limit cards' chips on
 * Overview and Limits; normal, Settings' theme card, a field's error (the forms record's field-cap-high) and the charts held
 * before their reports (Overview, Cost and History, the reports never answered); "update", the banner on Overview. */
async function wordsLook(browser, server, lang, look, scenario, seen) {
  if (!WORDS_DRAWN[look]) { return; }
  const held = { open: { wait: false, routes: async (page) => { await page.route('**/api/analytics/**', () => {}); } },
    ready: () => !!document.querySelector('.nm-chart-host[data-fx-pend="chart"]') };
  if (scenario === 'warning' || scenario === 'critical') {
    for (const hash of PAGES) { await wordsView(browser, server, lang, look, scenario, hash, { record: scenario === 'warning' && hash === 'overview' }, seen); }
  } else if (scenario === 'update') {
    await wordsView(browser, server, lang, look, scenario, 'overview', { ready: () => !!document.querySelector('.nm-update') }, seen);
  } else {
    if (FORM_PAGES.includes('settings')) {
      await wordsView(browser, server, lang, look, scenario, 'settings', {}, seen);
      const w = worlds()['forms:field-cap-high'];
      await wordsView(browser, server, lang, look, 'forms:field-cap-high', 'settings', { world: w, open: { wait: false, routes: formsRoutes(w),
        clipboard: w.clipboard, clock: w.now } }, seen);
    }
    for (const hash of ['overview', 'cost', 'history'].filter((h) => ONLY.includes(h))) {
      await wordsView(browser, server, lang, look, 'held', hash, held, seen);
    }
    // #128: the limit cards the usage guard holds on (the routed guard-held state), whose chip in a look of NOTE_ROWS is the
    // cap they reached, an element of its own in the CSS word's place: its note keeps a line of its own outside English
    if (NOTE_ROWS.includes(look)) {
      const routes = (page) => ROUTES['guard-held'].route(page, {});
      for (const hash of PAGES) { await wordsView(browser, server, lang, look, 'guard-held', hash, { open: { routes } }, seen); }
    }
  }
}

/* Each look that draws CSS words drew every one of them in some view of the step, and a look of NOTE_ROWS showed a warning or
 * critical card of a page grid with its note ('note row', metaRows()), one of the Overview (#118), and one the usage guard
 * holds on, its chip the cap (#128). */
function judgeWordsSeen(lang, seen) {
  LOOKS.filter((look) => WORDS_DRAWN[look]).forEach((look) => {
    const notes = NOTE_ROWS.includes(look) ? ['note row', ...(PAGES.includes('overview') ? ['note row on the Overview'] : []),
      ...(PAGES.length ? ['held note row'] : [])] : [];
    const want = WORDS_DRAWN[look].concat(notes);
    const missing = want.filter((word) => !(seen[look] && seen[look].has(word)));
    if (missing.length) { fail(`words/${lang}/${look}: never drawn in the step's views: ${missing.join(', ')}`); }
  });
}

// ── step pin: Settings' status line in view (#123) ───────────────────────────────────────────────────────────────────

const RECORD_PIN = opt('record-pin', '');
const PIN_SCALES = list('pin-scales', '100,125,150').map(Number);
// English's status line as the code at c07f51d drew it, before #123 (a copy made with git archive): made by this step with
// --record-pin, never re-recorded. Its empty line (style, attributes, height, slot) and its saved line's words.
const PIN_RECORD_FILE = path.join(REPO, 'tests', 'fixtures', 'status_line_english.json');
const PIN_RECORD = !RECORD_PIN && fs.existsSync(PIN_RECORD_FILE) ? JSON.parse(fs.readFileSync(PIN_RECORD_FILE, 'utf8')) : null;
const PIN_SWITCH = '#main input[data-key="float_text_fx"]';     // the save: this switch turned twice, back as it was
const PIN_LONG_LINES = 4;                                       // Tab again with a line this many lines long
const PIN_NEXT_THEME = { nostromo: 'night_city', night_city: 'gates', gates: 'nostromo', starbase: 'nostromo', overseer: 'nostromo' };   // #145: Overseer's too
const pinMade = {};
const pinShares = [];
const pinSeen = {};                                             // per language: views, and views with the line out of view
const pinR2 = (x) => Math.round(x * 100) / 100;

/* A window at a display scaling, as WebView2 lays out its page: the frame off, the rest over the scaling (CSS px). */
const pinViewport = (size, scale) => [Math.round((size[0] - FRAME[0]) * 100 / scale), Math.round((size[1] - FRAME[1]) * 100 / scale)];

/* Settings in a look, at a viewport and a device pixel ratio of its own (openPage's are a window's at 100 %). */
async function pinOpen(browser, server, look, viewport, scale, motion) {
  const context = await browser.newContext({ viewport: { width: viewport[0], height: viewport[1] }, deviceScaleFactor: scale / 100,
    reducedMotion: motion ? 'no-preference' : 'reduce', timezoneId: ZONE, locale: 'en-US' });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  page.on('console', (m) => {
    if (m.type() === 'error' && !/Failed to load resource|ERR_FAILED|ERR_CONNECTION_REFUSED|net::/.test(m.text())) { errors.push(m.text()); }
  });
  const token = decodeURIComponent((/[?&]k=([^&#]+)/.exec(server.url) || [])[1] || '');
  const base = server.url.replace(/\/\?.*$/, '');
  const set = await context.request.post(base + '/api/settings', { headers: { 'X-Monitor-Token': token, 'Content-Type': 'application/json' },
    data: LOOK[look].settings });
  if (!set.ok()) { throw new Error(look + ': settings ' + set.status() + ' ' + (await set.text())); }
  await page.clock.setFixedTime(new Date(MOMENT));
  await page.goto(server.url + '#settings', { waitUntil: 'load', timeout: 30000 });
  await page.waitForFunction((id) => document.documentElement.getAttribute('data-theme') === id, LOOK[look].settings.theme_id, { timeout: 15000 });
  if (LOOK[look].settings.theme_id === 'starbase') {          // a Starbase variant changes only data-variant
    await page.waitForFunction((v) => document.documentElement.getAttribute('data-variant') === v, LOOK[look].settings.theme_variant, { timeout: 15000 });
  }
  await settle(page, motion);
  return { context, page, errors };
}

async function pinResize(page, viewport) {
  await page.setViewportSize({ width: viewport[0], height: viewport[1] });
  await page.waitForTimeout(400);
  await page.waitForFunction(CHECKS.settled, null, { timeout: 10000 }).catch(() => {});
  await page.waitForTimeout(150);
}

/* A button or switch of Settings clicked, and the save it starts awaited to its last word. */
async function pinSave(page, selector) {
  await page.evaluate(CHECKS.statusPinSaved, true);
  await page.evaluate((sel) => document.querySelector(sel).click(), selector);
  await page.waitForFunction(CHECKS.statusPinSaved, false, { timeout: 15000 });
}

async function pinAt(page, where) {
  await page.evaluate(CHECKS.statusPinScroll, where);
  await page.waitForTimeout(150);
  return Object.assign(await page.evaluate(CHECKS.statusPin), { over: await page.evaluate(CHECKS.statusPinOver) });
}

/* A control scrolled under the line's box, the control before it focused, then Tab: where the focused control sits. */
async function pinTab(page) {
  const prepared = await page.evaluate(CHECKS.statusPinFocus, 'prepare');
  if (!prepared || !prepared.found) { return Object.assign({ found: false }, prepared || {}); }
  await page.waitForTimeout(100);
  await page.keyboard.press('Tab');
  await page.waitForTimeout(250);
  return Object.assign(prepared, { after: await page.evaluate(CHECKS.statusPinFocus, 'read') });
}

/* The line's place: its height, from the lowest card's bottom to its top, from its bottom to the page's end (as #123's record
 * read it: the end at #main's scroll height, a whole px). */
const pinSlot = (r) => ({ h: r.box.h, below: pinR2(r.box.inTop - r.lastCard), toEnd: pinR2(r.scrollHeight - r.box.inBottom) });

// #144 (Chris, 2026-12-26: allow it): a named difference from #123's record, which is never re-recorded. The record was made
// with three theme cards in Settings' Theme card (Nostromo, Night City, Gates); since then Overseer's and Starbase's cards
// were added, and each made the page taller by a fraction of a px. The record's toEnd was read to #main's scroll height, a
// whole px, so where the page's height crossed a half px its end rounded the other way and the reading moved by up to 0.78 px
// with nothing on the page moved (8 readings: Nostromo, Night City and Edgerun at 1060 x 640, and the last two at 125 % in
// 720 x 480): the line's foot sits #main's bottom padding above the page's exact end in every view, before and after. So the
// step takes the page end's rounding out of today's toEnd: it is read to the page's exact end (statusPin's exactEnd), and held
// to the record's within the same 0.5 px (the record's own rounding, under half a px, stays in its values). The line's height
// (h) and its gap below the lowest card (below) are judged as before, at 0.5 px. The difference names the cards it allows: a
// Settings with a theme card that is neither the record's nor one of these fails, and so does an exact end that is not
// what the scroll height rounds (more than half a px from it), so the rounding cannot hide a part of the page it misses.
const PIN_END_ROUNDING = {
  recordThemes: ['nostromo', 'night_city', 'gates'],
  addedThemes: ['overseer', 'starbase'],
  why: "the page end's rounding, taken out of toEnd (#144): Overseer's and Starbase's theme cards, added since #123's record, made the page taller by a fraction of a px",
};
const pinEndSeen = { readings: 0, wholePxOff: 0 };          // English's empty lines held to the record, and those the whole px would fail

/* #144: the empty line's place as the step holds it to #123's record: h and below as the record read them, toEnd to the
 * page's exact end (PIN_END_ROUNDING). */
function judgePinSlot(where, e, want) {
  const slot = pinSlot(e);
  for (const k of ['h', 'below']) {
    if (Math.abs(slot[k] - want.empty[k]) > 0.5) { fail(`${where}: the empty line's ${k} is ${slot[k]} px, today's ${want.empty[k]} px`); }
  }
  const allowed = PIN_END_ROUNDING.recordThemes.concat(PIN_END_ROUNDING.addedThemes);
  const themes = e.themes || [];
  const other = themes.filter((id) => !allowed.includes(id));
  if (!themes.length || other.length) {
    fail(`${where}: Settings' theme cards are ${themes.join(', ') || 'none'}; #123's record was made with ${PIN_END_ROUNDING.recordThemes.join(', ')} ` +
      `and #144's difference names ${PIN_END_ROUNDING.addedThemes.join(', ')}${other.length ? ` (not ${other.join(', ')})` : ''}`);
  }
  if (typeof e.exactEnd !== 'number' || Math.abs(e.scrollHeight - e.exactEnd) > 0.5 + 1 / 64) {
    fail(`${where}: the page's exact end ${e.exactEnd} px is not what its scroll height ${e.scrollHeight} px rounds (${PIN_END_ROUNDING.why})`);
    return;
  }
  const toEnd = pinR2(e.exactEnd - e.box.inBottom);
  pinEndSeen.readings += 1;
  if (Math.abs(slot.toEnd - want.empty.toEnd) > 0.5) { pinEndSeen.wholePxOff += 1; }
  if (Math.abs(toEnd - want.empty.toEnd) > 0.5) {
    fail(`${where}: the empty line's toEnd is ${toEnd} px to the page's exact end (${slot.toEnd} px to its whole px), today's ${want.empty.toEnd} px`);
  }
}

/* What the record keeps of a view: the empty line and the saved line's words (read at the page's end, its own place). */
function pinRecordView(v) {
  const e = v.empty, s = v.end;
  return {
    empty: Object.assign({ style: e.style, role: e.role, live: e.live, cls: e.cls, lang: e.lang }, pinSlot(e)),
    shown: { stored: s.stored, shown: s.shown, cls: s.cls, lang: s.lang, lines: s.lines,
      words: { h: s.words.h, below: pinR2(s.words.inTop - s.lastCard), inSlot: pinR2(s.words.inTop - e.box.inTop) } },
  };
}

/* The bar at one reading: on #main's bottom edge, the room under its words, its words inside it, nothing drawn over it. */
function judgePinBar(where, at, r) {
  if (Math.abs(r.gap) > 1) { fail(`${where}: at the ${at} the line's box ends ${r.gap} px above #main's bottom edge`); }
  if (r.room < r.padBottom - 1) { fail(`${where}: at the ${at} ${r.room} px under the line's words, #main's bottom padding ${r.padBottom} px`); }
  if (r.words.top < r.box.top - 0.5) { fail(`${where}: at the ${at} the line's words start ${pinR2(r.box.top - r.words.top)} px above its box`); }
  const over = (r.hits || []).filter((h) => !h.on);
  if (over.length) { fail(`${where}: at the ${at} ${over.map((h) => h.at).join(', ')} drawn over the line`); }
  judgePinOver(where, at, r.over);
}

/* Critic 9: nothing of #main drawn over the bar (every part hit-testable, along its box) and nothing raised into its layer. */
function judgePinOver(where, at, o) {
  if (!o) { fail(`${where}: at the ${at} nothing read of what is drawn over the line`); return; }
  if (o.over.length) { fail(`${where}: at the ${at} ${o.over.join(', ')} drawn over the line (every part of #main hit-testable)`); }
  if (o.raised.length) { fail(`${where}: at the ${at} raised into the line's layer: ${o.raised.join(', ')}`); }
}

function judgePinTab(where, what, t) {
  if (!t.found && t.tried && t.skipped === t.tried) {        // a long line in a small window: nothing fits above the bar
    notes.push(`${where}: Tab${what}: no control fits between #main's top and the line's box`);
    return;
  }
  if (!t.found) { fail(`${where}: Tab${what}: no control could be scrolled under the line's box`); return; }
  const a = t.after;
  if (!a || !a.focused) { fail(`${where}: Tab${what}: nothing in #main took the focus`); return; }
  if (!a.clear || !a.inView) {
    fail(`${where}: Tab${what}: ${a.key} focused ${a.clear ? 'above #main\'s visible part' : 'under the line'} (its box ${a.top}-${a.bottom} px, the line's top ${a.barTop} px)`);
  }
}

/* One window's readings: the empty line (English: against the record), the saved line at the page's top, middle and end,
 * its words, motion, Tab, and the long line. want: the record's view (null when recording). */
function judgePin(where, lang, look, v, want) {
  const e = v.empty;
  if (!e) { fail(`${where}: no status line on Settings`); return; }
  if (e.stored !== '') { fail(`${where}: the line shows "${e.stored}" before any change`); }
  if (want) {
    for (const k of ['role', 'live', 'cls']) { if (e[k] !== want.empty[k]) { fail(`${where}: the empty line's ${k} is ${e[k]}, today's ${want.empty[k]}`); } }
    if (lang === 'en') {
      for (const [p, value] of Object.entries(want.empty.style)) {
        if (e.style[p] !== value) { fail(`${where}: the empty line's ${p} is ${e.style[p]}, today's ${value}`); }
      }
      if (e.lang !== want.empty.lang) { fail(`${where}: the empty line's lang is ${e.lang}, today's ${want.empty.lang}`); }
      judgePinSlot(where, e, want);                                 // #144: toEnd without the page end's rounding
    }
  }
  pinSeen[lang] = pinSeen[lang] || { views: 0, out: 0 };
  pinSeen[lang].views += 1;
  let out = false;
  for (const at of ['top', 'middle']) {
    const r = v[at];
    if (!r.words) { fail(`${where}: no words in the line at the ${at}`); continue; }
    if (!r.inView) {
      out = true;
      fail(`${where}: out of view at the ${at} of the page (its words ${r.words.top}-${r.words.bottom} px, #main shows ${r.visTop}-${r.visBottom} px)`);
    }
    judgePinBar(where, at, r);
  }
  if (out) { pinSeen[lang].out += 1; }
  if (v.top.alpha < 1) { fail(`${where}: the line's background is not opaque (${v.top.style['background-color']})`); }
  const end = v.end;
  if (end.words) {
    judgePinBar(where, 'end', end);
    if (end.covered.length) { fail(`${where}: at the end the line covers ${end.covered.join(', ')}`); }
    if (Math.abs(end.lastCard - e.lastCard) > 1) { fail(`${where}: the cards moved: the lowest ends at ${end.lastCard} px with a line, ${e.lastCard} px without`); }
    const taller = end.scrollHeight - e.scrollHeight;
    if (Math.abs(taller) > 2) { fail(`${where}: the page is ${Math.abs(taller)} px ${taller > 0 ? 'taller' : 'shorter'} with a line`); }
    if (want) {
      const inSlot = pinR2(end.words.inTop - e.box.inTop);
      if (Math.abs(inSlot - want.shown.words.inSlot) > 1) {
        fail(`${where}: at the end the line's words start ${inSlot} px into its empty slot, today's ${want.shown.words.inSlot} px`);
      }
      const below = pinR2(end.words.inTop - end.lastCard);
      if (lang === 'en' && Math.abs(below - want.shown.words.below) > 1) {
        fail(`${where}: at the end the line's words start ${below} px below the lowest card, today's ${want.shown.words.below} px`);
      }
    }
  }
  if (want && lang === 'en') {
    for (const k of ['stored', 'shown', 'cls', 'lang', 'lines']) {
      if (v.top[k] !== want.shown[k]) { fail(`${where}: the saved line's ${k} is ${JSON.stringify(v.top[k])}, today's ${JSON.stringify(want.shown[k])}`); }
    }
  }
  if (v.top.role !== 'status' || v.top.live !== 'polite') { fail(`${where}: the saved line's role ${v.top.role}, aria-live ${v.top.live}`); }
  if (v.fx.length) { fail(`${where}: the line moved when written: ${v.fx.join(', ')}`); }
  judgePinTab(where, '', v.tab);
  const long = v.longTop;
  if (v.long.lines < PIN_LONG_LINES) { notes.push(`${where}: the long line took ${v.long.lines} lines (${v.long.repeats} reasons)`); }
  if (!long.inView) { fail(`${where}: a ${v.long.lines}-line line runs out of view at the top (its words ${long.words.top}-${long.words.bottom} px, #main shows ${long.visTop}-${long.visBottom} px)`); }
  judgePinBar(where, `top with a ${v.long.lines}-line line`, long);
  judgePinTab(where, ` with a ${v.long.lines}-line line`, v.longTab);
}

/* Settings in a look at one display scaling, with or without motion: each window's empty line, a real save, then each
 * window's readings, judged (and in English, with --record-pin, kept for the record instead of held to it). */
async function pinLook(browser, server, lang, look, scale, motion) {
  const tag = `pin/${lang}/${look}/${scale}%` + (motion ? '/motion' : '');
  const views = SIZES.map((size) => ({ size, viewport: pinViewport(size, scale), where: `${tag}/${sizeName(size)}`, key: `${look}|${sizeName(size)}|${scale}` }));
  const { context, page, errors } = await pinOpen(browser, server, look, views[0].viewport, scale, motion);
  try {
    for (const v of views) {
      await pinResize(page, v.viewport);
      v.empty = await pinAt(page, 'top');
    }
    await pinResize(page, views[0].viewport);
    for (let i = 0; i < 2; i++) { await pinSave(page, PIN_SWITCH); }
    await page.waitForTimeout(400);
    const fx = (await page.evaluate(CHECKS.statusPin)).fx;
    for (const v of views) {
      await pinResize(page, v.viewport);
      v.top = await pinAt(page, 'top');
      v.middle = await pinAt(page, 'middle');
      v.end = await pinAt(page, 'end');
      v.tab = await pinTab(page);
      v.long = await page.evaluate(CHECKS.statusPinLong, PIN_LONG_LINES);
      v.longTop = await pinAt(page, 'top');
      v.longTab = await pinTab(page);
      await page.evaluate(CHECKS.statusPinLong, null);
      v.fx = fx;
      const recording = RECORD_PIN && lang === 'en';
      if (recording && !motion) { pinMade[v.key] = pinRecordView(v); }
      if (!recording && !PIN_RECORD) { fail(`${v.where}: no ${PIN_RECORD_FILE}`); }
      judgePin(v.where, lang, look, v, recording || !PIN_RECORD ? null : PIN_RECORD.views[v.key]);
      const share = (h) => pinR2(100 * h / v.top.clientHeight);
      pinShares.push({ where: v.where, viewport: v.viewport.join('x'), client: v.top.clientHeight, bar: v.top.box.h, share: share(v.top.box.h),
        long: v.long.lines, longBar: v.longTop.box.h, longShare: share(v.longTop.box.h), coveredAtTop: v.top.covered });
      result.pin[v.where] = { empty: v.empty, top: v.top, middle: v.middle, end: v.end, tab: v.tab, long: v.long, longTop: v.longTop, longTab: v.longTab, fx };
    }
  } catch (e) {
    fail(`${tag}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${tag}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

/* A theme card pressed on Settings (the look's next theme): its "Saved" line in view at the page's top in the new look. */
async function pinThemeView(browser, server, lang, look) {
  const next = PIN_NEXT_THEME[LOOK[look].settings.theme_id];
  const where = `pin/${lang}/${look}/theme ${next}`;
  const { context, page, errors } = await pinOpen(browser, server, look, pinViewport(SIZES[0], 100), 100, false);
  try {
    await pinSave(page, `.nm-theme[data-theme-id="${next}"]`);
    await page.waitForFunction((id) => document.documentElement.getAttribute('data-theme') === id, next, { timeout: 15000 });
    await settle(page, false);
    const r = await pinAt(page, 'top');
    if (!r.words) {
      fail(`${where}: no words in the line`);
    } else {
      if (!r.inView) { fail(`${where}: "${r.stored}" out of view at the top of the page in ${next}`); }
      judgePinBar(where, 'top', r);
    }
    result.pin[where] = r;
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

/* The owner's answer to Q1: the line clears itself. Its count runs on the page's clock (Date.now), which the stand-in holds:
 * the line stays put while the other readings are taken. Here, Settings with motion on in the first window at 100 %: the
 * empty page read, a real save (the bar's height then in #main's scroll padding), then the page's clock moved on a second at a
 * time (statusPinClock) with the page's own timers running between. hover: the pointer moved onto the bar first, 8 s that do not
 * count, then the pointer off it. */
async function pinClear(browser, server, lang, look, hover) {
  const where = `pin/${lang}/${look}/clear` + (hover ? ' with the pointer on the bar' : '');
  const { context, page, errors } = await pinOpen(browser, server, look, pinViewport(SIZES[0], 100), 100, true);
  const tick = async () => { await page.evaluate(CHECKS.statusPinClock, 1000); await page.waitForTimeout(900); };
  const words = () => page.evaluate(() => document.getElementById('set-status').textContent);
  try {
    const empty = await pinAt(page, 'top');
    for (let i = 0; i < 2; i++) { await pinSave(page, PIN_SWITCH); }
    const shown = await pinAt(page, 'top');
    const seen = { empty, shown, held: null, ticks: 0 };
    if (hover) {
      await page.mouse.move((shown.box.left + shown.box.right) / 2, (shown.box.top + shown.box.bottom) / 2, { steps: 4 });   // moved onto it
      for (let i = 0; i < 8; i++) { await tick(); }
      seen.held = await words();
      await page.mouse.move(1, 1);
    }
    for (; seen.ticks < 5; seen.ticks++) { await tick(); }
    seen.at5 = await words();
    for (; seen.ticks < 12 && (await words()); seen.ticks++) { await tick(); }
    await page.waitForTimeout(400);
    seen.after = await pinAt(page, 'top');
    judgePinClear(where, seen, hover);
    result.pin[where] = seen;
  } catch (e) {
    fail(`${where}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  await context.close();
}

/* The clear: the line still there after 5 s (and after 8 s with the pointer on it), gone after 6 to 10 (the page's timers
 * look every half second: a slow look counts at most a second), and the page the empty
 * page again: no words, the line's style, class and lang, its height, the page's height, the cards and #main's scroll padding
 * as before the save, and no animation or transition at the clear. While it showed, #main's scroll padding cleared the bar. */
function judgePinClear(where, s, hover) {
  const e = s.empty, a = s.after;
  if ((parseFloat(s.shown.scrollPadBottom) || 0) < s.shown.box.h) {          // auto: none
    fail(`${where}: #main's scroll padding ${s.shown.scrollPadBottom} with a ${s.shown.box.h} px bar`);
  }
  if (hover && !s.held) { fail(`${where}: the line cleared with the pointer on it`); }
  if (!s.at5) { fail(`${where}: the line cleared before 5 s`); }
  if (a.stored !== '') { fail(`${where}: the line still shows "${a.stored}" after ${s.ticks} s`); return; }
  if (s.ticks < 6 || s.ticks > 10) { fail(`${where}: the line cleared after ${s.ticks} s, not 6`); }
  for (const k of ['cls', 'lang', 'role', 'live', 'scrollHeight', 'scrollPadBottom']) {
    if (a[k] !== e[k]) { fail(`${where}: after the clear the ${k} is ${JSON.stringify(a[k])}, the empty page's ${JSON.stringify(e[k])}`); }
  }
  for (const [p, value] of Object.entries(e.style)) {
    if (a.style[p] !== value) { fail(`${where}: after the clear the line's ${p} is ${a.style[p]}, the empty line's ${value}`); }
  }
  if (Math.abs(a.box.h - e.box.h) > 0.5 || Math.abs(a.lastCard - e.lastCard) > 0.5) {
    fail(`${where}: after the clear the line is ${a.box.h} px and the lowest card ends at ${a.lastCard} px, empty ${e.box.h} and ${e.lastCard} px`);
  }
  const fx = a.fx.slice(s.shown.fx.length);
  if (fx.length) { fail(`${where}: the line moved as it cleared: ${fx.join(', ')}`); }
}

/* The bar's share of #main's visible part in each view (one line, and the long line), and the views out of view. */
function reportPin(lang) {
  pinShares.filter((s) => s.where.startsWith(`pin/${lang}/`)).forEach((s) => {
    console.log(`pin share ${s.where} (${s.viewport}): #main ${s.client} px, line ${s.bar} px ${s.share} %, ${s.long} lines ${s.longBar} px ${s.longShare} %` +
      (s.coveredAtTop.length ? `, covers at the top: ${s.coveredAtTop.join(' ')}` : ''));
  });
  const seen = pinSeen[lang] || { views: 0, out: 0 };
  console.log(`pin/${lang}: the line out of view at the top or the middle of the page in ${seen.out} of ${seen.views} views`);
  if (lang === 'en' && pinEndSeen.readings) {
    console.log(`pin/en: the empty line's toEnd read to the page's exact end in ${pinEndSeen.readings} views (#144's named difference: ` +
      `${PIN_END_ROUNDING.why}); ${pinEndSeen.wholePxOff} of them more than 0.5 px off the record at the page's whole px`);
  }
  result.pin.seen = pinSeen;
  result.pin.shares = pinShares;
  result.pin.endRounding = pinEndSeen;
}

/* --record-pin: English's status line, every look, window and scaling. */
function writePinRecord() {
  const file = path.resolve(RECORD_PIN);
  if (fs.existsSync(file)) { fail(`--record-pin: ${file} exists; it is never made again`); return; }
  const about = 'Settings\' status line (#set-status) in English as the dashboard drew it before #123 (the code at c07f51d, a copy ' +
    'made with git archive), in headless Chromium, by tests/browser/page_probe.js\'s pin step with --record-pin: the dev ' +
    'server\'s normal scenario, its clock and the page\'s held at ' + MOMENT + ', the page in UTC, reduced motion, every look, ' +
    'at the 1200 x 780, 1060 x 640 and 720 x 480 windows at 100, 125 and 150 % display scaling (the page at the window\'s size ' +
    'less its 16 x 39 px frame, over the scaling, at that device pixel ratio; views: look|window|scaling). empty: the line ' +
    'before any change: its computed style, role, aria-live, class and lang, its height (h) and its slot: from the lowest ' +
    'card\'s bottom to its top (below) and from its bottom to the page\'s end (toEnd). shown: after a real save (the floating ' +
    'widget\'s text effect switched twice): its text as stored and as shown, class, lang, lines, and its words\' height, from ' +
    'the lowest card\'s bottom to their top (below) and from the empty line\'s top to their top (inSlot), read at the page\'s ' +
    'end. Px to 0.01. #123 holds English\'s empty line to it, and the saved line\'s words where they sit at the end. Never ' +
    're-recorded.';
  const views = Object.keys(pinMade).sort().map((key) => ' ' + JSON.stringify(key) + ': ' + JSON.stringify(pinMade[key]));
  fs.writeFileSync(file, '{"_about": ' + JSON.stringify(about) + ',\n"views": {\n' + views.join(',\n') + '\n}}\n');
  console.log('status line record written: ' + file + ' (' + Object.keys(pinMade).length + ' views)');
}

// ── step pin-foot: a change at the window's foot keeps its switch clear of the bar (#123's review) ─────────────────────

const PIN_FOOT_SIZES = [SIZES[0], SIZES[SIZES.length - 1]];

/* The page's held clock moved on a second at a time (the page's timers running between) until the line clears or 12 s pass:
 * whether the line matched :hover first, the seconds it took, and whether it cleared. The pointer is not moved. */
async function pinFootClear(page) {
  const words = () => page.evaluate(() => document.getElementById('set-status').textContent);
  const seen = { hovered: await page.evaluate(() => document.getElementById('set-status').matches(':hover')), ticks: 0 };
  while (seen.ticks < 12 && (await words())) {
    await page.evaluate(CHECKS.statusPinClock, 1000);
    await page.waitForTimeout(600);
    seen.ticks += 1;
  }
  seen.cleared = !(await words());
  return seen;
}

/* One change at the foot: way "keys" (Tab, then Space; the pointer resting where the bar appears) or "mouse" (a click at the
 * switch's box; the pointer stays there). The switch's place before, after the line, and the clear. */
async function pinFootChange(page, way) {
  const s = await page.evaluate(CHECKS.statusPinFoot, 'prepare');
  if (!s || !s.found) { return Object.assign({ found: false }, s || {}); }
  await page.evaluate(CHECKS.statusPinSaved, true);
  if (way === 'keys') {
    await page.mouse.move(s.rest.x, s.rest.y);
    await page.keyboard.press('Tab');
    await page.waitForTimeout(150);
    s.before = await page.evaluate(CHECKS.statusPinFoot, 'read');
    await page.keyboard.press('Space');
  } else {
    await page.mouse.click(s.x, s.y);
  }
  await page.waitForFunction(CHECKS.statusPinSaved, false, { timeout: 15000 });
  await page.waitForTimeout(150);
  s.after = await page.evaluate(CHECKS.statusPinFoot, 'read');
  s.clear = await pinFootClear(page);
  return s;
}

function judgePinFoot(where, way, s) {
  if (!s.found) { fail(`${where}: ${way}: no switch could be scrolled to #main's foot`); return; }
  if (way === 'keys' && !(s.before && s.before.focused)) { fail(`${where}: ${way}: Tab did not reach ${s.key}`); return; }
  const a = s.after;
  if (!a.stored) { fail(`${where}: ${way}: no line after ${s.key} was changed`); }
  if (!a.clear || !a.inView) {
    fail(`${where}: ${way}: ${s.key} ${a.clear ? 'above #main\'s visible part' : 'under the line'} after its change (its switch ${a.top}-${a.bottom} px, the line's top ${a.barTop} px)`);
  }
  if (!a.onBox) { fail(`${where}: ${way}: ${a.hit} drawn at the centre of ${s.key}'s box after its change`); }
  if (a.checked === s.checked) { fail(`${where}: ${way}: ${s.key} not changed`); }
  if (way === 'keys' && !a.focused) { fail(`${where}: ${way}: ${s.key} lost the focus`); }
  const c = s.clear;
  if (!c.hovered) { fail(`${where}: ${way}: the pointer was not resting on the bar`); }
  if (!c.cleared) { fail(`${where}: ${way}: the line still shows after ${c.ticks} s, the pointer resting on the bar (it never moved onto it)`); }
  else if (c.ticks < 6 || c.ticks > 10) { fail(`${where}: ${way}: the line cleared after ${c.ticks} s, not 6`); }
}

/* Settings in a look at each of PIN_FOOT_SIZES: the switch at the foot changed by keys, then by the pointer (back as it was). */
async function pinFoot(browser, server, lang, look) {
  for (const size of PIN_FOOT_SIZES) {
    const where = `pin-foot/${lang}/${look}/${sizeName(size)}`;
    const { context, page, errors } = await pinOpen(browser, server, look, pinViewport(size, 100), 100, false);
    try {
      const seen = {};
      for (const way of ['keys', 'mouse']) {
        seen[way] = await pinFootChange(page, way);
        judgePinFoot(where, way, seen[way]);
      }
      if (seen.keys.found && seen.mouse.found && seen.mouse.after && seen.mouse.after.checked !== seen.keys.checked) {
        fail(`${where}: ${seen.keys.key} did not end as it was`);
      }
      result.pin[where] = seen;
    } catch (e) {
      fail(`${where}: ${String(e).split('\n')[0]}`);
    }
    if (errors.length) { fail(`${where}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
    await context.close();
  }
}

// ── step trial: the language trial's prompt (#115) ─────────────────────────────────────────────────────────────────────

// Each case: the page's language and the trial's previous language. Each language the app has words for is asked in, and is
// the one to go back to (the same cases as tests/test_server.py's TRIAL_PREVIOUS).
const TRIAL_CASES = [['en', 'fr'], ['pseudo', 'en'], ['fr', 'es'], ['es', 'tr'], ['tr', 'en']];
// starbase.css (#73) and overseer.css (#80) set the prompt's title in capitals
const TRIAL_CAPS = ['nostromo', 'night_city', 'edgerun', ...STARBASE_LOOKS, 'overseer'];
const TRIAL_SERVE = [
  'import sys, threading',
  'from datetime import datetime',
  'from usage_monitor.ui import devserver',
  'lang, previous, moment, port = sys.argv[1:5]',
  'now = datetime.fromisoformat(moment.replace("Z", "+00:00"))',
  'server, settings = devserver.make_server("normal", int(port), lang=lang, warm=True, clock=lambda: now, language_trial=previous,',
  '                                         trial_countdown_s=600)',
  'server.start()',
  'print("devserver url=" + server.url, flush=True)',
  'try:',
  '    threading.Event().wait()',
  'finally:',
  '    server.stop()',
  '    settings.close()',
].join(String.fromCharCode(10));

/* A dev server for a trial case: the page in lang, a demo trial from previous. */
function startTrialServer(lang, previous) {
  return new Promise((resolve, reject) => {
    const data = path.join(DATA, 'trial-' + (++serial));
    fs.mkdirSync(data, { recursive: true });
    const env = Object.assign({}, process.env, { USAGE_MONITOR_DEV_INSTANCE: '1', USAGE_MONITOR_APPDATA_DIR: data, PYTHONUNBUFFERED: '1' });
    delete env.USAGE_MONITOR_OFFER;                      // #115: a shell's dev offer would add Settings' Language row
    const child = spawn(process.env.PYTHON || 'python', ['-c', TRIAL_SERVE, lang, previous, MOMENT, PORT],
      { cwd: REPO, env, windowsHide: true });
    let buf = '';
    const timer = setTimeout(() => { child.kill(); reject(new Error('trial dev server did not print its address: ' + buf)); }, 90000);
    child.stdout.on('data', (d) => {
      buf += d.toString();
      const m = /url=(\S+)/.exec(buf);
      if (m) { clearTimeout(timer); resolve({ child, url: m[1].replace(/#.*$/, '') }); }
    });
    child.stderr.on('data', (d) => { buf += d.toString(); });
    child.on('exit', (code) => { clearTimeout(timer); reject(new Error('trial dev server exited early (' + code + '): ' + buf)); });
  });
}

/* The page's routes for a trial view: keep and revert answered here and recorded (the trial stays for the next view), shown
 * and hidden passed to the server (#115's F5: its trial must see them). */
function trialRoutes(said) {
  return async (page) => {
    await page.route('**/api/language/trial', async (route) => {
      let body = {};
      try { body = JSON.parse(route.request().postData() || '{}'); } catch (e) { body = {}; }
      if (body.action === 'keep' || body.action === 'revert') {
        said.push(body.action);
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true, trial: null }) });
      } else {
        await route.continue();
      }
    });
  };
}

/* What a prompt at a size must be: on screen, inside the window, nothing past its room, two halves (the previous one in its
 * language, each on a line of its own in each button), the title's case the look's. */
function judgeTrial(where, look, lang, previous, c) {
  if (!c.shown) { fail(`${where}: no prompt`); return; }
  if (!c.inside) { fail(`${where}: the prompt's box ${JSON.stringify(c.box)} leaves the window ${c.window.join('x')}`); }
  c.problems.forEach((p) => fail(`${where}: ${p}`));
  const halves = c.halves.map((h) => h.half + ':' + h.lang).join(',');
  const want = 'chosen:' + (lang === 'pseudo' ? 'en-XA' : lang) + ',previous:' + previous;
  if (halves !== want && halves !== want.replace('en-XA', 'pseudo')) { fail(`${where}: the halves are ${halves}, not ${want}`); }
  c.titles.forEach((t) => {
    const caps = TRIAL_CAPS.includes(kin(look));
    if (caps && (t.transform !== 'uppercase' || t.shown.trim() !== t.shown.trim().toLocaleUpperCase())) {
      fail(`${where}: the title "${t.shown}" is not in capitals (${t.transform})`);
    }
    if (!caps && (t.transform !== 'none' || t.shown.trim() !== t.stored.trim())) { fail(`${where}: the title shows "${t.shown}", stores "${t.stored}"`); }
  });
  c.buttons.forEach((b) => {
    if (b.spans !== 2) { fail(`${where}: ${b.action} has ${b.spans} line(s), not its two languages`); }
    if (b.spans === 2 && b.lines !== 2) { fail(`${where}: ${b.action}'s two languages share a line`); }
  });
}

// #115's review: a key as Windows sends it, its keydown and its char two input events (WM_KEYDOWN, WM_CHAR) that Chromium
// handles one at a time; Playwright's keyboard.press sends them together. Each case's second key (TRIAL_SECOND_KEY), so each
// look sees all three.
const TRIAL_KEYS = {
  Enter: { key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, nativeVirtualKeyCode: 13, text: '\r' },
  ' ': { key: ' ', code: 'Space', windowsVirtualKeyCode: 32, nativeVirtualKeyCode: 32, text: ' ' },
  Escape: { key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27, text: '' },
};
const TRIAL_SECOND_KEY = { en: 'Enter', pseudo: ' ', fr: 'Escape', es: 'Enter', tr: ' ' };
const TRIAL_CHAR_GAP_MS = 10;                                  // the first key's char after its keydown

/* One part of a key (rawKeyDown, char or keyUp) through the DevTools protocol. Esc has no char. */
async function trialKeyPart(cdp, name, part) {
  const k = TRIAL_KEYS[name];
  const event = { type: part, key: k.key, code: k.code, windowsVirtualKeyCode: k.windowsVirtualKeyCode, nativeVirtualKeyCode: k.nativeVirtualKeyCode };
  if (part === 'char' && !k.text) { return; }
  if (part === 'char') { Object.assign(event, { text: k.text, unmodifiedText: k.text }); }
  await cdp.send('Input.dispatchKeyEvent', event);
}

/* One view of a trial case: Settings opened afresh in a look, with motion or reduced. With motion, Enter ends the opening (its
 * char TRIAL_CHAR_GAP_MS later), then a second key goes down while the opening's overlay leaves and its char comes once the
 * prompt shows: neither answers it (#115's critic 1 and its review). */
async function trialView(browser, server, look, lang, previous, reduced) {
  const at = `trial/${lang}/${look}/${reduced ? 'reduced' : 'motion'}`;
  const said = [];
  const { context, page, errors } = await openPage(browser, server, look, 'settings', { size: SIZES[0], reduced, wait: false, routes: trialRoutes(said) });
  const views = [];
  try {
    const t0 = Date.now();
    let bootSeen = false;
    let pressed = false;
    let leaving = null;
    const cdp = reduced ? null : await context.newCDPSession(page);
    const second = TRIAL_SECOND_KEY[lang];
    let c = await page.evaluate(CHECKS.trialChecks);
    while (!c.shown && Date.now() - t0 < 20000) {
      if (c.bootUp) { bootSeen = true; }
      if (!reduced && c.bootUp && !pressed && await page.evaluate(() => !!(window.USAGE_MONITOR_FX && window.USAGE_MONITOR_FX.boot && window.USAGE_MONITOR_FX.boot.active))) {
        await page.waitForTimeout(250);
        await trialKeyPart(cdp, 'Enter', 'rawKeyDown');      // F1: the key that ends the opening never answers the prompt
        await page.waitForTimeout(TRIAL_CHAR_GAP_MS);
        await trialKeyPart(cdp, 'Enter', 'char');
        await trialKeyPart(cdp, 'Enter', 'keyUp');
        pressed = true;
        await page.waitForTimeout(30);
        leaving = await page.evaluate(CHECKS.trialChecks);
        await trialKeyPart(cdp, second, 'rawKeyDown');       // the review: a second key while the overlay leaves
      }
      await page.waitForTimeout(50);
      c = await page.evaluate(CHECKS.trialChecks);
    }
    if (leaving) {
      await trialKeyPart(cdp, second, 'char');               // its char once the prompt shows, on Keep
      await trialKeyPart(cdp, second, 'keyUp');
      if (!leaving.bootUp || leaving.shown) { fail(`${at}: at the second key the overlay was ${leaving.bootUp ? 'up' : 'gone'} and the prompt ${leaving.shown ? 'shown' : 'not shown'}`); }
    }
    if (c.shown && c.bootUp) { fail(`${at}: the prompt shows while the opening is up`); }
    if (!reduced && !bootSeen) { fail(`${at}: no opening played with motion`); }
    if (!reduced && !pressed) { fail(`${at}: Enter was not pressed during the opening`); }
    if (reduced && bootSeen) { fail(`${at}: an opening played under reduced motion`); }
    await page.waitForTimeout(600);
    if (said.length) { fail(`${at}: ${said.join(', ')} was sent before anyone answered`); }
    c = await page.evaluate(CHECKS.trialChecks);
    if (c.focus !== 'trial-keep') { fail(`${at}: focus is on ${c.focus}, not Keep`); }
    if (c.modal && (c.modal.role !== 'alertdialog' || c.modal.ariaModal !== 'true' || !c.modal.inert)) { fail(`${at}: the prompt is not modal: ${JSON.stringify(c.modal)}`); }
    for (const size of SIZES) {
      await resize(page, size);
      const where = `${at}/${sizeName(size)}`;
      c = await page.evaluate(CHECKS.trialChecks);
      judgeTrial(where, look, lang, previous, c);
      const long = await page.evaluate(CHECKS.trialChecks, CHECKS.TRIAL_STRESS);       // each button's first line written long
      judgeTrial(where + '/long', look, lang, previous, long);
      views.push({ size: sizeName(size), box: c.box, buttons: c.buttons, keys: c.keys, problems: c.problems,
        long: { box: long.box, buttons: long.buttons, keys: long.keys } });
      await page.screenshot({ path: path.join(OUT, `trial-${lang}-${look}-${reduced ? 'reduced' : 'motion'}-${sizeName(size)}.png`) });
    }
    await page.keyboard.press(reduced ? 'Enter' : 'Escape');
    await page.waitForTimeout(400);
    const want = reduced ? 'keep' : 'revert';
    if (said.join(',') !== want) { fail(`${at}: ${reduced ? 'Enter' : 'Esc'} sent [${said.join(', ')}], not ${want}`); }
  } catch (e) {
    fail(`${at}: ${String(e).split('\n')[0]}`);
  }
  if (errors.length) { fail(`${at}: page errors: ${errors.slice(0, 3).join(' | ')}`); }
  (result.trial = result.trial || {})[at] = views;
  await context.close();
}

/* The step: each case's dev server, each look, with motion and reduced. */
async function trialStep(browser, t0) {
  for (const [lang, previous] of TRIAL_CASES) {
    const server = await startTrialServer(lang, previous);
    try {
      for (const look of LOOKS) {
        for (const reduced of [false, true]) { await trialView(browser, server, look, lang, previous, reduced); }
      }
      console.log('trial', lang, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
    } finally {
      await stopServer(server);
    }
  }
}

// ── the run ──────────────────────────────────────────────────────────────────────────────────────────────────────────

const result = { out: OUT, widths: {}, header: {}, tabs: {}, clip: {}, caps: {}, record: {}, update: {}, motion: {}, rooms: {}, charts: {}, shift: {},
  chartLangs: {}, cuts: [], drawn: {}, headerDrawn: {}, clipDrawn: {}, marksLater: [], navAges: {}, forms: {}, guard: {}, words: {} };

(async () => {
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const t0 = Date.now();
  try {
    if (STEPS.includes('widths')) { await measureSelfCheck(browser); }
    for (const lang of LANGS) {
      if (STEPS.includes('widths')) {
        for (const scenario of SCENARIOS) {
          const server = await startServer(scenario, lang);
          try {
            for (const look of LOOKS) {
              await widthsView(browser, server, lang, look, scenario, false);
              if (scenario === 'normal') {
                for (const state of ROUTED) { await widthsView(browser, server, lang, look, state, true); }
                await formsWidthsLook(browser, server, lang, look, 'normal');           // #100
                if (PAGES.includes('overview') && SCOPED_LOOKS.includes(look)) { for (const state of SCOPED_STATES) { await scopedView(browser, server, lang, look, state); } }    // #118
                if (PAGES.includes('overview')) { await factsSweepLook(browser, server, lang, look); }    // #117
                if (PAGES.includes('overview') && lang === 'en' && FACTS_NORMAL_LOOKS.includes(look)) { await factsNormalLook(browser, server, look); }    // #117's review
              }
              console.log('widths', lang, scenario, look, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
            }
          } finally {
            await stopServer(server);
          }
        }
        // #100: Settings with the guard holding, and the sign-in help on Limits with no sign-in and with a refused one
        for (const scenario of FORM_SCENARIOS) {
          const server = await startServer(scenario, lang);
          try {
            for (const look of LOOKS) { await formsWidthsLook(browser, server, lang, look, scenario); }
            console.log('widths', lang, scenario, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
          } finally {
            await stopServer(server);
          }
        }
      }
      if (STEPS.includes('layout') && lang === 'en' && PAGES.includes('overview')) { await layoutStep(browser, t0); }    // #117, #118
      const needs = STEPS.includes('clip') || (STEPS.includes('motion') && lang !== 'pseudo') ||
        (lang === 'en' && (STEPS.includes('record') || STEPS.includes('caps'))) || STEPS.includes('header') || STEPS.includes('charts') ||
        STEPS.includes('shift') || STEPS.includes('tabs');
      if (needs) {
        const server = await startServer('normal', lang, '', lang === 'en' ? 'en' : '');          // record and caps read English's records
        try {
          for (const look of LOOKS) {
            if (STEPS.includes('header') && PAGES.includes('overview')) { await headerLook(browser, server, lang, look); }
            if (STEPS.includes('tabs')) { await tabsLook(browser, server, lang, look); }                       // #155
            if (STEPS.includes('clip') && PAGES.includes('overview')) { await clipLook(browser, server, lang, look); }
            if (STEPS.includes('record') && lang === 'en') {
              await recordLook(browser, server, look);
              await pythonRecordLook(browser, server, look);                   // #102
            }
            if (STEPS.includes('caps') && lang === 'en') {
              if (PAGES.length) { await capsStatesLook(browser, server, look); }
              await capsStatsStatesLook(browser, server, look);
              // #100: the forms record's cases, each on the page it was recorded on
              for (const name of FORM_CAPS_CASES) {
                for (const recorded of worlds()['forms:' + name].pages) {
                  if (recorded === 'overview' ? HELP && PAGES.includes('overview') : FORM_PAGES.includes(recorded)) {
                    await formsCaseLook(browser, server, look, name, recorded, 'caps');
                  }
                }
              }
            }
            if (STEPS.includes('motion') && lang !== 'pseudo') { await motionLook(browser, server, lang, look); }
            if (STEPS.includes('motion') && lang !== 'pseudo' && PAGES.includes('overview')) { await motionHeightsLook(browser, server, lang, look); }    // #118
            if (STEPS.includes('charts')) { await chartsLook(browser, server, lang, look); }
            if (STEPS.includes('shift') && STATS_PAGES.includes('cost')) { await shiftLook(browser, server, lang, look); }
            if (STEPS.includes('shift') && PAGES.includes('overview')) { await shiftOverviewLook(browser, server, lang, look); }    // #118
            console.log('steps', lang, look, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
          }
        } finally {
          await stopServer(server);
        }
      }
      if (STEPS.includes('words')) {                                     // #101
        const seen = {};
        for (const [scenario, demo] of [['normal', ''], ['warning', ''], ['critical', ''], ['update', 'ok']]) {
          // at the records' version (#81's review: Overseer's hack prints it), whatever VERSION says
          const server = await startServer(scenario === 'update' ? 'normal' : scenario, lang, demo, '', INPUTS.state.version);
          try {
            for (const look of LOOKS) {
              if (scenario === 'normal') { for (const size of SIZES) { await bootView(browser, server, lang, look, size); } }
              await wordsLook(browser, server, lang, look, scenario, seen);
            }
            console.log('words', lang, scenario, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
          } finally {
            await stopServer(server);
          }
        }
        judgeWordsSeen(lang, seen);
      }
      if (STEPS.includes('update') && lang === 'en') {
        const server = await startServer('normal', 'en', 'ok');
        try {
          for (const look of LOOKS) { await updateLook(browser, server, look); }
          console.log('update done', Math.round((Date.now() - t0) / 1000) + ' s');
        } finally {
          await stopServer(server);
        }
      }
      if (STEPS.includes('rooms') && lang === 'en') {
        const server = await startServer('normal', 'en');
        try {
          const every = Object.keys(LOOK).filter((look) => !LOOK[look].kin);          // a note's room is the narrowest of them all
          const looks = args.includes('--looks') ? LOOKS : every;
          for (const look of looks) { await roomsLook(browser, server, look); }
          judgeRooms(every.every((look) => looks.map(kin).includes(look)));
          console.log('rooms done', Math.round((Date.now() - t0) / 1000) + ' s');
        } finally {
          await stopServer(server);
        }
      }
      if (STEPS.includes('caps') && lang === 'en') {
        const server = await startServer('normal', 'en', 'ok', 'en');     // with a release on offer, as the capitals test has
        try {
          for (const look of LOOKS) {
            await capsLook(browser, server, look);
            await formsCapsLook(browser, server, look);                  // #100
          }
          console.log('caps done', Math.round((Date.now() - t0) / 1000) + ' s');
        } finally {
          await stopServer(server);
        }
      }
      if (STEPS.includes('pin')) {                                       // #123
        result.pin = result.pin || {};
        const server = await startServer('normal', lang, '', lang === 'en' ? 'en' : '');          // English's against its record
        try {
          for (const look of LOOKS) {
            for (const scale of PIN_SCALES) { await pinLook(browser, server, lang, look, scale, false); }
            if (!(RECORD_PIN && lang === 'en') && PIN_SCALES.includes(100)) { await pinLook(browser, server, lang, look, 100, true); }
            console.log('pin', lang, look, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
          }
          if (!(RECORD_PIN && lang === 'en') && LOOKS.length) { await pinThemeView(browser, server, lang, LOOKS[0]); }
          if (!RECORD_PIN) { for (const look of LOOKS) { await pinClear(browser, server, lang, look, look === LOOKS[0]); } }
        } finally {
          await stopServer(server);
        }
        reportPin(lang);
        if (RECORD_PIN && lang === 'en') { writePinRecord(); }
      }
      if ((STEPS.includes('pin') || STEPS.includes('pin-foot')) && !RECORD_PIN) {     // #123's review
        result.pin = result.pin || {};
        const server = await startServer('normal', lang);
        try {
          for (const look of LOOKS) { await pinFoot(browser, server, lang, look); }
        } finally {
          await stopServer(server);
        }
        console.log('pin-foot', lang, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
      }
      if (STEPS.includes('odometer') && STATS_PAGES.includes('history')) {     // #122
        if (lang === LANGS[0] && !RECORD_ODOMETER) { await odometerSelfCheck(browser); }
        const server = await startServer('normal', lang);
        try {
          for (const look of LOOKS) { await odometerLook(browser, server, lang, look); }
          console.log('odometer', lang, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
        } finally {
          await stopServer(server);
        }
      }
      if (STEPS.includes('sidebar') && PAGES.includes('overview')) {          // #124
        const server = await startServer('normal', lang);
        const classic = await classicBrowser();
        try {
          const looks = LOOKS.filter(hasSidebar);
          if (looks.length < LOOKS.length && lang === LANGS[0]) { notes.push(`sidebar: ${LOOKS.filter((look) => !hasSidebar(look)).join(', ')}: no sidebar (its tabs stand over the page): not read`); }
          for (const look of looks) { await sidebarLook(browser, 'hidden', server, lang, look); }
          if (classic) { for (const look of looks) { await sidebarLook(classic, 'classic', server, lang, look); } }
          if (classic && !RECORD_SIDEBAR) { for (const look of looks) { await sidebarJitter(classic, server, lang, look); } }
          Object.keys(sidebarSeen).forEach((why) => { notes.push(`sidebar/classic/${lang}: a known fault in ${sidebarSeen[why]} windows: ${why}`); delete sidebarSeen[why]; });
          console.log('sidebar', lang, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
        } finally {
          if (classic) { await classic.close(); }
          await stopServer(server);
        }
      }
    }
    if (STEPS.includes('subtabs') && PAGES.includes('overview')) {          // #126: its own languages and looks
      const langs = args.includes('--langs') ? LANGS : SUBTAB_LANGS;
      const looks = args.includes('--looks') ? LOOKS : SUBTAB_LOOKS;
      for (const lang of langs) {
        const server = await startServer('fable', lang);
        try {
          for (const look of looks) {
            await subtabsLook(browser, server, lang, look);
            await subtabsFirstPaint(browser, server, lang, look);
          }
          console.log('subtabs', lang, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
        } finally {
          await stopServer(server);
        }
        for (const state of SUBTAB_STATES.filter((s) => !s.langs || s.langs.includes(lang))) {   // #126's review
          const other = await startServer(state.scenario, lang, '', '', '', state.moment);
          try {
            for (const look of looks) { await subtabsStateLook(browser, other, state, lang, look); }
            console.log('subtabs', state.name, lang, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
          } finally {
            await stopServer(other);
          }
        }
      }
      judgeSubtabKnown(langs, looks);
    }
    if (STEPS.includes('cost') && PAGES.includes('overview')) {             // #112: its own languages, COST_LANGS
      const wrong = RECORD_COST ? [] : costJudgeSelfCheck();
      wrong.forEach((why) => fail(`cost: the judge's self-check: ${why}`));
      if (RECORD_COST && fs.existsSync(path.resolve(RECORD_COST))) {
        fail(`--record-cost: ${path.resolve(RECORD_COST)} exists; it is never made again`);
      } else {
        for (const lang of args.includes('--langs') ? LANGS : COST_LANGS) {
          const server = await startServer('normal', lang);
          try {
            for (const look of LOOKS) { await costLook(browser, server, lang, look); }
            if (!RECORD_COST) {                                               // stage b: the routed states and the frames
              for (const look of LOOKS) { await costRoutedLook(browser, server, lang, look); }
              if (COST_BILLING_LANGS.includes(lang)) {
                for (const look of LOOKS) {
                  for (const size of COST_BILLING_SIZES) { await costFramesLook(browser, server, lang, look, 'billing', size, false); }
                }
                if (lang === 'es' && LOOKS.includes('nostromo')) { await costFramesLook(browser, server, lang, 'nostromo', 'billing', [1200, 780], true); }
              }
              if (COST_MOTION_LANGS.includes(lang)) {
                for (const look of LOOKS) {
                  for (const size of COST_BILLING_SIZES) { await costFramesLook(browser, server, lang, look, 'motion', size, true); }
                }
              }
            }
            console.log('cost', lang, 'done', Math.round((Date.now() - t0) / 1000) + ' s');
          } finally {
            await stopServer(server);
          }
        }
      }
    }
    if (TRIAL_STEP) { await trialStep(browser, t0); }                 // #115
  } finally {
    await browser.close();
  }
  if (RECORD_CHARTS && STEPS.includes('charts')) { writeChartRecord(); }
  if (RECORD_ODOMETER) { writeOdometerRecord(); }                                 // #122
  if (RECORD_SIDEBAR) { writeSidebarRecord(); }                                   // #124
  if (RECORD_COST && STEPS.includes('cost') && !fs.existsSync(path.resolve(RECORD_COST))) { writeCostRecord(); }    // #112
  result.failures = failures;
  result.notes = notes;
  if (result.cuts.length) { console.log('designed cuts that fired (passed):', result.cuts.length); }
  for (const d of OVERSEER_DRAWN.filter((x) => result.drawn[x.sel])) {     // #145
    console.log(`Overseer's drawn metal, passed (its words inside): ${d.sel.replace(/^:root\S+ /, '')} ${result.drawn[d.sel]}`);
  }
  for (const [at, n] of Object.entries(result.headerDrawn)) {             // #150
    console.log(`Overseer's drawn metal in the header step, passed (its parts and words inside): ${at} ${n}`);
  }
  for (const [why, n] of Object.entries(costSeen)) { console.log(`the cost step's known fault (${why}): seen in ${n} views`); }
  for (const [card, n] of Object.entries(result.clipDrawn)) {               // #150
    console.log(`the clip step's framed cards, past their inner box but inside their frame (CLIP_FRAMED): ${card} ${n}`);
  }
  if (result.marksLater.length) {                                                 // #136's marks, counted until #136
    const byLook = {};
    for (const m of result.marksLater) { byLook[m.look] = (byLook[m.look] || 0) + 1; }
    console.log(`#136's marks touching the frame of a chip, plate or key (counted, not failed, until #136): ${result.marksLater.length} ` +
      `(${Object.entries(byLook).map(([look, n]) => `${look} ${n}`).join(', ')})`);
  }
  if (Object.keys(result.navAges).length) { console.log('data age beside the tabs (#158), views:', JSON.stringify(result.navAges)); }
  notes.forEach((n) => console.log('NOTE', n));
  result.seconds = Math.round((Date.now() - t0) / 1000);
  fs.writeFileSync(path.join(OUT, 'page_probe.json'), JSON.stringify(result, null, 1));
  console.log('screens and page_probe.json in ' + OUT);
  console.log(failures.length ? 'VERDICT: FAIL (' + failures.length + ')' : 'VERDICT: PASS');
  if (failures.length) { process.exitCode = 1; }
})().catch((e) => { console.error(e); process.exit(1); });
