from __future__ import annotations

import pytest

from conftest import FONT_CONFIG, FONT_YAML, PYPROJECT, TOOL_CONFIG, change, commit_all, git
from octalfont import release as r
from octalfont.cli import main
from octalfont.release.changelog import section_of
from octalfont.release.commits import Commit, bump_level
from octalfont.release.notes import VersionRow, changes, version_table
from octalfont.release.version_file import VersionFile


def tool_repo(git_repo, version="0.1.0"):
    root = git_repo(
        {
            "pyproject.toml": PYPROJECT.format(v=version),
            ".changeset/config.json": TOOL_CONFIG,
            "src/demo.py": "x = 1\n",
        }
    )
    git(root, "branch", "release")

    return root


def add(root, bump, summary="Did a thing.", name="a"):
    front = f'"demo": {bump}\n' if bump else ""
    (root / ".changeset" / f"{name}.md").write_text(f"---\n{front}---\n\n{summary}\n", encoding="utf-8")
    commit_all(root, f"add {name}")


def font_repo(git_repo, version="0.001"):
    root = git_repo({"sources/font.yaml": FONT_YAML.format(v=version), ".github/release.json": FONT_CONFIG})
    git(root, "branch", "release")

    return root


# versions


@pytest.mark.parametrize(
    "current,bump,expected",
    [("0.0.0", "minor", "0.1.0"), ("0.1.4", "patch", "0.1.5"), ("1.9.9", "major", "2.0.0")],
)
def test_semver_bumps(current, bump, expected):
    assert r.scheme_for("semver").bump(current, bump) == expected


@pytest.mark.parametrize(
    "current,bump,expected", [("0.000", "major", "1.000"), ("1.009", "patch", "1.010"), ("1.012", "major", "2.000")]
)
def test_font_bumps(current, bump, expected):
    assert r.scheme_for("font").bump(current, bump) == expected


def test_font_minor_exhausted():
    with pytest.raises(r.ReleaseError):
        r.scheme_for("font").bump("1.999", "minor")


@pytest.mark.parametrize("text,scheme", [("1.0", "semver"), ("1.2.3", "font"), ("v1.0.0", "semver")])
def test_bad_versions_rejected(text, scheme):
    with pytest.raises(r.ReleaseError):
        r.scheme_for(scheme).parse(text)


def test_write_version_touches_only_project_table(tmp_path):
    (tmp_path / "pyproject.toml").write_text(PYPROJECT.format(v="1.0.0"), encoding="utf-8")
    cfg = r.ReleaseConfig(name="demo", version_file="pyproject.toml")
    VersionFile(tmp_path, cfg).write("1.0.1")
    text = (tmp_path / "pyproject.toml").read_text(encoding="utf-8")

    assert 'version = "1.0.1"' in text and 'version = "9.9.9"' in text


# commits


@pytest.mark.parametrize(
    "commits,level",
    [
        ([Commit("a", "fix: x"), Commit("b", "chore(deps): y")], "patch"),
        ([Commit("a", "fix: x"), Commit("b", "feat(cli): y")], "minor"),
        ([Commit("a", "feat!: x")], "major"),
        ([Commit("a", "fix: x", "BREAKING CHANGE: y")], "major"),
        ([Commit("a", "tidy things")], "patch"),
    ],
)
def test_bump_level(commits, level):
    assert bump_level(commits) == level


def test_notes_are_grouped_and_escaped():
    text = changes(
        [
            Commit("aaa", "feat(web): add <canvas> [ci-skip]"),
            Commit("bbb", "fix: bump @types/node"),
            Commit("ccc", "docs: readme"),
            Commit("ddd", "chore(deps): bump x"),
            Commit("eee", "free form"),
            Commit("fff", "chore(release): v1.0.0"),
        ]
    )

    assert "### New features\n\n- **web:** add &lt;canvas> (aaa)" in text
    assert "- bump `@types/node` (bbb)" in text
    assert "<summary><b>Documentation</b> (1)</summary>" in text
    assert "<summary><b>Dependencies</b> (1)</summary>" in text
    assert "### Other changes\n\n- free form (eee)" in text
    assert "fff" not in text


