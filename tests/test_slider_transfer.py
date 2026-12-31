"""Offline CS1/CS2 evidence: assignments are not verified target mappings."""

import pytest

from dxconvey import dx7, recipe, report
from dxconvey.bundle import Bundle
from dxconvey.cli import main
from dxconvey.text import REPORT_WIDTH
from synthetic import performance, performance_source


def slider_performance(mode, code1=67, code2=68, mask=15):
    raw = bytearray(performance(mode=mode, name=b"Sliders"))
    raw[17:20] = bytes((code1, code2, mask))
    return bytes(raw)


@pytest.mark.parametrize("mode", (0, 1, 2), ids=("single", "dual", "split"))
@pytest.mark.parametrize("mask", range(16))
def test_slider_assignments_distinguish_stored_active_and_inactive_voices(mode, mask):
    perf = dx7.decode_performance(slider_performance(mode, mask=mask))
    assignments = dx7.slider_assignments(perf)
    assert len(assignments) == 2
    for item, code in zip(assignments, (67, 68)):
        expected = tuple(tag for bit, tag in dx7.CS_ASSIGN_BITS[item.number] if mask & bit)
        active = tuple(tag for tag in expected if mode != 0 or tag == "A")
        assert item.code == code
        assert item.stored == expected
        assert item.active == active
        assert item.inactive == tuple(tag for tag in expected if tag not in active)


@pytest.mark.parametrize("mode", (0, 1, 2))
@pytest.mark.parametrize("function_mode", ("register", "sysex", "off"))
def test_performance_export_keeps_slider_evidence_in_every_function_mode(tmp_path, mode, function_mode):
    path = performance_source(tmp_path, slider_performance(mode), name="sliders.syx")
    original = path.read_bytes()
    out = tmp_path / "out"
    assert main(["convert", "performances", str(path), "--function-params", function_mode,
                 "-o", str(out)]) == 0
    text = next(out.glob("*/register.txt")).read_text(encoding="utf-8")
    flat = " ".join(text.split())
    voices = "voice A" if mode == 0 else "voices A and B"
    assert f"CS1 changes OP6 OSC detune on {voices}." in flat
    assert f"CS2 changes OP5 OSC detune on {voices}." in flat
    assert "stored assignment A+B" in flat
    if mode == 0:
        assert "CS1 is also assigned to B, which does not play in single mode." in flat
    assert "Loading the exported voice does not restore these slider controls." in flat
    assert "Their setup in software has not yet been verified." in flat
    assert "CS1 code 67" in flat and "CS2 code 68" in flat
    assert flat.index("CS1 changes") < flat.index("Loading the exported voice") < flat.index("CS1 code 67")
    assert "MIDI CC" not in flat  # no invented substitute
    assert max(map(len, text.splitlines())) <= REPORT_WIDTH
    assert path.read_bytes() == original
    snapshot = {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()}
    assert main(["convert", "performances", str(path), "--function-params", function_mode,
                 "-o", str(out)]) == 2
    assert {p.relative_to(out): p.read_bytes() for p in out.rglob("*") if p.is_file()} == snapshot
    assert path.read_bytes() == original
    voices = list(next(out.glob("*/register.txt")).parent.glob("voice-*.syx"))
    assert len(voices) == (1 if mode == 0 else 2)
    for voice_path in voices:
        exported = Bundle.from_file(voice_path)
        assert exported.ok and exported.voices[0].raw == dx7.INIT_VOICE


@pytest.mark.parametrize("target", (recipe.DEXED, recipe.OPS7))
@pytest.mark.parametrize("mode", (0, 1, 2))
def test_recipe_explains_slider_evidence_without_counting_unknown_host_mapping_as_loss(tmp_path, target, mode):
    path = performance_source(tmp_path, slider_performance(mode))
    bundle = Bundle.from_file(path)
    perf = bundle.performances[0]
    text = "\n".join(recipe.render(bundle, perf, target))
    flat = " ".join(text.split())
    assert "CS1 changes OP6 OSC detune" in flat
    assert "CS2 changes OP5 OSC detune" in flat
    assert "Their setup in software has not yet been verified." in flat
    assert "CS1" not in " ".join(recipe.performance_register(bundle, perf, target))
    assert "CS2" not in " ".join(recipe.performance_register(bundle, perf, target))
    assert max(map(len, text.splitlines())) <= REPORT_WIDTH
    if mode == 0:
        assert "assigned to B, which does not play in single mode." in flat
    else:
        assert "on voices A and B." in flat


