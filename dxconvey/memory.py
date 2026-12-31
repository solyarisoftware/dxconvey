"""The memory of the instrument: the blocks, their names, their bytes and their links.

The figures of `dxconvey memory` answer a question no dump can change: the structure of
the instrument.  A dump says *which* voice, *which* performance, and how many bytes each
occupies; the memory says what those bytes contain, and it is the same answer for every
file — which is why the command takes none.

**The words are Yamaha's, twice over.**  The *conceptual* names come from the DX7II FD/D
Owner's Manual: the DX7 «separated its operational parameters into two groups: **Voice
data** and **Function data** … on the DX7II «Function data has been replaced by **Voice
Effect data** … This Voice Effect data can be adjusted as part of each Voice Memory» — p.
53, quoted in `docs/instrument/controllers.md`.  The *block* names come from the MIDI
appendix, *"4 format numbers"* and *"8 types of format"*, with their abbreviations:
`VCED`, `ACED`, `VMEM`, `AMEM`, `PCED`, `PMEM`, `SYS`, `MTE`, `MTMEM`, `MTC`, `FKSE`,
`FKSC` (`docs/instrument/sysex-files.md` §2, from the DX7s Owner's Manual's *MIDI Data
Formats*).  Both vocabularies are printed, because a reader meets both: the manual calls
Voice Effect data: 49 expanded ACED bytes, or 35 packed AMEM bytes per bank record.

**Every number is the code's.**  The right half of a voice is generated from
`dx7.AMEM_FIELDS` — the table `convert` reads to decide what a DX7 keeps — and the
performance rows are the offsets `dx7.decode_performance` reads.  One table, two figures,
and they cannot diverge.  The `VCED` rows are the layout of
`dx7.unpack_vced`, which is the packing of the manual's parameter chart.

Every line is at most 76 columns, the measure of a drawing.
"""

from __future__ import annotations

import textwrap

from . import dx7
from .figures import boxes

#: the width a line of the memory keeps: the measure of a drawing (the report is 100)
WIDTH = 76


def _prose(text: str) -> list[str]:
    """A sentence under a figure, wrapped to the measure of the figure."""
    return textwrap.wrap(text, width=WIDTH, initial_indent="  ", subsequent_indent="  ")


def _box(lines, head: str = "") -> list[str]:
    """One box of the memory: an optional head line, then the lines of its content."""
    return ([head, ""] if head else []) + list(lines)


def _range(field: dx7.AmemField) -> str:
    """What a field is worth: its own words, the documented range, or its bits.

    The manual's range wins over the byte's, because the byte is wider than the
    parameter: a controller range is seven bits on the wire and 0-99 in the instrument.
    """
    if field.values:
        return "/".join(field.values)
    documented = dx7.RANGES.get("supplement", {}).get(field.name)
    if documented:
        return f"{documented[0]}-{documented[1]}"
    top = field.mask >> field.shift
    return f"0-{top}" if top > 1 else "off/on"


#: the order a controller's ranges are read in: the manual's, not the alphabet's
DESTINATIONS = ("pitch_mod", "ampl_mod", "eg_bias", "volume", "pitch_bias")

#: the label column of the byte rows: `bytes 12-15 ` is the longest
BYTE_LABEL = 12


def _field_order(field: dx7.AmemField) -> tuple:
    for index, destination in enumerate(DESTINATIONS):
        if field.name.endswith(destination):
            return (index, field.name)
    return (len(DESTINATIONS), field.name)


def _columns_box(
    title: str, rows: list[tuple[str, str, str]], head: str = "byte",
    middle: str = "range",
) -> list[str]:
    """A box of three columns: what a parameter is, its range, the bytes it lives in.

    The head row names the block and its size; every row answers the three questions of a
    parameter, so a block is read in vertical order and no row has to be composed into a
    sentence.  A row that continues the one above leaves the last two columns empty.
    """
    w1 = max([len(name) for name, _, _ in rows] + [len(title)])
    w2 = max([len(rng) for _, rng, _ in rows] + [len(middle)])
    w3 = max([len(byte) for _, _, byte in rows] + [len(head)])
    rule = "─" * (w1 + 2), "─" * (w2 + 2), "─" * (w3 + 2)
    lines = [
        "┌" + rule[0] + "┬" + rule[1] + "┬" + rule[2] + "┐",
        f"│ {title.ljust(w1)} │ {middle.ljust(w2)} │ {head:>{w3}} │",
        "├" + rule[0] + "┼" + rule[1] + "┼" + rule[2] + "┤",
    ]
    for name, rng, byte in rows:
        lines.append(f"│ {name.ljust(w1)} │ {rng.ljust(w2)} │ {byte:>{w3}} │")
    lines.append("└" + rule[0] + "┴" + rule[1] + "┴" + rule[2] + "┘")
    return lines


