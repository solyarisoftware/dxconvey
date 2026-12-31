"""Report rendering: human readable text (stdout) and JSON."""

from __future__ import annotations

import math
import re
import textwrap

from . import algorithms, dx7, envelope, microtuning, scaling, sounds, sysex, taxonomy
from .bundle import Bundle
from .figures import boxes, curve, grid as grid_layout, strip as strip_rows
from .figures.glyphs import BRAILLE
from .text import REPORT_WIDTH, plural

#: Yamaha technical booklet p. 22: group 6/h=1, parameter 77 is Receive Block.
RECEIVE_BLOCK_CHANGES = (bytes((0x19, 0x4D, 0x00)), bytes((0x19, 0x4D, 0x01)))


def _message_contents(bundle: Bundle) -> dict[int, str]:
    """What each bank message holds, by slot range, keyed by message offset."""
    contents: dict[int, str] = {}

    def add(message, what: str, slots: str) -> None:
        contents.setdefault(
            message.offset,
            f"{what}, slots {slots} ({message.abbr}, {_message_records(message)})",
        )

    for bank in bundle.voice_banks:
        add(bank.message, "voices", bank.slot_range())
        if bank.supplement is not None:
            add(bank.supplement.message, "voice supplements", bank.slot_range())
    for bank in bundle.supplement_banks:
        first = (bank.number - 1) * 32 + 1
        add(bank.message, "voice supplements", f"{first}-{first + 31}")
    for bank in bundle.performance_banks:
        add(bank.message, "performances", f"1-{len(bank.performances)}")
    return contents


def _message_content(message) -> str:
    """The content cell of a message that is not a bank: what it holds, or its title.

    The title is the whole answer where the entities cannot be promised: a message
    that is not a dump, a block this tool does not know or does not read (TX802, the
    four-operator machines, the TX7), and a payload of the wrong size.
    """
    holds = HOLDS_BY_SIGNATURE.get(message.lm_signature) or HOLDS.get(message.abbr)
    expected = message.expected_size
    if (not message.is_dump or holds is None
            or message.lm_signature in sysex.UNREAD_SIGNATURES
            or (expected is not None and expected != len(message.data))):
        return message.title
    name = message.abbr
    if message.lm_signature:
        name += f", {message.lm_signature.decode('ascii')}"
    return f"{holds} ({name})"


def message_table_lines(bundle: Bundle) -> list[str]:
    """The MESSAGES section: every SysEx message in file order, with a legend.

    Bytes that belong to no message have a row of their own, `unread`, so the sizes
    add up to the file.  Byte numbers have no thousands separator: they are read
    against a hex editor and the format documents.  A content cell too long for the
    report width goes on under itself.
    """
    messages = bundle.dump.messages
    contents = _message_contents(bundle)
    markers = False
    rows = []
    reaches = 0

    def unread(end: int) -> None:
        if end > reaches:
            rows.append(("-", str(reaches), str(end - reaches), "-",
                         "unread bytes, not a message", "-", "-"))

    for index, message in enumerate(messages, 1):
        unread(message.offset)
        reaches = message.offset + message.length
        if message.substatus == sysex.SUBSTATUS_CHANGE and bytes(message.data) in RECEIVE_BLOCK_CHANGES:
            markers = True
            payload = " ".join(f"0x{byte:02X}" for byte in message.data)
            half = "1-32" if message.data[-1] == 0 else "33-64"
            content = f"receive block {payload} (voices {half})"
        else:
            content = contents.get(message.offset) or _message_content(message)
        rows.append((
            str(index), str(message.offset), str(message.length),
            f"0x{message.format:02X}" if message.format is not None else "-",
            content, str(len(message.data)),
            {True: "ok", False: "BAD", None: "none"}[message.checksum_ok],
        ))
    unread(bundle.size)
    head = ("#", "at byte", "size", "format", "content", "data", "checksum")
    width = [max(len(row[i]) for row in [head, *rows]) for i in range(7)]
    # the content column takes what the others leave: the indent and six gaps are 16
    width[4] = min(width[4], REPORT_WIDTH - 16 - sum(width) + width[4])

    def line(cells) -> list[str]:
        # the two spaces of an `LM  8973PE` name are not a place to break it
        content = [
            piece.replace("\x00", "  ")
            for piece in textwrap.wrap(cells[4].replace("  ", "\x00"), width[4],
                                       break_on_hyphens=False)
        ]
        first = (
            f"    {cells[0]:>{width[0]}}  {cells[1]:>{width[1]}}  {cells[2]:>{width[2]}}  "
            f"{cells[3]:<{width[3]}}  {content[0]:<{width[4]}}  {cells[5]:>{width[5]}}  "
            f"{cells[6]}"
        ).rstrip()
        indent = " " * (12 + sum(width[:4]))
        return [first, *(indent + piece for piece in content[1:])]

    lines = [f"  MESSAGES  {plural(len(messages), 'SysEx message')}, in file order",
             *line(head), *(text for row in rows for text in line(row)), ""]
    legend = (
        "at byte: where the message starts in the file \u00b7 size: the whole message, "
        "F0 to F7 \u00b7 data: the bytes after the header, without the checksum"
        + (" \u00b7 Receive Block selects internal voices 1-32 or 33-64 "
           "(Yamaha technical booklet p. 22)" if markers else "")
    )
    lines.extend(textwrap.wrap(legend, width=VOICE_WIDTH, initial_indent="    ",
                               subsequent_indent="    "))
    return lines


def render_sysex(bundle: Bundle) -> str:
    """`show sysex`: the file's title and its messages, one row each."""
    messages = bundle.dump.messages
    lone = len(messages) == 1 and messages[0].length == bundle.size
    title = _figure_title(bundle.classification, lone=lone)
    lines = _heading(bundle.path.name, bundle.size, title) + [""]
    lines.extend(message_table_lines(bundle))
    if bundle.voice_banks and bundle.supplement_banks:
        lines.append("")
        lines.extend(textwrap.wrap(
            "(AMEM and VMEM of a half pair slot by slot: `instrument memory map`)",
            width=REPORT_WIDTH - 2, initial_indent="  ", subsequent_indent="  "))
    return "\n".join(lines)


def algorithm_usage(bundles: list[Bundle]) -> dict[int, algorithms.Usage]:
    """How many *distinct* voices of these dumps use each algorithm.

    A voice counts once even when several slots or several banks hold the same
    content, which is the same metric the rest of the package reports as
    "distinct voices".
    """
    seen: dict[tuple[bytes, bytes], tuple[int, int, str, str]] = {}
    for bundle in bundles:
        for voice in bundle.voices:
            if bundle.is_factory_slot(voice):
                continue
            seen.setdefault(
                bundle.voice_key(voice),
                (voice.algorithm + 1, voice.global_slot, voice.name, bundle.path.name),
            )
    counts: dict[int, int] = {}
    examples: dict[int, list[tuple[int, str, str]]] = {}
    for number, slot, name, filename in seen.values():
        counts[number] = counts.get(number, 0) + 1
        bucket = examples.setdefault(number, [])
        if len(bucket) < 3:
            bucket.append((slot, name, filename))
    total = len(seen)
    return {
        number: algorithms.Usage(
            voices=counts.get(number, 0),
            total=total,
            examples=tuple(examples.get(number, ())),
        )
        for number in range(1, len(algorithms.ALGORITHMS) + 1)
    }


def _algorithm_voices(bundle: Bundle, number: int) -> list[str]:
    """Voices of one dump that use an algorithm, with their slot numbers."""
    out = []
    for voice in bundle.voices:
        if voice.algorithm + 1 == number and not bundle.is_factory_slot(voice):
            out.append(f"{voice.global_slot} {voice.name}")
    return out


def render_algorithms(
    bundle: Bundle, numbers: list[int], quiet: bool = False
) -> str:
    """Reference sheets of the given algorithms, with what this dump does with them.

    ``quiet`` drops the diagram and the notes, leaving the one line that names an
    algorithm and the line that says who uses it here.
    """
    lines = [
        "  ALGORITHMS  ·  the routings of the DX7, as this dump uses them",
        "",
    ]
    for index, number in enumerate(numbers):
        alg = algorithms.by_number(number)
        if index and not quiet:
            lines.append("")
        if quiet:
            lines.append("    " + algorithms.summary(alg))
        else:
            lines.append(algorithms.describe(alg, indent=2))
        voices = _algorithm_voices(bundle, number)
        lines.append("")
        if voices:
            # eighteen names on one line is 276 columns: the list wraps under itself
            lines.extend(
                _labelled(
                    f"    used by {plural(len(voices), 'voice slot')}: ",
                    ", ".join(voices),
                )
            )
        else:
            lines.append("    not used by any voice of this dump")
    return "\n".join(lines)


#: what each block of a file holds, in the words of the entity it carries — Yamaha's
#: own vocabulary (`sysex-files.md`), not a multiplication the reader has to decode
HOLDS = {
    "VMEM": "32 voices",
    "AMEM": "32 Voice Effect records",
    "PMEM": "32 performances",
    "VCED": "1 voice, edit buffer",
    "ACED": "1 Voice Effect record",
    "PCED": "1 performance, edit buffer",
    "DATA-CHG": "the device and the type",
    "PCED802": "1 TX802 performance",
    # the universal blocks: what one message of each holds
    "SYS": "the settings",
    "MTE": "1 intonation",
    "MTMEM": "1 intonation",
    "MTC": "1 intonation",
    "FKSE": "2 curves",
    "FKSC": "2 curves",
}

#: The same, where the **place** the block lives is part of the answer.
#:
#: `MTE`, `MTMEM` and `MTC` hold one intonation each and said only that: the cell of a
#: file carrying `LM  MCRYM1` said `1 intonation` where the block says *which* memory it
#: is, and a performance that selects user memory 1 names the number.  `PCED`
#: already says it (`1 performance, edit buffer`), so the key is the ten-byte `LM` name
#: and not the abbreviation: `MTMEM` is memory 0 **and** memory 1.
HOLDS_BY_SIGNATURE = {
    b"LM  MCRYE_": "1 intonation, edit buffer",
    b"LM  MCRYM0": "1 intonation, memory 0",
    b"LM  MCRYM1": "1 intonation, memory 1",
    b"LM  MCRYC_": "1 intonation, cartridge",
    # `2 curves` said how many and not what they are: the 502 declared bytes are the
    # ten-byte name and **two records of 246**, and each record is the curve of one
    # voice — of voices A and B in the edit buffer, of two consecutive slots in a
    # cartridge (`Bundle.fks_for`)
    b"LM  FKSYE_": "2 curves, one per voice",
    b"LM  FKSYC_": "2 curves, one per voice",
}


def _message_records(message) -> str:
    """The data a dump message declares: `32 × 128 B`, or one record's bytes."""
    expected = message.expected_size
    if not expected:
        return ""
    count = 32 if message.abbr in ("VMEM", "AMEM", "PMEM") else None
    if count:
        # `32 × 51 B + name`: the ten bytes of the `LM` name of a `PMEM` live
        # **inside** the declared data, so the multiplication alone stops at 1,632
        # against a block that declares 1,642
        record = expected // count
        rest = expected - count * record
        return f"{count} × {record:,} B" + (" + name" if rest else "")
    # a single record: `1 × 155 B` would be the same number with a multiplication
    # to decode, and a bare `155 B` under the `163 B` of the wire reads as two
    # answers to one question — so it says what the number is: the data the
    # message declares
    return f"{expected:,} B of data"


def _diagram_rows(bundle: Bundle) -> list[tuple[list[tuple[str, str, str, str]], list[str]]]:
    """The cells of the figure, grouped in rows, with the offsets under each row.

    A file can carry bytes that belong to no message — before the first one, between
    two of them, after the last — and the figure drew only the blocks, so a dump with
    fifty bytes of trailing rubbish looked tidier than a clean one and the same.  The
    gaps have a cell now, named `unread`: the columns add up to the size in the title.

    One function for the figure of `convert package` and for `show sysex` under `-q`,
    which prints the same cells on one line each.
    """
    # the cells come in **rows**, one per group the file declares: a direct data
    # change starts a group, and that is what makes the two halves of an All Data
    # dump visible.  One row of eight cells, with what each one holds, was 196
    # columns: too wide for the sheet and blind to the structure
    rows: list[tuple[list, list]] = [([], [])]
    columns, offsets = rows[0]
    reaches = 0
    for message in bundle.dump.messages:
        # a row is one thing of the file: a direct data change opens a voice half, a
        # voice bank closes it, and a performance bank is a row of its own — so an
        # All Data dump is drawn as `half 1 · half 2 · the performances`, which is
        # what it is
        if message.abbr == "DATA-CHG" and columns:
            rows.append(([], []))
            columns, offsets = rows[-1]
        if message.offset > reaches:
            columns.append(("unread", "not a message",
                            f"{message.offset - reaches:,} B", ""))
            offsets.append("@" + format(reaches, ","))
        reaches = message.offset + message.length
        offsets.append("@" + format(message.offset, ","))
        if message.is_dump:
            records = _message_records(message)
            # the line that says what the box **holds**: the bytes are the proof of
            # the container, the entities are the answer about the content, and
            # a place (`edit buffer`, `memory 1`) is part of the answer when the block
            # has one
            columns.append(
                (message.abbr,
                 HOLDS_BY_SIGNATURE.get(message.lm_signature)
                 or HOLDS.get(message.abbr, "one record"),
                 f"{message.length:,} B", records)
            )
        else:
            # the payload, not its last byte: `value 0` named one number of three
            # and left the parameter out, while the verbose table prints all three
            # An unsupported substatus leaves an opaque remainder, not a short
            # parameter/request body; its original bytes remain on the message.
            payload = (
                " ".join(f"{byte:02X}" for byte in message.data)
                if message.substatus in (sysex.SUBSTATUS_CHANGE, sysex.SUBSTATUS_REQUEST)
                else ""
            )
            columns.append((message.abbr, HOLDS.get(message.abbr, "a message"),
                            f"{message.length} B", payload))
        if message.abbr in ("VMEM", "PMEM", "PCED"):
            rows.append(([], []))
            columns, offsets = rows[-1]
    if reaches < bundle.size:
        columns.append(("unread", "not a message", f"{bundle.size - reaches:,} B", ""))
        offsets.append("@" + format(reaches, ","))
    return [row for row in rows if row[0]]


def sysex_rows(bundle: Bundle) -> list[str]:
    """`-q show sysex`: one row per SysEx message, on one short line.

    The quiet answer of `show sysex` used to be the *identity* of the file — the line
    `-q show` prints — so at that depth the two commands were the same command, and the
    quiet answer of a figure said nothing about the file's messages.  The items
    of this sheet are the **messages**: offset, bytes on the wire, block, what it holds,
    and the records or the payload.
    """
    cells = [(offset.lstrip("@"), *cell) for row, offsets in _diagram_rows(bundle)
             for offset, cell in zip(offsets, row)]
    if not cells:
        return []
    # by column, on the list as it comes: an offset of 0 is narrower than `10,478`
    widest = [max(len(row[index]) for row in cells) for index in range(5)]
    lines = []
    for offset, abbr, holds, size, records in (
        (row[0], row[1], row[2], row[3], row[4]) for row in cells
    ):
        line = f"{offset:>{widest[0]}}  {size:>{widest[3]}}  {abbr:<{widest[1]}}  "
        line += f"{holds:<{widest[2]}}"
        if records:
            line += f"  {records}"
        lines.append(line.rstrip())
    return lines


def _chunks(cells: list, offsets: list[str], *, lead: int = 2) -> list[tuple[list, list[str]]]:
    """The cells of one row, broken into as many rows as the one number allows.

    A DX7II fractional scaling cartridge is 32 messages of two records, and a row of 32
    boxes would be **515 columns**, far past `REPORT_WIDTH`, so the row is broken into
    chunks.  A box costs its widest
    line plus three (its two spaces and the border), the joints cost one each, so the
    offsets travel with their box and a chunk is a row in everything but the meaning.
    """
    def cost(cell) -> int:
        return max(len(line) for line in cell) + 3

    chunks: list[tuple[list, list[str]]] = []
    chunk: list = []
    feet: list[str] = []
    total = lead + 1
    # a figure of one column carries no offsets (the message starts at 0): the
    # feet are padded, not zipped away, or the cells would vanish with them
    padded = list(offsets) + [""] * (len(cells) - len(offsets))
    for cell, foot in zip(cells, padded):
        need = cost(cell) + (1 if chunk else 0)
        if chunk and total + need > REPORT_WIDTH:
            chunks.append((chunk, feet))
            chunk, feet, total = [], [], lead + 1
            need = cost(cell)
        chunk.append(cell)
        feet.append(foot)
        total += need
    if chunk:
        chunks.append((chunk, feet))
    return chunks


def _heading(name: str, size: int, classification: str) -> list[str]:
    """The title of the figure, wrapped inside the report width.

    A class-C file says its classification in one sentence — `partial DX7II dump: 1
    single voice supplement (ACED, no voice beside it)` — and on a 43-byte file the line
    can reach **101 columns**, past the report width.  The
    title wraps with the continuation under it, and a ` · ` separator never starts a
    line: the same rule as `-q`'s brief.
    """
    text = f"{name}  ·  {size:,} bytes  ·  {classification}".replace(" · ", "\x00· ")
    wrapped = textwrap.wrap(
        text,
        REPORT_WIDTH,
        initial_indent="  ",
        subsequent_indent="  ",
        break_on_hyphens=False,
        break_long_words=False,
    ) or ["  " + name]
    return [line.replace("\x00", " ") for line in wrapped]


def _figure_title(classification: str, *, lone: bool) -> str:
    """The title of a figure: the kind of file, not the list that the boxes give.

    A figure enumerates the blocks of the file — that is what it is for — while the
    classification carries the enumeration for the verbs that draw no boxes
    (`show summary`, `-q show`).  Printed together they said the same thing twice:
    `DX7II instrument dump: micro tuning, performance (edit buffer)` over the boxes
    `MTMEM` and `PCED`, and `partial DX7II dump: 1 voice bank (VMEM, 32 DX7 voices each),
    1 voice supplement bank (AMEM, 32 × 35 B)` over a `VMEM` and an `AMEM` that print
    those very numbers.  So the title stops at the kind.

    A **count** goes the same way when there is one column, because the one box is the
    count (`voice dump (1 × VCED, 1 voice)`, `DX7II performance (edit buffer) dump`).

    What the figure cannot draw is what is **not** there — `(ACED, no voice beside it)`
    on a file of one supplement — and that sentence is `show summary`'s, which says
    `contents: no voice, no performance: no voice data in this file`; a figure that
    listed absences would be answering a question it does not ask.
    """
    for prefix in ("DX7II instrument dump: ", "partial DX7II dump: "):
        if classification.startswith(prefix):
            return prefix.rstrip(": ")
    if lone and classification.startswith("voice dump ("):
        return "voice dump"
    if lone and classification.startswith("DX7II performance (") and classification.endswith(") dump"):
        return "DX7II performance dump"
    return classification


