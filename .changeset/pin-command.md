---
"octalfont": minor
---

New `octalfont pin`: pins the reusable workflows and `requirements.txt` of a
font repository to one release tag, and `pin --check` (run by CI and Publish)
rejects branches and mixed versions. The release archive now carries
`DESCRIPTION.en_us.html` and `ARTICLE.en_us.html` when present.
