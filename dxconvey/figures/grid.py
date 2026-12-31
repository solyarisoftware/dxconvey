"""The grid: blocks of text side by side, a matrix of already drawn figures.

A ``grid`` answers *comparison*: it is not a new drawing but a **composition** of the
three other kinds — the envelopes of six operators, the six shapes of the LFO, the
two voices of a fractional scaling.  Putting them in a matrix is what makes them one
picture: the six `curve` figures of an operator share a time axis, and the eye compares
them because they sit in the same rectangle.

The module knows nothing about what it composes.  A block is a list of lines, and a
grid arranges blocks — nothing else, because a grid that knew what an operator is would
be a fourth kind of figure in disguise.
"""

from __future__ import annotations


def grid(
    blocks: list[list[str]],
    *,
    columns: int = 2,
    gap: int = 2,
    align: str = "top",
) -> list[str]:
    """Blocks in a matrix of ``columns`` columns, each padded to one width per column.

    ``align="top"`` starts every block on the first row of its cell; ``"bottom"``
    makes them end on the last, which is what two algorithm diagrams want: their tops
    are two different piles of operators, while their outputs are the same line.

    A column is as wide as the widest block in it, and the trailing blanks are cut, so
    a row of two small figures does not carry the width of a large one behind it.
    """
    if not blocks:
        raise ValueError("a grid needs at least one block")
    if columns < 1:
        raise ValueError("a grid needs at least one column")
    rows = [blocks[start:start + columns] for start in range(0, len(blocks), columns)]
    widths = [
        max((len(line) for row in rows if len(row) > column for line in row[column]),
            default=0)
        for column in range(columns)
    ]
    out: list[str] = []
    for row in rows:
        height = max(len(block) for block in row)
        for line_index in range(height):
            cells = []
            for column, block in enumerate(row):
                if align == "bottom":
                    offset = height - len(block)
                else:
                    offset = 0
                position = line_index - offset
                text = block[position] if 0 <= position < len(block) else ""
                cells.append(text.ljust(widths[column]))
            out.append((" " * gap).join(cells).rstrip())
    return out
