"""CLI tests on synthetic dumps: the surface, with no dump of anyone's.

These tests build the smallest file that shows a behaviour, so they run in a checkout that
carries no dumps.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

import pytest

from dxconvey import dx7, envelope, report
from dxconvey.bundle import Bundle
from dxconvey.cli import main
from dxconvey.text import REPORT_WIDTH
from synthetic import (
    message,
    performance_bank,
    performance_edit_buffer,
    universal_block,
    voice_bank,
    voice_supplement,
    write,
)


def figure(path) -> str:
    """The box figure of a file, the one `convert package` writes."""
    return report.render_diagram(Bundle.from_file(path))


def table(out: str) -> list[list[str]]:
    """The rows of the MESSAGES table of `show sysex`, cut at its wide gaps."""
    lines = out.splitlines()
    head = next(i for i, line in enumerate(lines) if line.split()[:2] == ["#", "at"])
    rows = lines[head + 1:lines.index("", head)]
    # the two spaces inside an `LM  8973PE` name are not a column gap
    return [re.split(r"(?<!LM)\s{2,}", row.strip()) for row in rows]


def timing_voice_bank(rates: tuple[int, ...], l4: int = 0) -> bytes:
    """Algorithm 1: fast carriers OP1/OP3, independently timed modulator OP6."""
    record = bytearray(dx7.INIT_VOICE)
    for offset in range(0, 102, 17):
        record[offset:offset + 8] = bytes((99,) * 4 + (99, 70, 60, 0))
        record[offset + 12] = 0  # no rate scaling or key-velocity sensitivity
        record[offset + 14] = 99  # full output level
    record[:4] = bytes(rates)  # VMEM stores OP6 first
    record[7] = l4
    record[110] = 0  # algorithm 1: OP6 is not a carrier
    return message(0x09, bytes(record) + dx7.INIT_VOICE * 31)


def operator_timing_rows(sheet: str) -> dict[str, dict[str, str]]:
    lines = sheet.splitlines()
    heading = next(i for i, line in enumerate(lines) if line.startswith("operator timing at C4"))
    assert lines[heading + 1].split() == ["op", "R1", "R2", "R3", "R4", "after", "key", "up"]
    header = lines[heading + 1]
    ends = {name: header.index(name) + len(name) for name in ("R1", "R2", "R3", "R4")}
    rows = {}
    for line in lines[heading + 2:heading + 8]:
        rows[line[:3]] = {
            name: line[end - 10:end].strip() for name, end in ends.items()
        }
        assert all(line[end] == " " for end in ends.values())
        rows[line[:3]]["after key up"] = line[header.index("after key up"):]
    assert set(rows) == {f"OP{number}" for number in range(1, 7)}
    return rows


@pytest.mark.parametrize("interrupted,expected", [
    ("R1", {"R1": "1.00 s", "R2": "-", "R3": "-", "R4": "592 ms"}),
    ("R2", {"R1": "0.7 ms", "R2": "1.00 s", "R3": "-", "R4": "1.24 s"}),
    ("R3", {"R1": "0.7 ms", "R2": "1.3 ms", "R3": "1.00 s", "R4": "950 ms"}),
    ("", {"R1": "0.7 ms", "R2": "1.3 ms", "R3": "0.5 ms", "R4": "850 ms"}),
])
def test_operator_timing_release_stays_in_its_named_column(tmp_path, capsys, interrupted, expected):
    """A shared carrier key-up may omit stages, but R4 must never shift left."""
    rates = tuple(0 if interrupted == f"R{i}" else 99 for i in range(1, 4)) + (50,)
    path = write(tmp_path, "timing.syx", timing_voice_bank(rates))

    # Independent internal-unit arithmetic: the fast attack traverses the bands
    # 1716->1792 (x10), then eight 256-unit bands (x9 down to x2).
    fast, slow, release_speed = 687344.0, 11.986328125, 3068.5
    attack = (76 / 10 + sum(256 / multiplier for multiplier in range(2, 10))) / fast
    fall2, fall3 = 896 / fast, 320 / fast
    hold = 1 + attack + fall2 + fall3
    cut = {
        "R1": 1792 + (hold - 76 / (10 * slow)) * 9 * slow,
        "R2": 3840 - (hold - attack) * slow,
        "R3": 2944 - (hold - attack - fall2) * slow,
        "": 2624,
    }[interrupted]
    release = (cut - 16) / release_speed
    run = envelope.trace(rates, (99, 70, 60, 0), hold=hold)
    assert run.interrupted == interrupted
    assert [segment[0] for segment in run.segments] == {
        "R1": ["R1", "R4"], "R2": ["R1", "R2", "R4"],
        "R3": ["R1", "R2", "R3", "R4"],
        "": ["R1", "R2", "R3", "sustain", "R4"],
    }[interrupted]
    assert run.segments[-1][3] == pytest.approx(cut)
    assert run.end - run.key_up == pytest.approx(release)
    assert envelope.format_time(release) == expected["R4"]

    assert main(["show", "voice", str(path), "--slot", "1", "--sheet"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert all(len(line) <= REPORT_WIDTH for line in captured.out.splitlines())
    rows = operator_timing_rows(captured.out)
    assert rows["OP6"] == {**expected, "after key up": f"silence in {expected['R4']}"}
    # The fast carriers settle at L3, wait exactly one second, then release.
    for carrier in ("OP1", "OP3"):
        assert rows[carrier] == {
            "R1": "0.7 ms", "R2": "1.3 ms", "R3": "0.5 ms", "R4": "3.8 ms",
            "after key up": "silence in 3.8 ms",
        }
    assert "one key-up at 1.00 s for all six" in captured.out


@pytest.mark.parametrize("l4,release,after", [
    (0, "0.0 ms", "silent at key up"),
    (60, "38 ms", "does not reach silence"),
])
def test_operator_timing_accepts_an_immediate_release_trace(tmp_path, capsys, monkeypatch, l4, release, after):
    """An R4-only trace fits the same report columns; no voice hold policy changes."""
    path = write(tmp_path, "immediate.syx", timing_voice_bank((50,) * 4, l4))
    original = report._voice_timing

    def immediate_timing(voice, note=60, velocity=None):
        operators, _, _ = original(voice, note, velocity)
        # The normal voice sheet holds for at least a second. Inject only this
        # timing context to exercise the real trace through the public report.
        runs = [envelope.trace(
            tuple(op[f"eg_rate_{i}"] for i in range(1, 5)),
            tuple(op[f"eg_level_{i}"] for i in range(1, 5)), hold=0,
        ) for op in operators]
        assert all([segment[0] for segment in run.segments] == ["R4"] for run in runs)
        # L4=60 rises from the existing 1716-unit jump to 2624, by bands;
        # L4=0 is the immediate clamp to the 16-unit floor (zero duration).
        duration = (76 / 10 + 256 / 9 + 256 / 8 + 256 / 7 + 64 / 6) / 3068.5 if l4 else 0
        assert runs[0].end == pytest.approx(duration)
        assert envelope.format_time(duration) == release
        return operators, runs, 0.0

    monkeypatch.setattr(report, "_voice_timing", immediate_timing)
    assert main(["show", "voice", str(path), "--slot", "1", "--sheet"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert operator_timing_rows(captured.out)["OP6"] == {
        "R1": "-", "R2": "-", "R3": "-", "R4": release, "after key up": after,
    }
    assert all(len(line) <= REPORT_WIDTH for line in captured.out.splitlines())


def tuned_performance_bank() -> bytes:
    """A performance bank whose only performance selects user memory 1.

    `MicrotuningTable` 11 is `user 1`, one of the two memories whose data travels
    in a block of its own: the sheet cannot know whether the file carries it until
    it looks.
    """
    first = bytearray(dx7.INIT_PERFORMANCE)
    first[0] = 1  # dual
    first[1] = 0  # voice A, slot 1
    first[2] = 1  # voice B, slot 2
    first[3] = 11  # the table: user memory 1
    first[4] = 0  # the root, C
    first[5] = 3  # both voices
    first[31:51] = b"TUNED PERFORMANCE".ljust(20, b" ")[:20]
    return message(
        0x7E,
        dx7.PERFORMANCE_BANK_SIGNATURE + bytes(first) + dx7.INIT_PERFORMANCE * 31,
    )


def fractional_scaling_record(level: int) -> bytes:
    """One 246-byte fractional key scaling record: six operators, forty bands each."""
    body = bytearray()
    for _operator in range(6):
        body.append(0)                     # the offset of the curve from the breakpoint
        body.extend([level] * dx7.FKS_GROUPS)  # one level per band
    return bytes(body)


def fractional_scaling_edit_buffer() -> bytes:
    """The two curves of the edit buffer: one per voice of the performance played."""
    return message(0x7E, b"LM  FKSYE_"
                   + fractional_scaling_record(20) + fractional_scaling_record(40))


def fractional_scaling_cartridge() -> bytes:
    """A cartridge: 32 messages of 502 bytes, two records each, 64 voices in all."""
    one = fractional_scaling_record(20) + fractional_scaling_record(40)
    return b"".join(message(0x7E, b"LM  FKSYC_" + one) for _ in range(32))


def tuning_memory(memory: int) -> bytes:
    """One intonation in `MTMEM` 0 or 1: 128 keys of two bytes, equal temperament."""
    positions = b"".join(
        bytes([(round(key * 1024 / 12) >> 7), round(key * 1024 / 12) & 0x7F])
        for key in range(128)
    )
    return message(0x7E, f"LM  MCRYM{memory}".encode("ascii") + positions)


def tuning_block() -> bytes:
    """An `MTC` micro tuning in cartridge: 128 keys of two bytes, equal temperament."""
    positions = b"".join(
        bytes([(round(key * 1024 / 12) >> 7), round(key * 1024 / 12) & 0x7F])
        for key in range(128)
    )
    return message(0x7E, b"LM  MCRYC_" + positions)


def test_a_user_memory_says_whether_its_block_is_in_the_file(tmp_path, capsys):
    """The sentence follows the file, and the file is read, not assumed.

    A user memory travels in a block of its own, and a dump that carries it says so.
    Both sentences are pinned, on the same performance: only the block is added.
    """
    # the sheet draws the two voices of the performance, so the dump holds them
    bank = voice_bank(["A VOICE", "B VOICE"]) + tuned_performance_bank()

    alone = write(tmp_path, "tuned-alone.syx", bank)
    assert main(["show", "performance", str(alone), "--sheet"]) == 0
    without = capsys.readouterr().out
    assert "user 1 (data not in this dump)" in without
    assert "the scale is in this file" not in without

    with_block = write(tmp_path, "tuned-with-block.syx", bank + tuning_memory(0))
    assert main(["show", "performance", str(with_block), "--sheet"]) == 0
    carried = capsys.readouterr().out
    assert "user 1 (the scale is in this file)" in carried
    assert "data not in this dump" not in carried

    # the block is what `show micro-tuning` reads, and it is the same file
    assert main(["show", "micro-tuning", str(with_block)]) == 0
    assert "equal temperament" in capsys.readouterr().out


@pytest.mark.parametrize(
    "command, args",
    [
        ("instrument", ["lfo", "waves", "--plot"]),
        ("instrument", ["scaling", "--left-depth", "50", "--note", "60"]),
    ],
)
def test_a_file_named_like_a_command_does_not_hide_the_command(
    tmp_path, monkeypatch, capsys, command, args
):
    """The path shortcut must know every command, not six of the eight.

    A file named `instrument` in the working directory used to turn `dxconvey
    instrument` into `show instrument`, and the command died on its own options.
    """
    (tmp_path / command).write_text("")
    monkeypatch.chdir(tmp_path)
    assert main([command, *args]) == 0
    assert capsys.readouterr().out


def test_help_takes_a_command_and_forwards_to_its_page(capsys):
    assert main(["help", "convert"]) == 0
    assert capsys.readouterr().out.startswith("usage: dxconvey convert")

    assert main(["help", "nope"]) == 2
    err = capsys.readouterr().err
    assert "no command 'nope'" in err
    assert "the commands are: show, instrument, convert, recipe, search, help, about, docs" in err

    # markdown is no longer an option of `help`: it is the `docs` verb
    with pytest.raises(SystemExit) as excinfo:
        main(["help", "convert", "--markdown"])
    assert excinfo.value.code == 2


def test_redirected_reports_and_errors_use_utf8_on_a_legacy_code_page():
    env = dict(os.environ, PYTHONIOENCODING="cp1252")
    command = [sys.executable, "-m", "dxconvey"]
    plot = subprocess.run([*command, "instrument", "envelope", "--plot"],
                          env=env, capture_output=True, check=True)
    assert "↑ note-on" in plot.stdout.decode("utf-8")
    error = subprocess.run([*command, "音"], env=env, capture_output=True)
    assert error.returncode == 2
    assert "音" in error.stderr.decode("utf-8")


def test_an_empty_file_is_refused(tmp_path, capsys):
    path = write(tmp_path, "empty.syx", b"")
    assert main(["show", "all", str(path)]) == 1
    assert "the file is empty" in capsys.readouterr().err


def test_a_file_whose_framing_is_broken_is_refused_as_malformed(tmp_path, capsys):
    path = write(tmp_path, "broken.syx", b"not sysex")
    assert main(["show", "all", str(path)]) == 1
    assert "the file is malformed" in capsys.readouterr().err


def test_a_class_c_dump_is_named_by_its_block(tmp_path, capsys):
    """A system set-up holds no voice, but it is not *no content*."""
    path = write(tmp_path, "system.syx", universal_block(b"LM  8973S_", 112))
    assert main(["-q", "show", "all", str(path)]) == 0
    assert capsys.readouterr().out.strip() == "system.syx: DX7II system set-up dump"

    assert main(["show", "system", str(path)]) == 0
    assert "SYSTEM SET-UP" in capsys.readouterr().out




def test_counts_names_the_files_it_cannot_count_and_keeps_going(tmp_path, capsys):
    first = write(tmp_path, "first.syx", voice_bank(["BASS 1"]))
    second = write(tmp_path, "second.syx", voice_bank(["STRINGS 1"]))
    stranger = write(tmp_path, "tx802.syx", universal_block(b"LM  8952PM", 171))

    assert main(["show", "counts", str(first), str(stranger), str(second)]) == 1
    captured = capsys.readouterr()
    assert "2 dumps" in captured.out
    assert "first.syx" in captured.out and "second.syx" in captured.out
    assert "tx802.syx" not in captured.out, "a row of zeros is not an answer"
    assert "1 dump not counted: tx802.syx" in captured.err


def test_counts_says_when_the_set_holds_no_voices(tmp_path, capsys):
    path = write(tmp_path, "system.syx", universal_block(b"LM  8973S_", 112))
    assert main(["show", "counts", str(path)]) == 0
    out = capsys.readouterr().out
    assert "this set holds no voices" in out
    assert "the 0 voices" not in out


def test_slot_and_name_apply_together(tmp_path, capsys):
    path = write(tmp_path, "bank.syx", voice_bank(["BASS 1", "PIANO 1", "ORGAN 1", "STRINGS 1"]))

    assert main(["show", "voice", str(path), "--slot", "1", "--name", "STRINGS"]) == 1
    assert main(["show", "voice", str(path), "--slot", "4", "--name", "STRINGS"]) == 0
    assert "STRINGS 1" in capsys.readouterr().out
    assert main(["show", "voice", str(path), "--slot", "1", "--name", "BASS"]) == 0
    assert "BASS 1" in capsys.readouterr().out


def test_the_brief_calls_instrument_data_instrument_data(tmp_path, capsys):
    """`other` is the residual kind, not the whole instrument level."""
    path = write(tmp_path, "system.syx", universal_block(b"LM  8973S_", 112))
    assert main(["show", "all", str(path)]) == 0
    out = capsys.readouterr().out
    assert "INSTRUMENT DATA" in out and "system set-up" in out
    assert "other:" not in out

    # the residual kind holds nothing here, and a kind the file does not hold is
    # exit 1: the file was read and the answer is "none"
    assert main(["show", "other", str(path)]) == 1
    assert "no other records in this dump" in capsys.readouterr().out
    # while the kind it does hold answers with 0
    assert main(["show", "system", str(path)]) == 0
    assert "SYSTEM SET-UP" in capsys.readouterr().out


def test_full_inventory_has_one_blank_line_before_voices(tmp_path, capsys):
    path = write(tmp_path, "bank.syx", voice_bank(["BASS 1"]))
    assert main(["show", "all", str(path)]) == 0
    out = capsys.readouterr().out
    assert "\n\n\n  VOICES" not in out
    assert "\n\n  VOICES" in out


def test_a_named_empty_performance_slot_is_shown(tmp_path, capsys):
    """A slot named by number is an explicit question, empty or not."""
    path = write(tmp_path, "perf.syx", performance_bank())
    assert main(["show", "performance", str(path), "--slot", "3"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[2].startswith("slot name")
    assert "   3 INIT PERF             (empty slot)" in lines
    # and `--all` still lists every slot, the empty ones named as such
    assert main(["show", "performance", str(path), "--all"]) == 0
    out = capsys.readouterr().out
    assert out.count("(empty slot)") == 31


def test_a_performance_bank_alone_is_readable_as_a_brief(tmp_path, capsys):
    path = write(tmp_path, "performances.syx", performance_bank())
    assert main(["show", "performance", str(path)]) == 0
    out = capsys.readouterr().out
    assert "ONLY PERFORMANCE" in out
    assert "?" in out and "not in this dump" in out

    # The sheet needs the voices, and says so instead of claiming no match.
    assert main(["show", "performance", str(path), "--sheet"]) == 1
    err = capsys.readouterr().err
    assert "no performance sheet: voice A is not in the dump" in err
    assert "the default listing shows the performance settings" in " ".join(err.split())


@pytest.mark.parametrize(
    "signature, size, label",
    [
        (b"LM  8973S_", 112, "DX7II system set-up dump"),
        (b"LM  MCRYE_", 266, "DX7II micro tuning dump"),
        (b"LM  FKSYE_", 502, "DX7II fractional key scaling dump"),
        (b"LM  8973PE", 61, "DX7II performance (edit buffer) dump"),
    ],
)
def test_instrument_level_blocks_are_named(tmp_path, capsys, signature, size, label):
    """Class C holds no voice, but the inventory names what it does hold."""
    path = write(tmp_path, "instrument.syx", universal_block(signature, size))
    assert main(["-q", "show", "all", str(path)]) == 0
    assert capsys.readouterr().out.strip() == f"instrument.syx: {label}"


def test_scaling_and_key_scaling_point_at_each_other(capsys):
    assert main(["help", "instrument", "scaling"]) == 0
    assert "`show key-scaling FILE.syx`" in capsys.readouterr().out

    with pytest.raises(SystemExit) as stopped:
        main(["show", "key-scaling", "-h"])
    assert stopped.value.code == 0
    wrapped = " ".join(capsys.readouterr().out.split())
    assert "`dxconvey instrument scaling` models that" in wrapped


def test_a_readable_bank_with_a_bad_checksum_is_reported_and_marked(tmp_path, capsys):
    """The checksum is a problem to print, not a reason to hide the voices."""
    blob = bytearray(voice_bank(["BASS 1"]))
    blob[-2] ^= 0x01  # the checksum is the byte before F7
    path = write(tmp_path, "bad-checksum.syx", bytes(blob))

    assert main(["show", "all", str(path)]) == 1
    captured = capsys.readouterr()
    assert "PROBLEM at offset 0: checksum" in captured.out
    assert "1 distinct" in captured.out
    assert "has malformed content" in captured.err


def test_a_dump_request_is_reported_not_refused(tmp_path, capsys):
    """A request has no block, but it is not an empty file: the command names it."""
    path = write(tmp_path, "request.syx", bytes([0xF0, 0x43, 0x20, 0x09, 0x20, 0x00, 0xF7]))
    assert main(["-q", "show", "all", str(path)]) == 0
    out = capsys.readouterr().out.strip()
    assert out == "request.syx: dump request: DX7 voice bank (32 voices), 4,096 data bytes"


def test_the_voice_sheet_draws_all_six_operators(tmp_path, capsys):
    path = write(tmp_path, "bank.syx", voice_bank(["BASS 1"]))
    assert main(["show", "voice", str(path), "--slot", "1", "--plots", "--sheet"]) == 0
    out = capsys.readouterr().out
    for number in range(1, 7):
        assert f"OP{number} " in out
    assert "share one time axis" in out
    assert any(0x2800 <= ord(char) <= 0x28FF for line in out for char in line)
    # the grid is the one figure that uses the width of the report
    assert max(len(line) for line in out.splitlines()) <= 100

    assert main(["show", "voice", str(path), "--slot", "1", "--describe", "--plots"]) == 2
    assert "takes no --plots" in capsys.readouterr().err


def test_the_options_of_a_kind_go_after_the_kind(tmp_path, capsys):
    """An option written before the kind is refused by name, not re-read as a file.

    The kind in the corrected command is the one the reader wrote, provided it
    takes that option. `show --sheet voice` must not suggest `show summary --sheet`.
    """
    path = write(tmp_path, "bank.syx", voice_bank(["BASS 1"]))
    assert main(["show", "--sheet", "voice", str(path)]) == 2
    err = capsys.readouterr().err
    assert "options of a kind go after it" in err
    assert "show voice --sheet" in err
    # the corrected command is a command
    assert main(["show", "voice", str(path), "--sheet"]) == 0
    assert "BASS 1" in capsys.readouterr().out
    # where it belongs, the same command works
    assert main(["-q", "show", "all", str(path)]) == 0
    assert "DX7 (mk1) voice bank dump" in capsys.readouterr().out


def test_in_is_one_value_and_repeats(tmp_path, capsys):
    """`--in` does not swallow the positional numbers, and repeats to count two."""
    first = write(tmp_path, "a.syx", voice_bank(["BASS 1"]))
    second = write(tmp_path, "b.syx", voice_bank(["PIANO 1"]))
    # the number after --in stays a number
    assert main(["-q", "instrument", "algorithm", "--in", str(first), "5"]) == 0
    assert "algorithm 5 " in capsys.readouterr().out
    # a list written as a second value is not a path, and the tool says so
    assert main(["instrument", "algorithm", "--in", str(first), str(second)]) == 2
    assert "not a number for algorithm" in capsys.readouterr().err
    # the repeat is how two dumps are named, and the document counts them both
    assert main(["docs", "algorithms", "--in", str(first), "--in", str(second)]) == 0
    from dxconvey.documentation import generated_frontmatter

    assert capsys.readouterr().out.startswith(
        generated_frontmatter("algorithms") + "# The 32 DX7 algorithms"
    )


def test_a_kind_the_file_does_not_hold_exits_1(tmp_path, capsys):
    path = write(tmp_path, "bank.syx", voice_bank(["BASS 1"]))
    assert main(["show", "micro-tuning", str(path)]) == 1
    assert "no micro tuning records in this dump" in capsys.readouterr().out
    assert main(["show", "key-scaling", str(path)]) == 1
    assert "no fractional key scaling records in this dump" in capsys.readouterr().out


def test_a_bare_verb_answers_and_quiet_is_global(capsys):
    """Progressive disclosure: the first layer needs no option, and -q is one rule."""
    for argv in (
        ["instrument"],
        ["instrument", "memory"],
        ["docs"],
        ["instrument", "algorithm"],
        ["instrument", "tuning"],
        ["instrument", "envelope"],
        ["instrument", "scaling"],
        ["instrument", "lfo"],
        ["instrument", "description"],
        ["help"],
    ):
        assert main(argv) == 0, argv
        assert capsys.readouterr().out.strip(), argv
        assert main(["-q", *argv]) == 0, argv
        assert capsys.readouterr().out.strip(), argv


def test_a_kind_is_a_word_not_a_flag(tmp_path, capsys):
    """The subject is a kind: `layout` and `counts` are words, not options."""
    path = write(tmp_path, "bank.syx", voice_bank(["BASS 1"]))
    assert main(["show", "sysex", str(path)]) == 0
    assert "VMEM" in capsys.readouterr().out
    assert main(["show", "counts", str(path)]) == 0
    assert capsys.readouterr().out.count(".syx") == 1
    for argv in (
        ["show", "all", str(path), "--diagram"],
        ["show", "all", str(path), "--counts"],
        ["show", "all", str(path), "--brief"],
    ):
        with pytest.raises(SystemExit) as excinfo:
            main(argv)
        assert excinfo.value.code == 2


def test_quiet_comes_before_the_verb(tmp_path, capsys):
    path = write(tmp_path, "bank.syx", voice_bank(["BASS 1"]))
    assert main(["-q", "show", str(path)]) == 0
    assert capsys.readouterr().out == f"{path.name}: DX7 (mk1) voice bank dump\n"
    with pytest.raises(SystemExit) as excinfo:
        main(["show", "all", str(path), "-q"])
    assert excinfo.value.code == 2
    assert "-q comes before the verb" in capsys.readouterr().err


def test_quiet_takes_no_flag_that_adds_a_line(tmp_path, capsys):
    """`-q` stays one row per voice; sheets cannot be added to it."""
    path = write(tmp_path, "bank.syx", voice_bank(["BASS 1"]))
    assert main(["-q", "show", "voice", str(path), "--sheet"]) == 2
    err = capsys.readouterr().err
    assert "--describe or --plots" in " ".join(err.split())


def test_quiet_is_the_tersest_form_of_every_kind(tmp_path, capsys):
    """`-q` answers in one row wherever there is a sheet, in every kind."""
    bank = write(tmp_path, "bank.syx", voice_bank(["BASS 1"]))
    assert main(["-q", "show", "sysex", str(bank)]) == 0
    # one row per message, not the identity of the file: that line is `-q show`
    assert capsys.readouterr().out == "0  4,104 B  VMEM  32 voices  32 × 128 B\n"

    system = write(tmp_path, "system.syx", universal_block(b"LM  8973S_", 112))
    assert main(["-q", "show", "system", str(system)]) == 0
    rows = capsys.readouterr().out
    assert not rows.startswith("system.syx")
    assert rows.startswith("DX7II system setup [LM  8973S_]")
    assert "offset 0 · 112 data bytes" in rows

    # -q is the outermost depth: it takes no sheet of any kind
    for argv in (
        ["-q", "show", "voice", str(bank), "--sheet"],
        ["-q", "show", "voice", str(bank), "--describe"],
        ["-q", "show", "voice", str(bank), "--plots"],
        ["-q", "show", "performance", str(bank), "--describe"],
    ):
        assert main(argv) == 2, argv
        assert "-q prints one line" in capsys.readouterr().err, argv


def test_a_filter_and_all_cannot_be_asked_together(tmp_path, capsys):
    """`--all` widens the list; a filter already names what it wants."""
    bank = write(tmp_path, "bank.syx", voice_bank(["BASS 1", "PIANO 1"]))
    assert main(["show", "voice", str(bank), "--slot", "1", "--all"]) == 2
    assert "--all widens the list" in capsys.readouterr().err
    assert main(["show", "voice", str(bank), "--name", "BASS", "--all"]) == 2
    assert "--all widens the list" in capsys.readouterr().err
    perf = write(tmp_path, "perf.syx", performance_bank())
    assert main(["show", "performance", str(perf), "--slot", "1", "--all"]) == 2
    assert "--all widens the list" in capsys.readouterr().err


def test_a_block_of_another_machine_is_refused_by_name(tmp_path, capsys):
    """A TX81Z block is recognised and not decoded: it is not a DX7II file."""
    path = write(tmp_path, "tx81z.syx", universal_block(b"LM  8976AE", 33))
    assert main(["show", "all", str(path)]) == 1
    captured = capsys.readouterr()
    flat = " ".join(captured.err.split())
    assert "TX81Z" in flat and "does not read it" in flat


def test_a_request_too_short_to_name_its_block_is_a_report(tmp_path, capsys):
    """No size, no block: the message has a problem, and `show` says it."""
    path = write(tmp_path, "request.syx", bytes([0xF0, 0x43, 0x20, 0xF7]))
    assert main(["show", str(path)]) == 1
    out = capsys.readouterr().out
    assert "dump request: unidentified block" in out
    assert "PROBLEM: dump request too short" in out


@pytest.mark.parametrize(
    "hex_message",
    [
        "F0 F7", "F0 43 F7", "F0 43 00 F7", "F0 43 00 09 F7",
        "F0 43 00 09 00 F7", "F0 43 00 09 00 00 F7",
    ],
)
@pytest.mark.parametrize(
    "command",
    [("show",), ("show", "all"), ("show", "sysex")],
    ids=["summary", "all", "sysex"],
)
def test_show_reports_short_terminated_messages_without_traceback(
    tmp_path, capsys, hex_message, command
):
    path = write(tmp_path, "short.syx", bytes.fromhex(hex_message))
    assert main([*command, str(path)]) == 1
    captured = capsys.readouterr()
    assert "short.syx" in captured.out
    assert captured.err == "dxconvey: short.syx has malformed content\n"
    assert "Traceback" not in captured.out + captured.err
    if "sysex" in command:
        assert [row[4] for row in table(captured.out)] == ["unidentified block"]
    elif hex_message == "F0 F7" and command == ("show",):
        assert "PROBLEM: message at offset 0 is not Yamaha" in captured.out
        assert "and 1 more" in captured.out
    else:
        assert "dump message too short" in captured.out


@pytest.mark.parametrize("length", range(10))
@pytest.mark.parametrize(
    "command",
    [("show",), ("show", "all"), ("show", "sysex")],
    ids=["summary", "all", "sysex"],
)
def test_show_reports_incomplete_universal_identifiers_as_malformed(
    tmp_path, capsys, length, command
):
    path = write(tmp_path, "short-lm.syx", message(0x7E, b"LM  8973PM"[:length]))
    assert main([*command, str(path)]) == 1
    captured = capsys.readouterr()
    assert "short-lm.syx" in captured.out
    assert captured.err == "dxconvey: short-lm.syx has malformed content\n"
    assert "Traceback" not in captured.out + captured.err
    if "sysex" in command:
        assert [row[3:5] for row in table(captured.out)] == [["0x7E", "universal dump"]]
    else:
        assert "universal dump without an LM identifier" in captured.out


@pytest.mark.parametrize("data", [b"LM  123456", b"LM  123456" + bytes(17)])
def test_show_complete_unknown_universal_identifier_is_unread_not_malformed(
    tmp_path, capsys, data
):
    path = write(tmp_path, "unknown-lm.syx", message(0x7E, data))
    assert main(["show", str(path)]) == 1
    captured = capsys.readouterr()
    assert "unknown universal dump [LM  123456]" in captured.out + captured.err
    assert "does not read it" in " ".join(captured.err.split())
    assert "malformed" not in captured.out + captured.err
    assert "PROBLEM:" not in captured.out


def test_a_system_record_of_the_wrong_size_is_reported_not_decoded(tmp_path, capsys):
    """A short system set-up: the settings are not read, and no traceback."""
    path = write(tmp_path, "short-sys.syx", universal_block(b"LM  8973S_", 100))
    assert main(["show", "system", str(path)]) == 1
    out = capsys.readouterr().out
    assert "not read: 100 data bytes, and a system set-up is 112" in out
    # and the brief says the same thing instead of raising on the same bytes
    assert main(["show", str(path)]) == 1
    out = capsys.readouterr().out
    assert "MIDI settings: not read:" in " ".join(out.split())


def test_a_payload_of_the_wrong_size_is_a_problem_and_not_a_traceback(tmp_path, capsys):
    """A single voice that is not 155 bytes: reported, never decoded."""
    path = write(tmp_path, "short-voice.syx", message(0x00, bytes(128)))
    assert main(["show", str(path)]) == 1
    out = capsys.readouterr().out
    assert "PROBLEM: data size 128 != expected 155" in out
    assert "no DX7/DX7II bank content found" in out


def test_a_bank_dump_counts_no_performance_and_no_dx7ii_loss(tmp_path, capsys):
    """A DX7 bank has no performances and no DX7II parameter: nothing is counted."""
    path = write(tmp_path, "bank.syx", voice_bank(["BASS 1"]))
    assert main(["show", str(path)]) == 0
    out = capsys.readouterr().out
    assert "32 voices (1 bank)" in out
    assert "voices           1 distinct  out of 32 slots" in out
    assert "performances" not in out
    assert "DX7II only" not in out
    assert "used" not in out


def test_a_single_voice_dump_counts_its_voice_and_its_supplement(tmp_path, capsys):
    """One voice, with and without the 35 bytes a DX7 has no place for."""
    voice = dx7.unpack_vced(bytes(dx7.INIT_VOICE))
    alone = write(tmp_path, "voice.syx", message(0x00, voice))
    assert main(["show", str(alone)]) == 0
    out = capsys.readouterr().out
    assert "contents: 1 single voice dump (1 voice)" in out
    assert "1 slot" in out and "DX7II only" not in out

    with_supplement = write(
        tmp_path, "voice-aced.syx", message(0x00, voice) + message(0x05, bytes(35))
    )
    assert main(["show", str(with_supplement)]) == 0
    out = capsys.readouterr().out
    assert "1 single voice dump (1 voice with an ACED supplement)" in out
    assert "warning:" not in out
    assert "DX7II only" in out and "1 of 1 programmed voice uses" in out


@pytest.mark.parametrize(("order", "detail", "warning"), [
    ("VAA", "1 voice with an ACED supplement", "1 ACED supplement has"),
    ("VAAA", "1 voice with an ACED supplement", "2 ACED supplements have"),
    ("AAVV", "2 voices, 1 with an ACED supplement", "1 ACED supplement has"),
    ("A", None, "1 ACED supplement has"),
])
def test_show_counts_actual_pairs_and_warns_about_unmatched_aced(tmp_path, capsys, order, detail, warning):
    messages = {"V": message(0, dx7.unpack_vced(dx7.INIT_VOICE)), "A": message(5, bytes(35))}
    path = write(tmp_path, "extra.syx", b"".join(messages[k] for k in order))
    assert main(["show", str(path)]) == 0
    captured = capsys.readouterr()
    assert not captured.err
    if detail:
        assert f"({detail})" in captured.out
    assert f"  warning: {warning} no matching voice" in captured.out.splitlines()


def test_a_performance_edit_buffer_is_a_performance_not_an_instrument_block(tmp_path, capsys):
    """A `PCED` is the record of a bank sent alone: it is read, and it is counted once.

    Naming the block as *other* data while the summary says
    `1 single performance (edit buffer)` and `show performance` answers
    `holds no performance` would be two answers for one file.  It is a performance, so it is
    counted with the performances, read by the sheet, and absent from `show other`.
    """
    path = write(tmp_path, "edit.syx", performance_edit_buffer())
    assert main(["show", str(path)]) == 0
    out = capsys.readouterr().out
    assert "contents: 1 single performance (PCED, the edit buffer)" in out
    assert "instrument:" not in out
    assert "performances     1 programmed" in out
    # the sheet reads it, and the row says `-` where a banked performance says its slot
    assert main(["-q", "show", "performance", str(path)]) == 0
    row = capsys.readouterr().out
    assert row.startswith("   - ONLY PERFORMANCE"), row
    assert main(["show", "performance", str(path), "--name", "only"]) == 0
    # and it is nobody's `other` record any more
    assert main(["show", "other", str(path)]) == 1
    assert "no other records" in capsys.readouterr().out


def test_a_file_after_the_end_of_the_options_that_is_missing_is_named(tmp_path, capsys):
    """With `--` the reading is not ambiguous: the file is what is missing."""
    assert main(["--", str(tmp_path / "nope.syx")]) == 2
    err = capsys.readouterr().err
    assert f"no such file or directory: {tmp_path / 'nope.syx'}" in " ".join(err.split())


def test_an_option_of_another_kind_is_refused_with_the_kind_that_takes_it(tmp_path, capsys):
    """The mistake is about an option: the answer is about that option, not usage."""
    path = write(tmp_path, "bank.syx", voice_bank(["BASS 1"]))
    with pytest.raises(SystemExit) as excinfo:
        main([str(path), "--sheet"])
    assert excinfo.value.code == 2
    err = capsys.readouterr().err
    flat = err.replace("\n", " ").replace("  ", " ")
    assert "--sheet is an option of `show voice` and `show performance`" in flat
    assert f"dxconvey show voice {path} --sheet" in err
    assert "usage:" not in err


def test_an_option_of_another_command_is_named_without_a_command_to_copy(tmp_path, capsys):
    path = write(tmp_path, "bank.syx", voice_bank(["BASS 1"]))
    with pytest.raises(SystemExit) as excinfo:
        main(["show", "voice", str(path), "--peg-factors"])
    assert excinfo.value.code == 2
    err = capsys.readouterr().err
    assert "--peg-factors is an option of `convert`" in err
    assert "dxconvey convert" not in err


def test_a_single_block_that_is_not_a_bank_keeps_the_grammar_of_one_column(tmp_path, capsys):
    """One `PCED`: the title the kind of file, the box what the block holds and its data.

    A performance in the edit buffer is 51 bytes of record under a ten-byte name, so the
    block declares 61 and the file is 69: the figure prints the declared data — the number
    `instrument memory data` prints — and leaves the file to the title, as a single voice
    does.  The `(edit buffer)` of the classification is not repeated: the box says it.
    """
    path = write(tmp_path, "pced.syx", performance_edit_buffer())
    drawn = figure(path)
    assert "·  DX7II performance dump" in drawn
    assert "edit buffer) dump" not in drawn, "the box says where the record lives"
    assert "1 performance, edit buffer" in drawn
    assert "61 B" in drawn and "69 B" not in drawn, "the title carries the file"
    assert "@0" not in drawn, "an offset under the only column says nothing"

    assert main(["show", "sysex", str(path)]) == 0
    out = capsys.readouterr().out
    assert "·  DX7II performance dump" in out and "edit buffer) dump" not in out
    assert table(out) == [["1", "0", "69", "0x7E",
                           "1 performance, edit buffer (PCED, LM  8973PE)", "61", "ok"]]


def test_a_lone_supplement_leaves_the_absence_to_the_summary(tmp_path, capsys):
    """A lone `ACED`: the figure says what is there, the summary says what is missing.

    The title keeps the kind (`partial DX7II dump`) and the box says the block, its
    record and its data — the list of the classification and the parenthetical
    `(ACED, no voice beside it)` are what `show summary` prints, which is the question
    *what does this file lack?* and not *what messages does it carry?*
    """
    path = write(tmp_path, "aced.syx", voice_supplement())
    drawn = figure(path)
    assert "no voice beside it" not in drawn
    assert "1 Voice Effect record" in drawn and "49 B of data" in drawn
    assert max(len(line) for line in drawn.splitlines()) <= REPORT_WIDTH

    assert main(["show", "sysex", str(path)]) == 0
    out = capsys.readouterr().out
    assert "·  partial DX7II dump" in out
    assert "no voice beside it" not in out
    assert table(out) == [["1", "0", "57", "0x05", "1 Voice Effect record (ACED)", "49", "ok"]]
    # the sentence is 89 characters and the title reaches 101 unless it wraps
    assert max(len(line) for line in out.splitlines()) <= REPORT_WIDTH
    # and the absence is said, by the verb that asks for it
    assert main(["show", "summary", str(path)]) == 0
    assert "no voice data in this file" in capsys.readouterr().out


def test_a_figure_of_two_columns_says_where_each_intonation_lives(tmp_path, capsys):
    """A performance and the intonation it selects, and the two numbers of each block.

    `MTMEM` is memory 0 **and** memory 1, and the ten-byte `LM` name is what says which:
    a cell that said `1 intonation` leaves the number to the performance sheet.
    Above it the wire size and the data are both drawn — the columns add up to the file —
    so the second says what it is: `266 B of data`, not a bare `266 B` under `274 B`.
    """
    path = write(tmp_path, "tuned.syx",
                 performance_edit_buffer() + tuning_memory(1))
    drawn = figure(path)
    assert "·  DX7II instrument dump" in drawn
    assert "micro tuning, performance (edit buffer)" not in drawn, "the boxes are the list"
    assert "1 intonation, memory 1" in drawn
    assert "1 performance, edit buffer" in drawn
    assert "61 B of data" in drawn and "61 B\n" not in drawn
    assert "266 B of data" in drawn
    assert max(len(line) for line in drawn.splitlines()) <= REPORT_WIDTH

    assert main(["show", "sysex", str(path)]) == 0
    out = capsys.readouterr().out
    assert "·  DX7II instrument dump" in out
    assert "micro tuning, performance (edit buffer)" not in out, "the rows are the list"
    assert [row[4:6] for row in table(out)] == [
        ["1 performance, edit buffer (PCED, LM  8973PE)", "61"],
        ["1 intonation, memory 1 (MTMEM, LM  MCRYM1)", "266"],
    ]
    assert max(len(line) for line in out.splitlines()) <= REPORT_WIDTH


def test_the_tuning_a_performance_selects_is_the_sheet_s_sentence(tmp_path, capsys):
    """The figure draws the blocks; the sheet checks the selected memory's identity.

    User 1 selects memory 0, so carrying memory 1 is not evidence that its scale is
    here. The layout names memory 1 but does not invent that relationship.
    """
    path = write(tmp_path, "tuned.syx", tuned_performance_bank() + tuning_memory(1))
    assert main(["show", "sysex", str(path)]) == 0
    figure = capsys.readouterr().out
    assert "intonation, memory 1" in figure
    assert "in this file" not in figure and "tuning user" not in figure
    assert main(["show", "performance", str(path)]) == 0
    sheet = capsys.readouterr().out
    assert "tuning user 1 (data not in this dump)" in " ".join(sheet.split())
    assert "the scale is in this file" not in sheet


def test_a_lone_performance_of_the_edit_buffer_is_read_by_every_surface(tmp_path, capsys):
    """What the summary counts the sheet reads: it is a performance.

    The record a `PMEM` bank holds 32 times is sent alone in `LM  8973PE`, and it is the
    performance the instrument is playing.  Read as one, it keeps the distance of every
    edit buffer: no slot number (`-` in the row, `PERFORMANCE ·` in the heading), and
    `--slot` names its position in the file, as it does for a voice of a voice dump.
    """
    path = write(tmp_path, "pced.syx", performance_edit_buffer())
    assert main(["show", str(path)]) == 0
    summary = capsys.readouterr().out
    assert "contents: 1 single performance (PCED, the edit buffer)" in summary
    assert "performances     1 programmed" in summary
    assert "instrument:" not in summary, "a performance is not an instrument block"
    for argv in (["show", "all"], ["show", "performance"]):
        assert main([*argv, str(path)]) == 0
        assert "ONLY PERFORMANCE" in capsys.readouterr().out
    assert main(["-q", "show", "performance", str(path)]) == 0
    assert capsys.readouterr().out.startswith("   - ONLY PERFORMANCE")
    # the filter: a position in the file, because there is no slot
    assert main(["-q", "show", "performance", str(path), "--slot", "1"]) == 0
    assert "ONLY PERFORMANCE" in capsys.readouterr().out
    assert main(["-q", "show", "performance", str(path), "--slot", "2"]) == 1
    assert main(["-q", "show", "performance", str(path), "--name", "only"]) == 0
    assert "ONLY PERFORMANCE" in capsys.readouterr().out


def test_search_distinguishes_matching_paths_in_normal_and_quiet_rows(tmp_path, capsys):
    paths = []
    for folder in ("first", "second"):
        directory = tmp_path / folder / "shared"
        directory.mkdir(parents=True)
        paths.append(write(directory, "same.syx", voice_bank(["MATCH"])))
    args = ["search", *map(str, paths), "--name", "MATCH"]
    assert main(args) == 0
    summary, rows = capsys.readouterr().out.split("\n\n", 1)
    assert summary == "2 voices in 2 dumps"
    for path in paths:
        assert str(path.relative_to(tmp_path)) in rows
    assert main(["-q", *args]) == 0
    assert capsys.readouterr().out == rows


def _linked_performances(*modes, split=60, b_slot=33):
    records = []
    for mode in modes:
        record = bytearray(dx7.INIT_PERFORMANCE)
        record[:3] = bytes([mode, 0, b_slot - 1])
        record[7] = split
        record[31:35] = b"TEST"
        records.append(bytes(record))
    return voice_bank(["FIRST", "SECOND"]) + message(
        0x7E, dx7.PERFORMANCE_BANK_SIGNATURE + b"".join(records)
        + dx7.INIT_PERFORMANCE * (32 - len(records))
    )


@pytest.mark.parametrize("mode", [1, 2])
def test_missing_b_skips_only_sheets_that_need_it(tmp_path, capsys, mode):
    path = write(tmp_path, "partial.syx", _linked_performances(0, mode))
    args = ["show", "performance", str(path)]
    assert main(args) == 0
    assert capsys.readouterr().out.count("TEST") == 2
    assert main([*args, "--slot", "2", "--sheet"]) == 1
    captured = capsys.readouterr()
    assert not captured.out
    assert "voice B is not in the dump (slot 33)" in captured.err
    assert main([*args, "--sheet"]) == 0
    captured = capsys.readouterr()
    assert "PERFORMANCE 1" in captured.out and "PERFORMANCE 2" not in captured.out
    assert "1 performance not shown: voice B" in captured.err


@pytest.mark.parametrize("split, low, high", [(0, 0, 60), (30, 0, 60), (60, 36, 96),
                                              (97, 67, 127), (127, 67, 127)])
def test_keyboard_caption_and_ticks_share_the_midi_window(tmp_path, capsys, split, low, high):
    path = write(tmp_path, "split.syx", _linked_performances(2, split=split, b_slot=2))
    assert main(["show", "performance", str(path), "--sheet"]) == 0
    lines = capsys.readouterr().out.splitlines()
    index = next(i for i, line in enumerate(lines) if line.startswith("keys "))
    assert f"61 keys, {dx7.note_name(low)} to {dx7.note_name(high)}," in lines[index]
    assert lines[index + 1].split() == [
        dx7.note_name(n) for n in range(low, high + 1) if n % 12 == 0
    ]
    assert lines[index + 4].index("▲") == lines[index + 2].index("│") == 15 + split - low
    assert max(map(len, lines)) <= 76


def test_a_performance_without_its_voices_is_a_sentence_not_a_traceback(tmp_path, capsys):
    """`--describe` and `recipe` on a file that carries the settings and not the voices.

    Both shapes — a bank alone and the edit buffer — name two slots that point outside
    the file.  The narrative named `voice_a.name` of a `None` must not crash, and a
    recipe that prints nothing and exits 0 is not an answer either.
    """
    for name, blob in (("bank.syx", performance_bank()), ("edit.syx", performance_edit_buffer())):
        path = write(tmp_path, name, blob)
        assert main(["show", "performance", str(path), "--describe"]) == 0
        out = " ".join(capsys.readouterr().out.split())
        assert "the voice of slot 1 (not in this dump)" in out, name
        assert main(["recipe", "dexed", str(path)]) == 1
        err = " ".join(capsys.readouterr().err.split())
        assert "missing required voice A (slot 1)" in err, name
        assert "missing required voice B (slot 2)" in err, name
        # the full sheet refuses one step earlier, with the reason it always had
        assert main(["show", "performance", str(path), "--sheet"]) == 1
        assert "voice A is not in the dump" in capsys.readouterr().err


def test_the_valued_table_reads_a_performance_and_refuses_what_it_cannot(tmp_path, capsys):
    """`--slot` on a file of performances reads the record; the refusals are by name.

    A `PCED` holds one record with no slot, so `--slot` names its position, as it does in
    `show performance`.  `--op` is an operator of a *voice*: here it is refused
    rather than ignored, and `-q` takes no `--slot` because it is the outermost depth.
    """
    path = write(tmp_path, "pced.syx", performance_edit_buffer())
    assert main(["show", "sysex", str(path), "--slot", "1"]) == 0
    out = capsys.readouterr().out
    assert "PERFORMANCE · ONLY PERFORMANCE" in out
    assert "PCED · Performance Parameters · 51 B" in out
    key_mode = next(line for line in out.splitlines() if "the key mode" in line)
    assert "1 (dual)" in key_mode, key_mode
    name = next(line for line in out.splitlines() if "the name" in line)
    assert "ONLY PERFORMANCE" in name

    assert main(["-q", "show", "sysex", str(path), "--slot", "1"]) == 2
    assert "-q prints one row per message: it takes no --slot" in capsys.readouterr().err
    assert main(["show", "sysex", str(path), "--op", "2"]) == 2
    assert "--op picks one operator of a voice: it needs --slot" in capsys.readouterr().err
    assert main(["show", "sysex", str(path), "--slot", "1", "--op", "7"]) == 2
    assert "the operator is 1-6, not 7" in capsys.readouterr().err
    assert main(["show", "sysex", str(path), "--slot", "2"]) == 1
    err = " ".join(capsys.readouterr().err.split())
    assert "no performance in slot 2" in err and "holds slot 1" in err


def test_the_two_curves_of_fractional_scaling_say_what_they_are(tmp_path, capsys):
    """`2 curves` counted them; the 502 declared bytes are the name and two records.

    Each record is the curve of **one voice** — of voices A and B in the edit buffer, of
    two consecutive slots in a cartridge — so the cell says it, as it says which memory an
    intonation lives in.
    """
    path = write(tmp_path, "fkse.syx", fractional_scaling_edit_buffer())
    drawn = figure(path)
    assert "2 curves, one per voice" in drawn
    assert "502 B of data" in drawn
    assert "510 B\n" not in drawn, "the title carries the file"
    assert main(["show", "sysex", str(path)]) == 0
    assert [row[4:6] for row in table(capsys.readouterr().out)] == [
        ["2 curves, one per voice (FKSE, LM  FKSYE_)", "502"]
    ]
    assert main(["-q", "show", "sysex", str(path)]) == 0
    assert "2 curves, one per voice" in capsys.readouterr().out


def test_a_figure_of_many_messages_respects_the_one_number(tmp_path, capsys):
    """A cartridge is 32 messages: a row of 32 boxes is 515 columns.

    The row is broken into as many rows as the width allows, and the offsets travel with
    their box — so the figure of a file that fills a cartridge is read like any other.
    """
    path = write(tmp_path, "fksc.syx", fractional_scaling_cartridge())
    assert main(["show", "sysex", str(path)]) == 0
    out = capsys.readouterr().out
    rows = table(out)
    assert len(rows) == 32, "every message has its row"
    assert rows[-1][:3] == ["32", "15810", "510"]
    assert all("FKSC" in row[4] for row in rows)
    assert max(len(line) for line in out.splitlines()) <= REPORT_WIDTH

    out = figure(path)
    assert out.count("│ FKSC ") == 32, "every message has its box"
    assert max(len(line) for line in out.splitlines()) <= REPORT_WIDTH
    assert "@15,810" in out, "the last offset is drawn, with its box"
    # the offsets stay under the boxes they belong to: three per row, and eleven rows,
    # where the whole cartridge used to be one row of 515 columns
    feet = [line for line in out.splitlines() if line.strip().startswith("@")]
    assert len(feet) == 11, len(feet)
    assert all(1 <= len(line.split()) <= 3 for line in feet)


def test_the_layout_shows_the_bytes_that_belong_to_no_message(tmp_path, capsys):
    """A gap has a row, and a box: the sizes add up to the size of the file.

    A dump with fifty bytes of rubbish at the end must not read like a clean one: the
    one thing a reader of a layout wants to see is what was not understood.
    """
    blob = voice_bank(["BASS 1"])
    clean = write(tmp_path, "clean.syx", blob)
    assert main(["show", "sysex", str(clean)]) == 0
    assert "unread" not in capsys.readouterr().out
    assert "unread" not in figure(clean)

    def gap(at: int, size: int) -> list[str]:
        return ["-", str(at), str(size), "-", "unread bytes, not a message", "-", "-"]

    garbage = write(tmp_path, "garbage.syx", blob + bytes(50))
    assert main(["show", "sysex", str(garbage)]) == 1
    rows = table(capsys.readouterr().out)
    # after the last message, at the address where the message ends
    assert rows[1] == gap(len(blob), 50) and len(rows) == 2
    drawn = figure(garbage)
    assert "│ unread        │" in drawn
    assert "│ not a message │" in drawn
    assert "│ 50 B          │" in drawn
    assert f"@{len(blob):,}" in drawn

    # and before the first one, when the rubbish is at the front
    leading = write(tmp_path, "leading.syx", bytes(3) + blob + bytes(50))
    assert main(["show", "sysex", str(leading)]) == 1
    rows = table(capsys.readouterr().out)
    assert rows[0] == gap(0, 3) and rows[2] == gap(len(blob) + 3, 50)
    # the invariant that makes the table a layout: the sizes add up to the file
    assert sum(int(row[2]) for row in rows) == len(blob) + 53
    drawn = figure(leading)
    assert "│ unread        │" in drawn and "│ 3 B           │" in drawn
    assert "@0" in drawn and "@3" in drawn, "the gap is the first column, at 0"

    # `-q` says the same bytes on one row each, the gap included: a quiet answer that
    # dropped the unread rows would tidy the file the table refuses to tidy
    assert main(["-q", "show", "sysex", str(garbage)]) == 1
    rows = capsys.readouterr().out.splitlines()
    assert len(rows) == 2 and rows[1].startswith(f"{len(blob):,}")
    assert "unread" in rows[1] and "50 B" in rows[1]


def test_the_table_names_a_block_it_does_not_read_and_wraps_inside_the_width(
    tmp_path, capsys
):
    """Another machine's block is named by its title, never as a DX7II entity."""
    path = write(tmp_path, "others.syx",
                 universal_block(b"LM  8952PM", 171) + universal_block(b"LM  8976PM", 2442)
                 + universal_block(b"LM  8976AE", 33) + universal_block(b"LM  8973S_", 112)
                 + bytes([0xF0, 0x43, 0x20, 0x7E]) + b"LM  8973PM" + bytes([0xF7]))
    main(["show", "sysex", str(path)])
    out = capsys.readouterr().out
    flat = " ".join(out.split())
    for named in ("TX802 performance [LM 8952PM]", "DX11 performance bank [LM 8976PM]",
                  "TX81Z additional voice data [LM 8976AE]", "the settings (SYS, LM 8973S_)",
                  "dump request: DX7II performance bank (32 performances) [LM 8973PM]"):
        words = [word for word in named.split()]
        assert all(word in flat for word in words), named
    for promised in ("32 performances,", "Voice Effect record", "× "):
        assert promised not in out, promised
    assert max(len(line) for line in out.splitlines()) <= REPORT_WIDTH


