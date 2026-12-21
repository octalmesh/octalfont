"""Release configuration.

``.changeset/config.json``: the version comes from changesets (the tool).
``.github/release.json``: the version comes from the commits (the fonts).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from ..errors import ReleaseError
from .versions import SCHEMES, VersionScheme, scheme_for

CHANGESET_DIR = ".changeset"
CONFIG_NAME = "config.json"
COMMITS_CONFIG = ".github/release.json"


@dataclass
class ReleaseConfig:
    """How a repository is released.

    Attributes:
        name: Changelog heading.
        title: Name shown in the version table and release notes; ``name`` by default.
        scheme_name: ``semver`` or ``font``.
        version_file: File holding the version.
        base_branch: Branch pull requests target.
        release_branch: Branch of released code.
        tag_prefix: Prefix of release tags.
        changelog: Changelog file.
        paths: Globs whose changes need a changeset, or make a release due without changesets.
        changesets: Whether changesets decide the release.
        npm_package: Name of the npm package versioned separately from the font
            (its version is ``npm.version`` in ``font.yaml``); ``None`` if there is none.
    """

    name: str
    title: str = ""
    scheme_name: str = "semver"
    version_file: str = "pyproject.toml"
    base_branch: str = "dev"
    release_branch: str = "release"
    tag_prefix: str = "v"
    changelog: str = "CHANGELOG.md"
    paths: list[str] = field(default_factory=list)
    npm_package: str | None = None
    changesets: bool = False

    @property
    def scheme(self) -> VersionScheme:
        """The version scheme."""
        return scheme_for(self.scheme_name)

    @classmethod
    def load(cls, root: Path) -> ReleaseConfig:
        """Read the configuration of a repository.

        Args:
            root: Repository root.

        Returns:
            The configuration.

        Raises:
            ReleaseError: If it is missing or invalid.
        """
        changesets = (root / CHANGESET_DIR / CONFIG_NAME).is_file()
        where = f"{CHANGESET_DIR}/{CONFIG_NAME}" if changesets else COMMITS_CONFIG
        path = root / where

        if not path.is_file():
            raise ReleaseError(f"neither {CHANGESET_DIR}/{CONFIG_NAME} nor {COMMITS_CONFIG} found in {root}")

        data = json.loads(path.read_text(encoding="utf-8"))

        if "name" not in data:
            raise ReleaseError(f"{where}: missing required key 'name'")

        scheme = data.get("scheme", "semver")

        if scheme not in SCHEMES:
            raise ReleaseError(f"{where}: scheme must be 'semver' or 'font'")

        keys = {
            "version_file": "versionFile",
            "base_branch": "baseBranch",
            "release_branch": "releaseBranch",
            "tag_prefix": "tagPrefix",
            "changelog": "changelog",
        }
        values = {attribute: data[key] for attribute, key in keys.items() if key in data}
        values.setdefault("version_file", scheme_for(scheme).default_version_file)

        npm_package = data.get("npmPackage")

        if npm_package is not None and scheme != "font":
            raise ReleaseError(f"{where}: 'npmPackage' only makes sense with the 'font' scheme")

        return cls(
            name=data["name"],
            title=data.get("title") or data["name"],
            scheme_name=scheme,
            paths=list(data.get("paths", [])),
            npm_package=npm_package,
            changesets=changesets,
            **values,
        )
