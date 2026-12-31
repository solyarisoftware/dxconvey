"""`dxconvey memory`: the structure of the instrument, in Yamaha's words.

The right half of the DX7II voice is **generated** from `dx7.AMEM_FIELDS`, the table
`convert` reads; these tests hold the two together, and the left half to the byte count
the manual publishes.
"""
from __future__ import annotations

import pathlib
import re

import pytest

from dxconvey import dx7, memory, sysex
from dxconvey.cli import main


def test_the_voice_effect_box_is_the_table_convert_reads():
    """One table, two figures: every group of the supplement, and the sum of its fields."""
    groups = memory.effect_groups()
    assert [name for name, _, _ in groups] == list(dict.fromkeys(
        field.group for field in dx7.AMEM_FIELDS))
    assert sum(count for _, count, _ in groups) == len(dx7.AMEM_FIELDS)
    for name, count, verdict in groups:
        assert count and verdict, name
        # the verdict is `convert`'s own sentence, never an invented one
        assert verdict == "each field has its own" or verdict in {
            field.dx7 for field in dx7.AMEM_FIELDS if field.group == name
        }


def test_the_figures_keep_the_measure_of_a_drawing(capsys):
    """Every line of the three figures is inside the sheet, and they say their numbers."""
    for kind in memory.KINDS:
        assert main(["instrument", "memory", kind]) == 0
        out = capsys.readouterr().out
        assert max(len(line) for line in out.splitlines()) <= memory.WIDTH, kind
        # the drawings draw a box or an arrow; `data` is a table of the twelve blocks
        if kind != "data":
            assert "│" in out or "▶" in out, kind
    # the numbers the manual publishes, and the ones the register of convert uses
    assert main(["instrument", "memory", "voice"]) == 0
    out = capsys.readouterr().out
    assert "155" in out and "128" in out and "35" in out
    assert "Voice data" in out and "Voice Effect data" in out
    assert "the DX7 voice" not in out.lower(), "Yamaha's words, not ours"


def test_a_bare_verb_answers_and_quiet_is_one_row_per_kind(capsys):
    assert main(["instrument", "memory"]) == 0
    full = capsys.readouterr().out
    for kind in memory.KINDS:
        assert memory.KINDS[kind]().splitlines()[0] in full
    assert main(["-q", "instrument", "memory"]) == 0
    quiet = capsys.readouterr().out.strip().splitlines()
    assert len(quiet) == len(memory.KINDS)
    assert all(len(line) <= memory.WIDTH for line in quiet)


def test_the_kind_is_a_word_and_a_wrong_one_keeps_the_little_names(capsys):
    assert main(["instrument", "memory", "nonsense"]) == 2
    err = capsys.readouterr().err
    assert "voice" in err and "performance" in err and "data" in err


def test_the_figure_holds_every_field_of_the_table(tmp_path, capsys):
    """Nothing the ACED table declares is missing from the figure, and nothing invented.

    The rows are generated, so a field added to `dx7.AMEM_FIELDS` appears with no line of
    code — and this is the test that fails if one stops appearing.
    """
    assert main(["instrument", "memory", "voice"]) == 0
    out = " ".join(capsys.readouterr().out.split())
    for field in dx7.AMEM_FIELDS:
        word = field.label.rsplit(" OP", 1)[0] if "_op" in field.name else field.label
        assert word.split()[0].lower() in out.lower(), field.name
    # the bytes that carry nothing are named as such, not left out
    assert "reserved" in out


def test_the_page_of_the_memory_names_every_block_and_the_command_agrees(capsys):
    """`docs/instrument/memory.md` lists the twelve blocks, with the sizes of the code."""
    page = (pathlib.Path(__file__).resolve().parents[1]
            / "docs" / "instrument" / "memory.md").read_text(encoding="utf-8")
    assert main(["instrument", "memory", "data"]) == 0
    out = capsys.readouterr().out
    for abbr, _what, size, _tool in memory.BLOCKS:
        assert f"`{abbr}`" in page, abbr
        assert abbr in out and size in out, abbr


def test_details_prints_one_row_per_field_and_nothing_for_the_tables(capsys):
    """`--details` is the ACED one field at a time, with the mask that finds it.

    The block is byte packed: several fields share a byte, so the offset alone does not
    say where a parameter is — the mask does.  A kind that has no bytes to open refuses
    the option instead of ignoring it.
    """
    assert main(["instrument", "memory", "voice", "--details"]) == 0
    out = capsys.readouterr().out
    assert "one field at a time" in out
    for field in dx7.AMEM_FIELDS:
        assert f"0x{field.mask:02X}/{field.shift}" in out, field.name
    assert main(["instrument", "memory", "data", "--details"]) == 2
    err = " ".join(capsys.readouterr().err.split())
    assert "adds nothing to `instrument memory data`" in err


