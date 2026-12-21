<!--suppress HtmlDeprecatedAttribute, HtmlUnknownTarget -->
<h1 id="title" align="center">Releasing</h1>

<div align="center">
  <h6>
    <a rel="noopener noreferrer" href="../README.md">Readme</a>
    ·
    <a rel="noopener noreferrer" href="CODE_OF_CONDUCT.md">Code of Conduct</a>
    ·
    <a rel="noopener noreferrer" href="CONTRIBUTING.md">Contributing</a>
    ·
    <a rel="noopener noreferrer" href="SECURITY.md">Security Policy</a>
    ·
    <a rel="noopener noreferrer" href="SUPPORT.md">Support</a>
    ·
    <a rel="noopener noreferrer" href="ACCESSIBILITY.md">Accessibility</a>
    ·
    <a rel="noopener noreferrer" href="../LICENSE.md">License</a>
  </h6>
</div>

OctalFont takes its version from **changesets**, a font repository from its
**commit messages**. A bot keeps a
draft **release pull request**, merging it drafts a GitHub Release, and a click
on **Publish** distributes it. You never edit versions, changelogs or tags.

<div align="center">
  <h2 id="how-a-release-happens">How a release happens</h2>
</div>

```mermaid
flowchart TD
    A["Changesets (tool)<br/>commits (fonts)"] -->|merge| B["dev"]
    B -->|"Releasing: Release PR"| C["Draft PR: release-candidate to release<br/>version + CHANGELOG"]
    C -->|"merge commit"| D["release"]
    D -->|"Releasing: Post-Release"| E["Tag + draft GitHub Release"]
    D -->|"Releasing: Post-Release"| F["release merged back into dev"]
    E -->|"Publish"| G["Releasing: Publish"]

  classDef stage  filter:none, fill:#39363f1e, stroke:#3d444d, rx:16, ry:16

  class A,B,C,D,E,F,G stage
```

| Branch              | Role                                                         |
|---------------------|--------------------------------------------------------------|
| `dev`               | All pull requests target it.                                 |
| `release-candidate` | Owned by the bot, rebuilt on every push to `dev`.            |
| `release`           | The last shipped state; only the release PR merges into it.  |

<div align="center">
  <h2 id="versions">Versions</h2>
</div>

**Tool (`X.Y.Z`).** Add a changeset with `octalfont release add`; the highest
level among the pending ones wins (`patch`, `minor`, `major`). Without one there
is no release. `CI: Quality` asks for a changeset when a file in `paths` of
`.changeset/config.json` changes; `release add --empty` says none is needed.

**Fonts (`MAJOR.MINOR` and an npm package `X.Y.Z`).** No changesets. A release is
due when a file in `paths` of `.github/release.json` changed since `release`.
The font takes one minor step, and the npm package follows the commit types:

| Commits since the last release | npm package   |
|--------------------------------|---------------|
| anything else                  | patch         |
| `feat`                         | minor         |
| `!` or `BREAKING CHANGE:`      | major (minor below `1.0.0`) |

A new font major is a decision, so ask for it in a commit footer. The npm package
gets a new major with it:

```sh
git commit --allow-empty -m "chore: first stable release" -m "Release-As: 1.000"
```

<div align="center">
  <h2 id="release-notes">Release notes</h2>
</div>

The pull request and the GitHub Release list the commits since the previous
release: `feat` under *New features*, `fix` under
*Bug fixes*, `perf` under *Performance*; `docs`, maintenance and dependency
commits are folded, free-form subjects go under *Other changes*. The tool adds
its changeset texts as *What's new*.

<div align="center">
  <h2 id="what-a-release-contains">What a release contains</h2>
</div>

| Repository | GitHub Release assets                                   | Registry                          |
|------------|---------------------------------------------------------|-----------------------------------|
| tool       | wheel, sdist                                            | optional PyPI (`PUBLISH_PYPI`)    |
| font       | `<Family>-vX.YYY.zip`, `<Family>-*.ttf` `.otf` `.woff2` | GitHub Packages, npm (opt-in)     |

- The zip holds `fonts/`, the licence files and `README.md`.
- npm needs the variable `PUBLISH_NPM=true` (`NPM_TOKEN` or trusted publishing).
  GitHub Packages is on unless `PUBLISH_GITHUB_PACKAGES=false`.
- GitHub shows a SHA-256 for every asset, and each one has a build-provenance
  attestation (`gh attestation verify <file> --repo <owner>/<repo>`).
- The Font Bakery report is in the summary of the publish run.
- A `0.x` font release is a GitHub *pre-release*.

