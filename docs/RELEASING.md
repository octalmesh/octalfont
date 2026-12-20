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

This document describes how OctalFont and the font repositories are versioned
and released. The flow is the same everywhere: **changesets** decide the version,
a bot-maintained **release pull request** ships it, and a deliberate click on
**Publish** distributes it.

> [!NOTE]
> Everything is automated by the `octal-automation` GitHub App. You write a
> changeset and merge pull requests; you never edit versions, changelogs or tags
> by hand.

<div align="center">
  <h2 id="overview">Overview</h2>
</div>

|                  | OctalFont (the tool)             | Font repositories                                                                    |
|------------------|----------------------------------|--------------------------------------------------------------------------------------|
| Version scheme   | SemVer `X.Y.Z`                   | `MAJOR.MINOR` with a three-digit minor, `1.001`                                      |
| Version lives in | `../pyproject.toml`              | `sources/font.yaml`                                                                  |
| Tag              | `v0.1.0`                         | `v1.001`                                                                             |
| Bump levels      | `patch`, `minor`, `major`        | `minor` (`patch` is an alias), `major`                                               |
| Package version  | (the wheel has the tool version) | npm package: SemVer `X.Y.Z`, `npm.version` in `sources/font.yaml`, bumped separately |
| Release asset    | wheel + sdist                    | `<Family>-v1.001.zip`, the plain font files, the npm tarball, a QA report, checksums |
| Registry         | git tag, optional PyPI           | GitHub Packages and npm: `@octalmesh/octal-titan`                                    |
| Changelog        | `../CHANGELOG.md`                | `../CHANGELOG.md`                                                                    |

Branches:

| Branch              | Role                                                                  |
|---------------------|-----------------------------------------------------------------------|
| `dev`               | Integration branch. All pull requests target it.                      |
| `release-candidate` | Bot-owned, rebuilt on every push to `dev`. Never push to it.          |
| `release`           | The last shipped state. Only the release pull request merges into it. |

<div align="center">
  <h2 id="how-a-release-happens">How a release happens</h2>
</div>

```mermaid
flowchart TD
    A["Pull request with a changeset"] -->|merge| B["dev"]
    B -->|"Releasing: Release PR"| C["Draft PR: release-candidate to release<br/>version bump + CHANGELOG"]
    C -->|"Ready for review, green checks,<br/>merge commit"| D["release"]
    D -->|"Releasing: Post-Release"| E["Tag vX.Y.Z + draft GitHub Release"]
    D -->|"Releasing: Post-Release"| F["release merged back into dev"]
    E -->|"Maintainer clicks Publish"| G["Releasing: Publish"]
    G --> H["Assets attached + build provenance attested"]

  classDef stage  filter:none, fill:#39363f1e, stroke:#3d444d, rx:16, ry:16

  class A,B,C,D,E,F,G,H stage
```

### Which bump?

The highest level among the pending changesets wins.

| Level   | Tool                                                          | Font                                     |
|---------|---------------------------------------------------------------|------------------------------------------|
| `patch` | bug fix, internal change                                      | same as `minor`                          |
| `minor` | new command, option or check; backwards compatible            | fixes, spacing, kerning, small additions |
| `major` | breaking change (renamed command, changed `font.yaml` format) | redesign, new glyph set, new axis        |

`0.x` follows the same rules: `major` from `0.4.2` gives `1.0.0`.

<div align="center">
  <h2 id="workflows">Workflows</h2>
</div>

| Workflow                                             | Trigger                                        | Result                                                                                    |
|------------------------------------------------------|------------------------------------------------|-------------------------------------------------------------------------------------------|
| `CI: Test`, `CI: Build`, `CI: Quality`, `CI: CodeQL` | push and pull request to `dev` / `release`     | checks (tool repository)                                                                  |
| `CI: Build`                                          | push and pull request to `dev` / `release`     | sources fresh, `octalfont check`, build, Font Bakery, changeset check (font repositories) |
| `Releasing: Release PR`                              | push to `dev`                                  | draft release pull request, rebuilt                                                       |
| `Releasing: Readiness`                               | pull request into `release`                    | version moved forward, changelog present, no changeset left                               |
| `Releasing: Post-Release`                            | push to `release`                              | tag, draft GitHub Release, sync into `dev`                                                |
| `Releasing: Publish`                                 | GitHub Release published                       | build, attest, attach assets; fonts: npm package, optional npm publish                    |
| `Releasing: Checklist`                               | CI workflow finished, release PR ready / draft | ticks or unticks the "Before merging" boxes of the release PR                             |
| `Project: Sync`                                      | pull request events; GitHub Release published  | labels, project fields and Status of pull requests and issues; `Released` on publish      |
| `Dependabot: Auto-merge`                             | Dependabot pull request into `dev`             | auto-merge for patch-only updates                                                         |

