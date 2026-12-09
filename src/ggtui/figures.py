"""matplotlib (and so seaborn) figures in the kernel: find, keep, restyle and render them.

The kernel uses this module to send figures to the Plots tab like ggrust plots:

- ``use_backend_on_import`` makes matplotlib select ``BACKEND`` when the user's
  code imports it: Agg drawing, and a ``plt.show()`` that calls ``on_show``. (Not
  ``MPLBACKEND``: child processes would inherit it, and their matplotlib fail.)
- ``figures_to_send`` lists the figures a block made (open in pyplot) or drew on
  (figures sent before that changed since).
- ``KeptFigure.keep`` takes a snapshot of a figure (a pickle), so a plot in the
  history keeps the look it had when sent, and closes it in pyplot.
- ``render_figure`` draws a snapshot at a size and in a pane look (``restyle``).

matplotlib is never imported here unless the user's code imported it already (or a
kept figure is loaded): ggtui does not depend on it. This module does not talk to the
app and does not know the UI.
"""

from __future__ import annotations

import ast
import copyreg
import importlib.abc
import importlib.machinery
import importlib.util
import io
import itertools
import os
import pickle
import sys
import warnings
import weakref
from collections.abc import Callable
from dataclasses import dataclass
from types import ModuleType
from typing import TYPE_CHECKING, Literal, TypeGuard

if TYPE_CHECKING:
    from matplotlib.figure import Figure
    from matplotlib.legend import Legend

BACKEND = "module://ggtui.matplotlib_backend"
"""The matplotlib backend of the kernel."""

DPI = 100.0  # matplotlib's dots per inch at one device pixel per layout pixel
FOREGROUNDS = {"dark": "#eeeeee", "light": "#1a1a1a"}  # text and axes lines per look

on_show: Callable[[], None] | None = None
"""What ``plt.show()`` calls in the kernel (set by the kernel; None outside it)."""


class _BackendOnImport(importlib.abc.MetaPathFinder):
    """Sets ``BACKEND`` in matplotlib's ``rcParams`` right after ``matplotlib`` loads."""

    def find_spec(
        self, name: str, path: object = None, target: object = None
    ) -> importlib.machinery.ModuleSpec | None:
        if name != "matplotlib":
            return None
        sys.meta_path.remove(self)  # once; and so find_spec below does not find us
        spec = importlib.util.find_spec(name)
        loader = spec.loader if spec is not None else None
        if loader is None or not hasattr(loader, "exec_module"):
            return spec
        exec_module = loader.exec_module

        def exec_and_select(module: ModuleType) -> None:
            exec_module(module)
            module.rcParams["backend"] = BACKEND

        loader.exec_module = exec_and_select
        return spec


def use_backend_on_import() -> None:
    """Make matplotlib use ``BACKEND`` once the user's code imports it (call once)."""
    if "matplotlib" in sys.modules:
        sys.modules["matplotlib"].rcParams["backend"] = BACKEND
    else:
        sys.meta_path.insert(0, _BackendOnImport())


def in_pyplot(figure: Figure) -> bool:
    """Whether ``figure`` is open in pyplot (it is then sent when the block ends)."""
    return figure.canvas.manager is not None


def is_figure(value: object) -> TypeGuard[Figure]:
    """Whether ``value`` is a matplotlib ``Figure`` (False when matplotlib is not loaded)."""
    module = sys.modules.get("matplotlib.figure")
    return module is not None and isinstance(value, module.Figure)


def figure_of(value: object) -> Figure | None:
    """Return the figure of a Figure, an Axes or a seaborn grid (``.figure``), else None.

    An Axes in a subfigure gives the figure the subfigure is in.
    """
    for _ in range(4):  # value, its subfigure, nested subfigures
        if is_figure(value):
            return value
        try:
            value = getattr(value, "figure", None)
        except Exception:  # a property that raises is no figure
            return None
        if value is None:
            return None
    return None


