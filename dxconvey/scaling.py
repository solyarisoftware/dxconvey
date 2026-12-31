"""Keyboard level scaling: how loud an operator is, key by key.

Five parameters in four bytes are voice data — break point, left and right depth, left and right
curve — so they are common to a DX7 and to a DX7II: they live in the 128 bytes of
the voice record, not in the DX7II supplement (`docs/instrument/keyboard-level-scaling.md`).
The sheet prints them; this module answers the question the sheet cannot: *how
much*, on every key.

The model follows hexter (Sean Bolton, GPL-2.0+), ``dx7_op_envelope_prepare`` in
``src/dx7_voice.c``, which follows the measurements of Russell Pinkston and Jeff
Harrington on a TX7.  It carries three facts:

* break point byte **0 is MIDI 21** (A0 in the tool), so the MIDI note is
  ``break_point + 21``; the DX7 ROM says the same thing in words (*"Add 20 on
  account of the lowest breakpoint value being A(-1)"*,
  ``PATCH_LOAD_OPERATOR_KBD_SCALING`` at 0xDBE8 in the 1.8 ROM);
* the actual key selects the side, then a group of three keys supplies the
  distance reference. Unlike hexter, we ignore nonpositive distances. The
  same granularity comes back as the DX7II's 246-byte fractional scaling map
  (``docs/tool/performance-display.md`` §8);
* a **linear** curve goes the whole depth in 45 keys, an **exponential** one in
  72, which is the difference between "a level fader" and "the ear's fader".

Two comparisons (`docs/instrument/keyboard-level-scaling.md` §3):

* **Dexed** (``ScaleLevel`` in ``source/msfa/dx7note.cc``) uses a reference
  of ``break_point + 17`` and groups relative to it; its linear curve is steeper;
* the **DX7 manual** quotes a roll-off of 22 dB per octave for ``-LIN`` at depth
  99, between the two: hexter gives 19.9 and Dexed 23.9.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import dx7
from .figures.canvas import line
from .figures.curve import Axis, Grid, Series, axis_row, body_rows, tick_values, words_row
from .figures.glyphs import BRAILLE

#: Break point byte 0 is MIDI 21 (A0 in the tool).
BREAK_POINT_FIRST = 21
#: one scaling entry every three keys
GROUP = 3
#: keys after which a linear curve has travelled the whole depth
FULL_DEPTH_KEYS = 45
#: the exponential curve: ``exp((keys - 72) / 13.5)``, the whole depth at 72 keys
EXP_CENTRE, EXP_SCALE = 72, 13.5
#: the step of the level scale above level 20, the same step the output level uses
STEP_DB = 0.7526
LEVEL_MIN, LEVEL_MAX = 0, 99
#: Init voice: MIDI 60 (C4 in the tool).
INIT_BREAK_POINT = 39
#: the highest depth of the panel: 0 is no scaling, 99 is the whole 22 dB of the manual
MAX_DEPTH = 99

CURVES = ("-LIN", "-EXP", "+EXP", "+LIN")
#: Break point range: A0 ... C9.
RANGE = (BREAK_POINT_FIRST, BREAK_POINT_FIRST + 99)
#: DX7 keyboard: C2 ... C7.
KEYBOARD = (36, 96)
#: the distances the table reads, in keys from the break point
DISTANCES = (
    (-48, "-4 oct"),
    (-36, "-3 oct"),
    (-24, "-2 oct"),
    (-12, "-1 oct"),
    (0, "point"),
    (12, "+1 oct"),
    (24, "+2 oct"),
    (36, "+3 oct"),
    (48, "+4 oct"),
)


def keys_of(number: int, step: int = 12) -> range:
    """The multiples of ``step`` inside a range of keys, starting from its low end."""
    low, high = RANGE
    return range(low + (-low) % step, high + 1, step)

#: the naming of the keys is `dx7.note_name`, and there is only one: this module used
#: to answer with the Yamaha convention (MIDI 60 = C3, what the instrument's panel
#: prints) while the keyboard strip, the fractional scaling panels and the voice sheet
#: answered with the scientific one (C4).  For the same 61 keys a reader saw `C2 to C7`
#: in one figure and `C1 ... C6` in another and had no way to tell which was wrong
#: The MIDI number is printed beside every name that is a reference —
#: `break point F1 (MIDI 41)` — so the musician at the instrument is never lost.
key_name = dx7.note_name


def curve_of(text: str) -> int:
    """The number 0-3 of a curve, from its number or from its name (``-EXP``)."""
    clean = text.strip().upper().replace("\u2212", "-").replace(" ", "")
    if clean.lstrip("+-").isdigit():
        number = int(clean)
        if 0 <= number <= 3:
            return number
        raise ValueError(f"no curve {text!r}: they are 0-3")
    if clean in CURVES:
        return CURVES.index(clean)
    raise ValueError(
        f"no curve {text!r}: {' '.join(CURVES)} or 0-3 "
        "(0 = -LIN, 1 = -EXP, 2 = +EXP, 3 = +LIN)"
    )


def curve_offset(distance: int, depth: int, curve: int) -> int:
    """The level steps of one curve ``distance`` keys from the break point.

    Negative for a *falling* curve (``-LIN``, ``-EXP``: away from the break point
    the operator goes quieter), positive for a rising one.  ``distance`` is
    already quantised to the three-key grid.  A depth above 99 is read as 99: the
    byte is seven bits, so a file can carry 127 where the panel stops at 99, and
    hexter clamps too (``limit(eb_op[9], 0, 99)``).
    """
    depth = min(depth, LEVEL_MAX)
    if depth <= 0 or distance <= 0:
        return 0
    if curve in (0, 3):  # linear: the same number of steps per group, all the way
        magnitude = int(distance / FULL_DEPTH_KEYS * depth)
    else:  # exponential: gentle near the break point, and it runs away far from it
        magnitude = int(math.exp((distance - EXP_CENTRE) / EXP_SCALE) * depth)
    return -magnitude if curve < 2 else magnitude


@dataclass(frozen=True)
class Scaling:
    """The five keyboard level scaling parameters of one operator."""

    break_point: int = INIT_BREAK_POINT
    left_depth: int = 0
    right_depth: int = 0
    left_curve: int = 0
    right_curve: int = 0

    @classmethod
    def from_operator(cls, operator: dict) -> "Scaling":
        """The fields of an operator block as ``dxconvey.dx7`` decodes it."""
        return cls(
            break_point=operator["kbd_lev_scl_break_point"],
            left_depth=operator["kbd_lev_scl_left_depth"],
            right_depth=operator["kbd_lev_scl_right_depth"],
            left_curve=operator["kbd_lev_scl_left_curve"],
            right_curve=operator["kbd_lev_scl_right_curve"],
        )

    @property
    def note(self) -> int:
        """The MIDI note of the break point."""
        return self.break_point + BREAK_POINT_FIRST

    @property
    def silent(self) -> bool:
        """True when this operator is scaled on neither side."""
        return not (self.left_depth or self.right_depth)

    @property
    def over(self) -> int:
        """The depth that is out of range, or 0: the byte is seven bits (0-127)."""
        return max(0, max(self.left_depth, self.right_depth) - LEVEL_MAX)

    def group_of(self, note: int) -> int:
        """The key the scaling reads for ``note``: it steps every three keys."""
        return ((note + 2) // GROUP) * GROUP

    def offset(self, note: int) -> int:
        """The level steps at ``note``: negative left of the break point usually."""
        here = self.note
        if note < here:
            return curve_offset(
                here - self.group_of(note), self.left_depth, self.left_curve
            )
        if note > here:
            return curve_offset(
                self.group_of(note) - here, self.right_depth, self.right_curve
            )
        return 0

    def level(self, note: int, output_level: int = LEVEL_MAX) -> int:
        """The output level the operator has at ``note``, saturating at 0 and 99."""
        return max(LEVEL_MIN, min(LEVEL_MAX, output_level + self.offset(note)))

    def label(self) -> str:
        """The five parameters in one line, the way a report writes them."""
        if self.silent:
            return f"no scaling (break point {key_name(self.note)})"
        left = f"{CURVES[self.left_curve]} {self.left_depth}"
        right = f"{CURVES[self.right_curve]} {self.right_depth}"
        sides = left if left == right else f"left {left} · right {right}"
        return f"break point {key_name(self.note)} (MIDI {self.note}) · {sides}"

    @classmethod
    def of_curve(cls, curve: int, depth: int, break_point: int = INIT_BREAK_POINT):
        """One curve mirrored on the two sides, for a figure of the four shapes."""
        return cls(break_point, depth, depth, curve, curve)


@dataclass(frozen=True)
class Run:
    """One map drawn in a figure: a name and the offset of every key."""

    label: str
    offsets: tuple[tuple[int, int], ...]
    #: the scaling the run was drawn from, when there is one: an operator has a
    #: curve and a depth **per side**, so the label of a row depends on the side
    scaling: "Scaling | None" = None

    @classmethod
    def of(cls, scaling: Scaling, notes=None, label: str | None = None) -> "Run":
        low, high = notes or RANGE
        return cls(
            label if label is not None else f"{CURVES[scaling.left_curve]} {scaling.left_depth}",
            tuple((note, scaling.offset(note)) for note in range(low, high + 1)),
            scaling,
        )

    @property
    def flat(self) -> bool:
        """Whether this run scales nothing: every key gets the same level."""
        return self.lowest == self.highest

    @property
    def lowest(self) -> int:
        return min(offset for _, offset in self.offsets)

    @property
    def highest(self) -> int:
        return max(offset for _, offset in self.offsets)

    def at(self, note: int) -> int:
        """Read the scaling at any key, not just the sampled span of the figure."""
        if self.scaling is not None:
            return self.scaling.offset(note)
        return dict(self.offsets).get(note, 0)


def value(offset: int, axis: str) -> float:
    """A level offset as the figure shows it: level steps, or their dB."""
    if axis == "db":
        return offset * STEP_DB
    if axis == "level":
        return float(offset)
    raise ValueError(f"no axis {axis!r}: it is db or level")


def _span(runs: list[Run], axis: str) -> tuple[float, float]:
    """The vertical span of the figure: the level scale itself, or what is used.

    A curve's arithmetic can want more than a level scale has (``-LIN`` at depth
    99 asks for 130 steps seven octaves out): the axis stops at the end of the
    scale, because beyond it there is only the floor.
    """
    low = max(-LEVEL_MAX, min([0] + [run.lowest for run in runs]))
    high = min(LEVEL_MAX, max([0] + [run.highest for run in runs]))
    if axis == "level":
        return float(low), float(high)
    return low * STEP_DB, high * STEP_DB


def slope(scaling: Scaling, side: str = "right", octaves: int = 1) -> float:
    """The dB per octave of one side, between one and ``octaves`` octaves out.

    The honest reading of a curve that is not straight: the linear curves keep this
    slope all the way to the depth, the exponential ones start almost flat and end much
    steeper (docs/instrument/keyboard-level-scaling.md §4 says where they cross).
    """
    step = 12 * octaves
    here = scaling.note
    far = here + step if side == "right" else here - step
    return abs(scaling.offset(far) - scaling.offset(here)) * STEP_DB / octaves


def render_plot(
    runs: list[Run],
    *,
    break_point: int | None = None,
    axis: str = "db",
    width: int = 80,
    height: int = 13,
    x: str = "keys",
    glyphs=BRAILLE,
) -> str:
    """The figure: level scaling against the keyboard, in Braille characters.

    One column is one key (about 1.25 keys per character cell over the whole range
    a break point can take), one dot line is one level step or about 3/4 dB.  The
    curve is drawn as a **staircase**, because that is what the model is: the
    scaling changes every three keys, and never between them.  With ``x="depth"``
    the horizontal axis is the depth of the curve instead of the keyboard, for the
    figure that reads a curve against how deep it was set.

    The spine is ``figures/curve.py``; what is here is the figure of the level
    scaling: the dotted line of the break point's level, the firmer line where the
    two sides meet, the names of the curves at their right end, and the sentence
    that says which keys the figure covers.
    """
    low, high = _span(runs, axis)
    if high - low < 1:
        # an operator whose scaling is flat: there is no vertical range to draw in,
        # and the figure is the straight line of its programmed level
        low, high = low - 1, high + 1
    unit = "dB" if axis == "db" else "L"
    notes = [note for note, _ in runs[0].offsets]
    first, last = notes[0], notes[-1]
    x_axis = Axis(float(first), float(last))
    y_axis = Axis(low, high, label=unit)
    grid = Grid(width, height, glyphs)

    zero = grid.row(value(0, axis), low, high)
    if low < 0 < high:  # the level of the break point, a dotted line
        for cell in range(0, width, 2):
            glyphs.set(grid.canvas, cell * glyphs.dx, zero)
    corner = grid.marked()

    for run in runs:
        grid.draw(Series(points=[(float(note), value(offset, axis))
                                for note, offset in run.offsets], step=True), x_axis, y_axis)
        end = grid.row(value(run.offsets[-1][1], axis), low, high)
        line(glyphs, grid.canvas, grid.column(run.offsets[-1][0], x_axis.low, x_axis.high),
             end, grid.dots_x - 1, end)

    marked = None
    if break_point is not None:
        marked = grid.cell(break_point, x_axis.low, x_axis.high)
        # a firmer line where the two sides meet: the top and the middle dot of a cell
        grid.vertical(marked * glyphs.dx + marked % glyphs.dx, (0, 2))

    text = [list(row) for row in grid.text()]
    taken = [
        [
            bool(grid.canvas[y][col]) and not (corner[y][col] and glyphs.light(grid.canvas[y][col]))
            for col in range(width)
        ]
        for y in range(height)
    ]

    def annotate(dot_x: int, dot_y: int, word: str) -> None:
        """The name of a curve at its right end: the nearest free place."""
        line_index, column = dot_y // glyphs.dy, dot_x // glyphs.dx
        for dy in (0, -1, 1, -2, 2, -3, 3, -4, 4):
            for shift in (-len(word), 1):
                row, place = line_index + dy, column + shift
                place = min(width - len(word), max(0, place))
                if not 0 <= row < height or width - len(word) < 0:
                    continue
                if all(
                    not taken[row][i]
                    for i in range(max(0, place - 1), min(width, place + len(word) + 1))
                ):
                    for index, char in enumerate(word):
                        text[row][place + index] = char
                        taken[row][place + index] = True
                    return

    if len(runs) > 1:  # named where they end, which is where they are apart
        ends = [
            (grid.column(run.offsets[-1][0], x_axis.low, x_axis.high),
             grid.row(value(run.offsets[-1][1], axis), low, high), run.label)
            for run in runs
        ]
        for _, y, label in sorted(ends, key=lambda end: end[1]):
            annotate(grid.dots_x - 1, y, label)

    rows = body_rows(grid, tick_values(low, high, 20.0), y_axis, label_width=4,
                      rows=["".join(row) for row in text])
    rows = [row.rstrip() for row in rows]

    if x == "depth":
        labelled = list(range(first, last + 1, 20))
        names = [(max(0, grid.cell(note, x_axis.low, x_axis.high) - 1), str(note))
                 for note in labelled]
        footer = f"the depth of the curve: {first} ... {last}"
    else:
        labelled = [note for note in keys_of(first) if note <= last]
        names = [(max(0, grid.cell(note, x_axis.low, x_axis.high) - len(key_name(note)) // 2),
                  key_name(note)) for note in labelled]
        footer = (
            "the keys of a DX7: "
            f"{key_name(KEYBOARD[0])} ... {key_name(KEYBOARD[1])} "
            f"(MIDI {KEYBOARD[0]} ... {KEYBOARD[1]})"
        )
    marks = {grid.cell(note, x_axis.low, x_axis.high): "┴" for note in labelled}
    if marked is not None:
        marks[marked] = "┴"
    rows.append(axis_row(grid, x_axis, marks=marks, lead=4))

    rows.append(words_row(names, width + 6, lead=6))
    if marked is not None and break_point is not None:
        word = f"break point {key_name(break_point)} (MIDI {break_point})"
        rows.append(words_row([(max(0, marked - len(word) // 2), word)], width + 6, lead=6))
    rows.append("      " + footer)
    return "\n".join(rows)


def slope_runs(numbers: list[int], octaves: int = 1) -> list[Run]:
    """One run per shape of curve: what one octave of it is worth, against its depth.

    The horizontal axis is the depth 0-99 and the vertical one the level steps
    (or dB) that ``octaves`` octaves from the break point are worth.  The two
    linear curves give one line and the two exponential ones another: the linear
    one is straight, the exponential hugs the floor until the last octaves, which
    is the whole difference between them.
    """
    shapes: list[int] = []
    for number in numbers:
        if any((other in (0, 3)) == (number in (0, 3)) for other in shapes):
            continue
        shapes.append(number)
    return [
        Run(
            label=f"{CURVES[number]} at {octaves} octave{'s' if octaves > 1 else ''}",
            offsets=tuple(
                (depth, abs(curve_offset(12 * octaves, depth, number)))
                for depth in range(LEVEL_MAX + 1)
            ),
        )
        for number in shapes
    ]


def summary(run: Run, output_level: int = LEVEL_MAX) -> str:
    """One map on one line, for ``-q``: what it is worth at the ends of the keyboard.

    A map is a table of eight octaves; the row of `-q` is the same run read as one
    sentence, and it says the two ends and the level between them.
    """
    if run.flat:
        level = max(LEVEL_MIN, min(LEVEL_MAX, output_level + run.lowest))
        return f"level {level} at every key ({value(run.lowest, 'db'):+.1f} dB)"
    low, high = run.at(KEYBOARD[0]), run.at(KEYBOARD[1])
    return (
        f"{value(low, 'db'):+.1f} dB at {key_name(KEYBOARD[0])} … "
        f"{value(high, 'db'):+.1f} dB at {key_name(KEYBOARD[1])}"
    )


def table(runs: list[Run], *, break_point: int = INIT_BREAK_POINT, output_level: int = LEVEL_MAX) -> str:
    """The numbers of a map: what the scaling does at every octave from the point.

    The reading is the one the manual uses (dB per octave) with the step of the
    level scale (§2 of `docs/instrument/envelope-generator.md`), plus the level the operator
    has at that key when its output level is ``output_level``.
    """
    here = break_point + BREAK_POINT_FIRST
    lines = [
        f"{'keys from the break point':>24}  {'offset':>7}  {'dB':>7}  "
        f"{'level':>6}   curve",
    ]
    for index, run in enumerate(runs):
        values = dict(run.offsets)
        for distance, label in DISTANCES:
            note = here + distance
            if not RANGE[0] <= note <= RANGE[1]:  # outside the range of a break point
                continue
            offset = values[note]
            level = max(LEVEL_MIN, min(LEVEL_MAX, output_level + offset))
            # the curve a row is read off is the one of its own side: an operator
            # carries a curve and a depth below the break point and another above
            # it, and the label used to be the left one on every row
            named = run.label
            if run.scaling is not None:
                right = distance > 0
                curve = (
                    run.scaling.right_curve if right else run.scaling.left_curve
                )
                depth = (
                    run.scaling.right_depth if right else run.scaling.left_depth
                )
                named = f"{CURVES[curve]} {depth}"
            lines.append(
                f"{label + f' ({distance:+d})':>24}  {offset:>+7d}  "
                f"{value(offset, 'db'):>+7.1f}  {level:>6d}   "
                + (named if not index else "")
            )
    return "\n".join(lines)
