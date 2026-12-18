"""Check the draft palette (overseer.json) with the app's own colour maths (usage_monitor/themes/colour.py).

    python design/mockups/overseer/check_palette.py            the rules that fail, and a count
    python design/mockups/overseer/check_palette.py --all      every rule with its number

The rules are the style guide's palette check (round 3): 14 for the shared grey case and 43 for each variant, and two that the
mockups added for each variant (alert as words, the knob's lit tick), 239 in all. The case's greys are the darker ones Chris chose
on 2026-12-17. A rule a variant lists in extras.accepted prints ACCEPTED, not FAIL.
Exit code 1 when a rule fails.
"""
from __future__ import annotations

import json
import sys

sys.dont_write_bytecode = True

import palette  # noqa: E402
from usage_monitor.themes.colour import contrast_ratio, delta_e76, relative_luminance  # noqa: E402

TEXT, GRAPHIC, APART, DECORATION, NOSTROMO_FLOOR = 4.5, 3.0, 25.0, 20.0, 12.0
SURFACES = ("bg", "surface", "surface_alt")
SCREEN_WORDS = ("text", "text_bright", "text_dim", "ok", "stale")      # words on a screen: 4.5 on its brightest point (ok carries LIVE)
NEUTRAL = ("frame", "frame_hi", "frame_lo", "seam", "bezel", "led_off", "key")
PRINT = ("print", "print_dim")
NOSTROMO = json.loads((palette.REPO / "usage_monitor" / "themes" / "nostromo.json").read_text(encoding="utf-8"))


def spread(value: str) -> int:
    channels = bytes.fromhex(value[1:7])
    return max(channels) - min(channels)


def chrome_rules() -> list[tuple[str, float, float, str]]:
    c, dark, light = palette.CHROME, palette.TASKBARS["dark"], palette.TASKBARS["light"]
    rows = [("print on frame", contrast_ratio(c["print"], c["frame"]), TEXT),
            ("print_dim on frame (it may carry words)", contrast_ratio(c["print_dim"], c["frame"]), TEXT),
            (f"frame_hi on the dark taskbar {dark} (graphic)", contrast_ratio(c["frame_hi"], dark), GRAPHIC),
            (f"frame on the light taskbar {light} (graphic)", contrast_ratio(c["frame"], light), GRAPHIC),
            (f"frame_lo on the light taskbar {light} (graphic)", contrast_ratio(c["frame_lo"], light), GRAPHIC)]
    out = [(name, value, floor, "ok" if value >= floor else "FAIL") for name, value, floor in rows]
    out += [(f"{key} is a neutral grey (channel spread)", -spread(c[key]), 0, "ok" if spread(c[key]) == 0 else "FAIL") for key in NEUTRAL]
    out += [(f"{key} is neutral or off-white (channel spread, at most 8)", -spread(c[key]), -8, "ok" if spread(c[key]) <= 8 else "FAIL") for key in PRINT]
    return out


