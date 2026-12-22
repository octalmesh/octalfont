"""Sheets of text set in the family, one light and one dark SVG each."""

from __future__ import annotations

from math import ceil
from pathlib import Path

import ufoLib2
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

from ..config import FontConfig
from ..errors import ConfigError
from .outline import outline
from .renderers import _number
from .target import SheetLayout, Target, sheet_layout

# File name suffix and default ink per theme
_THEMES = {"light": ("", "#000"), "dark": ("_white", "#fff")}


def _place(cfg: FontConfig, ufo: ufoLib2.Font, layout: SheetLayout, where: str) -> list[tuple]:
    """Return ``(outline, x, y)`` of every inked glyph, each line aligned on ``x = 0``."""
    names = {code: str(glyph.name) for glyph in ufo for code in glyph.unicodes}
    pitch = layout.line_height * (cfg.metrics.ascender - cfg.metrics.descender)
    outlines: dict = {}
    placed = []

    for row, line in enumerate(layout.lines):
        missing = sorted({c for c in line if ord(c) not in names})

        if missing:
            raise ConfigError(f"{where}: no glyph for {' '.join(missing)}")

        glyphs = [names[ord(c)] for c in line]
        advance = sum(ufo[name].width for name in glyphs) + layout.letter_spacing * max(len(glyphs) - 1, 0)
        x = -advance * {"left": 0, "center": 0.5, "right": 1}[layout.align]

        for name in glyphs:
            if name not in outlines:
                outlines[name] = outline(ufo, name)

            if outlines[name] is not None:
                placed.append((outlines[name], x, -row * pitch))

            x += ufo[name].width + layout.letter_spacing

    return placed


def _frame(cfg: FontConfig, layout: SheetLayout, ink: tuple[float, float], where: str) -> tuple:
    """Return ``(scale, width, height, pads)``; a canvas side of ``0`` follows the ink."""
    ink_w, ink_h = ink
    width, height = layout.canvas
    top, right, bottom, left = layout.sides
    span_x, span_y = 1 - left - right, 1 - top - bottom

    if layout.font_size:
        k = layout.font_size / cfg.metrics.upm
    else:
        limits = [width * span_x / ink_w] if width else []

        if height and not layout.uniform:
            limits.append(height * span_y / ink_h)
        elif height and width:
            limits.append((height - 2 * top * width) / ink_h)
        elif height:
            limits.append(height / (ink_h + 2 * top * ink_w / span_x))

        k = min(limits)

    # the epsilon keeps float noise from adding a pixel
    width = width or ceil(k * ink_w / span_x - 1e-6)
    height = height or ceil((k * ink_h + 2 * top * width if layout.uniform else k * ink_h / span_y) - 1e-6)
    base_y = width if layout.uniform else height
    slack = 1  # px: an automatic side is rounded up, which also grows a uniform padding
    pads = (top * base_y, right * width, bottom * base_y, left * width)

    if k <= 0 or k * ink_w > width - pads[1] - pads[3] + slack or k * ink_h > height - pads[0] - pads[2] + slack:
        raise ConfigError(f"{where}: text does not fit {width}x{height} inside the padding")

    return k, width, height, pads


def _path_data(cfg: FontConfig, layout: SheetLayout, placed: list[tuple], where: str) -> tuple[str, int, int]:
    """Scale and align the ink; return SVG path commands and the canvas size."""
    boxes = [(x + b[0], y + b[1], x + b[2], y + b[3]) for path, x, y in placed for b in [path.bounds]]
    left, bottom = min(b[0] for b in boxes), min(b[1] for b in boxes)
    right, top = max(b[2] for b in boxes), max(b[3] for b in boxes)
    k, width, height, (pad_t, pad_r, pad_b, pad_l) = _frame(cfg, layout, (right - left, top - bottom), where)
    dx = {
        "left": pad_l - k * left,
        "center": (pad_l + width - pad_r) / 2 - k * (left + right) / 2,
        "right": width - pad_r - k * right,
    }[layout.align]
    dy = {
        "top": pad_t + k * top,
        "middle": (pad_t + height - pad_b) / 2 + k * (top + bottom) / 2,
        "bottom": height - pad_b + k * bottom,
    }[layout.valign]
    pen = SVGPathPen(None, ntos=_number)

    for path, x, y in placed:
        path.draw(TransformPen(pen, (k, 0, 0, -k, dx + k * x, dy - k * y)))

    return pen.getCommands(), width, height


def write_specimens(cfg: FontConfig, target: Target, ufo: ufoLib2.Font, style: str) -> list[str]:
    """Write every sheet of a target in both themes.

    Args:
        cfg: Family configuration.
        target: A ``specimen`` output set.
        ufo: The built master.
        style: Sub-folder of the master, empty for a single one.

    Returns:
        Relative paths of the written files.

    Raises:
        ConfigError: If a sheet uses a character the font does not have.
    """
    written = []

    for sheet in target.sheets:
        layout = sheet_layout(target, sheet)
        where = f"font.yaml: assets.{target.name}.sheets.{sheet}"
        data, width, height = _path_data(cfg, layout, _place(cfg, ufo, layout, where), where)

        for theme, (suffix, ink) in _THEMES.items():
            relative = Path(style) / f"{sheet}{suffix}.svg"
            destination = cfg.root / target.out / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            fill = layout.theme.get(theme, ink)
            back = layout.background.get(theme)
            rect = f'  <rect width="100%" height="100%" fill="{back}"/>\n' if back else ""
            destination.write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
                f'viewBox="0 0 {width} {height}">\n{rect}  <path fill="{fill}" d="{data}"/>\n</svg>\n',
                encoding="utf-8",
                newline="\n",
            )
            written.append(relative.as_posix())

    return written