def test_the_operator_rows_tile_the_twenty_one_bytes():
    """The offsets of a VCED operator are 0-20 with no hole and no overlap.

    The table says where each parameter of an operator lives (`dx7.unpack_vced` is what
    gives each one a byte of its own); a row added, dropped or mistyped would leave a
    byte unexplained, so the shape is measured instead of trusted.
    """
    seen: list[int] = []
    for _what, _range, offset in memory.OPERATOR_FIELDS:
        low, _, high = offset.partition("-")
        first, last = int(low.lstrip("+")), int((high or low).lstrip("+"))
        seen.extend(range(first, last + 1))
    assert seen == list(range(21)), seen


def test_the_page_names_the_blocks_in_the_words_of_the_command():
    """A block has one name, and the page takes it from `memory.BLOCKS`.

    The twelve rows of the page are a copy of the table the command prints, and a copy
    drifts: it did, with `Performance edit buffer` against `Performance Parameters`.  So
    the words of the page are compared with the words of the figure, and `read` and
    `writes` are left free because the page says `reads; convert writes` where the figure
    says `reads · writes`.
    """
    page = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "instrument" / "memory.md").read_text(encoding="utf-8")
    for abbr, what, size, tool in memory.BLOCKS:
        row = next(line for line in page.splitlines() if line.startswith(f"| `{abbr}` |"))
        assert what in row, (abbr, row)
        assert size in row, (abbr, row)
        assert ("names only" in row) == (tool == "names only"), (abbr, row)
        # the page and the command agree on what is written, and `names only`
        # is not said of a block whose fields a figure prints
        assert ("writes" in row) == ("writes" in tool), (abbr, row)


def _message(fmt: int, data: bytes) -> bytes:
    """One dump message, framed and checksummed the way a DX7II file carries it."""
    return (
        bytes([0xF0, 0x43, 0, fmt, len(data) >> 7, len(data) & 127])
        + data
        + bytes([sysex.checksum(data), 0xF7])
    )


def _synthetic_dump(tmp_path):
    """A file of 32 voices with their supplement: the shape `convert` reads."""
    blob = _message(6, bytes(dx7.INIT_SUPPLEMENT) * 32) + _message(
        9, bytes(dx7.INIT_VOICE) * 32
    )
    path = tmp_path / "source.syx"
    path.write_bytes(blob)
    return path


def test_the_blocks_convert_writes_are_the_blocks_it_is_said_to_write(tmp_path, capsys):
    """`writes` is measured against `convert`, not asserted in prose.

    `VMEM` is not the only written block: `convert voices` writes one file per voice
    holding the converted `VCED` with the source's `ACED` beside it.  The two runs decide
    the column now: what `convert` puts in the files is the set the table calls written.
    """
    path = _synthetic_dump(tmp_path)
    written: set[str] = set()
    assert main(["convert", "voices", str(path), "-o", str(tmp_path / "voices")]) == 0
    capsys.readouterr()
    for file in (tmp_path / "voices").glob("*.syx"):
        written |= {message.abbr for message in sysex.parse(file.read_bytes()).messages}
    assert {"VCED", "ACED"} <= written, written

    banks: set[str] = set()
    assert main(["convert", "banks", str(path), "-o", str(tmp_path / "banks")]) == 0
    capsys.readouterr()
    for file in (tmp_path / "banks").glob("*.syx"):
        banks |= {message.abbr for message in sysex.parse(file.read_bytes()).messages}
    assert "VMEM" in banks, banks

    declared = {abbr for abbr, _what, _size, tool in memory.BLOCKS if "writes" in tool}
    assert declared == written | banks == {"VCED", "ACED", "VMEM"}, (declared, written, banks)


def test_the_block_a_figure_prints_field_by_field_is_not_names_only():
    """A block whose bytes a figure prints cannot be called `names only`.

    A table saying `PCED names only` beside the figure that prints its twenty-six
    fields would contradict it.  The names are read from the titles of the figures themselves, so
    a figure added later brings its block under the same check.
    """
    printed: set[str] = set()
    for kind in ("voice", "performance"):
        for line in memory.KINDS[kind]().splitlines():
            if "│ " not in line:
                continue
            cell = line.split("│ ")[1]
            if " · " in cell:
                printed.add(cell.split(" · ")[0].strip())
    assert {"VCED", "AMEM", "PCED"} <= printed, printed
    for abbr, _what, _size, tool in memory.BLOCKS:
        assert abbr not in printed or tool != "names only", abbr


