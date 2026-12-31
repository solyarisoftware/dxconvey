"""The dedicated voice-file portability question, without a technical voice sheet."""

import re

import pytest

from dxconvey import dx7, sysex
from dxconvey.bundle import Bundle
from dxconvey.cli import main
from dxconvey.convert import convert_voice
from dxconvey.portability import render_voice_portability


def _message(fmt, data):
    if fmt == 5 and len(data) == dx7.SUPPLEMENT_SIZE:
        data = dx7.unpack_aced(data)
    return bytes([0xF0, 0x43, 0, fmt, len(data) >> 7, len(data) & 127]) + data + bytes([sysex.checksum(data), 0xF7])


def _dump(tmp_path, params=None, *, raw=None, extra_bank=False):
    voice = bytearray(raw or dx7.INIT_VOICE)
    voice[118:128] = b"DEMO      "
    data = _message(9, bytes(voice) + dx7.INIT_VOICE * 31)
    if params is not None:
        supplement = bytearray(dx7.INIT_SUPPLEMENT)
        for name, value in params.items():
            dx7.DEFAULT_SUPPLEMENT.supplement_field(name).set(supplement, value)
        data += _message(6, bytes(supplement) + dx7.INIT_SUPPLEMENT * 31)
    if extra_bank:
        data += _message(9, bytes(voice) + dx7.INIT_VOICE * 31)
    path = tmp_path / "portability.syx"
    path.write_bytes(data)
    return path


def _show(path, capsys, *options, quiet=False):
    code = main((["-q"] if quiet else []) + ["show", "portability", str(path), *options])
    captured = capsys.readouterr()
    assert captured.err == ""
    assert code == 0
    assert all(len(line) <= 76 and line == line.rstrip() for line in captured.out.splitlines())
    return captured.out


def test_default_and_plain_voice_data_are_not_invented_differences(tmp_path, capsys):
    out = _show(_dump(tmp_path, {}), capsys)
    assert "portability exact" in out
    assert "No DX7II-only voice settings are set." in out
    assert "\nchanged\n" not in out and "not included" not in out
    out = _show(_dump(tmp_path), capsys)
    assert "128-byte voice data → DX7 voice file" in out
    assert "No DX7II supplement is present" in " ".join(out.split())
    assert "portability exact" in out


def test_actual_changes_match_the_default_converter(tmp_path, capsys):
    raw = bytearray(dx7.INIT_VOICE)
    raw[106:110] = bytes((99, 70, 30, 0))
    path = _dump(tmp_path, {"ams_op1": 7, "ams_op2": 2, "pitch_eg_range": 2}, raw=raw)
    out = _show(path, capsys)
    bundle = Bundle.from_file(path)
    voice = bundle.voice_at(1)
    target, _ = convert_voice(voice, bundle.supplement_for(voice))
    unchanged, changed = out.split("\nchanged\n", 1)
    assert "OP2: 2" in unchanged and "OP1" not in unchanged
    assert "OP1: 7 → 3" in changed and "OP2" not in changed
    assert f"Levels: {tuple(voice.raw[106:110])} → {tuple(target[106:110])}." in changed
    assert "default proportional mapping" in changed
    assert "portability close" in out


def test_flat_pitch_levels_are_not_reported_as_numeric_changes(tmp_path, capsys):
    out = _show(_dump(tmp_path, {"pitch_eg_range": 2}), capsys)
    assert "\nunchanged\n  pitch envelope" in out
    assert "\nchanged\n" not in out
    assert "(50, 50, 50, 50) → (50, 50, 50, 50)" in out


@pytest.mark.parametrize("levels, expect_offset_loss", [
    ((49, 49, 49, 49), True),
    ((50, 50, 50, 50), False),
    ((49, 50, 49, 50), False),
    ((30, 30, 30, 30), False),
])
def test_close_explains_adaptation_and_only_neutralized_constant_offsets(tmp_path, capsys, levels, expect_offset_loss):
    raw = bytearray(dx7.INIT_VOICE)
    raw[106:110] = bytes(levels)
    path = _dump(tmp_path, {"pitch_eg_range": 3}, raw=raw)
    out = _show(path, capsys)
    flat = " ".join(out.split())
    assert "portability close" in out
    assert "No settings are excluded, but values are adapted to the DX7." in flat
    assert ("constant pitch offset, not a rise or fall" in flat) == expect_offset_loss
    assert ("this offset is lost" in flat) == expect_offset_loss
    if expect_offset_loss:
        assert "50 (neutral)" in flat
        assert out.index("constant pitch offset") < out.index("Levels:")
        assert "quantized to whole steps" in flat
    assert "no DX7 equivalent" not in out and "set by hand on the DX7" not in out


