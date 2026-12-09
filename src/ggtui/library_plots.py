"""plotnine and lets-plot plots in the kernel: find, keep, dress, render and save them.

The kernel uses this module to send these plots to the Plots tab like ggrust plots:

- ``library_plot`` wraps a plotnine ``ggplot`` or a lets-plot plot (``PlotSpec`` or
  ``SupPlotsSpec``) as a ``LibraryPlot``, the kept plot of the plot history.
- ``patch_show_on_import`` makes the libraries' own ``.show()`` call ``on_show`` in
  the kernel, once the user's code imports them (outside the kernel, lets-plot's
  ``show()`` prints the spec and plotnine's opens a matplotlib window).
- ``render_library_plot`` draws a kept plot at a size and in a pane look: lets-plot
  gets the high-contrast flavor ggrust plots get (``styled``); plotnine gets
  ``plotnine_pane_theme`` on top of its own theme.

plotnine and lets-plot are never imported here unless the user's code imported them
already (or a kept plot is loaded): ggtui does not depend on them. Hover tooltips are
not offered (neither library exports them with a PNG). This module does not talk to
the app and does not know the UI.
"""

from __future__ import annotations

import contextlib
import copy
import importlib.abc
import importlib.machinery
import importlib.util
import io
import os
import pickle
import re
import sys
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from types import ModuleType
from typing import TYPE_CHECKING, Literal, cast

from ggtui.pane_pages import _clean_label

if TYPE_CHECKING:
    import plotnine
    from lets_plot.plot.core import PlotSpec
    from lets_plot.plot.subplots import SupPlotsSpec

    LetsPlot = PlotSpec | SupPlotsSpec

Library = Literal["plotnine", "lets-plot"]
"""The plotting libraries of this module."""

DPI = 100.0  # matplotlib's dots per inch at one device pixel per layout pixel
FOREGROUNDS = {"dark": "#eeeeee", "light": "#1a1a1a"}  # text and axis lines per look
GRIDS = {"dark": "#3c3c3c", "light": "#d6d6d6"}  # plotnine major grid lines per look
MINOR_GRIDS = {"dark": "#2c2c2c", "light": "#e8e8e8"}  # plotnine minor grid lines per look
STRIPS = {"dark": "#2e2e2e", "light": "#e6e6e6"}  # plotnine facet strips per look

on_show: Callable[[object], object] | None = None
"""What a library plot's ``.show()`` calls in the kernel, with the plot (None outside it)."""


@dataclass
class LibraryPlot:
    """A plotnine or lets-plot plot in the kernel's plot history.

    Attributes
    ----------
    library : {"plotnine", "lets-plot"}
        Which library made it.
    plot : plotnine ggplot, or lets-plot PlotSpec or SupPlotsSpec
        A snapshot of the plot as it was sent (loaded from ``pickled``), so changing
        the plot or its data later (``p += ...``, ``frame["y"] = ...``) leaves the
        history alone.
    pickled : bytes or None
        The plot pickled, kept for a later kernel. None when it does not pickle (a
        ``lambda`` in it): ``plot`` is then a deep copy (plotnine shares its data) or,
        when that fails too, the user's plot itself.
    """

    library: Library
    plot: plotnine.ggplot | LetsPlot
    pickled: bytes | None = None

    @property
    def title(self) -> str:
        """The plot's title on one line ("" without one)."""
        try:
            if self.library == "plotnine":
                title = getattr(getattr(self.plot, "labels", None), "title", None)
            else:
                title = (cast("LetsPlot", self.plot).as_dict().get("ggtitle") or {}).get("text")
        except Exception:  # a title is a nicety
            return ""
        return _clean_label(str(title)) if title else ""


