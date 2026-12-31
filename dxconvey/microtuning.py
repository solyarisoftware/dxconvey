"""The micro tuning reference: ``docs/instrument/microtuning.md``, generated.

The eleven presets a DX7II performance can select, and the cent values Yamaha
publishes for eight of them — see ``dx7.MICRO_TUNING_CENTS`` for where those
numbers come from and what is missing.  This module renders them: the document
is generated rather than written so that it cannot drift from the code, and a
test regenerates it and compares.
"""
from __future__ import annotations

import textwrap
from typing import Optional

from . import dx7

#: the presets Yamaha tabulates, in the order of the manual's own columns
PUBLISHED = (
    ("equal temperament", 0),
    ("pure (major)", 1),
    ("pure (minor)", 2),
    ("mean tone", 3),
    ("Pythagorean", 4),
    ("Werckmeister", 5),
    ("Kirnberger", 6),
    ("Vallotti & Young", 7),
)

#: the figures the document shows in full
EXAMPLES = (("Pythagorean", 4), ("Werckmeister", 5))


def _number(value: float) -> str:
    """A cent value as the manual prints it: no trailing zeros."""
    return f"{value:.4f}".rstrip("0").rstrip(".")


def cents_table() -> list[str]:
    """The published values, as a markdown table."""
    columns = [name for name, _ in PUBLISHED]
    lines = [
        "| note | " + " | ".join(columns) + " |",
        "| --- |" + " --- |" * len(columns),
    ]
    for index in range(12):
        note = dx7.note_name(60 + index).replace("4", "", 1)
        cells = []
        for column, _ in PUBLISHED:
            values = dx7.MICRO_TUNING_CENTS.get(column)
            cells.append("—" if values is None else _number(values[index]))
        lines.append(f"| {note} | " + " | ".join(cells) + " |")
    return lines


def deviation_table() -> list[str]:
    """What each preset is worth, in cents off equal temperament."""
    lines = [
        "| preset | key the table is printed for | range of the deviation |",
        "| --- | --- | --- |",
    ]
    for name, table in PUBLISHED:
        if name == "equal temperament":
            lines.append(f"| {name} | — | all zero |")
            continue
        tonic = dx7.MICRO_TUNING_TONIC.get(name)
        values = dx7.microtuning_deviation(table, tonic)
        where = "—" if tonic is None else dx7.note_name(60 + tonic).replace("4", "", 1)
        lines.append(f"| {name} | {where} | {min(values):+.3f} .. {max(values):+.3f} |")
    return lines


#: the markers around the corpus half of the document: everything between them is
#: about the patches of the dumps that were counted, and the public build strips
#: it (see `publication.py`).
PRIVATE_BEGIN = "<!-- private -->"
PRIVATE_END = "<!-- /private -->"


def usage_counts(bundles) -> Optional[list[tuple[str, int, int]]]:
    """Count stored selections and switches enabled for an applicable voice.

    A performance stores two things — the table, and a switch per voice — and the
    manual is explicit that with the switch off the instrument is at equal
    temperament (*"when Micro Tuning is not on, the DX automatically operates in
    Equal Temperament"*, DX7II FD/D Owner's Manual, p. 40).  So each row carries
    the stored count and the count that is switched on: the first is what is in
    the file, the second is not proof of an audible pitch change.
    """
    if not bundles:
        return None
    counted: dict[str, list[int]] = {}
    total = 0
    for bundle in bundles:
        for perf in bundle.performances:
            if perf.is_init:
                continue
            total += 1
            name = dx7.microtuning_name(
                perf.microtuning_table, in_file=bundle.has_micro_tuning(perf.microtuning_table)
            )
            row = counted.setdefault(name, [0, 0])
            row[0] += 1
            if perf.microtuning_active:
                row[1] += 1
    if not total:
        return None
    return sorted(
        ((name, stored, live) for name, (stored, live) in counted.items()),
        key=lambda item: (-item[1], -item[2]),
    )


def usage_table(counts) -> list[str]:
    """Stored selections and applicable alternate tuning switches."""
    lines = [
        "| intonation | performances | with Micro Tuning on |",
        "| --- | --- | --- |",
    ]
    for name, stored, live in counts:
        # equal temperament is not switched on: it is the default, and a zero
        # would read as a switch somebody forgot to turn
        heard = "—" if "equal temperament" in name else str(live)
        lines.append(f"| {name} | {stored} | {heard} |")
    return lines


