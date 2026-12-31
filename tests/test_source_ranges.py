"""A source value outside its documented range is reported, never silently clipped."""

import pytest

from dxconvey import dx7, recipe, sysex
from dxconvey.bundle import Bundle
from dxconvey.cli import main
from dxconvey.text import REPORT_WIDTH
from synthetic import message, performance, performance_source


def out_of_range_source(tmp_path, field="mod_wheel_pitch_mod", value=127, mode=0):
    """A DX7II source whose controller field is outside the documented 0-99."""
    raw = bytearray(dx7.INIT_SUPPLEMENT)
    dx7.DEFAULT_SUPPLEMENT.supplement_field(field).set(raw, value)
    path = performance_source(tmp_path, performance(mode=mode))
    path.write_bytes(message(6, bytes(raw) * 32) + path.read_bytes())
    return path


def test_the_documented_dx7_range_table_matches_the_manual_table():
    assert dx7.FUNCTION_PARAMETER_RANGES == {
        64: (0, 1), 65: (0, 12), 66: (0, 12), 67: (0, 1), 68: (0, 1), 69: (0, 99),
        70: (0, 99), 71: (0, 7), 72: (0, 99), 73: (0, 7), 74: (0, 99), 75: (0, 7),
        76: (0, 99), 77: (0, 7),
    }


@pytest.mark.parametrize("field,number,value", (
    ("mod_wheel_pitch_mod", 70, 127),
    ("pitch_bend_range", 65, 15),  # the field is four bits wide: 15 is its maximum
    ("portamento_time", 69, 127),
))
def test_a_source_value_outside_its_range_is_flagged_not_rewritten(field, number, value):
    raw = bytearray(dx7.INIT_SUPPLEMENT)
    dx7.DEFAULT_SUPPLEMENT.supplement_field(field).set(raw, value)
    params = {item.number: item for item in dx7.function_parameters(
        dx7.decode_supplement(bytes(raw))
    )}
    item = params[number]
    assert item.value == value, "the source value is reported, not clipped"
    assert item.out_of_range
    low, high = dx7.FUNCTION_PARAMETER_RANGES[number]
    assert f"outside the DX7's documented {low}-{high}" in item.evidence
    # the factory defaults and every documented value stay unflagged
    assert not any(p.out_of_range for p in dx7.function_parameters(None))
    assert not any(
        p.out_of_range for p in dx7.function_parameters(
            dx7.decode_supplement(dx7.INIT_SUPPLEMENT)
        )
    )


def test_out_of_range_reads_a_supplement_object_and_its_params_alike():
    raw = bytearray(dx7.INIT_SUPPLEMENT)
    raw[9] = 127
    supplement = dx7.decode_supplement(bytes(raw))
    expected = [("mod_wheel_pitch_mod", 127, (0, 99))]
    assert dx7.out_of_range(supplement, "supplement") == expected
    assert dx7.out_of_range(supplement.params, "supplement") == expected
    assert dx7.out_of_range(dx7.decode_supplement(dx7.INIT_SUPPLEMENT), "supplement") == []


@pytest.mark.parametrize("kind", ("banks", "voices", "performances", "package"))
@pytest.mark.parametrize("mode", ("register", "sysex", "off"))
def test_every_export_says_the_proposed_setting_is_out_of_range(tmp_path, kind, mode):
    path = out_of_range_source(tmp_path)
    original = path.read_bytes()
    out = tmp_path / "out"
    assert main(["convert", kind, str(path), "--function-params", mode, "-o", str(out)]) == 0
    texts = [p.read_text(encoding="utf-8") for p in out.rglob("*.txt")]
    registers = [text for text in texts if "controller transfer" in text]
    assert registers
    for text in registers:
        flat = " ".join(text.split())
        assert "outside the DX7's documented 0-99" in flat
        assert "the parameter change carries the value unchanged" in flat
    for text in texts:
        assert max(map(len, text.splitlines())) <= REPORT_WIDTH
    assert path.read_bytes() == original
    # the optional file still carries the source value, and the register said so
    files = list(out.rglob("block-*.syx"))
    assert bool(files) == (mode == "sysex")
    for settings_file in files:
        parsed = sysex.parse(settings_file.read_bytes())
        assert parsed.ok
        assert parsed.messages[6].data == bytes([0x08, 70, 127])


@pytest.mark.parametrize("target", (recipe.DEXED, recipe.OPS7))
def test_recipe_names_the_out_of_range_source_destination(tmp_path, target):
    path = out_of_range_source(tmp_path, mode=1)
    bundle = Bundle.from_file(path)
    text = "\n".join(recipe.render(bundle, bundle.performances[0], target))
    flat = " ".join(text.split())
    assert "outside the documented 0-99" in flat
    assert "may not accept it" in flat
    assert max(map(len, text.splitlines())) <= REPORT_WIDTH


def test_show_portability_states_a_source_value_outside_its_range(tmp_path, capsys):
    path = out_of_range_source(tmp_path, mode=1)
    assert main(["show", "portability", str(path), "--slot", "1"]) == 0
    printed = capsys.readouterr().out
    flat = " ".join(printed.split())
    assert "outside the documented range" in flat
    assert "where the DX7II documents 0-99" in flat
    assert "not clipped" in flat
    assert max(map(len, printed.splitlines())) <= REPORT_WIDTH


def test_a_documented_source_value_is_never_called_out(tmp_path, capsys):
    """The sentence exists only where the file breaks the documented range."""
    path = out_of_range_source(tmp_path, value=99)
    assert main(["show", "portability", str(path), "--slot", "1"]) == 0
    assert "outside the documented range" not in capsys.readouterr().out