class SentFigures:
    """The figures sent to the pane, so a later change to one sends it again.

    A sent figure is marked not stale; drawing on it (a new line, a title) makes
    matplotlib mark it stale again. Figures are held weakly.
    """

    def __init__(self) -> None:
        self.figures: weakref.WeakSet[Figure] = weakref.WeakSet()

    def mark(self, figure: Figure) -> None:
        """Remember ``figure`` as sent, as it is now."""
        figure.stale = False
        self.figures.add(figure)

    def to_send(self) -> list[Figure]:
        """Return the figures to send after a block: open in pyplot, or sent and changed.

        Returns
        -------
        list of Figure
            pyplot's open figures in their number order, then changed sent ones.
        """
        figures: list[Figure] = []
        if "matplotlib.pyplot" in sys.modules:
            pyplot = sys.modules["matplotlib.pyplot"]
            figures = [pyplot.figure(number) for number in pyplot.get_fignums()]
        changed = [f for f in list(self.figures) if f.stale and f not in figures]
        return figures + changed


@dataclass
class KeptFigure:
    """A figure in the kernel's plot history: a pickled snapshot, or the figure itself.

    Attributes
    ----------
    pickled : bytes or None
        The figure as it was sent; each render loads a fresh copy, so restyling and
        resizing never touch the user's figure. None when it does not pickle (a
        lambda in a tick formatter, for example).
    live : Figure or None
        The user's figure, kept when it does not pickle: it renders as it is now and
        in its own look (no pane restyle).
    title : str
        Its title on one line: the ``suptitle``, else the first axes title.
    """

    pickled: bytes | None
    live: Figure | None
    title: str

    @classmethod
    def keep(cls, figure: Figure) -> KeptFigure:
        """Close ``figure`` in pyplot (as Jupyter's inline backend does) and keep it.

        Parameters
        ----------
        figure : Figure
            The figure to keep.

        Returns
        -------
        KeptFigure
            Its snapshot.
        """
        if "matplotlib.pyplot" in sys.modules:
            sys.modules["matplotlib.pyplot"].close(figure)  # also not restored by unpickle
        title = figure_title(figure)
        try:
            return cls(_dumps(figure), None, title)
        except Exception:  # not picklable: keep the figure itself
            return cls(None, figure, title)

    def figure(self) -> Figure:
        """Return a fresh copy of the snapshot (the figure itself when there is none)."""
        if self.pickled is not None:
            return pickle.loads(self.pickled)
        assert self.live is not None
        return self.live


def _count_reduce(count: itertools.count) -> tuple[type, tuple[object, ...]]:
    """Rebuild an ``itertools.count`` at the value it reached (it has no pickle support)."""
    arguments = ast.literal_eval(repr(count)[len("count") :])  # count(3) or count(3, 2)
    return itertools.count, arguments if isinstance(arguments, tuple) else (arguments,)


def _dumps(figure: Figure) -> bytes:
    """Pickle ``figure``; a category axis's counter (``itertools.count``) included.

    The counter is handled by this pickler only; the global ``copyreg`` is unchanged.
    """
    buffer = io.BytesIO()
    pickler = pickle.Pickler(buffer, protocol=pickle.HIGHEST_PROTOCOL)
    pickler.dispatch_table = {**copyreg.dispatch_table, itertools.count: _count_reduce}
    pickler.dump(figure)
    return buffer.getvalue()


def figure_title(figure: Figure) -> str:
    """Return the figure's title on one line ("" without one).

    The ``suptitle`` when set, else the first axes title that is set.
    """
    try:
        texts = [figure.get_suptitle()] + [axes.get_title() for axes in figure.axes]
    except Exception:  # a title is a nicety
        return ""
    return next((" ".join(text.split()) for text in texts if text and text.strip()), "")


def render_figure(
    kept: KeptFigure,
    size: tuple[float, float],
    scale: float,
    style: Literal["dark", "light", "none"],
) -> bytes:
    """Draw a kept figure as a PNG of ``size`` layout pixels times ``scale``.

    Parameters
    ----------
    kept : KeptFigure
        The figure.
    size : tuple of (float, float)
        Width and height in layout pixels (``DPI`` per inch).
    scale : float
        Device pixels per layout pixel.
    style : {"dark", "light", "none"}
        The pane look (see ``restyle``); a figure kept live renders as it is.

    Returns
    -------
    bytes
        The PNG.
    """
    figure = kept.figure()
    old_size = tuple(figure.get_size_inches())
    figure.set_size_inches(size[0] / DPI, size[1] / DPI)
    look = style if kept.live is None else "none"
    if look != "none":
        restyle(figure, look)
    _fit(kept, figure)
    buffer = io.BytesIO()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # the pane shows the figure, not its warnings
            figure.savefig(
                buffer,
                format="png",
                dpi=DPI * scale,
                facecolor="none" if look != "none" else "auto",
                edgecolor="none" if look != "none" else "auto",
                bbox_inches=None,  # the PNG has the asked size, whatever the user's rcParams
            )
    finally:
        if kept.live is not None:
            figure.set_size_inches(old_size)
            figure.stale = False  # drawn for the pane, not changed by the user
    return buffer.getvalue()


