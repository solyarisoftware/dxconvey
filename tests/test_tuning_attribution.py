"""Minimum offline tuning provenance; no pitch-model or target customisation test."""

import pytest

from dxconvey import dx7, recipe, report
from dxconvey.bundle import Bundle
from dxconvey.cli import main
from synthetic import message, performance, performance_source


@pytest.mark.parametrize("mode", (0, 1, 2))
@pytest.mark.parametrize("switch", range(4))
@pytest.mark.parametrize("table", (0, 4, 11, 12))
def test_tuning_activity_uses_only_mode_active_voices(mode, switch, table):
    perf = dx7.decode_performance(performance(mode=mode, tuning_table=table, tuning_switch=switch))
    voices = tuple(tag for bit, tag in enumerate("AB") if switch & (1 << bit) and (mode != 0 or tag == "A"))
    assert perf.microtuning_voices == voices
    assert perf.microtuning_active == bool(table and voices)
    if table:
        text = report.tuning_summary(perf)
        if mode == 0:
            assert "voice B" not in text
        if not voices:
            assert "off (equal temperament in effect)" in text
        else:
            for tag in voices:
                assert f"voice {tag}" in text


@pytest.mark.parametrize("table,signature,expected", (
    (11, b"LM  MCRYM0", True),
    (12, b"LM  MCRYM1", True),
    (11, b"LM  MCRYM1", False),
    (12, b"LM  MCRYM0", False),
    (11, b"LM  MCRYE_", False),
    (12, b"LM  MCRYC_", False),
))
def test_user_memory_presence_requires_matching_memory_not_any_tuning_block(tmp_path, table, signature, expected):
    path = performance_source(tmp_path, performance(tuning_table=table, tuning_switch=3))
    path.write_bytes(path.read_bytes() + message(0x7E, signature + bytes(256)))
    bundle = Bundle.from_file(path)
    assert bundle.carries_micro_tuning
    assert bundle.has_micro_tuning(table) == expected
    text = report.render_performance(bundle, bundle.performances[0])
    assert ("the scale is in this file" in text) == expected
    assert ("data not in this dump" in text) == (not expected)


@pytest.mark.parametrize("target", (recipe.DEXED, recipe.OPS7))
@pytest.mark.parametrize("mode,switch,active", ((0, 2, False), (0, 3, True), (1, 2, True), (2, 1, True)))
def test_recipe_tuning_is_source_transfer_context_not_a_confirmed_target_loss(tmp_path, target, mode, switch, active):
    path = performance_source(tmp_path, performance(mode=mode, tuning_table=11, tuning_switch=switch))
    bundle = Bundle.from_file(path)
    perf = bundle.performances[0]
    flat = " ".join("\n".join(recipe.render(bundle, perf, target)).split())
    assert ("Recreating it for this target has not been verified" in flat) == active
    assert not any("micro tuning" in line for line in recipe.performance_register(bundle, perf, target))
    if active:
        assert "data not in this dump" in flat
    if mode == 0:
        assert "voice B" not in flat


def test_single_inactive_b_tuning_is_not_an_export_loss(tmp_path):
    path = performance_source(tmp_path, performance(mode=0, tuning_table=4, tuning_switch=2))
    out = tmp_path / "out"
    assert main(["convert", "performances", str(path), "-o", str(out)]) == 0
    flat = " ".join(next(out.glob("*/register.txt")).read_text(encoding="utf-8").split())
    assert "off (equal temperament in effect)" in flat
    assert "the intonation: a DX7 has no micro tuning" not in flat


@pytest.mark.parametrize("table", (11, 12))
@pytest.mark.parametrize("matching_data", (False, True))
def test_user_tuning_is_not_a_confirmed_pitch_loss_even_when_data_is_present(tmp_path, table, matching_data):
    path = performance_source(tmp_path, performance(tuning_table=table, tuning_switch=3))
    if matching_data:
        signature = b"LM  MCRYM0" if table == 11 else b"LM  MCRYM1"
        path.write_bytes(path.read_bytes() + message(0x7E, signature + bytes(256)))
    out = tmp_path / "out"
    assert main(["convert", "performances", str(path), "-o", str(out)]) == 0
    flat = " ".join(next(out.glob("*/register.txt")).read_text(encoding="utf-8").split())
    assert "Actual pitch differences have not been verified" in flat
    assert "lost the intonation" not in flat
    assert ("the scale is in this file" in flat) == matching_data


def test_malformed_matching_memory_is_not_positive_evidence(tmp_path):
    path = performance_source(tmp_path)
    path.write_bytes(path.read_bytes() + message(0x7E, b"LM  MCRYM0" + bytes(255)))
    assert not Bundle.from_file(path).has_micro_tuning(11)
