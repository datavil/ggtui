"""ggtui's boundary with ggrust: public names only.

ggtui depends on ggrust's frozen public API (``docs/guide/stability.md`` in ggrust),
so a ggrust release that keeps that promise never breaks it. An AST scan of every
import under ``src/ggtui`` fails on any private ``ggrust._*`` module or ``_name``,
naming the file, line and name. It does not see ``importlib`` or attribute access
(``ggrust._x``); nothing in ggtui uses either.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "ggtui"


def _is_private(part: str) -> bool:
    """Whether a module segment or imported name is private (``_x``, not ``__x__``)."""
    return part.startswith("_") and not (part.startswith("__") and part.endswith("__"))


def _private_part(dotted: str) -> str | None:
    """Return the first private segment of a ggrust module path.

    Parameters
    ----------
    dotted : str
        An absolute module path such as ``ggrust._render`` or ``ggrust.plot.core``.

    Returns
    -------
    str or None
        The private path (``ggrust._render``), or None when the path is public or not
        ggrust at all.
    """
    parts = dotted.split(".")
    if parts[0] != "ggrust":
        return None
    for index, part in enumerate(parts[1:], start=1):
        if _is_private(part):
            return ".".join(parts[: index + 1])
    return None


def boundary_violations(source: str, path: Path) -> list[str]:
    """Return one message per private ggrust import in ``source``.

    Parameters
    ----------
    source : str
        Python source of one ggtui file.
    path : Path
        The file, for the messages.

    Returns
    -------
    list of str
        ``"<path>:<line>: imports private <name>"`` per violation, in source order.
    """
    found: list[tuple[int, str]] = []
    for node in ast.walk(ast.parse(source, filename=str(path))):
        if isinstance(node, ast.Import):
            for alias in node.names:
                private = _private_part(alias.name)
                if private is not None:
                    found.append((node.lineno, private))
        elif isinstance(node, ast.ImportFrom) and not node.level:
            module = node.module or ""
            if not (module == "ggrust" or module.startswith("ggrust.")):
                continue
            for alias in node.names:
                private = _private_part(module)
                if private is None and _private_part(f"{module}.{alias.name}") is not None:
                    private = f"{module}.{alias.name}"
                if private is not None:
                    name = f"{module}.{alias.name}" if private == module else private
                    found.append((node.lineno, name))
    return [f"{path}:{line}: imports private {name}" for line, name in sorted(found)]


def test_ggtui_imports_only_public_ggrust_names() -> None:
    files = sorted(PACKAGE.rglob("*.py"))
    assert files, f"no ggtui files under {PACKAGE}"
    found = [
        message
        for path in files
        for message in boundary_violations(
            path.read_text(encoding="utf-8"), path.relative_to(PACKAGE.parents[1])
        )
    ]
    assert not found, (
        "ggtui imports private ggrust names; use a public name (from ggrust, "
        "ggrust.data, ggrust.plot.core, ...):\n" + "\n".join(found)
    )


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("from ggrust._display import show\n", ["x.py:1: imports private ggrust._display.show"]),
        ("import ggrust._render\n", ["x.py:1: imports private ggrust._render"]),
        ("from ggrust import _ggrust\n", ["x.py:1: imports private ggrust._ggrust"]),
        (
            "from ggrust.plot.core import _helper\n",
            ["x.py:1: imports private ggrust.plot.core._helper"],
        ),
        (
            "from ggrust._render import _engine_input\n",
            ["x.py:1: imports private ggrust._render._engine_input"],
        ),
        (
            "\n\nfrom ggrust._ggrust import render_png_with_tooltips\n",
            ["x.py:3: imports private ggrust._ggrust.render_png_with_tooltips"],
        ),
        ("from ggrust import __version__, to_png_with_tooltips\nimport ggrust.plot.core\n", []),
        ("from .pane_pages import _clean_label\n", []),
        ("from ggtui.completion import _Completer\n", []),
        ("from polars import _private\n", []),
    ],
)
def test_boundary_scan_flags_private_names_with_file_and_line(
    source: str, expected: list[str]
) -> None:
    assert boundary_violations(source, Path("x.py")) == expected
