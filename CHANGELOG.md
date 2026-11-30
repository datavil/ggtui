# Changelog

## 0.5.0 (unreleased)

First release as its own package. Until now the workspace lived in ggrust's
`prototype/terminal-graphics` branch as the `ggrust` command (workspace 0.4.0); its
history came along.

### Changed

- The package is `ggtui` and the command is `ggtui` (`ggtui --demo`,
  `ggtui run script.py [--watch]`, `ggtui --version`).
- Plots and hover targets come from ggrust's public `to_png_with_tooltips` (ggrust
  1.2), so ggtui uses no private ggrust name; a test guards that.
- The session folder is `~/Library/Application Support/ggtui` (macOS) or
  `$XDG_DATA_HOME/ggtui` (Linux), and `GGTUI_DATA` replaces `GGRUST_WORKSPACE_DATA`.
  Sessions of the 0.4.0 prototype are not carried over.
- Plots drawn from more than 200,000 data rows render without hover tooltips, which
  would take hundreds of MB for such plots.

### Removed

- The classic Ghostty workspace (`ggrust --classic`, `ggrust pane`) and its inline
  Kitty `show()`. The Textual app replaces them; they remain in the git history.
