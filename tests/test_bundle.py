"""Aggregate boundary regressions for malformed messages and supplement lookups."""

import pytest

from dxconvey import dx7, sysex
from dxconvey.bundle import Bundle


def message(fmt, data):
    return (
        bytes([0xF0, 0x43, 0, fmt, len(data) >> 7, len(data) & 127])
        + data + bytes([sysex.checksum(data), 0xF7])
    )


@pytest.mark.parametrize(
    "hex_message",
    [
        "F0 F7", "F0 43 F7", "F0 43 00 F7", "F0 43 00 09 F7",
        "F0 43 00 09 00 F7", "F0 43 00 09 00 00 F7",
    ],
)
def test_bundle_from_bytes_retains_short_terminated_message_problems(hex_message):
    blob = bytes.fromhex(hex_message)
    bundle = Bundle.from_bytes(blob)
    assert bundle.blob == blob
    assert not bundle.ok
    assert "dump message too short" in bundle.problems
    assert len(bundle.dump.messages) == 1
    assert bundle.dump.messages[0].raw == blob
    assert bundle.voices == []
    assert bundle.performance_banks == []
    assert bundle.unread_blocks == []


def test_bundle_keeps_an_unknown_numeric_format_distinct_from_an_unidentified_block():
    bundle = Bundle.from_bytes(bytes.fromhex("F0 43 00 0F 00 00 00 F7"))
    assert not bundle.ok
    assert bundle.problems == ["unknown format 0x0F"]
    assert bundle.dump.messages[0].abbr == "0x0F"
    assert bundle.unread_blocks == ["unknown dump format 0x0F"]


@pytest.mark.parametrize("length", range(10))
def test_bundle_from_bytes_retains_incomplete_universal_identifier_as_malformed(length):
    data = b"LM  8973PM"[:length]
    blob = message(0x7E, data)
    bundle = Bundle.from_bytes(blob)
    assert not bundle.ok
    assert bundle.blob == blob
    assert bundle.problems == ["universal dump without an LM identifier"]
    assert len(bundle.dump.messages) == 1
    parsed = bundle.dump.messages[0]
    assert parsed.raw == blob
    assert parsed.data == data
    assert parsed.size_ok and parsed.checksum_ok
    assert parsed.abbr == "UNIV"
    assert parsed.title == "universal dump"
    assert bundle.voices == []
    assert bundle.performance_banks == []
    assert bundle.performance_dumps == []


@pytest.mark.parametrize("data", [b"LM  123456", b"LM  123456" + bytes(17)])
def test_bundle_complete_unknown_universal_identifier_is_inspectable_but_unread(data):
    blob = message(0x7E, data)
    bundle = Bundle.from_bytes(blob)
    assert bundle.ok
    assert bundle.blob == blob
    assert bundle.problems == []
    assert bundle.dump.messages[0].data == data
    assert not bundle.has_content
    assert bundle.unread_blocks == ["unknown universal dump [LM  123456]"]
    assert bundle.voices == []
    assert bundle.performance_banks == []
    assert bundle.performance_dumps == []


@pytest.mark.parametrize("lookup", ["supplement_for", "supplement_at"])
def test_bundle_lookups_follow_the_attached_amem_not_its_ordinal(lookup):
    vmem = message(9, dx7.INIT_VOICE * 32)
    bundle = Bundle.from_bytes(vmem + vmem + message(6, bytes(1120)))
    assert bundle.ok
    first, second = bundle.voice_banks
    assert first.supplement is None
    assert second.supplement is bundle.supplement_banks[0]
    for bank in bundle.voice_banks:
        for voice in bank.voices:
            expected = bank.supplement.supplements[voice.index] if bank.supplement else None
            actual = getattr(bundle, lookup)(
                voice if lookup == "supplement_for" else voice.global_slot
            )
            assert actual is expected


@pytest.mark.parametrize("order", ["AVAV", "VAVA", "VV"])
def test_bundle_bank_lookups_preserve_normal_pairs_and_missing_amem(order):
    vmem = message(9, dx7.INIT_VOICE * 32)
    amems = [
        message(6, b"".join(
            dx7.INIT_SUPPLEMENT[:26] + bytes([bank * 32 + index + 1])
            + dx7.INIT_SUPPLEMENT[27:]
            for index in range(32)
        ))
        for bank in range(2)
    ]
    blocks = iter(amems)
    bundle = Bundle.from_bytes(b"".join(
        vmem if kind == "V" else next(blocks) for kind in order
    ))
    assert bundle.ok
    for bank in bundle.voice_banks:
        for voice in bank.voices:
            expected = bank.supplement.supplements[voice.index] if bank.supplement else None
            assert bundle.supplement_for(voice) is expected
            assert bundle.supplement_at(voice.global_slot) is expected
            if expected is not None:
                assert expected.raw[26] == voice.global_slot
    for slot in (-1, 0, 65):
        assert bundle.supplement_at(slot) is None


@pytest.mark.parametrize("order", ["VA", "AV", "V"])
def test_bundle_standalone_lookup_remains_separate_from_bank_slots(order):
    vmem = message(9, dx7.INIT_VOICE * 32)
    amem = message(6, dx7.INIT_SUPPLEMENT * 32)
    blocks = {
        "V": message(0, dx7.unpack_vced(dx7.INIT_VOICE)),
        "A": message(5, bytes(49)),
    }
    bundle = Bundle.from_bytes(vmem + vmem + amem + b"".join(blocks[k] for k in order))
    assert bundle.ok
    dump = bundle.voice_dumps[0]
    expected = bundle.standalone_supplements[0] if "A" in order else None
    assert dump.supplement is expected
    assert bundle.supplement_for(dump.voice) is expected
    assert bundle.supplement_at(0) is None


