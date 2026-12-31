"""Tests for the SysEx framing layer (no corpus needed)."""

from __future__ import annotations

import pytest

from dxconvey import sysex


def dump_message(fmt: int, data: bytes, channel: int = 0) -> bytes:
    body = bytes([sysex.SOX, sysex.YAMAHA_ID, channel, fmt]) + bytes(
        [(len(data) >> 7) & 0x7F, len(data) & 0x7F]
    )
    return body + data + bytes([sysex.checksum(data), sysex.EOX])


def test_checksum_is_masked_twos_complement():
    assert sysex.checksum(b"") == 0
    assert sysex.checksum(b"\x01") == 0x7F
    assert sysex.checksum(b"\x7f\x7f") == 0x02
    # the two's complement property: data sum + checksum is a multiple of 128
    for data in (b"LM  8973PM" + bytes(1632), bytes(range(128)) * 32):
        assert (sum(data) + sysex.checksum(data)) & 0x7F == 0


def test_parse_voice_bank_message():
    data = bytes(range(128)) * 32
    blob = dump_message(0x09, data)
    dump = sysex.parse(blob)
    assert dump.ok
    assert len(dump.messages) == 1
    message = dump.messages[0]
    assert message.is_dump
    assert message.abbr == "VMEM"
    assert message.declared_size == 4096
    assert message.data == data
    assert message.checksum_ok is True
    assert message.size_ok is True
    assert message.ok


def test_parse_parameter_change_has_no_checksum():
    blob = bytes([0xF0, 0x43, 0x10, 0x19, 0x4D, 0x00, 0xF7])
    dump = sysex.parse(blob)
    assert dump.ok
    message = dump.messages[0]
    assert not message.is_dump
    assert message.abbr == "DATA-CHG"
    assert message.data == b"\x19\x4d\x00"
    assert message.checksum_ok is None
    assert "0x19 0x4D 0x00" in message.title


def test_parse_performance_bank_signature():
    data = b"LM  8973PM" + bytes(1632)
    blob = dump_message(0x7E, data)
    dump = sysex.parse(blob)
    message = dump.messages[0]
    assert message.abbr == "PMEM"
    assert message.lm_signature == b"LM  8973PM"
    assert message.expected_size == 1642
    assert "performance bank" in message.title
    assert message.ok


@pytest.mark.parametrize("length", range(10))
def test_parse_universal_dump_without_complete_lm_identifier_is_malformed(length):
    data = b"LM  8973PM"[:length]
    blob = dump_message(0x7E, data)
    dump = sysex.parse(blob)
    assert not dump.ok
    assert dump.blob == blob
    assert dump.problems == []
    assert len(dump.messages) == 1
    message = dump.messages[0]
    assert message.raw == blob
    assert message.offset == 0
    assert message.data == data
    assert message.declared_size == length
    assert message.size_ok and message.checksum_ok
    assert message.lm_signature is None
    assert message.abbr == "UNIV"
    assert message.title == "universal dump"
    assert not message.ok
    assert message.problems == ["universal dump without an LM identifier"]


@pytest.mark.parametrize("data", [b"LM  123456", b"LM  123456" + bytes(17)])
def test_parse_complete_unknown_universal_identifier_is_not_malformed(data):
    dump = sysex.parse(dump_message(0x7E, data))
    assert dump.ok
    message = dump.messages[0]
    assert message.problems == []
    assert message.data == data
    assert message.lm_signature == data[:10]
    assert message.abbr == "UNIV?"
    assert message.expected_size is None


@pytest.mark.parametrize("signature, entry", sysex.LM_SIGNATURES.items())
def test_parse_complete_known_universal_dumps_remain_valid(signature, entry):
    abbr, _title, size = entry
    data = signature + bytes(size - len(signature))
    dump = sysex.parse(dump_message(0x7E, data))
    assert dump.ok
    assert dump.messages[0].lm_signature == signature
    assert dump.messages[0].abbr == abbr
    assert dump.messages[0].expected_size == size


@pytest.mark.parametrize("signature", sysex.FKS_SIGNATURES)
def test_parse_fractional_scaling_preserves_eight_bit_payload_and_recovers_eox(signature):
    data = signature + bytes([0x80, 0xF0, 0xF7, 0xFF]) + bytes(488)
    blob = dump_message(0x7E, data)
    dump = sysex.parse(blob)
    assert dump.ok
    assert dump.junk == []
    assert len(dump.messages) == 1
    assert dump.messages[0].raw == blob
    assert dump.messages[0].data == data
    assert dump.messages[0].size_ok and dump.messages[0].checksum_ok


def test_bad_checksum_is_reported_not_raised():
    data = bytes(32)
    blob = bytearray(dump_message(0x09, data))
    blob[-2] = 0x55  # wrong checksum
    dump = sysex.parse(bytes(blob))
    assert not dump.ok
    assert dump.messages[0].checksum_ok is False
    assert any("checksum" in p for p in dump.messages[0].problems)


