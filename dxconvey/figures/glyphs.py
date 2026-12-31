"""How a figure is drawn: one character per cell, and the dots inside that cell.

Every figure of the tool is a grid of cells, and each cell holds a few dots: a Braille
pattern holds two across and four down, which is why a curve is legible as a line and
not as a list of samples.  That works wherever the font has the patterns (U+2800-U+28FF):
a terminal, a text file, a document.  It does not work in a browser whose monospace font
lacks them — the fallback draws them at another advance and the figure falls apart — and
some terminal fonts lack them too.

So the grid is a parameter.  ``braille`` is the default and the finest; ``block`` draws
one half block per cell (U+2580, U+2584, U+2588), a coarse picture that every monospace
font contains, and that a page can show inside a code block without a font falling back;
``dot`` draws a thin mark instead of a slab, in three bands per cell.
"""

from __future__ import annotations

#: the bit of each dot of a Braille cell, in the order of the standard: _BITS[x][y]
_BITS = ((0x01, 0x02, 0x04, 0x40), (0x08, 0x10, 0x20, 0x80))


class Braille:
    """Two dots across and four down: the finest grid the tool draws."""

    name = "braille"
    dx, dy = 2, 4

    def set(self, canvas: list[list[int]], x: int, y: int) -> None:
        canvas[y // 4][x // 2] |= _BITS[x % 2][y % 4]

    def char(self, cell: int) -> str:
        return chr(0x2800 + cell) if cell else " "

    def light(self, cell: int) -> bool:
        """A cell that holds only the top dot: the faint marker line of a segment."""
        return cell in (0x01, 0x08)


class Block:
    """One cell, two dots: the top half, the bottom half, or both."""

    name = "block"
    dx, dy = 1, 2

    def set(self, canvas: list[list[int]], x: int, y: int) -> None:
        canvas[y // 2][x] |= 1 << (y % 2)

    def char(self, cell: int) -> str:
        return " ▀▄█"[cell]

    def light(self, cell: int) -> bool:
        return cell == 0b01


class Dot:
    """One cell, three bands: a thin mark at the top, in the middle or at the bottom.

    ``block`` needs a character of the block family, and no monospace font has the whole
    set: Consolas, the font a page gives a code block on Windows, carries eight of the
    sixteen in U+2580-U+259F.  So a slab is the only shape left to it.

    Punctuation is not like that: it is in every font, and the ink of each mark already
    sits at a height of its own inside the cell.  Measured over Consolas, Liberation
    Mono and DejaVu Sans Mono, the three marks of this alphabet are the top (``'``, ink
    from 0.41 to 0.73 em), the middle (``-``, 0.23 to 0.31) and the bottom (``.``, 0.00
    to 0.15), and the three fonts agree within 0.05 em.  That is what makes ``dot`` the
    alphabet a page can trust: the figure keeps its shape whichever of them the reader
    has.

    Three bands against the two of ``block``, and thin ink: a curve reads as a line and
    the faint line of a marker as a dotted line, not as a wall of half blocks.
    """

    name = "dot"
    dx, dy = 1, 3
    #: the mark of each band, the top first
    marks = ("'", "-", ".")

    def set(self, canvas: list[list[int]], x: int, y: int) -> None:
        canvas[y // 3][x] |= 1 << (y % 3)

    def char(self, cell: int) -> str:
        """The mark of the lowest band the cell holds: a fall is drawn where it lands.

        A cell can hold two or three bands, and a character may only be one of them.
        The lowest is chosen because a segment that drops through a cell keeps dropping
        in the next one: drawn from the top, the same curve would flicker upwards.
        """
        return self.marks[cell.bit_length() - 1] if cell else " "

    def light(self, cell: int) -> bool:
        """A cell that holds only the top mark: the faint marker line of a segment."""
        return cell == 1


BRAILLE = Braille()
BLOCK = Block()
DOT = Dot()
#: the names ``--glyphs`` accepts, in the order the help lists them
GLYPHS = {"braille": BRAILLE, "block": BLOCK, "dot": DOT}
