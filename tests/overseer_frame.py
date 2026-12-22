"""Overseer's dashboard case in the app (#80): what the app's sheet changes in the approved frame.

usage_monitor/webui/themes/overseer.css holds design/mockups/overseer/frame/dashboard/frame.css as Chris approved it, with its
parts served from the webui. The one change is the keys' press: in the frame a press moves the key's word down 2 px, and a
pointer on the chosen key restates its inset. The app's reduced motion (#120) lets nothing under the pointer move unless both
guards hold, so those rules stand here behind them; the chosen key stays pushed in, and a press still shows the pressed face,
in every mode. test_webui.py holds the sheet to the frame with these replacements and no other.
"""
from __future__ import annotations

PRESSES = [
    (":is(.os-refresh, .nm-refresh, :where(.os-keys, .nm-sw) button):active:not(:disabled) { padding-top: 2px; }\n",
     ""),
    (":is(.os-keys, .nm-sw) button.on, :is(.os-keys, .nm-sw) button.on:active:not(:disabled) { padding-top: 3px; }\n",
     ":is(.os-keys, .nm-sw) button.on { padding-top: 3px; }\n"),
    (":is(.os-keys, .nm-sw) button.on::after, :is(.os-keys, .nm-sw) button.on:is(:hover, :active):not(:disabled)::after {\n"
     "  inset: 2px 1.5px 0; filter: brightness(.86); background-image: var(--down), none; background-size: 100% 100%, 0 0;\n"
     "  box-shadow: 0 -2px 0 1px #060605, inset 0 5px 5px -2px rgb(0 0 0 / .85), inset 4px 0 4px -2px rgb(0 0 0 / .6), inset 0 -1px 0 rgb(255 255 255 / .1); }\n",
     ":is(.os-keys, .nm-sw) button.on::after {\n"
     "  inset: 2px 1.5px 0; filter: brightness(.86); background-image: var(--down), none; background-size: 100% 100%, 0 0;\n"
     "  box-shadow: 0 -2px 0 1px #060605, inset 0 5px 5px -2px rgb(0 0 0 / .85), inset 4px 0 4px -2px rgb(0 0 0 / .6), inset 0 -1px 0 rgb(255 255 255 / .1); }\n"
     ":is(.os-keys, .nm-sw) button.on:is(:hover, :active):not(:disabled)::after { filter: brightness(.86); background-image: var(--down), none; }\n"
     "/* (the app) a press moves the word down, the chosen key's 3 px kept: only with motion, behind both guards (#120) */\n"
     "@media (prefers-reduced-motion: no-preference) {\n"
     "  html:not([data-reduce-motion=\"1\"]) :is(.os-refresh, .nm-refresh, :where(.os-keys, .nm-sw) button):active:not(:disabled) { padding-top: 2px; }\n"
     "  html:not([data-reduce-motion=\"1\"]) :is(.os-keys, .nm-sw) button.on:active:not(:disabled) { padding-top: 3px; }\n"
     "}\n"),
]