def render_diagram(bundle: Bundle) -> str:
    """Box diagram of the file layout: one column per SysEx message (`convert package`).

    A box reads **name → what it holds → the bytes on the wire → the records**, and
    the last two rows exist only while there is more than one column: with one column
    the title already says how many bytes the file is and the message starts at 0, so a
    `163 B` under a box in a file of 163 bytes and an `@0` under a single box repeat the
    title and measure nothing.
    """
    rows = _diagram_rows(bundle)
    if not rows:
        return ""
    # one column, and it is a message: the figure says *what the message holds* and
    # leaves the size and the offset to the title.  A lone `unread` column keeps
    # its bytes, because then the bytes are the whole of what is there.
    lone = sum(len(cells) for cells, _ in rows) == 1 and rows[0][0][0][0] != "unread"
    if lone:
        rows = [
            ([[cell[0], cell[1], cell[3]] if cell[3] else list(cell[:2]) for cell in cells], [])
            for cells, _ in rows
        ]
    classification = _figure_title(bundle.classification, lone=lone)
    lines = _heading(bundle.path.name, bundle.size, classification) + [""]
    first = True
    for row_columns, row_offsets in rows:
        # a row of boxes is broken into as many rows as the width allows: a fractional
        # scaling cartridge is 32 messages, and one row of 32 boxes would be 515 columns
        for chunk, feet in _chunks(row_columns, row_offsets):
            if not first:
                lines.append("")
            first = False
            lines.extend(boxes.columns([list(column) for column in chunk],
                                       lead=2, foot=feet))
    if bundle.voice_banks and bundle.supplement_banks:
        # only where both halves are there to pair: on a DX7 bank, a single voice
        # or a system set-up the pointer answered a question nobody asked.  It says
        # *that* the two blocks of a half go together — the one thing the cells
        # cannot say, since `32 voices` and `32 Voice Effect records` look like two
        # names for the same 32 things — and leaves *how* to `instrument memory map`,
        # which is the law of the format and not of this file
        lines.extend(
            textwrap.wrap(
                "(AMEM and VMEM of a half pair slot by slot: `instrument memory map`)",
                width=REPORT_WIDTH - 2,
                initial_indent="  ",
                subsequent_indent="  ",
            )
        )
    return "\n".join(lines)


def _slot_runs(slots: list[int]) -> str:
    """`7-32` for a run of consecutive slots, `47, 53` for scattered ones."""
    runs: list[list[int]] = []
    for slot in sorted(slots):
        if runs and slot == runs[-1][-1] + 1:
            runs[-1].append(slot)
        else:
            runs.append([slot])
    return ", ".join(
        str(run[0]) if len(run) == 1 else f"{run[0]}, {run[1]}" if len(run) == 2
        else f"{run[0]}-{run[-1]}" for run in runs
    )


def _signed(number: int) -> str:
    """A signed setting: a zero has no sign."""
    return "0" if number == 0 else f"{number:+d}"


def _performance_inventory_lines(bundle: Bundle, selected=None, *, include_init: bool = False,
                                 quiet: bool = False) -> list[str]:
    """The shared performance list, filtered or part of the full inventory.

    The columns name the two voices and the applicable performance settings: the
    dual detune, the balance and the note shift of each voice.  A single has no voice B
    and no dual detune; its stored balance is printed, because no source says whether
    it applies.  A performance of the edit buffer has no slot (`-`).
    """
    candidates = bundle.performances if selected is None else selected
    seated = [p for p in candidates if not p.standalone]
    edit = [p for p in candidates if p.standalone]
    if not seated and not edit:
        return []
    programmed = [p for p in seated + edit if not p.is_init]
    modes = {"dual": 0, "single": 0, "split": 0}
    for perf in programmed:
        modes[perf.mode] = modes.get(perf.mode, 0) + 1
    where = [plural(len(seated), "slot")] if seated else []
    if edit:
        where.append(f"{len(edit)} in the edit buffer")
    lines = [
        " + ".join(where) + f" \u00b7 {len(programmed)} programmed \u00b7 "
        f"{modes['dual']} dual, {modes['single']} single, {modes['split']} split",
        "",
    ]

    def mode_of(perf) -> str:
        return f"split {dx7.note_name(perf.split_point)}" if perf.mode == "split" else perf.mode

    # as wide as the widest mode of this file: `split D#4` is nine characters
    mode_width = max([8, *(len(mode_of(perf)) for perf in seated + edit)])
    lines.extend([
        f"slot name                  {'mode':<{mode_width}}  voice A        voice B        "
        "detune  balance  shift A/B",
        "\u2500" * 4 + " " + "\u2500" * 20 + "  " + "\u2500" * mode_width + "  " + "\u2500" * 13
        + "  " + "\u2500" * 13 + "  " + "\u2500" * 6 + "  " + "\u2500" * 7 + "  " + "\u2500" * 9,
    ])

    def voice(number: int) -> str:
        found = bundle.voice_at(number + 1)
        return f"{number + 1:2} {found.name if found else '?':10}"

    def row(perf, slot: str) -> str:
        single = perf.mode == "single"
        mode = mode_of(perf)
        shift_a, shift_b = perf.note_shift_a - 24, perf.note_shift_b - 24
        if single:
            shift = _signed(shift_a) if shift_a else ""
        else:
            shift = f"{_signed(shift_a)}/{_signed(shift_b)}" if shift_a or shift_b else ""
        detune = str(perf.dual_detune) if not single and perf.dual_detune else ""
        if detune and perf.mode == "split":
            detune += "?"
        balance = _signed(perf.volume_balance - 50) if perf.volume_balance != 50 else ""
        return (
            f"{slot:>4} {perf.name:20}  {mode:{mode_width}}  {voice(perf.voice_a)}  "
            f"{'-' if single else voice(perf.voice_b):13}  "
            f"{detune:>6}  {balance:>7}  {shift:>9}"
        ).rstrip()

    if quiet:
        return [
            f"{perf.slot_label:>4} {perf.name:20}  (empty slot)" if perf.is_init
            else row(perf, perf.slot_label)
            for perf in seated + edit if include_init or not perf.is_init
        ]
    empty = []
    for perf in seated + edit:
        if perf.is_init and not include_init:
            empty.append(perf.slot)
        elif perf.is_init:
            lines.append(f"{perf.slot_label:>4} {perf.name:20}  (empty slot)")
        else:
            lines.append(row(perf, perf.slot_label))
            if perf.microtuning_active:
                lines.extend(_labelled("     tuning ", tuning_index(
                    perf, in_file=bundle.has_micro_tuning(perf.microtuning_table)), REPORT_WIDTH))
    if empty:
        lines.extend(["", *_labelled("factory INIT slots: ", _slot_runs(empty), VOICE_WIDTH)])
    lines.append("")
    legend = [
        "detune: dual detune between voice A and voice B (0-7)",
        "balance: volume of voice A against voice B (-50..+50)",
        "shift A/B: note shift of each voice in semitones",
        "blank setting: zero, or detune not applicable in single mode",
    ]
    if modes["split"]:
        legend.append("split C4: voice B starts at that key")
    if any(p.layer_mode == 2 and p.dual_detune for p in programmed):
        legend.append("detune with ?: stored in a split, where its effect is not established")
    if modes["single"]:
        legend.append("a single plays voice A alone, so it has no voice B and no detune")
    if edit:
        legend.append("slot -: the edit buffer, a performance with no slot")
    if any(bundle.voice_at(number + 1) is None for perf in programmed
           for number in ([perf.voice_a, perf.voice_b] if perf.layer_mode else [perf.voice_a])):
        legend.append("?: referenced voice not in this dump")
    lines.extend(textwrap.wrap(" \u00b7 ".join(legend), width=VOICE_WIDTH))
    return lines


#: the widest line a voice sheet prints, same budget as a performance sheet
VOICE_WIDTH = 76

#: the width of the label column of a voice sheet
LABEL_COLUMN = "envelopes  "  # every label column in a sheet is 11 wide

#: above this release rate a carrier release is called slow: it is the lower fifth
#: of the 0-99 range, where the DX7 manual puts "the longest (slowest) RATE"
SLOW_RELEASE = 20

#: the columns of the operator table.  The role is 13 wide, one more than the
#: longest name it holds ("modulator d22" is 13): at 12 the role and a fixed
#: frequency ran together — `modulator d2` + `2.04Hz` read as `d22.04Hz` — and the
#: heading stood one column right of its own data.  Header and rows take the
#: width from here, so they cannot drift again.
OP_ROLE_WIDTH = 13

VOICE_TABLE_HEAD = (
    f"op   {'role':<{OP_ROLE_WIDTH}}{'ratio':>6}  det  level vel"
    "  R1 R2 R3 R4    L1 L2 L3 L4  RS"
)


def _operator_ranges(operators) -> str:
    """``OP1 OP3`` for scattered operators, ``OP1-OP6`` for a run of them."""
    runs: list[list[int]] = []
    for op in sorted(operators):
        if runs and op == runs[-1][-1] + 1:
            runs[-1].append(op)
        else:
            runs.append([op])
    return " ".join(
        f"OP{run[0]}" if len(run) == 1 else f"OP{run[0]}-OP{run[-1]}" for run in runs
    )


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def voice_envelope(bundle: Bundle, voice, fks=None) -> list[str]:
    """The envelope table of a voice and the notes that explain it.

    Split out of ``render_voice`` so that a performance can print the same table
    for each of its voices without drawing the block diagram twice.  ``fks`` is
    the fractional scaling record resolved for this voice, when the dump has one,
    so that the notes can say whether the curve is drawn.  See
    ``docs/instrument/envelope-generator.md``.
    """
    alg = algorithms.by_number(voice.algorithm + 1)
    lines = [
        f"{LABEL_COLUMN}R = rates 0-99 (0 = slowest) · L = levels 0-99 (0 = silence)",
        VOICE_TABLE_HEAD,
    ]
    for op in range(6, 0, -1):
        block = voice.operators[6 - op]
        role = "carrier" if op in alg.carriers else f"modulator d{alg.levels()[op]}"
        rates = " ".join(f"{block[f'eg_rate_{i}']:>2}" for i in (1, 2, 3, 4))
        levels = " ".join(f"{block[f'eg_level_{i}']:>2}" for i in (1, 2, 3, 4))
        ratio = (
            # an operator in fixed mode does not follow the key: the sheet says
            # *what* frequency it sits on instead of the word "fixed"
            dx7.hz_label(
                dx7.fixed_frequency(block["osc_freq_coarse"], block["osc_freq_fine"]),
                compact=True,
            )
            if block["osc_mode"]
            # the effective ratio, coarse **times** the fine: `FC` 2 `FF` 50 is
            # 3.00 and not 2.50 (dx7.operator_ratio, docs/instrument/detune.md §1)
            else f"{dx7.operator_ratio(block):.2f}"
        )
        lines.append(
            f"OP{op:<3}{role:<{OP_ROLE_WIDTH}}{ratio:>6}"
            f"{block['osc_detune'] - 7:>+5}"
            f"{block['output_level']:>7}{block['key_vel_sensitivity']:>4}"
            f"  {rates}    {levels}  {block['osc_rate_scaling']:>2}"
        )
    lines.append("")
    lines.extend(voice_global_lines(bundle, voice))
    lines.append("")
    lines.extend(voice_notes(bundle, voice, fks=fks))
    return lines


def voice_global_lines(bundle: Bundle, voice) -> list[str]:
    """What the voice holds beside its operator table: LFO, pitch EG, keyboard.

    Values as stored; the laws behind them are ``instrument lfo`` and
    ``instrument scaling``.
    """
    supplement = bundle.supplement_for(voice)
    sensitivities = []
    for operator in sorted(voice.operators, key=lambda item: item["operator"]):
        number = operator["operator"]
        value = operator["amp_mod_sensitivity"]
        if supplement is not None:
            value = supplement.params.get(f"ams_op{number}", value)
        if value:
            sensitivities.append(f"OP{number} {value}")
    lines = _note("LFO", " · ".join((
        voice.lfo_waveform,
        f"speed {voice.lfo_speed}",
        f"delay {voice.lfo_delay}",
        f"PMD {voice.lfo_pitch_mod_depth}",
        f"PMS {voice.pitch_mod_sensitivity}",
        f"AMD {voice.lfo_amp_mod_depth}",
        "AMS " + (", ".join(sensitivities) if sensitivities else "0 on all operators"),
        f"key sync {'on' if voice.lfo_sync else 'off'}",
    )))
    rates = " ".join(str(value) for value in voice.pitch_eg_rates)
    levels = " ".join(str(value) for value in voice.pitch_eg_levels)
    lines += _note("pitch EG", f"R {rates} · L {levels} (50 = no shift)")
    shift = voice.transpose - 24
    lines += _note("transpose", " · ".join((
        "none" if not shift else f"{_signed(shift)} semitones",
        f"oscillator key sync {'on' if voice.oscillator_sync else 'off'}",
    )))
    scaled = []
    for operator in sorted(voice.operators, key=lambda item: item["operator"]):
        sides = [
            f"{side} {scaling.CURVES[operator[f'kbd_lev_scl_{side}_curve']]} "
            f"{operator[f'kbd_lev_scl_{side}_depth']}"
            for side in ("left", "right")
            if operator[f"kbd_lev_scl_{side}_depth"]
        ]
        if sides:
            point = operator["kbd_lev_scl_break_point"] + scaling.BREAK_POINT_FIRST
            scaled.append(
                f"OP{operator['operator']} · break {scaling.key_name(point)} · "
                + " · ".join(sides)
            )
    for index, text in enumerate(scaled or ["no keyboard level scaling"]):
        lines += _note("" if index else "scaling", text)
    return lines


def operator_envelope_grid(voice, velocity: int | None = None, glyphs=BRAILLE) -> list[str]:
    """The six operator envelopes as a 2 × 3 grid of Braille figures, at C4.

    Each figure keeps its own level axis; the six share one time axis and **one**
    key-up — the moment the slowest of them reaches its sustain level — so a segment
    of the same length is the same width in every one of them and the six note-offs
    stand in the same column.

    The time axis is a display window through the last carrier's final programmed
    level, or key-up when that comes later, plus 3% padding. A carrier may settle
    above the silence floor, so this window is not necessarily the life of the voice.
    A modulator's tail does not stretch it — an operator
    with `R4 = 0` takes minutes to fade, and the six envelopes would be six strokes at
    the left edge of their panels — so a curve still moving at the edge
    is cut there and marked `▸`, and a foot line says which ones and for how long.

    The six panels share **one** level axis, so its five numbers are written once, on
    the left column of each row: the right column keeps only the spine and gives the
    cells back to the curve.  Both columns keep the same 45 cells of time, or the two
    figures of a row could not be compared: 5 + 45 + 2 + 2 + 45 = 99 columns.
    """
    alg = algorithms.by_number(voice.algorithm + 1)
    operators, runs, _ = _voice_timing(voice, 60, velocity)
    # the grid reads left to right, bottom of the stack first: OP1, OP2, ...
    order = sorted(range(len(operators)), key=lambda index: operators[index]["operator"])
    operators = [operators[index] for index in order]
    runs = [runs[index] for index in order]
    key_up = runs[0].key_up
    carriers = [run.end for op, run in zip(operators, runs) if op["operator"] in alg.carriers]
    span = max(max(carriers, default=key_up), key_up) * 1.03
    blocks: list[list[str]] = []
    cut: list[str] = []
    for index, (op, run) in enumerate(zip(operators, runs)):
        role = (
            "carrier"
            if op["operator"] in alg.carriers
            else f"modulator · depth {alg.levels()[op['operator']]}"
        )
        figure = envelope.render_plot(
            [run], width=45, height=8, span=span, glyphs=glyphs,
            names_row="none", events=False, event_marks=True, markers=False,
            labelled=index % 2 == 0,
        )
        if run.end > span * 1.0005:
            cut.append(f"OP{op['operator']} ({envelope.format_time(run.end - run.key_up)})")
        blocks.append([f"OP{op['operator']} {role}", *figure.splitlines()])
    lines = grid_layout.grid(blocks, columns=2)
    lines.append("")
    lines.extend(_labelled(
        "     ", "depth: number of modulation links to a carrier (longest path), "
        "not modulation amount",
    ))
    lines.extend(_labelled(
        "     ", "↑ note-on (key down) at 0; ↓ note-off (key up) at "
        f"{envelope.format_time(key_up)}; same columns in every panel",
    ))
    lines.append(f"     display window {envelope.format_time(span)}; one time axis for the six")
    infinite = [
        f"OP{op['operator']} does not reach silence"
        for op, run in zip(operators, runs)
        if op["operator"] in alg.carriers and run.never_silent
    ]
    if infinite:
        lines.extend(_legend_lines("programmed carrier envelopes: ", infinite))
    if cut:
        lines.extend(
            _legend_lines("▸ cut at the edge, because their releases outlast it: ", cut)
        )
    return lines


def _legend_lines(head: str, items: list[str], indent: str = "     ") -> list[str]:
    """A legend that names a list of items: wrapped between them, never inside one.

    `OP5 (3 min 30 s)` is one item with a space in it, so a word wrap gives a duration
    with no operator beside it — and the legend of the six-envelope grid reached **128
    columns** on a voice with six late releases.  The items are packed
    whole, and the lines after the first hang two columns in, under the marker.
    """
    lines: list[str] = []
    current = indent + head
    first = True
    for item in items:
        piece = item if first else f", {item}"
        # one column is kept for the comma that closes the line
        if not first and len(current) + len(piece) > REPORT_WIDTH - 1:
            lines.append(current + ",")
            current = f"{indent}  {item}"
        else:
            current += piece
        first = False
    lines.append(current)
    return lines


def _and_list(items: list[str]) -> str:
    """`a`, `a and b`, `a, b and c` — the way a sentence names its last item."""
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _voice_response_lines(
    bundle: Bundle, voice, tag: str = "", *, all_controllers: bool = True,
    grouped: bool = False,
) -> list[str]:
    """The active touch/controller responses of a voice, at rest settings."""
    if voice is None:
        return []
    prefix = f"{tag} " if tag else ""
    operators = voice.operators
    alg = algorithms.by_number(voice.algorithm + 1)
    # the operators that answer the velocity, grouped by what they do with it: the
    # same sentence repeated once per operator was six times the same words
    by_response: dict[tuple[int, str], list[int]] = {}
    for op in operators:
        sensitivity = op["key_vel_sensitivity"]
        if not sensitivity:
            continue
        role = "carrier" if op["operator"] in alg.carriers else "modulator"
        by_response.setdefault((sensitivity, role), []).append(op["operator"])
    velocity_effects = (
        {"carrier": " louder", "modulator": " brighter"}
        if taxonomy.behaviour(voice, alg) is not None else {}
    )
    velocity = [
        f"{' '.join(f'OP{number}' for number in sorted(numbers))} "
        f"KVS {sensitivity} ({role}s{velocity_effects.get(role, '')})"
        for (sensitivity, role), numbers in sorted(
            by_response.items(), key=lambda item: min(item[1])
        )
    ]
    if grouped:
        lines = _note(f"  {tag}" if tag else "", "velocity " + ", ".join(velocity)) if velocity else []
    elif tag:
        lines = _note("MIDI response", f"{prefix}velocity " + ", ".join(velocity)) if velocity else []
    else:
        lines = _note("TOUCH", "MIDI velocity " + ", ".join(velocity)) if velocity else []
    supplement = bundle.supplement_for(voice)
    if supplement:
        params = supplement.params
        destinations = (
            ("mod wheel", (("pitch", "mod_wheel_pitch_mod"), ("amplitude", "mod_wheel_ampl_mod"), ("EG bias", "mod_wheel_eg_bias"))),
            ("after touch", (("pitch", "aftertouch_pitch_mod"), ("amplitude", "aftertouch_ampl_mod"), ("EG bias", "aftertouch_eg_bias"), ("pitch bias", "aftertouch_pitch_bias"))),
        )
        if all_controllers:
            destinations += (
                ("breath", (("pitch", "breath_pitch_mod"), ("amplitude", "breath_ampl_mod"), ("EG bias", "breath_eg_bias"), ("pitch bias", "breath_pitch_bias"))),
                ("foot 1", (("pitch", "foot1_pitch_mod"), ("amplitude", "foot1_ampl_mod"), ("EG bias", "foot1_eg_bias"), ("volume", "foot1_volume"))),
                ("foot 2", (("pitch", "foot2_pitch_mod"), ("amplitude", "foot2_ampl_mod"), ("EG bias", "foot2_eg_bias"), ("volume", "foot2_volume"))),
                ("MIDI in", (("pitch", "midi_pitch_mod"), ("amplitude", "midi_ampl_mod"), ("EG bias", "midi_eg_bias"), ("volume", "midi_volume"))),
            )
        for label, fields in destinations:
            active = [
                f"{name} {params[key]}"
                for name, key in fields
                if params.get(key, 50 if key.endswith("_pitch_bias") else 0)
                != (50 if key.endswith("_pitch_bias") else 0)
            ]
            if active:
                if grouped:
                    field_label = f"  {tag}" if tag and not lines else ""
                    text = f"{label}: " + ", ".join(active)
                else:
                    field_label = "MIDI response" if tag else "CONTROLS"
                    text = f"{prefix}{label}: " + ", ".join(active)
                lines.extend(_note(field_label, text))
    return lines