class _Writer:
    """The document, one call at a time: prose is wrapped, the rest is literal."""

    def __init__(self, width: int = 80):
        self.width = width
        self.lines: list[str] = []

    def line(self, text: str = "") -> None:
        self.lines.append(text)

    def para(self, text: str) -> None:
        """A paragraph of prose: wrapped, and an empty line before it."""
        if self.lines and self.lines[-1] != "":
            self.lines.append("")
        self.lines.extend(textwrap.wrap(
            text, width=self.width, break_long_words=False, break_on_hyphens=False
        ))
        self.lines.append("")

    def block(self, lines) -> None:
        self.lines.extend(lines)
        self.lines.append("")

    def text(self) -> str:
        return "\n".join(self.lines).rstrip("\n") + "\n"


def markdown_document(bundles=None) -> str:
    """``docs/instrument/microtuning.md``, generated.

    ``bundles`` is a list of loaded dumps, used for the closing statistics; pass
    ``None`` (or an empty list) to say so instead of printing numbers.
    """
    from .documentation import generated_frontmatter

    out = _Writer()
    out.line(generated_frontmatter("tuning").rstrip())
    out.line("")
    counts = usage_counts(bundles)
    out.line("# Micro tuning: the eleven presets, and the cents Yamaha publishes")
    out.para(
        "**[DX7II only]** Selecting an intonation does not switch it on. Check "
        "the switches for voice A and voice B; in single mode only A applies. "
        "A performance stores the table selector, key and switches, not the "
        "pitches of a user memory. A DX7 voice cannot carry these settings."
    )
    out.para(
        '**[official]** The switch decides what is heard. *"In order to hear the '
        "sound of these presets, it is necessary to turn Micro Tuning on for Voice "
        'A, Voice B, or both ... When Micro Tuning is not on, the DX automatically '
        'operates in Equal Temperament"* (DX7II FD/D Owner\'s Manual, p. 40).  A '
        "performance can therefore name a table and still play in equal "
        "temperament, so a sheet has to be read with both halves of the record in "
        "view: the preset says which intonation was chosen, the switch says "
        "whether it applies to a voice."
    )
    out.para(
        "The [DX7II manual][dx7ii] (p. 40) names the presets "
        'and says *"The DX is equipped with eleven preset Micro Tunings as part '
        "of its permanent memory ... In presets 2 ~ 5, the tuning can be adjusted "
        'according to the key of the music being played"*. For presets 1–8 we use '
        "the [TX802 manual][tx802], "
        "printed p. 28 (PDF page 30). Its **Micro Tuning Data Table** says:"
    )
    out.line("> This table shows the theoretical values. Actual data in the TX802 is in")
    out.line("> steps of 1.1719 cents.")
    out.para(
        f"The model uses 1200 / 1024 = {dx7.MICRO_TUNING_QUANTUM} cents, consistent "
        "with that rounded TX802 step. This does not establish the DX7II storage "
        "unit. The table below gives theoretical cents **from C**, with two "
        "editorial corrections explained below."
    )
    out.block(cents_table())
    out.para(
        "For E, the printed values conflict with the adjacent intervals on the "
        "same page. Both neighbours give **386.314 cents** in each case:"
    )
    out.block([
        "| Column | Printed E | D# plus D#–E | F minus E–F |",
        "| --- | ---: | ---: | ---: |",
        "| Pure A minor | 384.314 | 315.641 + 70.673 | 498.045 − 111.731 |",
        "| Kirnberger | 286.314 | 294.135 + 92.179 | 498.045 − 111.731 |",
    ])
    out.para(
        "These corrections reconcile the table, not a hardware measurement. "
        "Pure minor is printed for A, but the values are measured from C."
    )
    out.line("## What each preset is worth, in cents off equal temperament")
    out.para(
        "`dx7.microtuning_deviation(table, key)` answers this for the twelve "
        "notes by subtracting 100 cents per semitone from the positions above. "
        "For presets 2–5 the model rotates these deviations to the selected key. "
        "The reference command `dxconvey instrument tuning` uses C, so its pure "
        "minor row is rotated relative to the printed A column."
    )
    out.block(deviation_table())
    out.line("## The figure")
    out.para(
        "The sheet draws this by itself, the way it draws a pan envelope that moves: "
        "an enabled preset with known deviations is followed by a **strip**, "
        "one column per note of the octave, with a bar standing above a zero line "
        "for a note that is sharp and hanging below it for a note that is flat — the "
        "sign is where the bar is, not a glyph to interpret — and the cents of every "
        "note written as integers under the names. The vertical axis is adaptive: it "
        "snaps to the next ten cents and is capped at ±50 (a quarter tone). "
        "The limit is written on the axis, so two figures with "
        "different limits cannot be confused. Equal temperament draws nothing (the "
        "line says it is the default), and a preset without published values is "
        "named and marked `· not published`."
    )
    for name, table in EXAMPLES:
        out.line(f"### {name}")
        out.line()
        out.line("```text")
        out.lines.extend(_documented_figure(table, applied=False))
        out.line("```")
        out.line()
    out.line("## Presets without published values")
    out.para(
        "Three of the eleven presets — 9 **1/4 shifted equal**, 10 **1/4 tone**, "
        "11 **1/8 tone** — are absent from the TX802 table on p. 28. The "
        "two user memories (what a performance selects as *user 1* / *user 2*) are "
        "not held in a performance record. Separate user-memory messages can be "
        "included in an assembled dump; `dxconvey show micro-tuning FILE.syx` "
        "decodes them. A scale name alone does not establish the keyboard mapping "
        "or reference pitch. The sheet does not infer a curve from the name."
    )
    out.para("**[open]** candidates, in order of value:")
    out.line(
        "1. Confirm with a dump written by a real instrument **what a position of a"
    )
    out.line(
        "   stored table is worth**. The layout is Yamaha's and it is decoded — 128"
    )
    out.line(
        "   keys, two bytes each (`LM  MCRYM0` / `LM  MCRYM1`, `sysex-files.md` §2)"
    )
    out.line(
        "   — but the TX802 step is a **model** for DX7II user data. Compare a"
    )
    out.line("   known tuning with its dump and measured pitches. That would not by")
    out.line("   itself establish the mapping of presets 9–11.")
    out.line(
        "2. Verify on hardware that the *key* field rotates the pattern as this "
        "document"
    )
    out.line("   assumes, and that a preset's tonic is the pitch the table anchors.")
    out.line(
        "3. Decide whether to show a declared, arithmetic model for 1/4 and 1/8 "
        "tone,"
    )
    out.line(
        "   marked as a model and not as Yamaha data."
    )
    out.line()
    # the counted half of this document: what a set of dumps selects.  It is
    # marked, so the document can be published without it (see `publication.py`).
    out.line(f"{PRIVATE_BEGIN}")
    out.line("## What this collection does")
    out.para(
        "What the performances of a dump select, counted from the files "
        "(`--in DIR`)."
    )
    if counts is None:
        out.para(
            "The dumps were not found when this document was generated, so the "
            "counts are missing: run the generator with `--in DIR`."
        )
    else:
        out.block(usage_table(counts))
        total = sum(stored for _, stored, _ in counts)
        equal = next((stored for name, stored, _ in counts if "equal temperament" in name), 0)
        published = sum(
            stored
            for name, stored, _ in counts
            if any(preset in name for preset, _ in PUBLISHED if "equal" not in preset)
        )
        live = sum(live for _, _, live in counts)
        stored_tuned = total - equal
        out.para(
            f"{total} performances. **{published}** of them name a preset with "
            f"published values, {equal} are at equal temperament, and "
            f"{stored_tuned - published} select a table outside the preset reference."
        )
        out.para(
            f"Of the {stored_tuned} that store an intonation other than equal "
            f"temperament, **{live} have Micro Tuning on** and {stored_tuned - live} "
            "have it off — and with the switch off the instrument is at equal "
            "temperament, whatever the table says (**[official]** DX7II FD/D "
            'Owner\'s Manual, p. 40: *"when Micro Tuning is not on, the DX '
            'automatically operates in Equal Temperament"*).  The last column of '
            "the table counts enabled selections, not measured pitch differences."
        )
    out.line(PRIVATE_END)
    out.line()
    out.line("[dx7ii]: https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=46")
    out.line("[tx802]: https://assets.ctfassets.net/xuyhid33lzft/6J7zGNlMkgwEG2eeWqAy8K/6870fa491c99534087d1a8076e367f32/yamaha-tx802-manual.pdf")
    out.para("Regenerate with `python3 -m dxconvey docs tuning`.")
    return out.text()