def test_declared_size_mismatch_is_reported():
    data = bytes(10)
    blob = bytearray(dump_message(0x09, data))
    blob[4], blob[5] = 0x20, 0x00  # declares 4096 bytes of data
    dump = sysex.parse(bytes(blob))
    assert dump.messages[0].declared_size == 4096
    assert dump.messages[0].size_ok is False
    assert any("declared size" in p for p in dump.messages[0].problems)


def test_embedded_eox_is_recovered_by_declared_size():
    data = bytes([0x00, 0xF7, 0x01]) + bytes(7)  # 0xF7 inside the payload
    blob = dump_message(0x00, data)
    dump = sysex.parse(blob)
    assert len(dump.messages) == 1
    message = dump.messages[0]
    assert message.data == data
    assert message.size_ok
    assert message.checksum_ok is True


def test_junk_and_unterminated_messages_are_reported():
    dump = sysex.parse(b"hello" + bytes([0xF0, 0x43, 0x00, 0x09]))
    assert not dump.ok
    assert dump.junk == [(0, 5)]
    assert any("non-SysEx" in p for p in dump.problems)
    assert any("unterminated" in p for p in dump.problems)


@pytest.mark.parametrize("hex_message", ["F0 F7", "F0 43 F7"])
def test_parse_terminated_message_without_substatus_reports_short_dump(hex_message):
    blob = bytes.fromhex(hex_message)
    dump = sysex.parse(blob)
    assert not dump.ok
    assert len(dump.messages) == 1
    message = dump.messages[0]
    assert message.raw == blob
    assert message.offset == 0
    assert not message.ok
    assert "dump message too short" in message.problems


@pytest.mark.parametrize(
    "hex_message",
    [
        "F0 F7", "F0 43 F7", "F0 43 00 F7", "F0 43 00 09 F7",
        "F0 43 00 09 00 F7", "F0 43 00 09 00 00 F7",
    ],
)
def test_parse_short_dump_has_safe_unidentified_names(hex_message):
    dump = sysex.parse(bytes.fromhex(hex_message))
    message = dump.messages[0]
    assert not dump.ok
    assert "dump message too short" in message.problems
    assert message.format is None
    assert message.title == "unidentified block"
    assert message.abbr == "?"
    assert dump.bank_messages == []


def test_non_yamaha_id_is_reported():
    blob = bytes([0xF0, 0x41, 0x00, 0x06, 0x00, 0x00, 0x00, 0xF7])
    dump = sysex.parse(blob)
    assert any("not Yamaha" in p for p in dump.problems)


@pytest.mark.parametrize("fmt,expected", [(0x06, 1120), (0x09, 4096)])
def test_expected_sizes(fmt, expected):
    assert sysex.FORMATS[fmt].data_size == expected


def test_parse_dump_request_is_not_a_parameter_change():
    """``F0 43 2n …``: the block is asked for, no payload and no checksum.

    Testing the substatus only for `0` would report it as a parameter change, because
    any three following bytes look like a payload
    (docs/instrument/sysex-files.md §1.1).
    """
    dump = sysex.parse(bytes([0xF0, 0x43, 0x20, 0x09, 0x20, 0x00, 0xF7]))
    assert dump.ok
    message = dump.messages[0]
    assert message.is_request and not message.is_dump
    assert message.abbr == "DUMP-REQ"
    assert message.format == 0x09
    assert message.requested_size == 4096
    assert message.data == b"\x09\x20\x00"
    assert message.checksum_ok is None
    assert message.expected_size is None  # nobody declares the answer
    assert "dump request" in message.title and "voice bank" in message.title
    assert message.ok


def test_parse_universal_dump_request_carries_its_lm_identifier():
    blob = (
        bytes([0xF0, 0x43, 0x23, 0x7E, 0x0C, 0x6A]) + b"LM  8973PM" + bytes([0xF7])
    )
    dump = sysex.parse(blob)
    assert dump.ok
    message = dump.messages[0]
    assert message.is_request
    assert message.lm_signature == b"LM  8973PM"
    assert message.abbr == "DUMP-REQ"
    assert message.requested_size == 1642
    assert "performance bank" in message.title


def test_request_with_unknown_format_is_reported():
    dump = sysex.parse(bytes([0xF0, 0x43, 0x20, 0x0F, 0x00, 0x00, 0xF7]))
    assert not dump.ok
    assert any("unknown format" in p for p in dump.messages[0].problems)


@pytest.mark.parametrize("length", range(10))
def test_universal_request_without_lm_identifier_is_reported(length):
    blob = (bytes([0xF0, 0x43, 0x20, 0x7E, 0x01, 0x00])
            + b"LM  8973PM"[:length] + bytes([0xF7]))
    dump = sysex.parse(blob)
    assert not dump.ok
    message = dump.messages[0]
    assert message.is_request and not message.is_dump
    assert message.checksum_ok is None
    assert message.problems == ["universal dump request without an LM identifier"]


