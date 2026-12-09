"""The workspace's kernel: runs code in its own namespace and renders plots.

Started by the app as ``python -m ggtui.worker <fd>`` with one end of a
socket pair. It answers one request at a time. Every request may carry the pane's
``width`` and ``height`` (device pixels), the plot ``style`` and the ``current``
plot (the one on screen), which the kernel remembers.

- ``run`` (``code``): runs a block; streams ``stream`` messages (stdout/stderr
  text), sends a ``plot`` message with PNG bytes (and the plot's ``title``) for
  every plot value of a top-level expression, then ``done`` (``repr`` of the last
  value, ``error`` traceback text or None, ``seconds``).
- ``help`` (``name``): looks a dotted name up (nothing is called), sends ``help``
  (``title``, ``text``) and ``done``.
- ``render`` (``plot``): re-renders a plot it holds, answered by ``plot``, or by
  ``render_error`` (``plot``, ``error``).
- ``tooltips`` (``plot``, ``plot_size``, ``plot_style``): sends ``tooltips`` with
  the plot's hover payload as rendered at that size and style, for hover in the
  app. Every render builds the PNG and this payload together
  (``ggrust.to_png_with_tooltips``), so the targets are those of the
  PNG on screen; the kernel keeps the payloads of its last ``KEPT_TOOLTIPS``
  renders and builds again only for an older one.
- ``adopt`` (``spec_file``, ``restore``): loads a plot saved by an earlier kernel
  (a pickle this kernel's app keeps in its session directory), keeps it and renders
  it, answered by ``plot`` or ``render_error``, both with ``restore`` echoed.

matplotlib (and so seaborn) figures are plots too (see ``figures``): after every
block the kernel sends the figures it made or drew on, and ``plt.show()``,
``show(fig)`` or a figure as a top-level expression send them at once. They are
re-drawn at the pane's size and look like ggrust plots, without hover tooltips.
So are plotnine and lets-plot plots (see ``library_plots``): as a top-level
expression, with ``show(p)`` or with their own ``p.show()``.

A request may also carry ``preview`` (``[columns, rows]``, for a terminal without
Kitty graphics): every ``plot`` message is then followed by ``preview`` (``plot``,
``columns``, ``rows``, ``style``) with a tiny PNG of one pixel per half cell.

A ``run`` may carry ``filename`` (a script's path: tracebacks name its lines, and
its folder is importable). Before every ``done`` of a ``run``, and once after
``ready``, the kernel sends ``variables`` (``items``: the user's names, see
``variables.describe``). When ``GGTUI_SPECS`` names a folder, every new
plot is also pickled there (when small enough) and its ``plot`` message says where
(``spec_file``), so the app can have it re-rendered after a restart.

The console's commands (``show``, ``help``, ``last``, ``save``, ``style``,
``clear``, ``edit``, ``browse``) send ``table``, ``help``, ``style``, ``clear`` and
``edit`` (``path``) messages to the app; ``browse`` writes an HTML page and opens
the browser itself.
SIGINT interrupts running code (``KeyboardInterrupt``), never a message being
sent. This module does not know the UI.
"""

from __future__ import annotations

import ast
import builtins
import contextlib
import io
import json
import os
import signal
import socket
import sys
import threading
import time
import traceback
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Literal, cast

from ggtui import figures, library_plots, protocol
from ggtui.errors import WorkspaceError
from ggtui.figures import KeptFigure, SentFigures, figure_of, render_figure, save_figure
from ggtui.library_plots import LibraryPlot, library_plot, render_library_plot, save_library_plot
from ggtui.pip_command import PIP_FUNCTION, rewrite_pip_lines, run_pip
from ggtui.style import plot_title, styled
from ggtui.text import dedent_block
from ggtui.variables import Variable, describe, user_names

if TYPE_CHECKING:
    import plotnine
    import polars as pl
    from ggrust.plot.core import PlotSpec
    from ggrust.plot.subplots import SupPlotsSpec
    from lets_plot.plot.core import PlotSpec as LetsPlotSpec
    from lets_plot.plot.subplots import SupPlotsSpec as LetsSupPlotsSpec
    from matplotlib.figure import Figure

    Plot = PlotSpec | SupPlotsSpec | KeptFigure | LibraryPlot

SCALE = 2.0  # device pixels per layout pixel, as in the current pane
MAX_TABLE_ROWS = 10_000  # rows of a frame sent to the Data tab
STYLES = ("dark", "light", "none")
MAX_SPEC_BYTES = 8 << 20  # a plot whose pickle is larger is not saved for re-rendering
KEPT_TOOLTIPS = 4  # hover payloads of the last renders kept (a 100k-point one is ~3 MB)
# Data rows (all frames of a plot, each counted once) above which a plot renders
# without hover: tooltips grow with the rows (1M points: ~39 MB of JSON, ~580 MB peak).
MAX_HOVER_ROWS = 200_000
NO_TOOLTIPS = b'{"layers": []}'  # the payload of a plot rendered without hover
_SHOW = "__ggrust_show__"


