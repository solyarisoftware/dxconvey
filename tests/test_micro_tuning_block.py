"""The micro tuning block, decoded: 128 keys of two bytes, and the unit as a model.

The layout is Yamaha's (*MIDI Technical Data and Charts*, 5-7, p. 23): key *n* sits at
bytes 2n and 2n+1, the high seven bits then the low, 256 bytes in all.  The **unit** is
not published for the block: the step the instrument publishes for its own intonation
table is 1200/1024 cents, and a position that spans ten octaves can only be an absolute
pitch — so it is applied as a model, and the sheet says so.  These tests pin the layout,
the arithmetic of the model, and the word `model` in the answer.
"""
from __future__ import annotations

import math
import re

import pytest

from dxconvey import dx7, report, sysex
from dxconvey.bundle import Bundle
from dxconvey.cli import main
from dxconvey.text import REPORT_WIDTH


def block(signature: bytes, positions: list[int]) -> bytes:
    """One universal dump of a micro tuning table, framed and checksummed."""
    body = b"".join(bytes([position >> 7, position & 0x7F]) for position in positions)
    data = signature + body
    return (
        bytes([0xF0, 0x43, 0, 0x7E, len(data) >> 7, len(data) & 0x7F])
        + data
        + bytes([sysex.checksum(data), 0xF7])
    )


def equal_temperament() -> list[int]:
    return [round(key * 1024 / 12) for key in range(128)]


def test_the_table_is_128_keys_of_two_bytes():
    """The layout is the manual's: key *n* at bytes 2n and 2n+1, high then low."""
    positions = [(key * 37) % 10800 for key in range(128)]
    message = sysex.parse(block(b"LM  MCRYE_", positions)).messages[0]
    assert len(message.data) == dx7.MICRO_TUNING_TABLE_SIZE + 10
    assert dx7.decode_micro_tuning(message.data) == positions


def test_a_table_of_the_other_length_is_read_too():
    """A record without its ten-byte name is the same table, and the decoder says so."""
    positions = equal_temperament()
    body = block(b"LM  MCRYE_", positions)[6 + 10 : -2]
    assert len(body) == dx7.MICRO_TUNING_TABLE_SIZE
    assert dx7.decode_micro_tuning(body) == positions


def test_a_table_of_the_wrong_size_is_refused_by_its_size():
    with pytest.raises(ValueError, match="128 keys, two each"):
        dx7.decode_micro_tuning(bytes(200))


def test_an_equal_tempered_table_decodes_within_half_a_step():
    """The model's own sanity check: 12-ET cannot be exact in 1/1024-octave steps.

    Note *n* of equal temperament sits at n x 1024/12 positions, which is not an
    integer; the error the instrument must live with is half a step, and a decoder
    that showed less would be doing arithmetic the instrument does not do.
    """
    deviations = dx7.micro_tuning_deviations(equal_temperament())
    assert max(abs(value) for value in deviations) <= dx7.MICRO_TUNING_QUANTUM / 2


def test_a_quarter_tone_table_is_fifty_cents_high():
    positions = [
        round((key * 100 + 50) / dx7.MICRO_TUNING_QUANTUM) for key in range(128)
    ]
    deviations = dx7.micro_tuning_deviations(positions)
    for value in deviations:
        assert abs(value - 50) <= dx7.MICRO_TUNING_QUANTUM / 2 + 0.01, value


def test_the_sheet_says_the_unit_is_a_model(tmp_path, capsys):
    path = tmp_path / "mt.syx"
    path.write_bytes(block(b"LM  MCRYE_", equal_temperament()))
    assert main(["show", "micro-tuning", str(path)]) == 0
    out = capsys.readouterr().out
    assert "[model]" in out
    assert "128 keys" in out
    assert "equal temperament: every key is within half a step of it" in out


