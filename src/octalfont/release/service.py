"""Release operations of one repository."""

from __future__ import annotations

import fnmatch
import re
from pathlib import Path

from ..errors import ReleaseError
from .changelog import Changelog, render_section
from .changesets import ChangesetStore, highest_bump, is_changeset_path
from .commits import Commit, bump_level, release_as
from .config import CHANGESET_DIR, ReleaseConfig
from .git import Git
from .notes import VersionRow, changes, version_table
from .version_file import PackageVersionFile, VersionFile
from .versions import NO_BUMP, scheme_for

# Changed files named in the "needs a changeset" message
_FILES_SHOWN = 5


class ReleaseService:
    """Ties together changesets or commits, the version file, the changelog and git.

    A repository with changesets takes its version from them. Without, it is computed
    from the commits since ``base``, the last released state.
    """

    def __init__(self, root: Path, cfg: ReleaseConfig | None = None) -> None:
        """Create the service.

        Args:
            root: Repository root.
            cfg: Configuration; read from the repository by default.
        """
        self.root = root
        self.cfg = cfg or ReleaseConfig.load(root)
        self.version_file = VersionFile(root, self.cfg)
        self.npm_version_file = PackageVersionFile(root, self.cfg) if self.cfg.npm_package else None
        self.changelog = Changelog(root / self.cfg.changelog, self.cfg.name)
        self.git = Git(root)
        self.changesets = ChangesetStore(root, self.cfg)

    @property
    def default_base(self) -> str:
        """The ref of the last release."""
        return f"origin/{self.cfg.release_branch}"

    def commits(self, base: str | None, head: str = "HEAD") -> list[Commit]:
        """Commits of a range, without those of the release automation.

        Args:
            base: Last released ref; ``None`` for the whole history.
            head: Newest revision.

        Returns:
            Commits, newest first.
        """
        return [c for c in self.git.commits(base, head) if not c.noise]

    def pending(self, base: str) -> bool:
        """Whether a release is due.

        With changesets: one of them asks for a bump. Without: a file matching ``paths``
        differs from ``base``, or a commit asks for a version with ``Release-As:``.

        Args:
            base: Last released ref.

        Returns:
            ``True`` if there is something to release.
        """
        if self.cfg.changesets:
            return highest_bump(self.changesets.pending()) != NO_BUMP

        if release_as(self.commits(base)):
            return True

        paths = self.cfg.paths or ["*"]

        return any(fnmatch.fnmatch(name, glob) for name in self.git.changed_files(base) for glob in paths)

    def next_version(self, base: str) -> str | None:
        """Preview the next release.

        Args:
            base: Last released ref.

        Returns:
            The version, or ``None`` if no release is due.

        Raises:
            ReleaseError: If ``Release-As`` does not move the version forward.
        """
        if not self.pending(base):
            return None

        scheme = self.cfg.scheme

        if self.cfg.changesets:
            return scheme.bump(self.version_file.read(), highest_bump(self.changesets.pending()))

        released = self.version_at(base)

        if wanted := release_as(self.commits(base)):
            if scheme.parse(wanted) <= scheme.parse(released):
                raise ReleaseError(f"Release-As {wanted} is not greater than the released {released}")

            return wanted

        # One step per release; a new MAJOR is only asked for with Release-As
        return scheme.bump(released, "minor" if self.cfg.scheme_name == "font" else "patch")

    @staticmethod
    def _npm_level(current: str, commits: list[Commit]) -> str:
        level = bump_level(commits)

        # Below 1.0.0 a breaking change does not declare the API stable
        if level == "major" and scheme_for("semver").parse(current)[0] == 0:
            return "minor"

        return level

    def next_npm_version(self, base: str) -> str | None:
        """Preview the next version of the npm package.

        It follows SemVer by the commit types, and gets a new major with the font.

        Args:
            base: Last released ref.

        Returns:
            The version, or ``None`` without a package or a due release.
        """
        upcoming = self.next_version(base) if self.npm_version_file else None

        if upcoming is None or self.npm_version_file is None:
            return None

        current = self.npm_at(base) or self.npm_version_file.read()
        scheme = self.cfg.scheme
        new_major = scheme.parse(upcoming)[0] > scheme.parse(self.version_at(base))[0]
        level = "major" if new_major else self._npm_level(current, self.commits(base))

        return scheme_for("semver").bump(current, level)

    def apply_version(self, base: str, dry_run: bool = False) -> str:
        """Bump the version files and add the CHANGELOG.md section.

        Args:
            base: Last released ref.
            dry_run: Only compute the version.

        Returns:
            The new version.

        Raises:
            ReleaseError: If there is nothing to release.
        """
        version = self.next_version(base)

        if version is None:
            raise ReleaseError(f"nothing to release since {base}")

        if dry_run:
            return version

        if self.cfg.changesets:
            self._consume_changesets(version)
            return version

        npm_version = self.next_npm_version(base)
        parts = [f"## {version}"]

        if npm_version and self.npm_version_file:
            parts.append(f"npm package: `{self.cfg.npm_package}@{npm_version}`")
            self.npm_version_file.write(npm_version)

        parts.append(changes(self.commits(base), fold=False))
        self.version_file.write(version)

        if not self.changelog.section(version):
            self.changelog.prepend("\n\n".join(parts))

        return version

    def _consume_changesets(self, version: str) -> None:
        pending = self.changesets.pending()
        section = render_section(version, [c for c in pending if not c.empty], self.git)
        self.version_file.write(version)
        self.changelog.prepend(section)

        for changeset in pending:  # empty changesets are consumed too
            changeset.path.unlink()

    def highlights(self) -> str:
        """The changeset texts of the current version, as one list.

        Returns:
            Markdown bullets; empty without changesets.
        """
        if not self.cfg.changesets:
            return ""

        section = self.changelog.section(self.version_file.read())
        lines = [line for line in section.splitlines() if line and not line.startswith("### ")]

        return "\n".join(re.sub(r"^- [0-9a-f]{7,40}: ", "- ", line) for line in lines)

    def version_rows(self, base: str | None) -> list[VersionRow]:
        """The version table of the release in the working tree.

        Args:
            base: Last released ref; ``None`` for the first release.

        Returns:
            The repository's version, plus the npm package if it has one.
        """
        name = self.cfg.title
        previous = self.version_at(base) if base else None
        rows = [VersionRow(f"{name} (font)" if self.npm_version_file else name, previous, self.version_file.read())]

        if self.npm_version_file:
            previous = self.npm_at(base) if base else None
            rows.append(VersionRow(f"`{self.cfg.npm_package}`", previous, self.npm_version_file.read()))

        return rows

    def notes(self, base: str | None) -> str:
        """Version table, changeset texts and grouped commits of the release in the working tree.

        Args:
            base: Last released ref; ``None`` for the first release.

        Returns:
            Markdown.
        """
        parts = [version_table(self.version_rows(base))]

        if highlights := self.highlights():
            parts.append(f"## What's new\n\n{highlights}")

        parts.append(f"## Changes\n\n{changes(self.commits(base))}")

        return "\n\n".join(parts)

    def verify(self, base: str) -> list[str]:
        """The release gate.

        Args:
            base: Ref of the last release.

        Returns:
            Problems; empty when ready.
        """
        try:
            head = self.version_file.read()
            released = self.version_at(base)
            npm_head = self.npm_version_file.read() if self.npm_version_file else None
        except ReleaseError as exc:
            return [str(exc)]

        problems: list[str] = []
        scheme = self.cfg.scheme

        if scheme.parse(head) <= scheme.parse(released):
            problems.append(f"version {head} is not greater than the version already on {base} ({released})")

        if not self.changelog.section(head):
            problems.append(f"{self.cfg.changelog} has no '## {head}' section")

        npm_released = self.npm_at(base)
        semver = scheme_for("semver")

        if npm_head and npm_released and semver.parse(npm_head) <= semver.parse(npm_released):
            problems.append(
                f"npm package version {npm_head} is not greater than the one already on {base} ({npm_released})"
            )

        left = [c.path.name for c in self.changesets.pending() if not c.empty] if self.cfg.changesets else []

        if left:
            problems.append("unconsumed changesets are still present: " + ", ".join(left))

        return problems

    def version_at(self, ref: str) -> str:
        """Read the version of another revision.

        Args:
            ref: Branch, tag or commit.

        Returns:
            The version.

        Raises:
            ReleaseError: If the file cannot be read there.
        """
        text = self.git.show(ref, self.cfg.version_file)

        if not text:
            raise ReleaseError(
                f"cannot read {self.cfg.version_file} on {ref} (does the branch exist and is it fetched?)"
            )

        return self.version_file.parse(text)

    def npm_at(self, ref: str) -> str | None:
        """Read the npm package version of another revision.

        Args:
            ref: Branch, tag or commit.

        Returns:
            The version, or ``None`` if the package did not exist there.
        """
        if self.npm_version_file is None:
            return None

        text = self.git.show(ref, self.cfg.version_file)

        try:
            return self.npm_version_file.parse(text) if text else None
        except ReleaseError:
            return None

    def check_pull_request(self, base: str, head: str = "HEAD") -> str | None:
        """Require a changeset for release-relevant changes.

        Args:
            base: Ref of the target branch.
            head: Ref of the pull request.

        Returns:
            The problem, or ``None``.
        """
        if any(is_changeset_path(name) for name in self.git.changed_files(base, head, added=True)):
            return None

        relevant = [
            name
            for name in self.git.changed_files(base, head)
            if not name.startswith(f"{CHANGESET_DIR}/") and any(fnmatch.fnmatch(name, g) for g in self.cfg.paths)
        ]

        if not relevant:
            return None

        shown = ", ".join(relevant[:_FILES_SHOWN]) + (" ..." if len(relevant) > _FILES_SHOWN else "")

        return (
            f"this change touches release-relevant files ({shown}) but adds no changeset. "
            "Run `octalfont release add` (or `octalfont release add --empty` if no release is needed)."
        )

    def previous_tag(self, version: str) -> str | None:
        """Find the release before a version.

        Args:
            version: Reference version.

        Returns:
            The highest lower tag, or ``None``.
        """
        scheme = self.cfg.scheme
        target = scheme.parse(version)
        lower = []

        for tag in self.git.tags(f"{self.cfg.tag_prefix}*"):
            try:
                found = scheme.parse(tag[len(self.cfg.tag_prefix) :])
            except ReleaseError:
                continue

            if found < target:
                lower.append((found, tag))

        return max(lower)[1] if lower else None
