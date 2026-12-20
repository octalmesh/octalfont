"""Where a font repository points at octalfont: shared workflows and the tool itself.

Both must name the same *tag*. A branch such as ``dev`` would let every push to octalfont change
the release workflows of the fonts, which run with the repository's secrets.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from ..errors import ReleaseError

# `uses: octalmesh/octalfont/.github/workflows/<file>.yaml@<ref>`
WORKFLOW_REF = re.compile(r"(octalmesh/octalfont/\.github/workflows/[\w.-]+\.ya?ml@)([^\s\"'#]+)")

# `octalfont[build,assets] @ git+https://github.com/octalmesh/octalfont@<ref>`
TOOL_REF = re.compile(r"(octalfont(?:\[[^\]]*\])?\s*@\s*git\+https://github\.com/octalmesh/octalfont(?:\.git)?@)(\S+)")

_TAG = re.compile(r"^v\d+\.\d+\.\d+$")


@dataclass(frozen=True)
class Pin:
    """One reference to octalfont.

    Attributes:
        path: File holding it, relative to the repository.
        line: Line number, from 1.
        ref: The tag or branch it names.
    """

    path: str
    line: int
    ref: str


def _files(root: Path) -> list[Path]:
    workflows = sorted((root / ".github" / "workflows").glob("*.y*ml"))
    requirements = sorted(root.glob("requirements*.txt"))

    return [p for p in (*workflows, *requirements) if p.is_file()]


def normalize_tag(tag: str) -> str:
    """Accept ``0.5.0`` as well as ``v0.5.0``.

    Args:
        tag: Version tag.

    Returns:
        The tag with its ``v``.

    Raises:
        ReleaseError: If it is not ``vX.Y.Z``.
    """
    tag = tag if tag.startswith("v") else f"v{tag}"

    if not _TAG.match(tag):
        raise ReleaseError(f"'{tag}' is not a release tag like v0.5.0 (a branch cannot be pinned)")

    return tag


def find_pins(root: Path) -> list[Pin]:
    """List every reference to octalfont in the workflows and requirements files.

    Args:
        root: Repository root.

    Returns:
        The references.
    """
    pins: list[Pin] = []

    for path in _files(root):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if line.lstrip().startswith("#"):
                continue

            for pattern in (WORKFLOW_REF, TOOL_REF):
                pins += [Pin(path.relative_to(root).as_posix(), number, m.group(2)) for m in pattern.finditer(line)]

    return pins


def problems(root: Path) -> list[str]:
    """Check that every reference is a release tag and that they all agree.

    Args:
        root: Repository root.

    Returns:
        Problems; empty when the repository is consistently pinned.
    """
    pins = find_pins(root)

    if not pins:
        return ["no reference to octalfont found in .github/workflows or requirements.txt"]

    found = [f"{p.path}:{p.line} points at '{p.ref}', not at a release tag" for p in pins if not _TAG.match(p.ref)]
    refs = sorted({p.ref for p in pins if _TAG.match(p.ref)})

    if len(refs) > 1:
        found.append("workflows and requirements pin different versions: " + ", ".join(refs))

    return found


def apply(root: Path, tag: str) -> list[str]:
    """Point every reference at one tag.

    Args:
        root: Repository root.
        tag: Release tag, ``v0.5.0`` or ``0.5.0``.

    Returns:
        Files that changed, relative to the repository.

    Raises:
        ReleaseError: If the tag is invalid.
    """
    tag = normalize_tag(tag)
    changed: list[str] = []

    for path in _files(root):
        original = path.read_bytes().decode("utf-8")
        lines = original.splitlines(keepends=True)

        for index, line in enumerate(lines):
            if line.lstrip().startswith("#"):
                continue

            for pattern in (WORKFLOW_REF, TOOL_REF):
                line = pattern.sub(lambda m: m.group(1) + tag, line)

            lines[index] = line

        new = "".join(lines)

        if new != original:
            path.write_bytes(new.encode("utf-8"))
            changed.append(path.relative_to(root).as_posix())

    return changed