class _Preset:
    """Just enough of a performance for the two helpers in ``report``."""

    def __init__(self, table: int, key: int = 0):
        self.microtuning_table = table
        self.microtuning_key = key
        self.microtuning_switch = 3

    @property
    def microtuning_voices(self) -> tuple[str, ...]:
        """Reference routing, never evidence about the voices of a source file."""
        return ("A", "B")

    @property
    def microtuning_active(self) -> bool:
        """A reference sheet is the preset as it sounds: switched on."""
        return bool(self.microtuning_table and self.microtuning_switch)


def _documented_figure(table: int, applied: bool = True, legend: bool = True) -> list[str]:
    """The figure of one preset exactly as a performance sheet prints it.

    ``applied`` says whether a performance of the dump in hand wrote a root and a
    set of voices for it: when none did, the row stops at the name, because a root
    of C and "voice A + voice B" would be this reference's defaults dressed as
    facts about the file.
    """
    from .report import _note, tuning_figure, tuning_lines

    preset = _Preset(table)
    figure = tuning_figure(preset, legend=legend)
    if figure:
        return tuning_lines(preset, in_a_dump=False, applied=applied) + figure
    # a scale with no figure says why, in one line: the four presets without numbers
    # printed a header and stopped, and the answer to "how far is each note" was a
    # hole — in the run of thirteen, a header followed by nothing at all
    name = dx7.MICRO_TUNINGS[table]
    if name == "equal temperament":
        why = (
            "every note is at 0 cents: this is the scale the others are measured "
            "from"
        )
    elif name.startswith("user"):
        # the header already says where the scale lives: this says what the file
        # does carry, which is the other half of the answer
        why = "no figure: the file says which scale is selected, not the cents"
    else:
        why = "no figure: the manual gives the name of this scale, not its numbers"
    return tuning_lines(preset, in_a_dump=False, applied=applied) + _note("", why)