**Rehearsal:** *Actions → Releasing: Publish → Run workflow* with a branch and
*dry_run* on builds everything and publishes nothing.

<div align="center">
  <h2 id="updating-the-tool-in-a-font-repository">Updating the tool in a font repository</h2>
</div>

Publishing a tool release runs *Releasing: Bump Fonts*: it opens one pull
request into `dev` of every font repository that moves `requirements.txt` and the
workflow references to the new tag (`octalfont pin vX.Y.Z`). *Run workflow* with
a tag does the same by hand.
`octalfont pin --check` (CI and Publish) rejects branches and mixed versions.

<div align="center">
  <h2 id="pull-requests-and-the-project-board">Pull requests and the project board</h2>
</div>

### Pull request titles

Titles follow `type(scope): summary`, for example
`feat(titan): add Cyrillic Plus glyphs`. Release notes are built from
**commit messages**, not from these titles. The release pull request is
named by the bot: `release: OctalFont v0.1.0`.

| Type                                                        | Label         | Release notes section | Default priority |
|-------------------------------------------------------------|---------------|-----------------------|------------------|
| `feat`                                                      | Suggestion    | New features          | Medium           |
| `fix`                                                       | Bug           | Bug fixes             | High             |
| `docs`                                                      | Documentation | Documentation         | Low              |
| `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore` | Maintenance   | Maintenance           | Low              |
| `chore(deps)`                                               | Dependencies  | Dependencies          | Low              |
| `release`                                                   | Release       | -                     | High             |

The **PR Title** check of `Project: Sync` fails on any other format. Bots are
exempt. Skip tags (`[ci-skip]`, ...) may still be appended to the summary.

### What `Project: Sync` does

It adds every pull request to the GitHub project and keeps the fields in step.
Issues closed by a pull request (`Closes #123` in its description) follow its
Status.

| Event                                    | Status        |
|------------------------------------------|---------------|
| pull request opened or reopened          | `In Progress` |
| pull request merged into `dev`           | `Staging`     |
| GitHub Release published (the PRs in it) | `Released`    |

`Backlog` and `To-Do` are set by hand. A pull request closed without merging is
left alone (use the project's *Auto-archive* workflow for those).

- **Size** is recomputed on every update from the changed lines: up to 50 is
  `Size: Small`, up to 300 `Size: Medium`, more `Size: Large`. `CHANGELOG.md`,
  changesets, lock files and `*.ufo/` are not counted.
- **Priority** gets a default from the type (table above) only while the field
  is empty, so a value you set by hand is never overwritten.
- **Labels** come from the title type; changing the type in the title swaps the
  label.

### Dependabot

Pull requests into `dev` that only contain semver **patch** updates (checked
per dependency, also for groups) get auto-merge enabled and merge once the
required checks pass. Minor and major updates wait for a human, and so do
updates of the `octalmesh/octalfont` workflow reference itself (input
`exclude-dependencies`): in a font repository it must move together with the
`octalfont` pin. They need no changeset.

<div align="center">
  <h2 id="commands">Commands</h2>
</div>

```sh
octalfont release add [--bump L -m "text"]     # (tool) write a changeset
octalfont release status                       # next version and what it carries
octalfont release next [--npm]                 # next version only
octalfont release current [--npm]              # version in the file
octalfont release notes [--base REF]           # preview the notes
octalfont release check --base origin/dev      # (tool) is a changeset missing?
octalfont release version                      # (automation) bump and write CHANGELOG.md
octalfont release verify                       # (automation) release gate
```

<div align="center">
  <h2 id="troubleshooting">Troubleshooting</h2>
</div>

| Symptom                                    | Fix                                                                               |
|--------------------------------------------|-----------------------------------------------------------------------------------|
| No release PR appears                      | No changeset or change in `paths`; see `octalfont release status`                 |
| Branch `release` does not exist            | `git push origin dev:release`                                                     |
| `release` has commits that are not on `dev`| Merge `release` into `dev`                                                        |
| *Version Gate*: not greater                | Do not bump by hand; re-run *Releasing: Release PR*                               |
| Checks do not run on the release PR        | Check `BOT_CLIENT_ID` and `BOT_PRIVATE_KEY`                                       |
| *Sync Dev* cannot push                     | Add the App to the bypass list of `dev`                                           |
| *Publish*: does not match the version      | Delete the draft and the tag, re-run *Post-Release*                               |
| Generated sources are stale                | Run `octalfont sources` and commit `sources/`                                     |

<h6 align="center">
  Small releases, verified behavior, boring rollbacks.
</h6>
