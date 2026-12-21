"""Versioning and release gates (``octalfont release ...``).

The same flow is used by this repository and by every font repository:

* this repository takes its version from changesets, the font repositories from the commits;
* release notes list the commits since the ``release`` branch;
* ``release version`` bumps the version file and prepends a section to ``CHANGELOG.md``;
* ``release verify`` is the release gate: the version must have moved forward and be documented;
* ``release check`` tells a pull request that it needs a changeset.

Configuration: see ``release/config.py``.
"""

from ..errors import ReleaseError
from .changesets import Changeset, ChangesetStore
from .commits import Commit
from .config import ReleaseConfig
from .service import ReleaseService
from .versions import FontScheme, SemverScheme, VersionScheme, scheme_for

__all__ = [
    "Changeset",
    "ChangesetStore",
    "Commit",
    "FontScheme",
    "ReleaseConfig",
    "ReleaseError",
    "ReleaseService",
    "SemverScheme",
    "VersionScheme",
    "scheme_for",
]
