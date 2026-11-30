"""The ``ggtui`` console command: checks the platform, then runs the workspace app.

``ggtui`` opens the app in the current terminal, ``ggtui --demo`` with a few
example plots, and ``ggtui run script.py [--watch]`` with the script run in its
console (again on every save with ``--watch``). The app needs a POSIX terminal, so
on Windows ``ggtui`` exits with a message instead of a traceback.
"""

from __future__ import annotations

import os
import sys

_WINDOWS_MESSAGE = (
    "ggtui: the workspace needs macOS or Linux (a POSIX terminal with Kitty "
    "graphics, such as Ghostty); it does not run on Windows"
)


def main(arguments: list[str] | None = None) -> None:
    """Run the ``ggtui`` command.

    Parameters
    ----------
    arguments : list of str or None, default=None
        The command-line arguments; ``sys.argv[1:]`` when None.

    Raises
    ------
    SystemExit
        On Windows and for an unknown option (code 1 or 2, with a message), after
        ``--help`` and ``--version``, and for a script that cannot run.
    """
    from ggtui import __version__

    arguments = sys.argv[1:] if arguments is None else arguments
    if arguments[:1] in (["-h"], ["--help"]):
        print(usage(__version__))
        return
    if arguments[:1] == ["--version"]:
        print(f"ggtui {__version__}")
        return
    if os.name == "nt" or sys.platform == "win32":
        sys.exit(_WINDOWS_MESSAGE)
    if arguments in ([], ["--demo"]):
        from ggtui.app import main as run_app

        run_app(arguments)
    elif arguments[:1] == ["run"]:
        from ggtui.app import main as run_app
        from ggtui.errors import ScriptError

        try:
            run_app(arguments)
        except ScriptError as error:
            sys.exit(f"ggtui: {type(error).__name__}: {error}")
    else:
        print(f"ggtui: unknown arguments {' '.join(arguments)!r}\n", file=sys.stderr)
        print(usage(__version__), file=sys.stderr)
        sys.exit(2)


def usage(version: str) -> str:
    """Return the ``ggtui --help`` text.

    Parameters
    ----------
    version : str
        ggtui's version.

    Returns
    -------
    str
        The usage text.
    """
    return f"""\
ggtui {version}: a terminal workspace for ggrust plots

usage: ggtui [--demo | run SCRIPT [--watch]]
       ggtui --version | --help

  ggtui             open the workspace in this terminal: console left, Plots, Data
                    and Help tabs right (best in a terminal with Kitty graphics,
                    such as Ghostty, Kitty or WezTerm)
  ggtui --demo      the same, with a few example plots
  ggtui run script.py [--watch]
                    the same, with script.py run in the console; --watch runs it
                    again on every save (from any editor) and its new plots replace
                    the last run's"""