The logic of the release workflows lives once, in OctalFont. Font repositories
contain only thin callers that pin a tag of this repository.

Skip tags work in commit messages and pull request titles: `[ci-skip]` skips
every CI workflow, `[test-skip]`, `[build-skip]`, `[quality-skip]` and
`[ql-skip]` skip one. Release workflows ignore them.

<div align="center">
  <h2 id="pull-requests-and-the-project-board">Pull requests and the project board</h2>
</div>

### Pull request titles

Titles follow `type(scope): summary`, for example
`feat(titan): add Cyrillic Plus glyphs`. They become the lines of the generated
release notes, so write them as a changelog entry. The release pull request is
named by the bot: `release: OctalFont v0.1.0`.

| Type                                                        | Label         | Release notes section | Default priority |
|-------------------------------------------------------------|---------------|-----------------------|------------------|
| `feat`                                                      | Suggestion    | New features          | Medium           |
| `fix`                                                       | Bug           | Bug fixes             | High             |
| `docs`                                                      | Documentation | Documentation         | Low              |
| `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore` | Maintenance   | Maintenance           | Low              |
| `chore(deps)`                                               | Dependencies  | Dependencies          | Low              |
| `release`                                                   | Release       | excluded              | High             |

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
  `Size: Small`, up to 300 `Size: Medium`, more `Size: Large`. `../CHANGELOG.md`,
  changesets, lock files and `*.ufo/` are not counted.
- **Priority** gets a default from the type (table above) only while the field
  is empty, so a value you set by hand is never overwritten.
- **Labels** come from the title type; changing the type in the title swaps the
  label. The labels drive the grouping of the generated release notes
  (`../.github/release.yaml`).

### The release pull request checklist

`Releasing: Checklist` keeps the first two boxes of **Before merging** true:
*CI, CodeQL and Readiness are green* and *Ready for review*. They are ticked
and unticked automatically. *Merge with a merge commit* is a decision made at
the merge button and stays manual; restrict the merge methods of `release` in
its ruleset to enforce it.

### Dependabot

Pull requests into `dev` that only contain semver **patch** updates (checked
per dependency, also for groups) get auto-merge enabled and merge once the
required checks pass. Minor and major updates wait for a human, and so do
updates of the `octalmesh/octalfont` workflow reference itself (input
`exclude-dependencies`): in a font repository it must move together with the
`octalfont` pin. Dependency updates need no changeset and never release on their
own; they ship with the next release.

<div align="center">
  <h2 id="where-the-tool-is-distributed">Where the tool is distributed</h2>
</div>

- **GitHub Releases** carry the wheel and sdist, with a provenance attestation.
- **Font repositories pin the tag**, which needs no registry:
  `octalfont[build] @ git+https://github.com/octalmesh/octalfont@v0.1.0`
- **GitHub Packages has no Python registry**, so it is not used.
- **PyPI is opt-in**: set the repository variable `PUBLISH_PYPI` to `true`,
  create the `pypi` environment and register a trusted publisher for the
  project.

When the tool releases a new version, run `octalfont pin vX.Y.Z` in each font
repository: it moves the pin in `requirements.txt` and the `@vX.Y.Z` suffix of
the reusable workflow references together. Release the tool *first*: the
references must point at a tag that exists.

<div align="center">
  <h2 id="where-the-fonts-are-distributed">Where the fonts are distributed</h2>
</div>

Each font release produces these files from one build, all attached to the
GitHub Release (and covered by one build-provenance attestation):

- the archive `<Family>-vX.YYY.zip` (`fonts/`, `OFL.txt`, `AUTHORS.txt`,
  `CONTRIBUTORS.txt`, `README.md`, and `DESCRIPTION.en_us.html` /
  `ARTICLE.en_us.html` when the repository has them);
- every built font as a plain file (`<Family>-Regular.ttf`, `.otf`, `.woff2`),
  so `releases/latest/download/<file>` is a stable link;
- the **npm package** tarball `@octalmesh/<family-slug>` (`octalfont npm`) for
  self-hosting: WOFF2 files split by script (latin, cyrillic, vietnamese),
  `@font-face` CSS with `unicode-range`, the OFL and a README;
- `fontbakery-report.md`, the QA report of the TTFs, and `SHA256SUMS.txt`.

**Two version lines.** The font is `MAJOR.MINOR` (`1.001`, Google Fonts rules).
The npm package is plain SemVer and moves on its own, so it is not limited to
99 patch releases per font minor. `npm.version` in `sources/font.yaml` holds
it and `.changeset/config.json` names the package (`"npmPackage"`). Every font
release bumps the package, because its content changed; by default by the same
level as the font. A changeset can ask for a different level:

