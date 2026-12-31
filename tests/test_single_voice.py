"""Class A: the single voice dump, and what the tool does with one.

A `.syx` that holds one voice — a `0x00` VCED message, on a DX7II beside its
`0x05` ACED — is **class A** of `docs/instrument/sysex-files.md` §4: the shape a single voice
is published in.  These tests pin the two halves of it: `show` reads it and
`convert voices` writes it; and the coordinate it does *not* have — a DX7II slot
number — is reported as absent instead of invented.
"""

from __future__ import annotations

import pytest

from dxconvey import dx7, sysex
from dxconvey.bundle import Bundle
from dxconvey.cli import main
from dxconvey.convert import SourceError, convert_voice, convert_voices, voice_slug
from synthetic import change_stream


def message(fmt: int, data: bytes, channel: int = 0) -> bytes:
    if fmt == 5 and len(data) == dx7.SUPPLEMENT_SIZE:
        data = dx7.unpack_aced(data)
    return (
        bytes([0xF0, 0x43, channel, fmt, len(data) >> 7, len(data) & 0x7F])
        + data
        + bytes([sysex.checksum(data), 0xF7])
    )


def a_voice(name: str = "Reed-3", *, level: int = 70) -> bytes:
    """A programmed voice: the factory template with a name and a level of its own."""
    voice = bytearray(dx7.INIT_VOICE)
    voice[118:128] = name.encode("ascii").ljust(10, b" ")[:10]
    voice[14] = level
    return bytes(voice)


def a_supplement() -> bytes:
    """A supplement that gives both rules something to do.

    `amem[4] = 2` is the pitch EG range (one octave, so R2 rescales the levels) and
    `amem[1] = 7` is the AMS of OP6 (it saturates to 3, so R1 rewrites the bits).
    """
    amem = bytearray(dx7.INIT_SUPPLEMENT)
    amem[4] = 2
    amem[1] = 7
    return bytes(amem)


def voice_dump(
    tmp_path, *, name: str = "Reed-3", supplement: bool = True, order: str = "vced-first"
):
    """One voice as a file: what a DX7 or a DX7II sends when one voice is asked for."""
    messages = [message(0x00, dx7.unpack_vced(a_voice(name)))]
    if supplement:
        messages.append(message(0x05, a_supplement()))
    if order == "aced-first":
        messages.reverse()
    path = tmp_path / "single.syx"
    path.write_bytes(b"".join(messages))
    return path


def bank_dump(tmp_path, records: bytes, name: str = "bank.syx"):
    """A VMEM file from 128-byte records, one message per 32 voices."""
    assert len(records) % (dx7.VOICE_SIZE * 32) == 0
    path = tmp_path / name
    path.write_bytes(
        b"".join(
            message(0x09, records[start : start + dx7.VOICE_SIZE * 32])
            for start in range(0, len(records), dx7.VOICE_SIZE * 32)
        )
    )
    return path


# --- what the file is ---------------------------------------------------------


@pytest.mark.parametrize(("order", "expected"), [("vced-first", 1), ("aced-first", 1)])
def test_vced_and_aced_pair_by_type_not_by_order(tmp_path, order, expected):
    """The sources disagree on which message comes first, so neither order decides.

    The TX81Z report says VCED then ACED, DXConvert's format list writes
    ``ACED+VCED``, and the bank-level analogue is ``AMEM`` before
    ``VMEM``: the pair is joined by type (docs/instrument/sysex-files.md §5).
    """
    bundle = Bundle.from_file(voice_dump(tmp_path, order=order))
    assert bundle.ok
    assert bundle.classification == "voice dump (1 × VCED + 1 × ACED, 1 voice)"
    voice = bundle.voices[0]
    supplement = bundle.supplement_for(voice)
    assert supplement is not None
    assert len(bundle.standalone_supplements) == expected
    assert supplement.raw == dx7.unpack_aced(a_supplement()) and not supplement.is_init


def test_a_voice_dump_has_no_slot_and_reports_the_absence(tmp_path):
    """The file says what the voice is, not where it lives (docs/instrument/sysex-files.md §4)."""
    bundle = Bundle.from_file(voice_dump(tmp_path))
    voice = bundle.voices[0]
    assert voice.standalone
    assert voice.global_slot == 0
    assert voice.slot_label == "-"
    assert voice.position == 1
    assert voice.name == "Reed-3"
    assert bundle.voice_banks == []
    assert bundle.stats()["voice_dumps"] == 1
    assert bundle.stats()["voice_slots"] == 1
    assert bundle.stats()["supplement_records"] == 1


