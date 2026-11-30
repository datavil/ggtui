"""How the plot pane dresses plots: the pane flavor, and a plot's title on one line.

``styled`` adds a high-contrast flavor (dark or light) and a transparent background
to a plot that picks no flavor of its own; ``plot_title`` reads its ``ggtitle``.
Uses only ggrust's public API. Does no rendering.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Literal

from ggtui.pane_pages import _clean_label

if TYPE_CHECKING:
    from ggrust.plot.core import PlotSpec
    from ggrust.plot.subplots import SupPlotsSpec

PaneStyle = Literal["dark", "light", "none"]
"""How plots without a flavor of their own look in the pane."""


def plot_title(plot: PlotSpec | SupPlotsSpec) -> str:
    """Return the plot's ``ggtitle`` text on one line, or "" when it has none."""
    title = (plot.as_dict().get("ggtitle") or {}).get("text")
    return _clean_label(str(title)) if title else ""


def styled(plot: PlotSpec | SupPlotsSpec, style: PaneStyle) -> PlotSpec | SupPlotsSpec:
    """Dress a plot for the pane, unless it picks its own flavor.

    Parameters
    ----------
    plot : PlotSpec or SupPlotsSpec
        The plot as sent.
    style : {"dark", "light", "none"}
        ``"dark"`` adds ``flavor_high_contrast_dark() + flavor_transparent()``,
        ``"light"`` the light high-contrast flavor, ``"none"`` leaves the plot alone.

    Returns
    -------
    PlotSpec or SupPlotsSpec
        A new plot; ``plot`` itself is unchanged.
    """
    from ggrust import flavor_high_contrast_dark, flavor_high_contrast_light, flavor_transparent

    theme = plot.as_dict().get("theme") or {}
    if style == "none" or "flavor" in theme:
        return plot
    flavor = flavor_high_contrast_dark() if style == "dark" else flavor_high_contrast_light()
    return _without_text_colors(plot) + flavor + flavor_transparent()


# Theme options holding a text element: ``text``, ``plot_title``, ``axis_text_x``, ...
_TEXT_ELEMENT = re.compile(r"(?:^|_)(?:text|title|subtitle|caption|tag)(?:_|$)")


def _without_text_colors(plot: PlotSpec | SupPlotsSpec) -> PlotSpec | SupPlotsSpec:
    """Return ``plot`` without the colors its theme gives to text, so the flavor's show.

    A flavor only colors what the theme leaves unset, so text a plot colors itself
    (cellestial's near-black ``#1f1f1f``) would stay dark on the dark pane. Figures of
    a grid get the same, except those with a flavor of their own. ``plot`` is unchanged.
    """
    from ggrust.plot.core import PlotSpec

    def strip(theme: dict[str, object]) -> dict[str, object]:
        return {
            key: (
                {name: value for name, value in element.items() if name != "color"}
                if isinstance(element, dict) and _TEXT_ELEMENT.search(key)
                else element
            )
            for key, element in theme.items()
        }

    if isinstance(plot, PlotSpec):
        copy = PlotSpec.duplicate(plot)
    else:
        copy = plot
        for cell, figure in enumerate(plot.figures):
            if figure is not None and "flavor" not in (figure.as_dict().get("theme") or {}):
                copy = copy.with_figure(cell, _without_text_colors(figure))
        copy = type(plot).duplicate(copy)
    theme = copy.props().get("theme")
    if isinstance(theme, dict):
        copy.props()["theme"] = strip(theme)
    return copy
