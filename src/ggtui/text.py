"""Small text helpers shared by the app, the editor and the kernel.

``dedent_block`` (a pasted block without its shared indent) and ``duration`` (a
short run time). No terminal I/O and no Textual, so the kernel can import it.
"""

from __future__ import annotations

import textwrap


def dedent_block(source: str) -> str:
    """Remove the leading whitespace every line of a block shares.

    Lines copied back from the REPL's own history carry the blank continuation prompt
    (a blank continuation prompt), and Python refuses a top-level block that starts indented.
    Valid top-level code never shares an indent, so this never changes code that ran.

    Parameters
    ----------
    source : str
        The block as typed or pasted.

    Returns
    -------
    str
        The block without the shared indent; unchanged when its first line is not indented.
    """
    first = next((line for line in source.splitlines() if line.strip()), "")
    if not first[:1].isspace():
        return source
    return textwrap.dedent(source)


def duration(seconds: float) -> str:
    """Return a short run time: ``0.24s``, ``12.3s``, ``2m 05s``."""
    if seconds < 10:
        return f"{seconds:.2f}s"
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, rest = divmod(round(seconds), 60)
    return f"{minutes}m {rest:02d}s"