def test_ams_zero_keeps_the_vmem_value(tmp_path, capsys):
    raw = bytearray(dx7.INIT_VOICE)
    raw[5 * 17 + 13] = 3  # OP1: a zero supplement does not disable VMEM AMS.
    path = _dump(tmp_path, {"ams_op2": 2}, raw=raw)
    out = _show(path, capsys)
    assert "OP2: 2" in out
    assert "OP1: 0" not in out and "\nchanged\n" not in out


@pytest.mark.parametrize("field", dx7.AMEM_FIELDS, ids=lambda field: field.name)
def test_every_additional_field_has_a_readable_destination(tmp_path, capsys, field):
    default = field.get(dx7.INIT_SUPPLEMENT)
    value = 0 if default else 1
    path = _dump(tmp_path, {field.name: value})
    out = _show(path, capsys)
    assert "portability " in out
    if field.name not in dx7.REMAPPED_FIELDS:
        by_hand = field.name in dx7.FUNCTION_SETTING_FIELDS
        assert ("set by hand on the DX7" if by_hand else "no DX7 equivalent") in out
        assert field.group in out
    else:
        assert "\nunchanged\n" in out or "\nchanged\n" in out


def test_all_fields_and_zero_controller_ranges_fit_without_omission(tmp_path, capsys):
    params = {field.name: 0 if field.get(dx7.INIT_SUPPLEMENT) else 1 for field in dx7.AMEM_FIELDS}
    path = _dump(tmp_path, params)
    out = _show(path, capsys)
    assert "used as CS1: on" in out
    assert "foot controller 1" in out and "foot controller 2" in out
    assert "pitch EG" in out and "LFO" in out and "key scaling" in out
    out = _show(_dump(tmp_path, {"aftertouch_pitch_bias": 0}), capsys)
    assert "response ranges are set to zero" in out
    assert "    pitch bias range   0\n" in out
    assert "controls pitch bias" not in out


def test_missing_supplement_is_unknown_not_exact(tmp_path, capsys):
    path = _dump(tmp_path, {}, extra_bank=True)
    out = _show(path, capsys, "--slot", "33")
    assert "portability ?" in out
    assert "none is linked to this voice" in out
    assert "differences are unknown" in out
    assert "unchanged" not in out and "not included" not in out
    quiet = _show(path, capsys, "--slot", "33", quiet=True)
    assert quiet.split() == ["33", "DEMO", "?"]


def test_quiet_filters_all_and_empty_answers(tmp_path, capsys):
    path = _dump(tmp_path, {"ams_op1": 7})
    assert _show(path, capsys, "--slot", "1", "--name", "demo", quiet=True).split() == ["1", "DEMO", "close"]
    assert len(_show(path, capsys, "--all", quiet=True).splitlines()) == 32
    assert main(["show", "portability", str(path), "--name", "absent"]) == 1
    assert "no voice matches" in capsys.readouterr().err
    for options in (["--slot", "65"], ["--all", "--name", "demo"], ["--type", "unknown"]):
        assert main(["show", "portability", str(path), *options]) == 2
        assert capsys.readouterr().err


def test_standalone_voice_and_repeatable_slot_filters(tmp_path, capsys):
    raw = bytearray(dx7.INIT_VOICE)
    raw[118:128] = b"ONE VOICE "
    path = tmp_path / "single.syx"
    path.write_bytes(_message(0, dx7.unpack_vced(bytes(raw))) + _message(5, dx7.INIT_SUPPLEMENT))
    out = _show(path, capsys, "--slot", "1")
    assert "ONE VOICE" in out and "portability exact" in out
    quiet = _show(path, capsys, "--slot", "1", quiet=True)
    assert quiet.split() == ["-", "ONE", "VOICE", "exact"]
    path = _dump(tmp_path, {})
    out = _show(path, capsys, "--slot", "1", "--slot", "2", quiet=True)
    assert len(out.splitlines()) == 2


def test_no_voice_and_bad_checksum_exit_one(tmp_path, capsys):
    path = tmp_path / "no-voice.syx"
    path.write_bytes(_message(6, dx7.INIT_SUPPLEMENT * 32))
    assert main(["show", "portability", str(path)]) == 1
    assert "no voice matches" in capsys.readouterr().err
    path = _dump(tmp_path, {})
    data = bytearray(path.read_bytes())
    data[6 + dx7.VOICE_SIZE * 32] ^= 1  # A bad checksum, not bad parameter values.
    path.write_bytes(data)
    assert main(["show", "portability", str(path)]) == 1
    assert "Traceback" not in capsys.readouterr().err


