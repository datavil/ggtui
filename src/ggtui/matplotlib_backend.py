"""The matplotlib backend of the workspace kernel (``figures.BACKEND``).

Figures draw with Agg, as in a script without a display; ``plt.show()`` sends the
open figures to the Plots tab right away (through ``figures.on_show``) instead of
opening a window. Imported by matplotlib only, when the user's code uses pyplot.
This module does not render or keep figures.
"""

from matplotlib.backends.backend_agg import FigureCanvasAgg

from ggtui import figures

FigureCanvas = FigureCanvasAgg


def show(*args: object, block: bool | None = None) -> None:
    """Send pyplot's open figures to the Plots tab (outside the kernel: do nothing).

    Parameters
    ----------
    *args : object
        Ignored (matplotlib passes none).
    block : bool or None, default=None
        Ignored: nothing waits for a window.
    """
    if figures.on_show is not None:
        figures.on_show()
