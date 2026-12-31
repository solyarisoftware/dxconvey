"""Yamaha's edit-buffer ACED is 49 expanded bytes, not an AMEM record.

Oracles follow MIDI Technical Data and Charts pp. 12, 18 and 21; they do not
round-trip a copy of the codec and call that instrument compatibility.
"""

import pytest

from dxconvey import convert, dx7, sysex
from dxconvey.bundle import Bundle


def framed(data):
    count = len(data)
    return bytes([0xF0, 0x43, 0, 5, count >> 7, count & 127]) + data + bytes([
        sysex.checksum(data), 0xF7,
    ])


def expanded():
    raw = bytearray(49)
    raw[:6] = bytes([1, 0, 1, 0, 1, 0])  # OP6 through OP1 scaling flags
    raw[6:12] = bytes([7, 6, 5, 4, 3, 2])  # OP6 through OP1 AMS
    raw[12:23] = bytes([2, 1, 1, 3, 12, 4, 2, 6, 1, 5, 42])
    raw[23:38] = bytes(range(11, 26))
    raw[38] = 7
    raw[39:47] = bytes(range(31, 39))
    raw[47:49] = bytes([5, 1])
    return bytes(raw)


def test_primary_length_and_each_parameter_are_decoded_without_packed_aliasing():
    raw = expanded()
    bundle = Bundle.from_bytes(framed(raw))
    assert bundle.ok
    supp = bundle.standalone_supplements[0]
    assert supp.raw == raw  # original edit-buffer bytes are not normalized away
    p = supp.params
    assert [p[f'scaling_mode_op{op}'] for op in range(6, 0, -1)] == [1, 0, 1, 0, 1, 0]
    assert [p[f'ams_op{op}'] for op in range(6, 0, -1)] == [7, 6, 5, 4, 3, 2]
    assert {key: p[key] for key in (
        'pitch_eg_range', 'lfo_trigger', 'pitch_eg_by_velocity', 'poly_mode', 'unison',
        'pitch_bend_range', 'pitch_bend_step', 'pitch_bend_mode', 'random_pitch',
        'portamento_mode', 'portamento_step', 'portamento_time',
    )} == dict(zip((
        'pitch_eg_range', 'lfo_trigger', 'pitch_eg_by_velocity', 'poly_mode', 'unison',
        'pitch_bend_range', 'pitch_bend_step', 'pitch_bend_mode', 'random_pitch',
        'portamento_mode', 'portamento_step', 'portamento_time',
    ), (2, 1, 1, 1, 1, 12, 4, 2, 6, 1, 5, 42)))
    assert p['mod_wheel_pitch_mod'] == 11
    assert p['aftertouch_pitch_bias'] == 25
    assert p['pitch_eg_rate_scaling_depth'] == 7
    assert p['foot2_pitch_mod'] == 31
    assert p['midi_volume'] == 38
    assert p['unison_detune_depth'] == 5
    assert p['foot_ctrl_as_cs1'] == 1


def test_packed_bank_record_expands_in_the_documented_nonreserved_order():
    packed = bytes([0b010101, 0b110111, 0b100101, 0b010011,
                    0b1101110, 0b110011, 0b100100, 0b1011, 42,
                    *range(11, 26), 7, 0, *range(31, 39), 0b1101])
    assert len(packed) == 35
    assert dx7.unpack_aced(packed) == expanded()


def test_individual_export_uses_49_data_bytes_and_a_correct_wire_count():
    message = convert.single_voice_message(dx7.INIT_VOICE, dx7.INIT_SUPPLEMENT)
    parsed = sysex.parse(message)
    assert parsed.ok
    aced = parsed.messages[1]
    assert aced.raw[:6] == bytes.fromhex('F0 43 00 05 00 31')
    assert len(aced.data) == 49 and len(aced.raw) == 57
    assert len(message) == 220
    assert aced.data[33] == aced.data[37] == 50


@pytest.mark.parametrize('length', [0, 34, 35, 48, 50, 73])
def test_other_lengths_are_rejected_without_fabricating_a_supplement(length):
    bundle = Bundle.from_bytes(framed(bytes(length)))
    assert not bundle.ok
    assert bundle.standalone_supplements == []
    with pytest.raises(ValueError, match='49'):
        dx7.decode_aced(bytes(length))


def test_expanded_source_values_are_not_clipped_to_packed_bit_widths():
    raw = bytearray(expanded())
    raw[16] = 127
    supp = dx7.decode_aced(bytes(raw))
    assert supp.params['pitch_bend_range'] == 127
    assert supp.raw == bytes(raw)
    assert any(name == 'pitch_bend_range' for name, *_ in dx7.out_of_range(supp, 'supplement'))