def test_version_table():
    text = version_table([VersionRow("demo", None, "0.001"), VersionRow("`pkg`", "0.1.0", "0.1.0")])

    assert "| demo | - | **`0.001`** |" in text
    assert "| `pkg` | `0.1.0` | unchanged |" in text


# releases


@pytest.mark.parametrize("bump,expected", [("patch", "0.1.1"), ("minor", "0.2.0"), ("major", "1.0.0")])
def test_tool_version_follows_the_changesets(git_repo, bump, expected):
    root = tool_repo(git_repo)
    add(root, bump)

    assert r.ReleaseService(root).next_version("release") == expected


def test_commits_alone_do_not_release_the_tool(git_repo):
    root = tool_repo(git_repo)
    change(root, "feat: a")
    add(root, None)
    service = r.ReleaseService(root)

    assert service.next_version("release") is None

    with pytest.raises(r.ReleaseError, match="nothing to release"):
        service.apply_version("release")


def test_docs_do_not_release_a_font(git_repo):
    root = font_repo(git_repo)
    change(root, "docs: a", "docs/a.md")

    assert r.ReleaseService(root).next_version("release") is None


def test_font_takes_one_minor_step_whatever_the_type(git_repo):
    root = font_repo(git_repo)
    change(root, "feat!: redraw", "sources/svg/a.svg")

    assert r.ReleaseService(root).next_version("release") == "0.002"


def test_release_as_works_without_a_file_change(git_repo):
    root = font_repo(git_repo)
    git(root, "commit", "-q", "--allow-empty", "-m", "chore: go stable\n\nRelease-As: 1.000")

    assert r.ReleaseService(root).next_version("release") == "1.000"


def test_release_as_must_move_forward(git_repo):
    root = font_repo(git_repo)
    change(root, "fix: a\n\nRelease-As: 0.001", "sources/a.svg")

    with pytest.raises(r.ReleaseError, match="not greater"):
        r.ReleaseService(root).next_version("release")


def test_apply_consumes_changesets_and_notes_show_them(git_repo):
    root = tool_repo(git_repo)
    add(root, "patch", "Fix a bug.", "a")
    add(root, "minor", "Add a feature.", "b")
    service = r.ReleaseService(root)

    assert len(service.verify("release")) == 3
    assert service.apply_version("release") == "0.2.0"
    commit_all(root, "chore(release): v0.2.0")

    text = section_of((root / "CHANGELOG.md").read_text(encoding="utf-8"), "0.2.0")
    assert "### Minor Changes" in text and "### Patch Changes" in text
    assert "## What's new\n\n- Add a feature.\n- Fix a bug." in service.notes("release")
    assert service.verify("release") == []


def test_check_pr_requires_a_changeset(git_repo):
    root = tool_repo(git_repo)
    change(root, "feat: a")
    service = r.ReleaseService(root)

    assert "adds no changeset" in (service.check_pull_request("release") or "")

    add(root, None)

    assert service.check_pull_request("release") is None


def test_previous_tag_is_numeric(git_repo):
    root = tool_repo(git_repo)

    for tag in ("v0.9.0", "v0.10.0", "v1.0.0"):
        git(root, "tag", tag)

    assert r.ReleaseService(root).previous_tag("1.0.0") == "v0.10.0"


def test_cli_add_next_and_notes(git_repo, capsys):
    root = tool_repo(git_repo)

    assert main(["-C", str(root), "release", "add", "--bump", "minor", "-m", "Shiny.", "--name", "shiny"]) == 0
    capsys.readouterr()
    assert main(["-C", str(root), "release", "next"]) == 0
    assert capsys.readouterr().out.strip() == "0.2.0"

    assert main(["-C", str(root), "release", "notes", "--base", ""]) == 0
    assert "| demo | - | **`0.1.0`** |" in capsys.readouterr().out
