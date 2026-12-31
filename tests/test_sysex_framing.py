"""Yamaha's own framing: repeated groups in one frame, and requests without a count.

DX7II MIDI Technical Data and Charts, printed pp. 12-13 and 16.  Synthetic bytes
built from the booklet's diagrams: none of this is a hardware capture.
"""

from __future__ import annotations

import pytest

from dxconvey import sysex


def group(signature: bytes, payload: bytes) -> bytes:
    """Byte count, identifier and data, checksum: what Yamaha repeats."""
    data = signature + payload
    return bytes([len(data) >> 7, len(data) & 0x7F]) + data + bytes([sysex.checksum(data)])


def frame(*groups: bytes) -> bytes:
    return b"\xf0\x43\x00\x7e" + b"".join(groups) + b"\xf7"


@pytest.mark.parametrize(
    "signature, size, count, total",
    [
        (b"LM  MCRYC_", 266, 64, 17_221),
        (b"LM  FKSYC_", 502, 32, 16_165),
    ],
)
def test_a_grouped_cartridge_is_one_message_per_group(signature, size, count, total):
    blob = frame(*[group(signature, bytes(size - 10))] * count)
    assert len(blob) == total
    dump = sysex.parse(blob)
    assert dump.ok, [m.problems for m in dump.messages if m.problems]
    assert len(dump.messages) == count
    assert {m.lm_signature for m in dump.messages} == {signature}
    # each message holds its own slice of the file: no byte lost, none invented
    assert b"".join(m.raw for m in dump.messages) == blob
    assert [m.offset for m in dump.messages][:2] == [0, 4 + size + 3]


def test_groups_are_followed_by_count_even_when_the_data_holds_f7():
    blob = frame(*[group(b"LM  FKSYC_", bytes([0xF7]) * 492)] * 2)
    dump = sysex.parse(blob + frame(group(b"LM  MCRYE_", bytes(256))))
    assert dump.ok
    assert [m.abbr for m in dump.messages] == ["FKSC", "FKSC", "MTE"]


def test_a_bad_checksum_in_one_group_is_reported_on_that_group():
    good = group(b"LM  MCRYC_", bytes(256))
    bad = good[:-1] + bytes([good[-1] ^ 1])
    dump = sysex.parse(frame(good, bad, good))
    assert [m.ok for m in dump.messages] == [True, False, True]
    assert "checksum" in dump.messages[1].problems[0]


def test_a_group_that_does_not_close_is_not_split():
    good = group(b"LM  MCRYC_", bytes(256))
    dump = sysex.parse(frame(good, good[:100]))
    assert not dump.ok and len(dump.messages) == 1


@pytest.mark.parametrize("memory", [0, 1])
def test_the_memory_number_is_read_in_binary_and_as_a_digit(memory):
    for suffix in (bytes([memory]), str(memory).encode()):
        dump = sysex.parse(frame(group(b"LM  MCRYM" + suffix, bytes(256))))
        assert dump.ok
        assert dump.messages[0].lm_signature == b"LM  MCRYM%d" % memory


@pytest.mark.parametrize(
    "raw, abbr, signature, size",
    [
        (b"\xf0\x43\x20\x09\xf7", "VMEM", None, None),
        (b"\xf0\x43\x20\x7eLM  8973PM\xf7", "UNIV", b"LM  8973PM", None),
        (b"\xf0\x43\x20\x09\x20\x00\xf7", "VMEM", None, 4096),
        (b"\xf0\x43\x20\x7e\x0c\x6aLM  8973PM\xf7", "UNIV", b"LM  8973PM", 1642),
    ],
    ids=["ordinary", "universal", "with-count", "universal-with-count"],
)
def test_a_dump_request_is_read_with_and_without_a_byte_count(raw, abbr, signature, size):
    assert len(sysex.parse(raw).messages) == 1
    message = sysex.parse(raw).messages[0]
    assert message.ok and message.is_request
    assert message.spec.abbr == abbr
    assert message.lm_signature == signature
    assert message.requested_size == size