@pytest.mark.parametrize('offset, field', [(33, 'breath_pitch_bias'), (37, 'aftertouch_pitch_bias')])
def test_yamaha_pitch_bias_endpoint_100_is_in_range(offset, field):
    raw = bytearray(expanded())
    raw[offset] = 100  # Yamaha Additional Parameters table p. 18: 0-100, INIT 50
    supp = dx7.decode_aced(bytes(raw))
    assert supp.params[field] == 100
    assert field not in {name for name, *_ in dx7.out_of_range(supp, 'supplement')}


@pytest.mark.parametrize('offset, field, high', [(0, 'scaling_mode_op6', 1), (6, 'ams_op6', 7),
    (12, 'pitch_eg_range', 3), (13, 'lfo_trigger', 1), (14, 'pitch_eg_by_velocity', 1),
    (19, 'random_pitch', 7), (38, 'pitch_eg_rate_scaling_depth', 7),
    (47, 'unison_detune_depth', 7), (48, 'foot_ctrl_as_cs1', 1)])
def test_all_expanded_fields_have_specific_range_diagnostics(offset, field, high):
    raw = bytearray(expanded())
    raw[offset] = high + 1
    supp = dx7.decode_aced(bytes(raw))
    assert (field, high + 1, (0, high)) in dx7.out_of_range(supp, 'supplement')
    assert supp.raw == bytes(raw)


@pytest.mark.parametrize('offset, field', [(6, 'ams_op6'), (12, 'pitch_eg_range')])
def test_unmappable_values_fail_with_the_source_field_not_index_error(offset, field):
    raw = bytearray(expanded())
    raw[offset] = 127
    supp = dx7.decode_aced(bytes(raw))
    diagnostic = 'pitch EG range' if field == 'pitch_eg_range' else 'OP6 AMS'
    with pytest.raises(ValueError, match=diagnostic):
        convert.convert_voice(dx7.decode_voice(dx7.INIT_VOICE), supp)
    assert supp.raw == bytes(raw)


def test_invalid_portamento_enum_is_not_indexed_or_inverted():
    raw = bytearray(expanded())
    raw[20] = 2
    supp = dx7.decode_aced(bytes(raw))
    with pytest.raises(ValueError, match='portamento_mode'):
        dx7.function_parameters(supp)
    assert supp.raw == bytes(raw)


def test_packing_does_not_discard_unknown_pmod_bits():
    raw = bytearray(expanded())
    raw[15] = 4
    supp = dx7.decode_aced(bytes(raw))
    assert supp.content_bytes == bytes(raw)
    with pytest.raises(ValueError, match='PMOD'):
        dx7.pack_aced(bytes(raw))
    assert ('poly_mode', 4, (0, 3)) in dx7.out_of_range(supp, 'supplement')
    with pytest.raises(ValueError, match='poly_mode'):
        dx7.function_parameters(supp)


@pytest.mark.parametrize('offset, field', [(6, 'ams_op6'), (12, 'pitch_eg_range'),
    (20, 'portamento_mode'), (15, 'poly_mode')])
@pytest.mark.parametrize('mode', ['register', 'sysex', 'off'])
def test_cli_refuses_undefined_mappings_without_traceback_or_output(tmp_path, capsys, offset, field, mode):
    from dxconvey.cli import main
    raw = bytearray(dx7.unpack_aced(dx7.INIT_SUPPLEMENT))
    raw[offset] = 127
    voice = convert.single_voice_message(dx7.INIT_VOICE)
    blob = voice + framed(bytes(raw))
    path = tmp_path / 'invalid-enum.syx'
    path.write_bytes(blob)
    out = tmp_path / 'out'
    assert main(['convert', 'voices', str(path), '--function-params', mode, '-o', str(out)]) == 1
    result = capsys.readouterr()
    assert result.out == ''
    if field == 'pitch_eg_range':
        assert result.err == (
            'dxconvey: invalid-enum.syx is malformed: voice 1 pitch EG range is 127, expected 0..3\n'
        )
    elif field == 'ams_op6':
        assert result.err == (
            'dxconvey: invalid-enum.syx is malformed: voice 1 OP6 AMS is 127, expected 0..7\n'
        )
    elif field == 'portamento_mode':
        assert result.err == (
            'dxconvey: invalid-enum.syx is malformed: voice 1 portamento mode is 127, expected 0..1\n'
        )
    else:
        assert result.err == (
            'dxconvey: invalid-enum.syx is malformed: voice 1 polyphony/unison byte is 127, expected 0..3\n'
        )
    assert 'Traceback' not in result.err
    assert path.read_bytes() == blob and not out.exists()


