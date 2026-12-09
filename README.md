# ggtui

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/datavil/ggtui/main/design/logo/final/ggtui-logo-dark.svg">
  <img alt="ggtui logo" src="https://raw.githubusercontent.com/datavil/ggtui/main/design/logo/final/ggtui-logo-light.svg" width="360">
</picture>

A terminal workspace for [ggrust](https://github.com/datavil/ggrust) plots, in the
spirit of RStudio: a Python console on the left, and Plots, Data, Help and Variables
tabs on the right, in one full-screen app in your terminal. Every plot you type is
drawn in the Plots tab at its size, with hover tooltips as in ggrust's HTML output.

```python
ggplot(mpg, aes("displ", "hwy", color="class")) + geom_point()
```

![ggtui in Ghostty: a polars summary in the console, a scatter plot with linear fits in the Plots tab](https://raw.githubusercontent.com/datavil/ggtui/main/docs/images/workspace-scatter.png)

## Install

```bash
uv tool install ggtui
```

or `pipx install ggtui`, or `pip install ggtui` in a project. ggtui needs macOS or
Linux, and is best in a terminal with Kitty graphics (Ghostty, Kitty, WezTerm); other
terminals get a coarse half-block preview of each plot.

## Use

```bash
ggtui                          # open the workspace
ggtui --demo                   # with a few example plots
ggtui run analysis.py --watch  # run a script, again on every save
ggtui --help
```

The console starts with `from ggrust import *` and `from ggrust.data import *`. Console
commands: `show(x)`, `help(x)`, `last()`, `save(...)`, `style(...)`, `clear()`,
`edit(path)`, `browse()`, and `%pip install x` for packages. Keys: F1 help, F2/F3 plots (or ←/→ in the Plots tab), Option+←/→ tabs, Option+Shift+←/→ (or drag the divider) resize the panes, F4 zoom, F5 restart the kernel,
F6 plot look, F7 compare, F8 script/console, Ctrl-T theme, Ctrl-Q quit. The full guide is in
[docs/guide.md](docs/guide.md).

![ggtui after `ggtui run penguins_tour.py`: the script's two plots, the last one shown](https://raw.githubusercontent.com/datavil/ggtui/main/docs/images/workspace-violin.png)

matplotlib and seaborn figures show in the Plots tab too (`ggtui --with seaborn`
adds seaborn for one run through `uv run --with`, or install it in the console with
`%pip install seaborn`): every figure a block makes appears when it ends,
drawn again at the tab's size and in the plot look, without hover. So do plotnine and
lets-plot plots (`%pip install plotnine lets-plot`), shown with `p`, `show(p)` or
`p.show()`.

Plots drawn from more than 200,000 data rows show no hover (their tooltips would take
hundreds of MB); everything else works as usual.

## Develop

ggtui needs ggrust 1.2 or later (`ggrust.to_png_with_tooltips`), installed from PyPI
by `uv sync`.

```bash
uv sync
make check   # ruff, ty, pytest (Textual pilot tests included)
```

See [AGENTS.md](AGENTS.md) for the rules of the repo.

## License

MIT
