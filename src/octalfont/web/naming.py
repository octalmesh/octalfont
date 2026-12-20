"""Names and versions of the npm package."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from ..config import FontConfig
from ..errors import WebError

_NPM_NAME = re.compile(r"^(@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*$")
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def slug(cfg: FontConfig) -> str:
    """Turn the family name into a slug: ``Octal Titan`` -> ``octal-titan``.

    Args:
        cfg: Family configuration.

    Returns:
        The slug.
    """
    return re.sub(r"[^a-z0-9]+", "-", cfg.family.lower()).strip("-")


def package_name(cfg: FontConfig) -> str:
    """Name the package ``@<repository owner>/<slug>`` unless ``npm.name`` says otherwise.

    Args:
        cfg: Family configuration.

    Returns:
        The npm package name.

    Raises:
        WebError: If the result is not a valid npm name.
    """
    name = cfg.npm.get("name")

    if not name:
        owner = urlparse(cfg.repository).path.strip("/").split("/")[0].lower()
        name = f"@{owner}/{slug(cfg)}" if owner else slug(cfg)

    if not _NPM_NAME.match(name):
        raise WebError(f"'{name}' is not a valid npm package name")

    return name


def npm_version(font_version: str) -> str:
    """Map a Google Fonts version to SemVer: ``1.001`` -> ``1.1.0``.

    Args:
        font_version: ``MAJOR.MINOR`` version of the font.

    Returns:
        ``MAJOR.MINOR.0``.
    """
    major, minor = font_version.split(".")

    return f"{int(major)}.{int(minor)}.0"


def package_version(cfg: FontConfig) -> str:
    """The version of the npm package.

    The package is versioned separately from the font: ``npm.version`` in ``font.yaml`` holds a SemVer
    version that releases bump on their own. Repositories without it keep the older mapping of the
    font version (``1.001`` -> ``1.1.0``).

    Args:
        cfg: Family configuration.

    Returns:
        The SemVer version.

    Raises:
        WebError: If ``npm.version`` is not ``X.Y.Z``.
    """
    explicit = cfg.npm.get("version")

    if explicit is None:
        return npm_version(cfg.version)

    version = str(explicit)

    if not _SEMVER.match(version):
        raise WebError(f"npm.version must look like 1.2.3, got '{version}'")

    return version