#: the rows of a layout whose bytes are a name and not a number
NAME_ROWS = ("the name",)


def _offsets(place: str) -> range:
    """``"0-3"`` → 0,1,2,3 · ``"8"`` → 8 · ``"145-154"`` → 145…154."""
    low, _, high = place.partition("-")
    return range(int(low), int(high or low) + 1)


def _valued_box(
    title: str,
    rows: list[tuple[str, str, str, str]],
    head: str,
    middle: str = "range",
) -> list[str]:
    """A box of four columns: the parameter, its range, its bytes, the values of a record.

    The three-column box is the *law* — what any voice or performance holds — and this is
    the same table with one record beside it: the byte order the manual prints, and the
    number this file has in it, so a reader can check a dump against the chart line by
    line without converting anything in their head.
    """
    w1 = max([len(name) for name, _, _, _ in rows] + [len(title)])
    w2 = max(len(rng) for _, rng, _, _ in rows)
    w3 = max(max(len(byte) for _, _, byte, _ in rows), 4)
    w4 = max([len(value) for _, _, _, value in rows] + [len(head)])
    w2 = max(w2, len(middle))
    rule = ("─" * (w1 + 2), "─" * (w2 + 2), "─" * (w3 + 2), "─" * (w4 + 2))
    lines = [
        "┌" + "┬".join(rule) + "┐",
        f"│ {title.ljust(w1)} │ {middle.ljust(w2)} │ {'byte'.rjust(w3)} │ "
        f"{head.ljust(w4)} │",
        "├" + "┼".join(rule) + "┤",
    ]
    for name, rng, byte, value in rows:
        lines.append(
            f"│ {name.ljust(w1)} │ {rng.ljust(w2)} │ {byte:>{w3}} │ {value.ljust(w4)} │"
        )
    lines.append("└" + "┴".join(rule) + "┘")
    return lines


def _word(rng: str, value: int) -> str | None:
    """The word a range of names gives a number: ``single/dual/split`` and 1 → ``dual``.

    A byte chart prints the byte, and a reader who has the manual open does not need the
    word; a reader who has the *instrument* in front of them does.  So a range that is a
    list of names and nothing else — no number, no ellipsis — is decoded, and the cell
    reads `1 (dual)`; a range like `0-99` or `MIX…OFF-ON` stays as it is.
    """
    if any(character.isdigit() for character in rng) or "…" in rng:
        return None
    words = rng.split("/")
    return words[value] if len(words) > 1 and 0 <= value < len(words) else None


def _values(raw: bytes, place: str, *, base: int = 0, rng: str = "") -> str:
    """The bytes of ``raw`` a row names, in decimal — or the text, for a name."""
    cells = [raw[base + offset] for offset in _offsets(place)]
    if len(cells) == 1:
        word = _word(rng, cells[0])
        if word is not None:
            return f"{cells[0]} ({word})"
    return " ".join(str(cell) for cell in cells)


def _text(raw: bytes, place: str, *, base: int = 0) -> str:
    return "".join(chr(raw[base + offset]) for offset in _offsets(place)).rstrip()


def _valued_rows(rows, raw: bytes, *, base: int = 0) -> list[tuple[str, str, str, str]]:
    return [
        (
            label,
            rng,
            place,
            _text(raw, place, base=base)
            if label in NAME_ROWS
            else _values(raw, place, base=base, rng=rng),
        )
        for label, rng, place in rows
    ]


