# Turkish (tr): glossary and reviewer's notes

Turkish is written once for every Turkish Windows. Dates, times, numbers and money follow each person's Windows region: they arrive inside placeholders and never sit in the catalog. The catalog is `usage_monitor/webui/i18n/tr.json`; the installer's messages are in `installer-messages/tr.isl`.

Turkish is not offered in the app yet. It is offered after the read-through (#107). This file lists the words the translation uses and why, the places where a word was shortened to fit, and the questions for the reviewer. The translation itself is ticket #106. The project's decisions for Turkish, which are final:

- **Register: `siz` (formal).** Sentences use the polite imperative; buttons and menu commands use the short command form Turkish Windows writes on its own buttons.
- **Turkish punctuation.**
- **A long region format in a tight widget box keeps the box's designed give-way** (leave a part out, cut with an ellipsis, drop a part) **with the natural word.** Each case is listed under "Widget boxes that give way", with the shorter word that was not taken.
- **The glossary and the reviewer's questions live in this file.**
- **The reader goes through a copy of the app running in Turkish.** The questions below name the key, so each can be found on the screen it appears on.

A few notes on reading it:

- English examples are the English catalog's values; Turkish examples are the Turkish catalog's values, checked key by key.
- Keys a look draws in capitals are stored in capitals in the catalog, and the widget keys here are quoted as stored (`ESKİ`, `EŞİK {percent}`). Elsewhere the file writes a word in natural case.
- Turkish has no grammatical gender, so the Terms table has no gender column. What matters instead is the ending a word takes, and on which word: see "Suffixes and names".
- Where a table gives a word that is not in the catalog (a word not taken, a form that was shortened), it is a word of this file, not a catalog value.

## Style rules

1. **Register: `siz`.** A sentence that tells the reader what to do takes the polite imperative: `PowerShell'i açın`, `Claude Code'a mesaj gönderin`. Never the `sen` form in a sentence. `Lütfen` only where English says please. No word agrees with the reader, whose gender is unknown.
2. **Buttons and menu commands take the short form Turkish Windows writes on its buttons:** the verb stem (`Uygula`, `Yenile`, `Şimdi güncelleştir`, `Kur`, `Şimdi sürdür`, `Panoyu aç`, `Düzey ekle`) or Windows' own noun (`Çıkış`, `İptal`). Settings' row titles and the help lines English writes as commands for a switch take the same short form, as Windows writes its own settings: `settings.row.show_taskbar.help`: "Show the strip beside the clock." → "Şeridi saatin yanında göster.". An instruction a widget shows is a sentence to the reader: `widget.nostromo.auth.no_login.line2`: "OPEN THE DASHBOARD" → "PANOYU AÇIN".
3. **Labels carry no possessive of the reader** (no `-ım`, `-ın`, `-ımız`, `-ınız`): `overview.cost.your_plan`: "Your plan" → "Geçerli plan", not `Planınız`. The compound ending of a noun compound is grammar, not a possessive, and stays: `settings.guard.row.guard_session_cap.title`: "Session cap" → "Oturum eşiği", `settings.guard.title`: "Usage guard" → "Kullanım bekçisi", `signin.missing.title`: "No Claude sign-in yet" → "Henüz Claude girişi yok".
4. **Never an ending of any kind on a placeholder whose value varies.** The ending follows the value's last vowel and final sound (`Haiku'da`, `Opus'ta`), which cannot be known. The wording puts a noun after the placeholder and the noun takes the ending, or uses a postposition that takes nothing on a name (`için`, `ile`; after a duration `önce`, `sonra`), or a label and a colon. `{time}`, `{clock}` and `{reset}` never take `'de`, `'te` or `'e kadar`. "Suffixes and names" gives the noun for each placeholder.
5. **A suffix after a fixed placeholder is allowed and listed.** `{product}` is always Claude Code, so `{product}'a`, `'u`, `'da`, `'un` are written; every such key is listed in "Suffixes and names". `{app}` is Claude Usage Monitor and takes none; where a sentence needs an ending, `{app} uygulaması` takes it.
6. **A kept name written in the text takes its suffix after an apostrophe, U+0027, by its sound:** `overview.cost.no_multiple`: "Set the plan price in Settings to see the multiple." → "Katı görmek için plan fiyatını Ayarlar'da belirleyin.", `status.detail.offline`: "Usage API unreachable ({reason})" → "Kullanım API'sine ulaşılamıyor ({reason})", `signin.expired.refused`: "Only a new sign-in fixes this. Run {command} in PowerShell, type {login} and sign in, then press {check}." → "Bunu yalnızca yeni bir giriş düzeltir. PowerShell'de {command} komutunu çalıştırın, {login} yazıp giriş yapın, ardından {check} öğesine tıklayın.". One apostrophe everywhere; the installer's messages use it too.
7. **Sentence case.** Only the first word and names take a capital: `shell.nav.cost`: "Cost & value" → "Maliyet ve değer". `ve` is written instead of `&`.
8. **Turkish punctuation:** no space before `:`, `;`, `?` or `!`. Quotation marks only where English has them. A file-type filter label has no apostrophe and no other punctuation: `history.export.csv.filter`: "CSV file (*.csv)" → "CSV dosyası (*.csv)".
9. **Figures, units of time and money are never typed in the catalog:** they arrive filled in. A percent written in the text itself puts its sign first: `settings.alerts.levels.remove`: "Remove the {level} percent level" → "%{level} düzeyini kaldır". `MB` stays `MB`. Durations are written in the reader's units (`23sa 59dk`, `1sa 10dk`; question 80).
10. **`…` only where English stores it** (for example `settings.guard.live.resuming`: "Resuming…" → "Sürdürülüyor…"); the catalog never types `...`. Three installer messages keep the three dots English writes (`TakingOutOfClaudeCode`, `WebView2Checking`, `WebView2Installing`), as Inno Setup's Turkish pages do.
11. **Capitals.** A key stored in capitals is written with Turkish letters: `i` becomes `İ` and `ı` becomes `I` (`ESKİ`, `ÇEVRİMDIŞI`). There is never a combining dot (U+0307). See "Suffixes and names".
12. **Plurals** have two forms, `one` and `other`. The text is the same in both, with the noun singular after the number (`{count} oturum`, `cost.requests`: "{count} requests" → "{count} istek"); every form keeps `{count}`, except the two update toasts about tools and waits, which may drop it in `one`, as English does.
13. **No English abbreviation and no invented short form.** English's `Tok`, `RST`, `pts` and `API-equiv.` become Turkish's own: `overview.burn.unit`: "Tok / min" → "Jeton / dk", `cost.head.api_equiv`: "API-equiv." → "API fiyatıyla", and `puan` written whole for `pts`. The standard abbreviations are `sa`, `dk`, `sn` and `g`; in the widgets' window tags, CLDR's narrow units the widgets' own durations already write (`5S`, `7G`). An abbreviation is the last option before a cut (#152's give-way rule, its fourth step), and never in a title or a heading (Microsoft's Turkish style guide, 4.1.1). A long word in a place that may take two lines may be hyphenated instead.
14. **Turkish words run long, and a chip's word never wraps.** Where a box is tight the catalog uses a measured word (`AĞ YOK`, `OKUNUYOR`, `ASKIDA`, `MOLA`) and no other; see "Shortened to fit".
15. **Edge spaces and gaps are copied exactly from English**, wherever English has a leading or trailing space or a double gap: `page.night_city.error.mark`: "Err // " → "Hata // " ends with a space; `page.nostromo.boot.mark`: "Claude Usage Monitor  //  Onboard Computer" → "Claude Usage Monitor  //  Onboard Computer" has two spaces each side of `//`.

## Terms

Each row is one app term. "Short form" appears only where a box needs one: a standard Turkish abbreviation, CLDR's narrow unit, or the measured word Turkish itself puts on a tag.

| English term | Sense in this app | Turkish | Short form | Examples | Why |
|---|---|---|---|---|---|
| usage | how much of the plan's limits is used; the usage API | kullanım; usage API → kullanım API'si | | `shell.refresh.title`: "Fetch the latest usage now" → "En son kullanımı şimdi al"; `status.detail.loading`: "Loading usage" → "Kullanım yükleniyor"; `settings.guard.title`: "Usage guard" → "Kullanım bekçisi" | Windows' word for the use of a quota (`Veri kullanımı`). `tüketim` is the burn rate's. The brand marks `tray.tip.lead`, `page.night_city.nav.top` and `page.night_city.brand` keep "Claude usage", "Usage" and "NC//USAGE" as written |
| tokens | the units the API counts | jeton (pl. jetonlar); singular after a number | | `cost.head.tokens`: "Tokens" → "Jeton"; `overview.burn.unit`: "Tok / min" → "Jeton / dk"; `efficiency.thinking.tokens`: "Thinking tokens" → "Düşünme jetonları"; `history.odometer.output`: "{count} output tokens" → "{count} çıktı jetonu" | the Turkish reader (2026-12-11)'s word, over Microsoft's `belirteç`. A sign-in token stays `belirteç` (the four "missing or wrong token" messages). The column head takes the singular |
| cost | money figures, API-priced | maliyet | | `shell.nav.cost`: "Cost & value" → "Maliyet ve değer"; `cost.by_model.meta`: "share of cost" → "maliyet payı"; `efficiency.productivity.cost_pr`: "Cost per PR" → "PR başına maliyet" | Microsoft's word. The nav tab's words are 7, 2 and 5 capitals against its about 11 (#141, #155): two lines, no word broken |
| API-equivalent | what the same tokens would cost at the API's list prices | API fiyatıyla (invariable); at list prices → API liste fiyatlarıyla | | `cost.api_equivalent`: "{amount} API-equivalent" → "API fiyatıyla {amount}"; `heading.cost.sub`: "API-equivalent at list prices. Not what your plan bills." → "API liste fiyatlarıyla. Planınızın faturalandırdığı tutar değildir."; `cost.head.api_equiv`: "API-equiv." → "API fiyatıyla" | Says what English means in Turkish word order and takes no ending, so it stands before or after any figure. The column head is two words (3 and 9 capitals): one line in the 104 px sessions table, two at the windows table's narrowest, which its note allows. The literal `API eşdeğeri` is a question |
| weekly | the 7-day limit | haftalık; 7-day → 7 günlük | 7G (the strips' window tag) | `limit.name.scoped`: "{name} weekly" → "{name} haftalık"; `limit.meta.weekly`: "7-day window" → "7 günlük dönem"; `tray.tip.weekly`: "weekly {percent}" → "haftalık {percent}" | One form and no agreement, and `{name} haftalık` puts nothing on the name. Fits every widget row measured (Night City 62.6 of 137.4 px) and the tray (longest tooltip 117 of 127 units) |
| tool | a Claude Code tool, built-in or MCP | araç; after a name: {tool} aracı | | `settings.guard.setup.mcp`: "MCP tool" → "MCP aracı"; `efficiency.tools.total`: "Tool calls" → "Araç çağrıları"; `efficiency.tool_mix.other`: "{count} other built-in tools" → "{count} diğer yerleşik araç" | Microsoft's word. Because `aracı` is also "its tool", Microsoft's Copilot word for an agent (`aracı`) is never used |
| window | a usage window (5 hours, 7 days), a statistics window, or an app window | (a) time: dönem; (b) screen: pencere | 5S, 7G (strip tags) | `limit.meta.session`: "5-hour window" → "5 saatlik dönem"; `cost.breakdown.none`: "No usage in this window." → "Bu dönemde kullanım yok."; `cost.head.window`: "Window" → "Dönem" | Turkish splits English's one word: `dönem` is a period of time (Microsoft's `fatura dönemi`), `pencere` a screen's window (the installer's WebView2 message says `Pano penceresi`). `aralık` is not taken: alone at a label's start it reads as `Aralık`, December |
| limit | a plan limit (session, weekly, scoped) | limit (pl. limitler) | | `limit.forecast.limited`: "Limit reached" → "Limite ulaşıldı"; `shell.nav.limits`: "Limits" → "Limitler"; `settings.guard.live.watched.weekly`: "the weekly limit at {percent}" → "{percent} düzeyinde haftalık limit" | What Turkish users and press say for Claude's limits. Windows' `sınır` is kept for the rate limit, `hız sınırı`, so each has one word. The alerts' titles are described under "Words and wording in the catalog" |
| plan | the Claude subscription tier (Pro, Max) | plan (pl. planlar); {plan} plan → {plan} planı | | `overview.cost.your_plan`: "Your plan" → "Geçerli plan"; `settings.data.title`: "Data & plan" → "Veriler ve plan"; `cost.value.title`: "Value of your plan" → "Planın değeri" | Microsoft's and Anthropic's word. No `-ınız` on a label (style rule 3) |
| update | a new version of the monitor, or a changed file | güncelleştirme (n.); güncelleştir (v.) | | `banner.update.button.now`: "Update now" → "Şimdi güncelleştir"; `settings.update.button.check`: "Check for updates now" → "Güncelleştirmeleri şimdi denetle"; `tray.menu.update`: "Update to v{version}" → "v{version} sürümüne güncelleştir"; `toast.updated.title`: "{app} updated" → "{app} güncelleştirildi" | Windows' own words. The figures' "Updated" is the data refreshed and is `yenilendi` (`page.gates.age`: "Updated {age} ago" → "{age} önce yenilendi"), so `güncelleştirme` always means a new version or a changed file. The shorter, common `güncelleme` is a question |
| session | (a) the 5-hour usage window; (b) a Claude Code session, a conversation | oturum, in both senses; (a) explicit: 5 saatlik oturum; (b) {product} oturumu | | (a) `window.session.label`: "Session (5 h)" → "Oturum (5 sa)"; `tray.tip.session`: "session {percent}" → "oturum {percent}"; (b) `cost.sessions.title`: "Top sessions this week" → "Bu haftanın en pahalı oturumları"; `toast.updated.waits`: "{count} sessions waiting on the usage guard were let go early." → "Kullanım bekçisinde bekleyen {count} oturum erken bırakıldı." | Same word, same double sense as English. The sign-in is `giriş`, never `oturum açma`, so the window is never read as a sign-in |
| pace | usage against the share of the window gone | tempo; ahead → önde; under pace and behind → geride; on pace → tempoda; even pace → eşit tempo | puan for pts (`{points} puan`) | `limit.pace.ahead`: "Ahead of pace" → "Önde"; `limit.pace.on`: "On pace" → "Tempoda"; `limit.diff.under`: "{points} pts, under pace" → "{points} puan, tempodan geride"; `widget.nostromo.pace.behind`: "BEHIND {points} PTS" → "GERİDE {points} PUAN"; `widget.gates.pace.ahead_by`: "Ahead of pace by {points} pts" → "Tempodan {points} puan önde" | `X'ten N puan önde` and `geride` are Turkish's own idiom for being ahead of or behind by points (a league table), with no good or bad of their own. Turkish has no standard abbreviation of `puan`: the whole word. The chips use the short words (see "Shortened to fit") |
| guard | the usage guard: tells working sessions to wrap up at a cap and holds the sessions that wait | bekçi; its title: Kullanım bekçisi | | `settings.guard.title`: "Usage guard" → "Kullanım bekçisi"; `settings.guard.row.guard_enabled.title`: "Arm the guard" → "Bekçiyi devreye al"; `widget.nostromo.guard.mark`: "[GUARD]" → "[BEKÇİ]"; `widget.night_city.guard.mark`: "GUARD" → "BEKÇİ" | A watchman: it watches the limits and holds the work. Measured: `[BEKÇİ]` 50.4 of 50.4 px, as English's `[GUARD]`; `BEKÇİ` 29.7 in Night City's chip. The usual `koruma` fits neither (`[KORUMA]` 57.6, `KORUMA` 42.5 of 39.1), nor `kalkan` (39.9) |
| armed (the guard) | the guard is on and watches the limits | devrede | | `settings.guard.live.chip.armed`: "Armed" → "Devrede"; `tray.tip.guard_armed`: "guard armed" → "bekçi devrede"; `widget.night_city.guard.armed`: "GUARD // ARMED" → "BEKÇİ // DEVREDE" | Turkish says an alarm is `devrede` when it is armed. `kurulu` would read as installed; `etkin` is left for the header's link and active days |
| holding, hold (the guard; and the paused HOLD) | holding: a cap was reached and the guard acted. The HOLD chip: work waits until the resume time. Nostromo's paused HOLD: updates paused, not the guard | holding is `bekletiyor`; the HOLD chip is `MOLA`; Nostromo's paused HOLD is `ASKIDA` | | `settings.guard.live.chip.holding`: "Holding" → "Bekletiyor"; `tray.tip.guard_holding`: "guard holding" → "bekçi bekletiyor"; `widget.nostromo.guard.hold_for`: "HOLD {countdown}" → "MOLA {countdown}"; `widget.nostromo.state.paused`: "HOLD" → "ASKIDA" | Holding: the guard keeps the waiting sessions waiting (`bekletmek`), the root of `bekleyen oturumlar`. The chip: work is on a break; `MOLA` is as wide as HOLD (27.8 px in the strip, room 36). The wider `BEKLEME` fits the strip (35.6) but at 150 % pushes Nostromo's header age out even at English-width ages and leaves Night City's band beside the chip 149.4 px, under English's own widest (159.0): not taken |
| resume (the guard) | held work can start again; the button that lets it | the action: sürdür (Windows' Resume); the time it resumes: devam | | `settings.guard.live.resume`: "Resume now" → "Şimdi sürdür"; `settings.guard.live.resuming`: "Resuming…" → "Sürdürülüyor…"; `tray.menu.resume_waiting`: "Resume waiting sessions ({count})" → "Bekleyen oturumları sürdür ({count})"; `settings.guard.live.resumes`: "Resumes" → "Devam"; `widget.gates.guard.resumes`: "Resumes {clock} {time_left}" → "Devam {clock} {time_left}"; `widget.gates.guard.time_left`: "(in {countdown})" → "({countdown} sonra)" | Windows pairs `Duraklat` and `Sürdür` on its buttons. The noun `Sürdürme` is cut in Gates' hold line on a 24-hour clock (186.2 of 178.6 px beside `Bekçi bekletiyor`) where `Devam` fits (172.3), so the resume time is `devam` wherever a label, a widget or the tray names it. The footer's "Resume" about paused updates is the action: `widget.gates.footer.paused`: "Paused. Resume to keep usage live." → "Askıda. Kullanımı canlı tutmak için sürdürün." |
| waiting, wait (the guard) | Claude Code sessions that wait for every limit to be under its cap | bekleyen; sessions that wait → bekleyen oturumlar | | `settings.guard.live.waiting`: "Waiting" → "Bekleyen"; `toast.updated.waits`: "{count} sessions waiting on the usage guard were let go early." → "Kullanım bekçisinde bekleyen {count} oturum erken bırakıldı."; `overview.limit.waiting`: "Waiting for the first reading." → "İlk okuma bekleniyor." | One root with `bekletiyor`, so the guard holding and the sessions waiting read as one story. The first reading uses `beklemek` in its everyday sense, as English does |
| cap | the percent of a limit at which the guard acts | eşik | | `settings.guard.row.guard_session_cap.title`: "Session cap" → "Oturum eşiği"; `widget.nostromo.cap.tag`: "CAP {percent}" → "EŞİK {percent}"; `settings.guard.live.watching`: "Watching {limits}. Every watched limit is under its cap." → "{limits} izleniyor. İzlenen her limit eşiğinin altında." | Measured on Gates' cap badge: `Eşik %100` 43.9 px fits the floating badge (53.0) and the hover card's (46.2); the literal `Tavan %100` (53.5) fits neither. Alert levels are `düzey`, so `eşik` names the guard's alone |
| request | one API request | istek; {count} request → {count} istek | | `cost.head.requests`: "Requests" → "İstek"; `cost.requests`: "{count} requests" → "{count} istek"; `cost.fast.requests`: "Fast-mode requests" → "Hızlı mod istekleri" | Microsoft's word. The column head is singular, beside `Jeton`. One letter from `istem` (prompt): kept apart by context |
| cache (hit, read, write) | prompt caching | önbellek; caching → önbelleğe alma; cache hit → önbellek isabeti; reads → önbellekten okumalar; writes → önbelleğe yazmalar; fresh input → yeni girdi | | `overview.efficiency.saved`: "Caching saved" → "Önbellek tasarrufu"; `efficiency.cache.tip_read`: "Read from cache: {tokens}" → "Önbellekten okunan: {tokens}"; `cost.head.cache_hit`: "Cache hit" → "Önbellek isabeti"; `efficiency.cache.note`: "Prompt tokens: cache reads, cache writes, fresh input" → "Jetonlar: önbellekten okumalar, önbelleğe yazmalar, yeni girdi" | Microsoft's words. The column heads `ÖNBELLEK İSABETİ` and `ÖNBELLEKLE TASARRUF` take a second line outside English, which their notes allow; no single word is longer than its column |
| sign-in (login, auth) | the Claude sign-in Claude Code saved on this PC | giriş (n.); giriş yap (v.); Claude sign-in → Claude girişi; renew it → tazele | | `signin.missing.title`: "No Claude sign-in yet" → "Henüz Claude girişi yok"; `page.gates.link.stale`: "Sign-in needed" → "Giriş gerekli"; `header.link.stale`: "Auth lost" → "Giriş geçersiz"; `widget.gates.footer.refused`: "Sign-in refused." → "Giriş reddedildi."; `status.detail.refused_login`: "Claude did not accept the sign-in (HTTP {http}); sign in to {product} again with {command}" → "Claude girişi kabul etmedi (HTTP {http}); {command} ile {product}'a yeniden giriş yapın" | Windows' own `oturum açma` would read as opening a usage session or a Claude Code session, so the sign-in is `giriş` everywhere, Windows' own two strings included. Network trouble says `bağlantı`; input is `girdi`. Renewing is `tazele`, never `yenile`, the Refresh button's word |
| scoped | a limit of one model or one surface | ayrı; scoped to {name} → yalnızca {name} | | `limit.name.scoped_pending`: "Scoped" → "Ayrı limit"; `limit.name.scoped_unnamed`: "Weekly scoped" → "Ayrı haftalık"; `overview.limit.no_scoped`: "No scoped limit reported" → "Ayrı limit bildirilmedi"; `settings.row.show_scoped_rows.title`: "Scoped rows" → "Ayrı limit satırları" | A separate limit of its own. `özel` reads as Custom or Private on a Turkish screen, `kapsamlı` means comprehensive, `kısmi` reads as partly used. Measured: `AYRI HAFTALIK` 97.8 of Night City's 137.4 px row and 93.6 of Nostromo's 202 |
| resets | a limit's window ends and its usage counts from zero again | sıfırlama (n.); sıfırlan (v.) | | `limit.fact.resets`: "Resets {time}" → "Sıfırlama {time}"; `limits.fact.label.resets_in`: "Resets in" → "Sıfırlamaya kalan"; `limits.story.session.safe`: "At the current rate you stay under the limit until the window resets at {time}." → "Mevcut hızla dönem {time} itibarıyla sıfırlanana kadar limitin altında kalırsınız." | Windows' word (`Bu bilgisayarı sıfırla`) and what the notes say happens. There is no standard abbreviation. Night City's row reset is a special case: see `widget.night_city.resets.at` in "Shortened to fit" |
| credits (usage credits) | money paid for use past the plan's limits | kullanım kredileri; About's Credits → Emeği geçenler | | `limits.credits.title`: "Usage credits" → "Kullanım kredileri"; `cost.fast.meta`: "paid from usage credits" → "kullanım kredilerinden ödenir"; `about.credits.title`: "Credits" → "Emeği geçenler" | Literal; whether Anthropic's Turkish uses another term is a question. About's card is Turkish's phrase for a work's credits, also a question |
| cycle (billing) | the billing cycle | fatura dönemi, in full but for the Overview's two card notes (`fatura ayı`) and the cost card's share on a sub-tab (`Aylık pay`; see "Shortened to fit") | | `window.cycle.label`: "Billing cycle" → "Fatura dönemi"; `window.cycle.segment`: "Cycle" → "Fatura dönemi"; `cost.value.this_cycle`: "This cycle" → "Bu fatura dönemi"; `cost.value.cycle_so_far`: "Cycle so far" → "Fatura dönemi şu ana kadar" | Microsoft's and the banks' word. Never `dönem` alone (the window), never `döngü` (a calque). 13 capitals, within the table's about 16; two words for a toolbar button |
| thinking | Claude's extended thinking | düşünme; extended thinking → genişletilmiş düşünme | | `efficiency.thinking.share`: "Thinking share" → "Düşünme payı"; `efficiency.why.thinking_tokens`: "Output tokens Claude spent on extended thinking." → "Claude'un genişletilmiş düşünmeye harcadığı çıktı jetonları." | Literal and usual |
| subagents and main thread | Claude Code's subagents; the conversations you drive yourself | alt ajan; main thread → ana konuşma | | `cost.threads.title`: "Main and subagents" → "Ana konuşmalar ve alt ajanlar"; `cost.threads.tip_main`: "Main threads: {cost}" → "Ana konuşmalar: {cost}" | The notes say main threads are "the conversations you drive yourself". `ana iş parçacığı` (Microsoft's thread) reads as a program's thread; Microsoft's Copilot `aracı` would read as "its tool": neither taken |
| hooks | Claude Code's hooks, in its settings file | kanca (pl. kancalar); {event} kancası | | `setup.hook_added`: "Added the {event} hook." → "{event} kancası eklendi."; `settings.guard.setup.hooks`: "Hooks" → "Kancalar"; `setup.event_not_list`: "The "{event}" hooks in the {product} settings file are not a list, so setup left them alone." → "{product} ayar dosyasındaki "{event}" kancaları bir liste değil, bu yüzden yapılandırma onlara dokunmadı." | Microsoft's Turkish (`web kancası`). Where a line quotes the settings file's key, `"hooks"` stays as English writes it. Keep `hook` instead? A question |
| MCP server and tool | a program that gives Claude more tools | MCP sunucusu; MCP aracı | | `setup.mcp_registered`: "Registered the {tool} MCP tool." → "{tool} MCP aracı kaydedildi."; `efficiency.mcp.label`: "MCP server calls" → "MCP sunucusu çağrıları" | MCP stays as written, always before its noun, so it takes no ending |
| setup (one-click setup) | the guard's one-click setup: adds the hooks and the MCP tool to Claude Code | yapılandırma; one-click setup → tek tıkla yapılandırma | | `settings.guard.setup.title`: "One-click setup" → "Tek tıkla yapılandırma"; `setup.not_utf8`: "The {product} settings file is not UTF-8 text, so setup left it alone." → "{product} ayar dosyası UTF-8 metni değil, bu yüzden yapılandırma ona dokunmadı."; `setup.unavailable_here`: "Setup is not available here." → "Yapılandırma burada kullanılamıyor." | It configures Claude Code (Microsoft: `yapılandırma`). `kurulum` stays Inno Setup's and `kur` is install's. `setup.unavailable_here` and `settings.guard.setup.unavailable` are this sense, though English capitalises the word in both |
| Setup (the installer) and Uninstall | the installer and uninstaller | in a sentence `kurulum yardımcısı` (then `yardımcı`); as a title `Kurulum`; the uninstaller `kaldırma yardımcısı`; the uninstall `kaldırma işlemi` | | installer messages `StillRunningSetup`, `StillRunningUninstall`, `LeftInClaudeCode` | The words Inno Setup's own Turkish file uses (`Kurulum yardımcısı`, `Kaldırma yardımcısı`) |
| install | to install; an installer program (WebView2's, an update's) | kur (v.); kurulum (n.); kurulu (installed); the installer program → kurulum programı | | `settings.update.button.install`: "Install update" → "Güncelleştirmeyi kur"; `settings.update.progress.starting`: "Starting the installer." → "Kurulum programı başlatılıyor."; `settings.guard.setup.hooks_state.installed`: "Installed" → "Kurulu"; `settings.guard.setup.hooks_state.partial`: "Partly installed ({installed} of {total})" → "Kısmen kurulu ({total} içinden {installed})" | Inno's own word (`&Kur`, `kuruluyor`). Microsoft's `yükle` is not taken: `Yükleniyor` would read both as Installing and as Loading. A download is `indir` |
| release | a published version of the monitor | sürüm; release notes → Sürüm notları | | `banner.update.button.notes`: "Release notes" → "Sürüm notları"; `settings.update.row.help`: "Look for a newer release once in a while." → "Ara sıra daha yeni bir sürüm ara." | Microsoft's words; a version is `sürüm` too |
| burn rate and its velocity words | tokens used a minute | tüketim hızı; chips: Boşta, Yavaş, Normal, Hızlı, Çok hızlı | | `overview.burn.title`: "Burn rate" → "Tüketim hızı"; `overview.burn.velocity.very_fast`: "Very fast" → "Çok hızlı" | `tempo` is pace's and `hız sınırı` the rate limit's. `Boşta` is Windows' idle. `ÇOK HIZLI` is 9 capitals of the chip's about 19 |
| widget (floating widget) | the desktop widgets | pencere öğesi (pl. pencere öğeleri); floating widget → kayan pencere öğesi | | `settings.row.show_floating.title`: "Floating widget" → "Kayan pencere öğesi"; `tray.menu.taskbar`: "Taskbar widget" → "Görev çubuğu pencere öğesi"; `settings.widgets.title`: "Widgets & display" → "Pencere öğeleri ve ekran" | Windows 11's own Turkish word for its widgets; `kayan` is Microsoft's floating. Many users say `widget`: a question |
| taskbar strip | the widget drawn on the taskbar beside the clock | şerit; in full: görev çubuğu şeridi | | `settings.row.show_taskbar.title`: "Taskbar strip" → "Görev çubuğu şeridi"; `settings.row.taskbar_transparent_bg.title`: "Transparent strip" → "Saydam şerit"; `settings.row.show_taskbar.help`: "Show the strip beside the clock." → "Şeridi saatin yanında göster." | A strip of figures; `çubuk` would collide with `görev çubuğu` and the charts' bars |
| tray | the notification area icon and its menu | bildirim alanı; tray icon → bildirim alanı simgesi, or saatin yanındaki simge | | `server.key_page`: "This address needs the key the {app} adds to it. Open the dashboard from the monitor's tray icon." → "Bu adres için {app} tarafından eklenen anahtar gerekir. Panoyu izleyicinin bildirim alanındaki simgesinden açın."; `settings.alerts.meta`: "Windows notifications from the tray" → "Bildirim alanından Windows bildirimleri" | Windows' own words; the installer's English says "its icon near the clock". `sistem tepsisi` (a calque) is not taken |
| dashboard | the app's web dashboard | pano; the dashboard window → pano penceresi | | `tray.menu.open_dashboard`: "Open dashboard" → "Panoyu aç"; `widget.nostromo.auth.no_login.line2`: "OPEN THE DASHBOARD" → "PANOYU AÇIN"; `settings.update.progress.lost`: "The dashboard lost its link to the monitor during the update." → "Güncelleştirme sırasında panonun izleyiciyle bağlantısı koptu." | Microsoft's word for a dashboard (Azure, Power BI). Windows also calls the clipboard `Pano`: the one clipboard line is `signin.copy.title.copied`: "Copied to the clipboard" → "Panoya kopyalandı". Measured: `PANOYU AÇIN` 74.8 of Nostromo's 242 px |
| theme | a look, named by id | tema | | `settings.theme.title`: "Theme" → "Tema"; `settings.theme.loading`: "Themes load with the dashboard." → "Temalar panoyla birlikte yüklenir." | Theme and variant names stay as written (placeholders) |
| colour | a theme's colour | renk; names: kehribar, yeşil, beyaz, kırmızı, mavi, mor, petrol mavisi (teal), pembe, turuncu, sistem | | `history.calendar.note_tokens`: "A stronger colour is more tokens. Today is outlined. Arrow keys move between days." → "Renk koyulaştıkça jeton artar. Bugün çerçeveyle gösterilir. Günler arasında ok tuşlarıyla geçin."; `nav.colour.title.teal`: "teal" → "petrol mavisi" | The usual names; teal has no single everyday word (a question). The three-letter labels `nav.colour.short.*` are cut from these names (see "Shortened to fit") |
| accent | the accent colour buttons' heading | vurgu | | `nav.colour.label.accent`: "Accent" → "Vurgu" | Windows' own word (`Vurgu rengi`) |
| phosphor | what glows on a CRT screen | fosfor | | `nav.colour.label.phosphor`: "Phosphor" → "Fosfor"; `settings.theme.tagline.nostromo`: "Amber P3 phosphor on CRT black: segmented pip bars, chamfered panels and a typed boot log." → "CRT siyahı üzerinde kehribar P3 fosforu: bölümlü gösterge çubukları, pahlı paneller ve yazılarak görünen bir önyükleme günlüğü." | The technical word; P3 and CRT stay |
| live (status) | the monitor reads the usage API and the numbers are live | canlı | CANLI (the tag) | `tray.tip.status.live`: "live" → "canlı"; `page.gates.link.live`: "Live" → "Canlı"; `widget.night_city.state.live`: "LIVE" → "CANLI"; `header.link.live`: "Uplink live" → "Bağlantı etkin" | Microsoft's word. Measured: `CANLI` 33.0 of Night City's 36 px tag. Never `devrede`, the guard's armed word |
| stale (status) | the numbers shown are the last ones read | eski | | `widget.status.stale`: "STALE" → "ESKİ"; `banner.stats.old_title`: "Statistics old" → "İstatistikler eski" | The usual word; 25.6 of Night City's 45 px strip word |
| offline (status) | the usage API cannot be reached | çevrimdışı; unreachable → ulaşılamıyor | AĞ YOK (Night City's strip tag only) | `tray.tip.status.offline`: "offline" → "çevrimdışı"; `status.detail.offline`: "Usage API unreachable ({reason})" → "Kullanım API'sine ulaşılamıyor ({reason})"; `widget.night_city.state.offline`: "OFFLINE" → "AĞ YOK" | Windows' own word. `ÇEVRİMDIŞI` is 45.3 of Night City's 45 px strip word (cut by 0.3); `AĞ YOK` is 40.4. It fits Gates (`ÇEVRİMDIŞI · 59sn` 84.2, room 86.2) and Nostromo (72.0 of 129.6) |
| paused (status) | the monitor paused reading the usage (PC locked, no session asked lately) | askıda | | `header.link.paused`: "Paused" → "Askıda"; `widget.status.paused`: "PAUSED" → "ASKIDA"; `widget.gates.footer.paused`: "Paused. Resume to keep usage live." → "Askıda. Kullanımı canlı tutmak için sürdürün." | Windows' `Duraklatıldı` does not fit: beside Night City's paused chip it leaves the `BEKÇİ` chip 7.1 px (`DURAKLADI` 21.9) where `BEKÇİ` needs 29.7, while `ASKIDA` leaves 41.1; Gates' `DURAKLATILDI · 59sn` (97.9 of 86.2) drops its age. `askıda` pairs with `Sürdür` as Windows' `Askıya al` does. Never `MOLA`, the guard's hold chip |
| rate limited (status) | the usage API asked the monitor to wait | hız sınırı | | `header.link.rate_limited`: "Rate limited" → "Hız sınırı"; `status.detail.rate_limited`: "Usage API rate limited" → "Kullanım API'si hız sınırına takıldı"; `widget.night_city.state.rate_limited`: "LIMITED" → "HIZ SINIRI"; `widget.gates.footer.rate_limited`: "Rate limited." → "Hız sınırına takıldı." | Microsoft's word for a rate limit. Measured: `HIZ SINIRI` 44.6 of Night City's 45 px strip word. Nostromo's flavour word is separate: see the questions |
| no login (status) | there is no Claude sign-in on this PC | giriş yok; in sentences: Giriş bulunamadı | | `header.link.no_credentials`: "No login" → "Giriş yok"; `widget.nostromo.auth.no_login.line1`: "NO LOGIN FOUND" → "GİRİŞ BULUNAMADI"; `widget.nostromo.state.no_credentials`: "AUTH REQUIRED" → "GİRİŞ GEREKLİ" | Measured: `GİRİŞ YOK` 43.7 of Night City's 45 px; `GİRİŞ GEREKLİ` 93.6 of Nostromo's 105.2. No word that agrees with the reader |
| loading (status) | the first reading is awaited | yükleniyor | OKUNUYOR (Night City's strip tag only) | `tray.tip.status.loading`: "loading" → "yükleniyor"; `about.supporters.loading`: "Loading the supporters list…" → "Destekçi listesi yükleniyor…"; `widget.night_city.state.loading`: "LOADING" → "OKUNUYOR" | Windows' word; only loading says `yükle`. `YÜKLENİYOR` is 48.3 of Night City's 45 px strip; `OKUNUYOR` (the first reading being read) is 43.1. It fits elsewhere (Gates 59.4 of 106.2) |
| alert | a usage alert (a Windows notification) | uyarı; notify → bildir; a Windows notice → bildirim | | `settings.alerts.title`: "Alerts" → "Uyarılar"; `settings.row.alert_on_reset.help`: "Notify when a limit window starts over." → "Bir limitin dönemi yeniden başladığında bildir." | Microsoft's words. Night City's warning chip and Nostromo's ADVISORY use `DİKKAT`, so `uyarı` names the alerts alone |
| level | an alert level (a percent); an effort level | düzey; alert levels → uyarı düzeyleri; effort level → çaba düzeyi | | `settings.alerts.levels.add`: "Add level" → "Düzey ekle"; `settings.row.alert_on_threshold.title`: "Level reached" → "Düzeye ulaşıldı"; `settings.alerts.levels.remove`: "Remove the {level} percent level" → "%{level} düzeyini kaldır" | Microsoft's word. The setting's internal "threshold" is a level too; `eşik` is the guard's |
| export | History's CSV and JSON export | dışa aktar (v.); dışa aktarma (n.) | | `history.export.button`: "Export {format}" → "{format} olarak dışa aktar"; `history.export.cancelled`: "Export cancelled" → "Dışa aktarma iptal edildi" | Microsoft's word. `{format}` is CSV or JSON: `olarak` takes nothing on it |
| heatmap | a grid of shaded cells | ısı haritası | | `chart.label.calendar_heatmap`: "calendar heatmap" → "takvim ısı haritası"; `history.calendar.label_cost`: "Daily cost heatmap, {count} days" → "Günlük maliyet ısı haritası, {count} gün" | The usual term |
| streak | days in a row with at least one request | seri | | `history.streaks.current`: "Current streak" → "Süren seri"; `history.streaks.title`: "Streaks and records" → "Seriler ve rekorlar" | Turkish's word for a run (`galibiyet serisi`) |
| refresh | fetch the latest usage now | yenile (v.); yenileme (n.); the figures' "Updated" → yenilendi | | `shell.refresh.button`: "Refresh" → "Yenile"; `tray.menu.refresh`: "Refresh now" → "Şimdi yenile"; `settings.status.refresh_failed`: "Refresh failed: {reason}" → "Yenilenemedi: {reason}"; `page.gates.age`: "Updated {age} ago" → "{age} önce yenilendi" | Windows' own word (F5). It differs from `Güncelleştir` |
| the data's age (old, ago, age) | how old the usage figures are | veri yaşı; ago → önce; old (stale) → eski | | `header.age`: "Data age {age}" → "Veri yaşı {age}"; `nav.health.ago`: "{age} ago" → "{age} önce"; `widget.night_city.age.old`: "{age} OLD" → "{age} ÖNCE"; `banner.stats.old_line`: "The latest refresh failed ({reason}). These figures are from {age} ago." → "Son yenileme başarısız oldu ({reason}). Bu rakamlar {age} öncesine ait." | `önce` after a duration takes no ending. Measured: `100G ÖNCE` 55.4 of Night City's 62.4 px. `öncesine` puts the ending on `önce`, not on `{age}` |

## Windows' own words

| English | Turkish (as Turkish Windows writes it) | Where | Note |
|---|---|---|---|
| taskbar | görev çubuğu | `settings.widgets.meta`, the strip rows, `tray.menu.taskbar` | |
| the notification area; near the clock | bildirim alanı; saatin yanında | installer messages `StillRunningSetup`, `StillRunningUninstall` | English words it "its icon near the clock": `saatin yanındaki simgesi` |
| Settings (the app's page and Windows' app) | Ayarlar | `shell.nav.settings`, `heading.settings.title`, `overview.cost.no_multiple`, the `{settings}` link in `cost.value.set_price` | 7 capitals in the nav tab (about 11, #141, #155): one line. With a page name in the text: `Ayarlar'da`; with the link placeholder: `{settings} sayfasında` |
| Start; start with Windows; Start menu | Başlat; Windows ile başlat; Başlat menüsü | `settings.row.launch_on_startup.title`, installer message `StartupTask` | |
| a box's buttons: Yes, No, OK, Cancel, Retry | Evet, Hayır, Tamam, İptal, Yeniden dene | installer messages `StillRunningSetup` ("click Retry" → `Yeniden dene öğesine tıklayın`) and `DeleteUserData` ("Choose No" → `Hayır öğesini seçin`) | Inno's Turkish file has `Evet`, `Hayır`, `Tamam`, `İptal` and `Yeniden dene`. The box itself is Windows' own, and its Turkish caption may read `Yeniden Dene`: a question |
| Exit (the tray menu) | Çıkış | `tray.menu.exit`; named by installer messages `StillRunningSetup` and `StillRunningUninstall` | The installer messages must name the same word as the tray menu: `sağ tıklayıp Çıkış öğesini seçin` |
| click; right-click; press | tıklayın; sağ tıklayın; in a parenthesis: sağ tıklayıp; a button: `{check} öğesine tıklayın`; a key: `Ctrl+C tuşlarına basın` | the installer messages that ask for a click, the sign-in steps, `signin.copy.select` | Inno's own pages write `... üzerine tıklayın` |
| sign in (to Windows) | giriş yap: `Windows'a giriş yaptığınızda` | `settings.row.launch_on_startup.help`, installer message `StartupTask` ("when I sign in" → `giriş yaptığımda`) | Windows' own `oturum açma` is not taken, so `oturum` never means signing in anywhere in the app: a question |
| Desktop; full screen; always on top | Masaüstü; tam ekran; her zaman üstte | the widget rows' help | |
| web browser; PC; download; locked | web tarayıcısı; bilgisayar (bu bilgisayar); indir, indirme; kilitli | the update and WebView2 lines; `status.detail.paused`; `signin.missing.why` | |
| Apply; On / Off; Dark / Light / System | Uygula; Açık / Kapalı; Koyu / Açık / Sistem | `settings.language.apply`, `settings.switch.on`, `settings.switch.off`, `settings.theme.mode.*` | Windows writes `Açık` for both On and Light. The switch's word (`KAPALI`, 6 capitals) grows past its 26 px, as its note allows |
| the language prompt: Keep / Revert | Değişiklikleri koru / Geri al | `language.trial.keep`, `language.trial.revert` | The buttons of Windows' keep-or-revert prompt after a display change; the read-through (#107) confirms them on a Turkish Windows |
| Widgets (Windows 11's) | Pencere öğeleri | the widget term | The source of `pencere öğesi` |
| the clipboard | Pano | `signin.copy.title.copied` | The dashboard is also `pano`: see "Choices between two senses" |
| VS Code's Extensions | Uzantılar | `setup.vscode_warning` | VS Code's Turkish language pack |
| WebView2 Runtime | Microsoft Edge WebView2 (the installer's messages keep `Runtime`) | the WebView2 lines of `tr.isl` | Microsoft's Turkish documentation writes `Çalışma Zamanı`: a question |

## Choices between two senses

1. **"Session" (the window) against "sign-in".** Turkish Windows signs in with `oturum açma`, which collides head-on with `oturum` for the window, and worse with a Claude Code session: `{product} oturumunu yeniden açın` reads as "reopen the Claude Code session". So the sign-in is `giriş` / `giriş yap` everywhere, Windows' own two strings included. `giriş` is free because input is `girdi`.
2. **English "session" has two senses**, the 5-hour window and a Claude Code session. Turkish keeps one word, `oturum`, as English does. Where the window must be explicit it is `5 saatlik oturum`, and a conversation is `{product} oturumu`.
3. **Refresh against Update.** In Turkish Windows they differ: `Yenile` and `Güncelleştir`. The figures' "Updated {age} ago" is the data refreshed (`{age} önce yenilendi`), so `güncelleştirme` always means a new version or a changed file. Renewing a sign-in, which a stale reader might try with the Refresh button, is `tazele`, never `yenile`.
4. **Install against loading.** Microsoft's Turkish installs with `yükle` and loads with `yükleniyor`, so `Yükleniyor` would mean both Installing and Loading, which this app shows side by side. Install is `kur`; `yükle` means loading alone; a download is `indir`.
5. **Agent against tool.** Microsoft's Copilot Turkish calls an agent `aracı`, which is also "its tool" (`araç` plus `-ı`, as in `MCP aracı`). A subagent is `alt ajan`, never `alt aracı`.
6. **Input and output against sign-in and Exit.** Microsoft sometimes writes `giriş` for input and `çıkış` for output. Here input is `girdi` and output `çıktı`, so `giriş` is the sign-in and `Çıkış` the tray's Exit alone.
7. **Paused updates against the guard's hold against waiting.** English says HOLD for both on Nostromo's header. Turkish splits them: paused updates `askıda` (`ASKIDA`); the guard's state `bekletiyor`; its HOLD chip `MOLA`; the sessions that wait `bekleyen`.
8. **Live against armed.** `devrede` is the guard's armed word only; live is `canlı`; the header's flavour "Uplink live" is a link word, `Bağlantı etkin`; active days are `etkin gün`.
9. **The limit family.** A plan limit is `limit`; the rate limit `hız sınırı`; the guard's cap `eşik`; an alert level `düzey`; the burn rate `tüketim hızı`; pace `tempo`. One word each, never shared.
10. **Window (time) against window (screen) against cycle.** `dönem` against `pencere`; the billing cycle is `fatura dönemi` in full, never `dönem` alone; only the Overview's two card notes say `fatura ayı`, and the cost card's share on a sub-tab `Aylık pay` (see "Shortened to fit").
11. **Dashboard against clipboard.** Windows calls both `Pano`. The dashboard is `pano`; the one clipboard line says `Panoya kopyalandı`.
12. **Setup (the installer) against one-click setup against an installer program against install:** `kurulum yardımcısı`, `tek tıkla yapılandırma`, `kurulum programı`, `kur`.
13. **Usage credits against About's Credits:** `kullanım kredileri` and `Emeği geçenler`, on different pages.
14. **On against Light.** Windows writes `Açık` for a switch that is on and for the light mode. Kept as Windows has it; the switch and Gates' mode buttons are different controls.
15. **The monitor against a computer monitor:** `izleyici` for the app, as Windows names its own tools (`Kaynak İzleyicisi`, `Performans İzleyicisi`); never `monitör` or `ekran` for it.
16. **Prompt against request.** `istem` and `istek` differ by one letter. Kept apart by context (prompt tokens, API requests).
17. **Breakdown against transcript.** `dağılım` for a breakdown, `konuşma kayıtları` for Claude Code's transcripts; `döküm` is avoided for both.
18. **Alert against the warning chip.** Alerts are `uyarı`; Night City's warning chip and Nostromo's ADVISORY say `DİKKAT`, so `UYARI` on a widget never reads as an alert's name.
19. **Resume: one action, one time.** The action is Windows' `sürdür`; the moment work resumes is `devam` in every label, widget and the tray, because `Sürdürme` does not fit Gates' hold line.
20. **Reset against restart against refresh:** `sıfırla` (a limit), `yeniden başlat` (the app, a Claude Code session), `yenile` (the figures).

## Kept as written

- Claude, Claude Code (`{product}`), Anthropic and Claude Usage Monitor (`{app}`); plan names (Pro, Max, Max 5x); model names; tool names, effort levels and hook events (all placeholders); the commands `claude`, `claude update`, `/login`, `/mcp` and `/compact` (placeholders, never typed in a string; `/mcp` is written as is in `tr.isl`).
- Look and variant names, by id (`nostromo`, `night_city`, `gates`, `starbase`, `overseer` and their variants), arrive in placeholders and are never re-cased.
- The brand marks, copied: `shell.brand.mark`, `page.nostromo.boot.mark`, `page.night_city.brand`, `page.night_city.nav.top`, `page.night_city.nav.bottom`, `tray.tip.lead`.
- GitHub, Patreon, PowerShell, JavaScript, VS Code (`{editor}`), Windows, Microsoft, Microsoft Edge WebView2, WebView2, microsoft.com, README, MIT; the fonts Segoe UI, Segoe UI Variable, Segoe Fluent Icons, Cascadia Mono and Consolas; API, MCP, CSV, JSON, HTTP, HTTPS, SHA-256, UTF-8, P3, CRT, RAM, RGB, Fluent, PATH, npm, Git; the book title Encyclopaedia Britannica, as published.
- **Words Turkish shares with English** (kept on purpose, not a leftover): plan, limit, model, normal, PR, commit, push, pull request, MB.

## Other recurring words

| English | Turkish | Note |
|---|---|---|
| the monitor (the app) | izleyici | see "Choices between two senses", 15 |
| reading (a usage reading) | okuma | `overview.limit.waiting`: "Waiting for the first reading." → "İlk okuma bekleniyor." |
| link (the dashboard's to the monitor; the network) | bağlantı | `header.link.live`: "Uplink live" → "Bağlantı etkin"; `settings.update.progress.lost`: "The dashboard lost its link to the monitor during the update." → "Güncelleştirme sırasında panonun izleyiciyle bağlantısı koptu." |
| prompt | istem (pl. istemler); prompt tokens are plain `jetonlar` (the Turkish reader (2026-12-11)) | `efficiency.cache.note`: "Prompt tokens: cache reads, cache writes, fresh input" → "Jetonlar: önbellekten okumalar, önbelleğe yazmalar, yeni girdi" |
| input; output | girdi; çıktı | `history.odometer.output`: "{count} output tokens" → "{count} çıktı jetonu" |
| share | pay | `cost.by_model.meta`: "share of cost" → "maliyet payı" |
| model | model; after a name: {model} modeli | `cost.haiku.share`: "{model} share of cost" → "{model} modelinin maliyet payı"; the names themselves stay |
| list prices | liste fiyatları | `heading.cost.sub`: "API-equivalent at list prices. Not what your plan bills." → "API liste fiyatlarıyla. Planınızın faturalandırdığı tutar değildir." |
| plan multiple | plan katı | `overview.cost.no_multiple`: "Set the plan price in Settings to see the multiple." → "Katı görmek için plan fiyatını Ayarlar'da belirleyin." |
| compaction | sıkıştırma | |
| transcripts; logs | konuşma kayıtları; günlükler | "Choices between two senses", 17 |
| breakdown | dağılım | `overview.models.title`: "Model mix" → "Model dağılımı" |
| repository; folder; file; settings file | depo; klasör; dosya; ayarlar dosyası | |
| commit, push (Git) | commit, push | `efficiency.productivity.commits`: "Commits" → "Commit"; `efficiency.productivity.pushes`: "Pushes" → "Push"; a question |
| pull request; PR | pull request; PR | kept as written; a question |
| MB | MB | style rule 9 |
| bug | hata | `tray.menu.report_bug`: "Report a bug" → "Hata bildir" |
| PC | bilgisayar | `signin.missing.why`: "The monitor reads your plan's limits through the sign-in that {product} saves on this PC. Signing in to {product} once is enough, even if you use Claude on the web or in the Claude app. {product} needs a paid plan such as Pro or Max." → "İzleyici, planınızın limitlerini {product}'un bu bilgisayara kaydettiği giriş üzerinden okur. Claude'u web'de veya Claude uygulamasında kullansanız bile {product}'a bir kez giriş yapmanız yeterlidir. {product} için Pro veya Max gibi ücretli bir plan gerekir." |
| restart (the app, a Claude Code session) | yeniden başlat | `settings.update.progress.step.restart`: "Restart" → "Yeniden başlat" |
| supporters | destekçiler | `about.supporters.loading`: "Loading the supporters list…" → "Destekçi listesi yükleniyor…" |
| page names | "Genel bakış", "Limitler", "Maliyet ve değer", "Verimlilik", "Geçmiş", "Ayarlar", "Hakkında" | `shell.nav.overview`, `shell.nav.limits`, `shell.nav.cost`, `shell.nav.efficiency`, `shell.nav.history`, `shell.nav.settings`, `shell.nav.about`; every word is 10 capitals or fewer, so no nav tab breaks a word mid-word |

## Suffixes and names

Turkish case endings and the compound ending follow the last vowel and the final sound of the word they attach to (`Haiku'da`, `Opus'ta`, `Sonnet'te`). A placeholder whose value varies can hold any of them, so **no ending, no apostrophe and no compound ending ever attaches to it.** The noun after it takes the ending.

### The noun to put after each varying placeholder

| Placeholder(s) | What they hold | Put after them | Example |
|---|---|---|---|
| `{model}` | a model's name (Haiku, Opus) | `modeli` | `cost.haiku.share`: "{model} share of cost" → "{model} modelinin maliyet payı" |
| `{name}` | a limit's model or surface, a row's name | `haftalık`, `için`, or a colon | `limit.name.scoped`: "{name} weekly" → "{name} haftalık"; `efficiency.tool_mix.calls`: "{name}: {count} calls" → "{name}: {count} çağrı" |
| `{tool}` | an MCP tool's name | `aracı`, `MCP aracı` | `setup.mcp_registered`: "Registered the {tool} MCP tool." → "{tool} MCP aracı kaydedildi." |
| `{server}` | an MCP server's name | `sunucusu` | `efficiency.mcp.tip`: "{server} (MCP server): {calls} across {tools}" → "{server} (MCP sunucusu): {tools} genelinde {calls}" |
| `{event}` | a hook event (SessionStart) | `kancası` | `setup.hook_added`: "Added the {event} hook." → "{event} kancası eklendi." |
| `{plan}` | a plan's name | `planı` | `ratio.note`: "1 cell = {count} months of {plan} plan" → "1 hücre = {count} ay {plan} planı" |
| `{theme}`, `{variant}` | a theme's and a variant's names | as written, joined by `·` | `settings.theme.meta`: "{theme} · {variant}" → "{theme} · {variant}" |
| `{folder}`, `{session}` | a folder's name; a session's id | as written, joined by `·` | `settings.guard.live.folder_session`: "{folder} · {session}" → "{folder} · {session}" |
| `{language}` | a language named in itself (Français, English, Türkçe) | a colon only: `{language} dili` would write `Türkçe dili` | `language.trial.body`: "Going back to {language} in {count} seconds." → "{count} saniye içinde şu dile dönülecek: {language}." |
| `{setting}`, `{key}` | a setting's words or name as written | a colon, or `ayarı` | `server.reason.invalid_setting`: "invalid value for {key}" → "{key} için geçersiz değer"; `server.reason.variant_not_theirs`: "{setting} does not belong to this theme" → "{setting} bu temaya ait değil" |
| `{count}`, `{tokens}`, `{points}`, `{installed}`, `{total}`, `{n}`, `{auto}`, `{manual}` | numbers | the counted noun, singular | `cost.requests`: "{count} requests" → "{count} istek"; `settings.guard.setup.hooks_state.partial`: "Partly installed ({installed} of {total})" → "Kısmen kurulu ({total} içinden {installed})" |
| `{min}`, `{max}` | the limits a field checks | `ile`, `arası` or `üzerinde` on the noun | `settings.alerts.levels.help`: "A notice appears the first time a limit reaches each level in its window. One to five levels, each from {min} to {max}." → "Bir limit, dönemi içinde her düzeye ilk kez ulaştığında bildirim görünür. Bir ile beş arasında düzey, her biri {min} ile {max} arasında."; `settings.field.price`: "Enter a price above {min} and up to {max}, or leave it blank to use the detected price." → "{min} üzerinde ve en çok {max} olan bir fiyat girin veya algılanan fiyatı kullanmak için boş bırakın." |
| `{level}` | a level, a number | the sign first, then the noun | `settings.alerts.levels.remove`: "Remove the {level} percent level" → "%{level} düzeyini kaldır" |
| `{percent}`, `{share}`, `{cap}`, `{budget}` | percents (Turkish writes `%95`) | a colon, a noun, or `düzeyinde` | `tray.tip.session`: "session {percent}" → "oturum {percent}"; `settings.guard.live.watched.session`: "the session limit at {percent}" → "{percent} düzeyinde oturum limiti"; `limits.fact.value.of_weekly`: "{percent} of weekly" → "haftalık içinde {percent}" |
| `{time}`, `{clock}`, `{reset}`, `{day}`, `{start}`, `{end}`, `{month}`, `{range}`, `{hours}` | a time, or a weekday and a time (Cmt 16:12, ÖS 12:59), a date | a label first, a colon, `itibarıyla` or `civarında`; never `'de`, `'te`, `'e kadar` | `limit.fact.resets`: "Resets {time}" → "Sıfırlama {time}"; `limits.story.session.safe`: "At the current rate you stay under the limit until the window resets at {time}." → "Mevcut hızla dönem {time} itibarıyla sıfırlanana kadar limitin altında kalırsınız."; `limits.chart.reaches`: "Reaches {percent} about {time} at this rate" → "Bu hızla {time} civarında ulaşılacak düzey: {percent}" |
| `{age}`, `{countdown}`, `{remain}` | durations (12sn, 3sa 27dk) | `önce`, `sonra`, `içinde`, `kaldı` | `nav.health.ago`: "{age} ago" → "{age} önce"; `widget.gates.guard.time_left`: "(in {countdown})" → "({countdown} sonra)" |
| `{amount}`, `{cost}`, `{price}`, `{multiple}`, `{limit}` | money, a multiple, megabytes | a label first or a colon | `cost.api_equivalent`: "{amount} API-equivalent" → "API fiyatıyla {amount}"; `cost.threads.tip_main`: "Main threads: {cost}" → "Ana konuşmalar: {cost}"; `overview.cost.plan_price`: "{plan} · {price} / month" → "{plan} · {price} / ay" |
| `{command}`, `{program}`, `{login}` | commands, as typed | `komutu`, `komutunu` | `setup.not_utf8`: "The {product} settings file is not UTF-8 text, so setup left it alone." → "{product} ayar dosyası UTF-8 metni değil, bu yüzden yapılandırma ona dokunmadı."; `signin.expired.refused`: "Only a new sign-in fixes this. Run {command} in PowerShell, type {login} and sign in, then press {check}." → "Bunu yalnızca yeni bir giriş düzeltir. PowerShell'de {command} komutunu çalıştırın, {login} yazıp giriş yapın, ardından {check} öğesine tıklayın." |
| `{format}` | CSV or JSON | `olarak` | `history.export.button`: "Export {format}" → "{format} olarak dışa aktar" |
| `{reason}`, `{problem}`, `{lead}`, `{label}`, `{title}`, `{meta}`, `{chip}`, `{limits}`, `{time_left}` | catalog text, a whole sentence, a list or English said by Claude Code | a colon, a parenthesis, or a sentence of their own | `settings.status.refresh_failed`: "Refresh failed: {reason}" → "Yenilenemedi: {reason}"; `settings.guard.live.watching`: "Watching {limits}. Every watched limit is under its cap." → "{limits} izleniyor. İzlenen her limit eşiğinin altında." |
| `{window}` | one of the `window.*.phrase` words, written so they open a note | a comma | `window.session.phrase`: "this session" → "bu oturum" |

### Suffixes after `{product}`, listed by key

`{product}` is always Claude Code, so an ending after it is allowed. Every key that writes one:

| Key | English | Turkish now | Ending |
|---|---|---|---|
| `status.detail.expired` | "The Claude sign-in has expired; send {product} a message to renew it" | "Claude girişinin süresi doldu; girişi tazelemek için {product}'a bir mesaj gönderin" | `'a` |
| `status.detail.refused_renew` | "Claude did not accept the sign-in (HTTP {http}); send {product} a message, and sign in again if it asks" | "Claude girişi kabul etmedi (HTTP {http}); {product}'a bir mesaj gönderin, istenirse yeniden giriş yapın" | `'a` |
| `status.detail.refused_login` | "Claude did not accept the sign-in (HTTP {http}); sign in to {product} again with {command}" | "Claude girişi kabul etmedi (HTTP {http}); {command} ile {product}'a yeniden giriş yapın" | `'a` |
| `cost.by_launch.note` | "Where {product} was started. One launch folder can hold work from many repositories." | "{product}'un başlatıldığı yer. Bir başlatma klasörü birçok depodan iş içerebilir." | `'un` |
| `cost.why.haiku_share` | "{model} is the small, cheap model {product} uses for background work. A high share usually means subagents are doing a lot of the work." | "{model} modeli, {product}'un arka plan işleri için kullandığı küçük ve ucuz modeldir. Yüksek pay, işin çoğunu alt ajanların yaptığını gösterir." | `'un` |
| `signin.missing.why` | "The monitor reads your plan's limits through the sign-in that {product} saves on this PC. Signing in to {product} once is enough, even if you use Claude on the web or in the Claude app. {product} needs a paid plan such as Pro or Max." | "İzleyici, planınızın limitlerini {product}'un bu bilgisayara kaydettiği giriş üzerinden okur. Claude'u web'de veya Claude uygulamasında kullansanız bile {product}'a bir kez giriş yapmanız yeterlidir. {product} için Pro veya Max gibi ücretli bir plan gerekir." | `'un`, `'a` |
| `signin.missing.step.install` | "Install {product}:" | "{product}'u kurun:" | `'u` |
| `signin.missing.step.start` | "Start {product}:" | "{product}'u başlatın:" | `'u` |
| `signin.missing.renews` | "{product} renews the sign-in when you use it. If the monitor later says the sign-in has expired, send {product} a message." | "{product}, kullandığınızda girişi tazeler. İzleyici daha sonra girişin süresinin dolduğunu söylerse {product}'a bir mesaj gönderin." | `'a` |
| `signin.copy.title.start` | "Copy the command that starts {product}" | "{product}'u başlatan komutu kopyala" | `'u` |
| `widget.stale.refused` | "LOGIN REFUSED - RUN {command} IN {product}" | "GİRİŞ REDDEDİLDİ - {product}'DA {command} KOMUTUNU ÇALIŞTIRIN" | `'da` |
| `widget.nostromo.auth.refused.line2` | "RUN {command} IN {product}." | "{product}'DA {command} KOMUTUNU ÇALIŞTIRIN." | `'da` |
| `widget.gates.footer.stale_step` | "Send {product} a message." | "{product}'a mesaj gönderin." | `'a` |
| `widget.gates.footer.refused_step` | "Run {command} in {product}." | "{product}'da {command} çalıştırın." | `'da` |
| `widget.starbase.message.refused` | "SIGN-IN REFUSED · RUN {command} IN {product}" | "GİRİŞ REDDEDİLDİ · {product}'DA {command} ÇALIŞTIRIN" | `'da` |
| `widget.starbase.republic.message.refused` | "REFUSED · RUN {command} IN {product}" | "REDDEDİLDİ · {product}'DA {command} ÇALIŞTIRIN" | `'da` |
| `widget.starbase.dominion.message.refused` | "REFUSED. RUN {command} IN {product}." | "REDDEDİLDİ. {product}'DA {command} ÇALIŞTIRIN." | `'da` |

`{editor}` is always VS Code and may take an ending too; the catalog writes none today (it uses `{editor} içinde`, as in `setup.vscode_warning`: "This card checks only the {program} command. {product} in {editor} has its own version: in {editor}, check under Extensions that it is {min} or newer." → "Bu kart yalnızca {program} komutunu denetler. {editor} içindeki {product} uygulamasının kendi sürümü vardır: {editor} içinde Uzantılar bölümünden sürümün {min} veya daha yeni olduğunu denetleyin."). `{app}` takes none. A compound with a noun is not a suffix: `setup.no_claude`: "{product} was not found on this PC: there is no {program} command on the PATH. The copy inside the {editor} extension is not on it; install {product} itself (see the README)." → "Bu bilgisayarda {product} bulunamadı: PATH içinde {program} komutu yok. {editor} uzantısının içindeki kopya PATH içinde değildir; {product} uygulamasının kendisini kurun (README'ye bakın).".

A kept name written in the text takes its ending after an apostrophe (U+0027), by its sound: `Windows'ta`, `GitHub'da`, `Claude'un`, `API'si`, `PowerShell'i`, `Anthropic'in`. MCP, CSV and HTTP stand before their noun (`MCP aracı`, `CSV dosyası`) and need none. Examples in the catalog: `history.compare.pages.text`: "Claude’s output printed at 500 words a page and stacked, 0.1 mm a sheet, would stand this tall." → "Claude'un çıktısı sayfa başına 500 kelime olarak basılıp, yaprağı 0,1 mm olacak şekilde üst üste dizilseydi bu kadar yüksek olurdu."; `status.detail.offline`: "Usage API unreachable ({reason})" → "Kullanım API'sine ulaşılamıyor ({reason})"; `setup.no_claude`: "{product} was not found on this PC: there is no {program} command on the PATH. The copy inside the {editor} extension is not on it; install {product} itself (see the README)." → "Bu bilgisayarda {product} bulunamadı: PATH içinde {program} komutu yok. {editor} uzantısının içindeki kopya PATH içinde değildir; {product} uygulamasının kendisini kurun (README'ye bakın).".

### Capitals: i becomes İ, ı becomes I

166 keys are stored in capitals, all of them the widgets' (their status, stale, limit, guard and pace words); every one is listed with both forms at the end of this file. They are written in natural case with Turkish letters and drawn in capitals by Turkish's own rule, outside the placeholders: `i` becomes `İ` and `ı` becomes `I`, everything else as Unicode's default. The dotless and dotted letters are never mixed up and there is never a combining dot (U+0307). The dashboard's own capitals (Nostromo, Night City) come from the page's language.

| Natural case | Capitals as drawn | Stored in |
|---|---|---|
| oturum; haftalık; ayrı haftalık | OTURUM; HAFTALIK; AYRI HAFTALIK | `widget.limit.scoped`: "{name} WEEKLY" → "{name} HAFTALIK"; "Ayrı haftalık" |
| canlı; eski; çevrimdışı; ağ yok | CANLI; ESKİ; ÇEVRİMDIŞI; AĞ YOK | `widget.night_city.state.live`: "LIVE" → "CANLI"; `widget.status.stale`: "STALE" → "ESKİ"; `widget.night_city.state.offline`: "OFFLINE" → "AĞ YOK" |
| hız sınırı; giriş yok; yükleniyor; okunuyor; askıda | HIZ SINIRI; GİRİŞ YOK; YÜKLENİYOR; OKUNUYOR; ASKIDA | `widget.night_city.state.rate_limited`: "LIMITED" → "HIZ SINIRI"; `widget.night_city.state.no_credentials`: "NO LOGIN" → "GİRİŞ YOK"; `widget.night_city.state.loading`: "LOADING" → "OKUNUYOR"; `widget.status.paused`: "PAUSED" → "ASKIDA" |
| bekçi; bekçi // devrede; mola {countdown} | BEKÇİ; BEKÇİ // DEVREDE; MOLA {countdown} | `widget.night_city.guard.mark`: "GUARD" → "BEKÇİ"; `widget.night_city.guard.armed`: "GUARD // ARMED" → "BEKÇİ // DEVREDE"; `widget.nostromo.guard.hold_for`: "HOLD {countdown}" → "MOLA {countdown}" |
| eşik {percent}; devam {clock} {time_left}; ({countdown} sonra) | EŞİK {percent}; DEVAM {clock} {time_left}; ({countdown} SONRA) | `widget.nostromo.cap.tag`: "CAP {percent}" → "EŞİK {percent}" |
| tempoda; geride {points} puan; {age} önce | TEMPODA; GERİDE {points} PUAN; {age} ÖNCE | `widget.night_city.pace.on`: "ON PACE" → "TEMPODA"; `widget.nostromo.pace.behind`: "BEHIND {points} PTS" → "GERİDE {points} PUAN"; `widget.night_city.age.old`: "{age} OLD" → "{age} ÖNCE" |
| dikkat; kritik | DİKKAT; KRİTİK | `widget.nostromo.state.warning`: "ADVISORY" → "DİKKAT" |
| giriş bulunamadı; panoyu açın | GİRİŞ BULUNAMADI; PANOYU AÇIN | `widget.nostromo.auth.no_login.line1`: "NO LOGIN FOUND" → "GİRİŞ BULUNAMADI"; `widget.nostromo.auth.no_login.line2`: "OPEN THE DASHBOARD" → "PANOYU AÇIN" |

Names from Claude Code under capitals follow the page's language: a name such as `Haiku`, `Edit`, `Medium` or `High` is drawn `HAİKU`, `EDİT`, `MEDİUM`, `HİGH`; `SONNET`, `OPUS`, `FABLE` and `CLAUDE CODE` hold no `i`. Examples with the name in front: `HAİKU HAFTALIK` (`widget.nostromo.limit.scoped`: "{name} WEEKLY" → "{name} HAFTALIK"). The kept variant names already in capitals (TERMINAL, STATIC) are placeholders and are never re-cased.

### Keys where a varying name starts the text

Turkish word order puts the name first (`{name} haftalık`), so a name starts the text in these keys, flagged by the translators. Where the first letter takes a capital by Turkish's rule (the alerts' titles go through the app's capitalisation), a name such as iPhone is drawn `İphone`: `İphone haftalık`. A name starting a row or a title cannot take an ending, so the noun after it does.

| Key | English | Turkish now |
|---|---|---|
| `limit.name.scoped` | "{name} weekly" | "{name} haftalık" |
| `toast.alert.name.scoped` | "{name} weekly" | "{name} haftalık" |
| `cost.haiku.title` | "{model} share" | "{model} modelinin payı" |
| `cost.haiku.share` | "{model} share of cost" | "{model} modelinin maliyet payı" |
| `cost.why.haiku_share` | "{model} is the small, cheap model {product} uses for background work. A high share usually means subagents are doing a lot of the work." | "{model} modeli, {product}'un arka plan işleri için kullandığı küçük ve ucuz modeldir. Yüksek pay, işin çoğunu alt ajanların yaptığını gösterir." |
| `cost.why.haiku_main` | "{model} work in the conversations you drive yourself." | "{model} modelinin sizin yönettiğiniz konuşmalardaki işi." |
| `cost.why.haiku_sub` | "{model} work done by subagents that Claude started on its own." | "{model} modelinin, Claude'un kendiliğinden başlattığı alt ajanlarca yaptığı iş." |
| `efficiency.tool_mix.calls` | "{name}: {count} calls" | "{name}: {count} çağrı" |
| `overview.efficiency.scoped` | "{name}" | "{name} için" |
| `efficiency.mcp.tip` | "{server} (MCP server): {calls} across {tools}" | "{server} (MCP sunucusu): {tools} genelinde {calls}" |
| `efficiency.effort.tip` | "{effort}: {cost} API-equivalent, {count} requests" | "{effort}: API fiyatıyla {cost}, {count} istek" |
| `history.export.downloaded` | "Downloaded {name}" | "{name} indirildi" |
| `history.export.reason_write_failed` | "could not write {name}: {reason}" | "{name} dosyası yazılamadı: {reason}" |
| `widget.limit.scoped` | "{name} WEEKLY" | "{name} HAFTALIK" |
| `widget.guard.scoped` | "{name} weekly" | "{name} haftalık" |
| `widget.nostromo.limit.scoped` | "{name} WEEKLY" | "{name} HAFTALIK" |
| `widget.night_city.limit.scoped` | "{name} WEEKLY" | "{name} HAFTALIK" |
| `widget.gates.limit.scoped` | "{name} weekly" | "{name} haftalık" |
| `widget.gates.guard.scoped` | "{name} weekly" | "{name} haftalık" |
| `widget.nostromo.guard.limit` | "{name} {percent}" | "{name} {percent}" |
| `widget.night_city.guard.limit` | "{name} {percent}" | "{name} {percent}" |
| `widget.gates.guard.limit` | "{name} {percent}" | "{name} {percent}" |
| `widget.starbase.limit.scoped` | "{name} WEEKLY" | "{name} HAFTALIK" |
| `widget.starbase.limit.scoped_short` | "{name} 7D" | "{name} 7G" |
| `widget.starbase.guard.limit` | "{name} {percent}" | "{name} {percent}" |

## Shortened to fit

Each row is a string whose natural Turkish did not fit its box, or whose full form was changed after measuring. "Full form" is the word first written (or, for a standard abbreviation, the word in full); "Short form" is what the catalog holds. In the widget rows the room is given where it was measured.

| Key | Where it shows | English | Full form | Short form | Why |
|---|---|---|---|---|---|
| `limit.pace.ahead` | a limit card's pace chip (106 px, 13 capitals) | "Ahead of pace" | Tempodan önde | "Önde" | The full form is 13 capitals and a chip never wraps; the pace line below says `tempodan önde` |
| `limit.pace.under` | a limit card's pace chip (106 px, 13 capitals) | "Under pace" | Tempodan geride | "Geride" | The full form is 15 capitals; the pace line below says `tempodan geride` |
| `widget.night_city.resets.at` | Night City's floating row, the reset (128.3 px) | "RST {clock}" | SIFIRLAMA {clock} | "BİTİŞ {clock}" | `SIFIRLAMA CMT ÖS 12:59` is 135.5 px beside a Turkish 12-hour clock, past the row's 128.3, and as wide beside English's own clock (`MON 12:59 PM`), so the word is shortened rather than left to give way; `BİTİŞ` measures 111.2. `bitiş` means end: a question |
| `widget.night_city.band.expired` | the Night City stale band, cause when the sign-in ran out (220 px with the age) | "RELINK // USE {product}" | giriş süresi doldu // {product} kullanın | "{product} KULLANIN" | The first half is dropped: the full cause would cut the age |
| `widget.night_city.band.refused` | the Night City stale band, cause when the usage API turned the sign-in down (220 px with the age) | "RELINK // RUN {command}" | yeniden bağlan // {command} çalıştırın | "{command} ÇALIŞTIRIN" | The first half is dropped to keep the age |
| `widget.night_city.state.offline` | the Night City strip, status tag (about 45 px) | "OFFLINE" | çevrimdışı | "AĞ YOK" | The full word measures 45.3 and is cut; `AĞ YOK` measures 40.4 |
| `widget.night_city.state.loading` | the Night City strip, status tag (about 45 px) | "LOADING" | yükleniyor | "OKUNUYOR" | The full word measures 48.3 and is cut; `OKUNUYOR` measures 43.1 |
| `widget.nostromo.auth.refused.line2` | Nostromo's message, a shrink-only box (242 px at 1.25x) | "RUN {command} IN {product}." | {product} içinde {command} komutunu çalıştırın. | "{product}'DA {command} KOMUTUNU ÇALIŞTIRIN." | The full form needs 257.6 px of 242; `{product}` is always Claude Code, so the ending is allowed |
| `widget.stale.refused` | a widget line when the sign-in is refused | "LOGIN REFUSED - RUN {command} IN {product}" | giriş reddedildi - {product} içinde {command} komutunu çalıştırın | "GİRİŞ REDDEDİLDİ - {product}'DA {command} KOMUTUNU ÇALIŞTIRIN" | The same wording as Nostromo's refused line |
| `widget.gates.footer.refused_step` | the gates widget footer, the step after the lead | "Run {command} in {product}." | {product}'da {command} komutunu çalıştırın. | "{product}'da {command} çalıştırın." | With `komutunu` the step needs 209.6 px of 179.2 beside its lead, and the lead is left out; without it, 156.6. The first draft was `{product} içinde {command} komutunu çalıştırın.` |
| `widget.gates.footer.stale_step` | the gates widget footer, the step of the stale line (155.2 px) | "Send {product} a message." | {product} içinde bir mesaj gönderin. | "{product}'a mesaj gönderin." | The full form is 193.5 px and drops the footer's lead; the ending after `{product}` measures 153.8 of 155.2 |
| `nav.colour.short.system` | the gates look's three-letter colour labels (here Sistem; the others are `Sis`, `Mav`, `Pet`, `Mor`, `Pem`, `Tur`, `Yeş` in the catalog's order of names) | "Sys" | Sistem | "Sis" | Three letters are asked by the key's note, cut from the names; not a standard abbreviation: a question |
| `efficiency.cache.writes_1h` | Efficiency, the cache rows | "Writes, 1 hour" | Yazmalar, 1 saat | "Yazmalar, 1 sa" | `sa` is the standard abbreviation of `saat` |
| `efficiency.cache.writes_5m` | Efficiency, the cache rows | "Writes, 5 min" | Yazmalar, 5 dakika | "Yazmalar, 5 dk" | `dk` is the standard abbreviation of `dakika` |
| `efficiency.pipeline.seconds` | Efficiency, the pipeline rows | "{seconds} s" | {seconds} saniye | "{seconds} sn" | `sn` is the standard abbreviation of `saniye` |
| `overview.efficiency.month`, `.cycle` | the Overview's efficiency card, the note beside its title | "this month", "this cycle" | bu ay, bu fatura dönemi | "bu takvim ayı", "bu fatura ayı" | With the full forms the note moved between the title's line and a line of its own when the report landed (Nostromo, Night City and Edgerun, 1200 × 780 and 1060 × 640); the new pair has the same width, so the note keeps its place. A billing cycle runs a month: a question |
| `overview.models.month`, `.cycle` | the Overview's models card, the note beside its title | "share of cost, month", "share of cost, cycle" | maliyet payı, ay; maliyet payı, fatura dönemi | "maliyet payı, takvim ayı", "maliyet payı, fatura ayı" | The same move as the efficiency note's, settled the same way |
| `limit.forecast.more_readings` | a limit card, the forecast's place while readings are too few | "Forecast needs more readings" | Tahmin için daha fazla okuma gerekir | "Tahmin için okuma yetersiz" | The full form took a line more than the forecast that replaces it at 1060 × 640, so the limit row got 13 to 14 px shorter when the reports landed |
| `limit.forecast.more_time` | a limit card, the forecast's place while the window is too young | "Projection needs more time" | Öngörü için daha fazla zaman gerekir | "Öngörü için süre yetersiz" | The same shape as `more_readings`, which stands in the same place |
| `settings.update.progress.step.restart` | Settings, the update's step chips (one line) | "Restart" | Yeniden başlatma | "Yeniden başlat" | The step chips are verb stems, as Windows' buttons are (`İndir`, `Denetle`, `Yeniden başlat`) |
| `widget.starbase.resets.at` | the Starbase widgets, a row's reset | "RST {clock}" | SIFIRLAMA {clock} | "BİTİŞ {clock}" | Night City's short word, so the theme's rows keep their reset beside a chip too (`SIFIRLAMA CMT ÖS 12:59` is 98.3 px in Federation, `BİTİŞ CMT ÖS 12:59` 76.5). `bitiş` means end: a question on Night City's key |
| `widget.starbase.message.refused` | Federation's message, a pill that only shrinks (230 px) | "SIGN-IN REFUSED · RUN {command} IN {product}" | {product}'da {command} komutunu çalıştırın | "GİRİŞ REDDEDİLDİ · {product}'DA {command} ÇALIŞTIRIN" | With `KOMUTUNU` it fits only at the smallest size (285.5 px at the usual one); without it, one step larger (235.8), as Gates' step |
| `widget.starbase.federation.status.offline` | Federation's header, the end cap | "OFFLINE" | çevrimdışı | "BAĞLANTI YOK" | The cap is hollow there, and a word with marks over and under (`Ç`, `İ`) has no room inside its line at the usual size; `BAĞLANTI YOK` has marks over it only |
| `widget.starbase.status.loading` | the Starbase widgets but Dominion's, the status word | "READING" | yükleniyor | "OKUNUYOR" | Night City's strip word, and English's own (READING) |
| `widget.starbase.limit.scoped_short` | the Starbase widgets, a row's name where the long one has no room | "{name} 7D" | {name} haftalık | "{name} 7G" | The second step before a cut: the strip's own tag `7G` |
| `overview.cost.of_cycle` | the Overview's cost card on a sub-tab, under the window's share of the cycle | "Of this cycle" | Fatura dönemi payı | "Aylık pay" | Room about 100 px beside the share at 1060 × 640 (Gates, and Nostromo beside a scoped model's wider cost: about 13 capitals): early in a cycle, when 7D's share is %100, the full form took a second line and the card grew on that tab (Chris's answer 5 on #126, 2026-12-24). The billing cycle as a month, as the two card notes' `fatura ayı`; `Dönem payı` would fit but name the window (rule 10), and `Fatura ayı payı` still takes two lines in Nostromo on a scoped model's tab |
| `overview.cost.of_week` | the Overview's cost card on a scoped model's tab, a tile's label | "Of week's cost" | Haftalık maliyet payı | "Haftalık pay" | A tile has about 92 px at 1060 × 640 (Starbase's Republic), about 12 capitals; the full form took two lines and the card grew on that tab (Chris's answer 5 on #126, 2026-12-24) |
| `overview.cost.per_day` | the Overview's cost card on 7D, a tile's label | "Avg per day" | Günlük ortalama | "Gün başına" | The same tile room; the full form took two lines in Starbase's Republic and the card grew on 7D (Chris's answer 5 on #126, 2026-12-24). No abbreviation (rule 13) |
| `overview.cost.per_hour` | the Overview's cost card on 5H, a tile's label | "Avg per hour" | Saatlik ortalama | "Saat başına" | The same tile on 5H, shortened with `per_day` so the two read alike (Chris's answer 5 on #126, 2026-12-24) |
| `overview.efficiency.scoped` | the Overview's cache card on a scoped model's tab, the note beside its title | "{name}" (until Chris's answer 8c on #126, 2026-12-24: "{name} only") | yalnızca {name} | "{name} için" | Beside the title, where ALL's `bu fatura ayı` stands, at 1200 × 780: 83.6 px in Republic (about 13 capitals), 90.1 in Empire, 94.3 in Night City, 101.3 in Nostromo. `YALNIZCA FABLE` (87.9 to 107.8 px) went under the title there, and what stands under it in the card went 16 to 20 px lower (Chris's answer 6 on #126, 2026-12-24). The short form ('for {name}', rule 4's postposition, which puts nothing on the name) is 59.1 to 77.0 px with Fable's name and 69.6 to 84.7 px with a 6-letter name (Sonnet): it holds both in every look, as a scoped limit may name another model. Not taken: `sadece {name}` (77.8 to 92.4 px with Fable's name), which took a 6-letter name under the title in Republic, Empire and Night City (88.2, 93.5 and 98.9 px, the review of answer 6). The glossary's `yalnızca {name}` (scoped to {name}) stays on Limits (`limits.meta.scoped`). Question 106 |
| `overview.window.session_own` | the Overview's cost card on 5H, in its note, once an old reading's block has ended | "block, this PC" (until Chris's answer 8a on #126, 2026-12-24: "this PC's own block") | bu bilgisayarın kendi bloğu | "bilgisayarın bloğu" | {window} in `overview.cost.meta_window` ("… · liste fiyatlarıyla"), beside the title where ALL's dates stand: these words have 132.1 px in Dominion at 1200 × 780. The full form took a second line there where ALL's note takes one (no card moved: ALL's title takes two lines there) (Chris's answer 6 on #126, 2026-12-24). The short form is 118.8 px; it leaves out `bu` and `kendi`. Not taken: `bu bilgisayarın bloğu` (138.6 px). Question 106 |
| `overview.window.weekly_own` | the Overview's cost card on 7D and a scoped model's tab, in its note, once an old reading's week has ended | "7 days, this PC" (until Chris's answer 8a on #126, 2026-12-24: "this PC's last 7 days") | bu bilgisayarda son 7 gün | "bilgisayarda 7 gün" | The same note and room (Chris's answer 6 on #126, 2026-12-24). The short form is 118.8 px; it leaves out `bu` and `son`. Not taken: `bu bilgisayarda 7 gün` (138.6 px) and `bu bilgisayar: 7 gün` (132.0 px, 0.1 px to spare). Question 106 |
| `overview.cost.so_far` | the Overview's cost card on a sub-tab, beside the window's share, under `Aylık pay` | "{amount} so far" | şimdiye kadar {amount} | "şu ana dek {amount}" | Beside the share: 106.4 px in Gates at 1200 × 780 early in a cycle, when Fable's cost ($41,02) stands beside it. The full form (112 px with $116,10) took a second line there and the cost card grew 0.6 px (Chris's answer 6 on #126, 2026-12-24). The short form is 95.7 px (102.9 with $1.116,10). Not taken: the Cost page's `şu ana kadar` (105.8 px, 0.6 px to spare). Question 106 |

## Widget boxes that give way

Some boxes cannot hold the natural Turkish word, and the widget is built to give way (leave a part out, cut with an ellipsis, drop a part) instead of the Turkish being cut or invented. In each case the natural word is kept and the shorter word is named as not taken.

- **The guard footer's rest after the hold word.** "Devam {clock} {time_left}" beside the hold's widest countdown in the reader's units (`23sa 59dk sonra`) needs 183.4 px on Turkish's 24-hour clock and 200.6 px on a 12-hour one (`ÖS 12:59`), of the guard footer rest's 178.6, as English's own widest does: the spaces round the dot narrow, then the time left steps aside (#157: a time is never cut, English's widest lines included); the hover card's guard bar shows it whole. With CLDR's narrower units (`23s 59d`) the 24-hour line fitted (172.3 px). `Devam` is the shortest usual word for resumes, so no shorter word was left to take.

Turkish has no other accepted cut: Night City's row reset says "BİTİŞ {clock}" (see "Shortened to fit"), and the longest tray tooltip is 118 UTF-16 units of the 127 allowed.

## Questions for the reviewer

Each question gives the key, the English, the Turkish now in the catalog and the doubt.

### Words and wording in the catalog

1. `cost.head.tokens`: "Tokens" → "Jeton". **Settled by the Turkish reader (2026-12-11): `jeton`**, everywhere token means the model's tokens; a sign-in token stays `belirteç`.
2. `settings.row.launch_on_startup.help`: "Run the monitor when you sign in." → "Windows'a giriş yaptığınızda izleyiciyi çalıştır." and `signin.missing.title`: "No Claude sign-in yet" → "Henüz Claude girişi yok". The 5-hour window is `oturum` and every sign-in is `giriş`, Windows' own two strings included (not Windows' `oturum açtığınızda`), so `oturum` never means signing in. Acceptable?
3. `settings.guard.title`: "Usage guard" → "Kullanım bekçisi". `bekçi` was chosen because it fits where GUARD fits; the usual `koruma` and `kalkan` do not. Clear as a feature name?
4. `settings.guard.live.chip.armed`: "Armed" → "Devrede", `settings.guard.live.chip.holding`: "Holding" → "Bekletiyor" and `widget.nostromo.guard.hold_for`: "HOLD {countdown}" → "MOLA {countdown}". The guard's states are `devrede` (armed), `bekletiyor` (holding) and the HOLD chip `MOLA`; the wider `BEKLEME` was not taken (it pushes Nostromo's header age out at 150 % and leaves Night City's band too little room). Agree?
5. `header.link.paused`: "Paused" → "Askıda" and `widget.status.paused`: "PAUSED" → "ASKIDA". `askıda` is used for paused everywhere, where Windows writes `Duraklatıldı` (which does not fit Night City's header beside the guard chip, nor Gates' pill with its age). Acceptable?
6. `settings.guard.live.resume`: "Resume now" → "Şimdi sürdür" against `settings.guard.live.resumes`: "Resumes" → "Devam". `sürdür` is the action and `devam` the time work resumes, because `Sürdürme` is cut in Gates' hold line. Is the split natural?
7. `settings.guard.row.guard_session_cap.title`: "Session cap" → "Oturum eşiği". `eşik` for cap; the literal `tavan` (`Tavan %100`, 53.5 px) does not fit Gates' badge. Agree?
8. `limit.pace.on`: "On pace" → "Tempoda", `limit.diff.under`: "{points} pts, under pace" → "{points} puan, tempodan geride" and `widget.gates.pace.ahead_by`: "Ahead of pace by {points} pts" → "Tempodan {points} puan önde". The pace words are `tempo`, `tempodan önde`, `tempoda`, `tempodan geride`, with `puan` written whole for "pts" (Turkish has no standard abbreviation of `puan`). Natural?
9. `limit.name.scoped_unnamed`: "Weekly scoped" → "Ayrı haftalık" and `settings.row.show_scoped_rows.title`: "Scoped rows" → "Ayrı limit satırları". `ayrı` for scoped, and `yalnızca {name}` for "scoped to {name}"; `özel`, `kısmi` and `kapsamlı` were not taken. Is `ayrı` clear?
10. `window.cycle.label`: "Billing cycle" → "Fatura dönemi" and `cost.head.window`: "Window" → "Dönem". `dönem` for a time window, `pencere` for a screen's window, and `fatura dönemi` always in full for the billing cycle. Agree?
11. `settings.update.button.install`: "Install update" → "Güncelleştirmeyi kur". `kur` and `kurulum` for install, where Microsoft writes `yükle`, so that `yükleniyor` means loading alone. Agree?
12. `tray.menu.open_dashboard`: "Open dashboard" → "Panoyu aç". `pano` for the dashboard, where Windows also calls the clipboard `Pano` (the clipboard line is `signin.copy.title.copied`: "Copied to the clipboard" → "Panoya kopyalandı"). Or `gösterge paneli` (longer)?
13. `settings.row.show_floating.title`: "Floating widget" → "Kayan pencere öğesi". `pencere öğesi` for widget (Windows 11's `Pencere öğeleri`), or `widget`, as many users say?
14. `settings.guard.setup.hooks`: "Hooks" → "Kancalar". `kanca` for hook (Microsoft's `web kancası`), or `hook`, as Claude Code's settings file names it?
15. `cost.threads.title`: "Main and subagents" → "Ana konuşmalar ve alt ajanlar". `alt ajan` for subagent and `ana konuşma` for main thread; Microsoft's `aracı` for agent and `iş parçacığı` for thread were not taken. Natural?
16. `efficiency.cache.note`: "Prompt tokens: cache reads, cache writes, fresh input" → "Jetonlar: önbellekten okumalar, önbelleğe yazmalar, yeni girdi". **Settled by the Turkish reader (2026-12-11):** prompt tokens are plain `jetonlar` (and `efficiency.context.meta` "istek başına jeton").
17. `settings.update.button.check`: "Check for updates now" → "Güncelleştirmeleri şimdi denetle". `güncelleştirme` (Windows') or the shorter, common `güncelleme`?
18. `shell.nav.limits`: "Limits" → "Limitler". `limit` for a plan limit (what Turkish users say) rather than Windows' `sınır`, which stays the rate limit's. Agree?
19. `header.link.rate_limited`: "Rate limited" → "Hız sınırı" and `status.detail.rate_limited`: "Usage API rate limited" → "Kullanım API'si hız sınırına takıldı". `hız sınırı` for rate limited, which also reads as a road's speed limit. Clear here?
20. `cost.head.api_equiv`: "API-equiv." → "API fiyatıyla" and `cost.api_equivalent`: "{amount} API-equivalent" → "API fiyatıyla {amount}". `API fiyatıyla` for API-equivalent; the literal is `API eşdeğeri` and another option is `API karşılığı`. Which as a column head?
21. `settings.alerts.meta`: "Windows notifications from the tray" → "Bildirim alanından Windows bildirimleri". `bildirim alanı` for the tray. Natural?
22. `nav.colour.title.teal`: "teal" → "petrol mavisi" and `settings.theme.accent.teal`: "Teal" → "Petrol mavisi". There is no single everyday word for teal; `petrol mavisi` is 13 letters and wraps to two lines inside the 86 px button, where `Turkuaz` (8 letters) would fit on one. Which?
23. `settings.theme.accent.rose`: "Rose" → "Pembe". `Pembe` was chosen, since `Gül` would read as the flower. Is it right, or does the accent look more like a deep rose (`Gül pembesi`)?
24. `limit.fact.resets`: "Resets {time}" → "Sıfırlama {time}". `sıfırlama` for resets. Agree?
25. `settings.row.show_taskbar.help`: "Show the strip beside the clock." → "Şeridi saatin yanında göster." and `settings.row.plan_price_override.title`: "Plan price override" → "Plan fiyatını geçersiz kıl". Settings' help lines and row titles use Windows' short command form (`Şeridi saatin yanında göster.`) rather than the polite imperative (`gösterin`). For the override, English is a noun and Turkish is a command. Keep the command form for a settings row?
26. `about.credits.title`: "Credits" → "Emeği geçenler". `Emeği geçenler` for About's Credits. Natural for who built it?
27. `efficiency.productivity.commits`: "Commits" → "Commit" and `efficiency.productivity.pushes`: "Pushes" → "Push". `Commit`, `push`, `pull request` and `PR` are left in English. Would `İşleme` and `Gönderme` read better (VS Code's Turkish says `İşle` and `Gönder`; Azure DevOps says `çekme isteği` for pull request)?
28. `settings.row.launch_on_startup.help`: "Run the monitor when you sign in." → "Windows'a giriş yaptığınızda izleyiciyi çalıştır.". `izleyici` for the monitor (Windows' `Kaynak İzleyicisi`). Natural for the app?
29. `header.age`: "Data age {age}" → "Veri yaşı {age}". `Veri yaşı` for the data's age, or `Son veri: 41dk önce`?
30. `banner.stats.old_line`: "The latest refresh failed ({reason}). These figures are from {age} ago." → "Son yenileme başarısız oldu ({reason}). Bu rakamlar {age} öncesine ait.". `{age} öncesine` puts the ending on `önce`, not on the duration. Natural with a duration such as `3 sa 27d`?
31. `page.night_city.chip.warn`: "Warn" → "Dikkat", `widget.nostromo.state.warning`: "ADVISORY" → "DİKKAT" and `limits.severity.warning`: "advisory" → "dikkat". `DİKKAT` for the warning chips and states, keeping `uyarı` for the alerts. Agree?
32. `signin.missing.renews`: "{product} renews the sign-in when you use it. If the monitor later says the sign-in has expired, send {product} a message." → "{product}, kullandığınızda girişi tazeler. İzleyici daha sonra girişin süresinin dolduğunu söylerse {product}'a bir mesaj gönderin." and `widget.nostromo.auth.expired.line2`: "USE {product} TO RESTORE." → "GİRİŞİ TAZELEMEK İÇİN {product} KULLANIN.". `tazele` for renewing the sign-in, so that `yenile` is the Refresh button's alone. Natural?
33. `toast.alert.threshold`: "{name} limit at {percent}" → "Limit uyarısı: {name}, {percent}" and `toast.alert.reset`: "{name} limit reset" → "Limit sıfırlandı: {name}", with the names `toast.alert.name.session`: "Session" → "Oturum", `toast.alert.name.weekly`: "Weekly" → "Haftalık", `toast.alert.name.scoped_unnamed`: "Weekly scoped" → "Ayrı haftalık", `toast.alert.name.unlabelled`: "Scoped" → "Ayrı limit" and `toast.alert.reset_unnamed`: "Usage limit reset" → "Kullanım limiti sıfırlandı". The titles hold the word `limit` (`Limit uyarısı: {name}, {percent}`, `Limit sıfırlandı: {name}`) and the names are bare, so a title reads right whatever the name is. The glossary's first plan had put the word `limit` into the names (`Oturum limiti`, `Haftalık limit`), so that a noun or an adjective takes the compound ending correctly; the catalog does otherwise. Do the titles read naturally?
34. `settings.guard.live.told`: "Told this episode" → "Bu dönemde bildirilen". `dönem` is the window word elsewhere. Is it right for an episode of the guard holding?
35. `settings.guard.live.not_told`: "{count} conversations: their agents were" → "{count} konuşma: ajanlarına bildirildi", under the label `Bildirilmeyen`. Read together it says "not told: 2 conversations: their agents were told". Does that read clearly?
36. `limit.fact.in`: "In {time}" → "Kalan {time}" (the `{time}` also fills with `format.now`: "now" → "şimdi"). `Kalan {time}` is used because no ending may sit on `{time}`, so no `sonra` form. It reads `Kalan şimdi` for now. Acceptable, or is another form wanted for the now case?
37. `ratio.note`: "1 cell = {count} months of {plan} plan" → "1 hücre = {count} ay {plan} planı" with `plan.unknown`: "Unknown plan" → "Bilinmeyen plan". With an unknown plan it would read "Bilinmeyen plan planı". Is `ratio.note` ever used with an unknown plan?
38. `overview.cost.ratio_label`: "{multiple} months of the plan" → "{multiple} aylık plan". Is `{multiple} aylık plan` clear?
39. `cost.value.note_override`: "{scale} ({price} a month, your override)" → "{scale} ({price} / ay, sizin ayarınız)". `sizin ayarınız` keeps a possessive the label rule avoids. Better wording for a price the user set?
40. `limits.verdict.session.limited`: "Limited" → "Doldu". `Doldu` (used up) as a short chip, against `limit.forecast.limited`: "Limit reached" → "Limite ulaşıldı". Clear as the used-up chip?
41. `nav.colour.short.system`: "Sys" → "Sis" and its siblings (`Sis`, `Mav`, `Pet`, `Mor`, `Pem`, `Tur`, `Yeş`). Three-letter labels cut from the colour names, not standard abbreviations. Acceptable?
42. `signin.copy.select`: "Press Ctrl+C" → "Ctrl+C tuşlarına basın". Long for a short button beside the command. Is the shorter `Ctrl+C'ye basın` wanted if it overflows?
43. `history.matrix.title`: "When you work" → "Çalışma saatleri" and `history.odometer.title`: "All-time odometer" → "Tüm zamanlar sayacı". Are `Çalışma saatleri` (working hours) for "When you work" and `Tüm zamanlar sayacı` (counter) for "All-time odometer" clear?
44. `efficiency.pipeline.ingest`: "Ingest" → "Okuma", `efficiency.pipeline.last_ingest`: "Last ingest" → "Son okuma" and `nav.health.ingest`: "Ingest {percent}" → "Okunan {percent}". Is `Okuma` clear for ingest, or would `İçe aktarma` be better?
45. `settings.guard.live.watching`: "Watching {limits}. Every watched limit is under its cap." → "{limits} izleniyor. İzlenen her limit eşiğinin altında.", built from `settings.guard.live.watched.session`: "the session limit at {percent}" → "{percent} düzeyinde oturum limiti", `settings.guard.live.watched.weekly`: "the weekly limit at {percent}" → "{percent} düzeyinde haftalık limit" and `settings.guard.live.watched.scoped`: "each model’s weekly limit at {percent}" → "{percent} düzeyinde her modelin haftalık limiti" joined by `ve`. Does the joined sentence read naturally?
46. `history.compare.pages.unit_km`: "km of printed pages" → "km basılı sayfa" against `history.compare.pages.unit_m`: "metres of printed pages" → "metre basılı sayfa". English mixes km and metres; should the Turkish write `m` for metres?
47. `settings.guard.work.unknown`: "{count} {kind}s" → "{count} {kind}". The word for a kind of work is the monitor's English word passed through (for example "job"). Expected?
48. `page.night_city.boot.daemons`: "Daemons loaded" → "Daemon programlar yüklendi". The English-origin word `Daemon` is kept. Acceptable?
49. `settings.setting.guard_resume_stagger_s`: "stagger" → "kademe aralığı". `kademe aralığı` is the translator's pick for the gap between resumed sessions. Confirm the word; the guard's rows in the other batches should match it.
50. `signin.expired.refused`: "Only a new sign-in fixes this. Run {command} in PowerShell, type {login} and sign in, then press {check}." → "Bunu yalnızca yeni bir giriş düzeltir. PowerShell'de {command} komutunu çalıştırın, {login} yazıp giriş yapın, ardından {check} öğesine tıklayın.". `{login}` is typed as a command after `yazıp`. Does the filled `/login` read right?

### Consistency across surfaces

51. `widget.nostromo.state.stale`: "LAST KNOWN" → "SON BİLİNEN" and `widget.nostromo.state.offline`: "NO CARRIER" → "SİNYAL YOK" are flavour words (`LAST KNOWN`, `NO CARRIER`), while the other looks say `widget.status.stale`: "STALE" → "ESKİ" and `tray.tip.status.offline`: "offline" → "çevrimdışı". Keep the Nostromo flavour?
52. `widget.nostromo.state.loading`: "ACQUIRING" → "ALINIYOR" ("ACQUIRING") and `header.link.loading`: "Acquiring" → "Alınıyor". `ALINIYOR` was chosen; `ediniliyor` was the alternative. Which?
53. `widget.nostromo.state.rate_limited`: "THROTTLED" → "KISILDI" says `KISILDI` (THROTTLED), against `header.link.rate_limited`: "Rate limited" → "Hız sınırı" for every other rate-limited status. Keep the Nostromo flavour word?
54. `header.link.live`: "Uplink live" → "Bağlantı etkin" says `Bağlantı etkin` and Gates says `page.gates.link.live`: "Live" → "Canlı" for the same state. Keep `etkin` for the header only?
55. `toast.update.title`: "{app} v{version} is available" → "{app} v{version} sürümü kullanılabilir" against `banner.update.title`: "{app} v{version} is available" → "{app} v{version} sürümü var". Same English, two phrasings. Which one?
56. `tray.menu.taskbar`: "Taskbar widget" → "Görev çubuğu pencere öğesi" against `settings.row.show_taskbar.title`: "Taskbar strip" → "Görev çubuğu şeridi" (English: widget and strip). Intended?
57. `settings.alerts.quiet.help`: "No notices between these times. They may cross midnight." → "Bu saatler arasında bildirim yok. Gece yarısını geçebilir.". `bildirim` for notices and `uyarı` for alerts are kept apart on purpose. OK?
58. `settings.switch.on`: "On" → "Açık" and `settings.theme.mode.light`: "Light" → "Açık". Windows writes `Açık` for both On and Light, and the catalog keeps that. Agree?

### Suffixes, names and capitals

59. Every ending after a kept name is written after the apostrophe U+0027 (`Windows'ta`), as Microsoft's Turkish writes it, rather than U+2019. Which should the one catalog use?
60. `widget.nostromo.auth.refused.line2`: "RUN {command} IN {product}." → "{product}'DA {command} KOMUTUNU ÇALIŞTIRIN.", `widget.stale.refused`: "LOGIN REFUSED - RUN {command} IN {product}" → "GİRİŞ REDDEDİLDİ - {product}'DA {command} KOMUTUNU ÇALIŞTIRIN", `widget.gates.footer.refused_step`: "Run {command} in {product}." → "{product}'da {command} çalıştırın." and `widget.gates.footer.stale_step`: "Send {product} a message." → "{product}'a mesaj gönderin." write the ending after `{product}` (`{product}'da`, `{product}'a`) to fit their boxes, where the longer `içinde` form is used elsewhere. Do they read naturally? The last one also leaves out `komutunu`.
61. `setup.no_claude`: "{product} was not found on this PC: there is no {program} command on the PATH. The copy inside the {editor} extension is not on it; install {product} itself (see the README)." → "Bu bilgisayarda {product} bulunamadı: PATH içinde {program} komutu yok. {editor} uzantısının içindeki kopya PATH içinde değildir; {product} uygulamasının kendisini kurun (README'ye bakın)." and `setup.vscode_warning`: "This card checks only the {program} command. {product} in {editor} has its own version: in {editor}, check under Extensions that it is {min} or newer." → "Bu kart yalnızca {program} komutunu denetler. {editor} içindeki {product} uygulamasının kendi sürümü vardır: {editor} içinde Uzantılar bölümünden sürümün {min} veya daha yeni olduğunu denetleyin." write `{product} uygulamasının`, while the sign-in lines write `{product}'a` and `{product}'u` (`signin.missing.renews`: "{product} renews the sign-in when you use it. If the monitor later says the sign-in has expired, send {product} a message." → "{product}, kullandığınızda girişi tazeler. İzleyici daha sonra girişin süresinin dolduğunu söylerse {product}'a bir mesaj gönderin."). Should one pattern be used?
62. A name that starts a row or a title cannot take an ending, so a noun follows it (`cost.haiku.title`: "{model} share" → "{model} modelinin payı", `limit.name.scoped`: "{name} weekly" → "{name} haftalık"); the alerts' name `toast.alert.name.scoped`: "{name} weekly" → "{name} haftalık" draws a name such as iPhone as `İphone`. Does a name written this way look right to a Turkish reader?
63. `widget.nostromo.limit.scoped`: "{name} WEEKLY" → "{name} HAFTALIK". Names from Claude Code under capitals follow the page's language (`HAİKU HAFTALIK`, `EDİT`, `MEDİUM`, `HİGH`). Do the dotted capitals read right on the widget?

### Claude's own words, titles and the installer

64. `cost.fast.title`: "Fast mode" → "Hızlı mod" (also in `cost.fast.requests`, `cost.fast.note` and `cost.why.fast_mode`). Fast mode is Claude Code's setting, translated as a description. Keep the English name `Fast mode` instead? (The burn rate's chip `Hızlı` is on another page.)
65. `limits.credits.title`: "Usage credits" → "Kullanım kredileri", `cost.fast.meta`: "paid from usage credits" → "kullanım kredilerinden ödenir" and `settings.row.alert_on_credits.title`: "Usage credits in use" → "Kullanım kredileri kullanılıyor". `kullanım kredileri` is a literal rendering. Does Anthropic's Turkish use another term?
66. The two book titles used as size comparisons. `history.compare.war_and_peace.unit`: "copies of War and Peace" → "Savaş ve Barış nüshası" writes the title of Turkish editions, `Savaş ve Barış`. `history.compare.britannica.unit`: "sets of the Encyclopaedia Britannica" → "Encyclopaedia Britannica takımı" keeps the Encyclopaedia Britannica as published, though a Turkish adaptation appeared as `Ana Britannica`. Which?
67. Windows' and VS Code's menu names: VS Code's view `Uzantılar` (`setup.vscode_warning`: "This card checks only the {program} command. {product} in {editor} has its own version: in {editor}, check under Extensions that it is {min} or newer." → "Bu kart yalnızca {program} komutunu denetler. {editor} içindeki {product} uygulamasının kendi sürümü vardır: {editor} içinde Uzantılar bölümünden sürümün {min} veya daha yeni olduğunu denetleyin."); Windows' `Başlat`, `Ayarlar`, `Çıkış` and `Ölçek`. Confirm each on a Turkish Windows and a Turkish VS Code.
68. `language.trial.keep`: "Keep" → "Değişiklikleri koru" and `language.trial.revert`: "Revert" → "Geri al". Confirm them against the Turkish Windows keep-or-revert prompt after a display change.
69. The installer's `StillRunningSetup` and `StillRunningUninstall` name `Yeniden dene` (Inno's word); Windows' own message box may show `Yeniden Dene`. Check on a real install which caption Retry shows.
70. The installer's `WebView2Offer` message keeps `Runtime` ("Microsoft Edge WebView2 Runtime"); Microsoft's Turkish documentation writes `Çalışma Zamanı`. Which?
71. The installer's `WebView2Checking`, `WebView2Installing` and `TakingOutOfClaudeCode` end with three ASCII dots, because English's do and Inno's own Turkish file does. OK to keep `...` there?

### Room in the widgets

72. `widget.night_city.resets.at`: "RST {clock}" → "BİTİŞ {clock}". The row's reset says `BİTİŞ` (end) instead of `SIFIRLAMA`, which runs past the row's 128.3 px beside a Turkish 12-hour clock (135.5 px). Is `BİTİŞ` clear as the moment the limit resets?
73. `limit.pace.ahead`: "Ahead of pace" → "Önde" and `limit.pace.under`: "Under pace" → "Geride". The chips say `Önde` and `Geride` without `tempodan`, because the full forms are 13 and 15 capitals; the pace line below carries `tempodan önde` and `tempodan geride`. Do the chips read clearly alone?
74. `widget.night_city.band.expired`: "RELINK // USE {product}" → "{product} KULLANIN" and `widget.night_city.band.refused`: "RELINK // RUN {command}" → "{command} ÇALIŞTIRIN". The causes are worded short (the first half dropped) so the age is not cut. Is it right to word the cause short?
75. `widget.night_city.state.offline`: "OFFLINE" → "AĞ YOK" and `widget.night_city.state.loading`: "LOADING" → "OKUNUYOR". The Night City strip says `AĞ YOK` and `OKUNUYOR`, where every other surface says `çevrimdışı` (`tray.tip.status.offline`: "offline" → "çevrimdışı") and `yükleniyor` (`tray.tip.status.loading`: "loading" → "yükleniyor"): two wordings of one status, because the full words are cut by 0.3 px and 3.3 px. Accept the tags?
76. `widget.nostromo.window.session`: "5H" → "5S" and `widget.nostromo.window.weekly`: "7D" → "7G". The strip tags are `5S` and `7G` from CLDR's narrow units (`S` for saat, as the widgets' countdowns write `23S 59D`), because the standard `5 SA` does not fit Night City's 16 px label. Is `S` read as saat, with no clash with saniye (`sn`)?
77. `widget.gates.guard.resumes`: "Resumes {clock} {time_left}" → "Devam {clock} {time_left}". With the reader's units the hold line (` · Devam Cum 12:59 (23sa 59dk sonra)`, 183.4 of 178.6 px; 200.6 on a 12-hour clock) is past its room, as English's own widest line is: the spaces round the dot narrow, then the time left steps aside (#157), so the line reads ` · Devam Cum 12:59`. Does `Devam {clock}` read whole without the time left?

### Room on the dashboard

78. `overview.efficiency.month` and `.cycle`: "this month" → "bu takvim ayı", "this cycle" → "bu fatura ayı" (and the models card's "maliyet payı, takvim ayı", "maliyet payı, fatura ayı"). Chosen so the note keeps its place when the report lands (`bu ay` and `bu fatura dönemi` made it jump a line). Is `fatura ayı` clear for the billing cycle here, or is `fatura dönemi` worth the jump?
79. `limit.forecast.more_readings`: "Forecast needs more readings" → "Tahmin için okuma yetersiz", and `limit.forecast.more_time`: "Projection needs more time" → "Öngörü için süre yetersiz". Shortened so the limit cards keep their height when the forecast lands. Natural?

### Formats

80. **Durations.** They are not catalog words: the app writes them with its formats. **Settled by the Turkish reader (2026-12-11) and the owner:** CLDR's narrow minute `d` (`41d`, `41D` in capitals) read like an o or a 0, so Turkish writes the reader's units instead of CLDR's: hours `sa`, minutes `dk`, seconds `sn`, days `g`, every count alike (`3sa 27dk`, `41dk`, `12sn`, `2g 3sa`, `1sa`; `formats.READER_UNITS`). Where there is room the short units stay CLDR's (`3 sa. 27 dk.`).
81. **The clock.** Times follow the Windows clock setting, as in every language (the owner's decision, 2026-12-11): a Turkish Windows uses the 24-hour clock by default, so the page writes `14:00`; `ÖS 2:00` shows only on a Windows set to a 12-hour clock.

### The Starbase theme

82. `settings.theme.tagline.starbase`: "Rounded colour blocks for {federation} (default), red angled frames for {empire}, cyan keystone frames for {republic} and notched black screens for {dominion}. Dark only." → "{federation} için yuvarlatılmış renk blokları (varsayılan), {empire} için köşeli kırmızı çerçeveler, {republic} için kilit taşı biçiminde camgöbeği çerçeveler ve {dominion} için çentikli siyah ekranlar. Yalnızca koyu." The four names stay in English, as every variant's name does. Is `kilit taşı biçiminde` clear for a frame wide at the top and narrow at the foot, or is `yamuk biçimli` better?

The four looks say one thing each in their own voice, so some status words differ by look on purpose. All four looks' rooms are measured (#65): a key's budget note in `en.json` names each look's box it stands in, and what gives way in this language by design is listed with its reason in `tests/starbase_<variant>.py`.

83. The live link. `widget.starbase.federation.status.live`: "ONLINE" → "ÇEVRİMİÇİ", `widget.starbase.empire.status.live`: "TRACKING" → "İZLENİYOR", `widget.starbase.republic.status.live`: "LINKED" → "BAĞLI", `widget.starbase.dominion.status.live`: "ACTIVE" → "ETKİN". Do `İZLENİYOR` and `BAĞLI` read as "the link is up" on a small tag?
84. Rate limited. `widget.starbase.federation.status.rate_limited`: "RETRYING" → "YENİDEN DENENİYOR": the longest word of the end cap, set tighter to fit. Is there a shorter usual word for a monitor that tries again by itself? `widget.starbase.status.rate_limited`: "WAIT" → "HIZ SINIRI" stands where English only says to wait.
85. `widget.starbase.federation.status.offline`: "OFFLINE" → "BAĞLANTI YOK", where every other surface says `çevrimdışı` or `ağ yok` (see "Shortened to fit"). Accept a third wording, or use `AĞ YOK` here too?
86. `widget.starbase.republic.status.paused`: "SUSPENDED" → "ASKIYA ALINDI" and `widget.starbase.republic.status.loading`: "AWAITING" → "BEKLENİYOR": Republic's formal words beside the others' `ASKIDA` and `OKUNUYOR`. Natural?
87. A sign-in that ran out. `widget.starbase.empire.message.expired`: "SIGN-IN LAPSED · USE {product}" → "GİRİŞ GEÇERSİZ · {product} KULLANIN" and `widget.starbase.republic.message.expired`: "CREDENTIALS LAPSED · USE {product}" → "KİMLİK SÜRESİ DOLDU · {product} KULLANIN"; no sign-in: `widget.starbase.empire.message.no_login`: "NO ACCESS GRANTED · OPEN THE DASHBOARD" → "ERİŞİM VERİLMEDİ · PANOYU AÇIN" and `widget.starbase.republic.message.no_login`: "IDENTITY NOT SET · OPEN THE DASHBOARD" → "KİMLİK AYARLANMADI · PANOYU AÇIN". Does `kimlik` read as the sign-in there, and not as an identity card?
88. Severity. `widget.starbase.federation.severity.critical`: "ALERT" → "ALARM" (not `UYARI`, which names a usage alert), `widget.starbase.empire.severity.warning`: "RISING" → "YÜKSELİYOR" and `widget.starbase.empire.severity.critical`: "DANGER" → "TEHLİKE". Do they read as two steps, the second worse?
89. `widget.starbase.limit.scoped_unnamed_short`: "SCOPED" → "AYRI 7G": `ayrı` is the short form of `ayrı haftalık` and takes the strip's tag `7G` so it does not stand alone. Clear?

### The Overseer theme

90. `settings.theme.tagline.overseer`: "A worn grey instrument case worn on the wrist: textured screens, a needle gauge and a link lamp, in five colours." → "Bileğe takılan, yıpranmış gri bir cihaz kasası: dokulu ekranlar, ibreli bir gösterge ve bir bağlantı lambası, beş renkte." `bağlantı lambası` follows Gates' tagline (`bağlantı için tek bir lamba`). Is `ibreli gösterge` the usual name for a dial with a pointer?

Overseer's widget and hover card have words of their own from the first day (`widget.overseer.*`, #77): drafted from the shipped words of Starbase and Night City for the same things, so most follow the answers given there. Its rooms are measured (`tests/overseer_boxes.py`), and each key's budget note in `en.json` names its box. In its band, `MOLA 23SA 59DK` needs 82.5 px of the 72 the GUARD cell's plate leaves its words (the plate holds 80; `MOLA 2SA 14DK` needs 76.5), so the plate first sets its letters closer, then says `MOLA` alone, as the design has it (Chris accepted, #74); the hover card says when work resumes.

91. The band at the foot of the screen: `widget.overseer.band.link`: "LINK" → "BAĞLANTI", `widget.overseer.band.updated`: "UPDATED" → "GÜNCELLENDİ", `widget.overseer.band.plan`: "PLAN" → "PLAN", `widget.overseer.guard.mark`: "GUARD" → "BEKÇİ", and under it `widget.overseer.band.armed`: "ARMED" → "DEVREDE". Each is a key over its value. Do they read as labels? (`BAĞLANTI`, 54.7 px, is the widest LINK key of the four languages: the thumb beside it and `CANLI` keeps 6.7 px each side. A word over 56 px would drop the thumb.)
92. `widget.overseer.title.full`: "[PLAN USAGE]" → "[KULLANIM]", printed on the case with its square brackets, and `widget.overseer.peak.reading`: "PEAK {percent}" → "ZİRVE {percent}", the highest reading beside the needle gauge. Is `ZİRVE` clear, or is `EN YÜKSEK` better if it fits?
93. `widget.overseer.legend`: "PACE TICK: TIME ELAPSED" → "ÇİZGİ: GEÇEN SÜRE": what the tick across each bar stands for, on the hover card. Natural?
94. The taskbar strip's slot (#78): `widget.overseer.severity.warning_short`: "WARN" → "DİKKAT" and `widget.overseer.severity.critical_short`: "CRIT" → "KRİTİK", on an orange or a yellow plate after its mark. The slot is 48 px in English; these and `HIZ SINIRI` need more, so the strip is 10 px wider in Turkish in every state (318 px on the tall taskbars, 278 on the short ones). Is a shorter form usual on a small plate?
95. The dashboard's header (#80), printed on the metal of the case: `page.overseer.brand`: "USAGE" → "KULLANIM", the brand in large letters (24 px, about 200 px of room) over the product's name, and `page.overseer.age`: "DATA AGE" → "VERİ YAŞI", the label before the small screen that shows how old the figures are, on one line with `BAĞLANTI` and the Refresh key. Do they read as labels, and is the second short enough for one line?
96. The dashboard's opening (#81, option B as Chris approved it on 2026-12-23), Overseer's terminal hack, every word in capitals: `page.overseer.boot.code`: "ACCESS CODE REQUIRED" → "ERİŞİM KODU GEREKLİ" is now printed on the metal as the label of the small screen where the guesses are typed, in a column 112 px wide (four lines fit); `page.overseer.boot.tries`: "TRIES" → "DENEME" is printed above four lamps, one lit for each try left, in their 102 px; and two whole lines on the small screen, with the guess, a miss's 41 characters at most and the code's 40 (the cursor follows it): `page.overseer.boot.miss`: "{word} · DENIED · {n} IN PLACE" → "{word} · REDDEDİLDİ · {n} YERİNDE" (a wrong guess and how many of its letters are in their right place: `SAYAÇ · REDDEDİLDİ · 1 YERİNDE`) and `page.overseer.boot.hit`: "{word} · CODE ACCEPTED" → "{word} · KOD KABUL EDİLDİ" (`SINIR · KOD KABUL EDİLDİ`). They replace the first build's `denied`, `in_place` and `accepted`. Natural as a terminal's lines? `YERİNDE` or `DOĞRU YERDE`? `DENEME` above lamps that go out, or `HAK`?

### The Overview's sub-tabs (#126)

The Overview has a row of sub-tabs beside its title: `ALL`, `5H`, `7D` and one named by a scoped limit's model (`FABLE`, a name, never translated). `ALL` is the page as it always was; the others count the cost, cache and model mix of that limit's window. The row shares the heading's line with the page's sentence (`heading.overview.sub`), which now has less room beside it: where the sentence needs one more line there, the head grows and every card under it moves down. Drafts, for the native check. The tabs are stored in natural case, so a look sets their capitals by the page's language (`İ`).

97. The tabs: `overview.tabs.all`: "All" → "Tümü", `overview.tabs.session`: "5H" → "5S" and `overview.tabs.weekly`: "7D" → "7G", the widget's short words for the windows (`widget.overseer.window.*`). A screen reader calls the row `overview.tabs.label`: "Limit window" → "Sınır dönemi", and each tab `overview.tabs.name`: "{tab}, {window}", with `overview.tabs.all_window`: "every limit window" → "tüm sınır dönemleri" and `overview.tabs.scoped_window`: "its weekly limit" → "modelin haftalık sınırı". Natural as labels read aloud?
98. The cost card's title in a window: `overview.cost.title_session`: "API-equivalent cost, this block" → "API fiyatıyla maliyet, bu blok", `overview.cost.title_weekly`: "…, this week" → "…, bu hafta", `overview.cost.title_scoped`: "{name} cost, this week" → "{name} maliyeti, bu hafta", and beside it `overview.cost.meta_window`: "{window} · at list prices" → "{window} · liste fiyatlarıyla". The title shares its line with the note; a longer one moves the note under it and the card grows on that tab. Short enough?
99. The share of the cycle, in place of the plan's multiple: `overview.cost.of_cycle`: "Of this cycle" → "Aylık pay" (question 105), `overview.cost.so_far`: "{amount} so far" → "şu ana dek {amount}" (question 106), and, when the week began before the cycle (it then counts from the cycle's first day), a note under them, `overview.cost.counted_from`: "Counted from {date}." → "Sayım başlangıcı: {date}." ({date}, the cycle's first day, after a colon, so it takes no suffix; one line in a narrow card: a second makes the card taller than on ALL). Does it say "counted only from"?
100. The tiles: `overview.cost.requests`: "Requests" → "İstek", `overview.cost.per_hour`: "Avg per hour" → "Saat başına", `overview.cost.per_day`: "Avg per day" → "Gün başına" (the window's own average, unlike the burn rate's `$/sa`), and `overview.cost.of_week`: "Of week's cost" → "Haftalık pay" (question 105). Natural on a small label?
101. The cost card's chart: `overview.pace.title`: "{limit} · usage" → "{limit} · kullanım" with `overview.pace.meta`: "% of the limit" → "sınırın yüzdesi" (the limit's own readings, not a cost), and on 7D `overview.week.title`: "Daily · this week" → "Günlük · bu hafta", its first column's tooltip `overview.week.tip_from` (`{day} (başlangıç: {time}): …`) and its name `overview.week.label`. Natural?
102. The cards' notes in a window, as ALL's says the cycle: `overview.efficiency.session`: "this block" → "bu blok", `overview.efficiency.week`: "this week" → "bu hafta", `overview.efficiency.scoped`: "{name}" → "{name} için" (question 106), `overview.models.session`: "share of cost, block" → "maliyet payı, blok", `overview.models.week`: "share of cost, week" → "maliyet payı, hafta", and the model mix's last row under a model's tab, `overview.models.other`: "Others" → "Diğer" (one short word: the row's label has about 11 capitals of room in the narrowest looks, and "Diğer modeller" is cut there). Natural beside the cards' titles? English's `overview.efficiency.scoped` is the model's name alone since Chris's answer 8c on #126 (2026-12-24): "{name} only" went under the cache card's title in English with a six-letter name, Sonnet, in Starbase's Republic at 1060 x 640. The Turkish draft keeps `{name} için`, which holds in every look.
103. When the window has nothing: `overview.scope.no_session`: "No 5-hour block is open on this PC." → "Bu bilgisayarda açık 5 saatlik blok yok.", `overview.scope.no_scoped`: "No {name} requests on this PC in the 7-day window." → "7 günlük dönemde bu bilgisayarda {name} isteği yok." (`{name} isteği` is a compound: the name itself takes no suffix), and while an expired sign-in's old window has ended, the cost card's note names what is counted: `overview.window.session_own`: "block, this PC" → "bilgisayarın bloğu", `overview.window.weekly_own`: "7 days, this PC" → "bilgisayarda 7 gün" (the two: question 106). English's words for these two are shorter since Chris's answer 8a on #126 (2026-12-24: "this PC's own block" and "this PC's last 7 days" went under the cost card's title in English at 1060 x 640); the drafts keep theirs, which hold in every look. Clear?
104. 5H's words (Chris's answer 4 on #126, 2026-12-24: at 1060 x 640 no card moves between tabs in English). Where 5H's English said "session" it says "block", the app's word for this PC's 5-hour window, no longer than ALL's "cycle": `overview.cost.title_session` ("…, this block"), `overview.efficiency.session` ("this block"), `overview.models.session` ("share of cost, block") and a new key, `overview.window.session`: "5-hour block", the cost card's note on 5H while the reading is live, `{window}` in `overview.cost.meta_window` (the session card keeps `limit.meta.session`, "5-hour window"). The drafts follow with `blok`, Turkish's word for it in `overview.window.session_own` and `overview.scope.no_session`: "API fiyatıyla maliyet, bu blok", "bu blok", "maliyet payı, blok" and "5 saatlik blok". Room: the title shares its line with the note, as `overview.cost.title` ("…, bu fatura dönemi") does; the cache card's note about 13 capitals and the model mix's about 20, as `overview.efficiency.cycle` and `overview.models.cycle`; the cost card's note about 294 px, about 38 capitals, as `overview.cost.meta` (#141: Starbase's Republic gives it the least room). Is `blok` clear for the 5-hour window, or should Turkish keep `oturum`?
105. Early in a cycle (Chris's answer 5 on #126, 2026-12-24: at 1060 x 640 no card moves between tabs then either). The week began before the cycle, so 7D's share is the whole cycle (`%100`), the widest it gets, and the share's label and a tile's took a line more than ALL's: the cost card grew on 7D and on the scoped tab, and every card under it moved. Shortened (see "Shortened to fit"): `overview.cost.of_cycle` "Fatura dönemi payı" → "Aylık pay" (room about 100 px beside the share at 1060 x 640 (Gates, and Nostromo beside a scoped model's wider cost: about 13 capitals)), and the tiles (a tile has about 92 px at 1060 x 640 (Starbase's Republic), about 12 capitals): `overview.cost.of_week` "Haftalık maliyet payı" → "Haftalık pay", `overview.cost.per_day` "Günlük ortalama" → "Gün başına" and, so the two read alike, `overview.cost.per_hour` "Saatlik ortalama" → "Saat başına". `Aylık pay` names the billing cycle as a month, as the two card notes' `fatura ayı` do; `Dönem payı` fits too but names the window (rule 10), and `Fatura ayı payı` still takes two lines in Nostromo on a scoped model's tab (its card 8 px taller than on ALL there). Is `Aylık pay` clear as the share of this billing cycle's cost so far (`%35` over `Aylık pay` and `şu ana dek $116,10`), beside `Haftalık pay`, the share of the week's? And do `Gün başına` and `Saat başına` read as the window's own averages?
106. Notes that took another line on a tab (Chris's answer 6 on #126, 2026-12-24: at 1200 x 780 and 1060 x 640 no card moves between tabs, and each note keeps its line on every tab). Where a tab's words were longer than ALL's, a note went under its title or took a second line, so what stood under it in its card went lower. Shortened (see "Shortened to fit"), each with its room: the cache card's note on a model's tab, `overview.efficiency.scoped` "yalnızca {name}" → "{name} için" (beside the card's title at 1200 x 780, where ALL's `bu fatura ayı` stands: 83.6 px in Republic, about 13 capitals; it holds a 6-letter name too, Sonnet, where `sadece {name}` did not); once an old reading's window has ended, `overview.window.session_own` "bu bilgisayarın kendi bloğu" → "bilgisayarın bloğu" and `overview.window.weekly_own` "bu bilgisayarda son 7 gün" → "bilgisayarda 7 gün" (in the cost card's note: 132.1 px in Dominion at 1200 x 780); and beside the share, when Fable's cost stands beside it early in a cycle, `overview.cost.so_far` "şimdiye kadar {amount}" → "şu ana dek {amount}" (106.4 px in Gates at 1200 x 780). In Gates at 1060 x 640 Fable's cost early in a cycle (`$41,02`) leaves its share no room beside it, which no word holds: the share now stands closer under the figure (Gates' sheet), and the card keeps its height. Does `Fable için` ("for Fable") say "Fable only" clearly here, beside the card's title on Fable's tab, or is `sadece Fable` better (it fits Fable's name, but not a 6-letter one such as Sonnet in Republic, Empire or Night City)? Do `bilgisayarın bloğu` and `bilgisayarda 7 gün` still read as "this PC's own", without `bu` and `kendi`, or are `yerel blok` and `son 7 gün, yerel` ("local block", "last 7 days, local", 66.0 and 105.6 px) clearer? Is `şu ana dek` acceptable where the Cost page says `şu ana kadar`?

### The newer looks' rooms (#141)

The translator notes in `en.json` now give the smallest room any look gives a word, Starbase's four looks and Overseer's counted (#141). Checked against those rooms, the words below are longer than their room in the narrowest look. None is cut: each wraps or widens its column, as its note says. Drafts, for the native check.

107. `cost.head.cache_hit`: "Cache hit" → "Önbellek isabeti". 16 capitals against a heading's room of about 10 in Starbase's Empire (102 px against 80 in Overseer) at the narrowest window, so the heading wraps onto two lines there. Is a shorter usual heading for the cache-hit share known?
108. `cost.head.saved`: "Saved by cache" → "Önbellekle tasarruf". 19 capitals against about 16 in Starbase's Empire (126 px against 123 in Overseer) at the narrowest window, so it takes a second line there. Is a shorter wording natural?

## Every key stored in capitals, both forms

Each key's natural-case draft and the capitals the catalog stores, made from it by Turkish's rule outside the placeholders (`i` to `İ`, `ı` to `I`).

| Key | Natural case | Capitals |
|---|---|---|
| `widget.status.loading` | yükleniyor | YÜKLENİYOR |
| `widget.status.live` | canlı | CANLI |
| `widget.status.stale` | eski | ESKİ |
| `widget.status.offline` | çevrimdışı | ÇEVRİMDIŞI |
| `widget.status.rate_limited` | hız sınırı | HIZ SINIRI |
| `widget.status.no_login` | giriş yok | GİRİŞ YOK |
| `widget.status.paused` | askıda | ASKIDA |
| `widget.stale.expired` | giriş süresi doldu - {product} kullanın | GİRİŞ SÜRESİ DOLDU - {product} KULLANIN |
| `widget.stale.no_login` | giriş bulunamadı - panoyu açın | GİRİŞ BULUNAMADI - PANOYU AÇIN |
| `widget.stale.refused` | giriş reddedildi - {product}'da {command} komutunu çalıştırın | GİRİŞ REDDEDİLDİ - {product}'DA {command} KOMUTUNU ÇALIŞTIRIN |
| `widget.limit.session` | oturum | OTURUM |
| `widget.limit.weekly` | haftalık | HAFTALIK |
| `widget.limit.scoped` | {name} haftalık | {name} HAFTALIK |
| `widget.limit.scoped_unnamed` | ayrı haftalık | AYRI HAFTALIK |
| `widget.share` | {percent} pay | {percent} PAY |
| `widget.nostromo.state.normal` | normal | NORMAL |
| `widget.nostromo.state.warning` | dikkat | DİKKAT |
| `widget.nostromo.state.critical` | kritik | KRİTİK |
| `widget.nostromo.state.stale` | son bilinen | SON BİLİNEN |
| `widget.nostromo.state.offline` | sinyal yok | SİNYAL YOK |
| `widget.nostromo.state.paused` | askıda | ASKIDA |
| `widget.nostromo.state.loading` | alınıyor | ALINIYOR |
| `widget.nostromo.state.rate_limited` | kısıldı | KISILDI |
| `widget.nostromo.state.no_credentials` | giriş gerekli | GİRİŞ GEREKLİ |
| `widget.nostromo.guard.hold` | mola | MOLA |
| `widget.nostromo.guard.hold_for` | mola {countdown} | MOLA {countdown} |
| `widget.nostromo.guard.mark` | [bekçi] | [BEKÇİ] |
| `widget.nostromo.guard.mark_short` | [b] | [B] |
| `widget.nostromo.guard.armed` | bekçi devrede | BEKÇİ DEVREDE |
| `widget.nostromo.guard.armed_list` | bekçi devrede: | BEKÇİ DEVREDE: |
| `widget.nostromo.guard.holding` | bekçi bekletiyor | BEKÇİ BEKLETİYOR |
| `widget.nostromo.guard.holding_list` | bekçi bekletiyor: | BEKÇİ BEKLETİYOR: |
| `widget.nostromo.guard.cap` | (eşik {percent}) | (EŞİK {percent}) |
| `widget.nostromo.guard.resumes` | devam {clock} {time_left} | DEVAM {clock} {time_left} |
| `widget.nostromo.guard.time_left` | ({countdown} sonra) | ({countdown} SONRA) |
| `widget.nostromo.auth.expired.line1` | giriş geçersiz. | GİRİŞ GEÇERSİZ. |
| `widget.nostromo.auth.expired.line2` | girişi tazelemek için {product} kullanın. | GİRİŞİ TAZELEMEK İÇİN {product} KULLANIN. |
| `widget.nostromo.auth.refused.line1` | giriş reddedildi. | GİRİŞ REDDEDİLDİ. |
| `widget.nostromo.auth.refused.line2` | {product}'da {command} komutunu çalıştırın. | {product}'DA {command} KOMUTUNU ÇALIŞTIRIN. |
| `widget.nostromo.auth.no_login.line1` | giriş bulunamadı | GİRİŞ BULUNAMADI |
| `widget.nostromo.auth.no_login.line2` | panoyu açın | PANOYU AÇIN |
| `widget.nostromo.limit.session` | oturum | OTURUM |
| `widget.nostromo.limit.weekly` | haftalık | HAFTALIK |
| `widget.nostromo.limit.scoped` | {name} haftalık | {name} HAFTALIK |
| `widget.nostromo.limit.scoped_unnamed` | ayrı haftalık | AYRI HAFTALIK |
| `widget.nostromo.window.session` | 5s | 5S |
| `widget.nostromo.window.weekly` | 7g | 7G |
| `widget.nostromo.share.of` | pay {percent} | PAY {percent} |
| `widget.nostromo.cap.tag` | eşik {percent} | EŞİK {percent} |
| `widget.nostromo.resets.at` | sıfırlama {clock} | SIFIRLAMA {clock} |
| `widget.nostromo.resets.unknown` | sıfırlama -- | SIFIRLAMA -- |
| `widget.nostromo.pace.none` | tempo -- | TEMPO -- |
| `widget.nostromo.pace.on` | tempoda | TEMPODA |
| `widget.nostromo.pace.ahead` | önde {points} puan | ÖNDE {points} PUAN |
| `widget.nostromo.pace.behind` | geride {points} puan | GERİDE {points} PUAN |
| `widget.nostromo.pace.points` | {points} puan | {points} PUAN |
| `widget.night_city.state.live` | canlı | CANLI |
| `widget.night_city.state.stale` | eski | ESKİ |
| `widget.night_city.state.offline` | ağ yok | AĞ YOK |
| `widget.night_city.state.paused` | askıda | ASKIDA |
| `widget.night_city.state.loading` | okunuyor | OKUNUYOR |
| `widget.night_city.state.rate_limited` | hız sınırı | HIZ SINIRI |
| `widget.night_city.state.no_credentials` | giriş yok | GİRİŞ YOK |
| `widget.night_city.state.warning` | dikkat | DİKKAT |
| `widget.night_city.state.critical` | kritik | KRİTİK |
| `widget.night_city.band.offline` | sinyal yok // ağ yok | SİNYAL YOK // AĞ YOK |
| `widget.night_city.band.expired` | {product} kullanın | {product} KULLANIN |
| `widget.night_city.band.refused` | {command} çalıştırın | {command} ÇALIŞTIRIN |
| `widget.night_city.band.no_login` | giriş yok // panoyu açın | GİRİŞ YOK // PANOYU AÇIN |
| `widget.night_city.guard.hold` | mola | MOLA |
| `widget.night_city.guard.hold_for` | mola {countdown} | MOLA {countdown} |
| `widget.night_city.guard.mark` | bekçi | BEKÇİ |
| `widget.night_city.guard.armed` | bekçi // devrede | BEKÇİ // DEVREDE |
| `widget.night_city.guard.armed_list` | bekçi // devrede: | BEKÇİ // DEVREDE: |
| `widget.night_city.guard.holding` | bekçi // bekletiyor | BEKÇİ // BEKLETİYOR |
| `widget.night_city.guard.holding_list` | bekçi // bekletiyor: | BEKÇİ // BEKLETİYOR: |
| `widget.night_city.guard.cap` | (eşik {percent}) | (EŞİK {percent}) |
| `widget.night_city.guard.resumes` | devam {clock} {time_left} | DEVAM {clock} {time_left} |
| `widget.night_city.guard.time_left` | ({countdown} sonra) | ({countdown} SONRA) |
| `widget.night_city.limit.session` | oturum | OTURUM |
| `widget.night_city.limit.weekly` | haftalık | HAFTALIK |
| `widget.night_city.limit.scoped` | {name} haftalık | {name} HAFTALIK |
| `widget.night_city.limit.scoped_unnamed` | ayrı haftalık | AYRI HAFTALIK |
| `widget.night_city.window.session` | 5s | 5S |
| `widget.night_city.window.weekly` | 7g | 7G |
| `widget.night_city.share.of` | {percent} pay | {percent} PAY |
| `widget.night_city.cap.tag` | eşik {number} | EŞİK {number} |
| `widget.night_city.resets.at` | bitiş {clock} | BİTİŞ {clock} |
| `widget.night_city.pace.none` | tempo -- | TEMPO -- |
| `widget.night_city.pace.on` | tempoda | TEMPODA |
| `widget.night_city.pace.ahead` | önde {points} | ÖNDE {points} |
| `widget.night_city.pace.behind` | geride {points} | GERİDE {points} |
| `widget.night_city.age.old` | {age} önce | {age} ÖNCE |
| `widget.gates.window.session` | 5s | 5S |
| `widget.gates.window.weekly` | 7g | 7G |
| `widget.starbase.title.full` | kullanım | KULLANIM |
| `widget.starbase.title.short` | kullanım | KULLANIM |
| `widget.starbase.federation.status.live` | çevrimiçi | ÇEVRİMİÇİ |
| `widget.starbase.empire.status.live` | izleniyor | İZLENİYOR |
| `widget.starbase.republic.status.live` | bağlı | BAĞLI |
| `widget.starbase.dominion.status.live` | etkin | ETKİN |
| `widget.starbase.status.stale` | eski | ESKİ |
| `widget.starbase.status.offline` | ağ yok | AĞ YOK |
| `widget.starbase.federation.status.offline` | bağlantı yok | BAĞLANTI YOK |
| `widget.starbase.status.paused` | askıda | ASKIDA |
| `widget.starbase.republic.status.paused` | askıya alındı | ASKIYA ALINDI |
| `widget.starbase.status.rate_limited` | hız sınırı | HIZ SINIRI |
| `widget.starbase.federation.status.rate_limited` | yeniden deneniyor | YENİDEN DENENİYOR |
| `widget.starbase.republic.status.rate_limited` | hız sınırı | HIZ SINIRI |
| `widget.starbase.federation.status.no_credentials` | giriş yok | GİRİŞ YOK |
| `widget.starbase.empire.status.no_credentials` | erişim yok | ERİŞİM YOK |
| `widget.starbase.republic.status.no_credentials` | kimlik yok | KİMLİK YOK |
| `widget.starbase.dominion.status.no_credentials` | giriş yok | GİRİŞ YOK |
| `widget.starbase.status.loading` | okunuyor | OKUNUYOR |
| `widget.starbase.republic.status.loading` | bekleniyor | BEKLENİYOR |
| `widget.starbase.dominion.status.loading` | yükleniyor | YÜKLENİYOR |
| `widget.starbase.federation.message.expired` | giriş süresi doldu · {product} kullanın | GİRİŞ SÜRESİ DOLDU · {product} KULLANIN |
| `widget.starbase.empire.message.expired` | giriş geçersiz · {product} kullanın | GİRİŞ GEÇERSİZ · {product} KULLANIN |
| `widget.starbase.republic.message.expired` | kimlik süresi doldu · {product} kullanın | KİMLİK SÜRESİ DOLDU · {product} KULLANIN |
| `widget.starbase.dominion.message.expired` | giriş süresi doldu. {product} kullanın. | GİRİŞ SÜRESİ DOLDU. {product} KULLANIN. |
| `widget.starbase.message.refused` | giriş reddedildi · {product}'da {command} çalıştırın | GİRİŞ REDDEDİLDİ · {product}'DA {command} ÇALIŞTIRIN |
| `widget.starbase.republic.message.refused` | reddedildi · {product}'da {command} çalıştırın | REDDEDİLDİ · {product}'DA {command} ÇALIŞTIRIN |
| `widget.starbase.dominion.message.refused` | reddedildi. {product}'da {command} çalıştırın. | REDDEDİLDİ. {product}'DA {command} ÇALIŞTIRIN. |
| `widget.starbase.federation.message.no_login` | giriş gerekli · panoyu açın | GİRİŞ GEREKLİ · PANOYU AÇIN |
| `widget.starbase.empire.message.no_login` | erişim verilmedi · panoyu açın | ERİŞİM VERİLMEDİ · PANOYU AÇIN |
| `widget.starbase.republic.message.no_login` | kimlik ayarlanmadı · panoyu açın | KİMLİK AYARLANMADI · PANOYU AÇIN |
| `widget.starbase.dominion.message.no_login` | giriş bulunamadı. panoyu açın. | GİRİŞ BULUNAMADI. PANOYU AÇIN. |
| `widget.starbase.federation.message.offline` | bağlantı yok · yeniden deneniyor | BAĞLANTI YOK · YENİDEN DENENİYOR |
| `widget.starbase.empire.message.offline` | ağ yok. son okuma gösteriliyor. | AĞ YOK. SON OKUMA GÖSTERİLİYOR. |
| `widget.starbase.republic.message.offline` | hizmete ulaşılamıyor | HİZMETE ULAŞILAMIYOR |
| `widget.starbase.dominion.message.offline` | ağ yok. yeniden deneniyor. | AĞ YOK. YENİDEN DENENİYOR. |
| `widget.starbase.federation.severity.warning` | dikkat | DİKKAT |
| `widget.starbase.empire.severity.warning` | yükseliyor | YÜKSELİYOR |
| `widget.starbase.republic.severity.warning` | yüksek | YÜKSEK |
| `widget.starbase.dominion.severity.warning` | dikkat | DİKKAT |
| `widget.starbase.severity.critical` | kritik | KRİTİK |
| `widget.starbase.federation.severity.critical` | alarm | ALARM |
| `widget.starbase.empire.severity.critical` | tehlike | TEHLİKE |
| `widget.starbase.limit.session` | oturum | OTURUM |
| `widget.starbase.limit.weekly` | haftalık | HAFTALIK |
| `widget.starbase.limit.scoped` | {name} haftalık | {name} HAFTALIK |
| `widget.starbase.limit.scoped_short` | {name} 7g | {name} 7G |
| `widget.starbase.limit.scoped_unnamed` | ayrı haftalık | AYRI HAFTALIK |
| `widget.starbase.limit.scoped_unnamed_short` | ayrı 7g | AYRI 7G |
| `widget.starbase.window.session` | 5s | 5S |
| `widget.starbase.window.weekly` | 7g | 7G |
| `widget.starbase.share.of` | {percent} pay | {percent} PAY |
| `widget.starbase.resets.at` | bitiş {clock} | BİTİŞ {clock} |
| `widget.starbase.resets.none` | bitiş -- | BİTİŞ -- |
| `widget.starbase.cap.tag` | eşik {percent} | EŞİK {percent} |
| `widget.starbase.guard.mark` | bekçi | BEKÇİ |
| `widget.starbase.guard.hold` | mola | MOLA |
| `widget.starbase.guard.hold_for` | mola {countdown} | MOLA {countdown} |
| `widget.starbase.republic.guard.hold_for` | mola · {countdown} | MOLA · {countdown} |
| `widget.starbase.guard.armed` | bekçi devrede | BEKÇİ DEVREDE |
| `widget.starbase.guard.holding` | bekçi bekletiyor | BEKÇİ BEKLETİYOR |
| `widget.starbase.guard.cap` | (eşik {percent}) | (EŞİK {percent}) |
| `widget.starbase.guard.resumes` | devam {clock} | DEVAM {clock} |
| `widget.starbase.guard.resumes_in` | devam {clock} ({countdown} sonra) | DEVAM {clock} ({countdown} SONRA) |
| `widget.starbase.pace.ahead` | {points} puan, tempodan önde | {points} PUAN, TEMPODAN ÖNDE |
| `widget.starbase.pace.on` | {points} puan, tempoda | {points} PUAN, TEMPODA |
| `widget.starbase.pace.behind` | {points} puan, tempodan geride | {points} PUAN, TEMPODAN GERİDE |
| `widget.starbase.pace.ahead_short` | {points} puan, önde | {points} PUAN, ÖNDE |
| `widget.starbase.pace.behind_short` | {points} puan, geride | {points} PUAN, GERİDE |
| `widget.starbase.pace.points` | {points} puan | {points} PUAN |
| `widget.starbase.pace.none` | tempo -- | TEMPO -- |
| `widget.overseer.title.full` | [kullanım] | [KULLANIM] |
| `widget.overseer.title.short` | [kullanım] | [KULLANIM] |
| `widget.overseer.peak.reading` | zirve {percent} | ZİRVE {percent} |
| `widget.overseer.peak.none` | zirve -- | ZİRVE -- |
| `widget.overseer.status.live` | canlı | CANLI |
| `widget.overseer.status.paused` | askıda | ASKIDA |
| `widget.overseer.status.stale` | eski | ESKİ |
| `widget.overseer.status.offline` | ağ yok | AĞ YOK |
| `widget.overseer.status.rate_limited` | hız sınırı | HIZ SINIRI |
| `widget.overseer.status.no_credentials` | giriş yok | GİRİŞ YOK |
| `widget.overseer.status.loading` | okunuyor | OKUNUYOR |
| `widget.overseer.message.expired` | giriş süresi doldu · {product} kullanın | GİRİŞ SÜRESİ DOLDU · {product} KULLANIN |
| `widget.overseer.message.refused` | giriş reddedildi · {product}'da {command} çalıştırın | GİRİŞ REDDEDİLDİ · {product}'DA {command} ÇALIŞTIRIN |
| `widget.overseer.message.no_login` | giriş bulunamadı · panoyu açın | GİRİŞ BULUNAMADI · PANOYU AÇIN |
| `widget.overseer.message.offline` | ağ yok · yeniden deneniyor | AĞ YOK · YENİDEN DENENİYOR |
| `widget.overseer.severity.warning` | dikkat | DİKKAT |
| `widget.overseer.severity.critical` | kritik | KRİTİK |
| `widget.overseer.severity.warning_short` | dikkat | DİKKAT |
| `widget.overseer.severity.critical_short` | kritik | KRİTİK |
| `widget.overseer.cap.tag` | eşik {percent} | EŞİK {percent} |
| `widget.overseer.limit.session` | oturum | OTURUM |
| `widget.overseer.limit.weekly` | haftalık | HAFTALIK |
| `widget.overseer.limit.scoped` | {name} haftalık | {name} HAFTALIK |
| `widget.overseer.limit.scoped_short` | {name} 7g | {name} 7G |
| `widget.overseer.limit.scoped_unnamed` | ayrı haftalık | AYRI HAFTALIK |
| `widget.overseer.limit.scoped_unnamed_short` | ayrı 7g | AYRI 7G |
| `widget.overseer.window.session` | 5s | 5S |
| `widget.overseer.window.weekly` | 7g | 7G |
| `widget.overseer.share.of` | {percent} pay | {percent} PAY |
| `widget.overseer.resets.at` | bitiş {clock} | BİTİŞ {clock} |
| `widget.overseer.resets.none` | bitiş -- | BİTİŞ -- |
| `widget.overseer.band.link` | bağlantı | BAĞLANTI |
| `widget.overseer.band.updated` | güncellendi | GÜNCELLENDİ |
| `widget.overseer.band.plan` | plan | PLAN |
| `widget.overseer.band.armed` | devrede | DEVREDE |
| `widget.overseer.guard.mark` | bekçi | BEKÇİ |
| `widget.overseer.guard.hold` | mola | MOLA |
| `widget.overseer.guard.hold_for` | mola {countdown} | MOLA {countdown} |
| `widget.overseer.guard.armed` | bekçi devrede | BEKÇİ DEVREDE |
| `widget.overseer.guard.holding` | bekçi bekletiyor | BEKÇİ BEKLETİYOR |
| `widget.overseer.guard.limit` | {name} {percent} | {name} {percent} |
| `widget.overseer.guard.cap` | (eşik {percent}) | (EŞİK {percent}) |
| `widget.overseer.guard.resumes` | devam {clock} | DEVAM {clock} |
| `widget.overseer.guard.resumes_in` | devam {clock} ({countdown} sonra) | DEVAM {clock} ({countdown} SONRA) |
| `widget.overseer.pace.ahead` | {points} puan, tempodan önde | {points} PUAN, TEMPODAN ÖNDE |
| `widget.overseer.pace.on` | {points} puan, tempoda | {points} PUAN, TEMPODA |
| `widget.overseer.pace.behind` | {points} puan, tempodan geride | {points} PUAN, TEMPODAN GERİDE |
| `widget.overseer.pace.ahead_short` | {points} puan, önde | {points} PUAN, ÖNDE |
| `widget.overseer.pace.behind_short` | {points} puan, geride | {points} PUAN, GERİDE |
| `widget.overseer.pace.points` | {points} puan | {points} PUAN |
| `widget.overseer.pace.none` | tempo -- | TEMPO -- |
| `widget.overseer.legend` | çizgi: geçen süre | ÇİZGİ: GEÇEN SÜRE |
