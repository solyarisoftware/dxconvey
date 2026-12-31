"""B6: ordinary seven-bit bulk payloads across parser, aggregate and CLI seams."""

import pytest

from dxconvey import dx7, sysex
from dxconvey.bundle import Bundle
from dxconvey.cli import main
from dxconvey.text import REPORT_WIDTH


# Exact ordinary formats in sysex-files.md §1.1/§2; not every known format.
ORDINARY_BLOCKS = [
    (0x00, b"", 155),
    (0x05, b"", 49),
    (0x06, b"", 1120),
    (0x09, b"", 4096),
    (0x7E, b"LM  8973PE", 61),
    (0x7E, b"LM  8973PM", 1642),
    (0x7E, b"LM  8973S_", 112),
    (0x7E, b"LM  MCRYE_", 266),
    (0x7E, b"LM  MCRYM0", 266),
    (0x7E, b"LM  MCRYM1", 266),
    (0x7E, b"LM  MCRYC_", 266),
]


def message(fmt, data):
    return (bytes([0xF0, 0x43, 0, fmt, len(data) >> 7, len(data) & 127])
            + data + bytes([sysex.checksum(data), 0xF7]))


def payload(fmt, signature, size):
    if fmt == 0x09:
        return dx7.INIT_VOICE * 32
    if fmt == 0x00:
        return dx7.unpack_vced(dx7.INIT_VOICE)
    return signature + bytes(size - len(signature))


def diagnostic(value, index, message_offset=0):
    return (f"non-seven-bit payload byte 0x{value:02X} at data offset {index} "
            f"(file offset {message_offset + sysex.HEADER_LEN + index})")


