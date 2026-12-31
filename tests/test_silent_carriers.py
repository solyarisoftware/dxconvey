"""Zero-output routed carriers: unavailable taxonomy, still an inspectable voice."""

from __future__ import annotations

import pytest

from dxconvey import algorithms, bundle, dx7, search, taxonomy
from dxconvey.cli import main
from dxconvey.text import REPORT_WIDTH
from synthetic import message, performance_bank, voice_supplement


def record(number=1, *, silent=True, all_zero=False, name="BELL MUTE"):
    data = bytearray(dx7.INIT_VOICE)
    data[110] = number - 1
    data[118:128] = name.encode("ascii").ljust(10, b" ")[:10]
    carriers = algorithms.by_number(number).carriers
    for op in range(1, 7):
        offset = (6 - op) * 17
        data[offset + 14] = 0 if all_zero or (silent and op in carriers) else 99
    return bytes(data)


def dump(tmp_path, *, standalone=False):
    silent = record()
    live = record(silent=False, name="TONE LIVE")
    blob = (message(0, dx7.unpack_vced(silent)) if standalone else
            message(9, silent + live + dx7.INIT_VOICE * 30))
    path = tmp_path / ("single.syx" if standalone else "mixed.syx")
    path.write_bytes(blob)
    parsed = bundle.Bundle.from_file(path)
    assert all(item.ok for item in parsed.dump.messages)
    assert parsed.voices[0].name == "BELL MUTE"
    return path, parsed


@pytest.mark.parametrize("number", range(1, 33))
@pytest.mark.parametrize("all_zero", [False, True])
def test_taxonomy_has_no_measurements_without_sounding_carriers(number, all_zero):
    voice = dx7.decode_voice(record(number, all_zero=all_zero))
    alg = algorithms.by_number(number)
    assert taxonomy.behaviour(voice, alg) is None
    guess = taxonomy.imitate(voice, alg, voice.name)
    assert guess.behaviour is None
    assert guess.tag is None and guess.subtype is None
    assert guess.confidence == "none" and guess.overridden is None
    assert guess.label == "- · no sounding carriers"
    assert "factory slot" not in guess.label
    assert taxonomy.describe(voice, alg, voice.name) == guess.label
    assert search.matches(None, search.make())
    for word in search.SOUND_WORDS:
        assert not search.matches(None, search.make(sound_words=(word,)))


@pytest.mark.parametrize("number", range(1, 33))
def test_one_nonzero_carrier_and_zero_envelope_are_not_the_silent_contract(number):
    data = bytearray(record(number))
    carrier = algorithms.by_number(number).carriers[0]
    offset = (6 - carrier) * 17
    data[offset + 14] = 1
    data[offset + 4:offset + 8] = bytes(4)  # not the output-level predicate
    voice = dx7.decode_voice(bytes(data))
    guess = taxonomy.imitate(voice, algorithms.by_number(number), voice.name)
    assert guess.behaviour is not None
    assert guess.tag is not None


@pytest.mark.parametrize("standalone", [False, True])
@pytest.mark.parametrize("quiet", [False, True])
@pytest.mark.parametrize("options", [
    [], ["--sheet"], ["--describe"],
    ["--sheet", "--plots", "--glyphs", "dot"],
])
def test_show_voice_reports_no_sounding_carriers(tmp_path, capsys, standalone, quiet, options):
    path, _ = dump(tmp_path, standalone=standalone)
    args = (["-q"] if quiet else []) + ["show", "voice", str(path)]
    if not standalone:
        args += ["--slot", "1"]
    if quiet and options:
        assert main(args + options) == 2
        captured = capsys.readouterr()
        assert captured.out == "" and "-q prints one line per voice" in captured.err
        return
    assert main(args + options) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "BELL MUTE" in captured.out
    if options:
        assert "no sounding carriers" in captured.out
    else:
        row = next(line for line in captured.out.splitlines() if "BELL MUTE" in line)
        assert row[16:28].strip() == "-", "a silent voice gets no invented sound type"
    assert "factory slot" not in captured.out
    for invented in ("instant hit", "held note", "harmonic,", "the envelope: attack", "the spectrum:", "the amplitude envelope of the voice",
                     "the slowest release", "the only sounding carrier", "the life of the voice"):
        assert invented not in captured.out
    assert max(map(len, captured.out.splitlines())) <= REPORT_WIDTH