def library_of(value: object) -> Library | None:
    """Return which library made ``value``, or None when it is no plot of theirs.

    Never imports a library: a value can only be theirs once the user imported it.
    """
    plotnine = sys.modules.get("plotnine.ggplot")
    if plotnine is not None and isinstance(value, plotnine.ggplot):
        return "plotnine"
    core = sys.modules.get("lets_plot.plot.core")  # its layers and themes are no PlotSpec
    if core is not None and isinstance(value, core.PlotSpec):
        return "lets-plot"
    subplots = sys.modules.get("lets_plot.plot.subplots")
    if subplots is not None and isinstance(value, subplots.SupPlotsSpec):
        return "lets-plot"
    return None


def library_plot(value: object) -> LibraryPlot | None:
    """Return ``value`` kept for the plot history, or None when it is no library plot.

    Parameters
    ----------
    value : object
        A plotnine ``ggplot``, a lets-plot plot, or anything else.

    Returns
    -------
    LibraryPlot or None
        Its snapshot (see ``LibraryPlot``).
    """
    library = library_of(value)
    if library is None:
        return None
    try:
        pickled = pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL)
        return LibraryPlot(library, pickle.loads(pickled), pickled)
    except Exception:  # not picklable: a copy, or the plot itself
        pass
    with contextlib.suppress(Exception):
        value = copy.deepcopy(value)
    return LibraryPlot(library, value)  # ty: ignore[invalid-argument-type]


class _ShowOnImport(importlib.abc.MetaPathFinder):
    """Patches a library's ``show`` right after its top-level package loads."""

    def __init__(self, name: str, patch: Callable[[], None]) -> None:
        self.name = name
        self.patch = patch

    def find_spec(
        self, name: str, path: object = None, target: object = None
    ) -> importlib.machinery.ModuleSpec | None:
        if name != self.name:
            return None
        sys.meta_path.remove(self)  # once; and so find_spec below does not find us
        spec = importlib.util.find_spec(name)
        loader = spec.loader if spec is not None else None
        if loader is None or not hasattr(loader, "exec_module"):
            return spec
        exec_module = loader.exec_module
        patch = self.patch

        def exec_and_patch(module: ModuleType) -> None:
            exec_module(module)
            patch()

        loader.exec_module = exec_and_patch
        return spec


def _kernel_show(self: object) -> None:
    """Send a library plot to the Plots tab: its ``show()`` in the kernel."""
    if on_show is not None:
        on_show(self)


def _patch_plotnine() -> None:
    module = sys.modules.get("plotnine.ggplot")
    if module is not None:
        module.ggplot.show = _kernel_show


def _patch_lets_plot() -> None:
    for name, class_name in (
        ("lets_plot.plot.core", "PlotSpec"),
        ("lets_plot.plot.subplots", "SupPlotsSpec"),
    ):
        module = sys.modules.get(name)
        if module is not None:
            getattr(module, class_name).show = _kernel_show


def patch_show_on_import() -> None:
    """Make plotnine's and lets-plot's ``.show()`` call ``on_show`` (call once).

    Each library is patched when it is imported, or now if it already is.
    """
    for name, patch in (("plotnine", _patch_plotnine), ("lets_plot", _patch_lets_plot)):
        if name in sys.modules:
            patch()
        else:
            sys.meta_path.insert(0, _ShowOnImport(name, patch))


def render_library_plot(
    kept: LibraryPlot,
    size: tuple[float, float],
    scale: float,
    style: Literal["dark", "light", "none"],
) -> bytes:
    """Draw a kept plot as a PNG of ``size`` layout pixels times ``scale``.

    Parameters
    ----------
    kept : LibraryPlot
        The plot.
    size : tuple of (float, float)
        Width and height in layout pixels.
    scale : float
        Device pixels per layout pixel.
    style : {"dark", "light", "none"}
        The pane look: lets-plot plots get ``styled_lets_plot``, plotnine plots
        ``plotnine_pane_theme``; "none" draws them as made.

    Returns
    -------
    bytes
        The PNG.
    """
    width, height = size
    buffer = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # the pane shows the plot, not its warnings
        if kept.library == "lets-plot":
            plot = styled_lets_plot(cast("LetsPlot", kept.plot), style)
            plot.to_png(buffer, w=width, h=height, unit="px", scale=scale)
            return buffer.getvalue()
        from plotnine import theme

        plot = cast("plotnine.ggplot", kept.plot) + theme(
            figure_size=(width / DPI, height / DPI), dpi=DPI * scale
        )
        if style != "none":
            plot = plot + plotnine_pane_theme(plot.theme, style)
            _ink_geoms(plot, FOREGROUNDS[style])
        figure = plot.draw()
        try:
            figure.savefig(
                buffer,
                format="png",
                dpi=DPI * scale,
                facecolor="none" if style != "none" else "auto",
                edgecolor="none" if style != "none" else "auto",
            )
        finally:
            _close(figure)
    return buffer.getvalue()