class _Worker:
    """The kernel's state: the connection, the user namespace and the plots it made."""

    def __init__(self, connection: socket.socket) -> None:
        self.connection = connection
        self.namespace: dict[str, object] = {"__name__": "__main__"}
        self.plots: list[Plot | None] = []
        self.last: object = None
        self.size = (800, 600)
        self.preview: tuple[int, int] | None = None  # cells of a half-block preview, if wanted
        self.style: Literal["dark", "light", "none"] = "dark"
        self.current: int | None = None
        self.running = False  # SIGINT interrupts only while user code runs
        self.sent_plot: int | None = None  # the plot the last render sent
        # (plot, width, height, style) -> hover payload of that render, newest last
        self.tooltips: dict[tuple[int, int, int, str], bytes] = {}
        self.titles: dict[int, str] = {}  # plot index to its ggtitle text
        self.baseline: dict[str, object] = {}  # the names the console started with
        self.spec_folder = os.environ.get("GGTUI_SPECS") or None
        self.spec_token = f"{os.environ.get('GGTUI_TOKEN', 'kernel')}-{os.getpid()}"
        self.spec_files: dict[int, str] = {}  # plot index to its pickle
        # name -> (value, description): a library or user object bound to the same
        # name as before is not described again (its repr may be slow)
        self.described: dict[str, tuple[object, Variable]] = {}
        # a script's plots of its last run, freed when a new run makes its first plot
        # (the app replaces them the same way)
        self.script_plots: dict[str, list[int]] = {}
        self.script_running: str | None = None
        self.script_new: list[int] | None = None  # this run's plots, once it made one
        self.browse_folder: str | None = None  # pages of browse(), made on first use
        self.sent_figures = SentFigures()  # matplotlib figures sent, to send again if changed

    def interrupt(self, number: int, frame: object) -> None:
        """SIGINT handler: interrupt user code; ignore an interrupt while idle."""
        if self.running:
            raise KeyboardInterrupt

    def send(self, header: protocol.Header, payload: bytes = b"") -> None:
        """Send one message with SIGINT blocked, so an interrupt cannot cut it in half."""
        data = protocol.encode(header, payload)
        old = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
        try:
            self.connection.sendall(data)
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)

    def render(self, index: int, restore: object = None) -> None:
        """Render plot ``index`` at the pane's size in its style and send it.

        ``restore`` (an adopted plot's id in the app) is echoed in the message.
        """
        plot = self.plots[index]
        if plot is None:
            raise WorkspaceError(f"plot {index} was cleared")
        width, height = self.size
        start = time.perf_counter()
        if isinstance(plot, KeptFigure):
            png = render_figure(plot, (width / SCALE, height / SCALE), SCALE, self.style)
        elif isinstance(plot, LibraryPlot):
            png = render_library_plot(plot, (width / SCALE, height / SCALE), SCALE, self.style)
        else:
            png = self.render_with_tooltips(plot, index, (width, height), self.style)
        header: protocol.Header = {
            "kind": "plot",
            "plot": index,
            "width": width,
            "height": height,
            "style": self.style,
            "render_seconds": time.perf_counter() - start,
            "spec_file": self.spec_files.get(index),
            "title": self.title_of(plot, index),
        }
        if restore is not None:
            header["restore"] = restore
        self.send(header, png)
        self.sent_plot = index
        if self.preview is not None:
            try:
                self.send_preview(plot, index)
            except Exception:  # the PNG went out; an empty preview says it failed
                self.send({"kind": "preview", "plot": index, "columns": 0, "rows": 0})

    def send_preview(self, plot: Plot, index: int) -> None:
        """Render ``plot`` tiny, one pixel per half cell of the preview, and send it."""
        columns, rows = self.preview or (1, 1)
        width, height = self.size[0] / SCALE, self.size[1] / SCALE
        scale = min(columns / width, 2 * rows / height)
        if isinstance(plot, KeptFigure):
            png = render_figure(plot, (width, height), scale, self.style)
        elif isinstance(plot, LibraryPlot):
            png = render_library_plot(plot, (width, height), scale, self.style)
        else:
            buffer = io.BytesIO()
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                styled(plot, self.style).to_png(buffer, w=width, h=height, unit="px", scale=scale)
            png = buffer.getvalue()
        self.send(
            {
                "kind": "preview",
                "plot": index,
                "columns": columns,
                "rows": rows,
                "style": self.style,
            },
            png,
        )

    def send_tooltips(
        self, index: int, size: tuple[int, int], style: Literal["dark", "light", "none"]
    ) -> None:
        """Send the hover tooltips of plot ``index`` as rendered at ``size`` in ``style``.

        The payload of that render when it is one of the last ``KEPT_TOOLTIPS``,
        else built again (with its PNG, which is dropped) from the same spec, so
        the targets match the PNG a ``render`` at that size and style sent;
        answered by ``tooltips`` (``plot``, ``width``, ``height``, ``style``,
        ``seconds``, ``error``) with the JSON as payload (empty on error).
        """
        width, height = size
        header: protocol.Header = {
            "kind": "tooltips",
            "plot": index,
            "width": width,
            "height": height,
            "style": style,
        }
        plot = self.plots[index] if 0 <= index < len(self.plots) else None
        start = time.perf_counter()
        try:
            if plot is None:
                raise WorkspaceError(f"plot {index} was cleared")
            key = (index, width, height, style)
            if isinstance(plot, KeptFigure | LibraryPlot):
                payload = NO_TOOLTIPS  # matplotlib, plotnine and lets-plot plots have no hover
            else:
                if key not in self.tooltips:
                    self.render_with_tooltips(plot, index, size, style)
                payload = self.tooltips[key]
        except Exception as caught:
            header["error"] = f"{type(caught).__name__}: {caught}"
            payload = b""
        header["seconds"] = time.perf_counter() - start
        self.send(header, payload)

    def title_of(self, plot: Plot, index: int) -> str:
        """Return the ``ggtitle`` text of plot ``index`` on one line ("" without one).

        Read once per plot (``as_dict`` can be slow on large inline data).
        """
        if isinstance(plot, KeptFigure | LibraryPlot):
            return plot.title
        if index not in self.titles:
            try:
                self.titles[index] = plot_title(plot)
            except Exception:  # a title is a nicety: never fail a render for it
                self.titles[index] = ""
        return self.titles[index]

    def render_with_tooltips(
        self,
        plot: PlotSpec | SupPlotsSpec,
        index: int,
        size: tuple[int, int],
        style: Literal["dark", "light", "none"],
    ) -> bytes:
        """Render ``plot`` at ``size`` (device pixels) in ``style``; keep its hover payload.

        One build gives the PNG and the tooltips (``to_png_with_tooltips``);
        the payload is kept under ``(index, width, height, style)`` for
        ``send_tooltips``, the oldest dropped beyond ``KEPT_TOOLTIPS``. Build
        warnings are dropped (the pane shows the plot, not its warnings).

        Returns
        -------
        bytes
            The PNG.
        """
        from ggrust import ggsize, to_png_with_tooltips

        width, height = size
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            sized = styled(plot, style) + ggsize(width / SCALE, height / SCALE)
            if data_rows(plot) > MAX_HOVER_ROWS:
                buffer = io.BytesIO()
                sized.to_png(buffer, scale=SCALE)
                png, tooltips = buffer.getvalue(), NO_TOOLTIPS
            else:
                result = to_png_with_tooltips(sized, scale=SCALE)
                png, tooltips = result.png, json.dumps(result.tooltips).encode()
        key = (index, width, height, style)
        self.tooltips.pop(key, None)
        self.tooltips[key] = tooltips
        while len(self.tooltips) > KEPT_TOOLTIPS:
            del self.tooltips[next(iter(self.tooltips))]
        return png

    def show_value(self, value: object) -> None:
        """Record the value of a top-level expression; send it to the pane when a plot."""
        self.last = value  # a later None hides an earlier value, as in the REPL
        if _is_plot(value):
            self.add_plot(value)  # ty: ignore[invalid-argument-type]
        elif figures.is_figure(value) and not figures.in_pyplot(value):
            self.add_figure(value)  # one open in pyplot is sent when the block ends
        else:
            self.add_library_plot(value)

    def add_library_plot(self, value: object) -> bool:
        """Keep, render and send a plotnine or lets-plot plot; False for anything else."""
        kept = library_plot(value)
        if kept is None:
            return False
        self.add_plot(kept)
        return True

    def add_figure(self, figure: Figure) -> None:
        """Keep a snapshot of a matplotlib figure (closing it in pyplot), render and send it."""
        kept = KeptFigure.keep(figure)
        self.sent_figures.mark(figure)
        self.add_plot(kept)

    def send_figures(self) -> None:
        """Send the figures made (open in pyplot) or drawn on since they were sent."""
        for figure in self.sent_figures.to_send():
            self.add_figure(figure)

    def add_plot(self, plot: Plot) -> None:
        """Keep ``plot``, render it and send it to the pane."""
        index = len(self.plots)
        self.plots.append(plot)
        if self.script_running is not None:
            if self.script_new is None:  # the run's first plot: free the last run's
                for old in self.script_plots.get(self.script_running, []):
                    if 0 <= old < len(self.plots) - 1:
                        self.plots[old] = None
                self.script_new = []
                self.script_plots[self.script_running] = self.script_new
            self.script_new.append(index)
        try:
            self.save_spec(index, plot)
            self.render(index)
        except BaseException:
            if self.sent_plot != index:  # an interrupt after the send keeps it
                self.plots.pop()  # a plot that never reached the app
                stale = self.spec_files.pop(index, None)  # not the next plot's file
                if stale is not None:
                    with contextlib.suppress(OSError):
                        os.remove(stale)
            raise

    def save_spec(self, index: int, plot: Plot) -> None:
        """Pickle ``plot`` into the spec folder, so a later kernel can re-render it.

        Skipped without a spec folder, for a plot that does not pickle (a lambda in
        it) and for one over ``MAX_SPEC_BYTES``; never raises for those.
        """
        import pickle

        if self.spec_folder is None:
            return
        if isinstance(plot, KeptFigure | LibraryPlot):
            data = plot.pickled  # None: it does not pickle
        else:
            try:
                data = pickle.dumps(plot, protocol=pickle.HIGHEST_PROTOCOL)
            except Exception:  # not picklable: the PNG is still kept by the app
                return
        if data is None or len(data) > MAX_SPEC_BYTES:
            return
        path = os.path.join(self.spec_folder, f"{self.spec_token}-{index}.pickle")
        try:
            with os.fdopen(
                os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb"
            ) as file:
                file.write(data)
        except OSError:
            return
        self.spec_files[index] = path

    def adopt(self, spec_file: str, restore: object) -> None:
        """Load a plot an earlier kernel pickled, keep it and render it."""
        import pickle

        try:
            with open(spec_file, "rb") as file:
                data = file.read()
            plot = pickle.loads(data)  # our own file in the user's data folder
            library = library_plots.library_of(plot)
            if figures.is_figure(plot):
                plot = KeptFigure(data, None, figures.figure_title(plot))
            elif library is not None:
                plot = LibraryPlot(library, plot, data)
            elif not _is_plot(plot):
                raise WorkspaceError(f"{spec_file} holds no plot")
        except Exception as caught:
            self.send({"kind": "render_error", "restore": restore, "error": _traceback(caught)})
            return
        index = len(self.plots)
        self.plots.append(plot)
        self.spec_files[index] = spec_file
        try:
            self.render(index, restore)
        except Exception as caught:
            self.plots[index] = None
            self.send(
                {
                    "kind": "render_error",
                    "plot": index,
                    "restore": restore,
                    "error": _traceback(caught),
                }
            )

    def send_variables(self) -> None:
        """Send the user's names (``variables``) for the Variables tab and completion."""
        items: list[Variable] = []
        described: dict[str, tuple[object, Variable]] = {}
        try:
            names = user_names(self.namespace, self.baseline)
        except Exception:  # a namespace changed by another thread: skip this update
            return
        for name in names:
            value = self.namespace.get(name)
            cached = self.described.get(name)
            if (
                cached is not None
                and cached[0] is value
                and type(value).__module__ != "builtins"
                and cached[1]["kind"] != "plot"
            ):
                item = cached[1]
            else:
                item = describe(name, value, self.plots)  # ty: ignore[invalid-argument-type]
            described[name] = (value, item)
            items.append(item)
        self.described = described
        self.send({"kind": "variables", "items": items})

    def run(self, code: str, filename: str | None = None) -> None:
        """Run a block (or a script, ``filename``) and answer with ``variables`` and ``done``."""
        self.last = None
        source_name = filename or "<console>"
        self.script_running, self.script_new = filename, None
        error: str | None = None
        start = time.perf_counter()
        stdout, stderr = sys.stdout, sys.stderr
        sys.stdout = _Stream(self, "stdout")
        sys.stderr = _Stream(self, "stderr")
        try:
            self.running = True  # from here on, so Ctrl-C while parsing counts too
            try:
                source = code if filename else rewrite_pip_lines(dedent_block(code))
                if filename:
                    folder = os.path.dirname(os.path.abspath(filename))
                    if folder not in sys.path:
                        sys.path.insert(0, folder)  # as ``python script.py`` does
                    self.namespace["__file__"] = filename
                module = _show_every_expression(ast.parse(source, source_name, "exec"))
                exec(compile(module, source_name, "exec"), self.namespace)
            except BaseException as caught:  # the user's error, KeyboardInterrupt included
                if isinstance(caught, SystemExit):
                    error = f"SystemExit: {caught.code}"
                else:
                    error = _traceback(caught, source_name)
            try:  # the figures the block made, even one that failed half way
                self.send_figures()
            except BaseException as caught:  # one that cannot draw, or Ctrl-C while drawing
                failed = _traceback(caught, source_name)
                error = f"{error}\n{failed}" if error else failed
        finally:
            self.running = False
            self.script_running = None
            for stream in (sys.stdout, sys.stderr):
                stream.flush()
            sys.stdout, sys.stderr = stdout, stderr
        shown: str | None = None
        if (
            self.last is not None
            and not _is_plot(self.last)
            and not figures.is_figure(self.last)
            and library_plots.library_of(self.last) is None
        ):
            try:
                shown = repr(self.last)
            except BaseException as caught:  # a repr that raises, even KeyboardInterrupt
                shown = f"<repr failed: {type(caught).__name__}: {caught}>"
        self.send_variables()
        self.send(
            {
                "kind": "done",
                "repr": shown,
                "error": error,
                "seconds": time.perf_counter() - start,
            }
        )

    def help_by_name(self, name: str) -> None:
        """Send the help page of a dotted name in the namespace, then ``done``."""
        from ggtui.completion import _Completer
        from ggtui.pane_pages import help_text

        error = None
        try:
            target = _Completer(self.namespace, lambda: "").lookup(name)
        except Exception:  # a lookup must never take the kernel down
            target = None
        if target is None:
            error = f"NameError: no name {name!r} in the console"
        else:
            try:  # the object's own ``__doc__`` or signature may raise
                title, text = help_text(target)
            except Exception as caught:
                error = _traceback(caught)
            else:
                self.send({"kind": "help", "title": title, "text": text})
        self.send({"kind": "done", "repr": None, "error": error, "seconds": 0.0, "quiet": True})

    def serve(self) -> None:
        """Answer requests until the app closes the connection."""
        signal.signal(signal.SIGINT, self.interrupt)
        self.namespace[_SHOW] = self.show_value
        figures.on_show = self.send_figures  # plt.show()
        library_plots.on_show = self.add_library_plot  # plotnine's and lets-plot's p.show()
        exec("from ggrust import *\nfrom ggrust.data import *", self.namespace)
        self.namespace[PIP_FUNCTION] = run_pip  # what ``%pip`` lines call
        self.namespace.update(Commands(self).names())
        self.baseline = dict(self.namespace)
        self.send({"kind": "ready", "pid": os.getpid()})
        self.send_variables()
        while True:
            try:
                header, _ = protocol.receive(self.connection)
            except (EOFError, OSError, protocol.ProtocolError):
                return
            try:
                self.handle(header)
            except Exception as caught:  # a kernel bug costs one request, not the namespace
                self.send({"kind": "done", "repr": None, "error": _traceback(caught)})

    def handle(self, header: protocol.Header) -> None:
        """Run one request."""
        kind = header.get("kind")
        width, height = header.get("width"), header.get("height")
        if isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0:
            self.size = (width, height)
        style = header.get("style")
        if style in STYLES:
            self.style = style  # ty: ignore[invalid-assignment]
        preview = header.get("preview")
        self.preview = (
            (preview[0], preview[1])
            if isinstance(preview, list)
            and len(preview) == 2
            and all(isinstance(n, int) and 0 < n <= 2000 for n in preview)
            else None
        )
        current = header.get("current")
        self.current = current if isinstance(current, int) else None
        if kind == "run":
            filename = header.get("filename")
            self.run(str(header.get("code", "")), filename if isinstance(filename, str) else None)
        elif kind == "adopt":
            self.adopt(str(header.get("spec_file", "")), header.get("restore"))
        elif kind == "help":
            self.help_by_name(str(header.get("name", "")))
        elif kind == "tooltips":
            index, size = header.get("plot"), header.get("plot_size")
            if (
                isinstance(index, int)
                and isinstance(size, list)
                and len(size) == 2
                and all(isinstance(n, int) and n > 0 for n in size)
            ):
                plot_style = header.get("plot_style")
                self.send_tooltips(
                    index,
                    (size[0], size[1]),
                    plot_style if plot_style in STYLES else self.style,  # ty: ignore[invalid-argument-type]
                )
        elif kind == "render":
            index = header.get("plot")
            if isinstance(index, int) and 0 <= index < len(self.plots):
                try:
                    self.render(index)
                except Exception as caught:
                    self.send({"kind": "render_error", "plot": index, "error": _traceback(caught)})
        else:
            self.send({"kind": "done", "repr": None, "error": f"unknown request {kind!r}"})


