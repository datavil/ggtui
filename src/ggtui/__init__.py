"""ggtui: a terminal workspace for ggrust plots, opened by the ``ggtui`` command.

A full-screen Textual app in the current terminal: a console (output log and code
editor) on the left, Plots, Data and Help tabs on the right, and a status line.
Code runs in a separate kernel process (``worker``), which renders every plot of a
block with ggrust at the Plots tab's pixel size. Needs a terminal with Kitty
graphics (Ghostty, Kitty, WezTerm); others get a half-block preview.

Modules: ``app`` (the app), ``editor`` (the code editor), ``completion``
(completion and help lookups), ``views`` (the tabs), ``kitty_image`` (the image
widget), ``terminal`` (terminal probe and cell size), ``kernel`` (the app's side
of the kernel), ``worker`` (the kernel), ``protocol`` (message framing), ``style``
(the pane flavor), ``text`` (small text helpers), ``pane_pages`` (text and table
pages), ``errors`` and ``cli`` (the ``ggtui`` command). The command is the
interface; module contents may change in any 0.x release. ``__version__`` is the
installed package's version (from ``pyproject.toml``).
"""

from importlib.metadata import PackageNotFoundError, version

try:  # pyproject.toml is the one place the version is written
    __version__ = version("ggtui")
except PackageNotFoundError:  # run from a source tree that was never installed
    __version__ = "0+unknown"