def test_a_tuning_that_repeats_by_octave_is_drawn_once(tmp_path, capsys):
    """A quarter-tone table is one octave of twelve numbers, and the sheet says so."""
    positions = [
        round((key * 100 + 50) / dx7.MICRO_TUNING_QUANTUM) for key in range(128)
    ]
    path = tmp_path / "mt.syx"
    path.write_bytes(block(b"LM  MCRYM0", positions))
    assert main(["show", "micro-tuning", str(path)]) == 0
    out = capsys.readouterr().out
    assert "one octave, repeated over the 128 keys" in out
    assert "C  +50.4" in out or "C  +50.0" in out, out


def test_a_per_key_tuning_lists_the_keys_that_are_off(tmp_path, capsys):
    """Keys that do not repeat by octave are listed one by one, with their names."""
    positions = equal_temperament()
    positions[60] = round((60 * 100 - 30) / dx7.MICRO_TUNING_QUANTUM)
    path = tmp_path / "mt.syx"
    path.write_bytes(block(b"LM  MCRYE_", positions))
    assert main(["show", "micro-tuning", str(path)]) == 0
    out = capsys.readouterr().out
    assert "1 of the 128 keys are off equal temperament" in out
    assert _per_key_rows(out) == ["C4  -30.5"]


def test_a_block_of_the_wrong_length_is_a_sentence_and_not_a_traceback(tmp_path, capsys):
    """Exit 1, because a malformed record is a read file whose content is wrong."""
    data = b"LM  MCRYE_" + bytes(120)
    path = tmp_path / "short.syx"
    path.write_bytes(
        bytes([0xF0, 0x43, 0, 0x7E, len(data) >> 7, len(data) & 0x7F])
        + data
        + bytes([sysex.checksum(data), 0xF7])
    )
    assert main(["show", "micro-tuning", str(path)]) == 1
    out = capsys.readouterr().out
    assert "not read: 130 data bytes" in out, out


@pytest.mark.parametrize("header", [True, False])
@pytest.mark.parametrize("stream", ["request", "dump", "request+dump", "dump+request"])
def test_report_micro_tuning_records_exclude_requests(header, stream):
    request = bytes.fromhex("F0 43 20 7E 02 0A") + b"LM  MCRYM0\xF7"
    bulk = block(b"LM  MCRYM0", equal_temperament())
    blocks = {"request": request, "dump": bulk}
    bundle = Bundle.from_bytes(b"".join(blocks[part] for part in stream.split("+")))
    assert report.has_records(bundle, "micro-tuning") == ("dump" in stream)
    rendered = report.render_records(bundle, "micro-tuning", header=header)
    if "dump" in stream:
        assert rendered.count("128 keys ·") == 1
        assert rendered.count("checksum ok") == 1
        assert "equal temperament: every key is within half a step of it" in rendered
        assert "dump request:" not in rendered
    else:
        assert "no micro tuning records in this dump" in rendered
        assert "128 keys" not in rendered
    assert "not read:" not in rendered
    assert "no checksum" not in rendered


def _per_key_rows(output: str) -> list[str]:
    return [
        line.strip() for line in output.splitlines()
        if re.fullmatch(r"\s+[A-G]#?-?\d+\s*[+-]\d+\.\d", line)
    ]