def test_malformed_voice_data_is_a_content_error_not_a_traceback(tmp_path, capsys):
    raw = bytearray(dx7.INIT_VOICE)
    raw[106] = 100  # Seven-bit SysEx data, but an invalid pitch EG level.
    path = _dump(tmp_path, {"pitch_eg_range": 2}, raw=raw)
    assert main(["show", "portability", str(path)]) == 1
    assert "voice 1 pitch EG L1 is 100, expected 0..99" in capsys.readouterr().err


def test_lfo_mode_and_controller_ranges_are_explained_without_orphan_values(tmp_path, capsys):
    path = _dump(tmp_path, {
        "lfo_trigger": 1, "mod_wheel_pitch_mod": 51,
        "mod_wheel_ampl_mod": 45, "mod_wheel_eg_bias": 61,
    })
    out = _show(path, capsys)
    assert "The DX7II uses a separate LFO for each note (multi mode)." in out
    assert "The DX7 uses one shared LFO" in out
    assert "notes follow the same modulation cycle" in out
    assert "trigger: multi" not in out
    assert "Stored ranges:" not in out
    rows = [line for line in out.splitlines() if line.strip().endswith(("51", "45", "61"))]
    assert rows == [
        "    pitch modulation range      51",
        "    amplitude modulation range  45",
        "    EG bias range               61",
    ]
    assert all(len(row) == len(rows[0]) for row in rows)


@pytest.mark.parametrize("params, velocity, scaling", [
    ({"pitch_eg_by_velocity": 1}, True, False),
    ({"pitch_eg_rate_scaling_depth": 2}, False, True),
    ({"pitch_eg_by_velocity": 1, "pitch_eg_rate_scaling_depth": 2}, True, True),
])
def test_nonportable_pitch_envelope_explains_only_its_present_settings(tmp_path, capsys, params, velocity, scaling):
    out = _show(_dump(tmp_path, params), capsys)
    assert ("How hard you play changes the pitch envelope." in out) == velocity
    assert ("The pitch envelope runs faster on higher notes." in out) == scaling
    if velocity:
        assert out.index("How hard you play") < out.index("by velocity: on.")
    if scaling:
        assert out.index("runs faster") < out.index("rate scaling depth: 2.")
    assert "portability lossy" in out


def test_voice_list_handles_unknown_plain_and_standalone_inputs(tmp_path, capsys):
    path = _dump(tmp_path, {}, extra_bank=True)
    assert main(["show", "voice", str(path)]) == 0
    out = capsys.readouterr().out
    assert re.search(r"^  33 DEMO .* \?", out, re.M)
    assert "? = this file has no supplement for the voice." in out
    # slot 33 has no supplement, so its data is not identical to slot 1
    rows = [line for line in out.splitlines() if re.match(r"\s+\d+ [^ ]", line)]
    assert len(rows) == 2 and all(not line[52:].strip() for line in rows)
    assert all(line == line.rstrip() for line in rows)
    assert not any("INIT VOICE" in line for line in rows)
    assert all(len(line) <= 76 for line in out.splitlines())

    plain = _dump(tmp_path)
    assert main(["show", "voice", str(plain)]) == 0
    out = capsys.readouterr().out
    assert "on a DX7" not in out and "?" not in out

    raw = bytearray(dx7.INIT_VOICE)
    raw[118:128] = b"ONE VOICE "
    single = tmp_path / "single.syx"
    single.write_bytes(_message(0, dx7.unpack_vced(bytes(raw))) + _message(5, dx7.INIT_SUPPLEMENT))
    assert main(["show", "voice", str(single)]) == 0
    out = capsys.readouterr().out
    assert re.search(r"^   - ONE VOICE .* exact", out, re.M)


def test_renderer_agrees_with_shared_verdict_for_every_voice(tmp_path):
    for params in ({}, {"ams_op1": 1}, {"ams_op1": 7}, {"unison": 1}):
        bundle = Bundle.from_file(_dump(tmp_path, params))
        voice = bundle.voice_at(1)
        expected = bundle.supplement_for(voice).portability().level
        assert render_voice_portability(bundle, voice, quiet=True).split()[-1] == expected
