"""The curve engine: a canvas on an axis, and the rows that frame it.

A ``curve`` answers *how does it vary?*: the axis is continuous and the value exists
between two samples, so the shape is the message.  Four drawings of the tool are
curves — the envelope, the LFO shapes, the level scaling, the pan EG — and until this
module existed each of them carried its own copy of the same four steps:

1. a canvas of cells, and the two functions that map a value to a dot and back;
2. the polyline, joined dot to dot so that the curve has no gaps;
3. the rows, each with its value on the left and its cells on the right;
4. the axis under the drawing, and the row of words below it.

What is here is those four steps and nothing else.  A drawing keeps its own
decoration — the envelope's markers and the level of each segment, the LFO's legend,
the level scaling's break point and its two sentences — because a decoration is what
makes the drawing *that* drawing, and a common function that carried all of them
would be a common function with a dozen switches.

Two ways of sampling a curve are here, because they are a property of the data and not
of the drawing: straight between two samples, and a staircase (the value holds until
the next one, which is what the level scaling does every three keys).  A drawing whose
axis is not linear between two values — the envelope on its amplitude scale — computes
the dots itself and hands them to :meth:`Grid.polyline`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .canvas import dot_row, line
from .glyphs import BRAILLE


@dataclass(frozen=True)
class Series:
    """One curve of a figure: its points, its name, and how the gaps are joined.

    ``step`` draws the value as a staircase (it holds until the next point, which is
    what a model that changes every three keys does); the default joins two points
    with a straight line.  A drawing whose axis is not linear between two values — the
    envelope, on its amplitude scale — computes its dots itself and passes them to
    :meth:`Grid.polyline`.
    """

    points: list[tuple[float, float]] = field(default_factory=list)
    name: str = ""
    step: bool = False


@dataclass(frozen=True)
class Axis:
    """A direction of the grid: its range, the word on its head, the values to label.

    ``ticks`` are the values the left column writes: a drawing that knows them passes
    them, otherwise the axis picks a round step with :func:`tick_values`.
    """

    low: float
    high: float
    label: str = ""
    ticks: tuple[float, ...] = field(default_factory=tuple)


class Grid:
    """The canvas of a figure, and the two mappings every drawing needs.

    An instance knows how many dots it has (``glyphs.dx`` per cell across,
    ``glyphs.dy`` down), maps a value to a dot row and back, and draws a series onto
    itself.  It exists so that the three mappings are written once: a drawing that
    computes its own ``px`` is a drawing that can disagree with its neighbour.
    """

    def __init__(self, width: int, height: int, glyphs=BRAILLE):
        if width < 1 or height < 1:
            raise ValueError("a grid needs at least one cell")
        self.width, self.height, self.glyphs = width, height, glyphs
        self.dots_x = width * glyphs.dx
        self.dots_y = height * glyphs.dy
        self.canvas = [[0] * width for _ in range(height)]

    # -- the two mappings ---------------------------------------------------------
    def column(self, at: float, low: float, high: float) -> int:
        """The dot column of a value on a horizontal axis of ``low`` … ``high``."""
        if high <= low:
            return 0
        return min(self.dots_x - 1, max(0, round((at - low) / (high - low) * (self.dots_x - 1))))

    def cell(self, at: float, low: float, high: float) -> int:
        """The cell column of a value: what an axis mark or a word is aligned to."""
        return min(self.width - 1, self.column(at, low, high) // self.glyphs.dx)

    def row(self, value: float, low: float, high: float) -> int:
        """The dot row of a value on a vertical axis of ``low`` … ``high``."""
        return dot_row(value, low, high, self.dots_y)

    def row_index(self, value: float, low: float, high: float) -> int:
        """The cell row of a value: which line of the drawing it falls on."""
        return self.row(value, low, high) // self.glyphs.dy

    # -- the drawing --------------------------------------------------------------
    def draw(self, series: Series, x: Axis, y: Axis) -> None:
        """One series, joined according to its own way of sampling."""
        points = [(self.column(at, x.low, x.high), self.row(value, y.low, y.high))
                  for at, value in series.points]
        for index, ((xa, ya), (xb, yb)) in enumerate(zip(points, points[1:])):
            if series.step:
                line(self.glyphs, self.canvas, xa, ya, xb, ya)   # the tread
                line(self.glyphs, self.canvas, xb, ya, xb, yb)   # then the riser
            else:
                line(self.glyphs, self.canvas, xa, ya, xb, yb)

    def polyline(self, points: list[tuple[int, int]]) -> None:
        """A curve already reduced to dots, joined dot to dot."""
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            line(self.glyphs, self.canvas, xa, ya, xb, yb)

    def vertical(self, column: int, rows: tuple[int, ...]) -> None:
        """A dotted vertical line: the rows are quarters of a cell (0 is the top)."""
        for y in range(0, self.dots_y - self.glyphs.dy + 1, self.glyphs.dy):
            for quarter in rows:
                self.glyphs.set(self.canvas, column, y + quarter * self.glyphs.dy // 4)

    # -- what comes out -----------------------------------------------------------
    def text(self) -> list[str]:
        """The cells as characters, one string per row."""
        return ["".join(self.glyphs.char(cell) for cell in row) for row in self.canvas]

    def marked(self) -> list[list[bool]]:
        """A copy of the canvas as booleans: the cells a word may not overwrite."""
        return [[bool(cell) for cell in row] for row in self.canvas]


def tick_values(low: float, high: float, step: float = 20.0) -> list[float]:
    """The round values a default vertical axis labels, from ``low`` up to ``high``."""
    import math

    return [step * i for i in range(math.ceil(low / step), math.floor(high / step) + 1)]


def body_rows(
    grid: Grid,
    labels: list[float],
    y: Axis,
    *,
    label_width: int = 4,
    rows: list[str] | None = None,
    scale: float = 1.0,
    words: dict[float, str] | None = None,
) -> list[str]:
    """The drawing, with a value on its left where one of ``labels`` falls on that row.

    The head row carries the word of the axis (:attr:`Axis.label`), aligned on the
    same column as the values under it.  ``rows`` overrides the cells — a drawing
    that has written words into the picture passes them.  A row without a value keeps
    the same prefix, so the drawing of every row starts on the same column: the LFO's
    continuation rows used to be one column wider than its labelled ones, which put
    the curve of every row without a value one character to the right, and that is
    why this function takes no `blank_width`.
    """
    cells = grid.text() if rows is None else rows
    blank = " " * label_width + "│"
    out = [f"{y.label:>{label_width}}"] if y.label else []
    for index, row in enumerate(cells):
        shown = next(
            (value for value in labels
             if grid.row_index(value, y.low, y.high) == index),
            None,
        )
        if shown is not None and words and shown in words:
            prefix = f"{words[shown]:>{label_width}}┤"
        elif shown is not None:
            prefix = f"{shown * scale:>{label_width}g}┤"
        else:
            prefix = blank
        out.append(prefix + row)
    return out


def axis_row(grid: Grid, x: Axis, *, marks: dict[int, str] | None = None,
             lead: int = 4) -> str:
    """The line under the drawing: `─` everywhere, a mark where a tick falls.

    ``marks`` maps a cell column to the character it carries (`┬` for a tick, `┴` for
    a tick that hangs under the line), so a drawing that has a break point or a tie
    between two curves can name it without a second parameter.
    """
    cells = ["─"] * grid.width
    for column, mark in (marks or {}).items():
        cells[max(0, min(grid.width - 1, column))] = mark
    return " " * lead + "└" + "".join(cells)


def words_row(words: list[tuple[int, str]], width: int, *, lead: int = 5) -> str:
    """A row of words at their columns, with the last one dropped if it would touch."""
    from .canvas import spread

    return " " * lead + spread(words, width)