def test_a_voice_without_its_aced_is_a_voice_and_a_missing_supplement(tmp_path):
    """Not having the 35 bytes is not the same as having nothing to say in them."""
    bundle = Bundle.from_file(voice_dump(tmp_path, supplement=False))
    assert bundle.classification == "voice dump (1 × VCED, 1 voice)"
    assert bundle.supplement_for(bundle.voices[0]) is None
    assert bundle.standalone_supplements == []
    assert bundle.stats()["supplement_records"] == 0


def test_one_slot_of_a_bank_is_not_standalone(tmp_path):
    """Standalone is a property of a voice dump, not of a voice: banks keep their slots."""
    bundle = Bundle.from_file(bank_dump(tmp_path, a_voice() + dx7.INIT_VOICE * 31))
    assert [v.standalone for v in bundle.voices] == [False] * 32
    assert bundle.voices[0].global_slot == 1
    assert bundle.voices[31].global_slot == 32
    assert bundle.voices[0].slot_label == "1"


def test_several_vceds_in_one_file_keep_the_position_among_them(tmp_path):
    """A repair tool's 4,960-byte output is 32 VCED messages: they cannot share a slot."""
    path = tmp_path / "many.syx"
    path.write_bytes(
        b"".join(
            message(0x00, dx7.unpack_vced(a_voice(f"Voice {i + 1:>4}")))
            for i in range(32)
        )
    )
    bundle = Bundle.from_file(path)
    assert bundle.classification == "voice dump (32 × VCED, 32 voices)"
    assert [v.position for v in bundle.voices] == list(range(1, 33))
    assert {v.global_slot for v in bundle.voices} == {0}


def test_a_voice_dump_beside_a_bank_is_a_partial_dump(tmp_path):
    """Class A and class B in one file: the name must not claim either alone."""
    path = tmp_path / "mixed.syx"
    path.write_bytes(
        message(0x09, dx7.INIT_VOICE * 32) + message(0x00, dx7.unpack_vced(a_voice()))
    )
    bundle = Bundle.from_file(path)
    assert bundle.classification.startswith("partial DX7II dump")
    assert "1 voice bank " in bundle.classification
    assert "1 single voice dump " in bundle.classification
    assert len(bundle.voices) == 33


def test_the_inventory_names_the_count_of_banks(tmp_path, capsys):
    """Four VMEM messages are a cartridge written out in DX7 mode, not one bank."""
    one = bank_dump(tmp_path, dx7.INIT_VOICE * 32, "one.syx")
    four = bank_dump(tmp_path, dx7.INIT_VOICE * 128, "four.syx")
    assert main(["-q", "show", str(one)]) == 0
    assert capsys.readouterr().out == "one.syx: DX7 (mk1) voice bank dump\n"
    assert main(["-q", "show", str(four)]) == 0
    assert capsys.readouterr().out == (
        "four.syx: DX7 (mk1) voice bank dump, 4 banks (128 voices)\n"
    )


# --- what the tool does with it ----------------------------------------------