# plotnine's default geom colors that vanish on a dark pane (black points, lines, text)
_INKS = {"black", "#000000", "#000", "#333333"}


def _ink_geoms(plot: plotnine.ggplot, ink: str) -> None:
    """Draw the layers' default black or near-black geom colors in ``ink``.

    Only the defaults of this copy's geoms change: colors the plot sets or maps stay.
    """
    for layer in plot.layers:
        geom = layer.geom
        defaults = dict(geom.DEFAULT_AES)
        changed = {
            name: ink
            for name in ("color", "colour")
            if isinstance(defaults.get(name), str) and defaults[name].lower() in _INKS
        }
        if changed:
            geom.DEFAULT_AES = {**defaults, **changed}  # this geom only, not its class


def _close(figure: object) -> None:
    """Close a drawn plotnine figure in pyplot, if pyplot has it (so it is not sent)."""
    pyplot = sys.modules.get("matplotlib.pyplot")
    if pyplot is not None:
        pyplot.close(figure)


def save_library_plot(kept: LibraryPlot, filename: str, size: tuple[float, float]) -> str:
    """Save a kept plot in its own look at ``size`` pixels.

    Parameters
    ----------
    kept : LibraryPlot
        The plot.
    filename : str
        Where to save (an absolute path); the extension picks the format, as in the
        library's own ``ggsave`` / ``save``; PNG when there is none.
    size : tuple of (float, float)
        Width and height in pixels.

    Returns
    -------
    str
        The path written (with ``.png`` added when it had no extension).

    Raises
    ------
    ValueError
        When the library cannot write that format.
    """
    width, height = size
    if not os.path.splitext(filename)[1]:
        filename = f"{filename}.png"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if kept.library == "lets-plot":
            from lets_plot import ggsave

            return ggsave(cast("LetsPlot", kept.plot), filename, w=width, h=height, unit="px")
        cast("plotnine.ggplot", kept.plot).save(
            filename,
            width=width / DPI,
            height=height / DPI,
            units="in",
            dpi=round(DPI),
            verbose=False,
        )
    return filename


def styled_lets_plot(plot: LetsPlot, style: Literal["dark", "light", "none"]) -> LetsPlot:
    """Dress a lets-plot plot for the pane, as ``style.styled`` dresses ggrust plots.

    ``"dark"`` and ``"light"`` add the high-contrast flavor and transparent plot and
    legend backgrounds, and drop the colors the plot's theme gives to text (so the
    flavor's show); a plot that picks its own flavor, or ``"none"``, is left alone.

    Parameters
    ----------
    plot : PlotSpec or SupPlotsSpec
        A lets-plot plot; it is not changed.
    style : {"dark", "light", "none"}
        The pane look.

    Returns
    -------
    PlotSpec or SupPlotsSpec
        A new plot, or ``plot`` itself when left alone.
    """
    from lets_plot import (
        element_rect,
        flavor_high_contrast_dark,
        flavor_high_contrast_light,
        theme,
    )

    if style == "none" or "flavor" in _theme_of(plot):
        return plot
    flavor = flavor_high_contrast_dark() if style == "dark" else flavor_high_contrast_light()
    transparent = theme(
        plot_background=element_rect(fill="transparent"),
        legend_background=element_rect(fill="transparent"),
    )
    return _without_text_colors(plot) + flavor + transparent