class Commands:
    """The console's workspace commands, bound to the kernel.

    The console gets each method as a bare name (``show``, ``help``, ``last``,
    ``save``, ``style``, ``clear``) and all of them as ``pane``.

    Parameters
    ----------
    worker : _Worker
        The kernel the commands talk through.

    Examples
    --------
    >>> show(mpg)                 # the data as a table in the Data tab
    >>> help(geom_point)          # the docstring, formatted, in the Help tab
    >>> last() + theme_bw()       # the plot on screen, to build on
    >>> save("plot.png")          # save it at the pane's size
    >>> style("light")            # restyle plots without a flavor
    >>> clear()                   # empty the plot history
    >>> edit("analysis.py")       # open a script above the console
    >>> browse()                  # the plot on screen, interactive, in the browser
    """

    def __init__(self, worker: _Worker) -> None:
        self._worker = worker

    def __repr__(self) -> str:
        return "\n".join(
            [
                "pane: the workspace's commands",
                "  show(mpg)            a data frame in the Data tab (a plot in Plots)",
                "  help(geom_point)     a docstring, formatted, in the Help tab",
                "  last()               the plot on screen",
                "  save('plot.png')     save it at the pane's size",
                "  style('light')       'dark', 'light' or 'none'",
                "  clear()              empty the plot history",
                "  edit('analysis.py')  open a script above the console (Ctrl-Enter runs)",
                "  browse()             the plot on screen, interactive, in the browser",
            ]
        )

    def names(self) -> dict[str, object]:
        """Return the bare names the console gets, and ``pane``.

        Returns
        -------
        dict of str to object
            ``show``, ``help``, ``last``, ``save``, ``style``, ``clear``, ``edit``,
            ``browse`` and ``pane``.
        """
        return {
            "show": self.show,
            "help": _Help(self),
            "last": self.last,
            "save": self.save,
            "style": self.style,
            "clear": self.clear,
            "edit": self.edit,
            "browse": self.browse,
            "pane": self,
        }

    def show(self, data: object, name: str | None = None) -> None:
        """Show a plot in the Plots tab, or a data frame as a table in the Data tab.

        Parameters
        ----------
        data : plot, matplotlib Figure or Axes, seaborn grid, or data frame
            What to show: a ggrust plot (PlotSpec or SupPlotsSpec); a plotnine
            ``ggplot`` or a lets-plot plot; a figure (an Axes or a seaborn grid shows
            its figure); a polars DataFrame, LazyFrame or Series, or a pandas
            DataFrame.
            Frames send their first 10,000 rows (a LazyFrame collects only those);
            the table says how many rows there are in all.
        name : str or None, default=None
            The table's title; the variable's name when None.

        Raises
        ------
        TypeError
            When ``data`` is neither a plot nor a data frame.
        """
        if _is_plot(data):
            self._worker.add_plot(data)  # ty: ignore[invalid-argument-type]
            return
        if self._worker.add_library_plot(data):
            return
        figure = figure_of(data)
        if figure is not None:
            self._worker.add_figure(figure)
            return
        frame, total, nulls_of_all = _table(data)
        payload = io.BytesIO()
        frame.write_ipc(payload)
        title = name or _variable_name(self._worker.namespace, data) or "data"
        nulls = [int(count) for count in nulls_of_all]
        variable = _variable_name(self._worker.namespace, data)
        header: protocol.Header = {
            "kind": "table",
            "title": title,
            "rows": total,
            "nulls": nulls,
            "variable": variable,
        }
        self._worker.send(header, payload.getvalue())

    def help(self, target: object) -> None:
        """Show ``target``'s signature and docstring in the Help tab.

        Parameters
        ----------
        target : object
            A function, class or other object, such as ``geom_point``.
        """
        from ggtui.pane_pages import help_text

        title, text = help_text(target)
        self._worker.send({"kind": "help", "title": title, "text": text})

    def last(
        self,
    ) -> PlotSpec | SupPlotsSpec | Figure | plotnine.ggplot | LetsPlotSpec | LetsSupPlotsSpec:
        """Return the plot on screen, to build on: ``last() + theme_bw()``.

        Returns
        -------
        PlotSpec, SupPlotsSpec, Figure, plotnine ggplot or lets-plot plot
            The plot as you made it; for a matplotlib figure, a copy of it as it was
            sent (drawing on it and showing it makes a new plot); for a plotnine
            plot, a copy (``p += ...`` on it leaves the plot history alone).

        Raises
        ------
        WorkspaceError
            When no plot of this kernel is on screen (none yet, or one made before
            a restart).
        """
        index = self._worker.current
        plots = self._worker.plots
        plot = plots[index] if index is not None and 0 <= index < len(plots) else None
        if plot is None:
            raise WorkspaceError(
                "no plot of this console is on screen; make one, or pick one with F2/F3 "
                "(plots made before a kernel restart cannot be taken back)"
            )
        if isinstance(plot, KeptFigure):
            return plot.figure()
        if isinstance(plot, LibraryPlot):
            kept = library_plot(plot.plot)  # a fresh copy of a plotnine plot
            assert kept is not None
            return kept.plot
        return plot

    def _shown(self) -> Plot:
        """Return the plot on screen as the kernel keeps it (``last`` explains the error)."""
        self.last()
        plot = self._worker.plots[self._worker.current]  # ty: ignore[invalid-argument-type]
        assert plot is not None
        return plot

    def save(
        self, filename: str | os.PathLike[str], w: float | None = None, h: float | None = None
    ) -> str:
        """Save the plot on screen to ``filename`` at the pane's size (or ``w`` x ``h``).

        The plot is saved as you made it, without the pane's high-contrast look.

        Parameters
        ----------
        filename : str or PathLike
            Where to save; the extension picks the format, as in ``ggsave`` (or
            ``savefig`` for a matplotlib figure, ``save`` for a plotnine plot).
        w, h : float or None, default=None
            Size in pixels; the pane's plot area when None.

        Returns
        -------
        str
            The path written.

        Raises
        ------
        WorkspaceError
            When no plot of this console is on screen.
        """
        from ggrust import ggsave

        plot = self._shown()
        width, height = self._worker.size
        if isinstance(plot, KeptFigure):
            path = os.path.abspath(os.path.expanduser(os.fspath(filename)))
            path = save_figure(plot, path, (w or round(width / SCALE), h or round(height / SCALE)))
            print(f"saved {path}")
            return path
        if isinstance(plot, LibraryPlot):
            path = os.path.abspath(os.path.expanduser(os.fspath(filename)))
            size = (w or round(width / SCALE), h or round(height / SCALE))
            path = save_library_plot(plot, path, size)
            print(f"saved {path}")
            return path
        path = ggsave(
            plot, filename, w=w or round(width / SCALE), h=h or round(height / SCALE), unit="px"
        )
        print(f"saved {path}")
        return path

    def style(self, name: Literal["dark", "light", "none"]) -> None:
        """Set how plots that have no flavor of their own look (F6 cycles them).

        Parameters
        ----------
        name : {"dark", "light", "none"}
            High contrast for a dark or light terminal, or plots as they are.

        Raises
        ------
        ValueError
            When the name is not one of these.
        """
        if name not in STYLES:
            raise ValueError(f"style must be one of {', '.join(map(repr, STYLES))}, got {name!r}")
        self._worker.style = name
        self._worker.send({"kind": "style", "style": name})

    def clear(self) -> None:
        """Empty the plot history (the plots are freed in the kernel too)."""
        self._worker.plots = [None] * len(self._worker.plots)  # numbers stay valid
        self._worker.spec_files.clear()  # the app deletes the files
        self._worker.send({"kind": "clear"})

    def edit(self, path: str | os.PathLike[str]) -> None:
        """Open the script at ``path`` in the Script editor above the console.

        A missing file opens empty and is written on the first save (Ctrl-S).
        Ctrl-Enter sends the statement under the cursor, or the selection, to the
        console.

        Parameters
        ----------
        path : str or PathLike
            The file, relative to the console's working folder.

        Raises
        ------
        TypeError
            When ``path`` is not a path.
        """
        if not isinstance(path, str | os.PathLike):
            raise TypeError(
                f"edit() takes the path of a file, such as edit('analysis.py'); "
                f"got {type(path).__name__}"
            )
        full = os.path.abspath(os.path.expanduser(os.fspath(path)))
        self._worker.send({"kind": "edit", "path": full})

    def browse(self) -> str:
        """Open the plot on screen in the web browser, interactive (tooltips, zoom).

        The page is written at the pane's size to a temporary folder of the workspace
        (deleted when the app quits); when no browser can be opened (over SSH, for
        example) its path is printed.

        Returns
        -------
        str
            The page's path.

        Raises
        ------
        WorkspaceError
            When no plot of this console is on screen, or it is a matplotlib figure
            or a plotnine plot.
        """
        import tempfile
        import webbrowser

        from ggrust import ggsave

        plot = self._shown()
        if isinstance(plot, KeptFigure) or (
            isinstance(plot, LibraryPlot) and plot.library == "plotnine"
        ):
            kind = "a matplotlib figure" if isinstance(plot, KeptFigure) else "a plotnine plot"
            raise WorkspaceError(
                f"browse() opens ggrust and lets-plot plots only: {kind} has no interactive "
                "page; save('plot.svg') saves it for the browser"
            )
        if self._worker.browse_folder is None:  # the app's folder, which it deletes on quit
            folder = os.environ.get("GGTUI_BROWSE") or ""
            if not os.path.isdir(folder):
                folder = tempfile.mkdtemp(prefix="ggtui-browse-")
            self._worker.browse_folder = folder
        index = self._worker.current
        name = f"plot-{index}-{time.time_ns()}.html"
        width, height = self._worker.size
        page = os.path.join(self._worker.browse_folder, name)
        w, h = round(width / SCALE), round(height / SCALE)
        if isinstance(plot, LibraryPlot):  # a lets-plot plot: lets-plot writes its own page
            from lets_plot import ggsave as lets_plot_ggsave

            lets_plot = cast("LetsPlotSpec | LetsSupPlotsSpec", plot.plot)
            path = lets_plot_ggsave(lets_plot, page, w=w, h=h, unit="px")
        else:
            path = ggsave(plot, page, w=w, h=h, unit="px")
        try:
            opened = webbrowser.open(Path(path).as_uri())
        except Exception:  # a broken BROWSER setting is not the plot's fault
            opened = False
        print(
            f"opened {path} in the browser" if opened else f"no browser to open; the page is {path}"
        )
        return path


