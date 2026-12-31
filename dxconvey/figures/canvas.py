"""The arithmetic over a grid of cells: a line, the row of a value, a row of words.

A figure is a canvas of cells — two dots across and four down in Braille, one cell and
two dots with the block characters — and every drawing of the tool does the same three
things with it.  They live here, below the four kinds, so that a drawing does not own
the primitive of another drawing: until this module existed, `envelope.py` carried
them and `lfo.py` and `scaling.py` imported them as private names out of a module
about envelopes.

Nothing here knows what is being drawn.  ``line`` joins two dots, ``dot_row`` places
a value on the vertical axis of the grid, ``spread`` lays a row of words at their
columns and moves one right when it would touch the previous one.  The glyphs are
passed in, never imported, so the same code draws in Braille and in blocks.
"""

from __future__ import annotations


def line(glyphs, canvas: list[list[int]], x0: int, y0: int, x1: int, y1: int) -> None:
    """Bresenham, so that two samples are always joined: the curve has no gaps."""
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    error = dx + dy
    while True:
        if 0 <= y0 < len(canvas) * glyphs.dy and 0 <= x0 < len(canvas[0]) * glyphs.dx:
            glyphs.set(canvas, x0, y0)
        if x0 == x1 and y0 == y1:
            return
        doubled = 2 * error
        if doubled >= dy:
            error += dy
            x0 += sx
        if doubled <= dx:
            error += dx
            y0 += sy


def dot_row(value: float, low: float, high: float, dots_y: int) -> int:
    """The dot row of an axis value: 0 is the top dot, ``dots_y - 1`` the bottom one."""
    return round((high - min(high, max(low, value))) / (high - low) * (dots_y - 1))


def spread(words: list[tuple[int, str]], width: int) -> str:
    """Words at their columns, pushed right when they would touch the previous one."""
    row = [" "] * width
    cursor = -1
    for column, word in words:
        start = max(column, cursor + 1)
        if start + len(word) > width:
            break
        row[start:start + len(word)] = word
        cursor = start + len(word)
    return "".join(row).rstrip()
