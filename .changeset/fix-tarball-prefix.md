---
"octalfont": patch
---

Prefix tarball paths with `./` in `reusable-font-publish.yaml` so `npm publish`
treats `dist/*.tgz` as a local file instead of a GitHub repository shorthand
(`owner/repo`).