def _theme_of(plot: LetsPlot) -> dict[str, object]:
    theme = plot.as_dict().get("theme")
    return theme if isinstance(theme, dict) else {}


# Theme options holding a text element: ``text``, ``plot_title``, ``axis_text_x``, ...
_TEXT_ELEMENT = re.compile(r"(?:^|_)(?:text|title|subtitle|caption|tag)(?:_|$)")


def _without_text_colors(plot: LetsPlot) -> LetsPlot:
    """Return a copy of a lets-plot plot without the colors its theme gives to text.

    Figures of a grid get the same, except those with a flavor of their own.
    """
    copied = type(plot).duplicate(plot)
    properties = copied.props()
    theme = properties.get("theme")
    if isinstance(theme, dict):
        properties["theme"] = {
            key: (
                {name: value for name, value in element.items() if name != "color"}
                if isinstance(element, dict) and _TEXT_ELEMENT.search(key)
                else element
            )
            for key, element in theme.items()
        }
    figures = getattr(copied, "_SupPlotsSpec__figures", None)  # a grid's (lets-plot's own name)
    if isinstance(figures, list):
        copied._SupPlotsSpec__figures = [
            _without_text_colors(figure)
            if figure is not None
            and library_of(figure) is not None
            and "flavor" not in _theme_of(figure)
            else figure
            for figure in figures
        ]
    return copied


# The leaf themeables plotnine's pane theme sets, each only when the plot shows it.
_TEXTS = (
    "plot_title",
    "plot_subtitle",
    "plot_caption",
    "plot_tag",
    "axis_title_x",
    "axis_title_y",
    "axis_text_x",
    "axis_text_y",
    "legend_title",
    "legend_text",
    "strip_text_x",
    "strip_text_y",
)
_BACKGROUNDS = ("plot_background", "panel_background", "legend_background", "legend_key")
_GRID_LINES = ("panel_grid_major_x", "panel_grid_major_y")
_MINOR_GRID_LINES = ("panel_grid_minor_x", "panel_grid_minor_y")
_AXIS_LINES = ("axis_line_x", "axis_line_y", "axis_ticks_major_x", "axis_ticks_major_y")
_STRIPS = ("strip_background_x", "strip_background_y")


def plotnine_pane_theme(own: plotnine.theme, style: Literal["dark", "light"]) -> plotnine.theme:
    """Return the theme that dresses a plotnine plot for the pane, on top of ``own``.

    Text and axis lines take the look's foreground (colors the plot gives them
    included, as ggrust plots get); plot, panel and legend backgrounds become
    transparent; grid lines and facet strips get the look's faint gray. Only what
    ``own`` shows is set: a blank element (``theme_classic``'s grid) stays blank.

    Parameters
    ----------
    own : plotnine theme
        The plot's theme (``plot.theme``).
    style : {"dark", "light"}
        For a dark or light terminal.

    Returns
    -------
    plotnine theme
        A theme to add to the plot.
    """
    from plotnine import element_line, element_rect, element_text, theme

    foreground = FOREGROUNDS[style]
    blank = own.T.is_blank
    elements: dict[str, object] = {}
    for name in _TEXTS:
        if not blank(name):
            elements[name] = element_text(color=foreground)
    for name in _BACKGROUNDS:
        if not blank(name):
            elements[name] = element_rect(fill="none")
    for name in _GRID_LINES:
        if not blank(name):
            elements[name] = element_line(color=GRIDS[style])
    for name in _MINOR_GRID_LINES:
        if not blank(name):
            elements[name] = element_line(color=MINOR_GRIDS[style])
    for name in _AXIS_LINES:
        if not blank(name):
            elements[name] = element_line(color=foreground)
    for name in _STRIPS:
        if not blank(name):
            elements[name] = element_rect(fill=STRIPS[style])
    if not blank("panel_border"):
        elements["panel_border"] = element_rect(color=foreground, fill="none")
    return theme(**elements)