def voice_values(voice, *, op: int = 1, supplement=None) -> str:
    """The layout of a voice with the bytes of **this** voice beside each row.

    The VCED gives every parameter a byte of its own, so the byte *is* the value: the
    table reads `R1-R4 · 0-99 · 0-3 · 75 55 50 34`, in the order of the charts.  A voice of
    a bank holds the 128 packed bytes, and `dx7.unpack_vced` is what puts them back in the
    edit buffer's order — the same function `convert` uses, so the table and the tool
    cannot disagree.

    Packed ``AMEM`` needs masks; expanded ``ACED`` has separate values (except PMOD). A field is
    ``(byte & mask) >> shift`` — printed in the fourth column, because the third can only
    say where the field lives.
    """
    vced = dx7.unpack_vced(voice.raw)
    # the VCED stores the six operators **6 → 1**: bytes 0-20 are OP6 and 105-125 are
    # OP1, which is the order the manual's chart prints, so the number a reader has in
    # mind is not the one the offset gives
    base = 21 * (6 - op)
    tables = [
        _valued_box(
            f"VCED · one operator · 21 B · OP{op}",
            _valued_rows(OPERATOR_FIELDS, vced, base=base),
            f"OP{op}",
        ),
        [],
        _valued_box(
            "VCED · the voice around them · 29 B",
            _valued_rows(VCED_TAIL, vced),
            "this voice",
        ),
    ]
    if supplement is not None:
        rows = [
            (
                field.label,
                (f"0x{field.mask:02X} / {field.shift}" if len(supplement.raw) == dx7.SUPPLEMENT_SIZE
                 else "0x01 / 0" if field.name == "poly_mode"
                 else "0x02 / 1" if field.name == "unison" else "expanded"),
                str(field.offset if len(supplement.raw) == dx7.SUPPLEMENT_SIZE
                    else dx7.ACED_OFFSETS[field.name]),
                str(field.get(supplement.raw)),
            )
            for field in dx7.AMEM_FIELDS
        ]
        tables += [
            [],
            _valued_box(
                ("AMEM · packed record · the values of this voice"
                 if len(supplement.raw) == dx7.SUPPLEMENT_SIZE
                 else "ACED · expanded · the values of this voice"),
                rows,
                "value",
                middle="mask",
            ),
        ]
    return "\n".join(line.rstrip() for table in tables for line in table)


def performance_values(perf) -> str:
    """The `PCED` layout with the bytes of **this** performance beside each row."""
    return "\n".join(
        line.rstrip()
        for line in _valued_box(
            "PCED · Performance Parameters · 51 B",
            _valued_rows(PERFORMANCE_LAYOUT, perf.raw),
            "this record",
        )
    )


def _rows_box(rows: list[tuple[str, str, str]], head: str, width: int = WIDTH) -> list[str]:
    """A box whose rows wrap: the label, then what the bytes hold, under it."""
    body: list[str] = []
    for byte, label, detail in rows:
        text = f"{label} · {detail}"
        wrapped = textwrap.wrap(
            text,
            width - 6,
            initial_indent=f"{byte:<{BYTE_LABEL}}",
            subsequent_indent=" " * BYTE_LABEL,
        ) or [byte]
        body.extend(wrapped)
    width_of_box = max(len(line) for line in body) + 2
    lines = ["┌" + "─" * width_of_box + "┐", "│ " + head.ljust(width_of_box - 1) + "│"]
    for line in body:
        lines.append("│ " + line.ljust(width_of_box - 1) + "│")
    lines.append("└" + "─" * width_of_box + "┘")
    return lines


def _collapsed(fields: list[dx7.AmemField]) -> str:
    """One field's worth of words, with the six operators written once.

    A group of six fields that differ only in their operator is one parameter per
    operator — `fractional key scaling, 1 bit each` — and printing it six times would
    fill the row with the same sentence.
    """
    operators = {field.name.rsplit("_op", 1)[-1] for field in fields if "_op" in field.name}
    if len(fields) == 6 and operators == {"1", "2", "3", "4", "5", "6"}:
        label = fields[0].label.rsplit(" OP", 1)[0]
        return f"{label.lower()} {_range(fields[0])}, one per operator"
    groups = {field.group for field in fields}
    words = []
    for field in sorted(fields, key=_field_order):
        label = field.label
        # the row already names the group: `pitch bend range` is `range` inside it
        if len(groups) == 1 and label.lower().startswith(field.group.lower()):
            label = label[len(field.group) :].strip() or label
        value = _range(field)
        # `poly/mono mode poly/mono` is the same words twice
        words.append(label if value.lower() in label else f"{label} {value}")
    return " · ".join(dict.fromkeys(words))