def _timing_run(operator, note: int, velocity: int | None = None, hold: float | None = None):
    return envelope.trace(
        tuple(operator[f"eg_rate_{i}"] for i in range(1, 5)),
        tuple(operator[f"eg_level_{i}"] for i in range(1, 5)),
        output_level=operator["output_level"],
        rate_scaling=operator["osc_rate_scaling"],
        note=note,
        **({"hold": hold} if hold else {"sustain": 0}),
        velocity=velocity,
        velocity_sensitivity=operator["key_vel_sensitivity"],
    )


def _voice_timing(voice, note: int = 60, velocity: int | None = None):
    """One trace per operator and **one** key-up for the note.

    The key-up is an event of the note, not of the operator: the sheet used to
    release each operator the moment it reached its own sustain level, so one note
    had up to six note-offs, and a figure could show a release beginning 0.7 ms
    after the key went down.  The note is held **one second after the slowest
    carrier reaches its sustain level** — the convention the appendix figures of
    `docs/instrument/envelope-generator.md` already use — and from there every
    operator releases from wherever its level is, which is what the chip does when
    a key is let go.  A modulator still on its way to its own level is caught
    there, which is the truth of an early release, not a gap in the drawing.
    """
    operators = list(voice.operators)  # as decoded, OP6 first: the sheet's order
    settled = [_timing_run(op, note, velocity) for op in operators]
    alg = algorithms.by_number(voice.algorithm + 1)
    carriers = [run for op, run in zip(operators, settled) if op["operator"] in alg.carriers]
    hold = max((run.key_up for run in carriers or settled), default=0.0) + 1.0
    runs = (
        [_timing_run(op, note, velocity, hold=hold) for op in operators]
        if hold > 0
        else settled
    )
    return operators, runs, hold


def _carrier_timing_lines(
    voice, alg, note: int, note_label: str, label: str, velocity: int | None = None,
    runs: dict | None = None,
) -> list[str]:
    operators = {op["operator"]: op for op in voice.operators}
    lines = []
    for number in alg.carriers:
        op = operators[number]
        run = (runs or {}).get(number) or _timing_run(op, note, velocity)
        release = run.end - run.key_up
        if run.never_silent:
            timing = f"key up {envelope.format_time(run.key_up)}, does not reach silence"
        elif release <= 0.0005:
            # the level is already at the floor when the key comes up: a release of
            # "0.0 ms" is true and reads like a defect
            timing = f"key up {envelope.format_time(run.key_up)}, silent at key up"
        else:
            timing = (
                f"key up {envelope.format_time(run.key_up)}, time to silence "
                f"{envelope.format_time(release)}"
            )
        # the levels in force are on the `timing` line above, once: repeating them
        # here pushed "3.99 s" across the fold, with the unit alone on a line
        lines.extend(_note(label, f"OP{number} at {note_label}: {timing}"))
    return lines


def _silence_at(run) -> float | None:
    """The first instant after which the model stays at its silence floor."""
    if run.never_silent:
        return None
    last_above = next(
        (i for i in range(len(run.knots) - 1, -1, -1)
         if run.knots[i][1] > envelope.FLOOR), None
    )
    if last_above is None:
        return 0.0
    start, level = run.knots[last_above]
    stop, target = run.knots[last_above + 1]
    share = (level - envelope.FLOOR) / (level - target)
    return start + (stop - start) * share


def _carrier_timelines(groups) -> list[str]:
    """Carrier intervals, not amplitude: one common note-on time scale."""
    width = 40
    ends = [_silence_at(run) for _, _, runs in groups for run in runs.values()]
    horizon = max(
        [run.key_up for _, _, runs in groups for run in runs.values()]
        + [end for end in ends if end is not None] + [0.001]
    )
    raw_step = horizon / 5
    power = 10 ** math.floor(math.log10(raw_step))
    step = next(n * power for n in (1, 2, 5, 10) if n * power >= raw_step)
    span = step * 5
    unit = "s" if span < 120 else "min" if span < 7200 else "h"
    divisor = {"s": 1, "min": 60, "h": 3600}[unit]
    ticks = [f"{step * i / divisor:g}" for i in range(6)]
    ruler = [" "] * (width + 1)
    for i, word in enumerate(ticks):
        at = min(i * 8, width + 1 - len(word))
        ruler[at:at + len(word)] = word
    lines = [
        "           note-on to silence"
        + (" · same scale for A and B" if any(tag for tag, _, _ in groups) else ""),
        "",
        "           ↑ note-on · ↓ note-off",
        "           ─ key held · ╌ release · ┤ silence · ∞ no silence",
        "           intervals, not amplitude; times on the right are from note-on",
        "           positions rounded to the nearest cell",
    ]
    for tag, note, runs in groups:
        hold = next(iter(runs.values())).key_up
        label = f"timing {tag}" if tag else "carriers"
        lines.extend(["", f"{label:<11}{note} · simulated note-off at {envelope.format_time(hold)}",
                      " " * 11 + "".join(ruler).rstrip() + f" {unit}",
                      " " * 11 + "├" + ("─" * 7 + "┼") * 4 + "─" * 7 + "┤"])
        for number, run in sorted(runs.items()):
            end = _silence_at(run)
            k = min(width, round(run.key_up / span * width))
            e = width if end is None else min(width, round(end / span * width))
            cells = [" "] * (width + 1)
            for i in range(e):
                cells[i] = "─" if i < k else "╌"
            if end is None or end >= run.key_up:
                cells[k] = "↓"
            cells[e] = "∞" if end is None else "┤"
            text = (
                "does not reach silence" if end is None
                else f"{end:.2f} s" if end >= 1
                else envelope.format_time(end)
            )
            # Note-on always occupies time zero. Preserve events that round to
            # the same cell in the caption rather than shifting their positions.
            cells[0] = "↑"
            if end is not None and e == 0:
                text += " · silence"
            if (end is None or end >= run.key_up) and "↓" not in cells:
                text += f" · note-off {envelope.format_time(run.key_up)}"
            # An early ending is measured from the trace, not from key-up.
            lines.extend(_labelled(f"       OP{number} {''.join(cells)}  ", text, VOICE_WIDTH))
    return lines


def _operator_timing_lines(voice, velocity: int | None = None) -> list[str]:
    """The six envelopes of the voice, in seconds, one row per operator.

    The bytes are in the table above (`R1`-`R4`, `L1`-`L4`); what those bytes are
    *worth* is here, segment by segment, at the note and the levels the sheet is drawn
    at — the answer a player asks for first ("how long is the attack?"), which used to
    need `instrument envelope --in --op` for one operator at a time.  The last column
    is what happens after the key comes up, the one thing that differs between two
    operators with the same four durations.
    """
    operators, runs, hold = _voice_timing(voice, 60, velocity)
    lines = [
        *textwrap.wrap(
            "operator timing at C4; "
            + ("programmed levels" if velocity is None else f"velocity {velocity}")
            + f", one key-up at {envelope.format_time(hold)} for all six",
            width=VOICE_WIDTH,
        ),
        "op  " + " ".join(f"{name:>10}" for name in ("R1", "R2", "R3", "R4"))
        + "  after key up",
    ]
    for op, run in zip(operators, runs):
        durations = {
            name: envelope.format_time(end - start)
            for name, start, end, *_ in run.segments
            if name != "sustain"
        }
        release = run.end - run.key_up
        if run.never_silent:
            after = "does not reach silence"
        elif release <= 0.0005:
            after = "silent at key up"
        else:
            after = f"silence in {envelope.format_time(release)}"
        cells = " ".join(f"{durations.get(name, '-'):>10}" for name in ("R1", "R2", "R3", "R4"))
        lines.extend(_labelled(f"OP{op['operator']} {cells}  ", after, VOICE_WIDTH))
    return lines


def voice_record(bundle: Bundle, voice) -> dict:
    """One voice as data: what its sheet shows, without the drawing.

    The six operators go in exactly as they are decoded, so a script reads the
    same numbers the envelope table prints, and ``on_a_dx7`` is the verdict the
    notes would spell out in words.
    """
    alg = algorithms.by_number(voice.algorithm + 1)
    supplement = bundle.supplement_for(voice)
    portability = supplement.portability() if supplement else None
    record = voice.as_dict()
    record.update(
        file=bundle.path.name,
        carriers=list(alg.carriers),
        modulators=list(alg.modulators),
        feedback_path=alg.feedback.describe(),
        operators=[dict(operator) for operator in voice.operators],
        on_a_dx7={
            "level": portability.level if portability else None,
            "describe": portability.describe() if portability else None,
            "identity": portability.identity if portability else None,
            "remapped_groups": list(portability.remapped_groups) if portability else [],
            "lost_groups": list(portability.lost_groups) if portability else [],
        },
    )
    return record


def render_voice(
    bundle: Bundle,
    voice,
    title: str | None = None,
    details: bool = False,
    velocity: int | None = None,
    plots: bool = False,
    glyphs=BRAILLE,
    *,
    timing: bool = False,
) -> str:
    """One voice as a sheet: what it plays, how each operator's envelope moves.

    The envelope belongs to the voice (it is in the 128 bytes of the voice
    record), so this is where it is shown: the six operators with the role the
    algorithm gives them, their pitch and level, and the four rates and four
    levels of every one of them.  See ``docs/instrument/envelope-generator.md``.

    ``title`` overrides the heading, which the export package uses to carry the
    DX7II slot a converted voice came from beside its position in the DX7 bank.

    ``details`` appends the additional parameters this voice sets and what a DX7
    does with each for internal callers. The CLI uses ``timing=True`` instead:
    construction and timing belong to the sheet, transfer explanations to the
    dedicated portability kind. Default rendering remains stable for exports.
    """
    alg = algorithms.by_number(voice.algorithm + 1)
    carriers = _operator_ranges(alg.carriers)
    # A voice of a bank is named by the slot it came from; a voice of a single
    # voice dump has none, and then a number would be a claim the file does not
    # make (docs/instrument/sysex-files.md §4).
    # The tag of the taxonomy with its confidence (docs/tool/sound-taxonomy.md);
    # `--describe` narrates the same model with the bytes (sound-description.md).
    guess = taxonomy.imitate(
        voice, alg, voice.name, supplement=bundle.supplement_for(voice)
    )
    lines = [
        title or dx7.voice_heading(voice),
        "─" * 68,
        *_note("SOUND TYPE", guess.label),
        *_note("BEHAVIOUR ", guess.behaviour_phrase()),
        "",
        f"algorithm  {alg.number} · {alg.label}",
        f"carriers   {carriers} · "
        + (
            "all 6 reach the output"
            if len(alg.carriers) == 6
            else f"{len(alg.carriers)} of 6 reach the output"
        ),
        # the feedback is a fact of the algorithm, not of the carriers: on its own
        # line it is found where the reference sheet prints it
        f"feedback   {_short_feedback(alg, label=False)}",
    ]
    fks = bundle.fks_for(voice.global_slot)
    lines.append("")
    lines.extend(_figure(algorithms.render_diagram(alg).splitlines()))
    responses = _voice_response_lines(bundle, voice, grouped=True)
    if responses:
        lines.extend(["", "MIDI response", *responses])
    lines.append("")
    operators, runs, hold = _voice_timing(voice, 60, velocity)
    by_number = {op["operator"]: run for op, run in zip(operators, runs)}
    lines.extend(
        _note(
            "timing",
            "key up one second after the slowest carrier reaches its "
            "sustain level; "
            + (
                "programmed levels only, live velocity/controller offsets not applied"
                if velocity is None
                else f"velocity {velocity}, key-velocity offset applied, controller bias not applied"
            ),
        )
    )
    lines.extend(_carrier_timelines([
        ("", "C4", {number: by_number[number] for number in alg.carriers}),
    ]))
    lines.append("")
    lines.extend(voice_envelope(bundle, voice, fks=fks))
    if plots:
        lines.append("")
        lines.extend(
            _note(
                "figures",
                "the six operator envelopes at C4, one figure each; the six figures "
                "share one time axis and one key-up, one second after the slowest "
                "carrier reaches its sustain level"
                + (f" · velocity {velocity}" if velocity is not None else ""),
            )
        )
        lines.append("─" * REPORT_WIDTH)
        lines.extend(operator_envelope_grid(voice, velocity, glyphs))
    if details or timing:
        lines.append("")
        lines.extend(_operator_timing_lines(voice, velocity))
    if fks is not None:
        lines.append("")
        lines.extend(fks_lines(fks))
    if details:
        lines.append("")
        lines.extend(voice_details_lines(bundle, voice))
    return "\n".join(lines)


def voice_details_lines(bundle: Bundle, voice) -> list[str]:
    """The additional parameters of one voice, and what a DX7 does with them.

    The counterpart of the AMEM DETAILS section of the full report, for a single
    voice: without it the only way to read the parameters of one voice is to
    print the section for all sixty-four and find it.
    """
    supplement = bundle.supplement_for(voice)
    head = f"ADDITIONAL PARAMETERS · {voice.name}"
    if supplement is None or not supplement.changed():
        # One sentence, the same for a DX7 voice and for a voice whose 35 bytes are
        # at the factory default: there is no list to print.  The algorithm summary
        # is at the top of the sheet already, and the portability line is above this
        # block: repeating either here was noise, in a different punctuation.
        return [
            head,
            "  nothing is set: the 128 bytes are a complete DX7 voice, and a DX7",
            "  plays it as programmed",
        ]
    return _amem_voice_lines(supplement, head, indent=2, width=VOICE_WIDTH)


def _labelled(label: str, text: str, width: int = REPORT_WIDTH) -> list[str]:
    """``label`` then ``text``, wrapped with the continuation under the text.

    The report is read in a terminal and in a diff: a line of 258 columns is a line
    nobody can follow, and the summary of what a dump holds is prose.
    """
    if not text:
        return [label.rstrip()]
    parts = textwrap.wrap(text, width=max(width - len(label), 20), break_long_words=False)
    return [label + parts[0]] + [" " * len(label) + part for part in parts[1:]]


def _note(label: str, text: str) -> list[str]:
    """A labelled note, wrapped so that a voice sheet never leaves its budget.

    A label that is longer than the column ("portability") widens the column for
    its own line, and the wrap follows: the sheet must stay inside 76 columns.
    """
    column = max(len(LABEL_COLUMN), len(label) + 1)
    wrapped = textwrap.wrap(text, width=VOICE_WIDTH - column, subsequent_indent="")
    pad = " " * column
    lines = [f"{pad}{wrapped[0]}" if not label else f"{label:<{column - 1}} {wrapped[0]}"]
    lines.extend(f"{pad}{part}" for part in wrapped[1:])
    return lines


def voice_notes(bundle: Bundle, voice, fks=None) -> list[str]:
    """What a reader has to know before reading the envelope table.

    ``fks`` is the fractional scaling record of this voice, when the dump holds
    one (``Bundle.fks_for``), so that the note about fractional scaling can say
    whether the curve is drawn below it.
    """
    alg = algorithms.by_number(voice.algorithm + 1)
    operators = {op["operator"]: op for op in voice.operators}
    sounding = sorted(
        (operators[op] for op in alg.carriers if operators[op]["output_level"]),
        key=lambda o: o["operator"],
    )
    has_sounding_carriers = taxonomy.behaviour(voice, alg) is not None
    # R4 alone says which release is slowest, not how long anything is heard
    lowest = min((o["eg_rate_4"] for o in sounding), default=None)
    slowest = [o for o in sounding if o["eg_rate_4"] == lowest]
    names = [f"OP{o['operator']}" for o in slowest]
    named = " and ".join(filter(None, [", ".join(names[:-1]), *names[-1:]]))
    if not has_sounding_carriers:
        volume = "no sounding carriers: all routed carriers have output level 0"
    elif len(sounding) == 1:
        volume = f"{named} is the only sounding carrier (R4 {lowest})"
    else:
        verb = "has" if len(slowest) == 1 else "share"
        volume = f"{named} {verb} the slowest release among the sounding carriers (lowest R4)"
    lines = _note("volume", volume)
    # a value outside the range the manual documents: the table above prints the
    # byte as it is, and this is the sentence that says it is a byte (_dx7.RANGES_)
    offenders = [
        f"OP{op['operator']} {field} {value}"
        for op in voice.operators
        for field, value, _ in dx7.out_of_range(op, "operator")
    ]
    offenders += [
        f"{field} {value}" for field, value, _ in dx7.out_of_range(voice, "voice")
    ]
    if offenders:
        lines.extend(
            _note(
                "range",
                "outside the range the manual documents: "
                + ", ".join(offenders)
                + " — the bytes are printed as they are",
            )
        )
    scaled = [
        f"OP{op} {operators[op]['osc_rate_scaling']}"
        for op in sorted(operators)
        if operators[op]["osc_rate_scaling"]
    ]
    if scaled:
        lines.extend(
            _note(
                "keyboard",
                "rate scaling " + ", ".join(scaled) + ". A scaled envelope runs "
                "faster in the treble and slower in the bass, so the rates above are "
                "not one time",
            )
        )
    if has_sounding_carriers and lowest <= SLOW_RELEASE:
        if len(slowest) == 1:
            op = slowest[0]
            what = (
                "after key up the level moves slowly from where it is towards "
                f"L4 {op['eg_level_4']} (sustain L3 {op['eg_level_3']})"
            )
        else:
            what = "after key up each level moves slowly from where it is towards its L4 (" + " · ".join(
                f"OP{o['operator']} L4 {o['eg_level_4']}, L3 {o['eg_level_3']}" for o in slowest
            ) + ")"
        lines.extend(_note("release", f"R4 {lowest} on {named} is slow: {what}"))
    supplement = bundle.supplement_for(voice)
    if supplement:
        params = supplement.params
        sources = [
            label
            for key, label in (
                ("mod_wheel_eg_bias", "mod wheel"),
                ("foot1_eg_bias", "foot controller 1"),
                ("foot2_eg_bias", "foot controller 2"),
                ("breath_eg_bias", "breath controller"),
                ("aftertouch_eg_bias", "after touch"),
                ("midi_eg_bias", "MIDI controller"),
            )
            if params.get(key)
        ]
        if sources:
            lines.extend(
                _note(
                    "EG bias",
                    ", ".join(sources) + " can offset the levels live: the table is "
                    "the rest position",
                )
            )
        if any(params.get(f"ams_op{i}", 0) > 3 for i in range(1, 7)):
            lines.extend(
                _note(
                    "DX7",
                    "amplitude modulation sensitivity above 3 is remapped on a DX7 "
                    "(0-7 on the DX7II, 0-3 on a DX7)",
                )
            )
        lost = [
            label
            for key, label in (
                ("pitch_eg_rate_scaling_depth", "pitch EG rate scaling depth"),
                ("pitch_eg_by_velocity", "pitch EG by velocity"),
            )
            if params.get(key)
        ]
        if lost:
            lines.extend(_note("DX7", "not in DX7 voice data: " + ", ".join(lost)))
        fractional = [op for op in range(1, 7) if params.get(f"scaling_mode_op{op}")]
        if fractional:
            if fks is not None:
                tail = "the curve is drawn below"
            elif bundle.fks_records:
                tail = "this dump carries fractional scaling data, not tied to a slot"
            else:
                tail = "the curve itself is not in this dump"
            lines.extend(
                _note(
                    "key scaling",
                    "OP" + " OP".join(str(op) for op in fractional) + " use "
                    "fractional scaling: the DX7II scales the level of those "
                    f"operators by keyboard band, a DX7 only scales normally ({tail})",
                )
            )
        lines.extend(_note("portability", supplement.portability().describe()))
    return lines


