"""Conventional Commits: the only input of versions and release notes."""

from __future__ import annotations

import re
from dataclasses import dataclass

_SUBJECT = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[^()]*)\))?(?P<bang>!)?:\s*(?P<text>.+)$", re.I)
_SKIP_TAG = re.compile(r"\s*\[[a-z]+-skip\]", re.I)
_BREAKING_FOOTER = re.compile(r"(?m)^BREAKING[ -]CHANGE:")
_RELEASE_AS = re.compile(r"(?mi)^Release-As:\s*v?(\S+)\s*$")
_NOISE = re.compile(r"^(chore\(release\):|chore: sync \S+ into \S+)")

TYPES = ("feat", "fix", "perf", "revert", "docs", "refactor", "style", "test", "build", "ci", "chore")


@dataclass(frozen=True)
class Commit:
    """One commit.

    Attributes:
        hash: Abbreviated hash.
        subject: First line of the message.
        body: The rest of the message.
    """

    hash: str
    subject: str
    body: str = ""

    @property
    def clean_subject(self) -> str:
        """The subject without ``[ci-skip]``-style tags."""
        return _SKIP_TAG.sub("", self.subject).strip()

    @property
    def noise(self) -> bool:
        """Made by the release automation itself."""
        return bool(_NOISE.match(self.subject))

    @property
    def conventional(self) -> tuple[str, str, str] | None:
        """``(type, scope, text)``, or ``None`` if the subject is free-form."""
        match = _SUBJECT.match(self.clean_subject)

        if not match or match["type"].lower() not in TYPES:
            return None

        return match["type"].lower(), match["scope"] or "", match["text"]

    @property
    def breaking(self) -> bool:
        """Marked with ``!`` or a ``BREAKING CHANGE:`` footer."""
        match = _SUBJECT.match(self.clean_subject)

        return self.conventional is not None and bool((match and match["bang"]) or _BREAKING_FOOTER.search(self.body))


def bump_level(commits: list[Commit]) -> str:
    """The SemVer level the commits ask for.

    Args:
        commits: Commits of the release.

    Returns:
        ``major`` for a breaking change, ``minor`` for a feature, otherwise ``patch``.
    """
    if any(c.breaking for c in commits):
        return "major"

    if any((parsed := c.conventional) and parsed[0] == "feat" for c in commits):
        return "minor"

    return "patch"


def release_as(commits: list[Commit]) -> str | None:
    """The version requested by a ``Release-As: X`` footer.

    Args:
        commits: Commits of the release, newest first.

    Returns:
        The version of the newest footer, or ``None``.
    """
    for commit in commits:
        if match := _RELEASE_AS.search(commit.body):
            return match[1]

    return None