#: one operator, byte by byte, as `dx7.unpack_vced` lays it out: the VCED gives
#: each parameter a byte of its own, where the packed record bit packs them.
#: *(what it is worth, the bytes of one operator)* — the six run at 0, 21, 42, …
OPERATOR_FIELDS = (
    ("R1-R4 · the four rates", "0-99", "0-3"),
    ("L1-L4 · the four levels", "0-99", "4-7"),
    ("break point", "0-99, C3 = 39", "8"),
    ("left and right depth", "0-99", "9-10"),
    ("left and right curve", "0-3 each", "11-12"),
    ("rate scaling", "0-7", "13"),
    ("AM sensitivity", "0-3", "14"),
    ("key velocity sensitivity", "0-7", "15"),
    ("output level", "0-99", "16"),
    ("oscillator mode", "ratio/fixed", "17"),
    ("coarse", "0-31", "18"),
    ("fine", "0-99", "19"),
    ("detune", "0-14", "20"),
)

#: the VCED around the six operators: *(what it is worth, the bytes)* — absolute
VCED_TAIL = (
    ("pitch EG · the four rates", "0-99", "126-129"),
    ("pitch EG · the four levels", "0-99", "130-133"),
    ("algorithm", "0-31, shown 1-32", "134"),
    ("feedback", "0-7", "135"),
    ("oscillator key sync", "off/on", "136"),
    ("LFO speed", "0-99", "137"),
    ("LFO delay", "0-99", "138"),
    ("LFO pitch mod depth", "0-99", "139"),
    ("LFO amplitude mod depth", "0-99", "140"),
    ("LFO key sync", "off/on", "141"),
    ("LFO wave · tri, saw ×2, square, sine, S&H", "0-5", "142"),
    ("pitch mod sensitivity", "0-7", "143"),
    ("transpose · 24 is the key played", "0-48", "144"),
    ("the name", "10 chars", "145-154"),
)


#: the PCED, field by field: *(what it is worth, its range, the bytes)* — the offsets of
#: `dx7.decode_performance`, which are the packed 51-byte record's
PERFORMANCE_LAYOUT = (
    ("the key mode", "single/dual/split", "0"),
    ("Voice A · the slot, +1 in the sheet", "0-127", "1"),
    ("Voice B · the slot, +1 in the sheet", "0-127", "2"),
    ("the micro tuning · table", "0-74", "3"),
    ("the micro tuning · key", "0-11", "4"),
    ("the micro tuning · switch", "0-3, per voice", "5"),
    ("the detune · A against B", "0-7", "6"),
    ("the split point · a MIDI note", "0-127", "7"),
    ("EG forced damping", "off/on", "8"),
    ("the sustain and foot switch", "0-3, per voice", "9"),
    ("the foot switch assign · SUS…SFT", "0-3", "10"),
    ("the foot switch", "0-3, per voice", "11"),
    ("the soft pedal range", "0-7", "12"),
    ("the note shift of A · 24 is none", "0-48", "13"),
    ("the note shift of B · 24 is none", "0-48", "14"),
    ("the volume balance · 50 is even", "0-100", "15"),
    ("the total volume", "0-99", "16"),
    ("the slider CS1 · 0 = no effect", "0-105", "17"),
    ("the slider CS2 · 0 = no effect", "0-105", "18"),
    ("the slider assign · four bits", "0-15", "19"),
    ("the pan mode · MIX…OFF-ON", "0-3", "20"),
    ("the pan control range", "0-99", "21"),
    ("the pan control assign · LFO/vel/key", "0-2", "22"),
    ("the pan EG · R1-R4", "0-99", "23-26"),
    ("the pan EG · L1-L4", "0-99", "27-30"),
    ("the name", "20 characters", "31-50"),
)

#: the twelve blocks of the family: *(abbr, Yamaha's name, size, what the tool does)*
BLOCKS = (
    ("VCED", "Voice Parameters, the edit buffer", "155 B", "reads · writes"),
    ("ACED", "Additional Parameters, the edit buffer", "49 B", "reads · writes"),
    ("VMEM", "Voice Data, a bank of 32 voices", "4,096 B", "reads · writes"),
    ("AMEM", "Additional Data, 32 voice effects", "1,120 B", "reads"),
    ("PCED", "Performance Parameters, the edit buffer", "61 B", "reads"),
    ("PMEM", "Packed 32 Performance, a bank", "1,642 B", "reads"),
    ("SYS", "System set-up", "112 B", "reads"),
    ("MTE", "Micro tuning edit buffer", "266 B", "reads"),
    ("MTMEM", "Micro tuning memory 0 and 1", "266 B each", "reads"),
    ("MTC", "Micro tuning in cartridge", "266 B × 64", "reads"),
    ("FKSE", "Fractional scaling edit buffer", "502 B", "reads"),
    ("FKSC", "Fractional scaling in cartridge", "502 B × 32", "reads"),
)