def _micro_tuning_cli(tmp_path, capsys, positions, quiet):
    payload = block(b"LM  MCRYE_", positions)
    message = sysex.parse(payload).messages[0]
    assert message.checksum_ok is True
    assert not message.problems
    assert dx7.decode_micro_tuning(message.data) == positions
    path = tmp_path / "mt.syx"
    path.write_bytes(payload)
    assert main((["-q"] if quiet else []) + ["show", "micro-tuning", str(path)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert max(map(len, captured.out.splitlines())) <= REPORT_WIDTH
    assert "[model]" in captured.out
    assert "checksum ok" in captured.out
    return captured.out


@pytest.mark.parametrize("quiet", [False, True])
@pytest.mark.parametrize("key", [60, 61])
@pytest.mark.parametrize("shift", [-26, 26, -1, 1])
def test_per_key_report_excludes_storage_quantization(tmp_path, capsys, quiet, key, shift):
    """Exact and quantized ET keys count only deliberate shifts beyond half a step."""
    positions = equal_temperament()
    baseline = dx7.micro_tuning_deviations(positions)
    assert baseline[60] == 0
    assert baseline[61] == -0.391
    positions[key] += shift
    deviations = dx7.micro_tuning_deviations(positions)
    out = _micro_tuning_cli(tmp_path, capsys, positions, quiet)
    assert "1 of the 128 keys are off equal temperament" in out
    assert _per_key_rows(out) == [f"{dx7.note_name(key):<4}{deviations[key]:+.1f}"]
    assert dx7.micro_tuning_deviations(positions) == deviations
    assert deviations[:key] + deviations[key + 1:] == baseline[:key] + baseline[key + 1:]


@pytest.mark.parametrize("quiet", [False, True])
def test_per_key_report_counts_multiple_shifted_keys(tmp_path, capsys, quiet):
    positions = equal_temperament()
    for key, shift in ((60, 26), (61, -26), (62, 1), (63, -1)):
        positions[key] += shift
    deviations = dx7.micro_tuning_deviations(positions)
    out = _micro_tuning_cli(tmp_path, capsys, positions, quiet)
    assert "4 of the 128 keys are off equal temperament" in out
    assert _per_key_rows(out) == [
        f"{dx7.note_name(key):<4}{deviations[key]:+.1f}" for key in (60, 61, 62, 63)
    ]


@pytest.mark.parametrize("quiet", [False, True])
@pytest.mark.parametrize("quartertone", [False, True])
def test_quantization_fix_preserves_equal_temperament_and_octave_reports(
    tmp_path, capsys, quiet, quartertone,
):
    positions = (
        [round((key * 100 + 50) / dx7.MICRO_TUNING_QUANTUM) for key in range(128)]
        if quartertone else equal_temperament()
    )
    out = _micro_tuning_cli(tmp_path, capsys, positions, quiet)
    assert "keys are off equal temperament" not in out
    assert _per_key_rows(out) == []
    if quartertone:
        assert "one octave, repeated over the 128 keys:" in out
        octave = dx7.micro_tuning_deviations(positions)[:12]
        rows = [
            line.strip() for line in out.splitlines()
            if re.fullmatch(r"\s+[A-G]#?\s+[+-]\d+\.\d", line)
        ]
        assert rows == [
            f"{name:<3}{value:+.1f}" for name, value in zip(dx7.PITCH_CLASSES, octave)
        ]
    else:
        assert "equal temperament: every key is within half a step of it" in out


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("boundary", ["below", "at", "above"])
@pytest.mark.parametrize("per_key", [False, True])
def test_report_uses_the_existing_inclusive_half_step_boundary(
    tmp_path, capsys, monkeypatch, sign, boundary, per_key,
):
    """Probe selection at the exact boundary, not representable by stored ET positions.

    Decoding rounds to 0.001 cents; inject deviations only here to isolate the existing
    report predicate, using adjacent floats rather than a second tolerance.
    """
    half_step = dx7.MICRO_TUNING_QUANTUM / 2
    value = {
        "below": math.nextafter(half_step, 0),
        "at": half_step,
        "above": math.nextafter(half_step, math.inf),
    }[boundary] * sign
    deviations = [0.0] * 128
    deviations[60] = value
    if per_key:
        deviations[63] = 30.0
    monkeypatch.setattr(dx7, "micro_tuning_deviations", lambda positions: deviations.copy())
    out = _micro_tuning_cli(tmp_path, capsys, equal_temperament(), False)
    rows = [f"C4  {value:+.1f}"] if boundary == "above" else []
    if per_key:
        rows.append("D#4 +30.0")
    assert _per_key_rows(out) == rows
    if rows:
        assert f"{len(rows)} of the 128 keys are off equal temperament" in out
    else:
        assert "equal temperament: every key is within half a step of it" in out
