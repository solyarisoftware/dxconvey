"""The drawing layer: architectural invariants and independent occupied-dot checks.

`docs/tool/figures-requirements.md` §4 says the layer must be callable without a dump:
nothing under `figures/` may import the SysEx model, the report or the command line,
because the day one of them does, a figure can no longer be drawn from plain data by
someone who has none.  That rule has no visible symptom — the tool works the same —
so it is checked here, on the import graph, instead of being trusted.

The other invariants of that section are about a figure's text (width, determinism, the
alphabet of each kind) and they are checked where those figures are produced; the
alphabet is held by the CLI, which offers `--glyphs` on a curve and nowhere else.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LAYER = ROOT / "dxconvey" / "figures"

#: what the layer may not import: the domain below it and the reporting above it
FORBIDDEN = {"bundle", "dx7", "sysex", "report", "cli", "algorithms", "convert",
             "sounds", "taxonomy", "intonation", "microtuning", "scaling", "lfo"}


def _imported_names(path: Path) -> set[str]:
    """The first name of every import of a module (`from .figures.glyphs import x`)."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:                       # a relative import stays inside
                continue
            names.add((node.module or "").split(".")[0])
    return names


@pytest.mark.parametrize("path", sorted(LAYER.glob("*.py")), ids=lambda p: p.name)
def test_the_layer_imports_nothing_above_it(path):
    """A figure is drawn from plain data, so the layer may not reach for a dump."""
    leaked = _imported_names(path) & FORBIDDEN
    assert leaked == set(), f"{path.name} imports {sorted(leaked)}"


def test_adapters_use_the_boxes_primitive_instead_of_drawing_frames():
    """Adapters pass frames to Boxes rather than writing their border glyphs."""
    frame_glyphs = {"┌", "┐", "└", "┘"}
    adapters = ("envelope.py", "lfo.py", "scaling.py", "algorithms.py", "report.py")
    offenders = []
    for name in adapters:
        path = ROOT / "dxconvey" / name
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if not isinstance(node.func, ast.Attribute) or node.func.attr != "write":
                continue
            strings = [child.value for arg in node.args for child in ast.walk(arg)
                       if isinstance(child, ast.Constant) and isinstance(child.value, str)]
            if any(any(glyph in text for glyph in frame_glyphs) for text in strings):
                offenders.append(f"{name}:{node.lineno}")
    assert offenders == [], f"adapters draw frame glyphs directly: {offenders}"


def test_every_public_figure_primitive_has_a_caller():
    """Public figure functions, types, and methods are used by the package."""
    layer_files = sorted(LAYER.glob("*.py"))
    public: list[tuple[str, str]] = []
    for path in layer_files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                public.append((path.name, node.name))
            elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                public.append((path.name, node.name))
                public.extend(
                    (path.name, member.name)
                    for member in node.body
                    if isinstance(member, ast.FunctionDef)
                    and not member.name.startswith("_")
                )

    package_files = sorted((ROOT / "dxconvey").rglob("*.py"))
    calls: set[str] = set()
    aliases: dict[str, set[str]] = {}
    for path in package_files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Attribute):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        aliases.setdefault(node.value.attr, set()).add(target.id)
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Name):
                calls.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                calls.add(node.func.attr)

    missing = [
        f"{module}.{name}"
        for module, name in public
        if name not in calls and not (aliases.get(name, set()) & calls)
    ]
    assert missing == [], f"public figure primitives have no caller: {missing}"


