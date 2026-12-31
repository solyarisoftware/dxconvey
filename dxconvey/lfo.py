"""The LFO of a DX7 voice: six waveforms, a speed, a delay, and two depths.

The LFO is one oscillator for the whole instrument on a DX7 and one per voice on
a DX7II (*"There was only one LFO in the original DX7, so all voices were
affected in exactly the same way by the LFO settings. In the new DX, there are
sixteen LFOs, one for each voice"* — DX7II FD/D Owner's Manual p. 51), and this
module holds what a file can say about it: the waveform (3 bits), the speed, the
delay, the two depths `PMD`/`AMD`, the key sync bit of the voice and — on a
DX7II — the single/multi mode of the supplement.

**The waveforms** are the six of the voice byte, in the byte's order, as one
model generates them (`source/msfa/lfo.cc`): a signal in 0..1 whose 0.5 is the
rest position the two consumers read.  The pitch side takes `signal - 0.5`, so
the curve is a deviation up and down; the amplitude side takes `1 - signal`, so
the tremolo carves the level down and only down.  `sample & hold` is a pseudo
random sequence and not a stretch of sine: the values on the figures are the
model's own 8-bit generator, not a DX7's.

**The speed** is 0-99 and it is a frequency: `FREQUENCIES` is hexter's table,
which interpolates Jamie Bullock's measurements of a real instrument, and
`DEXED_FREQUENCIES` is Dexed's; the two agree within a few per cent, and the
range is 0.0625 Hz (a 16.0 s cycle) to 47.2 Hz (a 21 ms cycle).  Dexed's phase
arithmetic carries an extra factor 1.0334 (`4437500000.0` where 2**32 would do),
i.e. an emulator plays the LFO about 3 % fast at the top of the scale; what the
two implementations agree on is the table, and the document says so.

**The delay** is not a fade from the first instant: the modulation *holds at
zero* for a time and then comes in over a ramp, and the two phases have their own
increments in the model.  What a delay is worth in seconds is model arithmetic
and not Yamaha's — the manual only says "a delay between initial key closure and
application of LFO modulation" (`docs/instrument/lfo.md` §4 keeps the point open).

Three known departures are worth naming, because the figures follow them and a
document that hid them would look as if it had measured a DX7:

* the *phase at key down*: Dexed's `Lfo::keydown()` resets it to the middle of
  the cycle (`1 << 31`), the figures here start at 0;
* the *delay start*: Dexed restarts it when a phrase starts (its `keydown()` is
  called only while no note is held), so its delay is per phrase and not per note;
* the *sample & hold* sequence, whose first value in Dexed comes from an
  uninitialised byte: here it starts from 0, so the figures are reproducible.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import dx7, sounds
from .figures.canvas import spread
from .figures.curve import Axis, Grid, Series, axis_row, body_rows, words_row
from .figures.grid import grid as grid_layout
from .figures.glyphs import BRAILLE

#: the six waveforms of the voice byte, in the byte's order
WAVEFORMS = dx7.LFO_WAVEFORMS
#: the values the DX7 init voice carries (`dx7.INIT_VOICE`: triangle, speed 35)
DEFAULT_WAVE = 0
DEFAULT_SPEED = 35
DEFAULT_DELAY = 0
#: the speed -> frequency table has one entry per speed value
SPEEDS = tuple(range(100))

#: What one step of the pitch modulation sensitivity (`PMS`, 0-7) is worth, in
#: **semitones of vibrato at `PMD` 99**: hexter's ``dx7_voice_pms_to_semitones``
#: (``src/dx7_voice_tables.c``), an average of Jamie Bullock's TX-data
#: measurements.  Two edits of its author are kept as they are, because they are
#: his reading and not the instrument's: the measured value at `PMS` 7 is
#: **11.722111** and the table says **12.0** (a full octave, deliberately), and an
#: apparent ~0.1 semitone positive bias in the data is ignored.  The depth is
#: linear in `PMD`: ``PMS_SEMITONES[pms] * pmd / 99``.
PMS_SEMITONES = (0.0, 0.450584, 0.900392, 1.474744, 2.587385, 4.232292, 6.982097, 12.0)

#: The same sensitivity as Dexed reads it: ``pitchmodsenstab`` in
#: ``source/msfa/dx7note.cc``, a multiplier on an exponential ramp (the PMS bits
#: of the LFO byte are its index).  The two readings are the same curve — this one
#: in units of 1/255, hexter's in semitones — and they agree within 4.4%.
DEXED_PMS_FACTORS = (0, 10, 20, 33, 55, 92, 153, 255)

#: The speed of the LFO in Hz, speed 0-99.  hexter's table
#: (``src/dx7_voice_tables.c``, ``dx7_voice_lfo_frequency``), which interpolates
#: Jamie Bullock's measurements of a real DX7.  Its last entry is 47.174400 Hz,
#: and the instrument's own table does not move again after speed 99.
FREQUENCIES = (
    0.062506, 0.124815, 0.311474, 0.435381, 0.619784,
    0.744396, 0.930495, 1.116390, 1.284220, 1.496880,
    1.567830, 1.738994, 1.910158, 2.081322, 2.252486,
    2.423650, 2.580668, 2.737686, 2.894704, 3.051722,
    3.208740, 3.366820, 3.524900, 3.682980, 3.841060,
    3.999140, 4.159420, 4.319700, 4.479980, 4.640260,
    4.800540, 4.953584, 5.106628, 5.259672, 5.412716,
    5.565760, 5.724918, 5.884076, 6.043234, 6.202392,
    6.361550, 6.520044, 6.678538, 6.837032, 6.995526,
    7.154020, 7.300500, 7.446980, 7.593460, 7.739940,
    7.886420, 8.020588, 8.154756, 8.288924, 8.423092,
    8.557260, 8.712624, 8.867988, 9.023352, 9.178716,
    9.334080, 9.669644, 10.005208, 10.340772, 10.676336,
    11.011900, 11.963680, 12.915460, 13.867240, 14.819020,
    15.770800, 16.640240, 17.509680, 18.379120, 19.248560,
    20.118000, 21.040700, 21.963400, 22.886100, 23.808800,
    24.731500, 25.759740, 26.787980, 27.816220, 28.844460,
    29.872700, 31.228200, 32.583700, 33.939200, 35.294700,
    36.650200, 37.812480, 38.974760, 40.137040, 41.299320,
    42.461600, 43.639800, 44.818000, 45.996200, 47.174400,
)

#: The same table as Dexed computes it (``source/msfa/lfo.cc``, ``lfoSource``):
#: the numbers are hertz, and the model's phase arithmetic multiplies them by an
#: extra 1.0334 — the departure the module docstring names.
DEXED_FREQUENCIES = (
    0.062541, 0.125031, 0.312393, 0.437120, 0.624610,
    0.750694, 0.936330, 1.125302, 1.249609, 1.436782,
    1.560915, 1.752081, 1.875117, 2.062494, 2.247191,
    2.374451, 2.560492, 2.686728, 2.873976, 2.998950,
    3.188013, 3.369840, 3.500175, 3.682224, 3.812065,
    4.000800, 4.186202, 4.310716, 4.501260, 4.623209,
    4.814636, 4.930480, 5.121901, 5.315191, 5.434783,
    5.617346, 5.750431, 5.946717, 6.062811, 6.248438,
    6.431695, 6.564264, 6.749460, 6.868132, 7.052186,
    7.250580, 7.375719, 7.556294, 7.687577, 7.877738,
    7.993605, 8.181967, 8.372405, 8.504848, 8.685079,
    8.810573, 8.986341, 9.122423, 9.300595, 9.500285,
    9.607994, 9.798158, 9.950249, 10.117361, 11.251125,
    11.384335, 12.562814, 13.676149, 13.904338, 15.092062,
    16.366612, 16.638935, 17.869907, 19.193858, 19.425019,
    20.833333, 21.034918, 22.502250, 24.003841, 24.260068,
    25.746653, 27.173913, 27.578599, 29.052876, 30.693677,
    31.191516, 32.658393, 34.317090, 34.674064, 36.416606,
    38.197097, 38.550501, 40.387722, 40.749796, 42.625746,
    44.326241, 44.883303, 46.772685, 48.590865, 49.261084,
)

#: The delay: Dexed's counter advances by ``DELAY_UNIT`` times its increment per
#: second (``Lfo::init``: ``N * 25190424 / sample_rate`` per block of ``N``,
#: ``sample_rate / N`` blocks per second).  The state is 32 bits, and the model
#: holds the modulation at zero over the first half and ramps it over the second.
DELAY_UNIT = 25190424
_DELAY_HALF = 1 << 31
#: the model's smallest ramp increment, whatever the delay is set to
_DELAY_MIN_INCREMENT = 0x80


def waveform_of(text: str | int) -> int:
    """The number 0-5 of a waveform, from its name or from its number."""
    if isinstance(text, int):
        if not 0 <= text < len(WAVEFORMS):
            raise ValueError(f"the waveform is 0-{len(WAVEFORMS) - 1}, not {text}")
        return text
    word = "".join(text.strip().lower().split())
    for number, name in enumerate(WAVEFORMS):
        if word in (name.replace(" ", ""), name.replace(" ", "_"), str(number)):
            return number
    raise ValueError(
        f"unknown waveform {text!r}: {', '.join(WAVEFORMS)}, or 0-{len(WAVEFORMS) - 1}"
    )


def frequency(speed: int) -> float:
    """The frequency of a speed 0-99, in hertz."""
    if not 0 <= speed <= 99:
        raise ValueError(f"the LFO speed is 0-99, not {speed}")
    return FREQUENCIES[speed]


def period(speed: int) -> float:
    """One cycle of a speed 0-99, in seconds."""
    return 1.0 / frequency(speed)


def speed_of(hertz: float) -> int:
    """The speed whose frequency is the closest to ``hertz``."""
    return min(SPEEDS, key=lambda speed: abs(FREQUENCIES[speed] - hertz))


def delay_increments(delay: int) -> tuple[int, int] | None:
    """The two increments of the delay state: while it holds, and while it ramps.

    ``None`` for a delay of 0, which the model short circuits (``Lfo::reset``:
    ``a == 99`` gives both increments their maximum, i.e. no delay at all).
    """
    if not 0 <= delay <= 99:
        raise ValueError(f"the LFO delay is 0-99, not {delay}")
    hold = 99 - delay
    if hold == 99:
        return None
    first = (16 + (hold & 15)) << (1 + (hold >> 4))
    second = max(_DELAY_MIN_INCREMENT, first & 0xFF80)
    return first, second


def delay_times(delay: int) -> tuple[float, float]:
    """The two phases of a delay ``0-99`` in seconds: how long it holds, how long it ramps."""
    increments = delay_increments(delay)
    if increments is None:
        return 0.0, 0.0
    first, second = increments
    return (
        _DELAY_HALF / (DELAY_UNIT * first),
        _DELAY_HALF / (DELAY_UNIT * second),
    )


def delay_seconds(delay: int) -> float:
    """The whole delay: the hold plus the ramp, in seconds."""
    hold, ramp = delay_times(delay)
    return hold + ramp


def gain(delay: int, at: float) -> float:
    """The depth of the modulation ``at`` seconds after key down, 0..1."""
    increments = delay_increments(delay)
    if increments is None:
        return 1.0
    hold, ramp = delay_times(delay)
    if at < hold:
        return 0.0
    return min(1.0, (at - hold) / ramp) if ramp else 1.0


def _hold_values() -> tuple[float, ...]:
    """The model's sample & hold sequence: an 8-bit generator, one value per cycle."""
    state = 0
    values = []
    for _ in range(256):
        state = (state * 179 + 17) & 0xFF
        values.append(((state ^ 0x80) + 1) / 256)
    return tuple(values)


