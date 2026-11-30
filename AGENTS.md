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
               half_blocks, terminal (probe), kernel (app side) and worker (the
               kernel process), protocol, hover, session, script, variables,
               quick_plots, pane_pages, style, text, errors, cli (the command)
tests/         pytest, including Textual pilot tests and the hover parity test
docs/guide.md  the user guide
notes/         plans, indexed in notes/README.md
memory/        lessons learned, indexed in memory/README.md
```

The kernel (`worker.py`) runs in its own process and must not import Textual.

## Golden rules

1. **Test everything before handing over, not just smoke tests.** Run `make check`,
   start `ggtui` (a pty is fine headless) and look at what it draws. Textual's pilot
   and `app.save_screenshot()` let you see layouts without a terminal.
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
   tests pass at every commit.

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
uv sync        # dev env (builds ggrust from ../ggrust until ggrust 1.2 is released)
make format    # ruff format + ruff check --fix
make check     # ruff, ty, pytest (run before every commit)
uv run ggtui --demo
```