def effect_groups() -> list[tuple[str, int, str]]:
    """The Voice Effect data grouped as the table groups it: name, fields, verdict.

    The verdict is the `dx7=` string of the group's first field — the table writes one
    per field, and a group whose fields disagree says so.
    """
    groups: list[tuple[str, int, str]] = []
    for field in dx7.AMEM_FIELDS:
        for index, (name, count, verdict) in enumerate(groups):
            if name == field.group:
                groups[index] = (
                    name, count + 1,
                    verdict if verdict == field.dx7 else "each field has its own",
                )
                break
        else:
            groups.append((field.group, 1, field.dx7))
    return groups


#: the settings that are words rather than a number: the range column says the choices
#: where they are two or three, and the number of them where they are more
_ACED_WORDS = {
    "fractional key scaling": "normal/fractional",
    "pitch EG range": "0-3",
    "LFO trigger": "single/multi",
    "pitch EG by velocity": "off/on",
    "poly/mono mode": "poly/mono",
    "unison": "off/on",
    "pitch bend mode": "0-3",
    "portamento mode": "retain/follow",
    "foot controller 1 used as CS1": "off/on",
}


#: how many bits of a byte a parameter the six operators share is given
_BITS = {1: "one bit", 2: "two bits", 3: "three bits", 4: "four bits", 7: "seven bits"}

#: an enumeration whose choices are four or more: the range is a number, so the choices
#: have to be named in the name column, where they fit when they are abbreviated
_ACED_NAMES = {
    "pitch EG range": "pitch EG range · 8va to 1/2va",
    "pitch bend mode": "pitch bend mode · normal…key on",
}


def _range_of(field: dx7.AmemField) -> str:
    """The setting range of a field, in the words the format table gives it.

    A mask reaches as far as its bits do, and the manual stops earlier: the mask of a
    controller range covers 0-127 where the instrument stops at 99.  That is why the
    table carries `hi` (`dx7.AMEM_FIELDS`) and this function reads it instead of
    computing the ceiling from the mask.
    """
    label = field.label.rsplit(" OP", 1)[0]
    if label in _ACED_WORDS:
        return _ACED_WORDS[label]
    top = field.hi if field.hi is not None else field.mask >> field.shift
    return f"0-{top}"


def effect_rows() -> list[tuple[str, str, str]]:
    """The ACED one parameter at a time: *(what it is worth, its range, its bytes)*.

    Generated from `dx7.AMEM_FIELDS`, so a field added to the table appears here with no
    line of code.  A parameter the six operators share — one bit each for the fractional
    key scaling, three bits each for the AM sensitivity — is one row with the bytes it
    spans, because writing the same sentence six times is not more precise.  A field that
    shares its byte with another keeps its own row: byte 4 appears four times, and that is
    the truth about the block.  A byte no field lives in is said, not left out.
    """
    operators = {"1", "2", "3", "4", "5", "6"}
    rows: list[tuple[str, str, list[int]]] = []
    index: dict[str, int] = {}
    for field in dx7.AMEM_FIELDS:
        per_operator = (
            "_op" in field.name and field.name.rsplit("_op", 1)[-1] in operators
        )
        label = field.label.rsplit(" OP", 1)[0] if per_operator else field.label
        label = _ACED_NAMES.get(label, label)
        if per_operator:
            # the manual's own abbreviation, and the six collapsed onto one row: how
            # many bits each of them gets is what the mask of the field says
            label = label.replace("amplitude modulation sensitivity", "AM sensitivity")
            label += ", " + _BITS[bin(field.mask).count("1")] + " each"
        if label in index:
            rows[index[label]][2].append(field.offset)
            continue
        index[label] = len(rows)
        rows.append((label, _range_of(field), [field.offset]))

    def where(offsets: list[int]) -> str:
        low, high = min(offsets), max(offsets)
        return str(low) if low == high else f"{low}-{high}"

    answer = [(label, rng, where(offsets), min(offsets)) for label, rng, offsets in rows]
    used = {field.offset for field in dx7.AMEM_FIELDS}
    missing = [offset for offset in range(max(used) + 1) if offset not in used]
    if missing:
        # the manual's own word for a byte no parameter lives in
        answer.append(("reserved", "—", where(missing), min(missing)))
    # the rows keep the byte order, so a byte nothing lives in sits where it belongs
    answer.sort(key=lambda row: row[3])
    return [(label, rng, place) for label, rng, place, _ in answer]