@pytest.mark.parametrize("code,mask,expected", (
    (0, 1, "has no programmed effect."),
    (67, 0, "is not assigned to a voice; OP6 OSC detune is stored but inactive."),
    (67, 2, "does not affect this single performance."),
    (106, 1, "has an unknown parameter; its effect is unknown."),
    (127, 1, "has an unknown parameter; its effect is unknown."),
    (1, 1, "changes OP6 Total level on voice A."),
    (105, 1, "changes Total volume on voice A."),
))
def test_slider_edge_cases_are_not_false_audible_losses(code, mask, expected):
    perf = dx7.decode_performance(slider_performance(0, code1=code, code2=0, mask=mask))
    text = " ".join(detail for _, detail in report.slider_transfer_rows(perf))
    assert expected in text
    if code in (0, 106, 127) or mask in (0, 2):
        assert "Loading the exported voice" not in text
    assert "loss" not in text


@pytest.mark.parametrize("code", (0, 106, 127))
def test_inactive_b_is_explicit_even_when_the_parameter_has_no_known_effect(code):
    perf = dx7.decode_performance(slider_performance(0, code1=code, code2=0, mask=3))
    text = " ".join(detail for _, detail in report.slider_transfer_rows(perf))
    assert "stored assignment A+B" in text
    assert "assigned to B, which does not play in single mode." in text
    assert "Loading the exported voice" not in text


def test_unknown_assignment_bits_are_not_silently_treated_as_unassigned():
    perf = dx7.decode_performance(slider_performance(0, code1=0, code2=0, mask=16))
    text = " ".join(detail for _, detail in report.slider_transfer_rows(perf))
    assert "assignment mask 16 has unknown bits 0x10" in text
    assert "routing for these bits is unknown" in text
    assert "transfer unverified" in text
    assert "loss" not in text


def test_default_sliders_add_no_loss_or_noise():
    perf = dx7.decode_performance(slider_performance(0, code1=0, code2=0, mask=0))
    assert report.slider_transfer_rows(perf) == []


def test_a_detune_stored_in_a_split_is_called_unresolved_and_not_inactive():
    """Manual p. 30 offers it in dual only, p. 32 says dual and split: neither wins."""
    from dxconvey import report

    perf = dx7.decode_performance(
        bytes([2, 0, 1, 0, 0, 0, 3]) + bytes(dx7.INIT_PERFORMANCE)[7:]
    )
    text = report.stored_text(perf)
    assert "dual detune 3: unresolved in split" in text
    assert "inactive here: dual detune" not in text


@pytest.mark.parametrize("layer, modes, expected", [
    (0, [(0, 0)], "16 notes · 1 voice per note"),
    (0, [(0, 1)], "4 notes · unison poly"),
    (0, [(1, 0)], "1 note · mono"),
    (1, [(0, 0), (0, 0)], "8 notes · 2 voices per note"),
    (1, [(0, 1), (0, 1)], "2 notes · 2 voices per note · unison poly"),
    (1, [(0, 0), (0, 1)], "A 8 notes (poly) · B 2 notes (unison poly)"),
    (2, [(0, 0), (0, 1)], "10 notes · A 8 (poly) + B 2 (unison poly)"),
    (1, [(0, 0), None], "8 notes · 2 voices per note · 2 in unison poly"),
])
def test_polyphony_is_read_from_the_voices_key_modes(layer, modes, expected):
    from types import SimpleNamespace as NS

    class Voices:
        def supplement_for(self, voice):
            if voice is None:
                return None
            return NS(params={"poly_mode": voice[0], "unison": voice[1]})

    a, b = (modes + [None])[:2]
    assert report.polyphony_text(Voices(), NS(layer_mode=layer), a, b) == expected
