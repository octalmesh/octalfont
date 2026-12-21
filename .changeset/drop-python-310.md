---
"octalfont": minor
---

Drop Python 3.10 support (`requires-python = ">=3.11"`) and raise the minimum
`pillow` version to `>=13.0.0` in the `assets` and `test` extras, removing the
Python 3.10 branches (`pillow`, `filelock`) from `uv.lock`. Migrate `Level` and
`Side` from `(str, Enum)` to `enum.StrEnum`.