#: the values of the ``sample & hold`` waveform, one per cycle, from the model's seed
HOLD_VALUES = _hold_values()


def hold_signal(cycle: int) -> float:
    """The value of the ``sample & hold`` waveform in its ``cycle``-th cycle."""
    return HOLD_VALUES[cycle % 256]


def signal(wave: int | str, phase: float) -> float:
    """One waveform at one phase of its cycle, 0..1 (0.5 is the rest position).

    The six are Dexed's (``Lfo::getsample``): a triangle that rises over the
    first half cycle and falls over the second, two sawtooths that each turn in
    the middle of the cycle, a square, a sine centred on 0.5, and the sample &
    hold, whose value changes once per cycle.
    """
    number = waveform_of(wave)
    position = phase - math.floor(phase)
    if number == 0:  # triangle: 0 at the start of the cycle, 1 in the middle
        return 2 * position if position < 0.5 else 2 * (1 - position)
    if number == 1:  # saw down: falls from the middle, then from the top
        return 0.5 - position if position < 0.5 else 1.5 - position
    if number == 2:  # saw up: rises to the middle, then from the bottom
        return 0.5 + position if position < 0.5 else position - 0.5
    if number == 3:  # square: high for the first half of the cycle
        return 1.0 if position < 0.5 else 0.0
    if number == 4:  # sine: the model's own table, centred on 0.5
        return 0.5 + 0.5 * math.sin(2 * math.pi * position)
    return hold_signal(int(phase))  # sample & hold