def _fit(kept: KeptFigure, figure: Figure) -> None:
    """Give a copy with no layout engine (and no figure legend) the tight layout.

    So its labels fit the pane's size, not the figure's own. Not for a live figure.
    """
    if kept.live is None and figure.get_layout_engine() is None and not figure.legends:
        figure.set_layout_engine("tight")


def save_figure(kept: KeptFigure, filename: str, size: tuple[float, float]) -> str:
    """Save a kept figure in its own look, laid out as in the pane, at ``size`` pixels.

    Parameters
    ----------
    kept : KeptFigure
        The figure.
    filename : str
        Where to save; the extension picks the format (``savefig.format``, PNG by
        default, when there is none).
    size : tuple of (float, float)
        Width and height in pixels.

    Returns
    -------
    str
        The path written (with the extension matplotlib added, if any).

    Raises
    ------
    ValueError
        When matplotlib cannot write that format.
    """
    from matplotlib import rcParams

    figure = kept.figure()
    old_size = tuple(figure.get_size_inches())
    figure.set_size_inches(size[0] / DPI, size[1] / DPI)
    _fit(kept, figure)
    if not os.path.splitext(filename)[1]:
        filename = f"{filename}.{rcParams['savefig.format']}"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            figure.savefig(filename, dpi=DPI, bbox_inches=None)
    finally:
        if kept.live is not None:
            figure.set_size_inches(old_size)
            figure.stale = False
    return filename


def restyle(figure: Figure, style: Literal["dark", "light"]) -> None:
    """Dress a figure for the pane, as ggrust plots get a high-contrast flavor.

    Backgrounds of the figure, its subfigures, axes and legends become transparent
    when they are gray or white; text in gray or black, and ticks and spines in gray
    or black but not near white (seaborn's hidden ones), take the look's foreground.
    Colors (data, a red label) are left alone. Changes
    ``figure`` in place: call it on a copy.

    Parameters
    ----------
    figure : Figure
        The figure (a copy).
    style : {"dark", "light"}
        For a dark or light terminal.
    """
    from matplotlib.text import Text

    foreground = FOREGROUNDS[style]
    for panel in [figure, *figure.subfigs]:
        if _gray(panel.patch.get_facecolor()):
            panel.patch.set_facecolor("none")
    for axes in figure.axes:
        if _gray(axes.patch.get_facecolor(), lightest=True):
            axes.patch.set_facecolor("none")
        for spine in axes.spines.values():
            if _gray(spine.get_edgecolor()) and not _gray(spine.get_edgecolor(), lightest=True):
                spine.set_edgecolor(foreground)
        for axis in (axes.xaxis, axes.yaxis, getattr(axes, "zaxis", None)):
            if axis is None:
                continue
            ticks = axis.get_major_ticks()
            tick_color = ticks[0].tick1line.get_markeredgecolor() if ticks else None
            if _gray(tick_color) and not _gray(tick_color, lightest=True):
                axis.set_tick_params(which="both", color=foreground)
            if ticks and _gray(ticks[0].label1.get_color()):
                axis.set_tick_params(which="both", labelcolor=foreground)
        legend = axes.get_legend()
        if legend is not None:
            _restyle_legend(legend, foreground)
    for legend in figure.legends:
        _restyle_legend(legend, foreground)
    for text in figure.findobj(Text):
        if _gray(text.get_color()):
            text.set_color(foreground)


def _restyle_legend(legend: Legend, foreground: str) -> None:
    frame = legend.get_frame()
    if _gray(frame.get_facecolor()):
        frame.set_facecolor("none")
    if _gray(frame.get_edgecolor()):
        frame.set_edgecolor(foreground)


def _gray(color: object, lightest: bool = False) -> bool:
    """Whether ``color`` is a gray (black to white; with ``lightest``, only near white)."""
    from matplotlib.colors import to_rgba

    try:
        red, green, blue, alpha = to_rgba(color)  # ty: ignore[invalid-argument-type]
    except ValueError:
        return False
    if alpha == 0 or max(red, green, blue) - min(red, green, blue) > 0.08:
        return False
    return not lightest or (red + green + blue) / 3 > 0.85
