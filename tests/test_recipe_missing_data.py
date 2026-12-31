"""Known-only recipes: missing voices stop; absent supplements never become readings."""

import pytest

from dxconvey import dx7, recipe
from dxconvey.bundle import Bundle
from dxconvey.cli import main
from dxconvey.text import REPORT_WIDTH
from synthetic import message, performance


def source(tmp_path, *, mode=1, a=0, b=1, supplements="absent", second=None):
    first = bytearray(dx7.INIT_VOICE)
    first[118:128] = b"VOICE A".ljust(10)
    other = bytearray(dx7.INIT_VOICE)
    other[118:128] = b"VOICE B".ljust(10)
    records = bytes(first) + bytes(other) + dx7.INIT_VOICE * 30
    blob = b""
    if supplements != "absent":
        amem = bytearray(dx7.INIT_SUPPLEMENT)
        amem[9] = 51
        blob += message(6, bytes(amem) * 32)
    blob += message(9, records)
    if supplements == "mixed":
        blob += message(9, records)
    perfs = performance(mode=mode, voice_a=a, voice_b=b, name=b"Partial")
    perfs += second or dx7.INIT_PERFORMANCE
    perfs += dx7.INIT_PERFORMANCE * 30
    blob += message(0x7E, dx7.PERFORMANCE_BANK_SIGNATURE + perfs)
    path = tmp_path / "partial.syx"
    path.write_bytes(blob)
    return path


@pytest.mark.parametrize("target", ("dexed", "ops7"))
@pytest.mark.parametrize("quiet", (False, True))
@pytest.mark.parametrize("mode,a,b,missing", (
    (0, 63, 0, "A (slot 64)"),
    (1, 63, 0, "A (slot 64)"),
    (1, 0, 63, "B (slot 64)"),
    (2, 63, 0, "A (slot 64)"),
    (2, 0, 63, "B (slot 64)"),
))
def test_missing_required_voice_stops_without_relabelling(tmp_path, capsys, target, quiet, mode, a, b, missing):
    path = source(tmp_path, mode=mode, a=a, b=b, supplements="present")
    original = path.read_bytes()
    args = (["-q"] if quiet else []) + ["recipe", target, str(path)]
    assert main(args) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert f"missing required voice {missing}" in " ".join(captured.err.split())
    assert path.read_bytes() == original


@pytest.mark.parametrize("target", ("dexed", "ops7"))
@pytest.mark.parametrize("quiet", (False, True))
def test_single_does_not_require_stored_b(tmp_path, capsys, target, quiet):
    path = source(tmp_path, mode=0, a=0, b=63, supplements="present")
    assert main((["-q"] if quiet else []) + ["recipe", target, str(path)]) == 0
    captured = capsys.readouterr()
    assert not captured.err
    assert "VOICE B" not in captured.out
    assert "slot 64" not in captured.out


@pytest.mark.parametrize("target", ("dexed", "ops7"))
@pytest.mark.parametrize("mode", (0, 1, 2))
def test_absent_supplements_give_explicit_known_only_partial_recipe(tmp_path, capsys, target, mode):
    path = source(tmp_path, mode=mode)
    original = path.read_bytes()
    assert main(["recipe", target, str(path)]) == 0
    captured = capsys.readouterr()
    flat = " ".join(captured.out.split())
    assert "Incomplete recipe" in flat
    assert "no factory values are substituted" in flat
    label = "voice" if target == "dexed" else "layer"
    assert f"{label} A 1 VOICE A" in flat
    assert "supplement absent" in flat
    assert "Losses for voice A are unknown" in flat
    assert "0 settings of voice A" not in flat
    if mode != 0:
        assert "Losses for voice B are unknown" in flat
        assert "0 settings of voice B" not in flat
    for invented in ("modWheel 0", "nothing set, so no row", "Pitch Bend Range 2", "portamentoTm 0", "Monophonic off"):
        assert invented not in flat
    assert not captured.err
    assert max(map(len, captured.out.splitlines())) <= REPORT_WIDTH
    assert path.read_bytes() == original
    bundle = Bundle.from_file(path)
    assert recipe.supplement_of(bundle, bundle.voices[0]) is None
    assert recipe.settings(bundle, bundle.voices[0], recipe.TARGETS[target]) == []


@pytest.mark.parametrize("target", ("dexed", "ops7"))
def test_partial_supplements_preserve_known_values_and_identity(tmp_path, capsys, target):
    path = source(tmp_path, a=0, b=32, supplements="mixed")
    assert main(["recipe", target, str(path)]) == 0
    flat = " ".join(capsys.readouterr().out.split())
    assert "Incomplete recipe" in flat
    assert "Losses for voice B are unknown" in flat
    assert "Losses for voice A are unknown" not in flat
    assert "0 settings of voice B" not in flat
    assert ("modWheel 51" if target == "dexed" else "Vibrato 51") in flat
    label = "voice" if target == "dexed" else "layer"
    assert f"{label} B 33 VOICE A" in flat


@pytest.mark.parametrize("target", ("dexed", "ops7"))
def test_quiet_refuses_incomplete_controller_rows_instead_of_inventing_defaults(tmp_path, capsys, target):
    path = source(tmp_path)
    assert main(["-q", "recipe", target, str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "supplement absent" in captured.err
    assert "controller rows" in captured.err


@pytest.mark.parametrize("target", ("dexed", "ops7"))
def test_batch_refusal_does_not_emit_a_valid_recipe_before_the_missing_voice(tmp_path, capsys, target):
    path = source(tmp_path, supplements="present", second=performance(voice_b=63, name=b"Broken"))
    assert main(["recipe", target, str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "performance 2" in captured.err
    assert "B (slot 64)" in captured.err
    assert main(["recipe", target, str(path), "--slot", "1"]) == 0


@pytest.mark.parametrize("target", (recipe.DEXED, recipe.OPS7))
def test_direct_renderer_identifies_both_missing_voices(tmp_path, target):
    path = source(tmp_path, a=62, b=63)
    bundle = Bundle.from_file(path)
    with pytest.raises(recipe.SourceError) as exc:
        recipe.render(bundle, bundle.performances[0], target)
    assert "A (slot 63)" in str(exc.value)
    assert "B (slot 64)" in str(exc.value)


def test_quiet_empty_known_ops7_matrix_is_not_called_missing_voices(tmp_path, capsys):
    path = source(tmp_path, supplements="present")
    # A known all-zero controller set is different from an absent supplement.
    data = path.read_bytes()
    known_bank = message(6, dx7.INIT_SUPPLEMENT * 32)
    path.write_bytes(known_bank + data[len(known_bank):])
    assert main(["-q", "recipe", "ops7", str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "no controller settings to list" in captured.err
    assert "missing" not in captured.err and "absent" not in captured.err