def packed_bytes() -> dict[int, int]:
    """Packed AMEM bytes containing multiple independently stored fields.

    Per-operator flags and sensitivities are independent fields even when their
    labels share a parameter family. Include them in the byte-level count.
    """
    counts: dict[int, int] = {}
    for field in dx7.AMEM_FIELDS:
        counts[field.offset] = counts.get(field.offset, 0) + 1
    return {offset: count for offset, count in counts.items() if count > 1}


def field_rows() -> list[tuple[str, str, str, str]]:
    """The ACED one field at a time: *(byte, mask/shift, the label, what it is worth)*.

    The `--details` form of the figure: the table declares a mask and a shift for every
    field, because several of them share a byte, and this is the only place they are
    printed — `byte 4 · 0x03 / 0 · pitch EG range · 8 octaves/4 octaves/…`.
    """
    return [
        (
            str(field.offset),
            f"0x{field.mask:02X} / {field.shift}",
            field.label,
            _range(field),
        )
        for field in dx7.AMEM_FIELDS
    ]


def voice(details: bool = False) -> str:
    """A DX7 voice and a DX7II voice: VCED, and the ACED that a DX7 has no place for.

    The VCED is printed **once**: a DX7II voice is the same 155 bytes with the second
    block beside it, and drawing them twice would say that the voice data changes
    between the two machines, which is the one thing it does not do.  And it is printed
    in two boxes — one operator, then the bytes around the six of them — so that every
    number of the byte column is an absolute byte of the block: an offset inside an
    operator would ask the reader to do the arithmetic.
    """
    packed = packed_bytes()
    busiest = max(packed, key=lambda offset: packed[offset])
    fields = sorted(
        (field for field in dx7.AMEM_FIELDS if field.offset == busiest),
        key=lambda field: field.shift,
    )
    names = [field.label for field in fields]
    shared = ", ".join(names[:-1]) + " and " + names[-1]
    operator = _columns_box("VCED · one operator · 21 B", list(OPERATOR_FIELDS))
    tail = _columns_box("VCED · the voice around them · 29 B", list(VCED_TAIL))
    effect = _columns_box(
        "AMEM · packed supplement record · 35 B", effect_rows()
    )
    lines = [
        *_prose(
            "a DX7 voice · Voice data only: 155 B in the edit buffer, 128 packed in a "
            "bank — six operators of 21 B, then the bytes that belong to the voice"
        ),
        "",
        *("  " + line for line in operator),
        "",
        *_prose(
            "the six operators run at 0, 21, 42, 63, 84 and 105, 126 B in all; the "
            "other 29 belong to the voice:"
        ),
        "",
        *("  " + line for line in tail),
        "",
        *_prose(
            "a DX7II voice · 49 expanded ACED bytes of Voice Effect data beside the Voice data; "
            "the same defined parameters occupy 35 packed bytes per AMEM bank record"
        ),
        "",
        *("  " + line for line in effect),
        "",
        *_prose(
            "What a DX7 kept once for the whole instrument, a DX7II keeps in each voice: "
            "that is the whole difference, so the same voice reaches a DX7 by dropping the "
            "second block, and the register of `convert` says what that costs "
            "(docs/tool/convert-requirements.md)."
        ),
        "",
        *_prose(
            f"The AMEM record uses bit fields: {len(packed)} of its 35 "
            f"bytes carry more than one parameter, and byte {busiest} carries "
            f"{packed[busiest]} of them — {shared} "
            "(docs/instrument/dx7ii-sysex-format.md §6)."
        ),
    ]
    if details:
        lines.extend([
            "",
            *_prose("the same block, one field at a time, with the mask that finds it:"),
            "",
            *(
                "  " + line
                for line in _columns_box(
                    "AMEM · one field at a time · 50 fields",
                    [
                        (field.label, f"0x{field.mask:02X}/{field.shift}", str(field.offset))
                        for field in dx7.AMEM_FIELDS
                    ],
                    head="byte",
                    middle="mask",
                )
            ),
        ])
    return "\n".join(line.rstrip() for line in lines)


