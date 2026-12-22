"""Output sets declared under ``assets:`` in ``font.yaml``."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, fields
from typing import Any

from ..config import FontConfig
from ..errors import ConfigError

_HEX = re.compile(r"#(?:[0-9a-fA-F]{3}){1,2}")
SPECIMEN = "specimen"
FORMATS = ("svg", "png", SPECIMEN)
FRAMES = ("fixed", "artboard")
# keys a specimen sheet may override
SHEET_KEYS = (
    "canvas",
    "padding",
    "align",
    "valign",
    "line_height",
    "letter_spacing",
    "font_size",
    "theme",
    "background",
)
ALIGNS = ("left", "center", "right")
VALIGNS = ("top", "middle", "bottom")
_SPECIMEN_PADDING = 0.04
_PAIR = 2  # [x, y] padding, [width, height] canvas


@dataclass
class Target:
    """One output set.

    Attributes:
        name: Key in ``font.yaml``.
        format: ``svg`` or ``png`` (one file per glyph), or ``specimen`` (text sheets).
        out: Output directory, relative to the font repository.
        frame: ``fixed`` keeps one canvas for every glyph; ``artboard`` grows to fit the ink.
        padding: Air on each side, as a fraction of the artboard.
        size: PNG canvas side in pixels.
        color: PNG ink colour.
        antialias: Smooth PNG edges.
        theme: SVG colours, ``{light: "#000", dark: "#fff"}``.
        style: Raw SVG CSS that replaces the one generated from ``theme``.
        keep_empty: Also write glyphs without outlines (spaces are always written).
        include: Glyph selectors to render.
        exclude: Glyph selectors to leave out.
        sheets: Specimen only: file name to lines of text, or to a mapping of ``lines`` and ``SHEET_KEYS``.
        canvas: Specimen only: ``[width, height]`` of every sheet, px; ``0`` sizes that side to the text.
        align: Specimen only: ``left``, ``center`` or ``right``.
        valign: Specimen only: ``top``, ``middle`` or ``bottom``.
        background: Specimen only: ``{light: colour, dark: colour}``; transparent when unset.
        line_height: Specimen only: baseline distance, in multiples of ``ascender - descender``.
        letter_spacing: Specimen only: extra space between glyphs, font units.
        font_size: Specimen only: px per em; ``0`` fits the text into the padded canvas.
    """

    name: str
    format: str
    out: str
    frame: str = "fixed"
    padding: float = 0.0
    size: int = 100
    color: str = "#000000"
    antialias: bool = False
    theme: dict = field(default_factory=dict)
    style: str = ""
    keep_empty: bool = False
    include: list = field(default_factory=lambda: ["*"])
    exclude: list = field(default_factory=lambda: [".notdef"])
    sheets: dict = field(default_factory=dict)
    canvas: list = field(default_factory=lambda: [1520, 0])
    align: str = "center"
    valign: str = "middle"
    background: dict = field(default_factory=dict)
    line_height: float = 1.0
    letter_spacing: float = 0.0
    font_size: float = 0.0


def _load(cfg: FontConfig, name: str, raw: dict | None) -> Target:
    where = f"font.yaml: assets.{name}"
    known = {f.name for f in fields(Target)} - {"name"}
    unknown = set(raw or {}) - known

    if unknown:
        raise ConfigError(f"{where}: unknown key(s) {', '.join(sorted(unknown))}")

    if not raw or "format" not in raw or "out" not in raw:
        raise ConfigError(f"{where}: 'format' and 'out' are required")

    if raw["format"] == SPECIMEN:
        raw = {"padding": _SPECIMEN_PADDING, **raw}

    target = Target(name=name, **raw)

    if target.format not in FORMATS:
        raise ConfigError(f"{where}.format must be {' or '.join(FORMATS)}")

    if target.format == SPECIMEN:
        if not target.sheets:
            raise ConfigError(f"{where}: 'sheets' is required for a specimen")

        for sheet in target.sheets:
            sheet_layout(target, sheet)

    if target.frame not in FRAMES:
        raise ConfigError(f"{where}.frame must be {' or '.join(FRAMES)}")

    if not (cfg.root / target.out).resolve().is_relative_to(cfg.root):
        raise ConfigError(f"{where}.out must stay inside the repository")

    if not _HEX.fullmatch(target.color):
        raise ConfigError(f"{where}.color must be a hex colour")

    return target


@dataclass(frozen=True)
class SheetLayout:
    """Text and sizes of one specimen sheet; see ``Target`` for the fields."""

    lines: list[str]
    canvas: list
    padding: float | list
    align: str
    valign: str
    line_height: float
    letter_spacing: float
    font_size: float
    theme: dict
    background: dict

    @property
    def uniform(self) -> bool:
        """One padding number: the same air on every side, a fraction of the width."""
        return not isinstance(self.padding, list)

    @property
    def sides(self) -> tuple[float, float, float, float]:
        """Padding fractions as ``(top, right, bottom, left)``, from a number, ``[x, y]`` or four values."""
        if not isinstance(self.padding, list):
            return self.padding, self.padding, self.padding, self.padding

        if len(self.padding) == _PAIR:
            x, y = self.padding

            return y, x, y, x

        top, right, bottom, left = self.padding

        return top, right, bottom, left


def sheet_layout(target: Target, sheet: str) -> SheetLayout:
    """Merge the overrides of a sheet into the sizes of its target.

    Args:
        target: A ``specimen`` output set.
        sheet: Key in ``sheets``.

    Returns:
        The validated layout.

    Raises:
        ConfigError: If a key is unknown or a size is out of range.
    """
    where = f"font.yaml: assets.{target.name}.sheets.{sheet}"
    raw = target.sheets[sheet]
    own: dict[str, Any] = dict(raw) if isinstance(raw, dict) else {"lines": raw}
    unknown = set(own) - {"lines", *SHEET_KEYS}

    if unknown:
        raise ConfigError(f"{where}: unknown key(s) {', '.join(sorted(unknown))}")

    sizes: dict[str, Any] = {key: getattr(target, key) for key in SHEET_KEYS}
    values: dict[str, Any] = {"lines": [], **sizes, **own}
    layout = SheetLayout(**values)
    if not layout.lines:
        raise ConfigError(f"{where}: no lines")

    if len(layout.canvas) != _PAIR or min(layout.canvas) < 0:
        raise ConfigError(f"{where}.canvas must be [width, height] in px, 0 for automatic")

    if isinstance(layout.padding, list) and len(layout.padding) not in (_PAIR, 2 * _PAIR):
        raise ConfigError(f"{where}.padding takes a number, [x, y] or [top, right, bottom, left]")

    top, right, bottom, left = layout.sides

    if min(layout.sides) < 0 or top + bottom >= 1 or left + right >= 1:
        raise ConfigError(f"{where}.padding: opposite sides must add up to less than 1")

    if layout.align not in ALIGNS or layout.valign not in VALIGNS:
        raise ConfigError(f"{where}: align is {', '.join(ALIGNS)}; valign is {', '.join(VALIGNS)}")

    if not all(_HEX.fullmatch(c) for c in [*layout.theme.values(), *layout.background.values()]):
        raise ConfigError(f"{where}: theme and background must hold hex colours")

    if not any(layout.canvas) and not layout.font_size:
        raise ConfigError(f"{where}: canvas [0, 0] needs font_size")

    if layout.line_height <= 0 or layout.font_size < 0:
        raise ConfigError(f"{where}: line_height must be positive and font_size not negative")

    return layout


def load_targets(cfg: FontConfig) -> dict[str, Target]:
    """Validate every configured output set.

    Args:
        cfg: Family configuration.

    Returns:
        Targets by name.

    Raises:
        ConfigError: If a target is malformed.
    """
    return {name: _load(cfg, name, raw) for name, raw in cfg.assets.items()}
