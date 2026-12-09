"""The ``ggtui`` console command: checks the platform, then runs the workspace app.

``ggtui`` opens the app in the current terminal, ``ggtui --demo`` with a few
example plots, and ``ggtui run script.py [--watch]`` with the script run in its
console (again on every save with ``--watch``). ``--with PACKAGE`` (any number of
times, with any of these) launches ggtui again through ``uv run --with``, so the
packages are there for that run only (uv caches them), on top of ggtui's own Python;
nothing is installed into ggtui's environment. The app needs a POSIX terminal, so on
Windows ``ggtui`` exits with a message instead of a traceback.
"""

from __future__ import annotations

import os
import shutil
import sys

_WINDOWS_MESSAGE = (
    "ggtui: the workspace needs macOS or Linux (a POSIX terminal with Kitty "
    "graphics, such as Ghostty); it does not run on Windows"
)
_NO_UV_MESSAGE = (
    "ggtui: --with needs uv on the PATH (https://docs.astral.sh/uv/). Install uv, or "
    "install the packages into ggtui's environment instead: uv tool install ggtui "
    "--with seaborn, pipx inject ggtui seaborn, or %pip install seaborn in the console"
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
    try:
        packages, arguments = split_with(arguments)
    except ValueError as error:
        print(f"ggtui: {error}\n", file=sys.stderr)
        print(usage(__version__), file=sys.stderr)
        sys.exit(2)
    if arguments[:1] in (["-h"], ["--help"]):
        print(usage(__version__))
        return
    if arguments[:1] == ["--version"]:
        print(f"ggtui {__version__}")
        return
    if os.name == "nt" or sys.platform == "win32":
        sys.exit(_WINDOWS_MESSAGE)
    if arguments not in ([], ["--demo"]) and arguments[:1] != ["run"]:
        print(f"ggtui: unknown arguments {' '.join(arguments)!r}\n", file=sys.stderr)
        print(usage(__version__), file=sys.stderr)
        sys.exit(2)
    from ggtui.app import main as run_app
    from ggtui.app import script_argument
    from ggtui.errors import ScriptError

    try:
        if arguments[:1] == ["run"]:
            script_argument(arguments)  # checked here, before uv installs anything
        if packages:
            uv = shutil.which("uv")
            if uv is None:
                sys.exit(_NO_UV_MESSAGE)
            os.execv(uv, with_command(uv, packages, arguments))  # uv starts ggtui again
            return
        run_app(arguments)
    except ScriptError as error:
        sys.exit(f"ggtui: {type(error).__name__}: {error}")


def split_with(arguments: list[str]) -> tuple[list[str], list[str]]:
    """Take the ``--with PACKAGE`` (or ``--with=PACKAGE``) options out of ``arguments``.

    Parameters
    ----------
    arguments : list of str
        The command-line arguments.

    Returns
    -------
    tuple of (list of str, list of str)
        The packages, in order, and the other arguments.

    Raises
    ------
    ValueError
        When a ``--with`` has no package after it.

    Examples
    --------
    >>> split_with(["--with", "seaborn", "--demo", "--with=plotnine"])
    (['seaborn', 'plotnine'], ['--demo'])
    """
    packages: list[str] = []
    rest: list[str] = []
    words = iter(arguments)
    for word in words:
        if word == "--with":
            package = next(words, "")
        elif word.startswith("--with="):
            package = word.removeprefix("--with=")
        else:
            rest.append(word)
            continue
        if not package or package.startswith("-"):
            raise ValueError("--with needs a package after it, for example: ggtui --with seaborn")
        packages.append(package)
    return packages, rest


def with_command(uv: str, packages: list[str], arguments: list[str]) -> list[str]:
    """Return the ``uv run`` command that starts ggtui again with ``packages`` added.

    uv layers the packages over this Python (``sys.executable``, ggtui's own) in a
    cached environment for this run; ggtui's environment is left as it is.

    Parameters
    ----------
    uv : str
        The ``uv`` executable.
    packages : list of str
        The packages (any requirement uv takes, such as ``seaborn>=0.13``).
    arguments : list of str
        ggtui's other arguments, passed on.

    Returns
    -------
    list of str
        The command, ``uv`` first.
    """
    withs = [part for package in packages for part in ("--with", package)]
    return [
        uv,
        "run",
        "--no-project",
        "--python",
        sys.executable,
        *withs,
        "--",
        "python",
        "-m",
        "ggtui",
        *arguments,
    ]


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

usage: ggtui [--demo | run SCRIPT [--watch]] [--with PACKAGE ...]
       ggtui --version | --help

  ggtui             open the workspace in this terminal: console left, Plots, Data
                    and Help tabs right (best in a terminal with Kitty graphics,
                    such as Ghostty, Kitty or WezTerm)
  ggtui --demo      the same, with a few example plots
  ggtui run script.py [--watch]
                    the same, with script.py run in the console; --watch runs it
                    again on every save (from any editor) and its new plots replace
                    the last run's
  --with PACKAGE    add a package (seaborn, plotnine, lets-plot...) for this run
                    only, through uv run --with; give it again for more packages"""