def performance(details: bool = False) -> str:
    """The performance record, field by field, and what it points at.

    ``details`` changes nothing here and the command refuses it: the performance rows are
    already one range of bytes per group, and the record's fields do not share bytes.
    """
    layout = _columns_box(
        "PCED · Performance Parameters · 61 B", PERFORMANCE_LAYOUT
    )
    lines = [
        *_prose(
            "a DX7II performance · 51 B packed in a bank (PMEM), 61 in the edit buffer"
        ),
        "",
        *("  " + line for line in layout),
        "",
        *_prose(
            "A performance carries no voice: it names two slots of voice memory — bytes 1 "
            "and 2 — so the same voice can be played by many performances and editing it "
            "changes all of them.  The slot is stored from 0 and the sheet prints it one "
            "higher, so a byte of 30 is slot 31.  Yamaha gives 0-127; internal voice "
            "memory holds 0-63.  In single mode "
            "Voice B is silent: the record still holds its slot, and the sheet says `not "
            "used`.  Three switches are one bit per voice, because each layer has its own; "
            "the slider assign is four bits — a slider and a voice, the two of them in both "
            "layers."
        ),
    ]
    return "\n".join(lines)


def data() -> str:
    """The twelve blocks of the family, and what the tool does with each.

    The kind is called `data` because that is Yamaha's own phrase for it: the manual's
    MIDI appendix «is organised by **data type**, and each data type has a name and an
    abbreviation» (`docs/instrument/sysex-files.md` §2).  The verb keeps naming the
    question — what is it made of — and the noun of the answer is the manual's.
    """
    what_width = max(len(what) for _, what, _, _ in BLOCKS)
    size_width = max(len(size) for _, _, size, _ in BLOCKS)
    rows = [
        f"  {'block':<7}{'what it is':<{what_width}}  {'size':>{size_width}}  the tool",
    ]
    rows.append("  " + "─" * (max(len(row) for row in rows) - 2))
    for abbr, what, size, tool in BLOCKS:
        rows.append(f"  {abbr:<7}{what:<{what_width}}  {size:>{size_width}}  {tool}")
    lines = [
        "the blocks of the family, by the block type of its messages",
        "",
        *rows,
        "",
        *_prose(
            "`writes` is `convert`: the two DX7 banks, and the one file per voice that "
            "holds converted `VCED` and 49-byte `ACED` data when a supplement is present. "
            "Tuning records are decoded into positions and model-derived deviations."
        ),
        "",
        *_prose(
            "Every size is the data size the message declares, and the eight `LM` blocks "
            "declare it with their ten-byte name: `PCED` has 51 record bytes, 61 data "
            "bytes including the signature, and 69 fully framed bytes on the wire."
        ),
        "",
        *_prose(
            "A DX7 (mk1) has two of the twelve — `VCED` and `VMEM` — and nothing else: "
            "no performance layer, no Voice Effect data, no instrument-level memory.  "
            "That single sentence is the whole difference between the two machines "
            "(docs/instrument/sysex-files.md §2)."
        ),
        "",
        *_prose(
            "The TX802 is the rack DX7II: the same voice blocks, and a performance of its "
            "own — LM  8952PM, one record of 171 data bytes.  This tool reads the voice "
            "blocks of a TX802 dump (they are the DX7II's) and does not read that record, "
            "so the performances of a TX802 dump have no sheet "
            "(docs/instrument/sysex-files.md §4)."
        ),
    ]
    return "\n".join(line.rstrip() for line in lines)


#: the inner width of the boxes of the map: `ACED · byte 0` and `VMEM · 4,096 B`
CELL = 22
#: where the vertical hangs under a box: the middle of its inner width
HANG = 1 + (CELL - 1) // 2


def _top(inner: int = CELL) -> str:
    return "┌" + "─" * inner + "┐"


def _bot(inner: int = CELL, joint: str = "─") -> str:
    if joint == "─":
        return "└" + "─" * inner + "┘"
    room = inner - 1
    left = room // 2
    return "└" + "─" * left + joint + "─" * (room - left) + "┘"


def _body(text: str, inner: int = CELL) -> str:
    return "│ " + text.ljust(inner - 1) + "│"


def _under(mark: str, text: str) -> str:
    """The joint of a box and the words beside it, in a chunk as wide as the box."""
    return (" " * HANG + mark + " " + text).ljust(CELL + 2)


