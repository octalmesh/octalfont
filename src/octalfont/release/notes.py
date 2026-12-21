"""Markdown of CHANGELOG.md, the release pull request and the GitHub Release."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .commits import Commit

_MAX_ENTRIES = 100

# (title, folded); folded sections matter to maintainers only
_SECTIONS = (
    ("Breaking changes", False),
    ("New features", False),
    ("Bug fixes", False),
    ("Performance", False),
    ("Reverts", False),
    ("Other changes", False),
    ("Documentation", True),
    ("Maintenance", True),
    ("Dependencies", True),
)

_TYPE_SECTIONS = {
    "feat": "New features",
    "fix": "Bug fixes",
    "perf": "Performance",
    "revert": "Reverts",
    "docs": "Documentation",
    "refactor": "Maintenance",
    "style": "Maintenance",
    "test": "Maintenance",
    "build": "Maintenance",
    "ci": "Maintenance",
    "chore": "Maintenance",
}


@dataclass(frozen=True)
class VersionRow:
    """One line of the version table.

    Attributes:
        name: What is versioned.
        previous: Version of the last release, ``None`` if there was none.
        current: Version of this release.
    """

    name: str
    previous: str | None
    current: str


def _escape(text: str) -> str:
    """Keep ``<tags>`` visible and ``@names`` from mentioning a GitHub user."""
    parts = re.split(r"(`[^`]*`)", text)

    for index in range(0, len(parts), 2):
        plain = parts[index].replace("<", "&lt;")
        parts[index] = re.sub(r"(^|[\s(])(@[\w./-]*\w)", r"\1`\2`", plain)

    return "".join(parts)


def _group(commits: list[Commit]) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}

    for commit in commits:
        if commit.noise:
            continue

        parsed = commit.conventional
        title, scope, text = "Other changes", "", commit.clean_subject

        if parsed:
            kind, scope, text = parsed
            title = _TYPE_SECTIONS[kind]

            if commit.breaking:
                title = "Breaking changes"
            elif scope.startswith("deps"):
                title, scope = "Dependencies", ""

        prefix = f"**{scope}:** " if scope else ""
        # A bare hash, not `code`: GitHub turns it into a link
        groups.setdefault(title, []).append(f"- {prefix}{_escape(text)} ({commit.hash})")

    return groups


def changes(commits: list[Commit], fold: bool = True) -> str:
    """Group commits by type.

    Args:
        commits: Commits of the release.
        fold: Collapse the maintainer-only sections.

    Returns:
        Markdown with one ``###`` heading or ``<details>`` block per group.
    """
    groups = _group(commits)
    blocks = []

    for title, folded in _SECTIONS:
        entries = groups.get(title)

        if not entries:
            continue

        lines = entries[:_MAX_ENTRIES]

        if len(entries) > _MAX_ENTRIES:
            lines.append(f"- _... and {len(entries) - _MAX_ENTRIES} more_")

        body = "\n".join(lines)

        if fold and folded:
            summary = f"<summary><b>{title}</b> ({len(entries)})</summary>"
            blocks.append(f"<details>\n{summary}\n\n{body}\n\n</details>")
        else:
            blocks.append(f"### {title}\n\n{body}")

    return "\n\n".join(blocks) or "No notable changes."


def version_table(rows: list[VersionRow]) -> str:
    """Previous and new version of everything a release carries.

    Args:
        rows: One per versioned thing.

    Returns:
        A Markdown table.
    """
    lines = ["| | Previous | This release |", "|---|---|---|"]

    for row in rows:
        previous = f"`{row.previous}`" if row.previous else "-"
        current = "unchanged" if row.current == row.previous else f"**`{row.current}`**"
        lines.append(f"| {row.name} | {previous} | {current} |")

    return "\n".join(lines)
