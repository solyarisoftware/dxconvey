"""The DX7 envelope generator as a model: how long it takes, and what it looks like.

The model borrows levels and rates from Dexed / msfa (``source/msfa/env.cc``,
Apache-2.0). It uses a 49,096 Hz reference and omits static waits. It solves in
*continuous time* instead of in blocks of 64 samples, so that a 0.4 millisecond
segment is not rounded up to a block.  ``docs/instrument/envelope-generator.md`` §3-§5 says
what it means and what it was checked against.

* the internal level is an integer, **256 units per halving of the amplitude**
  (6.02 dB), so one unit is 0.0235 dB; ``L = 99`` is 3840 units and the floor
  (silence) is 16;
* a fall loses ``(4 + (q & 3)) << (q >> 2)`` units per 256 reference blocks,
  with ``q = R * 41 / 64`` (plus the keyboard rate scaling): **linear in dB**;
* a rising segment adds ``floor(17 - level / 256)`` times that, so it is fast
  near silence and slow near the top, and a note starts by jumping to a level of
  1716 units (about −50 dB): this is what makes the attack "crisp".

``trace`` runs one envelope, ``timing_table`` lists its segments, ``render_plot``
draws it with Braille characters (U+2800..U+28FF, a 2 × 4 dot grid per cell).
"""

from __future__ import annotations

import math
import textwrap
from dataclasses import dataclass, field

from .figures.canvas import spread
from .figures.curve import Axis, Grid, axis_row, body_rows
from .figures.glyphs import BRAILLE
from .text import REPORT_WIDTH

#: Reference rate for the local timing model, not the host audio rate.
SAMPLE_RATE = 49096.0
#: the envelope is advanced once every this many samples (the msfa block)
_BLOCK = 64
#: the internal level of the floor (silence) and of ``L = 99`` at output level 99
FLOOR = 16
TOP = 3840
#: where a rising envelope starts at once when it begins below it (about -50 dB)
_JUMP = 1716
#: dB per internal unit: 6.0206 dB per halving, 256 units per halving
UNIT_DB = 20 * math.log10(2) / 256
#: the levels below 20 are not on the 0.75 dB grid, and msfa has a table for them
_LOW_LEVELS = (0, 5, 9, 13, 17, 20, 23, 25, 27, 29, 31, 33, 35, 37, 39, 41, 42, 43, 45, 46)


def _scaled(level: int) -> int:
    return 28 + level if level >= 20 else _LOW_LEVELS[level]


#: the key-velocity curve of the chip (Dexed / msfa): 64 entries, one per two
#: MIDI values.  It is the table of the original, not a curve fitted here.
VELOCITY_STEPS = (
    0, 70, 86, 97, 106, 114, 121, 126, 132, 138, 142, 148, 152, 156, 160, 163,
    166, 170, 173, 174, 178, 181, 184, 186, 189, 190, 194, 196, 198, 200, 202,
    205, 206, 209, 211, 214, 216, 218, 220, 222, 224, 225, 227, 229, 230, 232,
    233, 235, 237, 238, 240, 241, 242, 243, 244, 246, 246, 248, 249, 250, 251,
    252, 253, 254,
)


def scale_velocity(velocity: int, sensitivity: int) -> int:
    """The offset a key velocity adds to one operator, in envelope microsteps.

    One output-level step is 32 of these units, so the result is granular to half
    a step.  ``sensitivity`` is ``KVS`` (0-7): at 0 the key velocity changes
    nothing, at 7 the softest touch is 104.5 steps below the stored level, half
    velocity 14 below, around velocity 100 at it and the hardest 7 above it.
    """
    velocity = max(0, min(127, velocity))
    sensitivity = max(0, min(7, sensitivity))
    return ((sensitivity * (VELOCITY_STEPS[velocity >> 1] - 239) + 7) >> 3) << 4


def level_units(level: int, output_level: int = 99, *, output_units: int | None = None) -> int:
    """The internal level an envelope level ``L`` aims at, at this output level.

    ``output_units`` overrides the term that comes from the output level, which is
    how the key-velocity offset enters: the chip adds it in these same units.
    """
    if output_units is None:
        output_units = _scaled(output_level) << 5
    units = ((_scaled(level) >> 1) << 6) + output_units - 4256
    return max(units, FLOOR)