#: the column of the `▶` of every row of the reference legend, so that the arrows
#: line up: a legend whose arrows sit at three different columns reads as three
#: sentences
ARROW = 55


def _arrow(left: str, words: str, target: str, tee: bool = False) -> str:
    """One row of the legend: the words, the dashes, the arrow at the legend's column."""
    head = left + ("└─ " if tee else " ─ ") + words + " "
    return head + "─" * (ARROW - len(head)) + "▶ " + target


def map() -> str:
    """How the blocks stand to each other: what composes, and what refers.

    Two relations, drawn with two signs.  Two blocks that **compose** one object are
    written side by side with a `+` between them and an arrow down to the packed form;
    what **refers** — a performance to a voice slot, a voice to a curve — is a legend,
    because nothing is held there: only named.

    A voice composes of two blocks and a performance of one, and the figure draws both:
    The first band alone would say that everything in this instrument comes
    in pairs.  The sizes are the ones the messages declare, ten-byte `LM` name included,
    so the bank of performances is 1,642 B and not 32 × 61.
    """
    return "\n".join([
        "how the blocks stand to each other: what composes an object, and what refers",
        "",
        "  " + _top() + "   " + _top(),
        "  " + _body("VCED · 155 B") + " + " + _body("ACED · 49 B")
        + " = one DX7II voice",
        "  " + _bot(joint="┬") + "   " + _bot(joint="┬"),
        ("  " + _under("│", "128 B packed") + "   " + _under("│", "35 B each")).rstrip(),
        ("  " + _under("▼", "") + "   " + _under("▼", "")).rstrip(),
        "  " + _top() + "   " + _top(),
        "  " + _body("VMEM · 4,096 B") + " + " + _body("AMEM · 1,120 B")
        + " = a bank of 32",
        "  " + _bot() + "   " + _bot() + "   slot i with slot i",
        "",
        "  " + _top(),
        "  " + _body("PCED · 61 B") + " = one performance",
        "  " + _bot(joint="┬"),
        ("  " + _under("│", "51 B packed")).rstrip(),
        ("  " + _under("▼", "")).rstrip(),
        "  " + _top(),
        "  " + _body("PMEM · 1,642 B") + " = 32 of them under one name",
        "  " + _bot(),
        "",
        *_prose(
            "Composition: a voice is the two blocks of the edit buffer, a bank is the "
            "two blocks packed, slot i with slot i. ACED uses 49 expanded bytes; "
            "AMEM uses 35 packed bytes per record, not the same wire representation."
        ),
        "",
        *_prose(
            "A performance is one block and not two: the 51 bytes of its record are "
            "packed 32 times behind a single ten-byte name, which is why the bank is "
            "1,642 B and not 32 × 61."
        ),
        "",
        *_prose(
            "Two blocks are in neither half.  `SYS` is the instrument's own set-up: it "
            "composes nothing and nothing refers to it.  `MTE`/`MTMEM`/`MTC` and "
            "`FKSE`/`FKSC` appear on the right of an arrow only — they are where a "
            "performance or a voice points, not part of what it is."
        ),
        "",
        _arrow("  a performance", "names two slots of the 64", "VMEM · the 64 slots"),
        _arrow(" " * 16, "selects one intonation", "MTE · MTMEM · MTC", tee=True),
        "",
        _arrow("  a voice", "a flag in ACED byte 0, not the curve", "FKSE · FKSC"),
        "",
        *_prose(
            "Reference: a performance names two slots and selects one intonation, and a "
            "voice asks for a fractional scaling curve by a flag.  None of them copies "
            "anything, which is why editing a voice changes every performance that "
            "names it. PCED/PMEM carry pan-envelope parameters, not a sampled audio curve."
        ),
    ])


#: the one row `-q` prints for a kind: a line **written** for that depth, not the first
#: physical line of a paragraph — which for `voice` would end at `packed in a`.
#: `data` and `map` keep the title their figure already opens with.
TITLES = {
    "voice": "a voice · 155 B of Voice data, and 49 B of ACED data on a DX7II",
    "performance": "a performance · 51 B of record in a bank, 61 in the edit buffer",
    "data": "the blocks of the family, by the block type of its messages",
    "map": "how the blocks stand to each other: what composes an object, and what refers",
}

#: the kinds, in the order the bare verb prints them
KINDS = {"voice": voice, "performance": performance, "data": data, "map": map}