@pytest.mark.parametrize("standalone", [False, True])
@pytest.mark.parametrize("velocity", [32, 127])
def test_internal_velocity_model_keeps_silent_voice_claims_unavailable(tmp_path, standalone, velocity):
    from dxconvey import report

    _, parsed = dump(tmp_path, standalone=standalone)
    out = report.render_voice(parsed, parsed.voices[0], velocity=velocity, plots=True)
    assert "no sounding carriers" in out
    assert "the amplitude envelope of the voice" not in out
    assert "the life of the voice" not in out
    assert max(map(len, out.splitlines())) <= REPORT_WIDTH


@pytest.mark.parametrize("quiet", [False, True])
@pytest.mark.parametrize("options", [[], ["--name", "mute"], ["--name", "BELL"]])
def test_search_keeps_unmeasurable_voice(tmp_path, capsys, quiet, options):
    path, parsed = dump(tmp_path)
    criteria = search.make(name=options[-1] if options else None)
    found = search.hits([parsed], criteria)
    assert found[0].name == "BELL MUTE" and found[0].tag is None
    assert main((["-q"] if quiet else []) + ["search", str(path)] + options) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "BELL MUTE" in captured.out and "alg  1" in captured.out
    assert ("TONE LIVE" in captured.out) == (not options)
    assert max(map(len, captured.out.splitlines())) <= REPORT_WIDTH