def test_a_stray_word_is_named_and_never_the_root_usage_block(tmp_path, capsys):
    """A mistake is answered by naming the thing that is wrong, not the command line.

    argparse's `unrecognized arguments` with the usage block of the *root* parser is
    three lines about commands, for a word the kind has no room for.  The same holds
    for an option nobody declares, and a required value the kind cannot do without.
    All four shapes are one sentence, and each of them fits the report width.
    """
    from dxconvey.cli import REPORT_WIDTH

    path = write(tmp_path, "a.syx", voice_bank(["BASS 1"]))
    other = write(tmp_path, "b.syx", voice_bank(["PIANO 1"]))

    def answer(argv: list[str]) -> str:
        with pytest.raises(SystemExit) as excinfo:
            main(argv)
        assert excinfo.value.code == 2, argv
        return capsys.readouterr().err

    # a second path, where the kind reads one: the sentence the kind itself gives,
    # and the one kind that takes several. Keep the full path when it fits.
    err = answer(["show", "voice", str(path), str(other)])
    assert "`show voice` reads one dump at a time" in err
    assert "`show counts` is the kind that takes several files" in err
    prefix = "  the second file was "
    if len(prefix + str(other)) <= REPORT_WIDTH:
        assert prefix + str(other) in err
    else:
        assert prefix + "…" in err and err.rstrip().endswith("b.syx")

    # a word that is not a path: named, with the page that says what the kind takes
    err = answer(["docs", "cli", "extra"])
    assert "`docs cli` does not take 'extra'" in err
    assert "`dxconvey docs cli -h` says what it takes" in err

    # an option nobody declares
    err = answer(["show", "voice", str(path), "--colour", "red"])
    assert "--colour is not an option of `show voice`" in err
    assert "`dxconvey show voice -h` lists the options it takes" in err

    # a value the kind cannot do without
    err = answer(["instrument", "tuning", "voice"])
    assert "`instrument tuning voice` needs FILE, --slot" in err

    for err in (
        answer(["show", "voice", str(path), str(other)]),
        answer(["docs", "cli", "extra"]),
        answer(["show", "voice", str(path), "--colour", "red"]),
        answer(["instrument", "tuning", "voice"]),
    ):
        assert "usage:" not in err
        assert max(len(line) for line in err.splitlines()) <= REPORT_WIDTH, err


