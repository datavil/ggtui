# AGENTS.md

Read this file before touching the code. It is the contract for every agent (human or
AI) working on **ggtui**. Lessons learned live in [memory/](memory/README.md): read
its index before starting work.

## What ggtui is

A terminal workspace for [ggrust](https://github.com/datavil/ggrust) plots, in the
spirit of RStudio: a Textual app with a console, Plots (Kitty graphics, hover
tooltips), Data, Help and Variables tabs, and a script editor. Pure Python.

- **ggrust is a dependency, used through its public API only.** Plots render through
  `ggrust.to_png_with_tooltips` and the other frozen names in ggrust's
  `docs/guide/stability.md`. Never import a private `ggrust._*` name:
  `tests/test_workspace_boundary.py` fails on one. If ggtui needs something ggrust
  does not expose, ask the user; it becomes a ggrust change of its own.
- **Hover mirrors ggrust's HTML runtime.** `src/ggtui/hover.py` is a Python copy of
  `lookup` in ggrust's `js/ggrust.js`, pinned in `tests/pinned/` with the ggrust
  version it came from. The parity test skips when the installed ggrust is newer;
  re-pin then (`tests/pinned/README.md`).
- ggtui is not bound by ggrust's lets-plot parity or golden-image rules.

## Layout

```
src/ggtui/     app (Textual app), editor, completion, views (tabs), kitty_image,
               divider (the pane divider), half_blocks, terminal (probe), kernel (app side) and worker (the
               kernel process), protocol, hover, session, script, variables,
               quick_plots, pane_pages, style, text, errors, pip_command
               (%pip lines), cli (the command)
tests/         pytest, including Textual pilot tests and the hover parity test
docs/guide.md  the user guide
notes/         plans, indexed in notes/README.md
memory/        lessons learned, indexed in memory/README.md
```

The kernel (`worker.py`) runs in its own process and must not import Textual. It runs
plain Python, not IPython: the only non-Python lines it accepts are `%pip` / `!pip`,
which `pip_command.py` rewrites into a call before the block runs.

## Golden rules

1. **Test everything before handing over, not just smoke tests.** Run `make check`,
   start `ggtui` (a pty is fine headless) and look at what it draws. Textual's pilot
   and `app.save_screenshot()` let you see layouts without a terminal (the SVG turns
   into a PNG you can read with headless Chrome: `--headless=new --screenshot`).
   **Never open a terminal window for the user** (`open -na Ghostty ...` makes
   duplicate windows): give them the command to run, such as `uv run ggtui --demo`.
2. **Be surgical.** Do exactly what was asked. If you must touch anything outside
   it, ask the user first.
3. **Simple beats clever.** Small modules, one concept each, no hidden global state.
4. **Ask the user** when unsure about a design decision or a new key, command or
   behavior. Do not guess.
5. **Bug-hunting sub agents.** After a step, spin up a sub agent (on a cheaper model)
   whose job is to assume the code is faulty, find the bug and report back with a
   repro. Its repros stay under about 1 GB of memory, and it never kills processes it
   did not start. Fix what it confirms, surgically, and re-verify.
6. **Record critical lessons** as a file in `memory/` with a line in its index.
7. **Commit only when the user says so.** Run `make format` and `make check` first;
   tests pass at every commit. Commit on `main` and push when asked. A change to a
   key, command or behavior updates `README.md` (its keys line) and the tables in
   `docs/guide.md` in the same commit; a user-visible change gets a line in
   `CHANGELOG.md` under the next version.
8. **Releases are the user's call.** Pushing a `v*` tag publishes to PyPI (trusted
   publishing, `.github/workflows/release.yml`); bump `pyproject.toml` and the
   changelog first, and tag only on the user's word.

## Look and keys

- **The terminal's own colors.** Panes use `ansi_default` backgrounds and the one
  `ggtui` theme (`ggtui_theme` in `app.py`), built on Textual's ANSI theme for the
  terminal's light or dark background. Frames use `$ggtui-frame` and
  `$ggtui-frame-focus`; `get_css_variables` gives them to every theme, so a theme
  picked from the palette (Ctrl+T) works. A new custom CSS variable goes there too,
  or picking a Textual theme crashes the app.
- **Plots stay transparent.** Never fill a plot with a color to match the pane.
  Instead, every cell the app draws carries its widget's background (see
  `KittyImage.render_line`), so transparent pixels show the pane under any theme. A
  theme change also switches the plot look (dark or light; F6 overrides).
- **A plot's PNG carries its size and look.** Whenever `plot.png` is replaced, set
  `width`, `height` and `style` with it, or the app shows a PNG in the wrong look and
  never re-renders it.
- **Keys.** App-wide keys live in `Workspace.BINDINGS` with `priority=True`; that
  order is the footer's order (`StableFooter`), whatever has focus. Cmd shortcuts
  never reach a terminal app (the terminal takes them); Ctrl+Shift keys work where
  the terminal speaks the Kitty keyboard protocol, as Ghostty does.

## Naming and style

- Full words, no abbreviations (`group_index`, not `grp_idx`; `frame`, not `df`).
  Well-known terms are fine (`n`, `x`, `y`, `png`, `rgb`).
- Ruff formatting and import sorting; polars over pandas. Functions return one type.
- Type hints are **comprehensive**: every function, parameter and return value, with
  precise types (`Literal[...]`, `X | None`, typed containers), not `Any` unless
  truly unavoidable. Checked with `ty` (`uv run ty check src`).
- Docstrings are **NumPy style** on every public function and class: summary,
  `Parameters` (`type, default=...`), `Returns`, `Raises`, `Examples` where useful.
- Every module starts with a docstring: what it does and what it does not.
- No `_`-prefixed (or other) attribute on a Textual `App`/`Widget` subclass without
  grepping `textual/` for that name first (see memory).
- No em dashes in code, docs or comments.

## Errors

Errors say **what** was wrong, **where** (which command, argument, file or line),
**what is accepted** and **how to fix it**. Use the specific classes in
`src/ggtui/errors.py` (each subclasses the matching builtin and has a docstring),
never a bare `Exception`. Code typed in the console must never take the app down:
the kernel reports its errors as tracebacks in the console. Tests assert on the error
type and the key parts of the message.

## Commands

```bash
uv sync        # dev env (ggrust from PyPI)
make format    # ruff format + ruff check --fix
make check     # ruff, ty, pytest (run before every commit)
uv run ggtui --demo
```