def test_every_arrow_of_the_legend_is_at_one_column():
    """One column for the arrows, or the legend reads as three separate sentences.

    Arrows at three different columns read as three separate sentences.
    """
    arrows = {line.index("▶") for line in memory.map().splitlines() if "▶" in line}
    assert arrows == {memory.ARROW}, arrows


def test_every_block_of_the_family_is_named_in_the_map():
    """A drawing of how the blocks stand to each other names all twelve, or says why not.

    A block in no line of the figure, `SYS` included, makes it partial without saying so.
    The name is matched as a word, because `MTE` lives inside `MTMEM`.
    """
    figure = memory.map()
    for abbr, _what, _size, _tool in memory.BLOCKS:
        found = re.search(rf"(?<![A-Z0-9]){abbr}(?![A-Z0-9])", figure)
        assert found, abbr


def test_the_map_draws_both_compositions():
    """A voice composes of two blocks and a performance of one, and both are drawn.

    `VCED + ACED → VMEM + AMEM` alone would say that everything in this instrument
    comes in pairs: `PCED → PMEM`, the everyday block of `convert performances`, is
    drawn too.
    """
    figure = memory.map()
    assert "PCED · 61 B" in figure and "PMEM · 1,642 B" in figure, figure
    assert "VCED · 155 B" in figure and "ACED · 49 B" in figure, figure
    # the sizes the messages declare, not the payload: 32 × 51 + the ten-byte name
    assert "1,642 B" in figure and "32 of them under one name" in figure, figure


def test_the_rows_of_the_aced_tile_the_thirty_five_bytes():
    """Every byte of the block appears in a row, and `reserved` is the one for 25.

    The rows come from `effect_rows()`, whose place is now a bare range (`1-3`, not
    `bytes 1-3`): the head of the column says `byte`, and a cell that repeats it is a
    second vocabulary for one column.
    """
    seen: set[int] = set()
    for _label, _rng, place in memory.effect_rows():
        low, _, high = place.partition("-")
        # the rows overlap where a byte carries several parameters, by design: what has
        # to hold is that no byte of the block is left out, `reserved` included
        seen |= set(range(int(low), int(high or low) + 1))
    assert seen == set(range(35)), sorted(seen)


def test_no_cell_of_a_table_is_blank_and_the_byte_column_ends_on_one_column():
    """A5 and A7: no invisible ink, and the numeric column is right-aligned.

    A blank cell reads as a missing value; a left-aligned byte column leaves the
    one-byte rows in the air.
    """
    for kind in ("voice", "performance"):
        for line in memory.KINDS[kind]().splitlines():
            if "│" not in line or line.lstrip()[0] in "┌├└":
                continue
            cells = line.split("│")
            assert len(cells) == 5, line
            assert cells[1].strip() and cells[2].strip(), line
            assert cells[3].strip(), line
            # right-aligned: the last character of the field sits against its padding
            assert cells[3][-2] != " ", line


def test_the_sentence_on_the_packed_bytes_is_the_table():
    """The sentence counts `dx7.AMEM_FIELDS`, so a field added cannot leave it behind."""
    packed = memory.packed_bytes()
    assert packed, packed
    busiest = max(packed, key=lambda offset: packed[offset])
    figure = " ".join(memory.voice().split())
    assert f"{len(packed)} of its 35 bytes carry more than one parameter" in figure
    assert f"byte {busiest} carries {packed[busiest]} of them" in figure


def test_the_performance_gives_every_field_a_byte_of_its_own():
    """The 51 bytes are 26 rows, one after the other, with no byte shared.

    That is why `--details` is refused on this kind: a table of fields with a mask
    would print the same 26 rows, because there is no mask to find anything with.
    """
    seen: list[int] = []
    for _label, _rng, place in memory.PERFORMANCE_LAYOUT:
        low, _, high = place.partition("-")
        seen.extend(range(int(low), int(high or low) + 1))
    assert seen == list(range(51)), seen
    assert len(memory.PERFORMANCE_LAYOUT) == 26


def test_details_is_refused_on_the_performance(capsys):
    """An option that cannot change the answer exits 2 and says why."""
    assert main(["instrument", "memory", "performance", "--details"]) == 2
    err = " ".join(capsys.readouterr().err.split())
    assert "every field one of its own" in err
    assert "`instrument memory performance`" in err


