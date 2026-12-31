"""The strip: one cell per item, and the item's value inside that cell.

A ``strip`` answers *how much is each one?*  The axis is a **finite enumeration** —
twelve semitones, sixty-one keys, forty groups of three — and nothing exists between
two items, so a curve there would interpolate a value that does not exist.  That is
the whole difference from :mod:`dxconvey.figures.curve`, and it is the reason the two
kinds are two modules and not two flags.

Two shapes are needed, and they are different enough to be two functions:

* :func:`diverging` — a signed value per item, drawn as a bar above or below a
  horizontal zero line.  The **sign is spatial**: a note that is flat hangs below the
  line, one that is sharp stands above it, so the reader does not have to interpret a
  glyph to know which way it goes.  The micro tunings are this.
* :func:`categorical` — an item that belongs to one of a few named things, drawn as a
  band per thing.  The **row is the legend**: a row called `A` holds the keys voice A
  plays, so no four-glyph vocabulary and no legend line are needed.  The keyboard and
  its split are this.

Neither function knows what it is drawing.  The words, the labels and the two numbers
under a bar are the caller's, which is what makes the module usable without a dump.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .canvas import spread
from .glyphs import BRAILLE


@dataclass(frozen=True)
class Row:
    """One band of a categorical strip: the name of a thing, and the items it holds.

    ``cells`` has one entry per item of the axis, in order; an empty string is an item
    this band does not hold.
    """

    label: str
    cells: list[str] = field(default_factory=list)


def diverging(
    values: list[float],
    *,
    labels: list[str],
    numbers: list[str],
    limit: float,
    rows: int = 4,
    cells_per_item: int = 4,
    glyphs=BRAILLE,
) -> str:
    """Signed values around a zero line: a bar up for a positive, down for a negative.

    ``limit`` is the value the top and the bottom row stand for, and it is written on
    the axis, so a bar can be read as a number without a legend.  ``labels`` names the
    items under the axis and ``numbers`` repeats the value of each in words — the two
    rows are the reader's check on the drawing, not decoration: the drawing shows the
    shape, the numbers say what it is.

    The vertical resolution is four dots per row of text and ``2 * rows`` rows of
    drawing, so ``rows=4`` is sixteen heights between zero and the limit.
    """
    if not values:
        raise ValueError("a strip needs at least one value")
    if len(labels) != len(values) or len(numbers) != len(values):
        raise ValueError("a strip needs one label and one number per value")
    if limit <= 0:
        raise ValueError("the limit of a strip is a positive value")
    cell = glyphs.dx * cells_per_item
    width = cell * len(values)
    columns = math.ceil(width / glyphs.dx)
    up = [[0] * columns for _ in range(rows)]
    down = [[0] * columns for _ in range(rows)]
    dots = rows * 4
    for index, value in enumerate(values):
        length = round(abs(value) / limit * dots)
        for dot_x in (index * cell, index * cell + 1):
            for step in range(length):
                if value >= 0:
                    glyphs.set(up, dot_x, dots - 1 - step)
                else:
                    glyphs.set(down, dot_x, step)
    above = ["".join(glyphs.char(c) for c in row) for row in up]
    below = ["".join(glyphs.char(c) for c in row) for row in down]
    top, bottom = f"{limit:+g}", f"{-limit:+g}"
    pad = " " * len(top)
    out = [f"{top} ┤{above[0]}"]
    out += [f"{pad} │{row}" for row in above[1:]]
    out.append(" " * max(0, len(top) - 1) + "0 ┼" + "─" * columns)
    out += [f"{pad} │{row}" for row in below[:-1]]
    out.append(f"{bottom} ┤{below[-1]}")
    under = " " * (len(top) + 2)
    out.append(under + spread(
        [(index * cells_per_item, word) for index, word in enumerate(labels)], columns))
    out.append(under + spread(
        [(index * cells_per_item, word) for index, word in enumerate(numbers)], columns))
    return "\n".join(line.rstrip() for line in out)


def categorical(
    rows: list[Row],
    *,
    ticks: list[tuple[int, str]] = (),
    marker: int | None = None,
    marker_caption: str = "",
    label_width: int = 4,
) -> str:
    """Bands of items, one row per named thing, and the mark where they divide.

    ``ticks`` puts a name over an item (the C's of a keyboard, which are its scale);
    ``marker`` draws a vertical `│` through every row at one item, and
    ``marker_caption`` hangs a sentence under it, so that a boundary is one line and
    not three separate statements.
    """
    if not rows:
        raise ValueError("a strip needs at least one row")
    width = len(rows[0].cells)
    if any(len(row.cells) != width for row in rows):
        raise ValueError("every row of a strip has one cell per item")

    names = [" "] * width
    for column, word in ticks:
        if not 0 <= column < width:
            continue
        # the last tick of a keyboard has no column to spare: it marks the end of
        # the range, so it is placed against the right edge instead of overflowing
        start = min(column, max(0, width - len(word)))
        names[start:start + len(word)] = list(word)

    out = [" " * label_width + "".join(names).rstrip()]
    for row in rows:
        cells = list(row.cells)
        if marker is not None and 0 <= marker < width:
            cells[marker] = "│"
        # an item a band does not hold is the empty string, and an empty string joins
        # to nothing: a band that starts late — voice B of a split — was drawn from the
        # left edge of the keyboard instead of from the split, which is the one thing
        # the figure is asked
        band = "".join(cell or " " for cell in cells).rstrip()
        out.append(f"{row.label:<{label_width}}" + band)
    if marker is not None and marker_caption:
        start = marker
        if marker_caption.startswith("▲ ") and marker + len(marker_caption) > width:
            # Keep the pointer under the split even at the last key.
            marker_caption = marker_caption[2:] + " ▲"
            start = marker - len(marker_caption) + 1
        out.append(" " * label_width + " " * start + marker_caption)
    return "\n".join(out)
