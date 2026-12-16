# 🤝 Contributing to Claude Usage Monitor

Thanks for helping improve `claude-usage-monitor`.

---

## 🐞 Bugs and feature requests

Please open a GitHub issue for:

- bugs or regressions
- UI problems or Windows-specific quirks
- feature ideas or polish requests
- documentation fixes
- a text that reads wrong in French, Spanish or Turkish: say which language, what it says and what it should say

Include screenshots, Windows version, the app's language and reproduction steps when possible.

---

## 🔀 Pull requests

PRs are welcome.

Please:

1. open an issue first for larger changes
2. keep PRs focused and easy to review
3. update docs when behavior changes
4. avoid committing local-only files such as `CLAUDE.md`, `NOTES.md`, build outputs, or personal config

---

## 🌍 Text and languages

Everything the app shows a person comes from a catalog, `usage_monitor/webui/i18n/<lang>.json`, shared by the widgets, the tray and the dashboard. `en.json` is the source of truth. Setup's and the uninstaller's own texts are in `installer-messages/<lang>.isl`. How it all works is in [`docs/UI_ARCHITECTURE.md`](docs/UI_ARCHITECTURE.md), "Languages"; each language's glossary, tone and open questions are in `docs/l10n/<lang>.md`.

### Fix a translation

Change the text in `<lang>.json` (or `<lang>.isl`) and keep its placeholders (`{count}`, `{plan}`). Read the key's `_note` in `en.json` first: it says where the text shows and how much room it has. If the change settles a question in `docs/l10n/<lang>.md`, say so there. Then run the tests. A widget text also changes that language's golden frames: look at the new frames, then record them again (`tests/frame_digests.py` says how).

### Add a string

1. Add the key to `en.json`, with a `_note` for the translator. Write a whole sentence, never pieces joined in code. Put values in as placeholders, and use plural forms for a count.
2. Read it with the catalog's helpers: `catalog.text(...)` in Python, `t(...)`, `tLine(...)` or `tPlural(...)` in `app.js`. Numbers, dates, money and capitals go through the locale's helpers (`formats.py`, `casing.py`, `webui/formats.js`).
3. Add the text to `fr.json`, `es.json` and `tr.json`. A language the app offers may not lack one.
4. Run `python -m pytest`, and once more with `USAGE_MONITOR_UI_TESTS=1` for `tests/test_webui.py` and `tests/test_english_left.py` (they need node). They fail on English outside the catalog, a missing key or placeholder, and a text that does not fit its widget. For a dashboard text, run `node tests/browser/page_probe.js` too.

### Add a language

1. Its id and name: `LANGUAGES`, `PLURAL_CATEGORIES`, `NAMES` and `BASE_FORMATS` in `usage_monitor/i18n.py`, `LANGUAGE_NAMES` in `webui/app.js`, `BASES` in `webui/formats.js`, and `SETUP_LANGUAGES` in `update_check.py`.
2. Its catalog, `webui/i18n/<lang>.json`, with every key of `en.json`, and `docs/l10n/<lang>.md` for its glossary and questions.
3. Its formats: the language in `tests/cldr_gen.py`, then run that script to write `usage_monitor/cldr.py`. Its rules for capitals in `casing.py`, if they are its own.
4. Its letters in every font the themes use (`tests/test_font_coverage.py`).
5. Its installer texts, `installer-messages/<lang>.isl`, and its line in `[Languages]` of `installer.iss`, under `#ifdef AllLanguages`.
6. Its checks: the width budgets (`python tests/budgets.py --lang <lang>`), the dashboard in every theme (`node tests/browser/page_probe.js --langs <lang>`), the window tests, and its golden frames (`tests/frame_digests.py`). Try it yourself in a dev instance with `USAGE_MONITOR_LANG=<lang>`.
7. Offer it, in one change: its id in `OFFERED` (`i18n.py`), its `[Languages]` line moved above the `#ifdef`, and the README and the changelog. A language ships as a draft once it is whole and its checks pass, and is fixed from feedback. A read by someone who speaks it is welcome at any time.

---

## 👀 Review flow

This repo uses code ownership so **`@Godimas101`** is automatically requested for review on pull requests.

---

*Small fixes, clean diffs, happy maintainer.*
