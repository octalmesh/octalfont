"""Sheets of text set in the family, one light and one dark SVG each."""

from __future__ import annotations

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
    """Return ``(outline, x, y)`` of every inked glyph, each line centred on zero."""
    names = {code: str(glyph.name) for glyph in ufo for code in glyph.unicodes}
    pitch = layout.line_height * (cfg.metrics.ascender - cfg.metrics.descender)
    outlines: dict = {}
    placed = []

    for row, line in enumerate(layout.lines):
        missing = sorted({c for c in line if ord(c) not in names})

        if missing:
            raise ConfigError(f"{where}: no glyph for {' '.join(missing)}")

        glyphs = [names[ord(c)] for c in line]
        x = -(sum(ufo[name].width for name in glyphs) + layout.letter_spacing * max(len(glyphs) - 1, 0)) / 2

        for name in glyphs:
            if name not in outlines:
                outlines[name] = outline(ufo, name)

            if outlines[name] is not None:
                placed.append((outlines[name], x, -row * pitch))

            x += ufo[name].width + layout.letter_spacing

    return placed


def _path_data(cfg: FontConfig, layout: SheetLayout, placed: list[tuple], where: str) -> str:
    """Scale the ink to the canvas, centre it and write SVG path commands."""
    boxes = [(x + b[0], y + b[1], x + b[2], y + b[3]) for path, x, y in placed for b in [path.bounds]]
    left, bottom = min(b[0] for b in boxes), min(b[1] for b in boxes)
    right, top = max(b[2] for b in boxes), max(b[3] for b in boxes)
    width, height = layout.canvas

    if layout.font_size:
        k = layout.font_size / cfg.metrics.upm

        if k * (right - left) > width or k * (top - bottom) > height:
            raise ConfigError(f"{where}: text at font_size {layout.font_size} does not fit {width}x{height}")
    else:
        pad = layout.padding
        air_x, air_y = (pad[0] * width, pad[1] * height) if isinstance(pad, list) else (pad * width, pad * width)
        k = min((width - 2 * air_x) / (right - left), (height - 2 * air_y) / (top - bottom))

    dx = width / 2 - k * (left + right) / 2
    dy = height / 2 + k * (bottom + top) / 2
    pen = SVGPathPen(None, ntos=_number)

    for path, x, y in placed:
        path.draw(TransformPen(pen, (k, 0, 0, -k, dx + k * x, dy - k * y)))

    return pen.getCommands()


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
        width, height = layout.canvas
        where = f"font.yaml: assets.{target.name}.sheets.{sheet}"
        data = _path_data(cfg, layout, _place(cfg, ufo, layout, where), where)

        for theme, (suffix, ink) in _THEMES.items():
            relative = Path(style) / f"{sheet}{suffix}.svg"
            destination = cfg.root / target.out / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            fill = target.theme.get(theme, ink)
            destination.write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
                f'viewBox="0 0 {width} {height}">\n  <path fill="{fill}" d="{data}"/>\n</svg>\n',
                encoding="utf-8",
                newline="\n",
            )
            written.append(relative.as_posix())

    return written