def test_show_voice_draws_the_sheet_of_a_voice_dump(tmp_path, capsys):
    path = voice_dump(tmp_path)
    assert main(["show", "voice", str(path), "--sheet"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("VOICE · Reed-3\n")
    assert "VOICE 0" not in out
    assert "algorithm" in out
    assert "ADDITIONAL PARAMETERS" not in out  # portability owns the transfer explanation


def test_show_voice_brief_prints_a_dash_where_a_bank_has_a_slot(tmp_path, capsys):
    assert main(["show", "voice", str(voice_dump(tmp_path))]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("slot name")
    assert lines[-1].startswith("   - Reed-3")


def test_show_voice_describe_reads_the_supplement_beside_it(tmp_path, capsys):
    """`--describe` says what a DX7 loses, and it must find the ACED to say it."""
    path = voice_dump(tmp_path)
    assert main(["show", "voice", str(path), "--describe"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("VOICE · Reed-3\n")
    # the same voice read from a file without the ACED reaches a different verdict
    plain = voice_dump(tmp_path, supplement=False, order="vced-first")
    assert main(["show", "voice", str(plain), "--describe"]) == 0
    assert capsys.readouterr().out.startswith("VOICE · Reed-3\n")


def test_show_portability_shows_what_the_aced_changes(tmp_path, capsys):
    path = voice_dump(tmp_path)
    assert main(["show", "portability", str(path)]) == 0
    out = capsys.readouterr().out
    assert "amplitude modulation sensitivity (AMS)" in out
    assert "pitch EG" in out


def test_slot_selects_the_position_in_a_voice_dump(tmp_path, capsys):
    """A number in `--slot` means the slot in a bank and the position in a dump."""
    path = voice_dump(tmp_path)
    assert main(["show", "voice", str(path), "--slot", "1"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("slot name")
    assert lines[-1].startswith("   - Reed-3")
    # 2 is inside the instrument's range (1-64) and outside this file's: the
    # filter is right, and the answer is "none"
    assert main(["show", "voice", str(path), "--slot", "2"]) == 1
    assert "no voice matches --slot 2" in capsys.readouterr().err


def test_conversion_reads_a_voice_dump_without_a_supplement(tmp_path):
    """No ACED beside the voice: the 128 bytes are preserved and the loss is unknown."""
    voice = Bundle.from_file(voice_dump(tmp_path, supplement=False)).voices[0]
    raw, notes = convert_voice(voice, None)
    assert raw == voice.raw
    assert notes == [
        "Supplement absent: the voice is kept as it is; DX7II losses unknown."
    ]


def test_convert_voices_writes_one_voice_and_its_register(tmp_path, capsys):
    path = voice_dump(tmp_path)
    out = tmp_path / "out"
    assert main(["convert", "voices", str(path), "-o", str(out)]) == 0
    assert sorted(p.name for p in out.iterdir()) == [
        "single_Reed-3.syx",
        "single_voices.txt",
    ]
    payload = (out / "single_Reed-3.syx").read_bytes()
    # VCED and the ACED beside it: the two messages a DX7II sends for one voice.
    assert len(payload) == 220
    dump = sysex.parse(payload)
    assert dump.ok
    assert [m.abbr for m in dump.messages] == ["VCED", "ACED"]
    assert [m.declared_size for m in dump.messages] == [dx7.VCED_SIZE, dx7.ACED_SIZE]

    # The file holds the *converted* voice: AMS and the pitch EG levels are mapped.
    source = Bundle.from_file(path)
    voice = source.voices[0]
    expected, notes = convert_voice(voice, source.supplement_for(voice))
    assert notes, "the synthetic supplement is there to exercise R1 and R2"
    back = Bundle.from_file(out / "single_Reed-3.syx")
    assert dx7.unpack_vced(back.voices[0].raw) == dx7.unpack_vced(expected)
    assert back.voices[0].standalone and back.voices[0].slot_label == "-"

    # And it explains its own conversion: the ACED is there, and converting the
    # export again changes nothing (the two remapped fields are neutral in it).
    again, _ = convert_voice(back.voices[0], back.supplement_for(back.voices[0]))
    assert again == expected, "converting an exported voice must be idempotent"
    assert back.supplement_for(back.voices[0]) is not None

    register = (out / "single_voices.txt").read_text(encoding="utf-8")
    flat = " ".join(register.split())  # the report wraps, so compare unwrapped
    assert f"source dump {path.name}" in flat
    assert "voices exported 1" in flat
    assert "files written 1" in flat
    assert "\nsingle_Reed-3.syx\n" in register
    assert "position 1 of the file (a voice dump has no slot number)" in flat
    # both set fields are remapped and land coarser, so nothing is lost: "close"
    assert "close · remapped AMS, pitch EG" in flat
    assert "not a verified acoustic" in flat
    assert str(path) not in capsys.readouterr().out  # the source path is not a result


def test_export_without_a_supplement_is_a_plain_163_byte_vced(tmp_path):
    """Nothing to say in the 35 bytes: the file is the single message a DX7 wants."""
    path = voice_dump(tmp_path, supplement=False)
    out = tmp_path / "out"
    assert main(["convert", "voices", str(path), "-o", str(out)]) == 0
    payload = (out / "single_Reed-3.syx").read_bytes()
    assert len(payload) == 163
    assert [m.abbr for m in sysex.parse(payload).messages] == ["VCED"]


def test_convert_voices_on_a_bank_names_the_machine_and_the_slot(tmp_path):
    """Preserve the slot without guessing the machine from an absent supplement."""
    bank_dump(tmp_path, a_voice("Glass Bell") + dx7.INIT_VOICE * 31)
    out = tmp_path / "out"
    assert main(["convert", "voices", str(tmp_path / "bank.syx"), "-o", str(out)]) == 0
    assert (out / "bank_Glass-Bell.syx").exists()
    register = (out / "bank_voices.txt").read_text(encoding="utf-8")
    assert "source slot 1 · position 1 in its bank" in register
    assert "DX7II slot" not in register

    # a source with its supplement beside it is a DX7II one, and a voice dump has
    # no slot number at all: the register says the position in the file
    (tmp_path / "with-supplement").mkdir()
    dump = voice_dump(tmp_path / "with-supplement")
    assert main(["convert", "voices", str(dump), "-o", str(tmp_path / "out2")]) == 0
    other = next((tmp_path / "out2").glob("*_voices.txt")).read_text(encoding="utf-8")
    assert "position 1 of the file (a voice dump has no slot number)" in " ".join(other.split())


def test_convert_voices_collapses_one_sound_and_numbers_a_clash(tmp_path):
    """docs/tool/convert-requirements.md §5: same name and same content is one file; a clash gets a suffix."""
    twin = a_voice("Twin84")
    first = a_voice("Laments", level=40)
    second = a_voice("Laments", level=90)  # same name, another sound
    records = twin + twin + first + second + dx7.INIT_VOICE * 28
    bank_dump(tmp_path, records)
    out = tmp_path / "out"
    assert main(["convert", "voices", str(tmp_path / "bank.syx"), "-o", str(out)]) == 0
    assert sorted(p.name for p in out.glob("*.syx")) == [
        "bank_INIT-VOICE.syx",
        "bank_Laments-2.syx",
        "bank_Laments.syx",
        "bank_Twin84.syx",
    ]
    register = (out / "bank_voices.txt").read_text(encoding="utf-8")
    assert "voices exported           32" in register
    assert "files written             4" in register
    # one duplicate name+content (the twin) and 27 factory slots, each named
    assert register.count("identical to") == 28
    # ... and the register says *which* voice is the twin, as the contract asks.
    # The value wraps, so the two halves are checked separately.
    assert any(
        line.startswith("    identical to")
        and "slot 1 (position 1 in its bank)" in line
        for line in register.splitlines()
    )
    assert "same name, same" in register and "bytes — one file, not two" in register
    assert register.count("\nbank_Laments.syx\n") == 1
    assert register.count("\nbank_Laments-2.syx\n") == 1


def test_a_name_that_differs_only_in_case_is_a_clash(tmp_path):
    """The same file name has to mean the same file on every filesystem.

    On a case-insensitive one — macOS, Windows — `LAMENTS.syx` and `Laments.syx`
    would be one file, so the rule is applied everywhere and the export does not
    depend on where it runs (docs/tool/convert-requirements.md §5).
    """
    records = (
        a_voice("LAMENTS", level=40)
        + a_voice("Laments", level=90)
        + dx7.INIT_VOICE * 30
    )
    bank_dump(tmp_path, records)
    out = tmp_path / "out"
    assert main(["convert", "voices", str(tmp_path / "bank.syx"), "-o", str(out)]) == 0
    assert sorted(p.name for p in out.glob("*.syx")) == [
        "bank_INIT-VOICE.syx",
        "bank_LAMENTS-2.syx",
        "bank_LAMENTS.syx",
    ]


def test_convert_voices_never_overwrites(tmp_path, capsys):
    bank_dump(tmp_path, dx7.INIT_VOICE * 32)
    out = tmp_path / "out"
    out.mkdir()
    (out / "bank_INIT-VOICE.syx").write_bytes(b"user content")
    assert main(["convert", "voices", str(tmp_path / "bank.syx"), "-o", str(out)]) == 2
    assert "refusing to overwrite" in capsys.readouterr().err
    assert (out / "bank_INIT-VOICE.syx").read_bytes() == b"user content"
    assert not (out / "bank_voices.txt").exists()


@pytest.mark.parametrize(("count", "what", "reason"), [
    (1, "a DX7II voice supplement", "the supplement alone cannot be converted into a DX7 voice"),
    (2, "2 DX7II voice supplements", "supplements alone cannot be converted into DX7 voices"),
])
def test_aced_without_voice_is_not_convertible(tmp_path, capsys, count, what, reason):
    path = tmp_path / "orphan.syx"
    original = message(5, a_supplement()) * count
    path.write_bytes(original)
    out = tmp_path / "out"
    assert main(["convert", "voices", str(path), "-o", str(out)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        f"dxconvey: this file contains {what} (ACED) but no voice data (VCED)\n"
        f"  {reason}\n"
    )
    assert path.read_bytes() == original and not out.exists()


@pytest.mark.parametrize(("order", "counts", "reason"), [
    ("VAA", "1 voice (VCED) and 2 supplements (ACED)", "1 supplement has"),
    ("VAAA", "1 voice (VCED) and 3 supplements (ACED)", "2 supplements have"),
    # Equal counts need not mean every supplement found a voice.
    ("AAVV", "2 voices (VCED) and 2 supplements (ACED)", "1 supplement has"),
])
def test_extra_aced_stops_the_entire_voice_export(tmp_path, capsys, order, counts, reason):
    messages = {"V": message(0, dx7.unpack_vced(a_voice())), "A": message(5, a_supplement())}
    original = b"".join(messages[kind] for kind in order)
    path = tmp_path / "extra.syx"
    path.write_bytes(original)
    out = tmp_path / "out"
    assert main(["convert", "voices", str(path), "--slot", "1", "-o", str(out)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        f"dxconvey: this file contains {counts}\n"
        f"  {reason} no matching voice\n"
        "  conversion stopped: no files written\n"
    )
    assert not out.exists()
    with pytest.raises(SourceError, match="no matching voice"):
        convert_voices(Bundle.from_file(path), out)
    assert path.read_bytes() == original and not out.exists()


def test_convert_voices_with_nothing_to_convert_writes_nothing(tmp_path, capsys):
    """A performance bank holds pointers, not voices: it is not a source of voices."""
    path = tmp_path / "perf.syx"
    path.write_bytes(message(0x7E, dx7.PERFORMANCE_BANK_SIGNATURE + dx7.INIT_PERFORMANCE * 32))
    out = tmp_path / "out"
    assert main(["convert", "voices", str(path), "-o", str(out)]) == 1
    assert "no voice in this source" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize("supplement", [False, True])
def test_register_distinguishes_dx7_voice_data_from_the_exported_file(tmp_path, supplement):
    path = voice_dump(tmp_path, supplement=supplement)
    out = tmp_path / "out"
    assert main(["convert", "voices", str(path), "-o", str(out)]) == 0
    text = " ".join((out / "single_voices.txt").read_text(encoding="utf-8").split())
    exported = next(out.glob("*.syx"))
    assert (exported.stat().st_size == 220) == supplement
    assert ("The exported file contains both VCED and ACED." in text) == supplement
    assert ("not necessarily absent from the exported file" in text) == supplement
    assert "not in DX7 voice file" not in text


@pytest.mark.parametrize(("selection", "expected"), [
    ([], "1 exact, 0 close, 0 lossy, 2 unknown"),
    (["--slot", "1-2"], "1 exact, 0 close, 0 lossy, 1 unknown"),
    (["--slot", "1"], "1 exact, 0 close, 0 lossy"),
    (["--slot", "2-3"], "no DX7II supplement · voice data unchanged"),
])
def test_mixed_voice_summary_counts_only_selected_unknowns(tmp_path, capsys, selection, expected):
    path = tmp_path / "mixed.syx"
    path.write_bytes(
        message(0, dx7.unpack_vced(a_voice("Paired")))
        + message(5, dx7.unpack_aced(dx7.INIT_SUPPLEMENT))
        + message(0, dx7.unpack_vced(a_voice("Plain"))) * 2
    )
    assert main(["convert", "voices", str(path), *selection, "-o", str(tmp_path / "out")]) == 0
    summary = capsys.readouterr().out
    assert expected in summary
    assert ("unknown" in summary) == ("unknown" in expected)
    assert ("exact" in summary) == ("exact" in expected)


@pytest.mark.parametrize("supplement", [False, True])
def test_invalid_standalone_level_names_the_voice_position(tmp_path, capsys, supplement):
    vced = bytearray(dx7.unpack_vced(a_voice()))
    # Set the expanded field directly: unpack_vced normalises packed EG values.
    vced[131] = 127
    aced = message(5, a_supplement()) if supplement else b""
    original = (
        message(0, dx7.unpack_vced(a_voice("Valid"))) + aced
        + message(0, bytes(vced)) + aced
    )
    path = tmp_path / "invalid.syx"
    path.write_bytes(original)
    out = tmp_path / "out"
    assert main(["convert", "voices", str(path), "-o", str(out)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "dxconvey: invalid.syx is malformed: voice 2 pitch EG L2 is 127, expected 0..99\n"
    )
    assert path.read_bytes() == original and not out.exists()


@pytest.mark.parametrize("value", [4, 7, 127])
@pytest.mark.parametrize("mode", ["register", "sysex", "off"])
def test_invalid_aced_pitch_eg_range_is_a_content_error(tmp_path, capsys, value, mode):
    vced = message(0, dx7.unpack_vced(a_voice()))
    valid_aced = message(5, a_supplement())
    aced = bytearray(dx7.unpack_aced(a_supplement()))
    aced[dx7.ACED_OFFSETS["pitch_eg_range"]] = value
    original = vced + valid_aced + vced + message(5, bytes(aced))
    path = tmp_path / "invalid-range.syx"
    path.write_bytes(original)
    bundle = Bundle.from_file(path)
    assert bundle.ok
    assert bundle.supplement_for(bundle.voices[1]).params["pitch_eg_range"] == value
    out = tmp_path / "out"
    assert main([
        "convert", "voices", str(path), "--function-params", mode, "-o", str(out),
    ]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    detail = f"voice 2 pitch EG range is {value}, expected 0..3"
    assert captured.err == f"dxconvey: {path.name} is malformed: {detail}\n"
    assert path.read_bytes() == original and not out.exists()
    # InvalidVoiceData retains the public ValueError ancestry via SourceError.
    with pytest.raises(SourceError, match="pitch EG range"):
        convert_voice(bundle.voices[1], bundle.supplement_for(bundle.voices[1]))


@pytest.mark.parametrize("operator", range(1, 7))
@pytest.mark.parametrize("value", [8, 127])
@pytest.mark.parametrize("mode", ["register", "sysex", "off"])
def test_invalid_expanded_ams_is_a_content_error(tmp_path, capsys, operator, value, mode):
    vced = message(0, dx7.unpack_vced(a_voice()))
    valid_aced = message(5, a_supplement())
    aced = bytearray(dx7.unpack_aced(a_supplement()))
    aced[dx7.ACED_OFFSETS[f"ams_op{operator}"]] = value
    original = vced + valid_aced + vced + message(5, bytes(aced))
    path = tmp_path / "invalid-ams.syx"
    path.write_bytes(original)
    out = tmp_path / "out"
    assert main([
        "convert", "voices", str(path), "--function-params", mode, "-o", str(out),
    ]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        f"dxconvey: {path.name} is malformed: voice 2 OP{operator} AMS is {value}, expected 0..7\n"
    )
    assert path.read_bytes() == original and not out.exists()


@pytest.mark.parametrize("operator", range(1, 7))
@pytest.mark.parametrize("value", range(4, 8))
def test_valid_expanded_ams_still_remaps_to_three(operator, value):
    original = a_voice()
    aced = bytearray(dx7.unpack_aced(dx7.INIT_SUPPLEMENT))
    aced[dx7.ACED_OFFSETS[f"ams_op{operator}"]] = value
    mapped, _ = convert_voice(dx7.decode_voice(original), dx7.decode_aced(bytes(aced)))
    offset = (6 - operator) * 17 + 13
    assert mapped[offset] & 3 == 3
    assert mapped[:offset] + mapped[offset + 1:] == original[:offset] + original[offset + 1:]


@pytest.mark.parametrize("value", [2, 127])
@pytest.mark.parametrize("mode", ["register", "sysex", "off"])
def test_invalid_expanded_portamento_mode_is_a_content_error(tmp_path, capsys, value, mode):
    vced = message(0, dx7.unpack_vced(a_voice()))
    valid_aced = message(5, a_supplement())
    aced = bytearray(dx7.unpack_aced(a_supplement()))
    aced[dx7.ACED_OFFSETS["portamento_mode"]] = value
    original = vced + valid_aced + vced + message(5, bytes(aced))
    path = tmp_path / "invalid-portamento.syx"
    path.write_bytes(original)
    out = tmp_path / "out"
    assert main([
        "convert", "voices", str(path), "--function-params", mode, "-o", str(out),
    ]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        f"dxconvey: {path.name} is malformed: voice 2 portamento mode is {value}, expected 0..1\n"
    )
    assert path.read_bytes() == original and not out.exists()


@pytest.mark.parametrize("value", [0, 1])
def test_valid_expanded_portamento_mode_keeps_its_behaviour(value):
    original = a_voice()
    aced = bytearray(dx7.unpack_aced(dx7.INIT_SUPPLEMENT))
    aced[dx7.ACED_OFFSETS["portamento_mode"]] = value
    supplement = dx7.decode_aced(bytes(aced))
    mapped, _ = convert_voice(dx7.decode_voice(original), supplement)
    assert mapped == original
    setting = next(p for p in dx7.function_parameters(supplement) if p.number == 67)
    assert setting.value == value
    assert dx7.DX7_PORTAMENTO_MODES[setting.value] == ("retain", "follow")[value]


@pytest.mark.parametrize("value", [4, 127])
@pytest.mark.parametrize("mode", ["register", "sysex", "off"])
def test_invalid_expanded_polyphony_unison_byte_is_a_content_error(tmp_path, capsys, value, mode):
    vced = message(0, dx7.unpack_vced(a_voice()))
    valid_aced = message(5, a_supplement())
    aced = bytearray(dx7.unpack_aced(a_supplement()))
    aced[dx7.ACED_OFFSETS["poly_mode"]] = value
    original = vced + valid_aced + vced + message(5, bytes(aced))
    path = tmp_path / "invalid-poly-unison.syx"
    path.write_bytes(original)
    out = tmp_path / "out"
    assert main([
        "convert", "voices", str(path), "--function-params", mode, "-o", str(out),
    ]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        f"dxconvey: {path.name} is malformed: voice 2 polyphony/unison byte is {value}, expected 0..3\n"
    )
    assert path.read_bytes() == original and not out.exists()
    bundle = Bundle.from_file(path)
    with pytest.raises(SourceError, match="polyphony/unison byte"):
        convert_voice(bundle.voices[1], bundle.supplement_for(bundle.voices[1]))


@pytest.mark.parametrize("value", range(4))
def test_valid_expanded_polyphony_unison_byte_is_preserved(value):
    original = a_voice()
    aced = bytearray(dx7.unpack_aced(dx7.INIT_SUPPLEMENT))
    aced[dx7.ACED_OFFSETS["poly_mode"]] = value
    supplement = dx7.decode_aced(bytes(aced))
    mapped, _ = convert_voice(dx7.decode_voice(original), supplement)
    assert mapped == original and supplement.raw == bytes(aced)
    assert supplement.params["poly_mode"] == value & 1
    assert supplement.params["unison"] == (value >> 1) & 1
    setting = next(p for p in dx7.function_parameters(supplement) if p.number == 64)
    assert setting.value == value & 1


def test_reexport_keeps_the_voice_suffix_and_protects_the_source(tmp_path, capsys):
    path = voice_dump(tmp_path, name="BASS 1", supplement=False).rename(tmp_path / "rom_BASS-1.syx")
    original = path.read_bytes()
    out = tmp_path / "out"
    assert main(["convert", "voices", str(path), "-o", str(out)]) == 0
    assert (out / path.name).read_bytes() == original
    assert path.name in (out / "rom_BASS-1_voices.txt").read_text(encoding="utf-8")
    assert main(["convert", "voices", str(path), "-o", str(tmp_path)]) == 2
    assert "refusing to overwrite" in capsys.readouterr().err
    assert path.read_bytes() == original
    assert not (tmp_path / "rom_BASS-1_voices.txt").exists()


@pytest.mark.parametrize("kind", ["banks", "package"])
def test_multiple_vced_records_are_not_a_bank(tmp_path, capsys, kind):
    path = voice_dump(tmp_path, supplement=False)
    path.write_bytes(path.read_bytes() * 2)
    out = tmp_path / "out"
    assert main(["convert", kind, str(path), "-o", str(out)]) == 1
    captured = capsys.readouterr()
    assert not captured.out and not out.exists()
    assert captured.err == (
        "dxconvey: this file contains 2 voices (VCED), not a 32-voice bank (VMEM)\n"
        "  use: dxconvey convert voices FILE\n"
    )


def test_banks_says_what_it_found_instead_of_naming_a_count(tmp_path, capsys):
    """The refusal used to say "one or two" whether the file held none or four."""
    out = tmp_path / "out"
    assert main(["convert", str(voice_dump(tmp_path)), "-o", str(out)]) == 1
    assert "1 voice (VCED), not a 32-voice bank (VMEM)" in capsys.readouterr().err
    assert not out.exists()

    four = bank_dump(tmp_path, dx7.INIT_VOICE * 128, "four.syx")
    assert main(["convert", "banks", str(four), "-o", str(out)]) == 1
    assert "holds 4 voice banks" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Reed-3", "Reed-3"),
        ("Glass Bell", "Glass-Bell"),
        (":DeepPads", "DeepPads"),
        ("INIT VOICE", "INIT-VOICE"),
        ("  a/b  ", "a-b"),
        ("///", "untitled"),
        ("", "untitled"),
    ],
)
def test_voice_slug_is_usable_as_a_file_name(name, expected):
    """The name is kept as it is; only what a file name cannot hold is replaced."""
    assert voice_slug(name) == expected


def test_slots_pick_the_voices_to_export(tmp_path):
    """`--slot` is the DX7II slot in a bank: one number, or one range."""
    records = b"".join(a_voice(f"Voice {i + 1:>4}", level=40 + i) for i in range(32))
    bank_dump(tmp_path, records)
    out = tmp_path / "out"
    assert main([
        "convert", "voices", str(tmp_path / "bank.syx"), "--slot", "1", "--slot", "5", "--slot", "9-10",
        "-o", str(out),
    ]) == 0
    assert sorted(p.name for p in out.glob("*.syx")) == [
        "bank_Voice-1.syx", "bank_Voice-10.syx", "bank_Voice-5.syx", "bank_Voice-9.syx",
    ]
    assert "voices exported           4" in (out / "bank_voices.txt").read_text(encoding="utf-8")


def test_slots_on_a_voice_dump_are_positions(tmp_path):
    """A voice dump has no slots, so the number is the position in the file."""
    path = tmp_path / "two.syx"
    path.write_bytes(
        message(0x00, dx7.unpack_vced(a_voice("Uno")))
        + message(0x00, dx7.unpack_vced(a_voice("Due", level=90)))
    )
    out = tmp_path / "out"
    assert main(["convert", "voices", str(path), "--slot", "2", "-o", str(out)]) == 0
    assert sorted(p.name for p in out.glob("*.syx")) == ["two_Due.syx"]


def test_a_slot_list_that_matches_nothing_writes_nothing(tmp_path, capsys):
    bank_dump(tmp_path, dx7.INIT_VOICE * 32)
    out = tmp_path / "out"
    assert main([
        "convert", "voices", str(tmp_path / "bank.syx"), "--slot", "40-50",
        "-o", str(out),
    ]) == 1
    assert "no voice matches --slot 40 --slot 41" in capsys.readouterr().err
    assert not out.exists()


def test_a_voice_that_loses_something_is_written_and_flagged(tmp_path):
    """A lossy voice is the case this verb is for: it goes out, and the register says what it loses.

    The voice is written, its sheet in
    the register carries the verdict, and the run exports every voice it was asked for.
    """
    amem = bytearray(dx7.INIT_SUPPLEMENT)
    amem[9] = 50  # mod wheel pitch mod: a DX7 has no place for it, so "lossy"
    path = tmp_path / "l.syx"
    # the modified record belongs to the first voice only
    path.write_bytes(
        message(6, bytes(amem) + dx7.INIT_SUPPLEMENT * 31)
        + message(9, a_voice("Lossy") + dx7.INIT_VOICE * 31)
    )
    out = tmp_path / "out"
    assert main(["convert", "voices", str(path), "--slot", "1", "-o", str(out)]) == 0
    assert sorted(p.name for p in out.glob("*.syx")) == ["l_Lossy.syx"]
    flat = " ".join((out / "l_voices.txt").read_text(encoding="utf-8").split())
    assert "voices exported 1" in flat
    assert "lossy" in flat, flat


def test_function_params_sysex_writes_the_parameter_change_file(tmp_path):
    path = voice_dump(tmp_path)
    out = tmp_path / "out"
    assert main([
        "convert", "voices", str(path), "--function-params", "sysex", "-o", str(out),
    ]) == 0
    assert sorted(p.name for p in out.iterdir()) == [
        "single_Reed-3.syx",
        "single_voices--function-params",
        "single_voices.txt",
    ]
    stream = sysex.parse(change_stream(out / "single_voices--function-params"))
    assert stream.ok and len(stream.messages) == 14
    assert all(m.substatus == sysex.SUBSTATUS_CHANGE for m in stream.messages)
    # the register says the order and the number of settings, because a DX7 holds
    # one set at a time: one voice asks for one setting, so fourteen messages
    register = (out / "single_voices.txt").read_text(encoding="utf-8")
    assert "asks for 1 setting, one parameter change file each" in " ".join(register.split())


def test_function_params_off_omits_optional_settings_not_controller_evidence(tmp_path):
    path = voice_dump(tmp_path)
    out = tmp_path / "out"
    assert main([
        "convert", "voices", str(path), "--function-params", "off", "-o", str(out),
    ]) == 0
    register = (out / "single_voices.txt").read_text(encoding="utf-8")
    assert "Settings to recreate on the DX7" not in register
    assert "controller transfer" in register
    assert "optional settings table" in " ".join(register.split())
    assert not any("function-params" in p.name for p in out.iterdir())


def test_a_supplement_that_sets_nothing_is_a_record_and_not_a_loss(tmp_path, capsys):
    """A supplement record that sets nothing is a record kept, and no loss.

    Reading an exported voice back: the
    file the tool writes for a voice with nothing to lose carries an ACED all the
    same (it is the supplement the conversion made), and the summary must not claim a
    loss for zero voices.  Two states, two sentences.
    """
    vced = dx7.unpack_vced(bytes(dx7.INIT_VOICE))
    path = tmp_path / "quiet.syx"
    path.write_bytes(message(0, vced) + message(5, bytes(dx7.INIT_SUPPLEMENT)))
    assert main(["show", "summary", str(path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    row = next(line for line in lines if line.lstrip().startswith("DX7II only"))
    assert "1 supplement record carried" in row, row
    assert "lose something" not in row, row

    # and a supplement that does set something keeps the sentence it had
    amem = bytearray(dx7.INIT_SUPPLEMENT)
    amem[9] = 50  # mod wheel pitch mod: a DX7 has no place for it
    loud = tmp_path / "loud.syx"
    loud.write_bytes(message(0, vced) + message(5, bytes(amem)))
    assert main(["show", "summary", str(loud)]) == 0
    lines = capsys.readouterr().out.splitlines()
    row = next(line for line in lines if line.lstrip().startswith("DX7II only"))
    assert "1 of 1 programmed voice uses DX7II settings" in row, row
    assert "lose something" not in row, row
    # the loss is the verdict of `show portability`, on its own row
    verdict = next(line for line in lines if line.lstrip().startswith("on a DX7"))
    assert verdict == "  on a DX7" + " " * 9 + "1 lossy, of the 1 programmed voice", verdict
    assert verdict.index("1 lossy") == row.index("1 of 1") , "same column as the other counts"
