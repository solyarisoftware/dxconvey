"""Essential controller evidence is independent of optional function settings."""

import pytest

from dxconvey import dx7, sysex
from dxconvey.cli import main
from dxconvey.text import REPORT_WIDTH
from synthetic import change_stream, message, performance


def controller_source(tmp_path, ranges, *, performance_mode=1):
    path = tmp_path / "perf.syx"
    voices = []
    for name in (b"Range A", b"Range B"):
        raw = bytearray(dx7.INIT_VOICE)
        raw[118:128] = name.ljust(10)
        voices.append(bytes(raw))
    data = message(9, b"".join(voices) + dx7.INIT_VOICE * 30)
    if ranges is not None:
        raw = bytearray(dx7.INIT_SUPPLEMENT)
        for _, _, fields in dx7.FUNCTION_CONTROLLERS:
            for field, value in zip(fields, ranges):
                dx7.DEFAULT_SUPPLEMENT.supplement_field(field).set(raw, value)
        data = message(6, bytes(raw) * 32) + data
    path.write_bytes(data + message(
        0x7E, dx7.PERFORMANCE_BANK_SIGNATURE
        + performance(name=b"Controllers", mode=performance_mode) + dx7.INIT_PERFORMANCE * 31,
    ))
    return path


def registers(out, kind):
    patterns = {
        "banks": "*_1-32.txt",
        "voices": "*_voices.txt",
        "performances": "*/register.txt",
        "package": "*/DX7/*_1-32.txt",
    }
    paths = sorted(out.glob(patterns[kind]))
    assert paths
    return [path.read_text(encoding="utf-8") for path in paths]


@pytest.mark.parametrize("kind", ("banks", "voices", "performances", "package"))
@pytest.mark.parametrize("mode", ("register", "sysex", "off"))
@pytest.mark.parametrize("ranges", ((51, 45, 61), (51, 51, 0), (0, 0, 0), None),
                         ids=("unequal", "equal", "inactive", "unknown"))
def test_controller_evidence_in_every_export_and_mode(tmp_path, kind, mode, ranges):
    path = controller_source(tmp_path, ranges)
    original = path.read_bytes()
    out = tmp_path / "out"
    args = ["convert", kind, str(path), "--function-params", mode, "-o", str(out)]
    assert main(args) == 0
    for text in registers(out, kind):
        flat = " ".join(text.split())
        assert "controller transfer" in flat
        assert "one set" in flat and "whole instrument" in flat
        assert max(map(len, text.splitlines())) <= REPORT_WIDTH
        if ranges is None:
            assert "controller ranges unknown" in flat
            assert "no DX7 value is proposed" in flat
            assert not list(out.rglob("block-*.syx"))
            assert "nothing to set: the factory values" not in flat
        else:
            for _, label, _ in dx7.FUNCTION_CONTROLLERS:
                assert label in flat
            assert f"source pitch {ranges[0]}, amplitude {ranges[1]}, EG bias {ranges[2]}" in flat
            target_range = max(ranges)
            assign = sum(1 << bit for bit, value in enumerate(ranges) if value)
            assert f"proposed DX7 range {target_range}, assign {assign}" in flat
            if ranges == (51, 45, 61):
                assert "approximation: unequal active ranges" in flat
            elif ranges == (51, 51, 0):
                assert "active numeric ranges retained" in flat
                assert "approximation: unequal active ranges" not in flat
            else:
                assert "inactive for these destinations" in flat
                assert "approximation: unequal active ranges" not in flat
    settings_files = list(out.rglob("block-*.syx"))
    assert bool(settings_files) == (mode == "sysex" and ranges is not None)
    for settings_file in settings_files:
        parsed = sysex.parse(settings_file.read_bytes())
        assert parsed.ok
        by_number = {m.data[1]: m.data[2] for m in parsed.messages[:14]}
        expected = ranges or (0, 0, 0)  # historical fallback, not an inferred reading
        for number, _, _ in dx7.FUNCTION_CONTROLLERS:
            assert by_number[number] == max(expected)
            assert by_number[number + 1] == sum(
                1 << bit for bit, value in enumerate(expected) if value
            )
    assert path.read_bytes() == original
    snapshot = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert main(args) == 2  # an existing export cannot be silently replaced
    assert {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()} == snapshot
    assert path.read_bytes() == original


