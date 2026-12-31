"""The boxes: nodes joined by lines, and a row of framed cells.

A ``boxes`` figure answers *how is it built?*  The message is the **topology**: which
operator modulates which, which message sits where in the file.  Two drawings of the
tool are this kind and they share one primitive — a character grid in which a cell is
a **set of line directions**, rendered as the box-drawing character that joins them:

* :class:`Boxes` — the grid.  ``line`` adds a direction to a cell, ``write`` puts a
  word in it, ``render`` turns the directions into `─ │ ┌ ┬ ┐ └ ┴ ┘ ┼`.  An operator
  box is four `write` calls and the wires are `line` calls, which is why an algorithm
  diagram is a description of the routing and not a picture drawn by hand.
* :func:`columns` — a row of framed cells, one per message of a dump, with the offsets
  underneath.  It is a table whose borders are the same lines, and it is here because
  the two are the same idea seen from two sides: a box that holds text.

Neither knows what an operator or a SysEx message is.  The words are the caller's.
"""

from __future__ import annotations

#: the four directions a cell can carry, and the glyph of every combination of them
UP, DOWN, LEFT, RIGHT = 1, 2, 4, 8

GLYPHS = {
    0: " ",
    UP: "│", DOWN: "│", UP | DOWN: "│",
    LEFT: "─", RIGHT: "─", LEFT | RIGHT: "─",
    UP | LEFT: "┘", UP | RIGHT: "└", DOWN | LEFT: "┐", DOWN | RIGHT: "┌",
    UP | DOWN | LEFT: "┤", UP | DOWN | RIGHT: "├",
    UP | LEFT | RIGHT: "┴", DOWN | LEFT | RIGHT: "┬",
    UP | DOWN | LEFT | RIGHT: "┼",
}


class Boxes:
    """A character grid where every cell is a set of line directions.

    ``width`` and ``height`` are in cells; a cell that carries no direction and no
    word renders as a space, and the trailing empty rows are dropped, so a drawing is
    as tall as what it says.
    """

    def __init__(self, width: int, height: int) -> None:
        if width < 1 or height < 1:
            raise ValueError("a grid needs at least one cell")
        self.width, self.height = width, height
        self.cells: dict[tuple[int, int], int] = {}
        self.words: dict[tuple[int, int], str] = {}

    def line(self, x: int, y: int, *directions: int) -> None:
        """Add directions to one cell: the ends of a wire, or the joint of two."""
        bits = 0
        for direction in directions:
            bits |= direction
        self.cells[(x, y)] = self.cells.get((x, y), 0) | bits

    def write(self, x: int, y: int, text: str) -> None:
        """Put a word in the grid: a word wins over a line in the same cell."""
        for offset, char in enumerate(text):
            self.words[(x + offset, y)] = char

    def frame(self, x: int, y: int, width: int, height: int) -> None:
        """A rectangle of lines with its corners: a box around what will be written."""
        for column in range(x + 1, x + width - 1):
            self.line(column, y, LEFT, RIGHT)
            self.line(column, y + height - 1, LEFT, RIGHT)
        for row in range(y + 1, y + height - 1):
            self.line(x, row, UP, DOWN)
            self.line(x + width - 1, row, UP, DOWN)
        self.line(x, y, DOWN, RIGHT)
        self.line(x + width - 1, y, DOWN, LEFT)
        self.line(x, y + height - 1, UP, RIGHT)
        self.line(x + width - 1, y + height - 1, UP, LEFT)

    def render(self) -> list[str]:
        rows = []
        for row in range(self.height):
            chars = []
            for column in range(self.width):
                if (column, row) in self.words:
                    chars.append(self.words[(column, row)])
                else:
                    chars.append(GLYPHS.get(self.cells.get((column, row), 0), "?"))
            rows.append("".join(chars).rstrip())
        while rows and not rows[-1]:
            rows.pop()
        return rows


def columns(cells: list[list[str]], *, lead: int = 2, foot: list[str] | None = None) -> list[str]:
    """A row of framed cells: the boxes of a container, the offsets under them.

    ``cells`` is one list per box, top to bottom — the abbreviation of a message, its
    size, what it holds; the boxes are as wide as their widest line plus two, and
    ``foot`` is a row of words under the whole row (the offsets of the messages, one
    per box).  A row whose cells are all empty is skipped: a box is not made one line
    taller to hold nothing.
    """
    if not cells:
        return []
    sizes = [max(len(line) for line in box) + 2 for box in cells]
    depth = max(len(box) for box in cells)

    def border(left: str, joint: str, right: str) -> str:
        return " " * lead + left + joint.join("─" * size for size in sizes) + right

    def row(values: list[str]) -> str:
        return " " * lead + "│" + "│".join(
            f" {value:<{size - 2}} " for value, size in zip(values, sizes)
        ) + "│"

    lines = [border("┌", "┬", "┐")]
    for index in range(depth):
        values = [box[index] if index < len(box) else "" for box in cells]
        if index and not any(values):
            continue
        lines.append(row(values))
    lines.append(border("└", "┴", "┘"))
    if foot and any(foot):
        # a figure of one column carries no offsets: an empty row of words would
        # leave a line of three spaces under the only box
        lines.append(" " * (lead + 1) + " ".join(
            f"{value:<{size}}" for value, size in zip(foot, sizes)).rstrip())
    return lines
