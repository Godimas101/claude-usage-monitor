"""Starbase skin: four variants, each a look of its own (#62, #63, #64).

A look is the module here that has its variant's name (LOOKS), one class that answers common.Look. This file only asks the
right one and does what is the same for all: it makes the Ask, centres the strip in the taskbar, and plays the pointer
response. A variant whose module is not there yet is drawn plainly by Nostromo's skin in the variant's colours.

A frame carries what it was drawn from in ``Image.info`` (ASKED): the hover frames are the same drawing asked for again
with a brighter frame, so they cover what it covered, letter for letter. A picture that does not carry it was drawn by
Nostromo's skin (a variant without a look), so it gets Nostromo's response.
"""
from __future__ import annotations

import importlib
from collections.abc import Mapping
from dataclasses import replace
from typing import Any, NamedTuple

from PIL import Image

from usage_monitor.render import engine
from usage_monitor.render.model import (
    NO_INSETS,
    SURFACE_FLOATING,
    SURFACE_TASKBAR,
    HoverPlay,
    Insets,
    WidgetModel,
)
from usage_monitor.render.skins import RenderOptions, coerce_options, get_skin
from usage_monitor.render.skins.starbase import common
from usage_monitor.render.skins.starbase.common import Ask, Board, Look, Palette, faces_of, read

# variant id -> (module in this package, class): the place where a look is added.
LOOKS: dict[str, tuple[str, str]] = {
    "federation": ("federation", "FederationLook"),
    "empire": ("empire", "EmpireLook"),
    "republic": ("republic", "RepublicLook"),
    "dominion": ("dominion", "DominionLook"),
}
ASKED = "starbase"                      # the key in Image.info
LOWEST_BAR = common.STRIP_SIZES[-1]     # logical px: a lower taskbar shrinks the strip's smallest size

_looks: dict[str, Look] = {}


class _Asked(NamedTuple):
    """How a frame was drawn, to draw it again with a brighter frame."""
    look: Look
    ask: Ask
    height_px: int | None               # the strip's taskbar, None for the widget


def look_of(variant_id: str) -> Look | None:
    """The look of a variant, or None while its module does not exist."""
    if variant_id not in _looks:
        name, kind = LOOKS.get(variant_id, ("", ""))
        if not name:
            return None
        qualified = f"{__name__}.{name}"
        try:
            module = importlib.import_module(qualified)
        except ModuleNotFoundError as exc:
            if exc.name != qualified:   # the look is there, and something it needs is not
                raise
            return None
        _looks[variant_id] = getattr(module, kind)()
    return _looks[variant_id]


class StarbaseSkin:
    """The Starbase renderer: the four surfaces, each drawn by the variant's look."""

    theme_id = "starbase"

    def floating_size(self, theme: Any, model: WidgetModel, scale: float, variant: Any = None) -> tuple[int, int]:
        """The widget's size. The four variants have sizes of their own, so ``variant`` says which; the default one's
        without it."""
        variant = theme.default_variant if variant is None else variant
        look = look_of(variant.id)
        if look is None:
            return get_skin(None).floating_size(theme, model, scale)
        ask = _ask(model, theme, variant, scale, None)
        ruler = Board(1, 1, scale, ask.faces)
        width, height = look.size(ask.view)
        return ruler.edge(width), ruler.edge(height)

    def render_floating(self, model: WidgetModel, theme: Any, variant: Any, scale: float = 1.0,
                        opts: RenderOptions | Mapping[str, Any] | None = None) -> Image.Image:
        look = look_of(variant.id)
        if look is None:
            return get_skin(None).render_floating(model, theme, variant, scale, opts)
        return _drawn(_Asked(look, _ask(model, theme, variant, scale, opts), None))

    def render_taskbar(self, model: WidgetModel, theme: Any, variant: Any, height_px: int, scale: float = 1.0,
                       opts: RenderOptions | Mapping[str, Any] | None = None) -> Image.Image:
        """The strip in the middle of a picture as tall as the taskbar."""
        look = look_of(variant.id)
        if look is None:
            return get_skin(None).render_taskbar(model, theme, variant, height_px, scale, opts)
        return _drawn(_Asked(look, _ask(model, theme, variant, scale, opts), max(1, int(height_px))))

    def render_tooltip(self, model: WidgetModel, theme: Any, variant: Any, scale: float = 1.0) -> Image.Image:
        look = look_of(variant.id)
        if look is None:
            return get_skin(None).render_tooltip(model, theme, variant, scale)
        return look.card(_ask(model, theme, variant, scale, None))

    def render_tray_icon(self, model: WidgetModel, theme: Any, variant: Any, size_px: int) -> Image.Image:
        size = int(size_px)
        if size < common.TRAY_MIN:
            raise ValueError(f"tray icon size must be at least {common.TRAY_MIN} px, not {size}")
        look = look_of(variant.id)
        if look is None:
            return get_skin(None).render_tray_icon(model, theme, variant, size)
        return look.tray(_ask(model, theme, variant, 1.0, None), size)

    def content_insets(self, surface: str, theme: Any, model: WidgetModel, scale: float) -> Insets:
        """No clear margin: every look's frame is its visible card (the corners are cut, not the box), so the variant, which
        this is not told, does not matter."""
        return NO_INSETS

    def hover_frames(self, frame: Image.Image, surface: str, scale: float,
                     opts: RenderOptions | Mapping[str, Any] | None = None) -> HoverPlay | None:
        """The frame brightens in two steps while the pointer is on the widget or the strip, stays so, and goes back by the
        first step. Nothing moves. The hover card has no response."""
        if surface not in (SURFACE_FLOATING, SURFACE_TASKBAR):
            return None
        asked = frame.info.get(ASKED)
        if not isinstance(asked, _Asked):
            return get_skin(None).hover_frames(frame, surface, scale, opts)
        steps = tuple(_drawn(asked._replace(ask=replace(asked.ask, lift=lift))) for lift in common.HOVER_LIFTS)
        delays = (common.HOVER_STEP_MS,) * (len(steps) - 1) + (0,)
        return HoverPlay(frames=steps, delays_ms=delays, hold=True, leave=steps[:1], leave_ms=common.HOVER_STEP_MS)


def _ask(model: WidgetModel, theme: Any, variant: Any, scale: float, opts: RenderOptions | Mapping[str, Any] | None) -> Ask:
    faces = faces_of(theme, variant)
    view = read(model, variant.id, Board(1, 1, 1.0, faces))
    return Ask(view, Palette.of(theme, variant), faces, float(scale), coerce_options(opts))


def _drawn(asked: _Asked) -> Image.Image:
    if asked.height_px is None:
        image = asked.look.floating(asked.ask)
    else:
        image = _strip(asked.look, asked.ask, asked.height_px)
    image.info[ASKED] = asked
    return image


def _strip(look: Look, ask: Ask, height_px: int) -> Image.Image:
    """The strip's plate in the middle of the taskbar, a px left over under it. A bar lower than the smallest size the
    recipe draws shrinks that size, so nothing is ever cut off."""
    height = height_px / ask.scale
    if height < LOWEST_BAR:
        ask = replace(ask, scale=height_px / LOWEST_BAR)
        height = float(LOWEST_BAR)
    plate = look.strip(ask, height)
    if plate.height >= height_px:
        return plate
    out = Image.new("RGBA", (plate.width, height_px), engine.TRANSPARENT)
    out.paste(plate, (0, (height_px - plate.height) // 2))
    return out


__all__ = ["LOOKS", "StarbaseSkin", "look_of"]
