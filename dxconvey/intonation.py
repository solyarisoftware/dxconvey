"""How far a voice is from equal temperament: the reading of `detune.md` §8.

The measure a patch supports, as arithmetic: what the carriers of a voice are,
where each of them sits against the nearest tempered partial at a **declared
key**, how far apart they are from one another, and the one-line verdict the
document describes — *in tune*, *chorused*, *off the grid*, *not on the
keyboard*.  It is printed by ``dxconvey tuning --in FILE --slot N``.

Two things this module is careful about, because both would be lies:

* **the thresholds are a decision, not a measurement** (`detune.md` §8): they are
  parameters here, defaults, and the sheet prints them;
* **the units nobody has measured are not assumed.**  A voice can carry a
  `pitch bias` off its centre and a unison detune depth, and what one step of
  either is worth in cents is in no source consulted (`detune.md` §10.3).  The
  reading reports them as notes and does not fold them into a number.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Optional

from . import algorithms, dx7

#: The key the measures are taken at: **C4**, MIDI 60 — the one the manual's own
#: keyboard drawing is centred on.  A measure that did not declare its key would
#: be a different number for every voice that has a fixed operator in it.
REFERENCE_KEY = 60

#: Carriers nearer than this to each other are heard as one pitch: the threshold
#: under which a voice counts as *in tune* rather than *chorused*.
TUNE_CENTS = 1.0

#: How far a carrier may sit from the nearest tempered partial before the voice is
#: called *off the grid* — the default of ``--snap``.
OFF_CENTS = 5.0

#: The four verdicts of `detune.md` §8, and the one for a voice that cannot be
#: measured at all.
IN_TUNE = "in tune"
CHORUSED = "chorused"
OFF_THE_GRID = "off the grid"
NOT_ON_THE_KEYBOARD = "not on the keyboard"
NOT_APPLICABLE = "not applicable"

#: The centre of the two bipolar `pitch bias` fields: 50 is "the note where it
#: was", and the number is not an amount but a position (`controllers.md` §10).
PITCH_BIAS_CENTRE = 50


@dataclass
class Carrier:
    """One operator that reaches the output, as the measure sees it."""

    operator: int
    fixed: bool
    detune: int
    level: int
    ratio: Optional[float] = None
    hz: Optional[float] = None
    interval: Optional[float] = None
    deviation: Optional[float] = None
    ratio_deviation: Optional[float] = None

    @property
    def sounds(self) -> bool:
        """A carrier at output level 0 is silent, whatever its ratio says."""
        return self.level > 0

    @property
    def counted(self) -> bool:
        """In the number: in ratio mode, not silent, not fixed — an operator that
        does not follow the keyboard has no distance from a tempered partial."""
        return not self.fixed and self.sounds and self.deviation is not None

    @property
    def hz_label(self) -> str:
        return dx7.hz_label(self.hz or 0.0) if self.fixed else ""


@dataclass
class Reading:
    """A voice at one key: its carriers, the spread, the verdict, the notes."""

    key: int
    tune_cents: float
    off_cents: float
    carriers: list[Carrier]
    dispersion: Optional[float]
    verdict: str
    notes: list[tuple[str, str]]

    @property
    def counted(self) -> list[Carrier]:
        return [carrier for carrier in self.carriers if carrier.counted]

    @property
    def off_the_grid(self) -> list[Carrier]:
        return [
            carrier
            for carrier in self.counted
            if carrier.deviation is not None and abs(carrier.deviation) > self.off_cents
        ]

    @property
    def key_name(self) -> str:
        return dx7.note_name(self.key)


def read(
    voice,
    supplement=None,
    key: int = REFERENCE_KEY,
    tune_cents: float = TUNE_CENTS,
    off_cents: float = OFF_CENTS,
) -> Reading:
    """The measure of one decoded voice; ``supplement`` is its DX7II record, if any.

    ``supplement`` is what carries the two fields whose unit nobody has measured
    (`pitch bias`, unison detune depth): without it the reading is still the
    complete measure of the 128 bytes a DX7 voice also holds.
    """
    carriers: list[Carrier] = []
    for operator in sorted(algorithms.by_number(voice.algorithm + 1).carriers):
        block = voice.operators[6 - operator]
        fixed = bool(block["osc_mode"])
        detune = block["osc_detune"]
        carrier = Carrier(
            operator=operator,
            fixed=fixed,
            detune=detune,
            level=block["output_level"],
        )
        if fixed:
            carrier.hz = dx7.fixed_frequency(
                block["osc_freq_coarse"], block["osc_freq_fine"]
            )
        else:
            carrier.ratio = dx7.operator_ratio(block)
            carrier.interval = 1200 * math.log2(carrier.ratio)
            carrier.ratio_deviation = _from_the_grid(carrier.interval)
            cents = carrier.interval + dx7.operator_detune_cents(key, detune)
            # the distance from the *nearest* tempered partial, which is what a
            # listener hears: a fifth is 2 cents off, a bell may be 40 off
            carrier.deviation = _from_the_grid(cents)
        carriers.append(carrier)

    counted = [carrier for carrier in carriers if carrier.counted]
    dispersion: Optional[float] = None
    if len(counted) > 1:
        deviations = [carrier.deviation for carrier in counted if carrier.deviation is not None]
        dispersion = max(deviations) - min(deviations)

    return Reading(
        key=key,
        tune_cents=tune_cents,
        off_cents=off_cents,
        carriers=carriers,
        dispersion=dispersion,
        verdict=_verdict(carriers, counted, dispersion, tune_cents, off_cents),
        notes=_notes(supplement, carriers),
    )


def _from_the_grid(cents: float) -> float:
    """The distance from the nearest tempered partial, in cents, in [-50, +50).

    Folding and not comparing: what a listener hears is how far the partial is
    from the *nearest* note of the grid, so 1.51 is 2 cents above the fifth and
    not 98 cents below the fourth.
    """
    return cents - 100 * round(cents / 100)


def ratio_census(bundles) -> dict:
    """The key-free geometry of a set of voices.

    Different from :func:`read` on purpose: **the detune is left out here**.  A ratio is
    an interval and does not depend on the key played, while the cents of `DET` do (they
    are wider in the bass), so a census that mixed the two would be a number about a key
    nobody played.  What one voice is worth at a declared key is `read`'s answer; this
    is the shape of the whole set, at no key at all.
    """
    voices = 0
    carriers = fixed = ratio = with_fine = detuned = 0
    histogram: dict[int, int] = {}
    distance = {"in tune": 0, "near": 0, "off": 0, "far": 0}
    voices_with: dict[str, int] = {"none": 0, "one": 0, "many": 0}
    spreads: list[float] = []

    for bundle in bundles:
        for voice in bundle.voices:
            if getattr(voice, "is_init", False):
                continue
            voices += 1
            alg = algorithms.by_number(voice.algorithm + 1)
            deviations: list[float] = []
            for operator in sorted(alg.carriers):
                block = voice.operators[6 - operator]
                carriers += 1
                if block["osc_mode"]:
                    fixed += 1
                    continue
                ratio += 1
                with_fine += 1 if block["osc_freq_fine"] else 0
                detuned += 1 if block["osc_detune"] != 7 else 0
                histogram[block["osc_detune"] - 7] = (
                    histogram.get(block["osc_detune"] - 7, 0) + 1
                )
                cents = 1200 * math.log2(dx7.operator_ratio(block))
                deviation = _from_the_grid(cents)
                deviations.append(deviation)
                distance[
                    "in tune"
                    if abs(deviation) <= 0.5
                    else "near"
                    if abs(deviation) <= 5
                    else "off"
                    if abs(deviation) <= 20
                    else "far"
                ] += 1
            if len(deviations) < 2:
                voices_with["one" if deviations else "none"] += 1
            else:
                voices_with["many"] += 1
                spreads.append(max(deviations) - min(deviations))

    spreads.sort()
    return {
        "voices": voices,
        "carriers": carriers,
        "fixed": fixed,
        "ratio": ratio,
        "with_fine": with_fine,
        "detuned": detuned,
        "histogram": {step: histogram.get(step, 0) for step in range(-7, 8)},
        "distance": distance,
        "voices_with": voices_with,
        "spreads": spreads,
    }


def _verdict(
    carriers: Iterable[Carrier],
    counted: list[Carrier],
    dispersion: Optional[float],
    tune_cents: float,
    off_cents: float,
) -> str:
    """The one line of `detune.md` §8, in the order of what it says.

    A carrier that does not follow the keyboard makes the question unanswerable
    before anything else is asked — *not on the keyboard* — and a voice with no
    carrier left to count is not a voice that is in tune: it is one the measure
    cannot speak about.
    """
    carriers = list(carriers)
    if any(carrier.fixed and carrier.sounds for carrier in carriers):
        return NOT_ON_THE_KEYBOARD
    if not counted:
        if any(carrier.sounds for carrier in carriers):
            return NOT_APPLICABLE          # only silent carriers: nothing to hear
        return NOT_APPLICABLE
    if any(
        carrier.deviation is not None and abs(carrier.deviation) > off_cents
        for carrier in counted
    ):
        return OFF_THE_GRID
    if dispersion is not None and dispersion > tune_cents:
        return CHORUSED
    return IN_TUNE


def _notes(supplement, carriers: list[Carrier]) -> list[tuple[str, str]]:
    """What the measure can see but cannot put in the number."""
    notes: list[tuple[str, str]] = []
    if supplement is not None:
        params = supplement.params
        for field, label in (
            ("aftertouch_pitch_bias", "after touch"),
            ("breath_pitch_bias", "breath controller"),
        ):
            value = params.get(field, PITCH_BIAS_CENTRE)
            if value != PITCH_BIAS_CENTRE:
                notes.append(
                    (
                        label,
                        f"pitch bias off its centre ({value} of 100): controller-driven "
                        "pitch change, not an established offset on an untouched note; "
                        "intermediate response is not measured "
                        "(docs/instrument/detune.md §10.3)",
                    )
                )
        depth = params.get("unison_detune_depth", 0)
        if depth:
            notes.append(
                (
                    "unison",
                    f"unison detune depth {depth}: the copies of a note are "
                    "detuned against each other, and what a step of it is worth "
                    "in cents is not measured (docs/instrument/detune.md §10.3)",
                )
            )
    if any(carrier.fixed and carrier.sounds for carrier in carriers):
        notes.append(
            (
                "fixed",
                "a carrier in fixed mode does not follow the keyboard: its "
                "frequency is not on any tempered grid, so it is counted in "
                "neither the spread nor the verdict's numbers",
            )
        )
    if any(not carrier.sounds for carrier in carriers):
        silent = " ".join(
            f"OP{carrier.operator}"
            for carrier in carriers
            if not carrier.sounds
        )
        notes.append(
            (
                "silent",
                f"{silent}: output level 0, so it makes no sound to measure",
            )
        )
    return notes


def summary(reading: Reading) -> str:
    """The verdict line: what the numbers say, and how many carriers said it."""
    counted = reading.counted
    parts = [reading.verdict, f"{len(counted)} carrier{'s' if len(counted) != 1 else ''} in ratio"]
    if reading.dispersion is not None:
        parts.append(f"spread {reading.dispersion:.1f} cents")
    off = reading.off_the_grid
    if off:
        parts.append(
            "off the grid: " + " ".join(f"OP{carrier.operator}" for carrier in off)
        )
    return " · ".join(parts)


def carrier_rows(reading: Reading) -> list[str]:
    """One row per carrier, for ``-q``: the numbers, without the verdict around them."""
    rows = []
    for carrier in reading.carriers:
        if carrier.fixed:
            where_it_sits = f"fixed {dx7.hz_label(carrier.hz or 0.0)}"
            distance = "—"
            verdict = NOT_ON_THE_KEYBOARD
        else:
            where_it_sits = f"ratio {(carrier.ratio or 0.0):.2f}"
            distance = f"{carrier.deviation:+.1f} cents"
            verdict = (
                OFF_THE_GRID
                if carrier.deviation is not None
                and abs(carrier.deviation) > reading.off_cents
                else "on the grid"
            )
        sound = "" if carrier.sounds else "  (silent)"
        rows.append(
            f"OP{carrier.operator}  carrier  {where_it_sits:<16}"
            f"detune {carrier.detune - 7:+d}   {distance:>10}   {verdict}{sound}"
        )
    return rows


def lines(reading: Reading, where: str = "") -> list[str]:
    """The sheet: the declared key and thresholds, the carriers, the verdict."""
    def cents(value: float) -> str:
        return f"{value:g} cent" if value == 1 else f"{value:g} cents"

    header = (
        f"key {reading.key_name} (MIDI {reading.key}) · thresholds: "
        f"{IN_TUNE} ≤ {cents(reading.tune_cents)} · {CHORUSED} ≤ "
        f"{cents(reading.off_cents)} · {OFF_THE_GRID} > {cents(reading.off_cents)}"
    )
    lines = [header, ""]
    if where:
        lines.append(where)
        lines.append("")
    lines.extend(carrier_rows(reading))
    lines.append("")
    lines.append(f"verdict  {summary(reading)}")
    for label, text in reading.notes:
        lines.append(f"note     {label}: {text}")
    return lines
