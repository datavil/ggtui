# ggtui guide

The `ggtui` command opens a workspace in the terminal you run it in: a Python
console on the left, and Plots, Data, Help and Variables tabs on the right. Every
plot you type is drawn in the Plots tab at its size, and drawn again when the tab
changes size.

> **0.x.** ggtui is young: its commands and keys may change in any 0.x release
> (`ggtui --version` shows the version).

## Requirements

- **macOS or Linux.** On Windows the `ggtui` command exits with a message.
- **ggtui installed** with ggrust, [Textual](https://textual.textualize.io) and
  tree-sitter (for syntax highlighting) as its dependencies (see the README).
- **A terminal with Kitty graphics**, such as [Ghostty](https://ghostty.org), Kitty or
  WezTerm, to see plots sharp. In other terminals the Plots tab shows a coarse
  preview in colored half blocks, and `browse()` (or `browser` under the plot) opens
  the plot in the web browser; `save` works everywhere.

## Start it

```bash
ggtui
```

`ggtui --demo` starts with a few example plots. The console starts with
`from ggrust import *` and `from ggrust.data import *` already run, so the example
datasets (`mpg`, `penguins`, `iris`, `economics`) are there:

```python
ggplot(mpg, aes("displ", "hwy", color="class")) + geom_point()
```

The plot shows in the Plots tab, and the console says `↳ plot 1`. Every plot of a
block is drawn, not only the last one.

### Add packages for one run

```bash
ggtui --with seaborn --with plotnine
```

starts ggtui again through `uv run --with`, with those packages added for this run
only, on top of ggtui's own Python: nothing is installed into ggtui's environment, and
the next plain `ggtui` starts without them (uv caches them, so later runs start fast).
`--with` takes any requirement uv takes (`--with "seaborn>=0.13"`), can be given any
number of times, and goes with the other options (`ggtui --demo --with seaborn`,
`ggtui run analysis.py --with plotnine`). It needs [uv](https://docs.astral.sh/uv/) on
the PATH; without uv, ggtui exits with a message. To keep a package, install it into
ggtui's environment instead: `uv tool install ggtui --with seaborn`, `pipx inject
ggtui seaborn`, or `%pip install seaborn` in the console (a `%pip install` during a
`--with` run goes into that run's environment and is gone afterwards).

### Run a script, again on every save

```bash
ggtui run analysis.py --watch
```

opens the workspace with `analysis.py` run in its console. With `--watch`, every
save (from any editor: vim, Zed, VS Code beside the workspace) runs it again, and its
new plots replace those of its last run; a run that fails keeps the last plots on
screen and shows the traceback with the script's line numbers. The script runs in
the console's namespace, so its names are in the Variables tab and the console can
work with them. Without `--watch`, the script runs once.

### Your session is kept

The input history, the plot list and the split between the panes survive quitting:
the next `ggtui` starts with the last session's history (↑, Ctrl-R) and plots (F2/F3). Kept plots are drawn again
at the tab's size by the new kernel, and `last()` works on them once they are shown.
Up to 1,000 history entries and 50 plots (200 MB) are kept, the oldest dropped first,
in `~/Library/Application Support/ggtui` on macOS and
`~/.local/share/ggtui` on Linux (`$XDG_DATA_HOME`); set
`GGTUI_DATA` to use another folder. `clear()` deletes the kept plots too.
To redraw a plot, the workspace keeps a copy of it, data included (plots over 8 MB
keep only their image).

## The console

Type code in the editor at the bottom; the output log is above it. The editor
highlights Python and the bracket matching the one at the cursor.

| Key | What it does |
|---|---|
| Enter | Run the block when it is complete, as in Python's REPL; otherwise add a line, indented like the one before (one level more after a `:`). Inside an indented block, an empty line runs it. |
| Backspace | In a line's indentation, go back one level. |
| Tab | Complete: keyword arguments of the call being typed (`geom_point(si` gives `size=` and `size_unit=`), aesthetics in `aes()`, `geom_*()` and `stat_*()`, names (`geom_po`), the names you made in the console (`my_fr` gives `my_frame`, with its shape), and their methods when their type is a library's (`my_frame.fil` gives `filter(`). Each candidate shows its line of documentation. One candidate is inserted at once; several open a menu (↑ ↓ to pick, Tab or Enter to take, Esc to close). Tab in a line's indentation indents. |
| ↑ ↓ | On the first (last) line: the previous (next) block from the history; past the newest comes back what you were typing. |
| Ctrl-R | Search the history: type part of a block; Ctrl-R again for an older match, Enter to take it, Esc to cancel. |
| F1 | The help of the name under the cursor, in the Help tab. |
| Ctrl-C | Interrupt the running block; when nothing runs, copy the selection or empty the editor. |
| Ctrl-L | Empty the output log. |

A pasted block runs as one block, and a block that shares an indent (copied from
inside a function, say) has it removed first. Completion learns the console's names
after each block runs; it never waits for a running block.

## Console commands

The console has these names, also as methods of `pane` (type `pane` to list them).
They exist only in the workspace console; `from ggrust import *` does not add them.

| Command | What it does |
|---|---|
| `show(x)` | Show a data frame (polars or pandas) as a table in the Data tab, or a plot in the Plots tab (a ggrust plot, a plotnine or lets-plot plot, a matplotlib Figure or Axes, or a seaborn grid). |
| `help(x)` | Show the help of a function or class, formatted, in the Help tab. |
| `last()` | Return the plot on screen, to build on: `last() + theme_bw()`. For a matplotlib figure, a copy of it as it was shown: draw on it and show it for a new plot. For a plotnine plot, a copy (`+=` on it leaves the history alone). |
| `save(filename, w=None, h=None)` | Save the plot on screen at the tab's size (or `w` x `h` pixels); the extension picks the format, as in `ggsave` (`savefig` for a matplotlib figure, plotnine's `save`, lets-plot's `ggsave`); PNG for a figure or a plotnine or lets-plot plot when it has none. |
| `style(name)` | How plots with no flavor of their own look: `"dark"`, `"light"` or `"none"`. |
| `clear()` | Empty the plot history. |
| `edit(path)` | Open a script in the Script editor above the console (a new file is written on the first Ctrl-S). |
| `%pip install x` | Install packages into the kernel's Python (`!pip` works too). It runs `uv pip` for that interpreter, or `python -m pip` when uv is not on the PATH. After an install or uninstall, restart the kernel (F5, which clears variables): a new package imports right away, but libraries already loaded may not see it, and one already imported keeps its old version. |
| `browse()` | Open the plot on screen in the web browser, interactive (tooltips, zoom), at the tab's size. Over SSH, where no browser opens, it prints the page's path. ggrust and lets-plot plots only (lets-plot writes its own page): a matplotlib figure or a plotnine plot has no interactive page. |

`input()` cannot read in the console (the kernel has no stdin) and raises
`WorkspaceError`.

## The tabs

The workspace draws in the terminal's own colors on its own background, every
region in a thin dim frame with its name in the top edge (the frame with the focus
is a little brighter).

**Plots** shows the plot on screen in a frame titled `plot 3/5 · <its title>`. The
words in the frame's bottom edge are clickable: ◀ ▶ through the history, `save`,
`zoom`, `compare`, `browser` and the plot look (dark, light, none). Plots that set no flavor get `flavor_high_contrast_dark()` (or
the light one, when the terminal background is light) and `flavor_transparent()`, so
they sit on the terminal's background; their theme's own text colors give way to the
flavor's, so text a library colors near-black stays readable. `save` writes the plot
as you made it, without that look. The workspace keeps the images of the last 12
plots seen; older ones are drawn again when you go back to them.

**Hover**: move the mouse over a plot to see its tooltips, as in the HTML output: the
same lines (`layer_tooltips()`, or the default ones), the marker color, and the axis
values on the panel's edges; bars and lines show every series at the cursor's x.
`tooltips="none"` turns them off. Terminals that report the mouse in pixels (Ghostty,
Kitty, WezTerm) place it to the pixel; others to the cell. The kernel builds the
targets with the plot; the first hover over a plot fetches and indexes them (about 0.1 s for
100,000 points, later while a block runs), and after that a hover answers in a few
milliseconds. Plots drawn from more than 200,000 data rows (all their frames
together) show no hover: their tooltips would take hundreds of MB to build.

**matplotlib and seaborn** figures are plots too, once installed in the kernel's
Python (`%pip install seaborn`; ggtui does not install them). The figures a block
makes, or that it draws on after they were shown, appear in the Plots tab when the
block ends, even one that fails half way, and are then closed in pyplot (as in
Jupyter). `plt.show()`, `show(fig)` (or an Axes, or a seaborn grid) and a figure as a
top-level expression (`fig`) show one at once.

```python
import seaborn as sns
sns.histplot(mpg.to_dict(as_series=False), x="hwy", hue="drv")  # seaborn takes pandas or a dict
```

Each is kept as it was when shown and drawn again at the tab's size, with matplotlib's
tight layout when the figure has no layout of its own. The plot look (F6) works as for
ggrust plots: dark and light make gray and white backgrounds transparent and gray
text, ticks and spines readable, leaving the colors of the data alone; none draws
the figure as made. `save` writes it as made. Figures have no hover. A figure that
cannot be pickled (a `lambda` tick formatter) is drawn as it is now, in its own look,
and is not kept for the next session.

**plotnine and lets-plot** plots show too, once installed (`%pip install plotnine
lets-plot`). A plot as a top-level expression (`p`), `show(p)` and the library's own
`p.show()` send it to the Plots tab; plotnine's `p.draw()` returns a matplotlib
figure, which shows as one.

```python
import pandas as pd, plotnine as pn
cars = pd.DataFrame(mpg.to_dict(as_series=False))  # plotnine takes pandas
pn.ggplot(cars, pn.aes("displ", "hwy", color="drv")) + pn.geom_point()
```

Both are drawn again at the tab's size, by their own library (lets-plot exports
PNGs without a browser). In the dark and light looks (F6), a lets-plot plot gets the
same high-contrast flavor and transparent background as a ggrust plot, unless it
picks a flavor of its own; a plotnine plot gets a theme on top of its own: text and
axis lines in the look's color, transparent backgrounds, faint grid lines and facet
strips (elements its theme leaves blank stay blank). None draws them as made, as
does `save`. A plotnine plot is kept as a copy, so `p += ...` later does not change
the history. They have no hover; `browse()` opens a lets-plot plot in lets-plot's own
interactive page (which loads lets-plot's script from the web).

**Compare** (F7 or `compare` under the plot) pins the plot on screen on the left and
shows the others beside it, both at half the tab's width: F2/F3 change the right
one, new plots appear on the right. F7 again shows one plot. Needs Kitty graphics.

**Data** shows `show(frame)` as a scrollable table: the frame's name, its row and
column count, and each column's name and type in the header, ruled off from the
rows. Up to 10,000 rows are shown; a LazyFrame collects only those.

In the table, the cursor picks a column. Quick plots write their ggrust code into
the console and run it, so you see the grammar (and ↑ brings the code back to
edit):

| Key | Plot |
|---|---|
| h | A histogram of a numeric column: `ggplot(mpg, aes("hwy")) + geom_histogram()`. |
| d | A density of a numeric column. |
| b | A bar chart of a text, categorical, boolean or integer column (on its side with more than 8 levels). |
| s | A scatter: `s` on the x column, then `s` on the y column (Esc forgets x). |
| Space | Marks the column (again unmarks it). With marks, `s` draws a scatter of the marked columns (x, y, then color) and `h`, `d`, `b` one plot per marked column; Esc clears the marks. |

Quick plots need a frame with a name in the console (`show(cars)`, not
`show(mpg.head())`), and say which key to press when a column does not suit the plot.

**Help** shows `help(x)` and F1: the signature, then the docstring with its
sections, parameters and examples set apart.

**Variables** lists the names you made in the console after every block: frames
with their shape, plots with their geoms, functions with their signature, and other
values with their type and a short value. Enter on a name opens it: a frame in the
Data tab, a plot in the Plots tab, the help of a function, class or module, and the
value of anything else (each runs its code in the console: `show(cars)`).

## The script editor

`edit("analysis.py")` opens a script above the console, with line numbers and Python
highlighting, as RStudio's source pane:

| Key | What it does |
|---|---|
| Ctrl-Enter (or F9) | Run the selection, or else the whole statement under the cursor (a `for` line runs its block, a decorator its function) in the console, then move to the next statement. The code goes to the history too. |
| Ctrl-S | Save the script (the title shows `●` while there are unsaved changes). |
| F8 | Move between the script and the console. |
| Ctrl-W | Close the script; with unsaved changes, a second Ctrl-W drops them. |

Ctrl-Q with unsaved changes in the script only warns; a second Ctrl-Q quits. Files
over 5 MB or not in UTF-8 are not opened (`ScriptError` in the console).

## Keys

| Key | What it does |
|---|---|
| F1 | Help on the name under the cursor. |
| F2 / F3 | Previous / next plot. |
| ← / → | Previous / next plot, while the Plots tab has focus (click it, or Tab to it); Esc goes back to the input. |
| Option+← / → | Previous / next tab (plots, data, help, variables), from anywhere. |
| Option+Shift+← / → | Narrow / widen the console by 5% of the width (the tabs take the rest), between 20% and 80%. Dragging the column between the panes with the mouse does the same. The split is kept for the next start. |
| Ctrl-T (or F10) | Pick a theme for the app (the frames and text; F6 sets the plot look). |
| F4 | Zoom: the tabs take the whole screen (the plot is drawn again at that size); F4 again gives the console back. |
| F5 | Restart the kernel. |
| F6 | Next plot look: dark, light, none. |
| F7 | Compare: pin the plot on screen beside the others; again to stop. |
| F8 | Move between the script editor and the console. |
| Ctrl-S | Save the plot on screen as `ggrust-plot-<n>.png` (runs `save(...)` in the console); in the script editor, save the script. |
| Ctrl-P (or Ctrl-Shift-P) | Command palette, with the same actions, plus Clear plots. |
| Ctrl-Q | Quit. |

## The kernel

Code runs in a separate process, the kernel, so a long or stuck computation never
freezes the workspace. The status line shows whether it is idle or busy, its memory
and the app's, and the last run time. Ctrl-C interrupts a running block with a
`KeyboardInterrupt`. F5 restarts the kernel: its names are gone, and plots made
before stay viewable; with the session kept (the default), the new kernel draws them
again at a new size and `last()` works on them. A kernel that dies (a crash, `os._exit`) is restarted on its own; one that
dies three times in a row while starting is left stopped, with its error output in
the console, until F5.