@pytest.mark.parametrize(
    "signature", [b"LM  MCRYE_", b"LM  MCRYM0", b"LM  MCRYM1", b"LM  MCRYC_"]
)
@pytest.mark.parametrize("stream", ["request", "dump", "request+dump", "dump+request"])
def test_bundle_micro_tuning_possession_requires_a_dump(signature, stream):
    request = bytes.fromhex("F0 43 20 7E 02 0A") + signature + b"\xF7"
    bulk = message(0x7E, signature + bytes(256))
    blocks = {"request": request, "dump": bulk}
    blob = b"".join(blocks[part] for part in stream.split("+"))
    bundle = Bundle.from_bytes(blob)
    assert bundle.ok
    assert bundle.blob == blob
    assert bundle.has_content == ("dump" in stream)
    assert bundle.carries_micro_tuning == ("dump" in stream)
    assert bundle.instrument_blocks == (["micro tuning"] if "dump" in stream else [])
    if "dump" in stream:
        assert bundle.classification == "DX7II micro tuning dump"
    else:
        parsed = bundle.dump.messages[0]
        assert parsed.raw == request
        assert parsed.is_request and not parsed.is_dump
        assert parsed.abbr == "DUMP-REQ"
        assert parsed.requested_size == 266
        assert parsed.lm_signature == signature
        assert parsed.checksum_ok is None
        assert bundle.classification == parsed.title


@pytest.mark.parametrize("stream", ["request", "dump", "request+dump", "dump+request"])
@pytest.mark.parametrize(
    "signature, size, label",
    [(b"LM  8973S_", 112, "system set-up"),
     (b"LM  FKSYE_", 502, "fractional key scaling"),
     (b"LM  FKSYC_", 502, "fractional key scaling")],
)
def test_bundle_shared_instrument_groups_require_held_data(stream, signature, size, label):
    request = b"\xF0\x43\x20\x7E" + bytes([size >> 7, size & 127]) + signature + b"\xF7"
    bulk = message(0x7E, signature + bytes(size - len(signature)))
    blocks = {"request": request, "dump": bulk}
    bundle = Bundle.from_bytes(b"".join(blocks[part] for part in stream.split("+")))
    assert bundle.ok
    assert bundle.has_content == ("dump" in stream)
    assert not bundle.carries_micro_tuning
    assert bundle.instrument_blocks == ([label] if "dump" in stream else [])
    if "dump" in stream:
        assert bundle.classification == f"DX7II {label} dump"
    else:
        assert bundle.classification == bundle.dump.messages[0].title
    expected_fks = 2 if signature in sysex.FKS_SIGNATURES and "dump" in stream else 0
    assert len(bundle.fks_records) == expected_fks
    if expected_fks:
        assert all(record.raw == bytes(dx7.FKS_SIZE) for record in bundle.fks_records)


@pytest.mark.parametrize("status", [0x30, 0x70, 0x80, 0x90])
@pytest.mark.parametrize("body", [
    b"\x19\x4d\x00",
    message(9, dx7.INIT_VOICE * 32)[3:-1],
    message(0x7E, b"LM  MCRYM0" + bytes(256))[3:-1],
])
def test_bundle_unsupported_substatus_retains_bytes_without_claiming_content(status, body):
    blob = bytes([0xF0, 0x43, status]) + body + b"\xf7"
    bundle = Bundle.from_bytes(blob)
    assert not bundle.ok
    assert bundle.blob == blob and bundle.dump.messages[0].raw == blob
    assert bundle.problems == [
        f"unsupported Yamaha substatus 0x{status >> 4:X} (status 0x{status:02X})"
    ]
    assert bundle.voices == [] and bundle.performances == []
    assert bundle.supplement_banks == [] and bundle.standalone_supplements == []
    assert not bundle.has_content and not bundle.carries_micro_tuning
    assert bundle.instrument_blocks == [] and bundle.fks_records == []
    assert bundle.unread_blocks == []
    assert bundle.classification == "no DX7/DX7II bank content found"
    assert bundle.content_summary == []


def test_bundle_content_summary_counts_only_actual_parameter_changes():
    change = bytes.fromhex("F0 43 10 19 4D 00 F7")
    request = bytes.fromhex("F0 43 20 09 20 00 F7")
    unsupported = bytes.fromhex("F0 43 30 19 4D 00 F7")
    assert Bundle.from_bytes(request).content_summary == []
    bundle = Bundle.from_bytes(change + request + unsupported)
    assert not bundle.ok
    assert bundle.content_summary == ["1 parameter change / direct data change"]
    assert bundle.dump.messages[1].is_request
    assert bundle.dump.messages[1].abbr == "DUMP-REQ"


def test_bundle_unsupported_status_does_not_hide_real_bulk_beside_it():
    unsupported = bytes.fromhex("F0 43 80 19 4D 00 F7")
    bulk = message(9, dx7.INIT_VOICE * 32)
    for blob in (unsupported + bulk, bulk + unsupported):
        bundle = Bundle.from_bytes(blob)
        assert not bundle.ok
        assert len(bundle.voice_banks) == 1 and len(bundle.voices) == 32
        assert bundle.voice_banks[0].message.raw == bulk
        assert bundle.content_summary == ["1 voice bank (VMEM, 32 DX7 voices each)"]