class _Help:
    """``help`` in the console: help pages in the Help tab; ``help()`` is Python's."""

    def __init__(self, commands: Commands) -> None:
        self.commands = commands

    def __repr__(self) -> str:
        return "Type help(object) for its help in the Help tab (or F1 on a name)."

    def __call__(self, target: object = None, /) -> None:
        """Show ``target``'s help in the Help tab.

        Parameters
        ----------
        target : object, default=None
            What to explain; None explains how to get help (the console cannot run
            Python's interactive help, which reads from stdin).
        """
        if target is None:
            print(repr(self))
            return
        self.commands.help(target)


def _is_plot(value: object) -> bool:
    """Whether ``value`` is a plot or a grid of plots."""
    from ggrust.plot.core import PlotSpec
    from ggrust.plot.subplots import SupPlotsSpec

    return isinstance(value, PlotSpec | SupPlotsSpec)


def data_rows(plot: PlotSpec | SupPlotsSpec) -> int:
    """Return the data rows a plot draws from: every frame in its spec, each counted once.

    Frames are the plot's and its layers' ``data`` (and those of a grid's figures).
    Polars (eager or lazy) and pandas frames count their rows, a dict of columns its
    longest column; anything else counts 0. Nothing is copied.

    Parameters
    ----------
    plot : PlotSpec or SupPlotsSpec
        The plot or grid of plots.

    Returns
    -------
    int
        The total row count.
    """
    seen: set[int] = set()
    total = 0
    stack: list[object] = [plot.as_dict()]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "data" and value is not None:
                    if id(value) not in seen:
                        seen.add(id(value))
                        total += _frame_rows(value)
                elif isinstance(value, dict | list):
                    stack.append(value)
        elif isinstance(node, list):
            stack.extend(node)
    return total


