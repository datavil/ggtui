"""``%pip`` and ``!pip`` lines in the console: install packages into the kernel's Python.

The console runs plain Python, not IPython, so these lines are rewritten before a
block runs (``rewrite_pip_lines``) into a call of ``run_pip``, which runs
``uv pip`` (or ``python -m pip`` when uv is not found) against the kernel's own
interpreter. It does not handle other shell commands or magics.
"""

from __future__ import annotations

import importlib
import re
import shlex
import shutil
import subprocess
import sys

PIP_FUNCTION = "_ggtui_pip"
"""The name ``run_pip`` has in the kernel's namespace (hidden from the variables view)."""

RESTART_HINT = (
    "now restart the kernel (F5, clears variables): loaded libraries may miss this change"
)
"""Printed after an install or uninstall."""

# a whole line ``%pip ...`` or ``!pip ...`` (also ``pip3``), kept indentation
_PIP_LINE = re.compile(r"^(?P<indent>[ \t]*)[%!]pip3?(?:[ \t]+(?P<arguments>.*?))?[ \t]*$")


class PipCommandError(RuntimeError):
    """A ``%pip`` line failed: pip or uv exited with an error, or neither could run."""


def rewrite_pip_lines(source: str) -> str:
    """Return ``source`` with each ``%pip ...`` / ``!pip ...`` line turned into a call.

    Parameters
    ----------
    source : str
        A console block.

    Returns
    -------
    str
        The block, with ``%pip install x`` written as ``_ggtui_pip('install x')``;
        other lines are unchanged.

    Examples
    --------
    >>> rewrite_pip_lines("%pip install rich")
    "_ggtui_pip('install rich')"
    """
    lines = []
    for line in source.split("\n"):
        match = _PIP_LINE.match(line)
        if match is None:
            lines.append(line)
            continue
        arguments = match.group("arguments") or ""
        lines.append(f"{match.group('indent')}{PIP_FUNCTION}({arguments!r})")
    return "\n".join(lines)


def pip_command(arguments: str, uv: str | None) -> list[str]:
    """Return the command line for ``pip <arguments>`` in the kernel's interpreter.

    Parameters
    ----------
    arguments : str
        What followed ``%pip``, such as ``"install scanpy"``.
    uv : str or None
        The ``uv`` executable, or None to use ``python -m pip``.

    Returns
    -------
    list of str
        The command, with ``--python`` pointing uv at this interpreter.

    Raises
    ------
    PipCommandError
        When ``arguments`` is empty or cannot be split (an unclosed quote).
    """
    try:
        words = shlex.split(arguments)
    except ValueError as error:
        raise PipCommandError(f"%pip: cannot read {arguments!r}: {error}") from None
    if not words:
        raise PipCommandError("%pip needs a command, for example: %pip install scanpy")
    if uv is None:
        return [sys.executable, "-m", "pip", *words]
    return [uv, "pip", words[0], "--python", sys.executable, *words[1:]]


def run_pip(arguments: str) -> None:
    """Run ``pip <arguments>`` for the kernel's Python and print what it says.

    New packages can be imported right away, but libraries that are already loaded
    may not see the change until the kernel restarts (F5): polars, for one, looks
    for pandas only when it is first imported. An install or uninstall says so.

    Parameters
    ----------
    arguments : str
        What followed ``%pip``, such as ``"install scanpy"``.

    Raises
    ------
    PipCommandError
        When the command cannot run or exits with an error.
    """
    command = pip_command(arguments, shutil.which("uv"))
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as error:
        raise PipCommandError(f"%pip: could not run {command[0]}: {error}") from None
    output = (result.stdout + result.stderr).rstrip()
    if output:
        print(output)
    if result.returncode != 0:
        hint = ""
        if command[1:3] == ["-m", "pip"] and "No module named pip" in output:
            hint = "; install uv (https://docs.astral.sh/uv/) so ggtui can use `uv pip`"
        raise PipCommandError(f"%pip {arguments} failed (exit {result.returncode}){hint}")
    importlib.invalidate_caches()
    if shlex.split(arguments)[0] in ("install", "uninstall"):
        print(RESTART_HINT)
