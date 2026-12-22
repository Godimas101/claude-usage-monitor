"""Overseer skin: one look in five colours, a weathered grey instrument case with screens set into it (#77, #78).

The recipe is design/mockups/overseer/DESIGN_NOTES.md, which Chris approved on 2026-12-18, and the case is the approved frame
(case.py, ported from design/mockups/overseer/frame/desktop/frame.py). The package:

    case.py     the metal of every desktop surface, from the frame's parts (parts/, with their licence and sources)
    screen.py   the screens' seeded texture, drawn once per size, scale and colour, then cached
    words.py    what a frame says, in the widget's language: Starbase's View in Overseer's catalog keys, and the rest
    look.py     the floating widget and the hover card
    strip.py    the taskbar strip: the case's strip plate, one readout screen and the lamp (#78)
    tray.py     the tray icon: the bolt that fills with the session percent, drawn by hand per size (#78)

The variants differ in colour alone, so the five share one look and one size.

A frame carries what it was drawn from in ``Image.info`` (ASKED): the hover frames are the same drawing asked for again with
brighter screens, so they cover what it covered. The alive mark, the lamp, is steady: the style guide's "No blink or pulse
anywhere, including critical", so nothing here reads the model's blink_on, and the theme names no blink (app.blink_cycle).
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import replace
from typing import Any, NamedTuple

from PIL import Image

from usage_monitor.render.model import NO_INSETS, SURFACE_FLOATING, SURFACE_TASKBAR, HoverPlay, Insets, WidgetModel
from usage_monitor.render.skins import RenderOptions, coerce_options
from usage_monitor.render.skins.overseer import look, strip, tray
from usage_monitor.render.skins.overseer.look import Ask, faces_of, palette_of
from usage_monitor.render.skins.overseer.words import read
from usage_monitor.render.skins.starbase.common import Board

ASKED = "overseer"                      # the key in Image.info


class Asked(NamedTuple):
    """How a frame was drawn, to draw it again with brighter screens."""
    ask: Ask
    height_px: int | None               # the strip's taskbar, None for the widget


class OverseerSkin:
    """The Overseer renderer: the floating widget, the hover card and the strip in the weathered case, and the tray's bolt."""

    theme_id = "overseer"

    def floating_size(self, theme: Any, model: WidgetModel, scale: float, variant: Any = None) -> tuple[int, int]:
        """The widget's size: the same in every variant, so ``variant`` only picks the words' letters."""
        variant = theme.default_variant if variant is None else variant
        ask = _ask(model, theme, variant, scale, None)
        width, height = look.widget_size(ask.says)
        ruler = Board(1, 1, scale, ask.faces)
        return ruler.edge(width), ruler.edge(height)

    def render_floating(self, model: WidgetModel, theme: Any, variant: Any, scale: float = 1.0,
                        opts: RenderOptions | Mapping[str, Any] | None = None) -> Image.Image:
        return _drawn(Asked(_ask(model, theme, variant, scale, opts), None))

    def render_taskbar(self, model: WidgetModel, theme: Any, variant: Any, height_px: int, scale: float = 1.0,
                       opts: RenderOptions | Mapping[str, Any] | None = None) -> Image.Image:
        """The strip as tall as the taskbar, its plate in the middle: one width per taskbar height and language (strip.py)."""
        return _drawn(Asked(_ask(model, theme, variant, scale, opts), max(1, int(height_px))))

    def render_tooltip(self, model: WidgetModel, theme: Any, variant: Any, scale: float = 1.0) -> Image.Image:
        return look.card(_ask(model, theme, variant, scale, None))

    def render_tray_icon(self, model: WidgetModel, theme: Any, variant: Any, size_px: int) -> Image.Image:
        """The bolt for the session's reading, on its plate (tray.py). The link is the status's; the severity is the model's
        own for the session (a limit the guard holds on keeps its own: the tray marks no hold). A number that is not finite is
        no reading, as on the strip and the widget (common.read)."""
        size = int(size_px)
        if size < tray.TRAY_MIN:
            raise ValueError(f"tray icon size must be at least {tray.TRAY_MIN} px, not {size}")
        session = model.rows[0] if model.rows else None
        reading = session.percent if session is not None else None
        percent = reading if reading is not None and math.isfinite(reading) else 0.0
        severity = session.severity if session is not None else "normal"
        return tray.icon(palette_of(theme, variant), tray.link_of(model.status.name.lower()), size, percent, severity)

    def content_insets(self, surface: str, theme: Any, model: WidgetModel, scale: float) -> Insets:
        """No clear margin: the case is the widget's, the hover card's and the strip's outline, edge to edge (its corners are
        rounded, not inset), and the strip is as tall as the taskbar, the band the widgets place."""
        return NO_INSETS

    def hover_frames(self, frame: Image.Image, surface: str, scale: float,
                     opts: RenderOptions | Mapping[str, Any] | None = None) -> HoverPlay | None:
        """The screens brighten in two steps while the pointer is on the widget or the strip (look.HOVER_RISE: each plateau 10 %
        up, its words one step), stay so, and go back by the first step; the metal, the lamp and the label do not change, and
        nothing moves. With the metal gone (transparent_bg) the screens still brighten. Never under reduce_motion. The hover
        card has no response."""
        if surface not in (SURFACE_FLOATING, SURFACE_TASKBAR):
            return None
        asked = frame.info.get(ASKED)
        if not isinstance(asked, Asked):
            return None
        if coerce_options(opts).reduce_motion or asked.ask.opts.reduce_motion:
            return None
        steps = tuple(_drawn(asked._replace(ask=replace(asked.ask, hover=hover))) for hover in look.HOVER_STEPS)
        delays = (look.HOVER_STEP_MS,) * (len(steps) - 1) + (0,)
        return HoverPlay(frames=steps, delays_ms=delays, hold=True, leave=steps[:1], leave_ms=look.HOVER_STEP_MS)


def _ask(model: WidgetModel, theme: Any, variant: Any, scale: float, opts: RenderOptions | Mapping[str, Any] | None) -> Ask:
    faces = faces_of(theme, variant)
    says = read(model, variant.id, Board(1, 1, 1.0, faces))
    return Ask(says, palette_of(theme, variant), faces, float(scale), coerce_options(opts))


def _drawn(asked: Asked) -> Image.Image:
    image = look.floating(asked.ask) if asked.height_px is None else strip.render(asked.ask, asked.height_px)
    image.info[ASKED] = asked
    return image


__all__ = ["ASKED", "Asked", "OverseerSkin"]
