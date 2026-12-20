"""Release operations of one repository."""

from __future__ import annotations

import fnmatch
from pathlib import Path

from ..errors import ReleaseError
from .changelog import Changelog, render_section
from .changesets import ChangesetStore, highest_bump, highest_npm_bump, is_changeset_path
from .config import CHANGESET_DIR, ReleaseConfig
from .git import Git
from .version_file import PackageVersionFile, VersionFile
from .versions import NO_BUMP, scheme_for

# Changed files named in the "needs a changeset" message
_FILES_SHOWN = 5


class ReleaseService:
    """Ties together changesets, the version file, the changelog and git."""

    def __init__(self, root: Path, cfg: ReleaseConfig | None = None) -> None:
        """Create the service.

        Args:
            root: Repository root.
            cfg: Configuration; read from the repository by default.
        """
        self.root = root
        self.cfg = cfg or ReleaseConfig.load(root)
        self.changesets = ChangesetStore(root, self.cfg)
        self.version_file = VersionFile(root, self.cfg)
        self.npm_version_file = PackageVersionFile(root, self.cfg) if self.cfg.npm_package else None
        self.changelog = Changelog(root / self.cfg.changelog, self.cfg.name)
        self.git = Git(root)

    def next_version(self) -> str | None:
        """Preview the next release.

        Returns:
            The version, or ``None`` if nothing is releasable.
        """
        bump = highest_bump(self.changesets.pending())

        if bump == NO_BUMP:
            return None

        return self.cfg.scheme.bump(self.version_file.read(), bump)

    def next_npm_version(self) -> str | None:
        """Preview the next version of the npm package.

        The package never reuses a version, so every font release bumps it. Without an explicit
        level in a changeset it moves by the same level as the font.

        Returns:
            The version, or ``None`` if there is no npm package or nothing is releasable.
        """
        if self.npm_version_file is None:
            return None

        pending = self.changesets.pending()
        bump = highest_bump(pending)

        if bump == NO_BUMP:
            return None

        explicit = highest_npm_bump(pending)

        return scheme_for("semver").bump(self.npm_version_file.read(), explicit if explicit != NO_BUMP else bump)

    def apply_version(self, dry_run: bool = False) -> str:
        """Consume the changesets: bump the version and update the changelog.

        Args:
            dry_run: Only compute the version.

        Returns:
            The new version.

        Raises:
            ReleaseError: If there is nothing to release.
        """
        pending = self.changesets.pending()
        version = self.next_version()

        if version is None:
            raise ReleaseError("no releasable changesets: add one with `octalfont release add`")

        if dry_run:
            return version

        npm_version = self.next_npm_version()
        npm = (self.cfg.npm_package, npm_version) if self.cfg.npm_package and npm_version else None
        section = render_section(version, [c for c in pending if not c.empty], self.git, npm)
        self.version_file.write(version)

        if npm_version and self.npm_version_file:
            self.npm_version_file.write(npm_version)

        self.changelog.prepend(section)

        for changeset in pending:  # empty changesets are consumed too
            changeset.path.unlink()

        return version

    def verify(self, base: str) -> list[str]:
        """The release gate.

        Args:
            base: Ref of the last release.

        Returns:
            Problems; empty when ready.
        """
        try:
            head = self.version_file.read()
            released = self._version_at(base)
        except ReleaseError as exc:
            return [str(exc)]

        problems: list[str] = []
        scheme = self.cfg.scheme

        if scheme.parse(head) <= scheme.parse(released):
            problems.append(f"version {head} is not greater than the version already on {base} ({released})")

        if not self.changelog.section(head):
            problems.append(f"{self.cfg.changelog} has no '## {head}' section")

        problems += self._verify_npm(base)
        left = [c.path.name for c in self.changesets.pending() if not c.empty]

        if left:
            problems.append("unconsumed changesets are still present: " + ", ".join(left))

        return problems

    def _verify_npm(self, base: str) -> list[str]:
        """The npm package must move forward whenever the font does."""
        if self.npm_version_file is None:
            return []

        try:
            head = self.npm_version_file.read()
        except ReleaseError as exc:
            return [str(exc)]

        text = self.git.show(base, self.cfg.version_file)

        try:
            released = self.npm_version_file.parse(text) if text else None
        except ReleaseError:
            return []  # the package did not exist on the last release yet

        scheme = scheme_for("semver")

        if released is not None and scheme.parse(head) <= scheme.parse(released):
            return [f"npm package version {head} is not greater than the one already on {base} ({released})"]

        return []

    def _version_at(self, ref: str) -> str:
        text = self.git.show(ref, self.cfg.version_file)

        if not text:
            raise ReleaseError(
                f"cannot read {self.cfg.version_file} on {ref} (does the branch exist and is it fetched?)"
            )

        return self.version_file.parse(text)

    def check_pull_request(self, base: str, head: str = "HEAD") -> str | None:
        """Require a changeset for release-relevant changes.

        Args:
            base: Ref of the target branch.
            head: Ref of the pull request.

        Returns:
            The problem, or ``None``.
        """
        changes = self.git.changed_files(base, head)

        if any(status == "A" and is_changeset_path(name) for status, name in changes):
            return None

        relevant = [
            name
            for _, name in changes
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