@pytest.mark.parametrize("fmt, signature, size", ORDINARY_BLOCKS)
@pytest.mark.parametrize("value", [0x80, 0xF0, 0xF7, 0xFF])
@pytest.mark.parametrize("position", ["first", "middle", "last"])
def test_parse_ordinary_payload_highbyte_is_malformed_with_original_bytes(
    fmt, signature, size, value, position
):
    data = bytearray(payload(fmt, signature, size))
    index = {"first": len(signature), "middle": size // 2, "last": size - 1}[position]
    data[index] = value
    data = bytes(data)
    blob = message(fmt, data)
    dump = sysex.parse(blob)
    assert not dump.ok
    assert dump.blob == blob and dump.junk == [] and dump.problems == []
    assert len(dump.messages) == 1  # including embedded SOX/EOX
    parsed = dump.messages[0]
    assert not parsed.ok
    assert parsed.raw == blob and parsed.data == data and parsed.offset == 0
    assert parsed.size_ok and parsed.checksum_ok  # checksum cannot detect bit 7
    assert parsed.problems == [diagnostic(value, index)]


@pytest.mark.parametrize("fmt, signature, size", ORDINARY_BLOCKS)
def test_parse_ordinary_payload_seven_bit_boundary_remains_valid(fmt, signature, size):
    data = signature + b"\x7f" * (size - len(signature))
    blob = message(fmt, data)
    dump = sysex.parse(blob)
    assert dump.ok
    assert dump.messages[0].problems == []
    assert dump.messages[0].raw == blob and dump.messages[0].data == data


@pytest.mark.parametrize("fmt, signature, size", ORDINARY_BLOCKS)
def test_bundle_ordinary_payload_cannot_become_valid_by_decoding(fmt, signature, size):
    data = bytearray(payload(fmt, signature, size))
    data[len(signature)] = 0x80
    blob = message(fmt, bytes(data))
    bundle = Bundle.from_bytes(blob)
    assert not bundle.ok
    assert bundle.problems == [diagnostic(0x80, len(signature))]
    assert bundle.blob == blob
    assert bundle.dump.messages[0].raw == blob
    assert bundle.dump.messages[0].data == bytes(data)
    assert bundle.dump.messages[0].size_ok and bundle.dump.messages[0].checksum_ok


def test_parse_ordinary_payload_diagnostic_is_bounded_and_uses_absolute_file_offset():
    prefix = message(0x05, bytes(49))
    data = b"\xff" * 4096
    blob = prefix + message(0x09, data)
    bundle = Bundle.from_bytes(blob)
    assert not bundle.ok
    assert bundle.dump.messages[0].ok
    assert bundle.problems == [diagnostic(0xFF, 0, len(prefix))]
    assert bundle.dump.messages[1].data == data
    assert len(bundle.problems[0]) < REPORT_WIDTH


@pytest.mark.parametrize("fmt, signature, size", ORDINARY_BLOCKS)
@pytest.mark.parametrize("command", [("show",), ("show", "all"), ("show", "sysex")])
def test_cli_ordinary_payload_is_malformed_but_inspectable(
    tmp_path, capsys, fmt, signature, size, command
):
    data = bytearray(payload(fmt, signature, size))
    data[len(signature)] = 0x80
    blob = message(fmt, bytes(data))
    path = tmp_path / "payload.syx"
    path.write_bytes(blob)
    assert main([*command, str(path)]) == 1
    captured = capsys.readouterr()
    assert captured.out
    assert captured.err == "dxconvey: payload.syx has malformed content\n"
    assert "Traceback" not in captured.out + captured.err
    if "sysex" not in command:
        assert diagnostic(0x80, len(signature)) in " ".join(captured.out.split())
    assert max(map(len, captured.out.splitlines())) <= REPORT_WIDTH
    assert path.read_bytes() == blob


@pytest.mark.parametrize("fmt, signature, size", ORDINARY_BLOCKS)
@pytest.mark.parametrize("kind", ["banks", "voices", "performances", "package"])
def test_convert_refuses_ordinary_payload_highbyte_before_writing(
    tmp_path, capsys, fmt, signature, size, kind
):
    # Retain convertible material even when the offending block is an ancillary one.
    prefix = message(0x09, dx7.INIT_VOICE * 32)
    data = bytearray(payload(fmt, signature, size))
    data[len(signature)] = 0x80
    blob = prefix + message(fmt, bytes(data))
    path = tmp_path / "source.syx"
    path.write_bytes(blob)
    out = tmp_path / "out"
    assert main(["convert", kind, str(path), "-o", str(out)]) == 1
    captured = capsys.readouterr()
    assert "source.syx is malformed:" in " ".join(captured.err.split())
    assert diagnostic(0x80, len(signature), len(prefix)) in " ".join(captured.err.split())
    assert "Traceback" not in captured.out + captured.err
    assert not out.exists()
    assert path.read_bytes() == blob


@pytest.mark.parametrize("signature", [b"LM  FKSYE_", b"LM  FKSYC_"])
def test_bundle_and_cli_fractional_scaling_keep_signed_offsets_eight_bit_levels_and_eox(
    tmp_path, capsys, signature
):
    record = b"\x81\x80\xf0\xf7\xff" + bytes(36) + bytes(205)
    data = signature + record * 2
    blob = message(0x7E, data)
    bundle = Bundle.from_bytes(blob)
    assert bundle.ok and bundle.problems == [] and bundle.dump.junk == []
    assert bundle.dump.messages[0].data == data and bundle.dump.messages[0].raw == blob
    assert len(bundle.fks_records) == 2
    for decoded in bundle.fks_records:
        assert decoded.raw == record
        assert decoded.offset[6] == -127
        assert decoded.levels[6][:4] == (0x80, 0xF0, 0xF7, 0xFF)
    path = tmp_path / "scaling.syx"
    path.write_bytes(blob)
    assert main(["show", "all", str(path)]) == 0
    captured = capsys.readouterr()
    assert captured.out and captured.err == ""


@pytest.mark.parametrize("signature", [b"LM  123456", b"\xccM  8973PM", *sysex.UNREAD_SIGNATURES])
def test_bundle_unknown_or_unread_universal_payload_keeps_existing_policy(signature):
    size = sysex.LM_SIGNATURES.get(signature, (None, None, 14))[2]
    data = signature + b"\x80\xf0\xf7\xff" + bytes(size - len(signature) - 4)
    blob = message(0x7E, data)
    bundle = Bundle.from_bytes(blob)
    assert bundle.ok and bundle.problems == []
    assert bundle.unread_blocks and not bundle.has_content
    assert bundle.dump.messages[0].data == data and bundle.dump.messages[0].raw == blob


@pytest.mark.parametrize("fmt", [0x01, 0x02, 0x03, 0x04, 0x0F])
def test_parse_unknown_or_unread_numbered_payload_keeps_existing_policy(fmt):
    size = sysex.FORMATS[fmt].data_size if fmt in sysex.FORMATS else 4
    data = b"\x80\xf0\xf7\xff" + bytes(size - 4)
    blob = message(fmt, data)
    bundle = Bundle.from_bytes(blob)
    assert bundle.problems == ([] if fmt != 0x0F else ["unknown format 0x0F"])
    assert bundle.ok == (fmt != 0x0F)
    assert bundle.unread_blocks and not bundle.has_content
    assert bundle.dump.messages[0].data == data and bundle.dump.messages[0].raw == blob