@pytest.mark.parametrize('offset', [6, 12])
def test_portability_refuses_an_undefined_projection(tmp_path, capsys, offset):
    from dxconvey.cli import main
    raw = bytearray(dx7.unpack_aced(dx7.INIT_SUPPLEMENT))
    raw[offset] = 127
    blob = convert.single_voice_message(dx7.INIT_VOICE) + framed(bytes(raw))
    path = tmp_path / 'projection.syx'
    path.write_bytes(blob)
    assert main(['show', 'portability', str(path)]) == 1
    result = capsys.readouterr()
    assert result.out == '' and 'cannot assess portability' in result.err
    assert 'Traceback' not in result.err
    assert path.read_bytes() == blob


def test_mixed_packed_and_expanded_identity_and_field_setters():
    packed = dx7.pack_aced(expanded())
    bank = dx7.decode_supplement(packed)
    single = dx7.decode_aced(expanded())
    assert bank.hash == single.hash and bank.content_bytes == single.content_bytes
    out = bytearray(single.raw)
    field = single.supplement_field('poly_mode')
    field.set(out, 0)
    assert out[15] == 2  # unison bit retained
    single.supplement_field('ams_op6').set(out, 3)
    assert out[6] == 3 and out[7:] == single.raw[7:15] + bytes([2]) + single.raw[16:]
    assert single.raw == expanded()


def test_legacy_35_byte_wire_input_is_refused_before_export(tmp_path, capsys):
    from dxconvey.cli import main
    blob = convert.single_voice_message(dx7.INIT_VOICE) + framed(dx7.INIT_SUPPLEMENT)
    path = tmp_path / 'legacy.syx'
    path.write_bytes(blob)
    out = tmp_path / 'out'
    assert main(['convert', 'voices', str(path), '-o', str(out)]) == 1
    result = capsys.readouterr()
    assert result.out == '' and '35' in result.err and '49' in result.err
    assert not out.exists() and path.read_bytes() == blob


@pytest.mark.parametrize('offset', range(49))
@pytest.mark.parametrize('prefix', [
    ('show',), ('show', 'all'), ('show', 'portability'),
    ('show', 'voice'), ('instrument', 'lfo', 'voice'), ('instrument', 'tuning', 'voice'),
])
def test_expanded_invalid_values_remain_inspectable_without_tracebacks(tmp_path, capsys, offset, prefix):
    from dxconvey.cli import main
    voice = bytearray(dx7.INIT_VOICE)
    voice[118:128] = b'ACED PROBE'
    voice[110] = 31
    for op in range(6):
        voice[op * 17 + 14] = 75
    raw = bytearray(dx7.unpack_aced(dx7.INIT_SUPPLEMENT))
    raw[offset] = 127
    blob = convert.single_voice_message(bytes(voice)) + framed(bytes(raw))
    path = tmp_path / 'inspection.syx'
    path.write_bytes(blob)
    argv = [*prefix, str(path)]
    if prefix == ('show', 'voice'):
        argv += ['--sheet']
    elif prefix[0] == 'instrument':
        argv += ['--slot', '1']
    code = main(argv)
    streams = capsys.readouterr()
    assert code in (0, 1, 2)
    assert 'Traceback' not in streams.out + streams.err
    assert path.read_bytes() == blob
    assert list(tmp_path.iterdir()) == [path]


def test_undefined_packed_bits_are_named_not_claimed_preserved():
    packed = bytearray(dx7.INIT_SUPPLEMENT)
    packed[0] |= 64
    packed[25] = 85
    supp = dx7.decode_supplement(bytes(packed))
    voice = dx7.decode_voice(dx7.INIT_VOICE)
    converted, notes = convert.convert_voice(voice, supp)
    assert converted == voice.raw and supp.raw == bytes(packed)
    text = ' '.join(notes)
    assert 'reserved/unused' in text and 'byte 25' in text
    assert 'sonic effect is unknown' in text
    output = convert.single_voice_message(converted, convert.converted_supplement(supp, converted))
    assert sysex.parse(output).messages[1].data == dx7.unpack_aced(bytes(packed))


def test_default_identity_is_representation_independent():
    supp = dx7.decode_aced(dx7.unpack_aced(dx7.INIT_SUPPLEMENT))
    assert supp.is_init
    assert supp.params == dx7.DEFAULT_SUPPLEMENT.params
    assert supp.hash == dx7.DEFAULT_SUPPLEMENT.hash