def _frame_rows(data: object) -> int:
    """Return the rows of one ``data`` value (0 when it has no row count).

    A polars LazyFrame runs its query to count (ggrust collects it to draw anyway).
    """
    import polars as pl

    if isinstance(data, pl.LazyFrame):
        return int(data.select(pl.len()).collect().item())
    if isinstance(data, dict):
        lengths = [len(column) for column in data.values() if hasattr(column, "__len__")]
        return max(lengths, default=0)
    height = getattr(data, "height", None)  # polars DataFrame
    if isinstance(height, int):
        return height
    shape = getattr(data, "shape", None)  # pandas DataFrame
    if isinstance(shape, tuple) and shape and isinstance(shape[0], int):
        return shape[0]
    return 0


def _variable_name(namespace: dict[str, object], value: object) -> str | None:
    """Return the name ``value`` has in the console's namespace, if any."""
    for name, candidate in namespace.items():
        if candidate is value and not name.startswith("_"):
            return name
    return None


def _table(data: object) -> tuple[pl.DataFrame, int, list[int]]:
    """Return the rows to show, the row count and each column's null count.

    Null counts are over the whole frame, except for a LazyFrame (its shown rows).

    Raises
    ------
    TypeError
        When ``data`` is no data frame.
    """
    import polars as pl

    if isinstance(data, pl.LazyFrame):  # one run of the query gives the rows and the count
        names = set(data.collect_schema().names())
        count = "__ggrust_rows"
        while count in names:
            count += "_"
        head = data.with_columns(pl.len().alias(count)).head(MAX_TABLE_ROWS).collect()
        total = int(head.get_column(count)[0]) if head.height else 0
        frame = head.drop(count)
        return frame, total, list(frame.null_count().row(0))
    if isinstance(data, pl.DataFrame):
        whole = data
    elif isinstance(data, pl.Series):
        whole = data.to_frame()
    elif type(data).__module__.startswith("pandas"):
        converted = pl.from_pandas(data)
        whole = converted if isinstance(converted, pl.DataFrame) else converted.to_frame()
    else:
        raise TypeError(
            "show takes a plot or a data frame (polars DataFrame, LazyFrame or Series, or "
            f"pandas DataFrame), got {type(data).__name__}"
        )
    nulls = list(whole.null_count().row(0)) if whole.width else []
    return whole.head(MAX_TABLE_ROWS), whole.height, nulls