def test_quiet_takes_no_details(capsys):
    """`-q` is the outermost depth: `--details` cannot add a row to it.

    Dropped in silence, `-q instrument memory voice --details` would answer exactly as
    without the flag: an option that cannot change the answer is refused by name.
    """
    for argv in (
        ["-q", "instrument", "memory", "--details"],
        ["-q", "instrument", "memory", "voice", "--details"],
    ):
        assert main(argv) == 2, argv
        err = " ".join(capsys.readouterr().err.split())
        assert "-q prints one row per kind: it takes no --details" in err, argv


def test_the_three_refusals_of_details_say_the_reason_of_their_own_kind(capsys):
    """One opening for the three kinds that take no `--details`, and a reason each.

    The opening names what the option needs — a block whose fields share a byte — and
    each kind adds what *it* is instead: `data` opens no block, `map` shows how the
    blocks stand and not what is inside one, the performance gives every field a byte
    of its own.  One generic sentence for `data` and `map` would name neither of them.
    """
    opening = "--details needs a block whose fields share a byte:"
    reasons = {
        "data": "lists the blocks and opens none of them",
        "map": "not what is inside one",
    }
    for kind, reason in reasons.items():
        assert main(["instrument", "memory", kind, "--details"]) == 2
        err = " ".join(capsys.readouterr().err.split())
        assert err.startswith(f"dxconvey: {opening}"), err
        assert reason in err, (kind, err)
        assert f"adds nothing to `instrument memory {kind}`" in err, (kind, err)


def test_quiet_prints_a_written_line_for_every_kind(capsys):
    """`-q` is one row per kind, and the row is a line written for that depth.

    The first physical line of the figure is not such a line: `voice` would end at
    `packed in a`, a sentence cut where the wrap happens to fall.
    A line that ends on a word no sentence ends on is the defect, and it is measured.
    """
    dangling = {"a", "an", "the", "of", "in", "and", "with", "by", "to", "for", "on",
                "at", "or", "is", "are", "as", "than", "from", "that"}
    for kind, title in memory.TITLES.items():
        assert "\n" not in title and title == title.strip(), kind
        assert len(title) <= memory.WIDTH, kind
        assert title.split()[-1].lower().strip(".,;:") not in dangling, (kind, title)
    assert main(["-q", "instrument", "memory"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        memory.TITLES[kind] for kind in memory.KINDS
    ]


def test_quiet_of_one_kind_is_the_same_row(capsys):
    """The bare verb and the one kind agree: one item, one line."""
    for kind, title in memory.TITLES.items():
        assert main(["-q", "instrument", "memory", kind]) == 0
        assert capsys.readouterr().out.strip() == title, kind


def test_the_universal_blocks_are_named_one_way_in_the_code_and_the_sheets():
    """One vocabulary for the blocks the figures print.

    The code called them `MTEB`, `MTEM0`, `MTEM1`, `MTEC`, `FSEB`, `FSEM`; the documents
    and the figures of `instrument memory` call them `MTE`, `MTMEM`, `MTC`, `FKSE`,
    `FKSC`.  The documented set wins, and the second one must not survive as a constant:
    `Message.abbr` is what reaches a reader, so a name in `LM_SIGNATURES` is a name the
    tool prints.
    """
    documented = {abbr for abbr, _what, _size, _tool in memory.BLOCKS}
    dx7ii = {
        signature: entry
        for signature, entry in sysex.LM_SIGNATURES.items()
        if signature not in sysex.UNREAD_MACHINES
    }
    assert {entry[0] for entry in dx7ii.values()} == {
        "PCED", "PMEM", "SYS", "MTE", "MTMEM", "MTC", "FKSE", "FKSC"
    }
    for signature, (abbr, _title, _size) in dx7ii.items():
        assert abbr in documented, (signature, abbr)
    assert not {entry[0] for entry in sysex.LM_SIGNATURES.values()} & {
        "MTEB", "MTEM0", "MTEM1", "MTEC", "FSEB", "FSEM"
    }


def test_a_universal_dump_prints_the_documented_names():
    """The five names reach the sheet: `show sysex` of a file of universal blocks."""
    blob = b"".join(
        _message(0x7E, signature + bytes(size - 10))
        for signature, size in (
            (b"LM  MCRYE_", 266), (b"LM  MCRYM0", 266), (b"LM  MCRYM1", 266),
            (b"LM  FKSYE_", 502), (b"LM  8973S_", 112),
        )
    )
    dump = sysex.parse(blob)
    assert [message.abbr for message in dump.messages] == [
        "MTE", "MTMEM", "MTMEM", "FKSE", "SYS"
    ]
