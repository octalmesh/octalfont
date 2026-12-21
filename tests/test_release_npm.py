"""The npm package is versioned separately from the font."""

from __future__ import annotations

import json

import pytest

from conftest import FONT_YAML, change, git
from octalfont import release as r
from octalfont.release import pins

NPM_CONFIG = json.dumps(
    {
        "name": "demo-font",
        "title": "Demo",
        "scheme": "font",
        "npmPackage": "@demo/demo-font",
        "paths": ["sources/**"],
    }
)
YAML = FONT_YAML + "npm:\n  version: 0.0.0   # SemVer, bumped by releases\n  name: '@demo/demo-font'\n"


def font_repo(git_repo, version="0.001", npm="0.1.0"):
    root = git_repo(
        {
            "sources/font.yaml": YAML.format(v=version).replace("0.0.0   #", f"{npm}   #"),
            ".github/release.json": NPM_CONFIG + "\n",
        }
    )
    git(root, "branch", "release")

    return root


@pytest.mark.parametrize(
    "version,npm,message,expected",
    [
        ("0.001", "0.1.0", "fix: a", "0.1.1"),
        ("0.001", "0.1.0", "feat: a", "0.2.0"),
        ("0.001", "0.1.0", "feat!: a", "0.2.0"),
        ("1.004", "1.2.3", "feat!: a", "2.0.0"),
        ("0.009", "0.4.2", "fix: a\n\nRelease-As: 1.000", "1.0.0"),
    ],
)
def test_npm_version_follows_the_commits(git_repo, version, npm, message, expected):
    root = font_repo(git_repo, version, npm)
    change(root, message, "sources/a.svg")

    assert r.ReleaseService(root).next_npm_version("release") == expected


def test_apply_writes_both_versions_and_the_changelog_line(git_repo):
    root = font_repo(git_repo, "1.004", "1.2.3")
    change(root, "fix: spacing", "sources/a.svg")
    service = r.ReleaseService(root)

    assert service.apply_version("release") == "1.005"

    text = (root / "sources/font.yaml").read_text(encoding="utf-8")
    assert 'version: "1.005"' in text
    assert "version: 1.2.4   # SemVer, bumped by releases" in text
    assert "npm package: `@demo/demo-font@1.2.4`" in service.changelog.section("1.005")

    assert service.notes("release").startswith(
        "| | Previous | This release |\n|---|---|---|\n"
        "| Demo (font) | `1.004` | **`1.005`** |\n"
        "| `@demo/demo-font` | `1.2.3` | **`1.2.4`** |"
    )


# pins


WORKFLOW = "jobs:\n  a:\n    uses: octalmesh/octalfont/.github/workflows/reusable-font-ci.yaml@{ref}\n"
REQUIREMENTS = "octalfont[build,assets] @ git+https://github.com/octalmesh/octalfont@{ref}\n"


def pinned(tmp_path, workflow_ref, requirements_ref):
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / ".github/workflows/ci.yaml").write_text(
        "# uses: octalmesh/octalfont/.github/workflows/x.yaml@dev\n" + WORKFLOW.format(ref=workflow_ref),
        encoding="utf-8",
    )
    (tmp_path / "requirements.txt").write_text(REQUIREMENTS.format(ref=requirements_ref), encoding="utf-8")

    return tmp_path


def test_pins_accept_one_consistent_tag(tmp_path):
    assert pins.problems(pinned(tmp_path, "v0.5.0", "v0.5.0")) == []


def test_pins_reject_branches_and_mixed_tags(tmp_path):
    root = pinned(tmp_path / "a", "dev", "v0.5.0")

    assert any("ci.yaml:4 points at 'dev'" in p for p in pins.problems(root))

    root = pinned(tmp_path / "b", "v0.4.0", "v0.5.0")

    assert any("different versions" in p for p in pins.problems(root))

    pins.apply(root, "v0.4.0")  # rewrites requirements too

    assert pins.problems(root) == []


def test_apply_rewrites_everything_but_comments(tmp_path):
    root = pinned(tmp_path, "dev", "v0.1.0")

    assert sorted(pins.apply(root, "0.5.0")) == [".github/workflows/ci.yaml", "requirements.txt"]
    assert "x.yaml@dev" in (root / ".github/workflows/ci.yaml").read_text(encoding="utf-8")
    assert pins.problems(root) == []
    assert [p.ref for p in pins.find_pins(root)] == ["v0.5.0", "v0.5.0"]


def test_apply_refuses_a_branch(tmp_path):
    with pytest.raises(r.ReleaseError):
        pins.apply(pinned(tmp_path, "dev", "v0.1.0"), "dev")