class _Stream(io.TextIOBase):
    """A text stream that sends complete lines to the app as ``stream`` messages.

    A partial line waits for its newline, ``flush`` or the end of the run.
    """

    def __init__(self, worker: _Worker, name: str) -> None:
        self.worker = worker
        self.name = name
        self.pending = ""

    def write(self, text: str) -> int:
        self.pending += text
        if "\n" in self.pending:
            lines, self.pending = self.pending.rsplit("\n", 1)
            self.worker.send({"kind": "stream", "name": self.name, "text": lines + "\n"})
        return len(text)

    def flush(self) -> None:
        if self.pending:
            text, self.pending = self.pending, ""
            self.worker.send({"kind": "stream", "name": self.name, "text": text})

    def writable(self) -> bool:
        return True


def _show_every_expression(module: ast.Module) -> ast.Module:
    """Wrap each top-level expression as ``__ggrust_show__(x)``, keeping line numbers."""
    body: list[ast.stmt] = []
    for statement in module.body:
        if isinstance(statement, ast.Expr):
            call = ast.Call(ast.Name(_SHOW, ast.Load()), [statement.value], [])
            statement = ast.copy_location(ast.Expr(ast.copy_location(call, statement)), statement)
        body.append(statement)
    return ast.fix_missing_locations(ast.Module(body, module.type_ignores))