# --- one performance, drawn in terms of the algorithms of its voices --------

#: the 61 keys of the DX7II keyboard, C1 to C6 on its own front panel, which is
#: C2 to C7 in the MIDI note names this package prints (C4 = MIDI 60)
KEYBOARD_LOW = 36
KEYBOARD_HIGH = 96

#: notes at once by the voices' own key mode, ``(poly_mode, unison)``: its name,
#: then the capacity in Single, in Dual and on one side of a Split.  The *Key
#: Modes* table of the DX7II FD/D Owner's Manual; see
#: ``docs/instrument/polyphony.md``.
KEY_MODE_CAPACITY = {
    (0, 0): ("poly", 16, 8, 8),
    (1, 0): ("mono", 1, 1, 1),
    (0, 1): ("unison poly", 4, 2, 2),
    (1, 1): ("unison mono", 1, 1, 1),
}

#: the whole table by layout, for a sheet whose voices or supplements are absent
POLYPHONY = {
    0: "16 notes · 1 voice per note · 4 in unison poly",
    1: "8 notes · 2 voices per note · 2 in unison poly",
    2: "16 notes · 8 + 8, at most 8 per side · 2 + 2 in unison poly",
}


def polyphony_text(bundle: Bundle, perf, voice_a, voice_b) -> str:
    """What this performance can play, read from its voices' key modes.

    Without a voice or its supplement the mode is unknown, and the line falls
    back to the capacity of the layout.
    """
    modes = []
    for voice in (voice_a, voice_b)[: 2 if perf.layer_mode else 1]:
        supplement = None if voice is None else bundle.supplement_for(voice)
        key = None if supplement is None else (
            supplement.params["poly_mode"], supplement.params["unison"])
        if key not in KEY_MODE_CAPACITY:
            return POLYPHONY.get(perf.layer_mode, "?")
        modes.append(KEY_MODE_CAPACITY[key])

    def notes(count: int) -> str:
        return plural(count, "note")

    if perf.layer_mode == 0:
        name, count, _, _ = modes[0]
        return f"{notes(count)} · " + ("1 voice per note" if name == "poly" else name)
    a, b = modes
    if perf.layer_mode == 2:
        return f"{notes(a[3] + b[3])} · A {a[3]} ({a[0]}) + B {b[3]} ({b[0]})"
    if a == b:
        tail = "" if a[0] == "poly" else f" · {a[0]}"
        return f"{notes(a[2])} · 2 voices per note{tail}"
    return f"A {notes(a[2])} ({a[0]}) · B {notes(b[2])} ({b[0]})"


MODE_NOTES = {
    0: "one voice only",
    1: "voice A and voice B together on every key",
    2: "voice A below the split point, voice B from it up",
}

#: the source of the pan effect, from the PCED record (byte 22)
PAN_ASSIGN = ("LFO", "velocity", "key")

#: the five rows of the pan EG figure, and what they are
PAN_POSITION_LABELS = ("B 99", "75", "50", "25", "A  0")
PAN_LEVEL_LABELS = ("99", "75", "50", "25", " 0")

PERFORMANCE_WIDTH = 76

#: Every line of a sheet starts at this column: the labels end here, and so do the
#: figures — the keyboard strip, the pan EG, the algorithm diagrams — which are
#: indented to it.  One left margin for the whole sheet, fields and figures alike.
SHEET_INDENT = len(LABEL_COLUMN)


def _figure(lines: list[str]) -> list[str]:
    """The rows of a figure, moved to the margin the fields start at."""
    pad = " " * SHEET_INDENT
    return [pad + line if line.strip() else "" for line in lines]

#: the marks of the key rows: a black key is a block that sticks out above the
#: white keys, a white key is the line the black ones stand on, and every C
#: carries a tick so the octaves are countable
BLACK_KEY = "▄"  # not drawn by the current sheets
OCTAVE_TICK = "│"


def _side_by_side(
    left: str, right: str, gap: int = 4, align: str = "top"
) -> list[str]:
    """Two text blocks next to each other, aligned at the top or at the bottom.

    Bottom alignment is what the two algorithm diagrams use: the shorter block
    gets blank rows above, so that the two ``OUTPUT`` lines meet on one row — the
    output is the only thing the two voices share, while their tops are two
    different piles of operators (see ``docs/tool/performance-display.md`` §7.3).
    """
    columns = [block.splitlines() for block in (left, right)]
    width = max(len(line) for line in columns[0])
    height = max(len(column) for column in columns)
    rows = []
    for index in range(height):
        if align == "bottom":
            # each block ends on the last row: shift the short one down by padding
            offsets = [height - len(column) for column in columns]
        else:
            offsets = [0, 0]
        first = (
            columns[0][index - offsets[0]]
            if 0 <= index - offsets[0] < len(columns[0])
            else ""
        )
        second = (
            columns[1][index - offsets[1]]
            if 0 <= index - offsets[1] < len(columns[1])
            else ""
        )
        rows.append((first.ljust(width) + " " * gap + second).rstrip())
    return rows


def _keyboard_bounds(split, low=KEYBOARD_LOW, high=KEYBOARD_HIGH):
    """Keep the split visible without extending the strip beyond the MIDI range."""
    if split is not None and not low <= split <= high:
        low = max(0, min(split - 30, 127 - 60))
        high = low + 60
    return low, high


def keyboard_lines(zones, split=None, low=KEYBOARD_LOW, high=KEYBOARD_HIGH):
    """The keyboard as a band per voice, and the split where the bands divide.

    **The row is the legend.**  A performance in single mode plays voice A on every
    key, and the figure is one row called `A`; a dual plays both and the row is called
    `A+B`; a split has two rows, one per voice, with a step at the split point and a
    `│` through both.  So the mode is read from the **number of rows** and from their
    names, and no legend line is needed: a four-glyph vocabulary (`█` A only, `▒` B only,
    `▓` both, `·` nobody) would need one, and `·` could never be reached, because a
    performance gives every key an owner.

    The names of the C's are the scale, above the bands; the split is one vertical
    line and one sentence under it, so a boundary is said once instead of three times.
    """
    low, high = _keyboard_bounds(split, low, high)
    notes = list(range(low, high + 1))
    ticks = [(note - low, dx7.note_name(note)) for note in notes if note % 12 == 0]
    parts = {tag: keys for tag, keys in zones}

    if split is None:
        rows = [strip_rows.Row("A+B" if len(zones) > 1 else "A", ["█"] * len(notes))]
        marked, caption = None, ""
    else:
        rows = [
            strip_rows.Row("A", ["█" if note in parts.get("a", ()) else "" for note in notes]),
            strip_rows.Row("B", ["█" if note in parts.get("b", ()) else "" for note in notes]),
        ]
        marked, caption = split - low, f"▲ split at {dx7.note_name(split)}"
    return strip_rows.categorical(rows, ticks=ticks, marker=marked,
                                  marker_caption=caption, label_width=4).splitlines()


def performance_zones(perf):
    """Which keys each voice of a performance plays, as voice tags.

    ``a`` = voice A only, ``b`` = voice B only; a key played by both voices
    appears under both tags, which is what ``keyboard_zones`` turns into ``▓``.
    """
    if perf.layer_mode == 0:
        return [("a", range(0, 128))], None
    if perf.layer_mode == 2:
        point = perf.split_point
        return [("a", range(0, point)), ("b", range(point, 128))], point
    return [("a", range(0, 128)), ("b", range(0, 128))], None


def _short_feedback(alg, label: bool = True) -> str:
    """The feedback of an algorithm in a few words (algorithms 4 and 6 differ).

    ``label=False`` is for the line that already says ``feedback``: there the word
    twice would read ``feedback   feedback OP4 → OP6``.
    """
    source, target = alg.feedback.source, alg.feedback.target
    if source == target:
        return f"OP{source} on itself"
    return f"feedback OP{source} → OP{target}" if label else f"OP{source} → OP{target}"


def sliders_text(perf) -> str:
    """What the two Continuous Sliders are assigned to (PCED bytes 17-19).

    Each slider moves one of the 105 FM voice parameters of
    ``dx7.CS_PARAMETERS``, on voice A, on voice B or on both (byte 19 holds one
    bit per slider per voice).  The code is printed next to the name so the byte
    can still be checked.  In ``single`` mode voice B is silent, so the line says
    ``on A`` and the voice-B bits, when they are set, belong to the ``stored``
    line.  See ``docs/tool/performance-display.md`` §6.3.
    """
    if not perf.continuous_slider_assign and not (
        perf.continuous_slider_1 or perf.continuous_slider_2
    ):
        return "neither slider is assigned"
    parts = []
    for item in dx7.slider_assignments(perf):
        voices = "+".join(item.active) or "no voice"
        parts.append(
            f"CS{item.number} {dx7.cs_parameter_name(item.code)} ({item.code}) "
            f"on {voices}"
        )
    return " · ".join(parts)


def slider_transfer_rows(perf) -> list[tuple[str, str]]:
    """Source slider evidence for export/recipe registers, not a target customisation.

    Unknown mappings are not confirmed target losses. Only a known parameter with
    a mode-active assignment is described as an effect the voice export omits.
    """
    rows = []
    stored = []
    source = []
    has_active_effect = False
    unknown_bits = perf.continuous_slider_assign & ~0x0F
    if unknown_bits:
        rows.append(("sliders", "Some stored slider routing is unknown; its effect cannot be verified."))
    for item in dx7.slider_assignments(perf):
        if item.code == 0 and not item.stored:
            continue
        label = f"CS{item.number}"
        parameter = dx7.cs_parameter_name(item.code)
        source.append(
            f"{label} code {item.code} ({parameter}), "
            f"stored assignment {'+'.join(item.stored) or 'none'}"
        )
        if item.code == 0:
            detail = "has no programmed effect."
        elif not item.stored:
            detail = f"is not assigned to a voice; {parameter} is stored but inactive."
        elif not item.active:
            detail = "does not affect this single performance."
        elif not 1 <= item.code <= len(dx7.CS_PARAMETERS):
            detail = "has an unknown parameter; its effect is unknown."
        else:
            voices = "voices A and B" if len(item.active) == 2 else f"voice {item.active[0]}"
            detail = f"changes {parameter} on {voices}."
            has_active_effect = True
        rows.append((label, detail))
        if item.inactive:
            also = "also " if item.active else ""
            stored.append((
                "stored",
                f"{label} is {also}assigned to B, which does not play in single mode.",
            ))
    if has_active_effect:
        rows.append((
            "sliders",
            "Loading the exported voice does not restore these slider controls. "
            "Their setup in software has not yet been verified.",
        ))
    rows.extend(stored)
    if unknown_bits:
        source.append(
            f"assignment mask {perf.continuous_slider_assign} has unknown bits "
            f"0x{unknown_bits:02X}; routing for these bits is unknown; transfer unverified"
        )
    if source:
        rows.append(("source", "; ".join(source)))
    return rows


def stored_text(perf) -> str:
    """The bytes the record keeps but this key mode does not use.

    Those fields are printed only where they do something -- the dual detune
    outside dual, the split point outside split, the note shift of voice B in
    single, the pan control assign while its range is 0, and the voice-B halves
    of the micro tuning and slider assignments.  They are still in the record, so
    when one of them is not at its factory default the sheet says so instead of
    hiding it; when everything is at the default the line is skipped, which is the
    common case.  See
    ``docs/tool/performance-display.md`` §6.2.
    """
    parts = []
    # the Owner's Manual contradicts itself on a split: the panel offers the
    # setting in dual only (p. 30), the text says dual and split (p. 32)
    unresolved = []
    if perf.layer_mode == 2 and perf.dual_detune:
        unresolved.append(
            f"dual detune {perf.dual_detune}: unresolved in split (manual pp. 30 and 32 disagree)"
        )
    if perf.layer_mode == 0 and perf.dual_detune:
        parts.append(f"dual detune {perf.dual_detune}")
    if perf.layer_mode != 2 and perf.split_point != 60:
        parts.append(f"split point {dx7.note_name(perf.split_point)}")
    if perf.layer_mode == 0 and perf.note_shift_b != 24:
        parts.append(f"note shift B {perf.note_shift_b - 24:+d}")
    if perf.pan_control_range == 0 and perf.pan_control_assign:
        parts.append(f"pan control assign {dx7.PAN_ASSIGN[perf.pan_control_assign]}")
    if perf.layer_mode == 0 and perf.microtuning_switch & 2:
        parts.append("micro tuning switch voice B")
    if perf.layer_mode == 0 and perf.continuous_slider_assign & 0b1010:
        parts.append("CS assign voice B")
    if parts:
        unresolved.append("inactive here: " + " · ".join(parts))
    return " · ".join(unresolved)


def display_lines(perf) -> list[str]:
    """The typographic identity line of one performance sheet.

    A performance of the edit buffer has no slot number and the heading leaves it out
    (`dx7.performance_heading`), as the sheet of a single voice does.
    """
    return [dx7.performance_heading(perf)]