@pytest.mark.parametrize("kind,option,word", [
    ("search", "--type", "bell"), ("search", "--sound", "instant"),
    ("show", "--type", "bell"),
])
@pytest.mark.parametrize("quiet", [False, True])
def test_measurement_filters_exclude_only_the_unmeasurable_voice(tmp_path, capsys, kind, option, word, quiet):
    path, parsed = dump(tmp_path)
    prefix = (["-q"] if quiet else []) + (["show", "voice"] if kind == "show" else [kind])
    assert main(prefix + [str(path), "--name", "mute", option, word]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "no voice matches" in captured.err
    # A normal voice is still selected by its actual measured tag/axis word.
    live = parsed.voices[1]
    guess = taxonomy.imitate(live, algorithms.by_number(1), live.name)
    control = guess.behaviour.attack if option == "--sound" else guess.tag
    assert main(prefix + [str(path), option, control]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "TONE LIVE" in captured.out and "BELL MUTE" not in captured.out


@pytest.mark.parametrize("mode", [0, 1, 2])
@pytest.mark.parametrize("silent_layers", [(True, False), (False, True), (True, True)])
@pytest.mark.parametrize("style", ["--sheet", "--describe"])
def test_performance_handles_each_unmeasurable_layer(tmp_path, capsys, mode, silent_layers, style):
    voices = [record(silent=silent, name=f"LAYER {label}")
              for label, silent in zip("AB", silent_layers)]
    perf = bytearray(performance_bank())
    # Reframe after changing the mode, retaining a valid checksum.
    payload = bytearray(perf[6:-2])
    payload[10] = mode
    path = tmp_path / "layers.syx"
    path.write_bytes(message(9, b"".join(voices) + dx7.INIT_VOICE * 30) + message(0x7E, bytes(payload)))
    parsed = bundle.Bundle.from_file(path)
    assert all(item.ok for item in parsed.dump.messages)
    assert main(["show", "performance", str(path), "--slot", "1", style]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    expected = silent_layers[0] or (mode != 0 and silent_layers[1])
    assert ("no sounding carriers" in captured.out) == expected
    assert "factory slot" not in captured.out
    assert max(map(len, captured.out.splitlines())) <= REPORT_WIDTH


def test_show_all_keeps_silent_voice_and_live_control(tmp_path, capsys):
    path, _ = dump(tmp_path)
    assert main(["show", "all", str(path)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "BELL MUTE" in captured.out and "TONE LIVE" in captured.out
    row = next(line for line in captured.out.splitlines() if "BELL MUTE" in line)
    assert row[20:32].strip() == "-", "silent content remains unclassified"
    assert max(map(len, captured.out.splitlines())) <= REPORT_WIDTH


def test_algorithm_selection_keeps_silent_voice(tmp_path, capsys):
    path, _ = dump(tmp_path)
    assert main(["instrument", "algorithm", "1", "--in", str(path)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "BELL MUTE" in captured.out and "TONE LIVE" in captured.out


def test_silent_standalone_and_factory_slot_are_distinct(tmp_path, capsys):
    data = record(name="INIT VOICE")  # the name cannot turn modified bytes into INIT
    path = tmp_path / "init-name.syx"
    path.write_bytes(message(0, dx7.unpack_vced(data)))
    parsed = bundle.Bundle.from_file(path)
    assert not parsed.is_factory_slot(parsed.voices[0])
    assert len(search.hits([parsed], search.make())) == 1
    assert main(["search", str(path), "--name", "init"]) == 0
    captured = capsys.readouterr()
    assert captured.err == "" and "INIT VOICE" in captured.out
    original = dx7.decode_voice(dx7.INIT_VOICE)
    guess = taxonomy.imitate(original, algorithms.by_number(original.algorithm + 1), original.name)
    assert guess.tag is None and guess.behaviour is not None
    assert "factory slot" in guess.label


def test_silent_slow_carriers_do_not_claim_a_sonic_tail(tmp_path, capsys):
    data = bytearray(record())
    for carrier in algorithms.by_number(1).carriers:
        data[(6 - carrier) * 17 + 3] = 0  # R4: slowest
    path = tmp_path / "slow-mute.syx"
    path.write_bytes(message(0, dx7.unpack_vced(bytes(data))))
    assert main(["show", "voice", str(path), "--sheet"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "no sounding carriers" in captured.out
    assert "the voice stays busy" not in captured.out
    assert "the amplitude envelope of the voice" not in captured.out


@pytest.mark.parametrize("silent", [False, True])
@pytest.mark.parametrize("quiet", [False, True])
@pytest.mark.parametrize("options", [[], ["--name", "init"]])
def test_search_preserves_sounding_factory_raw_exclusion_with_noninit_aced(
    tmp_path, capsys, silent, quiet, options,
):
    """Non-init ACED changes bundle identity, not the taxonomy's factory verdict."""
    data = bytearray(dx7.INIT_VOICE)
    if silent:
        for carrier in algorithms.by_number(data[110] + 1).carriers:
            data[(6 - carrier) * 17 + 14] = 0
    path = tmp_path / "init-aced.syx"
    path.write_bytes(message(0, dx7.unpack_vced(bytes(data))) + voice_supplement())
    parsed = bundle.Bundle.from_file(path)
    assert all(item.ok for item in parsed.dump.messages)
    voice = parsed.voices[0]
    supplement = parsed.supplement_for(voice)
    assert supplement is not None and not supplement.is_init
    assert not parsed.is_factory_slot(voice)
    guess = taxonomy.imitate(voice, algorithms.by_number(voice.algorithm + 1), voice.name,
                            supplement=supplement)
    assert guess.tag is None
    assert (guess.behaviour is None) == silent
    assert ("factory slot" in guess.label) == (not silent)
    found = search.hits([parsed], search.make(name="init" if options else None))
    assert len(found) == int(silent)
    args = (["-q"] if quiet else []) + ["search", str(path)] + options
    assert main(args) == (0 if silent else 1)
    captured = capsys.readouterr()
    if silent:
        assert captured.err == "" and "INIT VOICE" in captured.out
    else:
        assert captured.out == "" and "no voice matches" in captured.err


@pytest.mark.parametrize("detune", [0, 1, 4, 7])
@pytest.mark.parametrize("silent_layers", [(True, False), (False, True), (True, True), (False, False)])
def test_performance_description_claims_beating_only_with_two_sounding_layers(
    tmp_path, capsys, detune, silent_layers,
):
    voices = [record(silent=silent, name=f"LAYER {label}")
              for label, silent in zip("AB", silent_layers)]
    payload = bytearray(performance_bank()[6:-2])
    payload[10 + 6] = detune
    path = tmp_path / "detune.syx"
    path.write_bytes(message(9, b"".join(voices) + dx7.INIT_VOICE * 30)
                     + message(0x7E, bytes(payload)))
    parsed = bundle.Bundle.from_file(path)
    assert all(item.ok for item in parsed.dump.messages)
    assert parsed.performances[0].layer_mode == 1
    assert parsed.performances[0].dual_detune == detune
    assert main(["show", "performance", str(path), "--slot", "1", "--describe"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    text = " ".join(captured.out.split())
    assert "two voices on every key: LAYER A and LAYER B" in text
    assert "so they beat" not in text
    assert f"performance detune {detune}" in text
    assert captured.out.count("no sounding carriers") == sum(silent_layers)
    # Sonic evidence is per available layer, never manufactured for a silent one.
    for label, silent in zip("AB", silent_layers):
        evidence = captured.out.split(f"why {label}\n", 1)[1].split("\n\n", 1)[0]
        assert ("all routed carriers have output level 0" in evidence) == silent
        assert ("envelope attack" in evidence) == (not silent)
    assert "the amplitude envelope of the voice" not in text
    assert max(map(len, captured.out.splitlines())) <= REPORT_WIDTH


@pytest.mark.parametrize("subject", ["voice A", "voice B", "single", "dual", "split"])
@pytest.mark.parametrize("silent_layers", [(True, False), (False, True), (True, True), (False, False)])
@pytest.mark.parametrize("all_zero", [False, True])
def test_velocity_response_keeps_programmed_facts_without_silent_sonic_claims(
    tmp_path, capsys, subject, silent_layers, all_zero,
):
    voices = []
    for label, silent in zip("AB", silent_layers):
        data = bytearray(record(silent=silent, all_zero=all_zero and silent, name=f"LAYER {label}"))
        for offset in range(0, 102, 17):
            data[offset + 13] = 7 << 2  # VMEM KVS=7, AMS=0
        voices.append(bytes(data))
    payload = bytearray(performance_bank()[6:-2])
    payload[10] = {"single": 0, "dual": 1, "split": 2}.get(subject, 1)
    path = tmp_path / "velocity.syx"
    path.write_bytes(message(9, b"".join(voices) + dx7.INIT_VOICE * 30)
                     + message(0x7E, bytes(payload)))
    parsed = bundle.Bundle.from_file(path)
    assert all(item.ok for item in parsed.dump.messages)
    assert all(op["key_vel_sensitivity"] == 7 for voice in parsed.voices[:2] for op in voice.operators)
    if subject.startswith("voice"):
        index = "AB".index(subject[-1])
        args = ["show", "voice", str(path), "--slot", str(index + 1), "--sheet"]
        expected = [("velocity", silent_layers[index])]
    else:
        args = ["show", "performance", str(path), "--slot", "1", "--sheet"]
        expected = [(f"{label} velocity", silent) for label, silent in zip("AB", silent_layers)]
        if subject == "single":
            expected = expected[:1]
    assert main(args) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    text = " ".join(captured.out.split())
    for prefix, silent in expected:
        carrier_effect, modulator_effect = ("", "") if silent else (" louder", " brighter")
        assert (f"{prefix} OP1 OP3 KVS 7 (carriers{carrier_effect}), "
                f"OP2 OP4 OP5 OP6 KVS 7 (modulators{modulator_effect})") in text
    sounding = sum(not silent for _, silent in expected)
    assert text.count("carriers louder") == sounding
    assert text.count("modulators brighter") == sounding
    assert max(map(len, captured.out.splitlines())) <= REPORT_WIDTH


@pytest.mark.parametrize("silent", [False, True])
def test_response_controller_destinations_remain_parameter_facts(tmp_path, capsys, silent):
    supplement = bytearray(dx7.INIT_SUPPLEMENT)
    supplement[9:12] = bytes((12, 23, 34))  # mod wheel pitch/amplitude/EG bias
    path = tmp_path / "controller.syx"
    path.write_bytes(message(0, dx7.unpack_vced(record(silent=silent)))
                     + message(5, bytes(supplement)))
    parsed = bundle.Bundle.from_file(path)
    assert all(item.ok for item in parsed.dump.messages)
    assert main(["show", "voice", str(path), "--sheet"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "mod wheel: pitch 12, amplitude 23, EG bias 34" in " ".join(captured.out.split())
    assert max(map(len, captured.out.splitlines())) <= REPORT_WIDTH