```md
---
"octalfont-titan": minor
"@octalmesh/octal-titan": patch
---

Adjusted the spacing of the digits.
```

or `octalfont release add --bump minor --npm-bump patch -m "..."`. A changeset
may not name only the package: releases are cut for the font. `metadata.json`
in the package names the font version it ships. The changelog entry of a
release states both versions.

**Pre-releases.** A `0.x` font release is created as a GitHub *pre-release*
(never "latest", so `releases/latest` does not point at it) and Font Bakery
does not apply the "version must be 1.000 or later" check to it.

**Rehearsal.** Before the real thing run *Actions -> Releasing: Publish -> Run
workflow* with a tag or branch (for example `dev`) and *dry_run* on. It builds
and checks everything, runs `npm publish --dry-run` for both registries and
keeps the files as the `release-assets` artifact; nothing is attached or
published.

**Pins.** A font repository points at octalfont in two places: the reusable
workflows (`@vX.Y.Z`) and `requirements.txt`. Both must name the *same release
tag*, never a branch, because the workflows run with the repository's secrets.
`octalfont pin vX.Y.Z` rewrites them together; `octalfont pin --check` (run by
CI and by Publish) fails on a branch or on mixed versions.

<div align="center">
  <h2 id="commands">Commands</h2>
</div>

```sh
octalfont release add [--bump LEVEL [--npm-bump LEVEL] -m "summary"] [--empty]   # write a changeset
octalfont release status                                                         # pending changesets and next version(s)
octalfont release current [--npm] / next [--npm]                                 # font (or npm package) version
octalfont pin vX.Y.Z | --check                                                   # pin workflows and requirements to one tag
octalfont npm [--registry github] --out DIR                                      # build the npm package (or its GitHub Packages variant)
octalfont release version [--dry-run]                                            # (automation) consume changesets
octalfont release verify --base origin/release                                   # (automation) release gate
octalfont release check  --base origin/dev                                       # (automation) PR needs a changeset?
octalfont release notes [VERSION]                                                # changelog section of a version
octalfont release previous VERSION                                               # highest tag below VERSION
```

<div align="center">
  <h2 id="troubleshooting">Troubleshooting</h2>
</div>

| Symptom                                                        | Cause and fix                                                                                                         |
|----------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------|
| No release PR appears                                          | No releasable changeset on `dev` (empty ones do not count); check `octalfont release status` and the *Release PR* run |
| *Release PR* fails with "Branch 'release' does not exist"      | Bootstrap not done: `git push origin dev:release`                                                                     |
| *Release PR* fails with "contains commits that are not on dev" | `release` has a commit `dev` lacks (a failed sync). Merge `release` into `dev`, then re-run                           |
| *Version Gate* fails: "not greater than"                       | The PR did not come from the bot, or `dev` has no changeset; do not bump by hand, let the bot rebuild                 |
| *Version Gate* fails: "unconsumed changesets"                  | A changeset was merged into `release` outside the bot's commit; remove it or let the bot rebuild                      |
| Checks do not run on the release PR                            | The PR was created with `GITHUB_TOKEN`; confirm `BOT_CLIENT_ID` and `BOT_PRIVATE_KEY` are visible to the repository   |
| *Sync Dev* cannot push                                         | The App is not on the bypass list of `dev`'s protection                                                               |
| *Sync Dev* reports conflicts                                   | Merge `release` into `dev` manually in a normal pull request                                                          |
| *Publish*: "does not match the version"                        | The tag was moved or created by hand; delete the draft and the tag, re-run *Post-Release*                             |
| Font CI: "Generated sources are stale"                         | Run `octalfont sources` and commit `sources/`                                                                         |
| A font release must be redone                                  | Versions are never reused: delete nothing, add a changeset and release the next version                               |
| `Project: Sync` warns "has no field ..."                       | The project lacks that field or option, or its name differs; the names must match exactly (see Setup)                 |
| `Project: Sync` fails: "not found or is not readable"          | The App lacks the organization permission **Projects: Read and write**, or the project number is wrong                |
| The "Before merging" boxes are not ticked                      | The checks are not all green or skipped, or the PR is still a draft; see the *Releasing: Checklist* run summary       |
| Dependabot patch PR does not merge                             | Auto-merge is not allowed in the repository, `dev` has no required checks, or a required review is missing            |
| *PR Title* fails                                               | Rename to `type(scope): summary`; the check runs again when the title is edited                                       |

<h6 align="center">
  Small releases, verified behavior, boring rollbacks.
</h6>