def waveform_curve(
    wave: int | str,
    speed: int,
    *,
    cycles: float = 2.0,
    seconds: float | None = None,
    delay: int = DEFAULT_DELAY,
    samples: int = 480,
) -> Series:
    """One waveform over ``cycles`` of its own cycle, as the modulation it drives.

    The window is ``cycles`` periods of the LFO unless ``seconds`` says otherwise,
    and it is stretched to show the delay when there is one.  What is drawn is
    what the *operator* gets: the signal read from its rest position (0.5, §1 of
    `docs/instrument/lfo.md`) and multiplied by the delay depth, so a delay that holds the
    modulation at zero comes out as a flat start and not as a fade from the first
    instant.  On the pitch side the curve is the deviation of the note; on the
    amplitude side the level is carved down where the curve is low, because the
    model reads ``1 - signal`` there.
    """
    hertz = frequency(speed)
    span = seconds if seconds is not None else cycles / hertz
    if seconds is None and delay:
        span = max(span, delay_seconds(delay) * 1.10)
    number = waveform_of(wave)
    label = WAVEFORMS[number] if number < len(WAVEFORMS) else f"waveform {number}"
    # a hold is a staircase, not a line that slides from one value to the next
    curve = Series(name=f"speed {speed} · {label}", step=number == 5)
    for index in range(samples + 1):
        at = span * index / samples
        if math.isinf(at) and math.isfinite(span):
            # Keep ordinary rounding; reorder only an overflowing intermediate product.
            at = span * (index / samples)
        # the last sample lands on the first instant of the *next* cycle, and a hold
        # would pick a value that the window does not contain: it showed as a vertical
        # stroke on the right edge of the panel
        phase = min(hertz * at, hertz * span - 1e-9)
        value = hold_signal(int(phase)) if number == 5 else signal(number, phase)
        curve.points.append((at, (value - 0.5) * 2 * gain(delay, at)))
    return curve


