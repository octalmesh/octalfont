---
"octalfont": minor
---

Font releases are published to GitHub Packages as well
(`octalfont npm --registry github`: own README and publishConfig), and attach
the plain font files, a Font Bakery report and SHA256SUMS next to the archive.
The publish workflow can be run by hand as a dry run, skips versions that are
already published and checks npm for trusted publishing. 0.x font releases are
GitHub pre-releases.