def variant_rules(variant_id: str) -> list[tuple[str, float, float, str]]:
    p, out = palette.colours(variant_id), []
    accepted = palette.THEME.extras.get("accepted", {}).get(variant_id, {})
    hi, plateau, edge, bezel = p["screen_hi"], p["screen_plateau"], p["screen_edge"], palette.CHROME["bezel"]

    def rule(name: str, value: float, floor: float, exception: str | None = None) -> None:
        out.append((name, value, floor, "ok" if value >= floor else "ACCEPTED" if exception else "FAIL"))

    rule("screen_hi over the plateau (ratio)", contrast_ratio(hi, plateau), 1.05)
    rule("plateau over edge (luminance ratio)", relative_luminance(plateau) / max(relative_luminance(edge), 1e-6), 3.0)
    for role in SCREEN_WORDS:
        rule(f"{role} on screen_hi (words)", contrast_ratio(p[role], hi), TEXT)
    for role in ("text", "text_bright", "text_dim", "stale"):
        rule(f"{role} on its worst surface", min(contrast_ratio(p[role], p[s]) for s in SURFACES), TEXT)
    for role in ("warn", "alert"):
        rule(f"{role} on screen_hi (plate, graphic, large number)", contrast_ratio(p[role], hi), GRAPHIC)
    # the mockups set small words in alert (the hover card's GUARD HOLDING), so it is held to the words' floor too
    rule("alert on screen_hi (words)", contrast_ratio(p["alert"], hi), TEXT)
    rule("accent on screen_hi (fill, graphic)", contrast_ratio(p["accent"], hi), GRAPHIC)
    rule("border on screen_hi (outline, graphic)", contrast_ratio(p["border"], hi), GRAPHIC)
    rule("border on bg (graphic)", contrast_ratio(p["border"], p["bg"]), GRAPHIC)
    for a, b in (("ok", "warn"), ("ok", "alert"), ("warn", "alert")):
        rule(f"dE {a} / {b}", delta_e76(p[a], p[b]), APART)
    for severity in ("ok", "warn", "alert"):
        rule(f"{severity} on surface (graphic)", contrast_ratio(p[severity], p["surface"]), GRAPHIC)
        rule(f"{severity} on track", contrast_ratio(p[severity], p["track"]), GRAPHIC)
    for severity in ("warn", "alert"):
        rule(f"dE accent_alt / {severity} (decoration is not a warning)", delta_e76(p["accent_alt"], p[severity]), DECORATION)
    for live in ("ok", "warn", "alert", "accent", "text", "text_bright", "text_dim"):
        rule(f"dE stale / {live}", delta_e76(p["stale"], p[live]), APART)
    for plate in palette.THEME.extras["plates"]:
        rule(f"plate_ink on the {plate} plate {p[plate]}", contrast_ratio(p["plate_ink"], p[plate]), TEXT)
    for lamp in ("ok", "warn", "alert", "stale"):
        rule(f"lamp {lamp} on the bezel (graphic)", contrast_ratio(p[lamp], bezel), GRAPHIC)
    # the knob's chosen tick is drawn in ok on the metal (overseer.css .d-on)
    rule("ok on frame (the knob's lit tick, graphic)", contrast_ratio(p["ok"], palette.CHROME["frame"]), GRAPHIC)
    near, name = min((delta_e76(p["text"], v["colors"]["text"]), v["id"]) for v in NOSTROMO["variants"])
    rule(f"text dE to the nearest Nostromo text ({name})", near, NOSTROMO_FLOOR, accepted.get("nostromo") if near < NOSTROMO_FLOOR else None)
    return out


def results() -> dict[str, list[tuple[str, float, float, str]]]:
    return {"case": chrome_rules(), **{vid: variant_rules(vid) for vid in palette.VARIANTS}}


def failures() -> list[str]:
    """Every rule that fails, as one line each (check.py uses this)."""
    return [f"{group}: {name}: {abs(value):.2f}, under {abs(floor)}" for group, rows in results().items()
            for name, value, floor, verdict in rows if verdict == "FAIL"]


def main() -> int:
    every = "--all" in sys.argv
    found = results()
    total = sum(len(rows) for rows in found.values())
    fails = accepted = 0
    for group, rows in found.items():
        title = "the case (one set for all five)" if group == "case" else f"{group} ({palette.variant(group).name})"
        print(f"== {title}: {sum(v != 'FAIL' for *_, v in rows)}/{len(rows)} hold")
        for name, value, floor, verdict in rows:
            fails += verdict == "FAIL"
            accepted += verdict == "ACCEPTED"
            if every or verdict != "ok":
                print(f"   {verdict:8} {name}: {abs(value):.2f} (floor {abs(floor):g})")
    print(f"{total} rules: {total - fails - accepted} hold, {accepted} accepted, {fails} fail")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
