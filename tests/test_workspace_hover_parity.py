"""ggtui's hover lookup (``ggtui/hover.py``) against the HTML runtime's.

``HoverIndex.lookup`` is a Python copy of ``lookup`` in ggrust's ``js/ggrust.js``,
pinned in ``tests/pinned/ggrust.js`` with the ggrust version it came from
(``PINNED_GGRUST``). These tests catch drift between the two: the constants must be
equal, and the same cursor positions over the same payloads (from
``ggrust.to_png_with_tooltips``, as the kernel sends them) must find the same
targets in both, the runtime run by node. They skip when the installed ggrust is
newer than the pin, so a new ggrust release asks for a re-pin (see
``tests/pinned/README.md``) instead of silently testing an old runtime. (No geom
makes polygon targets yet, so the polygon rule is covered by the hand-written
payload in ``test_workspace_app.py`` only.)
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import ggrust
import numpy as np
import pytest
from ggrust import (
    aes,
    geom_bar,
    geom_line,
    geom_point,
    geom_tile,
    ggplot,
    ggsize,
    to_png_with_tooltips,
)
from ggrust.plot.core import PlotSpec

from ggtui import hover
from ggtui.hover import HoverIndex

RUNTIME = Path(__file__).resolve().parent / "pinned" / "ggrust.js"
PINNED_GGRUST = "1.1.0"  # the ggrust version ``RUNTIME`` was copied from


def _release(version: str) -> tuple[int, ...]:
    """Return the numeric release part of a version string (``1.2.0rc1`` -> (1, 2, 0))."""
    found = re.match(r"\d+(?:\.\d+)*", version)
    return tuple(int(part) for part in found.group(0).split(".")) if found else ()


pytestmark = pytest.mark.skipif(
    _release(ggrust.__version__) > _release(PINNED_GGRUST),
    reason=(
        f"installed ggrust {ggrust.__version__} is newer than the pinned runtime "
        f"(tests/pinned/ggrust.js, ggrust {PINNED_GGRUST}): re-pin it, see "
        "tests/pinned/README.md"
    ),
)
WIDTH, HEIGHT = 400, 300  # layout pixels of every plot here
STEP = 3  # px between sampled cursor positions

TOLERANCE = 0.05  # px: float64 sums in a different order differ far below this
Hit = tuple[float, float]  # the point a tooltip points at


def test_constants_match_the_runtime() -> None:
    """POINT_REACH, CUTOFF, AREA_DISTANCE and CELL are the runtime's values."""
    source = RUNTIME.read_text(encoding="utf-8")
    for name in ("POINT_REACH", "CUTOFF", "AREA_DISTANCE", "CELL"):
        found = re.search(rf"^\s*var {name} = ([0-9.]+);", source, re.MULTILINE)
        assert found, f"{name} is no longer a 'var' in the pinned ggrust.js"
        assert float(found.group(1)) == getattr(hover, name), name


def _plots() -> dict[str, PlotSpec]:
    """One plot per lookup kind the runtime has, plus a layered and a dense one."""
    rng = np.random.default_rng(7)
    scatter = {"x": rng.normal(size=60).tolist(), "y": rng.normal(size=60).tolist()}
    dense = {"x": rng.normal(size=5000).tolist(), "y": rng.normal(size=5000).tolist()}
    days = {
        "day": [1, 2, 3, 4, 5, 6] * 2,
        "sales": [3, 5, 4, 7, 6, 8, 2, 3, 5, 4, 6, 5],
        "shop": ["north"] * 6 + ["south"] * 6,
    }
    fruit = {"fruit": ["apple", "pear", "plum", "fig"] * 3, "basket": list("aaaabbbbcccc")}
    grid = {
        "column": [x for x in range(4) for _ in range(3)],
        "row": [y for _ in range(4) for y in range(3)],
        "value": list(range(12)),
    }
    size = ggsize(WIDTH, HEIGHT)
    return {
        "points (nearest)": ggplot(scatter, aes("x", "y")) + geom_point(size=4) + size,
        "dense points (grid index)": ggplot(dense, aes("x", "y")) + geom_point() + size,
        "stacked bars (hover_x rects)": ggplot(fruit, aes("fruit", fill="basket"))
        + geom_bar()
        + size,
        "lines (hover_x vertices)": ggplot(days, aes("day", "sales", color="shop"))
        + geom_line()
        + size,
        "tiles (hover rects)": ggplot(grid, aes("column", "row", fill="value"))
        + geom_tile()
        + size,
        "points over lines (closest layer)": ggplot(days, aes("day", "sales", color="shop"))
        + geom_line()
        + geom_point(size=5)
        + size,
    }


def _payload(plot: PlotSpec) -> str:
    """The hover payload of ``plot`` as the workspace kernel builds it."""
    return json.dumps(to_png_with_tooltips(plot, scale=2.0).tooltips)