def level_db(level: int, output_level: int = 99) -> float:
    """dB below the loudest an operator can be (``L = 99``, output level 99)."""
    return (level_units(level, output_level) - TOP) * UNIT_DB


def rate_scaling_delta(sensitivity: int, note: int) -> int:
    """How many ``q`` steps the keyboard rate scaling adds at this MIDI note."""
    return (sensitivity * min(31, max(0, note // 3 - 7))) >> 3


def speed(rate: int, scaling_delta: int = 0) -> float:
    """Internal units per second of a falling segment (``0.2819 dB/s`` at ``q = 0``)."""
    q = min(((rate * 41) >> 6) + scaling_delta, 63)
    return (4 + (q & 3)) * 2 ** (q >> 2) * SAMPLE_RATE / (_BLOCK * 256)


def _rise(level: float, target: float, v: float) -> list[tuple[float, float]]:
    """Knots ``(seconds, units)`` of a rise: piecewise linear, one piece per band.

    In a band the multiplier ``floor(17 - level / 256)`` is constant, so the rise
    is exactly linear there and the knots sit on the band edges.
    """
    knots = [(0.0, level)]
    elapsed = 0.0
    while level < target:
        multiplier = max(1, math.ceil(17 - level / 256) - 1)
        stop = min(target, 256 * (17 - multiplier))
        elapsed += (stop - level) / (multiplier * v)
        level = stop
        knots.append((elapsed, level))
    return knots


def _walked_from(piece: list[tuple[float, float]]) -> float:
    """Where the time of a segment starts counting: after a jump, not before it."""
    start = piece[0][1]
    for dt, units in piece[1:]:
        if dt:
            break
        start = units
    return start


def _move(level: float, target: float, v: float) -> list[tuple[float, float]]:
    """One segment from ``level`` to ``target``: knots ``(seconds, units)``, a jump is a repeated time."""
    knots = [(0.0, level)]
    if target > level:
        if level < _JUMP:  # a rise starts at once, from a fixed point in the
            # level scale: about 50 dB below the top at the nominal level
            level = float(_JUMP)
            knots.append((0.0, level))
        if target <= level:  # the aim is below that: the level is clamped to it at once
            knots.append((0.0, target))
        else:
            knots += _rise(level, target, v)[1:]
    else:
        knots.append(((level - target) / v, target))
    return knots


@dataclass(frozen=True)
class Trace:
    """One envelope run: the knots of the curve and where each segment sits."""

    rates: tuple[int, ...]
    levels: tuple[int, ...]
    output_level: int
    #: ``(seconds, internal units)``, linear between two knots, a jump when two share a time
    knots: list[tuple[float, float]]
    #: ``(name, start, end, from_units, to_units)``; name is R1..R4 or ``sustain``
    segments: list[tuple[str, float, float, float, float]]
    key_up: float
    end: float
    #: the envelope stops at L4; with ``L4 > 0`` that is not silence and it is never freed
    final_units: float = field(default=0.0)
    #: the segment the key went up in, when it had not reached its level yet
    interrupted: str = ""
    #: how many ``q`` steps the keyboard rate scaling added at the note played
    scaling_delta: int = 0
    #: the output-level term actually used, microsteps (32 per level step)
    output_units: int = 0
    #: the velocity applied, if any, and the KVS it used
    velocity: int | None = None
    velocity_sensitivity: int = 0

    @property
    def never_silent(self) -> bool:
        """The final target exceeds the model floor; audibility depends on the voice."""
        return self.final_units > FLOOR

    @property
    def never_ends(self) -> bool:
        """``L4 > 0``: by the rule of Dexed the envelope is never over, even if it cannot be heard."""
        return self.levels[3] > 0

    def units_at(self, t: float) -> float:
        previous = self.knots[0]
        for knot in self.knots:
            if knot[0] > t:
                if knot[0] == previous[0]:
                    return previous[1]
                return previous[1] + (knot[1] - previous[1]) * (t - previous[0]) / (knot[0] - previous[0])
            previous = knot
        return self.knots[-1][1]


def trace(
    rates: tuple[int, ...],
    levels: tuple[int, ...],
    *,
    output_level: int = 99,
    rate_scaling: int = 0,
    note: int = 60,
    sustain: float = 2.0,
    hold: float | None = None,
    velocity: int | None = None,
    velocity_sensitivity: int = 0,
) -> Trace:
    """Run an envelope: key down at 0, key up ``sustain`` seconds after L3 is reached.

    ``hold`` fixes the key-up time instead (seconds after the key went down); if it
    falls inside one of the first three segments the release starts from wherever
    the level is, which is what the chip does. At ``hold=0`` the model convention is
    immediate release from the initial 0 units, before R1 or its note-on jump;
    R4 still uses the same movement and L4 voice-eligibility rules.
    """
    rates = tuple(min(99, max(0, r)) for r in rates)  # a byte of a damaged dump is not a rate
    levels = tuple(min(99, max(0, v)) for v in levels)
    output_level = min(99, max(0, output_level))
    output_units = _scaled(output_level) << 5
    if velocity is not None:
        output_units += scale_velocity(velocity, velocity_sensitivity)
    output_units = max(0, output_units)
    delta = rate_scaling_delta(rate_scaling, note)
    knots: list[tuple[float, float]] = [(0.0, 0.0)]
    segments: list[tuple[str, float, float, float, float]] = []
    t, level = 0.0, 0.0
    # Coincident key-up bypasses the attack, including its instantaneous jump.
    for index in range(0 if hold == 0 else 3):
        piece = _move(level, level_units(levels[index], output_units=output_units), speed(rates[index], delta))
        knots += [(t + dt, units) for dt, units in piece[1:]]
        segments.append((f"R{index + 1}", t, t + piece[-1][0], _walked_from(piece), piece[-1][1]))
        t += piece[-1][0]
        level = piece[-1][1]
    key_up = t + sustain if hold is None else hold
    interrupted = ""
    if hold is not None and hold < t:
        # key up inside the first three segments: cut the curve there
        cut = Trace(rates, levels, output_level, knots, segments, hold, hold, output_units=output_units).units_at(hold)
        knots = [k for k in knots if k[0] < hold] + [(hold, cut)]
        segments = [(n, a, min(b, hold), f, cut if b > hold else to) for n, a, b, f, to in segments if a < hold]
        level = cut
        interrupted = segments[-1][0]
    elif hold != 0:
        segments.append(("sustain", t, key_up, level, level))
        knots.append((key_up, level))
    piece = _move(level, level_units(levels[3], output_units=output_units), speed(rates[3], delta))
    knots += [(key_up + dt, units) for dt, units in piece[1:]]
    end = key_up + piece[-1][0]
    segments.append(("R4", key_up, end, _walked_from(piece), piece[-1][1]))
    return Trace(rates, levels, output_level, knots, segments, key_up, end, piece[-1][1], interrupted, delta, output_units, velocity, velocity_sensitivity)


def format_time(seconds: float) -> str:
    """``0.4 ms``, ``136 ms``, ``1.25 s``, ``5 min 19 s``: what a human reads."""
    if seconds < 0.01:
        return f"{seconds * 1000:.1f} ms"
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"
    if seconds < 60:
        return f"{seconds:.2f} s"
    whole = round(seconds)
    return f"{whole // 60} min {whole % 60:02d} s"


#: The provenance of every number this module prints: the model of the chip, and what
#: it was checked against.  An answer of seconds that says nothing about where the
#: seconds come from reads as a measurement, and this is not one.
MODEL_NOTE = (
    # two lines, not a wrapped paragraph: a path broken across a line is a path a
    # reader cannot copy, and this one was broken at `envelope-` / `generator.md`
    "the times are the chip's envelope model (Dexed / msfa), not a measurement of this instrument",
    "docs/instrument/envelope-generator.md §9",
)


def summary(run: Trace) -> str:
    """One envelope on one line, for ``-q``: the attack, the hold, the release, the total.

    The sheet is a table of five segments; the row of `-q` is the same run read as one
    sentence, and the two are built from the same trace so they cannot disagree.
    """
    spans = {name: (start, end) for name, start, end, _f, _t in run.segments}
    attack = spans.get("R1", (0.0, 0.0))[1] - spans.get("R1", (0.0, 0.0))[0]
    release = spans.get("R4", (run.key_up, run.end))[1] - spans.get("R4", (run.key_up, run.end))[0]
    held = spans["sustain"][1] - spans["sustain"][0] if "sustain" in spans else 0.0
    return (
        f"attack {format_time(attack)} · sustain {format_time(held)} · "
        f"release {format_time(release)} · total {format_time(run.end)}"
    )


def timing_table(run: Trace) -> str:
    """The segments of a run: rate, where it goes, how far in dB, how long."""
    lines = ["segment  rate  goes to   distance  duration"]
    for name, start, end, from_units, to_units in run.segments:
        if name == "sustain":
            lines.append(f"sustain     -  (held)    {'':>8}  {format_time(end - start)}")
            continue
        index = int(name[1]) - 1
        distance = (to_units - from_units) * UNIT_DB
        sign = "+" if distance > 0 else "-" if distance < 0 else " "
        lines.append(
            f"{name:<7} {run.rates[index]:>5}  L{index + 1} {run.levels[index]:>2}"
            f"   {sign}{abs(distance):>6.1f} dB  {format_time(end - start)}"
        )
    if run.segments[0][0] == "R1" and run.knots[1][0] == 0.0 and run.knots[1][1] == _JUMP:
        # the jump goes to a fixed point of the unit scale, so its own dB is the same
        # whatever the output level: the old sentence printed the distance of R1 there
        # and called it "below the top", which was the one thing it was not
        from_units = run.segments[0][3]
        lines.append(
            f"note-on: the level jumps at once to {(from_units - TOP) * UNIT_DB:.0f} dB, "
            "where the first rise starts"
        )
    if run.scaling_delta:
        lines.extend(textwrap.wrap(
            f"keyboard rate scaling speeds every rate up here (about x{2 ** (run.scaling_delta / 4):.1f}): "
            "the stored rates are those of the lowest notes",
            width=REPORT_WIDTH, subsequent_indent="  ",
        ))
    if run.interrupted:
        lines.append(f"key up came during {run.interrupted}: the release starts from where the level is")
    if run.velocity is not None:
        offset = (run.output_units - (_scaled(run.output_level) << 5)) / 32
        lines.append(
            f"velocity {run.velocity}, KVS {run.velocity_sensitivity}: the operator level "
            f"moves {offset:+.1f} steps"
        )
    total = format_time(run.end)
    if run.never_silent:
        lines.append(f"total {total}, then it stays at {(run.final_units - TOP) * UNIT_DB:.1f} dB "
                     "(L4 above silence: the note never ends)")
    elif run.never_ends:
        lines.append(f"total {total}: L4 is above 0, so the voice is never freed (the rule of Dexed), "
                     "though the level has reached silence")
    else:
        lines.append(f"total {total} (key up at {format_time(run.key_up)})")
    return "\n".join(lines)


# --- drawing -----------------------------------------------------------------

#: the bit of each dot of a Braille cell: _DOT[column][row] (kept for the callers
#: that still build a canvas by hand; the drawing itself goes through `glyphs`)
_DOT = ((0x01, 0x02, 0x04, 0x40), (0x08, 0x10, 0x20, 0x80))
AXES = ("db", "level", "amplitude")
_LEVEL_UNITS = [level_units(level) for level in range(100)]


def _axis_value(units: float, axis: str) -> float:
    """dB (-90..0), level (0..99) or linear amplitude (0..1) of an internal level."""
    if axis == "db":
        return (units - TOP) * UNIT_DB
    if axis == "amplitude":
        return 0.0 if units <= FLOOR else 10 ** ((units - TOP) * UNIT_DB / 20)
    if units <= _LEVEL_UNITS[0]:
        return 0.0
    for level in range(1, 100):
        if units <= _LEVEL_UNITS[level]:
            low, high = _LEVEL_UNITS[level - 1], _LEVEL_UNITS[level]
            return level if high == low else level - 1 + (units - low) / (high - low)
    return 99.0


#: what the vertical axis spans and where it is labelled
_RANGE = {
    "db": (-(TOP - FLOOR) * UNIT_DB, 0.0, (0, -20, -40, -60, -80)),
    "level": (0.0, 99.0, (99, 75, 50, 25, 0)),
    "amplitude": (0.0, 1.0, (1.0, 0.75, 0.5, 0.25, 0.0)),
}


def _ticks(span: float, count: int = 8) -> tuple[float, list[float]]:
    """A round time step giving about ``count`` ticks, and the ticks themselves."""
    if not math.isfinite(span) or span < 0:
        raise ValueError("time ticks need a finite nonnegative span")
    if count < 1:
        raise ValueError("time ticks need a positive tick count")
    step = next(
        (s for s in (0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1200)
         if span / s <= count),
        None,
    )
    if step is None:
        step = 1200.0
        # Continue 5, 10, 20 minutes as 50, 100, 200 minutes, then by decades.
        # Use the span itself rather than multiplying past it or overflowing.
        while span / step > count:
            for factor in (2.5, 2, 2):
                step = span if step > span / factor else step * factor
                if span / step <= count:
                    break
    return step, [i * step for i in range(int(span / step) + 1)]


def _time_label(t: float, span: float) -> str:
    """One unit for the whole axis: ``500 ms``, or ``1.5 s``, never both.

    The unit belongs to the axis, not to the tick: a line reading ``500 ms  1 s
    1500 ms`` makes the reader convert, and the axis has to be read at a glance.
    """
    if t == 0:
        return "0"
    if span <= 1.5:
        return f"{t * 1000:.0f} ms"
    if span <= 100:
        return f"{t:.0f} s" if t == int(t) else f"{t:.1f} s"
    return f"{int(t) // 60}:{int(t) % 60:02d}"


def plot_span(runs: list[Trace]) -> float:
    """The time span a figure needs: the longest run, with a margin at its end."""
    span = max(r.end for r in runs) * (
        1 + max(0.30 if r.never_ends else 0.03 for r in runs)
    )
    # A zero-duration release still needs an axis: one minimum tick of display
    # space, not extra envelope time. Every positive duration keeps its own span.
    return span if span else 0.05


def render_plot(
    runs: list[Trace],
    *,
    axis: str = "db",
    width: int = 80,
    height: int = 16,
    labels: list[str] | None = None,
    span: float | None = None,
    glyphs=BRAILLE,
    names_row: str = "compact",
    events: bool = True,
    event_marks: bool = False,
    markers: bool = True,
    labelled: bool = True,
) -> str:
    """The figure: curves in Braille, markers, axes and the row of the key events.

    Everything is positioned in *dots* (two per cell horizontally, four vertically)
    from one time scale, so a marker line, its tick, its name and the arrow of the
    event row sit on the same column.  With several runs the curves share the
    scale and are named by ``labels``; the segment names are those of the first.
    ``span`` fixes the time axis when several figures have to share it; the default
    is the span of these runs.

    The spine is ``figures/curve.py``; what is here is the figure of the envelope: the
    dots of a curve whose amplitude axis is curved between two knots, the light lines
    of the segment ends and the firm ones of the key events, the level each segment
    aims at written beside it, and the row that names the two key events.
    ``event_marks`` puts arrows on the axis for a panel with a shared event legend.
    If both events round to the same cell, note-off gets a second aligned row.
    """
    low, high, tick_values = _RANGE[axis]
    unit = {"db": "dB", "level": "L", "amplitude": "%"}[axis]
    scale = 100 if axis == "amplitude" else 1
    if span is None:
        span = plot_span(runs)
    grid = Grid(width, height, glyphs)
    dots_x = grid.dots_x
    first = runs[0]
    x_axis = Axis(0.0, span)
    y_axis = Axis(low, high, label=unit)

    def px(t: float) -> int:
        return grid.column(t, 0.0, span)

    def py(units: float) -> int:
        return grid.row(_axis_value(units, axis), low, high)

    # dotted marker lines: a light one at the end of each segment, a firmer one at key-up.
    # In a grid of six panels the light ones have no names row to explain them, so the
    # caller can leave them out
    if markers:
        for _, start, _, _, _ in first.segments[1:] if len(runs) == 1 else ():
            grid.vertical(px(start), (0,))
    # the note-on is not a column: it is the first dot of the time axis and the arrow
    # of the event row, and a full-height line at column 0 said "an event is here"
    # over and over without saying where the level starts
    # a key-up outside the window has no column: an arrow clamped at the edge would
    # say that something happens there, and the event row says where it really is
    key_columns = (px(first.key_up),) if first.key_up <= span else ()
    for column in key_columns:
        grid.vertical(column, (0, 2))
    marked = grid.marked()

    ends = []
    for r in runs:
        # a curve that outlasts the window is cut at its edge, not piled up against it:
        # every point of the tail would land in the last column and draw a vertical line
        # there, which would read as the curve falling at the edge
        stop = min(r.end, span)
        points = [(px(r.knots[0][0]), py(r.knots[0][1]))]
        previous = r.knots[0]
        for knot in r.knots[1:]:
            if knot[0] > stop:
                break
            if knot[0] > previous[0]:  # sample the piece: the amplitude axis is curved
                for x in range(px(previous[0]) + 1, px(knot[0])):
                    t = x / (dots_x - 1) * span
                    points.append((x, py(previous[1] + (knot[1] - previous[1]) * (t - previous[0]) / (knot[0] - previous[0]))))
            points.append((px(knot[0]), py(knot[1])))
            previous = knot
        if r.end > span:
            points.append((px(span), py(r.units_at(span))))
        else:
            points.append((dots_x - 1, py(r.knots[-1][1])))
        ends.append(points[-1])
        grid.polyline(points)

    text = [list(row) for row in grid.text()]
    # a curve still moving when the window ends is cut at the edge, and the edge says it
    cut = []
    for index, r in enumerate(runs):
        if r.end > span * 1.0005:
            row = min(height - 1, py(r.units_at(span)) // grid.glyphs.dy)
            text[row][width - 1] = "▸"
            cut.append(r)
    # a name may sit over a light marker line, never over the curve or a key line
    taken = [[False] * width for _ in range(height)]
    for y in range(height):
        for x in range(width):
            taken[y][x] = bool(grid.canvas[y][x]) and not (
                marked[y][x] and glyphs.light(grid.canvas[y][x])
            )
    for column in key_columns:
        for y in range(height):
            taken[y][column // glyphs.dx] = True

    def put(row: int, col: int, word: str) -> bool:
        if not (0 <= row < height and 0 <= col and col + len(word) <= width):
            return False
        if any(taken[row][i] for i in range(max(0, col - 1), min(width, col + len(word) + 1))):
            return False
        for i, ch in enumerate(word):
            text[row][col + i] = ch
            taken[row][col + i] = True
        return True

    def annotate(x: int, y: int, word: str, *, leftwards: bool = False) -> None:
        """Put ``word`` next to the dot (x, y): the nearest free place, right first."""
        row, col = y // grid.glyphs.dy, x // grid.glyphs.dx
        right, left = (1, 2), (-len(word), -len(word) - 1)
        places = [(dr, dc) for dr in (-1, 1, -2, 2, 0, -3, 3) for dc in (left + right if leftwards else right + left)]
        for dr, dc in places:
            if put(row + dr, col + dc, word):
                return

    if len(runs) == 1:  # the level each segment aims at, named as the parameter
        for name, start, end, _, to_units in first.segments:
            if end > span:  # its end is outside the window: the table says the rest
                continue
            if name != "sustain" and end > start and not (name == "R4" and first.never_ends):
                annotate(px(end), py(to_units), f"L{name[1]}={first.levels[int(name[1]) - 1]}")
    # the curves are named where they differ: at the key up if they are apart there, else at the end
    at_key = [(px(r.key_up), py(r.units_at(r.key_up))) for r in runs]
    anchors = at_key if len({y // grid.glyphs.dy for _, y in at_key}) == len(runs) else ends
    for (x, y), name in zip(anchors, labels or [""] * len(runs)):
        if name:
            annotate(x, y, name, leftwards=True)

    # the cells run to `width`, so a curve that ends before the last column would
    # leave the rest of the row as trailing spaces
    cells = ["".join(row) for row in text]
    if labelled:
        rows = [row.rstrip() for row in body_rows(
            grid, list(tick_values), y_axis, label_width=4, rows=cells, scale=scale)]
    else:
        # a panel of a grid whose six panels share one scale: the numbers are on the
        # left column, and here only the spine, so the curve gets the cells.  The
        # empty head row keeps this block as tall as the labelled one
        rows = [""] + [row.rstrip() for row in body_rows(
            grid, [], Axis(low, high), label_width=1, rows=cells, scale=scale)]

    # the time axis: a tick under every marker line, the segment names, the time labels
    marks: dict[int, str] = {}
    for _, start, end, _, _ in first.segments if len(runs) == 1 else first.segments[:0]:
        marks[px(start) // grid.glyphs.dx] = "┴"
        marks[px(end) // grid.glyphs.dx] = "┴"
    for column in key_columns:
        marks[column // grid.glyphs.dx] = "┴"
    event_column = px(first.key_up) // glyphs.dx if key_columns else None
    if event_marks:
        marks[0] = "↑"
        if event_column is not None and event_column > 0:
            marks[event_column] = "↓"
    rows.append(axis_row(grid, x_axis, marks=marks, lead=4 if labelled else 1))
    if event_marks and event_column == 0:
        rows.append(" " * (5 if labelled else 2) + "↓")
    names, spill = [" "] * width, []
    for name, start, end, _, _ in first.segments if len(runs) == 1 else ():
        a, b = px(start) // glyphs.dx, px(end) // glyphs.dx
        place = a + max(0, (b - a - len(name)) // 2)
        if b - a > len(name) and all(c == " " for c in names[place:place + len(name)]):
            names[place:place + len(name)] = name
        else:
            spill.append((a, name))
    # the segment names take one row, or two when a name has to leave its stretch;
    # in a small panel of a grid that second row shifts every line below it, so the
    # caller chooses: `compact` the rows it needs, `reserve` both of them always,
    # `none` neither (the ticks stay, and the table of the command names them)
    word_rows = ["".join(names).rstrip(), spread(spill, width)]
    if names_row == "none":
        word_rows = []
    elif names_row == "compact":
        word_rows = [row for row in word_rows if row]
    for row in word_rows:
        rows.append("     " + row)
    ticks = []
    for t in _ticks(span)[1]:
        word = _time_label(t, span)
        ticks.append((max(0, px(t) // glyphs.dx - len(word) // 2), word))
    if labelled:
        rows.append("     " + spread(ticks, width))
    else:
        rows.append("")  # the same row, empty: the rows of a grid must stay aligned

    # the key events: the arrow is under its marker line; two rows when they are close
    if not events:  # a grid of figures shares them, and says so once under the grid
        return "\n".join(rows)
    on, off = "↑ note-on (key down)", "↓ note-off (key up)"
    if first.key_up > span:
        # a window shorter than the note: the key-up arrow would sit at the edge and
        # announce an event that is not there, so the row says where it really is
        rows.append("     " + on)
        rows.append(
            "     the key goes up at "
            f"{format_time(first.key_up)}, outside this window of {format_time(span)}"
        )
        return "\n".join(rows)
    column = min(px(first.key_up) // glyphs.dx, width - 1)
    begin = column
    if column + len(off) > width:  # no room to the right: the sentence ends at the arrow
        off, begin = "note-off (key up) ↓", column - len(off) + 1
    if begin > len(on) + 1:
        rows.append("     " + on + " " * (begin - len(on)) + off)
    else:
        rows += ["     " + on, "     " + " " * begin + off]
    return "\n".join(rows)
