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
SHEET_KEYS = ("canvas", "padding", "line_height", "letter_spacing", "font_size")
_PAIR = 2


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
        canvas: Specimen only: ``[width, height]`` of every sheet, px.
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
    canvas: list = field(default_factory=lambda: [1520, 1012])  # twice the 760x506 README image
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

    target = Target(name=name, **raw)

    if target.format not in FORMATS:
        raise ConfigError(f"{where}.format must be {' or '.join(FORMATS)}")

    if target.format == SPECIMEN:
        if not target.sheets:
            raise ConfigError(f"{where}: 'sheets' is required for a specimen")

        if not all(_HEX.fullmatch(color) for color in target.theme.values()):
            raise ConfigError(f"{where}.theme must hold hex colours")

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
    line_height: float
    letter_spacing: float
    font_size: float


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
    air = layout.padding if isinstance(layout.padding, list) else [layout.padding] * _PAIR

    if not layout.lines:
        raise ConfigError(f"{where}: no lines")

    if len(layout.canvas) != _PAIR or min(layout.canvas) <= 0:
        raise ConfigError(f"{where}.canvas must be [width, height] in px")

    if len(air) != _PAIR or min(air) < 0:
        raise ConfigError(f"{where}.padding must be a fraction or [x, y]")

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