def _cursors() -> list[tuple[float, float]]:
    """Cursor positions over the whole plot, off the pixel grid as a mouse is."""
    return [(x + 0.37, y + 0.61) for x in range(0, WIDTH, STEP) for y in range(0, HEIGHT, STEP)]


def _python_hits(payload: str, cursors: list[tuple[float, float]]) -> list[list[Hit]]:
    """The targets ``HoverIndex.lookup`` finds at every cursor."""
    index = HoverIndex(payload)
    return [[(tip.x, tip.y) for tip in index.lookup(x, y)] for x, y in cursors]


def _same(mine: list[Hit], theirs: list[Hit]) -> bool:
    """Whether two cursors' hits are the same targets, in the same order."""
    return len(mine) == len(theirs) and all(
        abs(a - c) <= TOLERANCE and abs(b - d) <= TOLERANCE
        for (a, b), (c, d) in zip(mine, theirs, strict=True)
    )


def _runtime_hits(
    payload: str, cursors: list[tuple[float, float]], folder: Path
) -> list[list[Hit]]:
    """The targets the runtime's ``window.ggrust.lookup`` finds at every cursor (node)."""
    data = folder / "cases.json"
    data.write_text(json.dumps({"payload": json.loads(payload), "cursors": cursors}))
    script = (
        "global.window = {}; global.document = {};"
        f"eval(require('fs').readFileSync({json.dumps(str(RUNTIME))}, 'utf8') + '(\"test\")');"
        f"const cases = JSON.parse(require('fs').readFileSync({json.dumps(str(data))}, 'utf8'));"
        "const plot = { layers: cases.payload.layers };"
        "const found = cases.cursors.map(([x, y]) => {"
        "  const result = window.ggrust.lookup(plot, x, y);"
        f"  return result ? result.hits.slice(0, {hover.MAX_HITS})"
        "    .map((h) => [h.x, h.y]) : [];"
        "});"
        "console.log(JSON.stringify(found));"
    )
    output = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, check=True, timeout=60
    )
    return [[(x, y) for x, y in hits] for hits in json.loads(output.stdout)]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
@pytest.mark.parametrize("name", list(_plots()))
def test_python_lookup_finds_what_the_runtime_finds(name: str, tmp_path: Path) -> None:
    """At every sampled cursor, both lookups find the same targets (or both none)."""
    payload = _payload(_plots()[name])
    assert json.loads(payload)["layers"], "the plot has no hover targets"
    cursors = _cursors()
    python = _python_hits(payload, cursors)
    runtime = _runtime_hits(payload, cursors, tmp_path)
    found = sum(bool(hits) for hits in runtime)
    assert found > len(cursors) // 50, f"only {found} cursors hit anything"
    differences = [
        (cursor, mine, theirs)
        for cursor, mine, theirs in zip(cursors, python, runtime, strict=True)
        if not _same(mine, theirs)
    ]
    assert not differences, f"{len(differences)} cursors differ, first: {differences[:3]}"


def test_the_kernel_answers_hover_from_the_render_it_sent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``tooltips`` after a render reuses that build's payload; an old render builds again."""
    import socket

    from ggrust import PngWithTooltips

    from ggtui import worker as worker_module

    builds: list[str] = []
    real = ggrust.to_png_with_tooltips

    def counted(plot: PlotSpec, *, scale: float = 2.0) -> PngWithTooltips:
        builds.append("build")
        return real(plot, scale=scale)

    monkeypatch.setattr(ggrust, "to_png_with_tooltips", counted)
    left, right = socket.socketpair()
    try:
        kernel = worker_module._Worker(left)
        sent: list[tuple[dict[str, object], bytes]] = []
        monkeypatch.setattr(
            kernel, "send", lambda header, payload=b"": sent.append((header, payload))
        )
        kernel.plots = [_plots()["points (nearest)"]]
        kernel.size = (800, 600)
        kernel.render(0)
        assert len(builds) == 1
        png = sent[-1][1]
        kernel.send_tooltips(0, (800, 600), kernel.style)
        assert len(builds) == 1, "the hover payload was built a second time"
        header, payload = sent[-1]
        assert header["kind"] == "tooltips" and "error" not in header
        assert json.loads(payload)["layers"][0]["targets"]["kind"] == "points"
        assert png.startswith(b"\x89PNG")
        for width in range(100, 100 + worker_module.KEPT_TOOLTIPS * 10, 10):
            kernel.size = (width, 600)
            kernel.render(0)
        assert len(kernel.tooltips) == worker_module.KEPT_TOOLTIPS
        kernel.send_tooltips(0, (800, 600), kernel.style)  # dropped: built again
        assert len(builds) == 2 + worker_module.KEPT_TOOLTIPS
        assert sent[-1][1] == payload
    finally:
        left.close()
        right.close()