def pitch_cents(settings: "Settings") -> float:
    """The depth of the vibrato in cents: ``PMS_SEMITONES[pms] * pmd / 99``.

    The figure used to normalise the curve to -1 … +1, so a voice with a 22-cent
    vibrato and one with a 1200-cent wobble drew the identical picture and the reader
    had to find the table to tell them apart.  The model knows the
    number, so the axis says it.
    """
    return PMS_SEMITONES[settings.pitch_mod_sensitivity] * settings.pitch_mod_depth / 99 * 100


def axis_limit(value: float) -> float:
    """The smallest round number at or above ``value``: 1, 2, 2.5 or 5 times a decade.

    The axis of a figure is labelled with its own limit, and a limit taken from the
    data (`22.34 cents`) prints as `24.5791`, which does not fit the five columns of
    the margin and is not a number anybody reads.  The scale of the micro tunings is
    snapped the same way.
    """
    if value <= 0:
        return 1.0
    decade = 10.0 ** math.floor(math.log10(value))
    for step in (1.0, 2.0, 2.5, 5.0, 10.0):
        if value <= step * decade + 1e-9:
            return step * decade
    return 10.0 * decade


def cents_curve(
    settings: "Settings",
    *,
    wave: int | None = None,
    cycles: float = 2.0,
    seconds: float | None = None,
    samples: int = 480,
) -> Series:
    """The vibrato of a voice as a curve in **cents**, named with its depth."""
    depth = pitch_cents(settings)
    curve = waveform_curve(
        settings.wave if wave is None else wave,
        settings.speed,
        cycles=cycles,
        seconds=seconds,
        delay=settings.delay,
        samples=samples,
    )
    return Series(
        name=f"±{depth:.1f} cents",
        points=[(at, value * depth) for at, value in curve.points],
        step=curve.step,
    )


def rate_curve() -> Series:
    """The speed -> frequency table as a curve."""
    return Series(name="speed", points=[(float(speed), frequency(speed)) for speed in SPEEDS])


