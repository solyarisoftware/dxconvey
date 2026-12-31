"""Musician-facing settings retain technical evidence and complete voice sheets."""

import pytest

from dxconvey import dx7, report
from dxconvey.bundle import Bundle
from dxconvey.cli import main
from dxconvey.convert import FUNCTION_SETTINGS_KEY, _setting_lines
from test_controller_conversion import controller_source, registers


def flat(lines):
    return " ".join("\n".join(lines).split())


@pytest.mark.parametrize("mask", range(8))
def test_controller_destinations_are_words_before_technical_codes(mask):
    raw = bytearray(dx7.INIT_SUPPLEMENT)
    for bit, field in enumerate(dx7.FUNCTION_CONTROLLERS[0][2]):
        dx7.DEFAULT_SUPPLEMENT.supplement_field(field).set(raw, 64 if mask & (1 << bit) else 0)
    supplement = dx7.decode_supplement(bytes(raw))
    lines = _setting_lines(dx7.function_parameters(supplement), has_supplement=True)
    text = flat(lines)
    if mask:
        instructions, technical = text.split("Technical reference", 1)
        for bit, name in enumerate(("pitch modulation", "amplitude modulation", "EG bias")):
            assert (name in instructions) == bool(mask & (1 << bit))
        assert "assign" not in instructions
        assert f"mod wheel assign = {mask}" in technical
        expected_range = "shared DX7 range" if bin(mask).count("1") > 1 else "DX7 range 64"
        assert expected_range in instructions
    else:
        assert "Use the factory values for all fourteen" in text
        assert "does not reset" in text
        assert "nothing to set" not in text
    assert max(map(len, lines)) <= 76


@pytest.mark.parametrize("kind", ("banks", "voices", "performances", "package"))
@pytest.mark.parametrize("mode", ("register", "sysex", "off"))
def test_instructions_are_layered_and_optional_in_every_export(tmp_path, kind, mode):
    path = controller_source(tmp_path, (51, 45, 61))
    out = tmp_path / "out"
    assert main(["convert", kind, str(path), "--function-params", mode, "-o", str(out)]) == 0
    for text in registers(out, kind):
        normalized = " ".join(text.split())
        assert ("Settings to recreate on the DX7" in text) == (mode != "off")
        assert "source pitch 51, amplitude 45, EG bias 61" in normalized
        if mode != "off":
            assert text.index("controls pitch modulation") < text.index("\nTechnical reference\n")
            assert "not a percentage" in normalized
            assert "not in seconds" in normalized
            assert "not necessarily the settings currently stored" in normalized
            assert "mod wheel assign = 7" in normalized
            assert "Range A" in text
        assert max(map(len, text.splitlines())) <= 80
    if kind == "voices":
        text = registers(out, kind)[0]
        files = sorted(p.name for p in out.glob("*.syx")
                       if not p.name.startswith("block-"))
        opening = text.split(files[0] + "\n", 1)[0]
        assert "Settings to recreate on the DX7" not in opening
        assert "\nTechnical reference\n" not in opening
        assert "SOUND TYPE" not in text  # no unrequested full voice sheets
        for index, name in enumerate(files):
            assert text.splitlines().count(name) == 1
            detail = text.split(name + "\n", 1)[1]
            if index + 1 < len(files):
                detail = detail.split(files[index + 1] + "\n", 1)[0]
            assert "What the conversion changes" in detail
            assert ("Settings to recreate on the DX7" in detail) == (mode != "off")
            if mode != "off":
                assert detail.index("Settings to recreate") < detail.index("What the conversion changes")
                assert detail.index("What the conversion changes") < detail.index("\nTechnical reference\n")
            if mode == "sysex":
                assert "function-params/block-01.syx" in detail
    if kind in ("banks", "package"):
        bank = next(out.rglob("*_1-32.syx"))
        converted = Bundle.from_file(bank)
        text = registers(out, kind)[0]
        for index, voice in enumerate(converted.voices, 1):
            sheet = report.render_voice(
                converted, voice,
                title=f"VOICE {index} (DX7II {index}) · {voice.name}",
            )
            assert sheet in text  # every graph and every line of the full sheet survives
        opening, *sheets = text.split("VOICE ")
        assert "Settings to recreate on the DX7" not in opening
        assert "\nTechnical reference\n" not in opening
        assert len(sheets) == 32
        for sheet in sheets:
            assert ("Settings to recreate on the DX7" in sheet) == (mode != "off")
            assert "What the conversion changes" in sheet
            if mode != "off":
                assert sheet.index("Settings to recreate") < sheet.index("What the conversion changes")
                assert sheet.index("What the conversion changes") < sheet.index("\nTechnical reference\n")
                assert "Other function settings: factory values." in sheet
            if mode == "sysex":
                assert "function-params/block-01.syx" in sheet
        if mode != "off":
            assert text.count("not a percentage") == 1
            assert "voices 1-32 ·" not in text


def test_missing_source_settings_are_not_presented_as_known_instructions():
    text = flat(_setting_lines(dx7.function_parameters(None), has_supplement=False))
    assert "Unknown: this voice has no DX7II supplement" in text
    assert "Use the factory values" not in text


def test_portamento_explanation_is_separate_from_numeric_mapping():
    raw = bytearray(dx7.INIT_SUPPLEMENT)
    dx7.DEFAULT_SUPPLEMENT.supplement_field("portamento_mode").set(raw, 1)
    supplement = dx7.decode_supplement(bytes(raw))
    text = flat(_setting_lines(dx7.function_parameters(supplement), has_supplement=True))
    instructions, technical = text.split("Technical reference", 1)
    assert "Portamento mode follow" in instructions
    assert "source's mode and numeric code" in FUNCTION_SETTINGS_KEY
    assert "portamento_mode = follow on the DX7II" in technical


@pytest.mark.parametrize("value, expected", ((0, "0 semitones"), (1, "1 semitone"), (12, "12 semitones")))
def test_pitch_bend_uses_semitones_with_correct_plural(value, expected):
    raw = bytearray(dx7.INIT_SUPPLEMENT)
    dx7.DEFAULT_SUPPLEMENT.supplement_field("pitch_bend_range").set(raw, value)
    supplement = dx7.decode_supplement(bytes(raw))
    instructions = flat(_setting_lines(
        dx7.function_parameters(supplement), has_supplement=True,
    )).split("Technical reference", 1)[0]
    if value != dx7.DEFAULT_SUPPLEMENT.params["pitch_bend_range"]:
        assert f"Pitch bend range {expected}" in instructions
        assert "1 semitones" not in instructions