def test_long_path_diagnostics_keep_the_filename_and_mark_omissions(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    name = "x" * REPORT_WIDTH + "-second.syx"
    write(tmp_path, name, voice_bank(["PIANO 1"]))
    for command in (["show", "voice", "a.syx", name], ["convert", name, "b.syx"],
                    ["about", name], ["help", name], ["docs", name]):
        try:
            code = main(command)
        except SystemExit as stop:
            code = stop.code
        assert code == 2
        err = capsys.readouterr().err
        assert err.startswith("dxconvey: ")
        assert "…" in err and "-second.syx" in err
        assert max(map(len, err.splitlines())) <= REPORT_WIDTH, err


def test_every_command_answers_a_second_path_with_one_of_its_own_sentences(tmp_path, capsys):
    """Walk every command, the kinds that own no option included.

    The list is the parser's, so a verb or a kind added later is covered without a new
    line here; the assertion is on the answer, not on the membership, so a helper that
    lost a kind cannot make this test pass with it.
    """
    from dxconvey.cli import _command_paths, build_parser

    path = write(tmp_path, "a.syx", voice_bank(["BASS 1"]))
    other = write(tmp_path, "b.syx", voice_bank(["PIANO 1"]))
    for name in sorted(_command_paths(build_parser())):
        if name in ("dxconvey", "show counts", "search"):
            # the front door is not a command; `show counts` and `search` are the two
            # that take the two paths, and they answer with their own rows
            continue
        try:
            code = main([*name.split(), str(path), str(other)])
        except SystemExit as stop:  # argparse's own exit, which is the half being fixed
            code = stop.code
        assert code == 2, name
        err = capsys.readouterr().err
        assert "usage:" not in err, name
        assert err.startswith("dxconvey: "), name
        assert max(map(len, err.splitlines())) <= REPORT_WIDTH, (name, err)


def test_docs_check_says_which_generated_document_is_stale(
    tmp_path, monkeypatch, capsys
):
    """`docs check`: the three files against their commands, and exit 1 when one is not.

    The paths are read where the package lives and the statistics from the reference
    dumps of the same checkout, so the test moves that root to a directory it owns:
    the no-dumps text is what both sides then produce, and one file is fresh, one is
    hand-edited and one is absent — the three states in one answer.
    """
    from dxconvey import cli as cli_module
    from dxconvey.text import REPORT_WIDTH

    monkeypatch.setattr(cli_module, "_ROOT", tmp_path)
    (tmp_path / "docs" / "tool").mkdir(parents=True)
    (tmp_path / "docs" / "instrument").mkdir()
    (tmp_path / "docs/tool/cli.md").write_text(
        cli_module._generated_document("cli", []), encoding="utf-8"
    )
    (tmp_path / "docs/instrument/dx7-algorithms.md").write_text(
        cli_module._generated_document("algorithms", []), encoding="utf-8"
    )

    assert main(["docs", "check"]) == 1
    out = capsys.readouterr().out
    rows = [line for line in out.splitlines() if line.strip().startswith("docs/")]
    assert len(rows) == 3
    assert "up to date" in rows[0] and "docs/tool/cli.md" in rows[0]
    assert "up to date" in rows[1]
    assert "not found" in rows[2] and "microtuning.md" in rows[2]
    assert max(len(line) for line in out.splitlines()) <= REPORT_WIDTH, out

    # a file whose text is not the command's is stale, and -q prints the rows alone
    (tmp_path / "docs/instrument/microtuning.md").write_text(
        "edited by hand\n", encoding="utf-8"
    )
    assert main(["-q", "docs", "check"]) == 1
    quiet = capsys.readouterr().out
    assert quiet.splitlines() and all(
        line.strip().startswith("docs/") for line in quiet.splitlines()
    ), quiet
    assert "stale" in quiet

    # the command's own text is up to date, and the answer is 0
    (tmp_path / "docs/instrument/microtuning.md").write_text(
        cli_module._generated_document("tuning", []), encoding="utf-8"
    )
    assert main(["docs", "check"]) == 0
    rows = [
        line for line in capsys.readouterr().out.splitlines()
        if line.strip().startswith("docs/")
    ]
    assert len(rows) == 3 and all("up to date" in row for row in rows), rows


def test_a_mistake_before_the_kind_names_a_command_that_exists(capsys):
    """The sentence of an option written before the kind names a real command.

    `docs --in a.syx tuning` must not be answered with `docs cli --in ...`, which the
    tool then refuses, nor `-q` be called an option of a kind — while it is the command line's
    own and `docs cli -q` is refused.  The kind the reader wrote wins when it takes the
    option; the default kind is not blamed for an option it does not take; and `-q` has
    the sentence it has everywhere else.
    """
    from dxconvey.cli import _takers

    def answer(argv: list[str]) -> str:
        assert main(argv) == 2, argv
        return capsys.readouterr().err

    err = answer(["docs", "--in", "a.syx", "tuning"])
    assert "`docs tuning --in ...`" in err
    assert "docs tuning" in _takers("docs", "--in")

    err = answer(["show", "--slot", "3", "voice", "a.syx"])
    assert "`show voice --slot ...`" in err
    assert "show voice" in _takers("show", "--slot")

    # no kind written: the option's own kinds are named, and the default is not blamed.
    # The sentence wraps when a third kind takes the option (`show sysex` takes it
    # too), so it is compared with its whitespace folded.
    err = " ".join(answer(["show", "--slot", "3", "a.syx"]).split())
    assert "not of `show summary`" in err
    assert "`show voice --slot ...`" in err

    # an option no kind of the verb declares is not attributed to the default kind
    err = answer(["show", "--colour", "red", "a.syx"])
    assert "--colour is not an option of `show`" in err
    assert "show summary --colour" not in err

    # `-q` is the command line's own, and the sentence says where it goes
    err = answer(["docs", "-q"])
    assert "-q comes before the verb" in err
    assert "dxconvey -q docs" in err
    assert main(["-q", "docs"]) == 0
    capsys.readouterr()


@pytest.mark.parametrize("quiet", [False, True])
@pytest.mark.parametrize("stream", ["request", "dump", "request+dump", "dump+request"])
def test_show_micro_tuning_requires_held_data(tmp_path, capsys, quiet, stream):
    request = bytes.fromhex("F0 43 20 7E 02 0A") + b"LM  MCRYM0\xF7"
    blocks = {"request": request, "dump": tuning_memory(0)}
    path = write(tmp_path, "tuning.syx", b"".join(blocks[p] for p in stream.split("+")))
    assert main([*(["-q"] if quiet else []), "show", "micro-tuning", str(path)]) == (
        0 if "dump" in stream else 1
    )
    captured = capsys.readouterr()
    assert captured.err == ""
    if "dump" in stream:
        assert captured.out.count("128 keys ·") == 1
        assert "equal temperament: every key is within half a step of it" in captured.out
    else:
        assert "no micro tuning records in this dump" in captured.out
        assert "128 keys" not in captured.out
    assert "not read:" not in captured.out
    assert "no checksum" not in captured.out


@pytest.mark.parametrize(
    "args", [["-q", "show", "all"], ["show", "summary"], ["show", "all"],
             ["show", "sysex"]]
)
def test_show_micro_tuning_request_stays_in_the_inventory(tmp_path, capsys, args):
    request = bytes.fromhex("F0 43 20 7E 02 0A") + b"LM  MCRYM0\xF7"
    path = write(tmp_path, "request.syx", request)
    assert main([*args, str(path)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "dump request:" in captured.out
    assert "Micro tuning memory 0" in captured.out
    assert "DX7II micro tuning dump" not in captured.out
    assert "instrument: micro tuning" not in captured.out


@pytest.mark.parametrize("with_data", [False, True])
@pytest.mark.parametrize("view", ["index", "sheet", "all"])
def test_performance_tuning_wording_ignores_a_request(tmp_path, capsys, with_data, view):
    request = bytes.fromhex("F0 43 20 7E 02 0A") + b"LM  MCRYM0\xF7"
    blob = voice_bank(["A VOICE", "B VOICE"]) + tuned_performance_bank() + request
    path = write(tmp_path, "performance.syx", blob + (tuning_memory(0) if with_data else b""))
    commands = {
        "index": ["show", "performance", str(path)],
        "sheet": ["show", "performance", str(path), "--sheet"],
        "all": ["show", "all", str(path)],
    }
    assert main(commands[view]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    expected = "the scale is in this file" if with_data else "data not in this dump"
    unwanted = "data not in this dump" if with_data else "the scale is in this file"
    assert f"user 1 ({expected})" in captured.out
    assert unwanted not in captured.out


@pytest.mark.parametrize("quiet", [False, True])
@pytest.mark.parametrize(
    "signature, size, group, label",
    [(b"LM  8973S_", 112, "system", "system set-up"),
     (b"LM  FKSYE_", 502, "key-scaling", "fractional key scaling"),
     (b"LM  FKSYC_", 502, "key-scaling", "fractional key scaling"),
     (b"LM  123456", 10, "other", "other")],
)
def test_show_shared_universal_request_has_no_records(
    tmp_path, capsys, quiet, signature, size, group, label
):
    request = b"\xF0\x43\x20\x7E" + bytes([size >> 7, size & 127]) + signature + b"\xF7"
    path = write(tmp_path, "request.syx", request)
    assert main([*(["-q"] if quiet else []), "show", group, str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.err == ""
    assert f"no {label} records in this dump" in captured.out
    assert "not read:" not in captured.out
    assert "no checksum" not in captured.out


@pytest.mark.parametrize("request_first", [True, False])
@pytest.mark.parametrize("group", ["system", "key-scaling"])
def test_show_shared_universal_request_preserves_actual_records(
    tmp_path, capsys, request_first, group
):
    if group == "system":
        signature, size = b"LM  8973S_", 112
        bulk = universal_block(signature, size)
    else:
        signature, size = b"LM  FKSYE_", 502
        bulk = fractional_scaling_edit_buffer()
    request = b"\xF0\x43\x20\x7E" + bytes([size >> 7, size & 127]) + signature + b"\xF7"
    path = write(tmp_path, "mixed.syx", request + bulk if request_first else bulk + request)
    assert main(["show", group, str(path)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.count("checksum ok") == 1
    assert "dump request:" not in captured.out
    assert "not read:" not in captured.out
    assert "no checksum" not in captured.out


@pytest.mark.parametrize("status", [0x30, 0x70, 0x80, 0x90])
@pytest.mark.parametrize("bulk_shaped", [False, True], ids=["change-body", "bulk-body"])
@pytest.mark.parametrize("command", [
    ("show",), ("show", "all"), ("show", "sysex"),
    ("-q", "show", "all"), ("-q", "show", "sysex"),
], ids=["summary", "all", "sysex", "quiet-all", "quiet-sysex"])
def test_show_unsupported_substatus_is_malformed_with_safe_inventory(
    tmp_path, capsys, status, bulk_shaped, command
):
    body = message(9, dx7.INIT_VOICE * 32)[3:-1] if bulk_shaped else b"\x19\x4d\x00"
    blob = bytes([0xF0, 0x43, status]) + body + b"\xf7"
    path = write(tmp_path, "unsupported.syx", blob)
    assert main([*command, str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out
    assert captured.err == "dxconvey: unsupported.syx has malformed content\n"
    assert "Traceback" not in captured.out + captured.err
    assert "parameter change" not in captured.out and "DATA-CHG" not in captured.out
    assert "VMEM" not in captured.out and "32 voices" not in captured.out
    assert max(map(len, captured.out.splitlines())) <= REPORT_WIDTH
    if "sysex" in command and "-q" in command:
        assert "?" in captured.out
    elif "sysex" in command:
        assert (f"unsupported Yamaha substatus 0x{status >> 4:X} (status 0x{status:02X})"
                in " ".join(captured.out.split()))
    elif "-q" in command:
        assert captured.out == "unsupported.syx: no DX7/DX7II bank content found\n"
    else:
        assert f"unsupported Yamaha substatus 0x{status >> 4:X} (status 0x{status:02X})" in captured.out


# Every CLI float option: scaling and LFO rates/ramps use integers instead.
_FLOAT_OPTION_CASES = [
    ("envelope", "--sustain"),
    ("envelope", "--hold"),
    ("envelope", "--window"),
    ("lfo waves", "--cycles"),
    ("lfo waves", "--seconds"),
    ("lfo voice", "--cycles"),
    ("lfo voice", "--seconds"),
    ("tuning voice", "--snap"),
]


def numeric_command(subject: str, path) -> list[str]:
    argv = ["instrument", *subject.split()]
    if subject.endswith("voice"):
        argv += [str(path), "--slot", "1"]
    if subject.startswith("lfo"):
        argv += ["--plot", "--wave", "sine"]
    elif subject == "envelope":
        argv += ["--plot"]
    return argv


@pytest.mark.parametrize("subject,option", _FLOAT_OPTION_CASES)
@pytest.mark.parametrize("value", [
    "nan", "+nan", "-nan", "NaN", "inf", "+inf", "-inf", "INF",
    "infinity", "+Infinity", "-Infinity", "1e309", "-1e309",
])
@pytest.mark.parametrize("quiet", [False, True])
def test_cli_float_options_refuse_nonfinite_values(
    tmp_path, capsys, monkeypatch, subject, option, value, quiet
):
    path = write(tmp_path, "bank.syx", voice_bank(["FINITE"]))
    monkeypatch.chdir(tmp_path)
    before = {entry.name: entry.read_bytes() for entry in tmp_path.iterdir()}
    argv = numeric_command(subject, path)
    # '=' makes negative special floats unambiguous to argparse as values.
    if quiet:
        argv.insert(0, "-q")
    assert main([*argv, f"{option}={value}"]) == 2
    answer = capsys.readouterr()
    assert answer.out == ""
    assert option in answer.err
    assert "finite" in answer.err
    assert "Traceback" not in answer.err
    assert "usage:" not in answer.err
    assert len(answer.err.splitlines()) == 1
    assert {entry.name: entry.read_bytes() for entry in tmp_path.iterdir()} == before


@pytest.mark.parametrize("subject,option", _FLOAT_OPTION_CASES)
@pytest.mark.parametrize("value", ["0.125", "+1", "1e1"])
def test_cli_float_options_keep_finite_values(tmp_path, capsys, subject, option, value):
    path = write(tmp_path, "bank.syx", voice_bank(["FINITE"]))
    before = {entry.name: entry.read_bytes() for entry in tmp_path.iterdir()}
    assert main([*numeric_command(subject, path), option, value]) == 0
    answer = capsys.readouterr()
    assert answer.out.strip()
    assert answer.err == ""
    assert {entry.name: entry.read_bytes() for entry in tmp_path.iterdir()} == before


@pytest.mark.parametrize("subject,option", _FLOAT_OPTION_CASES)
@pytest.mark.parametrize("value", ["0", "-0.0", "-0.125"])
def test_cli_float_options_keep_existing_bounds(tmp_path, capsys, subject, option, value):
    path = write(tmp_path, "bank.syx", voice_bank(["FINITE"]))
    zero_allowed = option in ("--sustain", "--hold", "--snap")
    accepted = zero_allowed and float(value) == 0
    assert main([*numeric_command(subject, path), option, value]) == (0 if accepted else 2)
    answer = capsys.readouterr()
    assert bool(answer.out) == accepted
    assert bool(answer.err) != accepted
    assert "Traceback" not in answer.err


@pytest.mark.parametrize("value", ["nan", "inf", "+Infinity"])
def test_cli_float_options_refuse_separate_nonfinite_values(capsys, value):
    assert main(["instrument", "envelope", "--sustain", value]) == 2
    answer = capsys.readouterr()
    assert answer.out == ""
    assert "--sustain" in answer.err and "finite" in answer.err


@pytest.mark.parametrize("value", ["-nan", "-inf", "-Infinity"])
def test_cli_float_options_keep_argparse_negative_token_refusal(capsys, value):
    with pytest.raises(SystemExit) as problem:
        main(["instrument", "envelope", "--sustain", value])
    assert problem.value.code == 2
    answer = capsys.readouterr()
    assert answer.out == ""
    assert "--sustain: expected one argument" in answer.err
    assert "Traceback" not in answer.err


def test_cli_text_settings_are_not_float_options(tmp_path, capsys):
    # Neither a name filter nor a conversion's named PEG table is a float argument.
    from dxconvey.convert import PEG_TABLES
    from dxconvey.cli import _peg_factors

    path = write(tmp_path, "bank.syx", voice_bank(["Infinity"]))
    assert main(["show", "voice", str(path), "--name", "Infinity"]) == 0
    answer = capsys.readouterr()
    assert "Infinity" in answer.out and answer.err == ""
    for name, factors in PEG_TABLES.items():
        assert _peg_factors(name) == factors


def test_cli_float_option_inventory_matches_the_parser():
    import argparse
    from dxconvey.cli import build_parser

    found = set()

    def walk(parser, trail=()):
        for action in parser._actions:
            if action.type is float:
                assert len(action.option_strings) == 1
                found.add((" ".join(trail), action.option_strings[0]))
            if isinstance(action, argparse._SubParsersAction):
                for name, child in action.choices.items():
                    walk(child, (*trail, name))

    walk(build_parser())
    assert found == {("instrument " + subject, option) for subject, option in _FLOAT_OPTION_CASES}


@pytest.mark.parametrize("subject,option", _FLOAT_OPTION_CASES)
def test_cli_float_option_parser_keeps_large_finite_values(subject, option):
    from dxconvey.cli import build_parser

    # Parsing has no arbitrary cap. Rendering extreme finite windows is a
    # separate, model/grid question, not a refusal policy of the parser.
    args = build_parser().parse_args([
        *numeric_command(subject, "bank.syx"), f"{option}=1e308"
    ])
    assert getattr(args, option[2:]) == 1e308