def delay_curve(delay: int, *, samples: int = 480) -> Series:
    """The depth of the modulation after key down, 0..1, for one delay."""
    span = delay_seconds(delay) or 0.05
    return Series(name=f"delay {delay}", points=[
        (span * index / samples, gain(delay, span * index / samples))
        for index in range(samples + 1)
    ])


def time_ticks(span: float, step: float | None = None, count: int = 4) -> list[tuple[float, str]]:
    """The time ticks of a figure: 0, then multiples of ``step`` up to ``span``.

    With no ``step`` the ticks are the LFO's own period when the window holds a
    few of them, which is what makes a waveform figure readable: the marks fall
    on the cycle boundaries.  Ticks that would not fit are left out by `render`.
    """
    if step is None:
        step = span / count
    ticks = [(0.0, "0")]
    value = step
    while value <= span + step / 100:
        ticks.append((value, time_label(value)))
        value += step
    return ticks


def time_label(seconds: float) -> str:
    """A time in seconds or milliseconds, the way the figures print it."""
    if seconds == 0:
        return "0"
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"
    if seconds < 60:
        return f"{seconds:.2f} s"
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def _ticks(low: float, high: float, count: int = 4) -> list[float]:
    """``count`` round values between ``low`` and ``high``, the ends included."""
    step = (high - low) / count
    magnitude = 10 ** math.floor(math.log10(step))
    for factor in (1, 2, 2.5, 5, 10):
        if step <= factor * magnitude:
            step = factor * magnitude
            break
    value = math.ceil(low / step - 1e-9) * step
    values = []
    while value <= high + step / 100:
        values.append(round(value, 6))
        value += step
    return values


def render(
    curves: list[Series],
    *,
    y_low: float,
    y_high: float,
    y_word: str = "",
    y_ticks: list[float] | None = None,
    x_ticks: list[tuple[float, str]] | None = None,
    width: int = 80,
    height: int = 12,
    legend: bool = True,
    glyphs=BRAILLE,
    labelled: bool = True,
) -> str:
    """The figure: one or more curves in Braille characters, axes, and a legend.

    ``legend=False`` drops the tick labels and the names of the curves: it is the
    form a grid wants, where the name is the title over the figure.

    The horizontal scale is the one the curves share, and the caller passes the
    curves of one figure already in it.  The vertical axis is labelled with its
    values, the horizontal one with its ticks, and the curves are named under it.

    The spine is ``figures/curve.py``; what is here is the figure of the LFO: which
    values its vertical axis labels, and the three rows of words under the drawing.
    """
    if not curves or not curves[0].points:
        raise ValueError("a figure needs at least one curve with a point")
    if width < 20 or height < 5:
        raise ValueError("a figure needs at least 20 cells of width and 5 rows")
    x_low = min(point[0] for curve in curves for point in curve.points)
    x_high = max(point[0] for curve in curves for point in curve.points)
    if x_high <= x_low:
        x_high = x_low + 1.0
    x = Axis(x_low, x_high)
    y = Axis(y_low, y_high, label=y_word)
    grid = Grid(width, height, glyphs)
    for curve in curves:
        grid.draw(curve, x, y)

    labels = y_ticks if y_ticks is not None else _ticks(y_low, y_high)
    if labelled:
        rows = body_rows(grid, labels, y, label_width=5)
        lead = 5
    else:
        # a figure of a grid whose panels share one scale: the numbers are on the
        # left column, and here only the spine, so the curve gets the cells.  The
        # empty row keeps this block the same height as the labelled one, or the two
        # columns of a pair would not share their rows
        rows = [""] + body_rows(grid, [], Axis(y_low, y_high), label_width=1)
        lead = 1
    ticks = x_ticks or []
    marks = {grid.cell(at, x_low, x_high): "┬" for at, _ in ticks}
    rows.append(axis_row(grid, x, marks=marks, lead=lead))
    if legend:
        rows.extend(_legend(grid, curves, ticks, x_low, x_high, lead + 1))
    return "\n".join(rows)


