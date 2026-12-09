# Changelog

## Unreleased

### Added

- `ggtui --with seaborn` (any number of times) adds packages for one run, through
  `uv run --with`, without installing them into ggtui's environment. It needs uv on
  the PATH; without it, ggtui exits with a message saying how to install the packages
  instead.

### Fixed

- `ggtui --version` printed 0.6.0 in 0.6.1 and 0.7.0: it now reads the installed
  package's version, so it follows `pyproject.toml`.

## 0.7.0 (2026-12-09)

### Added

- The console and the tabs can be resized: Option+Shift+←/→ moves the split by 5%,
  or drag the column between them with the mouse. The split is kept for the next start.
- matplotlib and seaborn figures show in the Plots tab: the figures a block makes or
  draws on appear when it ends (`plt.show()`, `show(fig)` or `fig` alone show one at
  once). They are drawn again at the tab's size and in the plot look (F6), kept in the
  history and between sessions, and saved with Ctrl-S or `save()`; they have no hover.
  matplotlib and seaborn are not installed with ggtui: `%pip install seaborn`.
- plotnine and lets-plot plots show in the Plots tab: `p` alone, `show(p)` or the
  library's own `p.show()`. They are drawn again at the tab's size and in the plot look
  (F6: lets-plot gets the high-contrast flavor ggrust plots get, plotnine a matching
  theme on top of its own), kept in the history and between sessions, and saved with
  Ctrl-S or `save()`; `browse()` opens lets-plot's own page. They have no hover.
  Install them in the console: `%pip install plotnine lets-plot`.

## 0.6.1 (2026-12-06)

### Changed

- ggtui accepts any ggrust 1.x from 1.2 on, not only 1.2.x, so new ggrust releases
  (such as 1.3 with the `dusk` palettes) install without a new ggtui.
- After `%pip install` or `uninstall`, the console says to restart the kernel (F5):
  libraries already loaded (such as polars, for a newly installed pandas) may not
  see the change.

## 0.6.0 (2026-12-01)

### Added

- `%pip install x` (or `!pip install x`) in the console installs packages into the
  kernel's Python, with `uv pip` (or `python -m pip` when uv is not on the PATH).
- ←/→ switch plots while the Plots tab has focus; Option+←/→ switch tabs from anywhere.
- Space marks columns in the Data tab for quick plots: the first two marks are x and
  y, a third is the color of a scatter plot.
- Ctrl+T (or F10) opens the theme picker; Ctrl+Shift+P opens the command palette, as
  Ctrl+P does; the palette has "Clear plots".

### Changed

- One `ggtui` theme in the terminal's own colors replaces ggtui-dark and ggtui-light;
  the focused frame is drawn in the terminal's text color.
- Changing the theme switches the plot look to dark or light (F6 still overrides).
- The status line sits at the top of the console, level with the Plots frame; the
  input is taller and has no placeholder text.
- Cursors are bold with no colored band; data headers have a rule between the column
  name and its type; null counts are gone.
- Tooltips sit on the pane's background in a quiet frame, with one colored dot per
  hit and dim labels; axis tooltips follow the terminal's colors.
- The footer keeps its keys in one order whatever has focus.

### Fixed

- Picking one of Textual's themes from the palette no longer crashes the app.
- Under a Textual theme, transparent plots show the pane's background instead of the
  terminal's (no white strips beside the plot).
- Switching plots fast no longer shows a plot in the wrong look (a PNG read back from
  the session store keeps its own size and look).

## 0.5.0 (2026-11-30)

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