def test_four_operator_format_numbers_are_the_voice_and_the_bank():
    """``0x04`` is the 32-voice bank, not a supplement (docs/instrument/sysex-files.md §2)."""
    assert sysex.FORMATS[0x03].abbr == "VCED4"
    assert sysex.FORMATS[0x03].data_size == 93
    assert sysex.FORMATS[0x04].abbr == "VMEM4"
    assert sysex.FORMATS[0x04].data_size == 4096
    assert "voice bank" in sysex.FORMATS[0x04].title


def test_tx7_format_numbers_carry_the_sizes_of_the_tx7_manual():
    """94 and 4,096 data bytes: the DX7II's 61 belongs to its own `PCED`.

    The TX7 manual
    (MIDI data format §2-5-1) states both sizes, and that the bank is "listed in
    order for the 64 performances in units of 64 bytes" of which the TX7 uses 32.
    """
    assert (sysex.FORMATS[0x01].abbr, sysex.FORMATS[0x01].data_size) == ("PERF1", 94)
    assert sysex.FORMATS[0x02].data_size == 4096
    assert "64 records" in sysex.FORMATS[0x02].title
    # and they are not the DX7II's PCED/PMEM, which travel as universal dumps
    assert sysex.LM_SIGNATURES[b"LM  8973PE"][2] == 61
    assert sysex.LM_SIGNATURES[b"LM  8973PM"][2] == 1642


def test_the_tx7_bank_size_is_what_the_manual_measures():
    """A 4,096-byte payload parses as one TX7 performance bank message."""
    blob = dump_message(0x02, bytes(4096))
    dump = sysex.parse(blob)
    assert dump.ok
    assert dump.messages[0].abbr == "PERF64"
    assert dump.messages[0].expected_size == 4096
    assert len(sysex.parse(dump_message(0x01, bytes(94))).messages) == 1


@pytest.mark.parametrize("status", [n << 4 | c for n in range(3, 16) for c in (0, 15)])
@pytest.mark.parametrize("body", [b"\x19\x4d\x00", dump_message(9, bytes(4096))[3:-1]])
def test_parse_unsupported_original_substatus_is_malformed_and_untyped(status, body):
    blob = bytes([0xF0, 0x43, status]) + body + b"\xf7"
    dump = sysex.parse(blob)
    assert not dump.ok
    assert dump.blob == blob
    assert dump.junk == []
    assert len(dump.messages) == 1
    message = dump.messages[0]
    diagnostic = f"unsupported Yamaha substatus 0x{status >> 4:X} (status 0x{status:02X})"
    assert message.problems == [diagnostic]
    assert not message.ok
    assert message.offset == 0 and message.raw == blob
    assert message.substatus == status >> 4
    assert message.channel == status & 15
    assert not message.is_dump and not message.is_request
    assert message.abbr == "?"
    assert message.title == diagnostic
    assert message.data == body
    assert message.format is None
    assert message.declared_size is None and message.stored_checksum is None
    assert message.expected_size is None and message.lm_signature is None
    assert dump.bank_messages == []


@pytest.mark.parametrize("channel", range(16))
@pytest.mark.parametrize("substatus", range(3))
def test_parse_supported_substatuses_keep_every_channel(channel, substatus):
    if substatus == sysex.SUBSTATUS_DUMP:
        blob = dump_message(9, bytes(4096), channel)
        expected_abbr, data = "VMEM", bytes(4096)
    else:
        data = b"\x19\x4d\x00" if substatus == sysex.SUBSTATUS_CHANGE else b"\x09\x20\x00"
        blob = bytes([0xF0, 0x43, substatus << 4 | channel]) + data + b"\xf7"
        expected_abbr = "DATA-CHG" if substatus == sysex.SUBSTATUS_CHANGE else "DUMP-REQ"
    dump = sysex.parse(blob)
    assert dump.ok
    message = dump.messages[0]
    assert message.raw == blob and message.data == data
    assert message.substatus == substatus and message.channel == channel
    assert message.abbr == expected_abbr
    assert message.problems == []


def test_parse_unsupported_highbit_status_does_not_use_bulk_eox_recovery():
    blob = bytearray(dump_message(9, b"\x01\xf7\x02" + bytes(4093)))
    blob[2] = 0x80
    dump = sysex.parse(bytes(blob))
    assert not dump.ok
    assert len(dump.messages) == 1
    assert dump.messages[0].raw == bytes(blob[:8])
    assert dump.messages[0].data == b"\x09\x20\x00\x01"
    assert dump.messages[0].substatus == 8
    assert dump.junk == [(8, len(blob) - 8)]
