"""The npm package is versioned separately from the font."""

from __future__ import annotations

import json

import pytest

from conftest import FONT_YAML, commit_all
from octalfont import release as r
from octalfont.cli import main
from octalfont.release import pins

NPM_CONFIG = json.dumps(
    {"name": "demo-font", "scheme": "font", "npmPackage": "@demo/demo-font", "paths": ["sources/**"]}
)
YAML = FONT_YAML + "npm:\n  version: 0.0.0   # SemVer, bumped by releases\n  name: '@demo/demo-font'\n"


def font_repo(git_repo, version="0.000", npm="0.0.0"):
    return git_repo(
        {
            "sources/font.yaml": YAML.format(v=version).replace("0.0.0   #", f"{npm}   #"),
            ".changeset/config.json": NPM_CONFIG + "\n",
            ".changeset/README.md": "# Changesets\n",
        }
    )


def changeset(root, name, *lines, body="Did a thing."):
    text = "---\n" + "".join(f'"{k}": {v}\n' for k, v in lines) + "---\n\n" + body + "\n"
    (root / ".changeset" / f"{name}.md").write_text(text, encoding="utf-8")


def test_npm_follows_the_font_level_by_default(git_repo):
    root = font_repo(git_repo)
    changeset(root, "a", ("demo-font", "minor"))
    service = r.ReleaseService(root)

    assert service.next_version() == "0.001"
    assert service.next_npm_version() == "0.1.0"


def test_explicit_npm_level_wins(git_repo):
    root = font_repo(git_repo, version="1.004", npm="1.2.3")
    changeset(root, "a", ("demo-font", "minor"), ("@demo/demo-font", "patch"))
    service = r.ReleaseService(root)

    assert service.next_version() == "1.005"
    assert service.next_npm_version() == "1.2.4"


def test_strongest_npm_level_of_all_changesets(git_repo):
    root = font_repo(git_repo, version="1.004", npm="1.2.3")
    changeset(root, "a", ("demo-font", "minor"), ("@demo/demo-font", "patch"))
    changeset(root, "b", ("demo-font", "minor"), ("@demo/demo-font", "major"))

    assert r.ReleaseService(root).next_npm_version() == "2.0.0"


def test_package_only_changeset_is_rejected(git_repo):
    root = font_repo(git_repo)
    changeset(root, "a", ("@demo/demo-font", "minor"))

    with pytest.raises(r.ReleaseError, match="list 'demo-font' too"):
        r.ReleaseService(root).next_version()


def test_apply_writes_both_versions_and_the_changelog_line(git_repo):
    root = font_repo(git_repo, version="1.004", npm="1.2.3")
    changeset(root, "a", ("demo-font", "minor"), ("@demo/demo-font", "patch"))
    service = r.ReleaseService(root)

    assert service.apply_version() == "1.005"

    text = (root / "sources/font.yaml").read_text(encoding="utf-8")
    assert 'version: "1.005"' in text
    assert "version: 1.2.4   # SemVer, bumped by releases" in text
    assert "npm package: `@demo/demo-font@1.2.4`" in service.changelog.section("1.005")


def test_npm_without_a_package_in_the_config_is_an_error(git_repo):
    root = git_repo(
        {
            "sources/font.yaml": FONT_YAML.format(v="0.000"),
            ".changeset/config.json": '{"name": "demo-font", "scheme": "font"}\n',
        }
    )

    with pytest.raises(r.ReleaseError, match="no npm package"):
        r.ReleaseService(root).changesets.add("minor", "x", npm_bump="patch")


def test_verify_requires_the_package_to_move_forward(git_repo):
    root = font_repo(git_repo)
    base = "HEAD"
    changeset(root, "a", ("demo-font", "minor"))
    service = r.ReleaseService(root)
    service.apply_version()
    commit_all(root, "version")

    # the font moved and so did the package
    assert service.verify("HEAD~1") == []

    # the font moved but the package did not
    text = (root / "sources/font.yaml").read_text(encoding="utf-8")
    (root / "sources/font.yaml").write_text(text.replace("version: 0.1.0", "version: 0.0.0"), encoding="utf-8")

    assert any("npm package version" in p for p in service.verify("HEAD~1"))
    assert base


def test_cli_reports_the_package_version(git_repo, capsys):
    root = font_repo(git_repo)
    changeset(root, "a", ("demo-font", "major"))

    assert main(["--plain", "-C", str(root), "release", "next", "--npm"]) == 0
    assert capsys.readouterr().out.strip() == "1.0.0"
    assert main(["--plain", "-C", str(root), "release", "current", "--npm"]) == 0
    assert capsys.readouterr().out.strip() == "0.0.0"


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