def _traceback(error: BaseException, source_name: str = "<console>") -> str:
    """Format ``error`` with only the frames of the user's code.

    That is the console's, or a script's (``source_name``) and the modules beside it
    (not installed packages, even in a ``.venv`` there).
    """
    frames = traceback.extract_tb(error.__traceback__)
    folder = (
        os.path.dirname(os.path.abspath(source_name)) + os.sep
        if source_name != "<console>"
        else None
    )
    user = [
        frame
        for frame in frames
        if frame.filename in ("<console>", source_name)
        or (
            folder is not None
            and os.path.abspath(frame.filename).startswith(folder)
            and "site-packages" not in frame.filename
        )
    ]
    lines = ["Traceback (most recent call last):\n", *traceback.format_list(user)] if user else []
    return "".join(lines + traceback.format_exception_only(error)).rstrip()


def main() -> None:
    """Serve the app on the socket whose file descriptor is the first argument."""
    connection = socket.socket(fileno=int(sys.argv[1]))
    figures.use_backend_on_import()
    library_plots.patch_show_on_import()
    threading.Thread(target=_exit_with_parent, args=(os.getppid(),), daemon=True).start()
    builtins.input = _no_input  # ty: ignore[invalid-assignment]
    _Worker(connection).serve()


def _no_input(prompt: object = "") -> str:
    """``input()`` in the console: there is no stdin to read from."""
    raise WorkspaceError("input() cannot read in the workspace console (it has no stdin)")


def _exit_with_parent(parent: int) -> None:
    """Exit when the app is gone (killed, window closed), even while user code runs."""
    while os.getppid() == parent:
        time.sleep(0.5)
    os._exit(0)


if __name__ == "__main__":
    main()