def render_performance(
    bundle: Bundle, perf, velocity: int | None = None, *, show_defaults: bool = False
) -> str:
    """One performance as a sheet: its layers, controls, and algorithm diagrams."""
    voice_a = bundle.voice_at(perf.voice_a + 1)
    voice_b = bundle.voice_at(perf.voice_b + 1)
    alg_a = algorithms.by_number(voice_a.algorithm + 1) if voice_a else None
    alg_b = algorithms.by_number(voice_b.algorithm + 1) if voice_b else None

    lines = display_lines(perf)
    if perf.layer_mode == 0:
        sound = "single · Voice A across the keyboard"
    elif perf.layer_mode == 1:
        sound = "dual · Voice A and Voice B together across the keyboard"
    else:
        split = dx7.note_name(perf.split_point)
        sound = f"split at {split} · Voice A below · Voice B from {split} up"
    lines.extend(_note("LAYOUT", sound))

    def guess_for(voice, alg):
        if voice is None or alg is None:
            return None
        return taxonomy.imitate(
            voice, alg, voice.name, supplement=bundle.supplement_for(voice)
        )

    guess_a = guess_for(voice_a, alg_a)
    guess_b = guess_for(voice_b, alg_b)

    if perf.layer_mode == 0:
        lines.extend(
            _note("SOUND", guess_a.label)
            if guess_a
            else _note("SOUND", "no family: this voice is not in the dump")
        )
        lines.extend(
            _note("BEHAVIOUR", guess_a.behaviour_phrase()) if guess_a else []
        )
    else:
        lines.extend(
            _note("SOUND A", guess_a.label)
            if guess_a
            else _note("SOUND A", "no family: this voice is not in the dump")
        )
        lines.extend(
            _note("SOUND B", guess_b.label)
            if guess_b
            else _note("SOUND B", "no family: this voice is not in the dump")
        )
        if guess_a:
            lines.extend(_note("BEHAVIOUR", "A: " + guess_a.behaviour_phrase(width=62)))
        if guess_b:
            lines.extend(_note("", "B: " + guess_b.behaviour_phrase(width=62)))

    def voice_row(tag, slot, voice, alg):
        if voice is None:
            return f"voice {tag}    {slot:>2} (no such voice slot in this dump)"
        return (
            f"voice {tag}    {slot:>2} {voice.name:<20} "
            f"algorithm {alg.number:>2}  {_short_feedback(alg)}"
        )

    lines.append("")
    lines.append(voice_row("A", perf.voice_a + 1, voice_a, alg_a))
    responses = (
        _voice_response_lines(bundle, voice_a, "A", all_controllers=False, grouped=True)
        if voice_a
        else []
    )
    timing_a = None
    if voice_a and alg_a:
        operators_a, runs_a, hold_a = _voice_timing(
            voice_a, 48 if perf.layer_mode == 2 else 60, velocity
        )
        timing_a = (
            "timing A",
            {op["operator"]: run for op, run in zip(operators_a, runs_a)},
        )
    timing_groups = []
    if timing_a:
        timing_groups.append((
            "A", dx7.note_name(48 if perf.layer_mode == 2 else 60),
            {number: timing_a[1][number] for number in alg_a.carriers},
        ))
    if perf.layer_mode == 0:
        silent = ""
        if perf.voice_b and voice_b is not None:
            silent = (
                f" (slot {perf.voice_b + 1} \"{voice_b.name}\" is silent in single mode)"
            )
        lines.append(f"voice B    not used{silent}")
    else:
        lines.append(voice_row("B", perf.voice_b + 1, voice_b, alg_b))
        if voice_b and alg_b:
            note, label = (72, "C5") if perf.layer_mode == 2 else (60, "C4")
            response_b = _voice_response_lines(
                bundle, voice_b, "B", all_controllers=False, grouped=True
            )
            if responses and response_b:
                responses.append("")
            responses.extend(response_b)
            operators_b, runs_b, _ = _voice_timing(voice_b, note, velocity)
            timing_groups.append((
                "B", label,
                {op["operator"]: run for op, run in zip(operators_b, runs_b)
                 if op["operator"] in alg_b.carriers},
            ))
    if responses:
        lines.extend(["", "MIDI response", *responses])
    if timing_groups:
        lines.append("")
        lines.extend(
            _note(
                "timing",
                # the key-up convention, as the voice sheet states it: each voice's
                # note ends one second after its own slowest carrier settles
                "each voice's key comes up one second after its slowest carrier "
                "reaches its sustain level; "
                + (
                    "programmed levels only, live velocity/controller offsets not applied"
                    if velocity is None
                    else f"velocity {velocity}, key-velocity offset applied, controller "
                    "bias not applied"
                ),
            )
        )
        lines.extend(_carrier_timelines(timing_groups))

    lines.append("")
    defaults = dx7.decode_performance(dx7.INIT_PERFORMANCE)
    settings = []
    if perf.layer_mode == 1 and (show_defaults or perf.dual_detune != defaults.dual_detune):
        settings.append(f"detune {perf.dual_detune}")
    if show_defaults or perf.volume_balance != defaults.volume_balance:
        settings.append(f"balance {perf.volume_balance - 50:+d}")
    if perf.layer_mode == 2:
        settings.append(f"split {dx7.note_name(perf.split_point)}")
    if (show_defaults or perf.note_shift_a != defaults.note_shift_a
            or (perf.layer_mode and perf.note_shift_b != defaults.note_shift_b)):
        shift = f"{perf.note_shift_a - 24:+d}"
        if perf.layer_mode:
            shift += f"/{perf.note_shift_b - 24:+d}"
        settings.append(f"shift {shift}")
    if settings:
        lines.extend(_note("settings", " · ".join(settings)))
    # a slider code outside the 105 the manual lists, a detune outside its 0-7:
    # the sheet names it, and the numbers above stay the bytes (_dx7.RANGES_)
    offenders = [
        f"{field} {value} (the range is {low}-{high})"
        for field, value, (low, high) in dx7.out_of_range(perf, "performance")
    ]
    if offenders:
        lines.extend(_note("range", "outside the range the manual documents: " + ", ".join(offenders)))
    stored = stored_text(perf)
    if stored:
        lines.extend(_note("stored", stored))
    if show_defaults or perf.total_volume != defaults.total_volume:
        lines.append(f"volume     total {perf.total_volume}")
    lines.extend(_note("sliders", sliders_text(perf)))
    switches = []
    if show_defaults or perf.eg_forced_damping != defaults.eg_forced_damping:
        switches.append(
            "EG forced damping on (a stolen voice retriggers its envelope)"
            if perf.eg_forced_damping else "EG forced damping off"
        )
    if show_defaults or perf.sustain_foot_switch != defaults.sustain_foot_switch:
        switches.append(f"sustain foot switch {_voices_tag(perf.sustain_foot_switch)}")
    if show_defaults:
        lines.extend(_note("switches", switches_text(perf)))
    else:
        if perf.soft_pedal_range != defaults.soft_pedal_range:
            switches.append(f"soft pedal range {perf.soft_pedal_range}")
        if switches:
            lines.extend(_note("switches", " · ".join(switches)))
    if not show_defaults and (perf.foot_switch_assign != defaults.foot_switch_assign
            or perf.foot_switch != defaults.foot_switch):
        lines.extend(_note("foot switch", f"{dx7.FOOT_SWITCH_ASSIGN[perf.foot_switch_assign]} {_voices_tag(perf.foot_switch)}"))
    lines.extend(_note("polyphony", polyphony_text(bundle, perf, voice_a, voice_b)))
    lines.append(f"pan        {pan_line(perf)}")
    lines.extend(tuning_lines(perf, in_file=bundle.has_micro_tuning(perf.microtuning_table)))
    lines.extend(tuning_figure(perf))
    depths = [unison_detune(bundle, perf, voice_a)]
    if perf.layer_mode:
        depths.append(unison_detune(bundle, perf, voice_b))
    if any(depths):
        shown = " · ".join(
            ["A " + str(depths[0])] + (["B " + str(depths[1])] if perf.layer_mode else [])
        )
        lines.append(
            f"unison     {shown} (unison detune depth, needs a unison key mode)"
        )

    zones, split = performance_zones(perf)
    low, high = _keyboard_bounds(split)
    strip = keyboard_lines(zones, split, low, high)
    lines.append("")
    lines.append(
        f"keys       {high - low + 1} keys, {dx7.note_name(low)} to {dx7.note_name(high)}, "
        "one column per semitone"
    )
    lines.extend(_figure(strip))
    pan_eg = pan_eg_lines(
        perf, hold=hold_a if voice_a is not None else None, show_stored=show_defaults
    )
    if pan_eg:
        # the first row is a labelled line (`pan EG     levels ...`, or the flat case,
        # which is all there is), the rest is the plot, which is a figure
        lines.append("")
        lines.extend(pan_eg[:1])
        if perf.layer_mode == 0 and perf.pan_mode != 0:
            # Stored prose already has the sheet's value-column indentation.
            lines.extend(pan_eg[1:])
        else:
            lines.extend(_figure(pan_eg[1:]))
    lines.append("")

    # the diagrams are the last thing of the sheet: the labels of what they draw go
    # up into an `algorithms` line, so that the figures stand alone under it
    if perf.layer_mode == 0:
        summary = f"A {alg_a.label}"
        extra = ""
        diagrams = [f"A · {voice_a.name} · algorithm {alg_a.number}",
                    *algorithms.render_diagram(alg_a).splitlines()]
    else:
        summary = f"A {alg_a.label}"
        extra = ""
        second = f"B {alg_b.label}"
        joined = f"{summary} + {second}"
        if len(joined) <= PERFORMANCE_WIDTH - SHEET_INDENT:
            summary = joined
        else:
            # one voice per line: a phrase cut in half by the wrap reads worse
            extra = second
        header_a = f"A · {voice_a.name} · algorithm {alg_a.number}"
        header_b = f"B · {voice_b.name} · algorithm {alg_b.number}"
        left = algorithms.render_diagram(alg_a).splitlines()
        right = algorithms.render_diagram(alg_b).splitlines()
        width = max(len(line) for line in left)
        other = max(len(line) for line in right)
        # one algorithm in both voices: the line above already says it, and a second
        # copy of the same drawing ten rows high says it again
        if alg_a.number == alg_b.number and left == right:
            diagrams = [f"A+B · algorithm {alg_a.number}", *left]
        elif width + 4 + other <= PERFORMANCE_WIDTH - SHEET_INDENT:
            label_a = header_a if len(header_a) < width + 4 else "A"
            room_b = PERFORMANCE_WIDTH - SHEET_INDENT - width - 4
            label_b = header_b if len(header_b) <= room_b else "B"
            diagrams = [f"{label_a:<{width + 4}}{label_b}"]
            diagrams.extend(_side_by_side(
                "\n".join(left), "\n".join(right), align="bottom"
            ))
        else:
            # two wide algorithms (six carriers, say) do not stand side by side:
            # one under the other, and each one named, or the reader cannot tell
            # which is voice A
            diagrams = [header_a, *left, "", header_b, *right]
        if alg_a.number == alg_b.number and voice_a and voice_b:
            different = sum(1 for x, y in zip(voice_a.raw, voice_b.raw) if x != y)
            if different:
                # short, because the line carries the 11 columns of the margin:
                # `both voices use algorithm 32: 128 of 128 voice bytes differ`
                extra = (
                    f"both voices use algorithm {alg_a.number}: "
                    f"{different} of 128 voice bytes differ"
                )
            else:
                extra = (
                    f"both voices use algorithm {alg_a.number} and are "
                    "identical: one voice, twice"
                )
    lines.extend(_note("algorithms", summary))
    if extra:
        lines.append(" " * SHEET_INDENT + extra)
    lines.append("")
    lines.extend(_figure(diagrams))
    return "\n".join(lines)

def pan_line(perf) -> str:
    """The stereo placement of a performance, in one line.

    Pan mode 0 combines the two voices and moves the mix; modes 1-3 keep the two
    voices separated and move their levels, and they only work in dual and split
    (DX7II FD/D Owner's Manual, *Basic Pan Function*, p. 36; see
    ``docs/instrument/panning.md``).  Which level moves is the manual's table, read
    from the text layer's own coordinates: mode 1 moves both, mode 2 controls only A,
    mode 3 controls only B. OFF refers to control, not a mute.
    """
    mode = dx7.PAN_MODES[perf.pan_mode]
    if perf.layer_mode == 0 and perf.pan_mode:
        where = "no effect in single mode"
    elif perf.pan_mode == 0:
        where = "voices combined, moves the mix"
    elif perf.pan_mode == 1:
        where = "separated, moves both levels"
    elif perf.pan_mode == 2:
        where = "separated, controls A level only"
    else:
        where = "separated, controls B level only"
    control = (
        f"control {PAN_ASSIGN[perf.pan_control_assign]} range {perf.pan_control_range}"
        if perf.pan_control_range
        else "control off"
    )
    return f"{mode} · {where} · {control}"


def pan_is_active(perf) -> bool:
    """True when the pan does something: it moves the mix or separates the voices.

    In single mode the separated modes have no effect, and a flat centred pan EG
    with no control range leaves the mix where it is.
    """
    if perf.pan_mode == 0:
        return bool(perf.pan_control_range) or set(perf.pan_eg_levels) != {50}
    return perf.layer_mode != 0


def pan_eg_moves(perf) -> bool:
    """True when the pan EG is not flat (nothing to draw when it is)."""
    return len(set(perf.pan_eg_levels)) > 1


def pan_eg_lines(
    perf, width: int = 56, hold: float | None = None, *, show_stored: bool = False
) -> list[str]:
    """The pan EG as a curve: output A to output B against time.

    The position is a value that exists between two instants — 0 is output A, 99 is
    output B — so the figure is a ``curve`` and not a strip: `●` marks on rows of
    characters would be the wrong kind of drawing, not only the wrong style.  The first
    line of the answer is the labelled line with the levels and the rates; the rest is
    the figure.
    """
    if perf.layer_mode == 0 and perf.pan_mode != 0:
        lines = _note("pan EG", f"inactive in single mode (pan mode {perf.pan_mode})")
        if show_stored:
            levels = "/".join(str(value) for value in perf.pan_eg_levels)
            rates = "/".join(str(value) for value in perf.pan_eg_rates)
            lines.extend(_note("", f"stored levels {levels} · rates {rates}"))
        return lines
    if not pan_eg_moves(perf):
        levels = "/".join(str(value) for value in perf.pan_eg_levels)
        if perf.pan_mode:
            return [f"{'level EG':<11}flat: levels {levels} (constant level)"]
        where = "the centre" if perf.pan_eg_levels[0] == 50 else "off centre"
        return [f"{'pan EG':<11}flat: levels {levels}, {where} (nothing moves)"]
    if perf.pan_mode != 0:
        return _level_eg_lines(perf, width, hold)
    levels, rates = perf.pan_eg_levels, perf.pan_eg_rates
    head = (
        f"{'pan EG':<11}levels "
        + "/".join(str(value) for value in levels)
        + " · rates "
        + "/".join(str(rate) for rate in rates)
        + " · outputs 0 = A, 99 = B"
    )
    values, knots = _eg_values(levels, rates, width, hold)
    return [head] + _eg_curve(values, {0: "A  0", 50: "  50", 99: "B 99"}, width,
                              knots=knots)


def _level_eg_lines(perf, width: int = 56, hold: float | None = None) -> list[str]:
    """Pan EG in modes 1-3: the same four levels, but a level, not a position."""
    levels, rates = perf.pan_eg_levels, perf.pan_eg_rates
    head = (
        f"{'level EG':<11}levels "
        + "/".join(str(value) for value in levels)
        + " · rates "
        + "/".join(str(rate) for rate in rates)
        + " · level of the voices"
    )
    values, knots = _eg_values(levels, rates, width, hold)
    return [head] + _eg_curve(values, {0: "  0", 50: " 50", 99: " 99"}, width,
                              knots=knots)


def _eg_track(levels, rates, hold: float | None = None) -> list[tuple[float, float]]:
    """The pan EG as knots of ``(seconds, position)``, with the key-up honoured.

    The pan EG walks a **position** — 0 is output A, 99 output B — so a stage lasts its
    distance divided by the speed of its rate, the same table the operator envelopes
    use.  It also has the same structure: R1, R2, R3 while the key is down, then R4
    from **wherever the level is** when the key comes up.  A width proportional to
    `99 - rate` would draw a straight line where the instrument has an exponential:
    the order of the stages would be right and their
    proportions were a drawing.
    """
    def span(from_level: float, to_level: float, rate: int) -> float:
        distance = abs(to_level - from_level) / 99 * envelope.TOP
        speed = envelope.speed(rate, 0)
        return distance / speed if distance and speed else 0.0

    # the first stage has nowhere to go: the EG starts at L1, which is what the sheet
    # has always drawn, and the instrument's own start is not captured in a dump
    knots = [(0.0, float(levels[0]))]
    at, level = 0.0, float(levels[0])
    for index in range(3):
        target = float(levels[index])
        length = span(level, target, rates[index])
        if hold is not None and at + length > hold:
            share = (hold - at) / length if length else 1.0
            level, at = level + (target - level) * share, hold
            knots.append((at, level))
            break
        at, level = at + length, target
        knots.append((at, level))
    else:
        if hold is not None and at < hold:
            at = hold
            knots.append((at, level))
    knots.append((at + span(level, float(levels[3]), rates[3]), float(levels[3])))
    return knots


def _eg_at(knots: list[tuple[float, float]], at: float) -> float:
    """Where the pan is at ``at`` seconds: linear between two knots, held outside."""
    if at <= knots[0][0]:
        return knots[0][1]
    for (start, level), (stop, following) in zip(knots, knots[1:]):
        if at <= stop:
            share = (at - start) / (stop - start) if stop > start else 1.0
            return level + (following - level) * share
    return knots[-1][1]


def _eg_values(levels, rates, width: int, hold: float | None = None):
    """The four levels walked over the model's time, and the knots it took.

    ``hold`` is the key-up the sheet already computed for the operators: the pan EG
    runs on the same key, so the two figures of a performance show one instant.
    """
    knots = _eg_track(levels, rates, hold)
    end = knots[-1][0]
    values = [
        _eg_at(knots, end * index / (width - 1)) if end else knots[0][1]
        for index in range(width)
    ]
    return values, knots


def _eg_curve(values: list[float], words: dict[int, str], width: int,
              height: int = 6, knots: list[tuple[float, float]] | None = None) -> list[str]:
    """One value over time, in braille, with the words of its vertical axis.

    ``knots`` are the instants of the stages: they give the column of the key-up — the
    instant the release starts, which is the penultimate knot — and the two times under
    the axis, so a reader knows how long the movement lasts and where it changes
    direction.  The old figure had neither, and its horizontal axis was not a time at
    all.
    """
    y = curve.Axis(0.0, 99.0)
    x = curve.Axis(0.0, float(len(values) - 1))
    grid = curve.Grid(width, height, BRAILLE)
    grid.draw(curve.Series(points=[(float(index), value)
                                   for index, value in enumerate(values)]), x, y)
    rows = curve.body_rows(grid, [99.0, 50.0, 0.0], y, label_width=4, words=words)
    end = knots[-1][0] if knots else 0.0
    key_up = knots[-2][0] if knots and len(knots) > 1 else None
    key_column = round(key_up / end * (width - 1)) if key_up and end else None
    rows.append(
        curve.axis_row(grid, x, marks={key_column: "┴"} if key_column else None, lead=4)
    )
    if end:
        marks, tail = [(0, "0")], envelope.format_time(end)
        word = f"↓ key up {envelope.format_time(key_up)}"
        tail_start = max(0, width - len(tail))
        if key_column is not None and 0 < key_column and key_column + len(word) < tail_start:
            marks.append((key_column, word))
        marks.append((tail_start, tail))
        rows.append(curve.words_row(marks, width, lead=5))
        if not any(label == word for _, label in marks):
            at = max(0, min(key_column or 0, width - len(word)))
            rows.append(curve.words_row([(at, word)], width, lead=5))
    return [row.rstrip() for row in rows]


def _voices_tag(mask: int) -> str:
    """Which voices a two bit mask selects: ``A+B``, ``B``, ``none``."""
    chosen = [tag for bit, tag in enumerate(("A", "B")) if mask & (1 << bit)]
    return "+".join(chosen) if chosen else "none"


def switches_text(perf) -> str:
    """Every switch the performance record holds, in one sentence."""
    damping = (
        "EG forced damping on (a stolen voice retriggers its envelope)"
        if perf.eg_forced_damping
        else "EG forced damping off"
    )
    assign = dx7.FOOT_SWITCH_ASSIGN[perf.foot_switch_assign]
    return (
        f"{damping} · sustain foot switch {_voices_tag(perf.sustain_foot_switch)} · "
        f"foot switch {assign} {_voices_tag(perf.foot_switch)} · "
        f"soft pedal range {perf.soft_pedal_range}"
    )


FULL_RULE = "═" * PERFORMANCE_WIDTH


def _full_wrapped(label: str, text: str, column: int = 12, hang: int = 0) -> list[str]:
    """A labelled paragraph of the ``--full`` sheet, inside 76 columns.

    ``hang`` indents the continuation past the start of the text: a bulleted entry
    wraps under its own words and not under the bullet.
    """
    if not text:
        return []
    pad = " " * (column + hang)
    parts = textwrap.wrap(text, width=PERFORMANCE_WIDTH - column - hang)
    lines = [f"{label:<{column}}{parts[0]}"]
    lines.extend(f"{pad}{part}" for part in parts[1:])
    return lines


def algorithm_detail(alg) -> list[str]:
    """What the algorithm reference says about it, in the sheet's own wording."""
    head = f"── algorithm {alg.number} · {alg.label}"
    parts = textwrap.wrap(head, width=PERFORMANCE_WIDTH)
    lines = [parts[0]] + ["   " + part for part in parts[1:]]
    lines.extend(_full_wrapped("sound", alg.character))
    for index, entry in enumerate(alg.typical):
        # the label once, then its entries: four lines starting with `typical`
        # read like four paragraphs
        lines.extend(
            _full_wrapped("typical" if index == 0 else "", f"· {entry}", hang=2)
        )
    lines.extend(_full_wrapped("program", alg.programming))
    lines.extend(_full_wrapped("DX7II", alg.note))
    lines.extend(_full_wrapped("formula", alg.formula()))
    lines.extend(_full_wrapped("chains", alg.structure().replace(" | ", ", ")))
    return lines


def render_performance_full(bundle: Bundle, perf, velocity: int | None = None,
                            per_voice: bool = False, *, voice_appendices: bool = True) -> str:
    """The performance sheet, then everything the sheet has no room for.

    The base sheet is what a performance *is* -- its own 51 byte record.  This
    adds the layer underneath, which belongs to the voices it points at: for each
    of them the envelope table, the notes about it and its DX7II-only parameters
    (whether the foot controllers, the breath or the after touch move anything),
    and then, once, the reference of every algorithm in play.
    """
    lines = [render_performance(bundle, perf, velocity, show_defaults=True), ""]
    algorithms_seen = []
    fks_records: list[tuple[str, object]] = []
    fks_flags: dict[str, dict[int, bool]] = {}
    for tag, index in zip(("A", "B"), (perf.voice_a, perf.voice_b)):
        if perf.layer_mode == 0 and tag == "B":
            continue
        voice = bundle.voice_at(index + 1)
        if voice is None:
            continue
        alg = algorithms.by_number(voice.algorithm + 1)
        fks = bundle.fks_for(voice.global_slot, part=0 if tag == "A" else 1)
        if voice_appendices:
            lines.extend([FULL_RULE, f"VOICE {tag} · slot {voice.global_slot} · {voice.name}",
                          FULL_RULE, ""])
            lines.extend(voice_envelope(bundle, voice, fks=fks))
        supplement = bundle.supplement_for(voice)
        if voice_appendices and supplement is not None and not supplement.is_init:
            lines.append("")
            lines.extend(
                _amem_voice_lines(
                    supplement,
                    f"voice {voice.global_slot} · DX7II only",
                    indent=0,
                    width=PERFORMANCE_WIDTH,
                )
            )
        if fks is not None:
            fks_records.append((tag, fks))
            supplement = bundle.supplement_for(voice)
            if supplement is not None:
                fks_flags[tag] = {
                    op: bool(supplement.params.get(f"scaling_mode_op{op}", 0))
                    for op in dx7.FKS_OPERATORS
                }
        lines.append("")
        if alg.number not in algorithms_seen:
            algorithms_seen.append(alg.number)
    if fks_records:
        # one figure for the two voices: a performance is the relation between them,
        # and `--per-voice` puts the panels back one per voice
        lines.append("")
        lines.extend(fks_figure(fks_records, split=perf.split_point
                                if perf.layer_mode == 2 else None,
                                flags=fks_flags or None, per_voice=per_voice))
        lines.append("")
    if voice_appendices:
        lines.extend([FULL_RULE, "ALGORITHMS AT PLAY", FULL_RULE])
        for number in algorithms_seen:
            lines.append("")
            lines.extend(algorithm_detail(algorithms.by_number(number)))
    return "\n".join(lines) if voice_appendices else "\n".join(lines).rstrip()