def test_same_target_setting_keeps_each_voices_source_evidence(tmp_path):
    path = controller_source(tmp_path, (51, 45, 61))
    # Same range and assignment, different source values: one target block must
    # not turn the first voice's source evidence into a claim about both voices.
    data = path.read_bytes()
    raw = bytearray(dx7.INIT_SUPPLEMENT)
    raw[9:12] = bytes((61, 61, 61))
    first = bytearray(dx7.INIT_SUPPLEMENT)
    first[9:12] = bytes((51, 45, 61))
    bank = bytes(first) + bytes(raw) + dx7.INIT_SUPPLEMENT * 30
    original_message = message(6, data[6:6 + 32 * dx7.SUPPLEMENT_SIZE])
    path.write_bytes(message(6, bank) + data[len(original_message):])
    out = tmp_path / "out"
    assert main(["convert", "voices", str(path), "--function-params", "sysex", "-o", str(out)]) == 0
    text = next(out.glob("*_voices.txt")).read_text(encoding="utf-8")
    # Target settings are grouped, essential source evidence stays per voice.
    target_table, voice_rows = text.split("perf_Range-A.syx\n", 1)
    assert "largest of pitch 51" not in target_table
    a, b = voice_rows.split("perf_Range-B.syx\n", 1)
    assert "source pitch 51, amplitude 45, EG bias 61" in " ".join(a.split())
    assert "approximation: unequal active ranges" in a
    assert "source pitch 61, amplitude 61, EG bias 61" in " ".join(b.split())
    assert "active numeric ranges retained" in " ".join(b.split())
    parsed = sysex.parse(change_stream(next(out.glob("*function-params"))))
    assert parsed.ok and len(parsed.messages) == 28  # one shared target + inactive


@pytest.mark.parametrize("kind", ("banks", "voices", "performances", "package"))
def test_function_modes_change_no_voice_or_bank_bytes(tmp_path, kind):
    path = controller_source(tmp_path, (99, 1, 0))
    exported = []
    for mode in ("register", "sysex", "off"):
        out = tmp_path / mode
        assert main(["convert", kind, str(path), "--function-params", mode, "-o", str(out)]) == 0
        exported.append({
            p.relative_to(out): p.read_bytes() for p in out.rglob("*.syx")
            if not p.name.startswith("block-")
        })
    assert exported[0] == exported[1] == exported[2]


@pytest.mark.parametrize("performance_mode", (0, 1, 2), ids=("single", "dual", "split"))
@pytest.mark.parametrize("mode", ("register", "sysex", "off"))
def test_performance_controller_evidence_names_only_active_voices(tmp_path, mode, performance_mode):
    path = controller_source(tmp_path, (0, 99, 0), performance_mode=performance_mode)
    out = tmp_path / "out"
    assert main(["convert", "performances", str(path), "--function-params", mode, "-o", str(out)]) == 0
    text = next(out.glob("*/register.txt")).read_text(encoding="utf-8")
    flat = " ".join(text.split())
    assert "VOICE A (DX7II 1) · Range A" in flat
    assert "proposed DX7 range 99, assign 2" in flat
    assert ("VOICE B (DX7II 2) · Range B" in flat) == (performance_mode != 0)
    if mode != "off":
        assert "Settings to recreate on the DX7" in flat
        assert text.count("Settings to recreate on the DX7") == (1 if performance_mode == 0 else 2)
        assert "every voice of this bank" not in flat
    else:
        assert "Settings to recreate on the DX7" not in flat


UNSUPPORTED = (
    "foot1_volume", "breath_pitch_bias", "aftertouch_pitch_bias",
    *(f"{prefix}_{destination}" for prefix in ("foot2", "midi")
      for destination in ("pitch_mod", "ampl_mod", "eg_bias", "volume")),
)


def test_controller_verdicts_distinguish_separate_settings_from_no_destination():
    for name in UNSUPPORTED:
        field = dx7.DEFAULT_SUPPLEMENT.supplement_field(name)
        assert field.dx7 == dx7.NOT_CARRIED
    for _, _, fields in dx7.FUNCTION_CONTROLLERS:
        assert all(dx7.DEFAULT_SUPPLEMENT.supplement_field(name).dx7 == dx7.FUNCTION
                   for name in fields)


@pytest.mark.parametrize("kind", ("banks", "voices", "performances", "package"))
@pytest.mark.parametrize("mode", ("register", "sysex", "off"))
def test_extra_destinations_are_not_misreported_as_separate_dx7_settings(tmp_path, kind, mode):
    path = controller_source(tmp_path, (0, 0, 0))
    raw = bytearray(dx7.INIT_SUPPLEMENT)
    for name in UNSUPPORTED:
        dx7.DEFAULT_SUPPLEMENT.supplement_field(name).set(raw, 99)
    bank = message(6, bytes(raw) * 32)
    path.write_bytes(bank + path.read_bytes()[len(bank):])
    out = tmp_path / "out"
    assert main(["convert", kind, str(path), "--function-params", mode, "-o", str(out)]) == 0
    for text in registers(out, kind):
        flat = " ".join(text.split())
        assert "inactive for these destinations" in flat  # only the three mapped destinations
        for name in UNSUPPORTED:
            field = dx7.DEFAULT_SUPPLEMENT.supplement_field(name)
            assert f"{field.label}: source 99; {dx7.NOT_CARRIED}" in flat
        assert max(map(len, text.splitlines())) <= REPORT_WIDTH