def test_the_primitives_are_not_private_names_of_another_module():
    """`_line`, `_dot_row` and `_spread` lived in `envelope.py` and were imported there.

    The drawing primitives of every figure were kept by the envelope, and the LFO and
    the level scaling imported them by their private names: a module about envelopes
    owning the grid of the whole tool.  They are `figures/canvas.py` now, with public
    names, and this test is the one that notices a return to the old arrangement.
    """
    canvas = (LAYER / "canvas.py").read_text(encoding="utf-8")
    for name in ("line", "dot_row", "spread"):
        assert f"\ndef {name}(" in canvas, name

    offenders = []
    for path in sorted((ROOT / "dxconvey").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        if "from .envelope import" in text and any(
            f"_{name}" in text.split("from .envelope import", 1)[1].split("\n", 1)[0]
            for name in ("line", "dot_row", "spread")
        ):
            offenders.append(path.name)
    assert offenders == [], offenders


# Decode the standard cell layouts, independently of the drawing/line primitives.
def _occupied_dots(grid):
    bits = {
        "braille": ((1, 2, 4, 64), (8, 16, 32, 128)),
        "block": ((1, 2),),
        "dot": ((1, 2, 4),),
    }[grid.glyphs.name]
    return {
        (cx * len(bits) + dx, cy * len(bits[0]) + dy)
        for cy, row in enumerate(grid.canvas)
        for cx, cell in enumerate(row)
        for dx, column in enumerate(bits)
        for dy, bit in enumerate(column)
        if cell & bit
    }


@pytest.mark.parametrize("glyph_name", ["braille", "dot", "block"])
@pytest.mark.parametrize("case", [
    "rise", "fall", "flat", "rise-fall", "fall-rise", "inset",
    "collapsed-column", "collapsed-only", "empty", "single",
])
def test_grid_draw_step_holds_old_value_until_next_point(glyph_name, case):
    from dxconvey.figures.curve import Axis, Grid, Series
    from dxconvey.figures.glyphs import GLYPHS

    grid = Grid(9, 3, GLYPHS[glyph_name])
    right, bottom = grid.dots_x - 1, grid.dots_y - 1
    middle = right // 2
    # Coordinates below are dot positions, not computed by Grid's mapping helpers.
    # The oracle names occupied intervals and boundary columns, not rendered text.
    floor = {(x, bottom) for x in range(right + 1)}
    ceiling = {(x, 0) for x in range(right + 1)}
    end_riser = {(right, y) for y in range(bottom + 1)}
    mid_riser = {(middle, y) for y in range(bottom + 1)}
    cases = {
        "rise": ([(0, bottom), (right, 0)], floor | end_riser),
        "fall": ([(0, 0), (right, bottom)], ceiling | end_riser),
        "flat": ([(0, bottom), (right, bottom)], floor),
        "rise-fall": (
            [(0, bottom), (middle, 0), (right, bottom)],
            {(x, bottom) for x in range(middle + 1)}
            | {(x, 0) for x in range(middle, right + 1)} | mid_riser | end_riser,
        ),
        "fall-rise": (
            [(0, 0), (middle, bottom), (right, 0)],
            {(x, 0) for x in range(middle + 1)}
            | {(x, bottom) for x in range(middle, right + 1)} | mid_riser | end_riser,
        ),
        "inset": (
            [(2, bottom), (right - 2, 0)],
            {(x, bottom) for x in range(2, right - 1)}
            | {(right - 2, y) for y in range(bottom + 1)},
        ),
        "collapsed-column": (
            [(2, bottom), (2.1, 0), (right, 0)],
            {(2, y) for y in range(bottom + 1)} | {(x, 0) for x in range(2, right + 1)},
        ),
        "collapsed-only": (
            [(2, bottom), (2.1, 0)], {(2, y) for y in range(bottom + 1)},
        ),
        # Preserve the existing convention: no segment means no painted dots.
        "empty": ([], set()),
        "single": ([(middle, bottom)], set()),
    }
    positions, expected = cases[case]
    points = [(x, bottom - y) for x, y in positions]
    series = Series(points=points.copy(), step=True)
    grid.draw(series, Axis(0, right), Axis(0, bottom))
    assert _occupied_dots(grid) == expected
    assert series.points == points


@pytest.mark.parametrize("glyph_name", ["braille", "dot", "block"])
@pytest.mark.parametrize("case", ["diagonal", "reverse-diagonal", "flat", "empty", "single"])
def test_grid_draw_linear_keeps_straight_segments(glyph_name, case):
    from dxconvey.figures.curve import Axis, Grid, Series
    from dxconvey.figures.glyphs import GLYPHS

    grid = Grid(9, 3, GLYPHS[glyph_name])
    right, bottom = grid.dots_x - 1, grid.dots_y - 1
    end = min(right, bottom) - 1
    cases = {
        "diagonal": ([(1, 1), (end, end)], {(n, n) for n in range(1, end + 1)}),
        "reverse-diagonal": (
            [(1, end), (end, 1)], {(n, end + 1 - n) for n in range(1, end + 1)},
        ),
        "flat": ([(1, 2), (end, 2)], {(n, 2) for n in range(1, end + 1)}),
        "empty": ([], set()),
        "single": ([(1, 2)], set()),
    }
    positions, expected = cases[case]
    points = [(x, bottom - y) for x, y in positions]
    series = Series(points=points.copy())
    grid.draw(series, Axis(0, right), Axis(0, bottom))
    assert _occupied_dots(grid) == expected
    assert series.points == points