def tuning_text(perf, in_a_dump: bool = True, applied: bool = True, in_file: bool = False) -> str:
    """The alternate intonation a performance selects.

    Equal temperament - the DX7II default, and what most performances use - is stated
    rather than implied.  ``applied`` is the one thing that is *not* a property of the
    preset: the root and the voices belong to a performance that wrote them, so a
    reference row for a preset no performance selects stops at its name.
    """
    if perf.microtuning_table == 0:
        return f"{dx7.microtuning_name(0, in_a_dump, in_file)} (the DX7II default)"
    stored = dx7.microtuning_name(perf.microtuning_table, in_a_dump, in_file)
    if not applied:
        return stored
    root = dx7.note_name(60 + perf.microtuning_key).replace("4", "", 1)
    if not perf.microtuning_active:
        # The switch, not the table, decides what is heard: the manual is explicit
        # that with Micro Tuning off the instrument is at equal temperament, so the
        # sheet names the stored table and says that nobody hears it.
        return f"{stored} · root {root} · off (equal temperament in effect)"
    voices = [f"voice {tag}" for tag in perf.microtuning_voices]
    return f"{stored} · root {root} · {' + '.join(voices)}"


#: the widest deviation a preset asks for: a quarter tone, by definition
MICRO_TUNING_LIMIT = 50.0
#: the ladder the vertical axis snaps to: ten, twenty, thirty, forty, fifty
MICRO_TUNING_LADDER = 10.0


def tuning_summary(perf, in_a_dump: bool = True, applied: bool = True, in_file: bool = False) -> str:
    """The intonation of a performance in one unwrapped line, without the label.

    The sheet wraps it into its label column (`tuning_lines`); the one line per
    intonation of `dxconvey -q tuning` is this, and it is the same sentence,
    so the two cannot say different things.
    """
    text = tuning_text(perf, in_a_dump, applied, in_file)
    if (
        perf.microtuning_active
        and perf.microtuning_table < dx7.USER_MICRO_TUNINGS[0]
        and dx7.microtuning_deviation(perf.microtuning_table, perf.microtuning_key)
        is None
    ):
        text += " · not published"
    return text


def tuning_lines(perf, in_a_dump: bool = True, applied: bool = True, in_file: bool = False) -> list[str]:
    """The labelled ``tuning`` line: the intonation, and whether it can be drawn."""
    return _note("tuning", tuning_summary(perf, in_a_dump, applied, in_file))


def tuning_index(perf, in_a_dump: bool = True, in_file: bool = False) -> str:
    """The intonation of a performance as an index column, not as a sentence.

    The sheet says whether the cents exist (``tuning_summary`` appends *not
    published*); an index read at a glance cannot repeat that on every tuned
    line, so it names the table, the root and the voices, and leaves the limit
    to the sheet.  Equal temperament never arrives here: the index lists only the
    performances that depart from it.
    """
    name = dx7.microtuning_name(perf.microtuning_table, in_a_dump, in_file)
    tags = perf.microtuning_voices
    applied = f"voice{'s' if len(tags) == 2 else ''} {'+'.join(tags)}" if tags else "no voice"
    root = dx7.note_name(60 + perf.microtuning_key).replace("4", "", 1)
    return f"{name} · root {root} · {applied}"


def tuning_figure(perf, legend: bool = True) -> list[str]:
    """How far each note of the octave sits from equal temperament.

    The cent values are Yamaha's own and exist only for the presets the TX802
    owner's manual tabulates (see ``dx7.MICRO_TUNING_CENTS``); for the presets it
    names but does not tabulate, and for the user memories, the sheet says so
    instead of drawing something invented.
    """
    if not perf.microtuning_active:
        return []
    deviant = dx7.microtuning_deviation(perf.microtuning_table, perf.microtuning_key)
    if deviant is None:
        return []
    return microtuning_figure(deviant, legend=legend)


def microtuning_figure(deviant, legend: bool = True) -> list[str]:
    """The twelve deviations of one octave as a strip: up for sharp, down for flat.

    The sign is **spatial**: a note that is flat hangs under the zero line and one
    that is sharp stands above it, so the drawing says which way a note goes without
    a glyph to interpret.  The axis is **adaptive** — it snaps to the next ten and
    stops at the widest deviation a preset asks for (a quarter tone) — because a fixed
    ±50 would flatten Werckmeister, the case where «how far from equal» is the whole
    point; the limit is written on the axis, and the integer cents under the notes are
    the measure, so two figures with different limits cannot be confused.
    """
    limit = min(MICRO_TUNING_LIMIT,
                math.ceil(max(abs(value) for value in deviant) / MICRO_TUNING_LADDER)
                * MICRO_TUNING_LADDER)
    lines = (
        _note(
            "",
            "cents off equal temperament · up sharper, down flatter · the axis is "
            f"±{limit:g} · no preset asks for more than {MICRO_TUNING_LIMIT:g} (a "
            "quarter tone) · Yamaha TX802 manual, theoretical values",
        )
        if legend
        else []
    )
    lines.extend(
        strip_rows.diverging(
            list(deviant),
            labels=[dx7.note_name(60 + index).replace("4", "", 1) for index in range(12)],
            numbers=[microtuning.cents_label(value) for value in deviant],
            limit=limit,
            cells_per_item=5,
        ).splitlines()
    )
    return lines


#: the eight steps a fractional level of 0-255 is drawn with
FKS_RAMP = "▁▂▃▄▅▆▇█"


