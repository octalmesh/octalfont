from __future__ import annotations

import re
from pathlib import Path

import pytest

from octalfont.assets import AssetExporter
from octalfont.config import SvgSettings, load_config
from octalfont.errors import ConfigError

YAML = """
family: Demo
version: "0.000"
copyright_year: 2025
repository: https://example.com/demo
vendor_id: DEMO
designer: Someone
svg: {artboard: 1000, overflow: {up: [Lu]}}
assets:
  web: {format: svg, out: assets/svg, frame: artboard, theme: {light: "#000", dark: "#fff"}}
  emoji: {format: png, out: assets/png, size: 100, padding: 0.2}
"""
SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {h}"><rect x="0" y="{y}" width="1000" height="{rh}"/></svg>'


@pytest.fixture
def project(tmp_path: Path) -> Path:
    for folder, name, h in (("uppercase", "A", 1000), ("lowercase", "a", 1000), ("uppercase", "B", 1200)):
        d = tmp_path / "sources" / "svg" / folder
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{name}.svg").write_text(SVG.format(h=h, y=0, rh=h), encoding="utf-8")

    (tmp_path / "sources" / "font.yaml").write_text(YAML, encoding="utf-8")

    return tmp_path


def test_baseline_direction():
    svg = SvgSettings(overflow={"up": ["Lu"], "center": ["dollar"]})

    assert svg.baseline("p", 1200) == 1000
    assert svg.baseline("A", 1200) == 1200
    assert svg.baseline("dollar", 1200) == 1100
    assert svg.baseline("A", 1000.021) == 1000


def test_frames_and_cleanup(project: Path):
    from PIL import Image

    keep = project / "assets" / "png" / "logo.png"
    keep.parent.mkdir(parents=True)
    keep.write_bytes(b"hand made")

    AssetExporter(load_config(project)).export()

    def alpha_box(rel):
        return Image.open(project / "assets" / "png" / rel).convert("RGBA").getchannel("A").getbbox()

    assert alpha_box("uppercase/A.png") == (15, 15, 86, 86)
    assert alpha_box("uppercase/B.png") == (15, 1, 86, 86)
    assert "prefers-color-scheme: dark" in (project / "assets/svg/uppercase/A.svg").read_text(encoding="utf-8")
    assert 'viewBox="0 0 1000 1200"' in (project / "assets/svg/uppercase/B.svg").read_text(encoding="utf-8")

    (project / "sources/svg/lowercase/a.svg").unlink()
    AssetExporter(load_config(project)).export()

    assert not (project / "assets/png/lowercase/a.png").exists()
    assert keep.exists()


def test_unknown_key_is_rejected(project: Path):
    path = project / "sources" / "font.yaml"
    path.write_text(YAML.replace("size: 100", "sise: 100"), encoding="utf-8")

    with pytest.raises(ConfigError, match="sise"):
        AssetExporter(load_config(project)).export()


def test_specimen_writes_both_themes(project: Path):
    cfg_file = project / "sources" / "font.yaml"
    cfg_file.write_text(YAML + "  sheets: {format: specimen, out: article, sheets: {abc: [Aa, B]}}\n", encoding="utf-8")

    AssetExporter(load_config(project), ["sheets"]).export()

    light = (project / "article/abc.svg").read_text(encoding="utf-8")
    dark = (project / "article/abc_white.svg").read_text(encoding="utf-8")
    assert 'fill="#000"' in light and light.replace('fill="#000"', 'fill="#fff"') == dark


def test_specimen_rejects_a_missing_character(project: Path):
    cfg_file = project / "sources" / "font.yaml"
    cfg_file.write_text(YAML + "  sheets: {format: specimen, out: article, sheets: {abc: [Z]}}\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="no glyph for Z"):
        AssetExporter(load_config(project), ["sheets"]).export()


def _sheet(project: Path, body: str) -> str:
    cfg_file = project / "sources" / "font.yaml"
    cfg_file.write_text(
        YAML + f"  sheets: {{format: specimen, out: article, sheets: {{abc: {body}}}}}\n", encoding="utf-8"
    )
    AssetExporter(load_config(project), ["sheets"]).export()

    return (project / "article/abc.svg").read_text(encoding="utf-8")


def test_specimen_sheet_overrides_sizes(project: Path):
    default = _sheet(project, "[A, A]")

    assert _sheet(project, "{lines: [A, A], line_height: 2}") != default
    assert 'width="800" height="600"' in _sheet(project, "{lines: [A], canvas: [800, 600]}")


@pytest.mark.parametrize(
    ("body", "error"), [("{lines: [A], font_size: 99999}", "does not fit"), ("{lines: [A], gap: 1}", "gap")]
)
def test_specimen_rejects_bad_sizes(project: Path, body: str, error: str):
    with pytest.raises(ConfigError, match=error):
        _sheet(project, body)


@pytest.mark.parametrize("padding", ["0", "0.1", "[0.1, 0.2]"])
@pytest.mark.parametrize("canvas", ["[800, 0]", "[0, 600]", "[0, 0]"])
def test_specimen_canvas_follows_the_text(project: Path, canvas: str, padding: str):
    size = ", font_size: 100" if canvas == "[0, 0]" else ""
    svg = _sheet(project, f"{{lines: [A, B], canvas: {canvas}, padding: {padding}{size}}}")
    width, height = (int(value) for value in re.search(r'width="(\d+)" height="(\d+)"', svg).groups())

    assert width > 0 and height > 0
    assert canvas != "[800, 0]" or width == 800
    assert canvas != "[0, 600]" or height == 600


def test_specimen_alignment_and_background(project: Path):
    body = "{lines: [AB, A], canvas: [800, 600], font_size: 100%s}"
    results = {
        _sheet(project, body % f", align: {a}, valign: {v}")
        for a in ("left", "center", "right")
        for v in ("top", "bottom")
    }

    assert len(results) == 6
    assert '<rect width="100%" height="100%" fill="#123456"/>' in _sheet(
        project, '{lines: [A], background: {light: "#123456"}}'
    )
    assert _sheet(project, "{lines: [A], padding: [0.1, 0, 0, 0]}") != _sheet(project, "{lines: [A], padding: 0}")


@pytest.mark.parametrize(
    "body", ["{lines: [A], align: up}", "{lines: [A], padding: [1, 2, 3]}", "{lines: [A], padding: 0.5}"]
)
def test_specimen_rejects_bad_layout(project: Path, body: str):
    with pytest.raises(ConfigError, match=r"align|padding"):
        _sheet(project, body)
