"""Overseer skin: one look in five colours, a weathered grey instrument case with screens set into it (#77).

The recipe is design/mockups/overseer/DESIGN_NOTES.md, which Chris approved on 2026-12-18, and the case is the approved frame
(case.py, ported from design/mockups/overseer/frame/desktop/frame.py). The package:

    case.py     the metal of every desktop surface, from the frame's parts (parts/, with their licence and sources)
    screen.py   the screens' seeded texture, drawn once per size, scale and colour, then cached
    words.py    what a frame says, in the widget's language: Starbase's View in Overseer's catalog keys, and the rest
    look.py     the floating widget and the hover card

The variants differ in colour alone, so the five share one look and one size. The taskbar strip and the tray icon are not drawn
here yet (#78): they are Nostromo's, in Overseer's colours, as a theme without a skin of its own is drawn.

A frame carries what it was drawn from in ``Image.info`` (ASKED): the hover frames are the same drawing asked for again with
brighter screens, so they cover what it covered. A picture that does not carry it was drawn by Nostromo's skin (the strip), so it
gets Nostromo's response.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from PIL import Image

from usage_monitor.render.model import NO_INSETS, SURFACE_FLOATING, SURFACE_TASKBAR, HoverPlay, Insets, WidgetModel
from usage_monitor.render.skins import RenderOptions, coerce_options, get_skin
from usage_monitor.render.skins.overseer import look
from usage_monitor.render.skins.overseer.look import Ask, faces_of, palette_of
from usage_monitor.render.skins.overseer.words import read
from usage_monitor.render.skins.starbase.common import Board

ASKED = "overseer"                      # the key in Image.info


class OverseerSkin:
    """The Overseer renderer: the floating widget and the hover card in the weathered case."""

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
        return _drawn(_ask(model, theme, variant, scale, opts))

    def render_taskbar(self, model: WidgetModel, theme: Any, variant: Any, height_px: int, scale: float = 1.0,
                       opts: RenderOptions | Mapping[str, Any] | None = None) -> Image.Image:
        """Nostromo's strip in Overseer's colours, until the strip is drawn in the case (#78)."""
        return get_skin(None).render_taskbar(model, theme, variant, height_px, scale, opts)

    def render_tooltip(self, model: WidgetModel, theme: Any, variant: Any, scale: float = 1.0) -> Image.Image:
        return look.card(_ask(model, theme, variant, scale, None))

    def render_tray_icon(self, model: WidgetModel, theme: Any, variant: Any, size_px: int) -> Image.Image:
        """Nostromo's tray icon in Overseer's colours, until the bolt is drawn (#78)."""
        return get_skin(None).render_tray_icon(model, theme, variant, size_px)

    def content_insets(self, surface: str, theme: Any, model: WidgetModel, scale: float) -> Insets:
        """No clear margin: the case is the widget's and the hover card's outline, edge to edge (its corners are rounded, not
        inset), and the strip is Nostromo's, which has none."""
        return NO_INSETS

    def hover_frames(self, frame: Image.Image, surface: str, scale: float,
                     opts: RenderOptions | Mapping[str, Any] | None = None) -> HoverPlay | None:
        """The screens brighten in two steps while the pointer is on the widget (look.HOVER_RISE: each plateau 10 % up, its words
        one step), stay so, and go back by the first step; the metal, the lamp and the label do not change, and nothing moves. With
        the metal gone (transparent_bg) the screens still brighten. Never under reduce_motion. The hover card has no response; the
        strip has Nostromo's."""
        if surface not in (SURFACE_FLOATING, SURFACE_TASKBAR):
            return None
        asked = frame.info.get(ASKED)
        if not isinstance(asked, Ask):
            return get_skin(None).hover_frames(frame, surface, scale, opts)
        if coerce_options(opts).reduce_motion or asked.opts.reduce_motion:
            return None
        steps = tuple(_drawn(replace(asked, hover=hover)) for hover in look.HOVER_STEPS)
        delays = (look.HOVER_STEP_MS,) * (len(steps) - 1) + (0,)
        return HoverPlay(frames=steps, delays_ms=delays, hold=True, leave=steps[:1], leave_ms=look.HOVER_STEP_MS)


def _ask(model: WidgetModel, theme: Any, variant: Any, scale: float, opts: RenderOptions | Mapping[str, Any] | None) -> Ask:
    faces = faces_of(theme, variant)
    says = read(model, variant.id, Board(1, 1, 1.0, faces))
    return Ask(says, palette_of(theme, variant), faces, float(scale), coerce_options(opts))


def _drawn(ask: Ask) -> Image.Image:
    image = look.floating(ask)
    image.info[ASKED] = ask
    return image


__all__ = ["OverseerSkin"]