def _fks_glyph(level: int) -> str:
    """One character for a fractional level (0 empty, 255 full)."""
    return FKS_RAMP[min(len(FKS_RAMP) - 1, level * len(FKS_RAMP) // 256)]


def fks_lines(fks, flags=None) -> list[str]:
    """The fractional key scaling of one voice, one braille panel per operator.

    Six panels over **the 61 keys the instrument plays** (C2..C7, group 13 to 33), so
    the figure shares its axis with the keyboard strip of a performance sheet and the
    split can be drawn through it.  Each panel has its own `255 ┤` and `0 ┤`, and the
    level 0 sits one dot off the bottom edge, so silence is a line on the axis and not
    the edge of the drawing.  ``flags`` says which operators are in fractional mode
    (the `AMEM` byte 0 bits, one per operator): an operator that keeps the DX7 level
    scaling draws its curve — it is in the file — and says `normal`.

    See ``docs/tool/performance-display.md`` §8.
    """
    if fks.flat:
        level = next(iter(fks.levels.values()))[0]
        return _note(
            "fks",
            f"flat: every operator keeps the same level ({level}) and no offset, "
            "so nothing is scaled by the keyboard",
        )
    return fks_figure([("", fks)], flags={"": flags} if flags is not None else None)


def fks_figure(records, *, split=None, flags=None, per_voice: bool = False) -> list[str]:
    """The panels of one or more voices, and the words that explain them.

    With one record the panels are that voice's six curves.  With two — a performance
    — the curves of the two voices share a panel, named `A` and `B` where they end,
    because the question a performance asks is how they *relate*; `A=B` says when the
    two are identical, and ``per_voice`` puts them back into twelve separate panels
    for a reader who wants each curve whole.
    """
    if all(record.flat for _, record in records):
        level = next(iter(records[0][1].levels.values()))[0]
        return _note(
            "fks",
            f"flat: every operator keeps the same level ({level}) and no offset, "
            "so nothing is scaled by the keyboard",
        )
    keys = list(range(KEYBOARD_LOW, KEYBOARD_HIGH + 1))
    ticks = [(note, dx7.note_name(note)) for note in keys if note % 12 == 0]
    legend = (
        "61 keys, C2 to C7 · the fractional key scaling of each operator over the "
        "same keys, 0-255 · the rule under a panel is 0, the top of it is 255 · "
        "the level is the stored one after the offset, which cannot go past 255 · "
        "▴▾ = the offset · normal keeps the DX7 level scaling"
    )
    if split is not None:
        legend += " · │ = the split"
    lines = _note("fks", legend)

    def effective(fks, op: int) -> list[float]:
        """The level the instrument plays: the stored one plus the offset, clamped."""
        return [
            float(max(0, min(255, fks.levels[op][dx7.fks_group_of(note) - 1] + fks.offset[op])))
            for note in keys
        ]

    def mark(offset: int, *, zero: str = "") -> str:
        if not offset:
            return zero
        return ("▴" if offset > 0 else "▾") + str(abs(offset))

    def panel(op: int, series: list[tuple[str, list[float]]], head: str,
              labelled: bool = True) -> list[str]:
        width, height = 33, 6
        grid = curve.Grid(width, height, BRAILLE)
        dots_y = grid.dots_y
        x = curve.Axis(float(KEYBOARD_LOW), float(KEYBOARD_HIGH))

        def row_of(level: float) -> int:
            return min(dots_y - 2, round((255 - level) / 255 * (dots_y - 2)))

        text = [list(r) for r in grid.text()]
        ends = []
        for tag, levels in series:
            points = [(grid.column(note, x.low, x.high), row_of(level))
                      for note, level in zip(keys, levels)]
            grid.polyline(points)
            ends.append(points[-1])
        text = [list(r) for r in grid.text()]
        taken: set[tuple[int, int]] = set()
        for tag, (x_dot, y_dot) in zip([tag for tag, _ in series], ends):
            if not tag:
                continue
            row, column = y_dot // BRAILLE.dy, min(width - 1, x_dot // BRAILLE.dx)
            for candidate in (row, row - 1, row + 1):
                if 0 <= candidate < height and (candidate, column) not in taken:
                    text[candidate][column] = tag
                    taken.add((candidate, column))
                    break
        # the six panels share one vertical axis and one set of key names, so they are
        # written once, on the left column of each row: the right column keeps the
        # spine and gives the cells back to the curve, as the two grids of the tool do
        if labelled:
            rows = [f"255 ┤{''.join(text[0])}"]
            rows += [f"    │{''.join(r)}" for r in text[1:-1]]
            rows.append(f"  0 ┤{''.join(text[-1])}")
        else:
            rows = [f" │{''.join(text[0])}"]
            rows += [f" │{''.join(r)}" for r in text[1:-1]]
            rows.append(f" │{''.join(text[-1])}")
        marks, names = {}, [" "] * (width + 4)
        for note, word in ticks:
            column = grid.cell(note, x.low, x.high)
            marks[column] = "│" if note == split else "┬"
            start = min(max(0, column - len(word) // 2), max(0, width - len(word)))
            names[start:start + len(word)] = list(word)
        rows.append(curve.axis_row(grid, x, marks=marks, lead=4 if labelled else 1))
        if labelled:
            rows.append("     " + "".join(names).rstrip())
        else:
            rows.append("")  # the same row, empty: the panels of a grid stay aligned
        return [f"  {head}"] + rows

    blocks: list[list[str]] = []
    if per_voice:
        for tag, fks in records:
            for op in dx7.FKS_OPERATORS:
                flags_op = flags.get(tag) if flags else None
                head = f"{tag or ''} OP{op}".strip()
                head += f" {mark(fks.offset[op])}" if fks.offset[op] else ""
                if flags_op is not None and not flags_op[op]:
                    head += " · normal"
                blocks.append(panel(op, [(tag, effective(fks, op))], head,
                                    labelled=len(blocks) % 2 == 0))
    else:
        tags = [tag for tag, _ in records]
        for op in dx7.FKS_OPERATORS:
            series = [(tag, effective(fks, op)) for tag, fks in records]
            same = len(records) > 1 and len({tuple(levels) for _, levels in series}) == 1
            offsets = [fks.offset[op] for _, fks in records]
            head = f"OP{op}"
            if len(set(offsets)) == 1:
                head += f" {mark(offsets[0])}" if offsets[0] else ""
            else:
                head += " " + " ".join(f"{tag}{mark(off, zero='0')}"
                                       for tag, off in zip(tags, offsets))
            if same:
                head += " · A=B" if len(records) > 1 else ""
            normal = [tag for tag, _ in records
                      if flags and flags.get(tag) is not None and not flags[tag][op]]
            if normal:
                head += " · normal " + ("A+B" if len(records) > 1 and len(normal) > 1
                                        else " ".join(normal))
            drawn = series[:1] if same else series
            blocks.append(panel(op, drawn if not same else [("AB", series[0][1])], head,
                                labelled=len(blocks) % 2 == 0))
    lines.extend(grid_layout.grid(blocks, columns=2, gap=3))
    return lines


def unison_detune(bundle: Bundle, perf, voice) -> int:
    """The unison detune depth a voice is programmed with (AMEM byte 34)."""
    if voice is None:
        return 0
    supplement = bundle.supplement_for(voice)
    return supplement.params.get("unison_detune_depth", 0) if supplement else 0


#: The kind names the command line uses for the instrument-level records, and
#: the group names the report prints them under.  One vocabulary, one place.
KIND_GROUPS = {
    "micro-tuning": "micro tuning",
    "key-scaling": "fractional key scaling",
    "system": "system set-up",
    "other": "other",
}

OTHER_DATA_GROUPS = sysex.INSTRUMENT_DATA_GROUPS


def _other_data(bundle: Bundle) -> list[tuple[str, list]]:
    """Group the universal dumps that are not voice or performance banks."""
    signature_groups = [sigs for _, sigs in OTHER_DATA_GROUPS]
    found: list[tuple[str, list]] = []
    for name, signatures in OTHER_DATA_GROUPS:
        messages = [
            message
            for message in bundle.dump.messages
            if message.is_dump and message.lm_signature in signatures
        ]
        found.append((name, messages))
    extra = [
        message
        for message in bundle.dump.messages
        if message.is_dump and message.lm_signature
        and not any(message.lm_signature in sigs for sigs in signature_groups)
        # the two blocks that are read as their own kind: a bank of performances, and
        # the performance of the edit buffer, which is a performance too
        and message.lm_signature
        not in (dx7.PERFORMANCE_BANK_SIGNATURE, dx7.PERFORMANCE_EDIT_SIGNATURE)
        and message.abbr != "PMEM"
    ]
    if extra:
        found.append(("other", extra))
    return found


def other_data_label(name: str, messages: list) -> str:
    """How the inventory names a group of universal dumps.

    The group is `other` — every block the tool holds without decoding it, which
    is what `show other` lists — but a DX7II performance edit buffer has a name of
    its own, and the inventory says it instead of saying "other".
    """
    if name == "other" and {message.abbr for message in messages} == {"PCED"}:
        return "performance (edit buffer)"
    return name


def has_records(bundle: Bundle, group: str) -> bool:
    """Whether the dump carries at least one record of that instrument-level kind."""
    printed = dict(_other_data(bundle))
    return bool(printed.get(KIND_GROUPS.get(group, group), []))


def _micro_tuning_lines(message, indent: str = "    ") -> list[str]:
    """A micro tuning block decoded: the layout is Yamaha's, the unit is a model.

    The 256 bytes are 128 keys of two bytes each (`dx7.decode_micro_tuning`), and no
    source found states what a position is worth; the step the instrument publishes
    for its own table is 1200/1024 cents, and a position spans ten octaves — the
    keyboard — so it can only be an absolute pitch above the lowest key.  The sheet
    says `model` beside the arithmetic, and the layout is the part that is official.
    """
    data = message.data
    wanted = dx7.MICRO_TUNING_TABLE_SIZE
    if len(data) not in (wanted, wanted + 10):
        return [
            f"{indent}not read: {len(data):,} data bytes, and a micro tuning is "
            f"{wanted + 10} (or {wanted} of table plus its LM signature)"
        ]
    positions = dx7.decode_micro_tuning(data)
    deviations = [
        0.0 if abs(value) < 0.05 else value
        for value in dx7.micro_tuning_deviations(positions)
    ]
    quantum = dx7.MICRO_TUNING_QUANTUM
    lines = [
        f"{indent}128 keys · 1/1024 octave each, {quantum:.4f} cents a step, "
        "from the lowest key  [model]"
    ]
    if max(abs(value) for value in deviations) <= quantum / 2:
        lines.append(f"{indent}equal temperament: every key is within half a step of it")
        return lines
    octave = deviations[:12]
    if all(abs(deviations[key] - octave[key % 12]) < 0.05 for key in range(128)):
        lines.append(f"{indent}one octave, repeated over the 128 keys:")
        for index, value in enumerate(octave):
            lines.append(f"{indent}  {dx7.PITCH_CLASSES[index]:<3}{value:+.1f}")
        return lines
    off = [(key, value) for key, value in enumerate(deviations) if abs(value) > quantum / 2]
    lines.append(
        f"{indent}{len(off)} of the 128 keys are off equal temperament, and the "
        "octaves do not repeat:"
    )
    for key, value in off:
        lines.append(f"{indent}  {dx7.note_name(key):<4}{value:+.1f}")
    return lines


def render_records(bundle: Bundle, group: str, header: bool = True) -> str:
    """The universal dumps of one instrument-level kind, as far as they are read.

    The records are named with their offset, its size and the verdict on the
    checksum the file carries.  Their bytes are not decoded, and the command says
    so instead of printing numbers it does not read: what the tool reads about an
    intonation is which one a performance selects, not the scale itself.
    ``header=False`` is the ``-q`` form: the records without the file's identity,
    the kind's heading and the legend below — a system set-up is twenty settings and
    not one row, so `-q` cannot be a line per record for these kinds.
    """
    printed = {name: messages for name, messages in _other_data(bundle)}
    group = KIND_GROUPS.get(group, group)
    messages = printed.get(group, [])
    lines = (
        [
            f"{bundle.path.name}  --  {bundle.size:,} bytes",
            f"  {bundle.classification}",
            "",
            f"  {group.upper()}",
            "",
        ]
        if header
        else []
    )
    if not messages:
        lines.append(f"  no {group} records in this dump")
        return "\n".join(lines) + "\n"
    for message in messages:
        if message.checksum_ok is None:
            verdict = "no checksum"
        else:
            verdict = "checksum ok" if message.checksum_ok else "CHECKSUM WRONG"
        if header and lines and lines[-1].strip() and not lines[-1].startswith("  MICRO"):
            lines.append("")
        lines.append(f"  {message.title}" if header else f"{message.title}")
        lines.append(
            f"    offset {message.offset:,} · {len(message.data):,} data bytes"
            f" · {verdict}"
            if header
            else f"offset {message.offset:,} · {len(message.data):,} data bytes"
            f" · {verdict}"
        )
        if group == "micro tuning":
            lines.extend(_micro_tuning_lines(message, "    " if header else "  "))
        elif group == "system set-up":
            size = len(message.data)
            if size not in (dx7.SYSTEM_SETUP_SIZE + 10, dx7.SYSTEM_SETUP_SIZE):
                # a record of the wrong length is not decoded: `system_setup_fields`
                # raises, and a malformed file is a report, never a traceback
                lines.append(
                    f"    not read: {size} data bytes, and a system set-up is "
                    f"{dx7.SYSTEM_SETUP_SIZE + 10} (or {dx7.SYSTEM_SETUP_SIZE} of "
                    "memory plus its LM signature)"
                )
            else:
                for setting in dx7.system_setup_fields(message.data):
                    lines.append(f"    {setting.render()}")
    if not header:
        return "\n".join(lines) + "\n"
    if group == "fractional key scaling":
        lines.extend(
            [
                "",
                # not "yet": the help of these kinds states the scope in the same
                # words ("the bytes are not decoded"), and a report is not a promise
                "  the bytes of these records are not decoded: what the tool",
                "  reads is which one a performance selects, not its content",
            ]
        )
    elif group == "micro tuning":
        lines.extend(
            [
                "",
                "  The layout of a micro tuning block is Yamaha's (128 keys, two",
                "  bytes each, the high seven bits then the low); the unit of a",
                "  position is this tool's model, not a published number",
                "  (docs/instrument/sysex-files.md §2).",
            ]
        )
    elif group == "system set-up":
        lines.extend(
            [
                "",
                "  those are the twenty settings of the MIDI block.  The remaining 82",
                "  bytes of the record hold the DX7 function memory and the program",
                "  change buffer, whose offsets in this record the booklet does not",
                "  print: they are not read, and no numbers are printed for them",
            ]
        )
    return "\n".join(lines) + "\n"



def render_counts(bundles: list[Bundle], quiet: bool = False) -> str:
    """One row per dump, one total: how much each bank holds, to be audited.

    The voices column is the metric for comparing how many different sounds the banks
    hold — ``voices_distinct_programmed``, a slot identified by its DX7 half *and*
    its DX7II supplement, with the factory INIT slots and the repeats left out —
    so the table and the bank's own overview cannot disagree.  The total of that
    column is a sum, not a distinct count: two banks can hold the same voice, and
    the line under the table says how many voices the whole set really has.

    ``tuning`` and ``stored`` are two columns because they are two facts: the
    first counts the performances whose Micro Tuning switch is on, the second the
    ones that name a table at all.  With the switch off the instrument is at equal
    temperament (DX7II FD/D Owner's Manual, p. 40), so the difference is not a
    detail.
    """
    stats = [bundle.stats() for bundle in bundles]
    width = max([len(bundle.path.name) for bundle in bundles] + [len("file")])
    columns = (4, 4, 6, 5, 6, 6, 6)  # perf, dual, single, split, tuning, stored, voices
    keys = (
        "performances_programmed",
        "performances_dual",
        "performances_single",
        "performances_split",
        "performances_tuned_on",
        "performances_tuned",
        "voices_distinct_programmed",
    )
    names = ("perf", "dual", "single", "split", "tuning", "stored", "voices")

    def row(head: str, values) -> str:
        # single spaces between the numbers keep the widest row inside 78 columns,
        # which is the budget of the prose this table is part of
        cells = " ".join(
            f"{value:>{size}}" for value, size in zip(values, columns)
        )
        return f"{head}  {cells}"

    lines = []
    if not quiet:
        # `-q` is one row per dump and nothing else: no column titles, no total
        # row (a total is not a file) and no legend
        lines.append(row(f"{'#':>3}  {'file':<{width}}", names))
        lines.append(row(" " * 5 + "-" * width, ["-" * size for size in columns]))
    for number, (bundle, stat) in enumerate(zip(bundles, stats), start=1):
        lines.append(
            row(f"{number:>3}  {bundle.path.name:<{width}}", [stat[key] for key in keys])
        )
    if quiet:
        return "\n".join(lines) + "\n"
    lines.append(
        row(
            f"{'total':>{5 + width}}",
            [sum(stat[key] for stat in stats) for key in keys],
        )
    )
    distinct = {
        bundle.voice_key(voice)
        for bundle in bundles
        for voice in bundle.voices
        if not bundle.is_factory_slot(voice)
    }
    lines.append("")
    count = len(bundles)
    lines.append(
        f"  {count} dump{'' if count == 1 else 's'}: perf = programmed performances, "
        "voices = distinct"
    )
    lines.append(
        "  in the bank (factory INIT slots and repeats left out); the voices total"
    )
    if distinct:
        counted = (
            "the single voice of the set counted once."
            if len(distinct) == 1
            else f"the {len(distinct)} voices of the set counted once each."
        )
        lines.append("  is a sum, and " + counted)
    else:
        lines.append("  is a sum; this set holds no voices.")
    lines.append(
        "  tuning = performances whose Micro Tuning is on; stored = those that"
    )
    lines.append(
        "  name a table at all.  The rest are switched off and play in equal"
    )
    lines.append("  temperament (DX7II FD/D Owner's Manual, p. 40).")
    return "\n".join(lines) + "\n"


def _rows_other_data(bundle: Bundle) -> list[str]:
    lines = [
        "  INSTRUMENT DATA (not part of the voice or performance banks)"
    ]
    for name, messages in _other_data(bundle):
        if not messages:
            lines.append(f"    {name:<24} not present in this dump")
            continue
        details = ", ".join(
            f"{message.title} ({len(message.data):,} data bytes)"
            for message in messages
        )
        lines.append(f"    {name:<24} {plural(len(messages), 'message')}: {details}")
    return lines


def carries_supplements(bundle: Bundle) -> bool:
    """Whether the file carries any DX7II supplement record at all."""
    return bool(bundle.supplement_banks or bundle.standalone_supplements)


def voice_table_heading(bundle: Bundle, voices=()) -> str:
    """Column labels for the normal voice list; DX7-only dumps need no verdict column."""
    heading = f"{'slot':>4} {'name':10}  {'sound type':12}  {'alg':>3}  {'used':>4}"
    rule = f"{'─' * 4} {'─' * 10}  {'─' * 12}  {'─' * 3}  {'─' * 4}"
    if carries_supplements(bundle):
        heading += "  on a DX7"
        rule += "  " + "─" * 8
    return heading + "  same as slot\n" + rule + "  " + "─" * 12


def voice_brief_line(bundle: Bundle, voice, *, table: bool = False) -> list[str]:
    """One row per voice; ``show portability`` explains the DX7 verdict separately."""
    alg = algorithms.by_number(voice.algorithm + 1)
    supplement = bundle.supplement_for(voice)
    used = sum(not perf.is_init and voice.global_slot in perf.voice_slots
               for perf in bundle.performances)
    peers = [other.global_slot for other in bundle.voices
             if other is not voice and not bundle.is_factory_slot(other)
             and bundle.voice_key(other) == bundle.voice_key(voice)]
    same = _slot_runs(peers) if peers else ""
    # the sound type is in the row because it is what a reader sorts by, and it is
    # the word `--type` filters on: what a filter takes must be visible where the
    # rows are, or the filter is a guess (docs/tool/sound-taxonomy.md §8)
    guess = taxonomy.imitate(voice, alg, voice.name, supplement=supplement)
    line = (f"{voice.slot_label:>4} {voice.name:10}  {guess.tag or '-':12}  "
            f"{alg.number:3}  {used:4}")
    if carries_supplements(bundle):
        verdict = supplement.portability().level if supplement is not None else "?"
        line += f"  {verdict:8}"
    return [f"{line}  {same}".rstrip()]


def performance_table_heading() -> str:
    """The columns of the performance list, within the report width."""
    return (
        f"{'slot':>4} {'name':24} {'mode':6}  {'voice A':23}  {'voice B':23}  settings\n"
        f"{'─' * 4} {'─' * 24} {'─' * 6}  {'─' * 23}  {'─' * 23}  {'─' * 8}"
    )


def performance_brief_line(bundle: Bundle, perf, *, table: bool = False) -> str:
    """One line per performance: mode, the two voices and their algorithms.

    A performance bank alone holds no voices, so a line can still name the slots
    and say they are not in the file: the line is the brief, and the brief does
    not need the voice data to say which performance is which.
    """
    if table:
        prefix = f"{perf.slot_label:>4} {perf.name:<24}"
        if perf.is_init:
            return f"{prefix} (empty slot)"

        def table_voice(slot: int) -> str:
            voice = bundle.voice_at(slot)
            if voice is None:
                return f"{slot:3d} (not in this dump)"
            return f"{slot:3d} {voice.name:<10} alg {voice.algorithm + 1:2d}"

        a = table_voice(perf.voice_a + 1)
        b = table_voice(perf.voice_b + 1) if perf.layer_mode else ""
        settings = (
            f"split {dx7.note_name(perf.split_point)}" if perf.layer_mode == 2
            else f"detune {perf.dual_detune}" if perf.layer_mode == 1 and perf.dual_detune
            else ""
        )
        return f"{prefix} {perf.mode:<6}  {a:23}  {b:23}  {settings}".rstrip()
    if perf.is_init:
        # an empty slot has no key mode and plays nothing: its record still carries
        # the factory `dual` and voice slots 1/1, which are not facts about it
        return f"{perf.slot_label:<3s}  {perf.name:<24} (empty slot)"
    voice_a = bundle.voice_at(perf.voice_a + 1)
    voice_b = bundle.voice_at(perf.voice_b + 1)

    def voice_part(tag: str, slot: int, voice) -> str:
        if voice is None:
            return f"{tag} {slot:3d} (not in this dump)"
        return f"{tag} {slot:3d} {voice.name[:12]:<12} alg {voice.algorithm + 1:2d}"

    parts = [
        f"{perf.slot_label:<3s}  {perf.name:<24} {perf.mode:<6}",
        voice_part("A", perf.voice_a + 1, voice_a),
    ]
    if perf.layer_mode:
        parts.append(voice_part("B", perf.voice_b + 1, voice_b))
    else:
        parts.append("--")
    if perf.layer_mode == 2:
        parts.append(f"split {dx7.note_name(perf.split_point)}")
    elif perf.layer_mode == 1:
        parts.append(f"detune {perf.dual_detune}")
    return "  ".join(parts)


def voice_list_header(bundle: Bundle, voices: list) -> str:
    """One line above the voice list: how many, what a DX7 keeps, how many are played.

    The list leaves factory INIT slots out, so the line says how many are missing:
    otherwise a gap in the slot numbers is unexplained.

    The list is the answer of the kind, one line per voice; this is the glance
    that precedes it, in the words of the summary and of every row.
    """
    levels: dict[str, int] = {}
    for voice in voices:
        supplement = bundle.supplement_for(voice)
        level = "?" if supplement is None else supplement.portability().level
        levels[level] = levels.get(level, 0) + 1
    count = f"{len(voices)} voice" if len(voices) == 1 else f"{len(voices)} voices"
    omitted = len(bundle.voices) - len(voices)
    if omitted:
        count += f" ({omitted} factory INIT not listed)"
    parts = [count]
    kept = (
        ", ".join(
            # the same words as the rows: `on a DX7: full` and `3 full`
            f"{levels[key]} {key}"
            for key in ("exact", "close", "lossy", "?")
            if levels.get(key)
        )
        if carries_supplements(bundle)
        else ""
    )
    if kept:
        parts.append(f"on a DX7: {kept}")
    referenced = set()
    for performance in bundle.performances:
        if not performance.is_init:
            referenced.update(performance.voice_slots)
    if referenced:
        used = sum(1 for voice in voices if voice.global_slot in referenced)
        parts.append(f"{used} in performances")
    return textwrap.fill(" · ".join(parts), REPORT_WIDTH)


def performance_list_header(performances: list) -> str:
    """One line above the performance list: how many, the key modes, the intonations.

    An empty slot has no key mode: its record still carries the factory ``dual``,
    so counting every slot said ``32 performances · 32 dual`` about a bank where one
    performance was programmed and thirty-one were empty.
    """
    programmed = [performance for performance in performances if not performance.is_init]
    empty = len(performances) - len(programmed)
    modes: dict[str, int] = {}
    for performance in programmed:
        modes[performance.mode] = modes.get(performance.mode, 0) + 1
    parts = [
        f"{len(performances)} performance"
        if len(performances) == 1
        else f"{len(performances)} performances"
    ]
    kept = ", ".join(
        f"{modes[mode]} {mode}" for mode in ("dual", "single", "split") if modes.get(mode)
    )
    if kept:
        parts.append(kept)
    if empty:
        parts.append(f"{empty} empty slot{'' if empty == 1 else 's'}")
    tuned = sum(1 for performance in programmed if performance.microtuning_active)
    if tuned:
        parts.append(f"{tuned} with an intonation")
    return "  ·  ".join(parts)


def render_brief(bundle: Bundle, entities: bool = True) -> str:
    """The numbers of a dump, and — unless asked — one line per entity.

    ``entities=False`` is the `show FILE` form: the glance, which ends with the
    counts and never lists the entities.  `show all` adds the lists — one line
    per performance, one line per voice — which is what a reader cross-references.
    """
    stats = bundle.stats()
    contents = []
    # A DX7II voice is stored as two records: the 128-byte voice, which is the
    # DX7 voice format, and the 35-byte supplement with the parameters a DX7 does
    # not have.  Counting the banks alone said "2 voice banks ... 2 additional
    # voice banks", which reads as 128 voices when they are 64: the count is the
    # voices, and the two halves are named where they are.
    attached = bundle.paired_amem_banks
    unmatched_banks = len(bundle.supplement_banks) - len(attached)
    records = [record for bank in attached for record in bank.supplements]
    supplements = len(records)
    if bundle.voice_banks:
        voiced = sum(len(bank.voices) for bank in bundle.voice_banks)
        banks = len(bundle.voice_banks)
        where = f"{voiced} voice{'' if voiced == 1 else 's'} ({banks} bank{'' if banks == 1 else 's'})"
        if supplements == voiced:
            # "of 35 bytes" would push the line past the report width; the size of
            # a supplement is the verbose view's business, and the docs'.
            contents.append(f"{where}, each a DX7 voice plus its DX7II supplement")
        elif supplements:
            contents.append(
                f"{where}, the DX7 part of each, {supplements} with a DX7II supplement"
            )
        else:
            contents.append(where)
    elif bundle.supplement_banks:
        # An AMEM-only file still has a physical inventory.
        supplements = len(bundle.supplements)
        where = (
            f"{supplements} supplement{'' if supplements == 1 else 's'}"
            f" ({len(bundle.supplement_banks)} bank"
            f"{'' if len(bundle.supplement_banks) == 1 else 's'})"
        )
        contents.append(f"{where}, with no DX7 voice in this dump")
    if bundle.performance_banks:
        banks = len(bundle.performance_banks)
        contents.append(
            f"{banks} performance bank{'' if banks == 1 else 's'}"
            f" ({stats['performance_slots']})"
        )
    if bundle.performance_dumps:
        dumps = len(bundle.performance_dumps)
        contents.append(
            f"{dumps} single performance{'' if dumps == 1 else 's'}"
            " (PCED, the edit buffer)"
        )
    paired = bundle.paired_aced_count
    unmatched = len(bundle.standalone_supplements) - paired
    if bundle.voice_dumps:
        dumps = len(bundle.voice_dumps)
        detail = plural(dumps, "voice")
        if paired:
            detail += " with an ACED supplement" if dumps == 1 else f", {paired} with an ACED supplement"
        contents.append(f"{plural(dumps, 'single voice dump')} ({detail})")
    present = [
        f"{other_data_label(name, messages)}"
        f" ({len(messages)} message{'' if len(messages) == 1 else 's'})"
        for name, messages in _other_data(bundle)
        if messages
    ]
    absent = [
        name for name, messages in _other_data(bundle) if not messages
    ]

    classification = f"  {bundle.classification}"
    if len(classification) > REPORT_WIDTH and classification.startswith("  partial DX7II dump: "):
        # Break between whole blocks before wrapping individual descriptions.
        classification = "  partial DX7II dump: " + ",\n    ".join(bundle.content_summary)
    lines = [f"{bundle.path.name}  --  {bundle.size:,} bytes"]
    for part in classification.splitlines():
        lines.extend(textwrap.wrap(part, REPORT_WIDTH, subsequent_indent="    "))
    lines.extend(_labelled(
        "  contents: ",
        ", ".join(contents) if contents else "no voice, no performance: no voice data in this file",
    ))
    if unmatched_banks:
        verb = "has" if unmatched_banks == 1 else "have"
        lines.append(f"  warning: {plural(unmatched_banks, 'AMEM supplement bank')} "
                     f"{verb} no matching VMEM voice bank")
    if unmatched:
        verb = "has" if unmatched == 1 else "have"
        lines.append(f"  warning: {plural(unmatched, 'ACED supplement')} {verb} no matching voice")
    if present:
        lines.extend(_labelled("  instrument: ", ", ".join(present)))
    if absent:
        lines.extend(_labelled("  not in this dump: ", ", ".join(absent)))
    if not bundle.dump.ok:
        problems = list(bundle.dump.problems)
        for message in bundle.dump.messages:
            problems.extend(message.problems)
        first = problems[0] if problems else "the file is malformed"
        lines.extend(_labelled("  PROBLEM: ", first))
        if len(problems) > 1:
            lines.extend(
                _labelled(
                    "  ",
                    f"and {len(problems) - 1} more; show all lists every one",
                    REPORT_WIDTH,
                )
            )
    lines.append("")

    # Only what the file holds is counted: a bank dump has no performances, so
    # "0 programmed (0 dual, 0 single, 0 split)" and "0 of 0 voice slots" would be
    # counts of things that are not there, and the report of a file would look
    # like the report of an empty one.
    performances = stats["performance_slots"]
    if performances:
        empty = stats["performances_init"]
        lines.append(
            f"  performances   {stats['performances_programmed']:>3} programmed"
            f"  ({stats['performances_dual']} dual, {stats['performances_single']} single,"
            f" {stats['performances_split']} split"
            + (f", {plural(empty, 'empty slot')}" if empty else "")
            + ")"
        )
    if stats["voice_slots"]:
        lines.append(
            f"  voices         {stats['voices_distinct_programmed']:>3} distinct"
            f"  out of {plural(stats['voice_slots'], 'slot')}:"
            f" {stats['voices_programmed']} programmed,"
            f" {stats['voices_factory_init']} factory INIT,"
            f" {stats['voices_duplicate_slots']} duplicate content"
        )
    if performances and stats["voice_slots"]:
        lines.append(
            f"  used           {stats['voices_referenced']:>3} voices"
            f"  are referenced by the performances"
            f" ({stats['voices_programmed_unreferenced']} programmed voices are not)"
        )
    records.extend(dump.supplement for dump in bundle.voice_dumps if dump.supplement is not None)
    if records:
        # two states, two sentences: a supplement record that sets nothing a DX7 lacks
        # is a record kept and no loss, and saying "they lose something" of zero voices
        # is a claim about a loss that is not there
        non_default = sum(not record.is_init for record in records)
        if non_default:
            adjusted, total = stats["voices_dx7ii_settings"], stats["voices_programmed"]
            lines.append(
                f"  DX7II only     {adjusted:>3} of {'the ' if total > 1 else ''}"
                f"{plural(total, 'programmed voice')} {'uses' if adjusted == 1 else 'use'}"
                " DX7II settings"
            )
            # carrying a DX7II setting is not losing it: the count is the verdict
            # of `show portability`, over the programmed voices
            counts = [(stats["voices_" + level], level)
                      for level in ("lossy", "close", "exact") if stats["voices_" + level]]
            if stats["voices_unknown"]:
                counts.append((stats["voices_unknown"], "unknown"))
            # the first count in the column of the other rows: right-aligned on three
            verdict = f"{counts[0][0]:>3} {counts[0][1]}" + "".join(
                f" \u00b7 {count} {level}" for count, level in counts[1:]) if counts else ""
            if counts:
                lines.append(
                    f"  on a DX7       {verdict}, of the "
                    f"{plural(stats['voices_programmed'], 'programmed voice')}"
                )
        else:
            lines.append(
                "  DX7II only     "
                f"{plural(len(records), 'supplement record')} carried:"
                " none of them sets a parameter a DX7 lacks"
            )
    if performances:
        stored = stats["performances_tuned"]
        live = stats["performances_tuned_on"]
        if stored:
            off = stored - live
            text = (
                f"{live:>3} performance{'' if live == 1 else 's'}"
                f" {'uses' if live == 1 else 'use'} micro tuning"
            )
            if off:
                text += (
                    f" ({stored} store a table, {off} of them with Micro Tuning off:"
                    " equal temperament in effect)"
                )
            lines.extend(_labelled("  tuning         ", text))
    # SYS overview: presence is already named above; show only deviations here.
    systems = next(messages for name, messages in _other_data(bundle) if name == "system set-up")
    if systems:
        # a record of the wrong length is not decoded here either: the brief says the
        # size is wrong and leaves the settings to `show system`, which explains them
        readable = [
            message
            for message in systems
            if len(message.data) in (dx7.SYSTEM_SETUP_SIZE + 10, dx7.SYSTEM_SETUP_SIZE)
        ]
        if len(readable) != len(systems):
            lines.extend(
                _labelled(
                    "  MIDI settings: ",
                    "not read: the record is "
                    f"{len(systems[0].data)} data bytes, and a system set-up is "
                    f"{dx7.SYSTEM_SETUP_SIZE + 10}",
                )
            )
        else:
            changed = [
                setting
                for message in readable
                for setting in dx7.system_setup_fields(message.data)
                if not setting.is_factory
            ]
            lines.extend(
                _labelled(
                    "  MIDI settings: ",
                    ", ".join(
                        f"{s.name}={s.value} (factory {s.factory})" for s in changed
                    )
                    if changed
                    else "all read settings are at factory values",
                )
            )

    # The performances by slot and mode: what one picks on the instrument.
    programmed = [perf for perf in bundle.performances if not perf.is_init]
    if entities and programmed:
        lines.append("")
        lines.append("  performances (slot · name · mode · voice A/B)")
        for perf in programmed:
            voice_a = bundle.voice_at(perf.voice_a + 1)
            voice_b = bundle.voice_at(perf.voice_b + 1) if perf.layer_mode else None
            refs = f"A {perf.voice_a + 1} {voice_a.name if voice_a else '(missing)'}"
            if perf.layer_mode:
                refs += f" · B {perf.voice_b + 1} {voice_b.name if voice_b else '(missing)'}"
            # Equal temperament is the default, so only the exceptions are named.
            # The intonation is a line of its own, aligned under the name: the
            # index keeps one row per performance, and a row that went on for
            # three lines — the tuning text does not fit after the voices — would
            # have been the opposite of a list read at a glance.
            lines.extend(
                _labelled(f"{perf.slot_label:>5}  {perf.name:<24} {perf.mode}  ", refs)
            )
            if perf.microtuning_active:
                lines.extend(
                    _labelled(
                        "       ",
                        f"tuning {tuning_index(perf, in_file=bundle.has_micro_tuning(perf.microtuning_table))}",
                    )
                )

    # The voices, one line each: slot, name, algorithm, carriers, slowest
    # release, and what a DX7 keeps.  Factory INIT slots are empty slots.
    chosen = [
        voice for voice in bundle.voices if not (voice.is_init and not voice.standalone)
    ]
    if entities and chosen:
        lines.append("")
        lines.append(
            "  voices (slot · name · sound type · algorithm · carriers · slowest release · "
            "what a DX7 keeps)"
        )
        for voice in chosen:
            # three spaces, not four: the name column is the same in both lists
            lines.append("   " + voice_brief_line(bundle, voice)[0])
    return "\n".join(lines) + "\n"


def _amem_voice_lines(
    supplement, title: str, indent: int = 8, width: int = 0
) -> list[str]:
    """One voice: the portability verdict, then what is remapped / lost."""
    changed = supplement.changed()
    remapped = [row for row in changed if row[0].dx7.startswith("remapped")]
    lost = [row for row in changed if not row[0].dx7.startswith("remapped")]

    def group_rows(rows):
        grouped: list[tuple[str, list]] = []
        for field, value, default in rows:
            if not grouped or grouped[-1][0] != field.group:
                grouped.append((field.group, []))
            grouped[-1][1].append((field, value, default))
        return grouped

    def item(field, value, default) -> str:
        if field.name.startswith("ams_op"):
            return f"OP{field.name[-1]} {value}→{dx7.AMS_TO_DX7[value]}"
        if field.group == "key scaling":
            return "OP" + field.name[-1]
        return f"{field.short} {field.render(value)} (factory {field.render(default)})"

    lines = [title]
    # the column of a wrapped entry, decided once for the block: under the items
    # when the width allows it (aligned with the group names it read as a new
    # group — `time 19 (factory 0)` looked like a group called "time"), and as far
    # right as the widest entry permits when the sheet is narrow, never left of
    # the group names
    items_column = indent + 19 + 24
    longest = max(
        (len(item(*entry)) for rows in (remapped, lost) for entry in rows), default=0
    )
    if width:
        longest_group = max((len(field.group) for field, _, _ in changed), default=0)
        items_column = min(
            items_column, max(width - longest, indent + 19 + longest_group + 1)
        )
    continuation = " " * items_column if width else ""
    for label, rows in (("remapped on a DX7", remapped), ("not in DX7 voice", lost)):
        if not rows:
            continue
        for index, (group, entries) in enumerate(group_rows(rows)):
            prefix = f"{' ' * indent}{label:<18} " if index == 0 else " " * (indent + 19)
            head = prefix + group.ljust(items_column - indent - 19)
            entries = [item(*entry) for entry in entries]
            if not width:
                lines.append(head + " · ".join(entries))
                continue
            row = head
            for entry in entries:
                separator = "" if row is head else " · "
                if len(row) + len(separator) + len(entry) <= width:
                    row += separator + entry
                else:
                    # the head is padded to the item column: when the first entry
                    # goes to the next line, that padding is trailing whitespace
                    lines.append(row.rstrip())
                    row = continuation + entry
            lines.append(row.rstrip())
    return lines


def _voice_inventory_lines(
    bundle: Bundle, include_init: bool = False, *, all_hint: bool = True
) -> list[str]:
    """The full report's voice inventory, sharing rows with the filtered voice list.

    Factory INIT slots are listed on one line unless ``include_init``.
    """
    voices = bundle.voices
    if not voices:
        return []
    stats = bundle.stats()
    verdicts = carries_supplements(bundle)
    peers: dict[tuple[bytes, bytes], list] = {}
    for voice in voices:
        if not bundle.is_factory_slot(voice):
            peers.setdefault(bundle.voice_key(voice), []).append(voice)
    lines = [
        f"{plural(stats['voice_slots'], 'slot')} \u00b7 {stats['voices_programmed']} programmed "
        f"\u00b7 {stats['voices_factory_init']} factory INIT",
        f"{stats['voices_distinct_programmed']} distinct contents \u00b7 "
        f"{plural(stats['voices_duplicate_slots'], 'duplicate slot')} \u00b7 "
        f"{stats['voices_referenced']} used by performances",
        "",
    ]
    lines.extend(voice_table_heading(bundle, voices).splitlines())
    hidden = []
    unknown = False
    for voice in voices:
        factory = bundle.is_factory_slot(voice)
        if factory and not include_init:
            hidden.append(voice.global_slot)
            continue
        unknown = unknown or (verdicts and bundle.supplement_for(voice) is None)
        lines.extend(voice_brief_line(bundle, voice, table=True))
    if hidden:
        lines.extend(["", *_labelled("factory INIT slots: ", _slot_runs(hidden), VOICE_WIDTH)])
        if all_hint:
            lines.append("--all lists them as rows.")
    lines.extend(["", "used: number of performances that reference this voice."])
    if verdicts:
        lines.extend([
            "on a DX7: exact = no adaptation needed; close = values adapted;",
            "          lossy = settings not included in DX7 voice data"
            + (";" if unknown else "."),
        ])
        if unknown:
            lines.append("          ? = this file has no supplement for the voice.")
    if any(len(group) > 1 for group in peers.values()):
        lines.append("same as slot: identical voice and supplement data, not merely the same name.")
    return lines


def render_text(
    bundle: Bundle,
    *,
    voices: bool = True,
    performances: bool = True,
) -> str:
    lines = [
        f"{bundle.path.name} · {bundle.size:,} bytes · sha256 {bundle.sha256[:16]}",
        f"  {bundle.classification}",
    ]
    if not bundle.dump.ok:
        for problem in bundle.dump.problems:
            lines.append(f"  PROBLEM: {problem}")
        for message in bundle.dump.messages:
            for problem in message.problems:
                lines.append(f"  PROBLEM at offset {message.offset}: {problem}")
    if performances:
        rows = _performance_inventory_lines(bundle)
        if rows:
            # The same rows as the performance kind, as a section of the report.
            rows = ["  PERFORMANCES", *(f"    {row}" if row else "" for row in rows)]
            if lines[-1] != "":
                lines.append("")
            lines.extend(rows)
            lines.append("")
    if voices:
        rows = _voice_inventory_lines(bundle, all_hint=False)
        if rows:
            # The same rows as the voice kind, as a section of the report.
            rows = ["  VOICES", *(f"    {row}" if row else "" for row in rows)]
            if lines[-1] != "":
                lines.append("")
            lines.extend(rows)
            lines.append("")
    rows = _rows_other_data(bundle)
    if rows:
        if lines[-1] != "":
            lines.append("")
        lines.extend(rows)
        lines.append("")
    if lines[-1] != "":
        # one blank line between two sections, not the two the instrument block
        # left behind
        lines.append("")
    lines.extend(message_table_lines(bundle))
    return "\n".join(lines).rstrip() + "\n"


def render_totals(bundles: list[Bundle]) -> str:
    stats = [b.stats() for b in bundles]
    total = {key: sum(s[key] for s in stats) for key in stats[0]} if stats else {}
    return (
        f"\nTOTALS over {plural(len(bundles), 'file')}: "
        f"{total.get('performances_programmed', 0)} performances "
        f"({total.get('performances_dual', 0)} dual, "
        f"{total.get('performances_single', 0)} single, "
        f"{total.get('performances_split', 0)} split)  |  "
        f"{total.get('voices_programmed', 0)} programmed voices, "
        f"{total.get('voices_factory_init', 0)} factory INIT slots, "
        f"{total.get('voices_distinct_programmed', 0)} distinct contents  |  "
        f"{total.get('supplements_non_default', 0)} non-default supplements\n"
    )


def bundle_to_dict(
    bundle: Bundle,
    *,
    voices: bool = True,
    performances: bool = True,
    brief: bool = False,
    voice_details: bool = False,
) -> dict:
    data = {
        "file": str(bundle.path),
        "size": bundle.size,
        "sha256": bundle.sha256,
        "classification": bundle.classification,
        "content": bundle.content_summary,
        "other_data": {
            name: [
                {
                    "title": message.title,
                    "offset": message.offset,
                    "data_bytes": len(message.data),
                }
                for message in messages
            ]
            for name, messages in _other_data(bundle)
        },
        "ok": bundle.ok,
        "problems": list(bundle.dump.problems)
        + [f"offset {m.offset}: {p}" for m in bundle.dump.messages for p in m.problems],
        "stats": bundle.stats(),
    }
    if brief:
        return data
    data["messages"] = [
        {
            "offset": m.offset,
            "length": m.length,
            "format": f"0x{m.format:02X}" if m.format is not None else None,
            "abbr": m.abbr,
            "title": m.title,
            "data_bytes": len(m.data),
            "declared_bytes": m.declared_size,
            "channel": m.channel + 1,
            "checksum_ok": m.checksum_ok,
            "ok": m.ok,
            "problems": list(m.problems),
        }
        for m in bundle.dump.messages
    ]
    data["banks"] = {
        "voices": [
            {
                "bank": bank.number,
                "label": bank.label,
                "offset": bank.message.offset,
                "slots": [v.as_dict() for v in bank.voices],
            }
            for bank in bundle.voice_banks
        ],
        "supplements": [
            {
                "bank": bank.number,
                "offset": bank.message.offset,
                "records": [s.as_dict(params=voice_details) for s in bank.supplements],
            }
            for bank in bundle.supplement_banks
        ],
        "performances": [
            {
                "bank": bank.number,
                "offset": bank.message.offset,
                "slots": [p.as_dict() for p in bank.performances],
            }
            for bank in bundle.performance_banks
        ],
        # the edit buffer is no bank: the record a bank holds 32 times, sent alone, and
        # the position in the file is the only number it has
        "performance_edit_buffer": [
            dump.performance.as_dict() | {"offset": dump.message.offset}
            for dump in bundle.performance_dumps
        ],
    }
    if not voices:
        for bank in data["banks"]["voices"]:
            bank.pop("slots")
    if not performances:
        for bank in data["banks"]["performances"]:
            bank.pop("slots")
    return data


def _setting_rows(settings: dict, out: Path) -> list[str]:
    return [
        line
        for folder, count in settings.items()
        for line in _wrapped(
            f"  the DX7 settings: {_relative(folder, out)}/ · "
            f"{plural(count, 'file')}, one per setting"
        )
    ]


def convert_report(
    path: Path,
    out: Path,
    kind: str,
    bundle,
    paths: list[Path],
    *,
    peg: str = "",
    picked: str = "",
    selected_voices: list[dx7.Voice] | None = None,
) -> str:
    """What a conversion wrote, and what it cost.

    The verb's answer is not the list of the files — that is what ``-q`` gives —
    but the move itself: how many voices were carried, how many arrive exactly as
    programmed and how many do not, and where the register of the losses is.  A
    bank carries its own report beside it, so the rows are few and each one names
    both files; sixty voice files are a list, and the list is ``-q``.
    """
    levels = {"exact": 0, "close": 0, "lossy": 0}
    voices = bundle.voices if selected_voices is None else selected_voices
    for voice in voices:
        supplement = bundle.supplement_for(voice)
        if supplement is not None:
            levels[supplement.portability().level] += 1
    portability = (
        f"{levels['exact']} exact, {levels['close']} close, {levels['lossy']} lossy"
        if any(levels.values())
        else ""
    )
    unknown = len(voices) - sum(levels.values())
    if portability and unknown:
        portability += f", {unknown} unknown"
    conversion = (f"pitch EG {peg}" if portability else
                  "no DX7II supplement · voice data unchanged")
    if portability and picked and kind == "performances":
        # Performance slots do not identify voice slots.
        portability = f"the dump: {portability}"

    # a destination can be longer than the report: the heading wraps like prose
    lines = textwrap.wrap(
        f"CONVERT  {path.name} → {out}",
        REPORT_WIDTH,
        subsequent_indent=" " * 9,
        break_on_hyphens=False,
    )
    written = [item for item in paths if item.suffix == ".syx"]
    # the parameter change file is a `.syx` too, and it is neither a bank, nor a
    # voice, nor the source: it has its own row
    changes = [item for item in written if item.parent.name.endswith("function-params")]
    written = [item for item in written if item not in changes]
    # one row per folder of the run; a performance folder's own is inside it
    settings: dict[Path, int] = {}
    for item in changes:
        if item.parent.name.endswith("--function-params"):
            settings[item.parent] = settings.get(item.parent, 0) + 1
    if kind in ("banks", "package"):
        # the banks of the run are named `<stem>_<first>-<last>.syx`; a package also
        # carries a copy of the source, which is not a bank
        banks = [item for item in written if re.search(r"_\d+-\d+\.syx$", item.name)]
        others = [item for item in written if item not in banks]
        head = f"  {plural(len(banks), 'bank')} · {plural(len(bundle.voices), 'voice')}"
        lines.extend(_wrapped(" · ".join([head] + ([portability] if portability else []))))
        if peg:
            lines.append(f"  {conversion}")
        if banks:
            lines.append("")
        names = [_relative(item, out) for item in banks + others]
        width = max((len(name) for name in names), default=0)
        for item in banks:
            register = item.with_suffix(".txt")
            rest = _bank_slots(item.name, len(bundle.voices))
            if register.exists():
                # beside the bank, so the row says the name and not the folder again
                rest += f" · the register: {register.name}"
            lines.extend(_tree_row(_relative(item, out), width, rest))
        for item in others:
            lines.extend(
                _tree_row(
                    _relative(item, out),
                    width,
                    "the source, and its report: " + item.with_suffix(".txt").name,
                )
            )
        readme = out / path.stem / "README.txt"
        if readme.exists():
            lines.extend(_tree_row(_relative(readme, out), width, "what the folder is"))
        lines.extend(_setting_rows(settings, out))
        return "\n".join(lines)

    if kind == "voices":
        head = f"  {plural(len(written), 'voice file')}"
        if picked:
            # `7 voice files from 10 voices · slots 1-7`: the files are not the voices
            # when slots were picked, and two voices of one name and one content share
            # one file (the only other cause would be a portability filter, and there is
            # none)
            if len(voices) != len(written):
                head += f" from {plural(len(voices), 'voice')}"
            head += f" · {picked}"
        elif len(bundle.voices) != 1:
            shared = len(bundle.voices) - len(written)
            head += f" from {plural(len(bundle.voices), 'voice')}"
            if shared > 0:
                head += f" ({shared} share a file)"
    else:
        # one folder per performance, always: a performance is a unit, so the count of
        # folders is the count of the performances asked for and no second number can
        # differ from it (no filter removes any)
        folders = {item.parent for item in written}
        head = f"  {plural(len(folders), 'folder')}, one per performance"
        if picked:
            head += f" · {picked}"
    # the head wraps like every other line: a long `--slot` list
    # of disjoint numbers reaches 109 columns for thirteen slots
    lines.extend(_wrapped(" · ".join([head] + ([portability] if portability else []))))
    if peg:
        lines.append(f"  {conversion}")
    # the register of the run sits in -o; the per-folder ones are inside the
    # folders, and the index names them
    registers = [item for item in paths if item.suffix == ".txt" and item.parent == out]
    if registers or settings:
        lines.append("")
        for item in registers:
            lines.extend(_wrapped(f"  the register: {_relative(item, out)}"))
        lines.extend(_setting_rows(settings, out))
    return "\n".join(lines)


def _wrapped(text: str, indent: int = 2) -> list[str]:
    """One row of the tree, broken at the report width and never at a hyphen.

    A dump can be called anything, and the row of a bank names two files.  The
    columns stay where they are and the sentence continues below them: a line left
    long is broken by the terminal at an arbitrary column, and the rows around it
    lose their alignment.
    """
    return textwrap.wrap(
        text, REPORT_WIDTH, subsequent_indent=" " * indent, break_on_hyphens=False
    )


def _tree_row(name: str, width: int, rest: str) -> list[str]:
    """`  <name>  <rest>`, with the description hanging under its own column.

    The description is packed by its own ` · ` pieces, so a break never falls
    between a label and the file it names (`the register:` and the name stay
    together); a single piece longer than the column is the only thing broken
    inside, because then there is nowhere else to put it.
    """
    lead = f"  {name.ljust(width)}  "
    lines: list[str] = []
    current = lead
    placed = False
    for segment in rest.split(" · "):
        piece = segment if not placed else f" · {segment}"
        if placed and len(current) + len(piece) > REPORT_WIDTH:
            lines.append(current)
            current = " " * len(lead) + segment
        else:
            current += piece
            placed = True
    lines.append(current)
    row: list[str] = []
    for line in lines:
        row.extend(_wrapped(line, indent=len(lead)) if len(line) > REPORT_WIDTH else [line])
    return row


def _relative(item: Path, out: Path) -> str:
    """A written file as the reader will look for it: below `-o` when it is."""
    try:
        return str(item.relative_to(out))
    except ValueError:
        return str(item)


def _bank_slots(name: str, total: int) -> str:
    """`32 voices · slots 1-32` for a bank file, read from its own name."""
    match = re.search(r"_(\d+)-(\d+)\.syx$", name)
    if not match:
        return plural(total, "voice")
    first, last = int(match.group(1)), int(match.group(2))
    return f"{plural(last - first + 1, 'voice')} · slots {first}-{last}"
