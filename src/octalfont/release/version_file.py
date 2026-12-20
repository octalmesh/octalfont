"""Read and write the version inside ``pyproject.toml`` or ``font.yaml``."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from ..errors import ReleaseError
from .config import ReleaseConfig
from .versions import scheme_for

# first `version = "..."` inside the [project] table; never reads on into the next table
_TOML = re.compile(r'(?ms)(^\[project\][ \t\r]*$(?:(?!^\[).)*?^version\s*=\s*")([^"]+)(")')
_YAML = re.compile(r'(?m)(^version:\s*["\']?)([^"\'\s#]+)(["\']?)')


class VersionFile:
    """The file that stores the current version."""

    def __init__(self, root: Path, cfg: ReleaseConfig) -> None:
        """Create a handle.

        Args:
            root: Repository root.
            cfg: Release configuration.
        """
        self.name = cfg.version_file
        self.path = root / cfg.version_file
        self.scheme = cfg.scheme
        self.pattern = _TOML if cfg.version_file.endswith(".toml") else _YAML

    def parse(self, text: str) -> str:
        """Extract the version from file content.

        Args:
            text: Content of the file.

        Returns:
            The version string.

        Raises:
            ReleaseError: If there is none.
        """
        match = self.pattern.search(text)

        if not match:
            raise ReleaseError(f"no version found in {self.name}")

        return match.group(2)

    def read(self) -> str:
        """Read and validate the version.

        Returns:
            The version string.
        """
        if not self.path.is_file():
            raise ReleaseError(f"{self.name} not found")

        version = self.parse(self.path.read_text(encoding="utf-8"))
        self.scheme.parse(version)

        return version

    def write(self, version: str) -> None:
        """Replace the version, leaving the rest of the file untouched.

        Args:
            version: New version.
        """
        # Bytes, so CRLF files keep their line endings
        text = self.path.read_bytes().decode("utf-8")
        new, count = self.pattern.subn(lambda m: m.group(1) + version + m.group(3), text, count=1)

        if count != 1:
            raise ReleaseError(f"no version found in {self.name}")

        self.path.write_bytes(new.encode("utf-8"))


# `version:` directly below the top-level `npm:` key of font.yaml
_NPM_YAML = re.compile(
    r"(?m)(^npm:[ \t]*\r?\n"
    r"(?:\r?\n|[ \t]+(?:[^ \t\r\n][^\r\n]*)?\r?\n)*?"
    r'[ \t]+version:[ \t]*["\']?)([^"\'\s#]+)(["\']?)'
)


class PackageVersionFile:
    """The version of the npm package, kept as ``npm.version`` in ``font.yaml``.

    The package is versioned with SemVer, separately from the font.
    """

    def __init__(self, root: Path, cfg: ReleaseConfig) -> None:
        """Create a handle.

        Args:
            root: Repository root.
            cfg: Release configuration.
        """
        self.name = f"{cfg.version_file} (npm.version)"
        self.path = root / cfg.version_file
        self.scheme = scheme_for("semver")

    def parse(self, text: str) -> str:
        """Extract the package version from file content.

        Args:
            text: Content of ``font.yaml``.

        Returns:
            The version string.

        Raises:
            ReleaseError: If there is none or it is not ``X.Y.Z``.
        """
        data = yaml.safe_load(text) or {}
        npm = data.get("npm") if isinstance(data, dict) else None
        version = npm.get("version") if isinstance(npm, dict) else None

        if version is None:
            raise ReleaseError(f"no npm.version found in {self.name}")

        self.scheme.parse(str(version))

        return str(version)

    def read(self) -> str:
        """Read and validate the version.

        Returns:
            The version string.
        """
        if not self.path.is_file():
            raise ReleaseError(f"{self.path.name} not found")

        return self.parse(self.path.read_text(encoding="utf-8"))

    def write(self, version: str) -> None:
        """Replace the version, leaving the rest of the file untouched.

        Args:
            version: New version.
        """
        text = self.path.read_bytes().decode("utf-8")
        new, count = _NPM_YAML.subn(lambda m: m.group(1) + version + m.group(3), text, count=1)

        if count != 1 or self.parse(new) != version:
            raise ReleaseError(f"no npm.version found in {self.name}")

        self.path.write_bytes(new.encode("utf-8"))