def _legend(
    grid: Grid,
    curves: list[Series],
    ticks: list[tuple[float, str]],
    x_low: float,
    x_high: float,
    lead: int = 6,
) -> list[str]:
    """The tick labels under their marks, then the names of the curves."""
    rows = []
    if ticks:
        placed: list[tuple[int, str]] = []
        for at, word in ticks:
            start = min(
                max(0, grid.cell(at, x_low, x_high) - len(word) // 2),
                max(0, grid.width - len(word)),
            )
            if placed and start <= placed[-1][0] + len(placed[-1][1]):
                continue
            placed.append((start, word))
        row = words_row(placed, grid.width, lead=lead)
        if row.strip():
            rows.append(row)
    names = spread(
        [(0, curves[0].name)] if len(curves) == 1 else _name_columns(curves), grid.width
    )
    if names:
        rows.append(words_row([(0, names)], grid.width, lead=lead))
    return rows


def _name_columns(curves: list[Series]) -> list[tuple[int, str]]:
    """The curve names side by side, in the order they were passed."""
    out = []
    cursor = 0
    for curve in curves:
        out.append((cursor, curve.name))
        cursor += len(curve.name) + 2
    return out


# --- reading a voice ---------------------------------------------------------

@dataclass
class Settings:
    """The LFO of one voice, as a file holds it."""

    wave: int
    speed: int
    delay: int
    pitch_mod_depth: int
    amp_mod_depth: int
    pitch_mod_sensitivity: int
    sync: bool
    #: amplitude modulation sensitivity per operator, `AMS`, 1-based keys
    ams: dict[int, int] = field(default_factory=dict)
    #: the operators that sound, 1-based: an `AMS` on any other modulates nothing,
    #: so it is not a tremolo the voice hears (`sounds.audible`)
    sounding: frozenset[int] = field(default_factory=frozenset)
    #: the operators whose `AMS` came from the DX7II supplement's three bits: empty
    #: when the file carries no supplement, or when its field is 0 everywhere
    ams_from_supplement: tuple[int, ...] = ()
    #: the operators whose `AMS` the voice block supplied, because the supplement
    #: holds 0 there: the column has two sources exactly when both tuples are filled
    ams_from_block: tuple[int, ...] = ()
    #: the DX7II-only single/multi mode of the supplement: `None` when the file
    #: carries no supplement for this voice, i.e. when it cannot say
    mode: str | None = None

    @classmethod
    def of(
        cls, voice: dx7.Voice, supplement: "dx7.Supplement | None" = None
    ) -> "Settings":
        """The LFO of a voice, with the supplement when the file carried one."""
        mode = None
        if supplement is not None:
            field_ = supplement.supplement_field("lfo_trigger")
            mode = field_.render(supplement.params["lfo_trigger"])
        # the supplement's three bits where it sets them, the block's two where it
        # holds 0: `dx7.ams_of` is the one map — the operator number reaches its block
        # as `6 - op`, because `voice.operators[0]` is **OP6** — and the axis of the
        # taxonomy reads it too
        ams = dx7.ams_of(voice, supplement)
        written = supplement.ams if supplement is not None else {}
        return cls(
            wave=(voice.raw[116] >> 1) & 0x07,
            speed=voice.lfo_speed,
            delay=voice.lfo_delay,
            pitch_mod_depth=voice.lfo_pitch_mod_depth,
            amp_mod_depth=voice.lfo_amp_mod_depth,
            pitch_mod_sensitivity=voice.pitch_mod_sensitivity,
            sync=voice.lfo_sync,
            ams=ams,
            sounding=frozenset(op for op, _ in sounds.audible(voice)),
            # which of the two fields supplied each number: a value the supplement does
            # not hold and the block does is the block's, and the provenance is derived
            # from the map rather than from a second spelling of the rule
            ams_from_supplement=tuple(op for op in range(1, 7) if written.get(op)),
            ams_from_block=tuple(
                op for op in range(1, 7) if ams[op] and not written.get(op)
            ),
            mode=mode,
        )

    @property
    def waveform(self) -> str:
        """The name of the waveform: the six the machine has, or the value it holds."""
        if self.wave < len(WAVEFORMS):
            return WAVEFORMS[self.wave]
        return f"not one of the six ({self.wave})"

    @property
    def tremolo_operators(self) -> list[int]:
        """The operators a tremolo reaches: `AMS` above zero, and they sound."""
        return [
            op for op in range(1, 7) if self.ams.get(op) and op in self.sounding
        ]

    @property
    def vibrato(self) -> bool:
        """Whether the pitch side can sound: it needs a depth *and* a sensitivity."""
        return bool(self.pitch_mod_depth and self.pitch_mod_sensitivity)

    @property
    def tremolo(self) -> bool:
        """Whether the amplitude side can sound: a depth, and an operator that sounds."""
        return bool(self.amp_mod_depth and self.tremolo_operators)

    def describe(self) -> list[str]:
        """This LFO as the lines of a sheet, one property each."""
        hold, ramp = delay_times(self.delay)
        if not hold and not ramp:
            delay = "none: the modulation is there from the first instant"
        else:
            delay = (
                f"nothing for {time_label(hold)}, then {time_label(ramp)} "
                "to full depth"
            )
        if self.mode is None:
            mode = "no supplement in this file: the mode is not in it"
        elif self.mode == "single":
            mode = "single: one LFO for every voice, as on a DX7"
        else:
            mode = "multi: one LFO per voice, a phase each"
        ams_source = self._ams_source()
        return [
            f"wave       {self.waveform}",
            f"speed      {self.speed} · {frequency(self.speed):.4g} Hz · a "
            f"{time_label(period(self.speed))} cycle",
            f"delay      {self.delay} · {delay}",
            f"pitch      PMD {self.pitch_mod_depth} × sensitivity "
            f"{self.pitch_mod_sensitivity} · "
            + (
                f"a vibrato of ±{pitch_cents(self):.1f} cents"
                if self.vibrato
                else "silent: one of the two is zero"
            ),
            "amplitude  AMD "
            f"{self.amp_mod_depth} × AMS "
            + "/".join(str(self.ams[op]) for op in range(1, 7))
            + " · "
            + (
                "a tremolo on OP" + " OP".join(str(op) for op in self.tremolo_operators)
                if self.tremolo
                else "silent: no depth, or no AMS on an operator that sounds"
            ),
            *([f"AMS        {ams_source}"] if ams_source else []),
            "key sync   "
            + (
                "on: the phase starts from the same point at every key down"
                if self.sync
                else "off: the LFO runs free"
            ),
            f"mode       [DX7II only] {mode}",
        ]

    def _ams_source(self) -> str | None:
        """The line that says where the six `AMS` above came from, or `None`.

        The column has two sources only when the supplement sets some operators and the
        voice block supplies others, and that is the one case a reader cannot read off
        the file: the line names the operators the block supplied.  A column of one
        source costs no line.
        """
        if not (self.ams_from_supplement and self.ams_from_block):
            return None
        return (
            "[DX7II only] the supplement's three bits · OP"
            + " OP".join(str(op) for op in self.ams_from_block)
            + " from the voice block"
        )


def grid(
    blocks: list[tuple[str, Series]],
    *,
    width: int = 45,
    height: int = 8,
    columns: int = 2,
    gap: str = "  ",
    y_low: float = -1.0,
    y_high: float = 1.0,
    glyphs=BRAILLE,
) -> str:
    """The shapes side by side: one small figure per curve, its name above it.

    The six waveforms of the LFO are one picture before they are six: a grid of
    two by three lets the eye compare a rise, a fall, a square and a random walk
    without scrolling past six axes.  Each figure keeps its own vertical axis, and
    the time axis is the same for them all: two cycles, from the first sample to
    the last.
    """
    if not blocks:
        return ""
    span = blocks[0][1].points[-1][0]
    # the marks carry the real times, because a tick with no number is a mark that
    # says nothing
    ticks = [(0.0, "0"), (span, time_label(span))]
    figures: list[list[str]] = []
    for index, (label, curve) in enumerate(blocks):
        # the six shapes share one vertical scale, so the numbers are written once, on
        # the left column: six copies of `mod` and of the five values were 30 cells
        # spent to repeat one axis, and each panel gains those cells for the curve
        first = index % columns == 0
        # the title over the panel already names the shape, and the caption under the
        # grid gives the speed: the curve's own name repeated both on every row
        heads = Series(points=curve.points, name="", step=curve.step)
        figure = render(
            [heads],
            labelled=first,
            legend=first,
            y_low=y_low,
            y_high=y_high,
            y_word="mod",
            y_ticks=[y_low, y_low / 2, 0.0, y_high / 2, y_high],
            x_ticks=ticks,
            width=width,
            height=height,
            glyphs=glyphs,
        )
        figures.append([f"  {label}", *figure.splitlines()])
    # the count of columns is the caller's, the arrangement is `figures.grid`: a block
    # is as wide as its widest cell, so the title does not decide the column
    return "\n".join(grid_layout(figures, columns=columns, gap=len(gap)))