def reference_lines(number: int, legend: bool = True) -> list[str]:
    """One preset in the terminal: the sheet's own tuning line and figure.

    No dump is in front of this one, so the two user memories are named for what
    they are — a scale that lives in the instrument — and not as data missing
    from a file (`docs/tool/cli.md`, the rule of the two questions).
    """
    return _documented_figure(number, applied=False, legend=legend)


def summary(number: int, applied: bool = False) -> str:
    """One intonation on one line, for ``-q``: the sheet's own sentence.

    Without the label column and without the wrap — this is a list, not a page —
    and read as the *reference* (`in_a_dump=False`): a one-line listing has no
    dump in front of it, and `--in` does not change the name, only what follows.
    """
    from .report import tuning_summary

    return tuning_summary(_Preset(number), in_a_dump=False, applied=applied)


def preset_dict(index: int) -> dict:
    """One preset as data: its name and the cents Yamaha publishes for it.

    ``cents`` is the twelve notes of the octave measured from C, the same numbers
    the figure draws; it is ``None`` for the presets the manual never tabulated,
    which is what the sheet says in words.
    """
    name = dx7.MICRO_TUNINGS[index]
    cents = dx7.MICRO_TUNING_CENTS.get(name)
    return {
        "preset": index + 1,
        "name": name,
        "cents": list(cents) if cents else None,
    }


def cents_label(value: float) -> str:
    """A deviation in cents with its sign — and **no sign on zero**: `+0` is not a
    number anybody writes, and the table had seven of them."""
    rounded = round(value)
    return f"{rounded:+d}" if rounded else "0"


def presets_table(legend: bool = True) -> list[str]:
    """The thirteen intonations as one table: cents off equal, twelve columns.

    The question "all of them at once" is a comparison, and thirteen figures answer
    it by making the reader hold one in mind while looking at the next.  A table
    puts the same numbers side by side: the presets Yamaha tabulates as rows of
    cents, and the ones it does not as rows that say why — a scale it names without
    a table, or a memory whose scale lives in the instrument.  Every figure of a
    single preset draws one row of this table.
    """
    names = [dx7.MICRO_TUNINGS[index] for index in range(len(dx7.MICRO_TUNINGS))]
    width = max(len(f"{index + 1:>3} {name}") for index, name in enumerate(names)) + 2
    rows = []
    if legend:
        # the legend keeps the measure of the table it introduces
        for sentence in (
            "the thirteen intonations · cents off equal temperament, per note",
            "+ sharper · − flatter · TX802 theoretical table with corrections; "
            "presets 2–5 shown in C",
            "TX802 step: 1.1719 cents; DX7II storage resolution unverified",
            "a row without numbers is a preset no table lists, or a user memory, "
            "whose scale is a block of its own",
        ):
            rows.extend(textwrap.wrap(sentence, 80))
        rows.append("")
    rows.append(" " * width + "".join(
        f"{dx7.note_name(60 + i).replace('4', ''):>4}" for i in range(12)).rstrip())
    for index, name in enumerate(names):
        label = f"{index + 1:>3} {name}"
        if name == "equal temperament":
            rows.append(f"{label:<{width}}" + "   0" * 12)
            continue
        deviant = dx7.microtuning_deviation(index, 0)
        if deviant is None:
            why = ("user-defined; no values supplied" if name.startswith("user")
                   else "not published")
            rows.append(f"{label:<{width}} · {why}")
            continue
        rows.append(f"{label:<{width}}"
                    + "".join(f"{cents_label(value):>4}" for value in deviant).rstrip())
    return rows
