# Pinned copy of ggrust's HTML runtime

`ggrust.js` is `js/ggrust.js` from ggrust (ggrust 1.3.0, tag `v1.3.0`; the file last
changed in `04fddb2`). ggtui's
`hover.py` is a Python copy of its `lookup`, and `tests/test_workspace_hover_parity.py`
runs both on the same payloads.

The parity tests skip when the installed ggrust is newer than `PINNED_GGRUST` in that
test. To re-pin: copy `js/ggrust.js` from the ggrust release ggtui now targets, set
`PINNED_GGRUST` and this note to that version, run the tests and port any change in
`lookup` to `hover.py`.
