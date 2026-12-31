"""Synthetic SysEx fixtures shared by the test modules: no dump is needed."""

from __future__ import annotations

from dxconvey import dx7, sysex


def message(fmt: int, data: bytes) -> bytes:
    """Build a standard bulk fixture, expanding packed supplement test data."""
    if fmt == 5 and len(data) == dx7.SUPPLEMENT_SIZE:
        data = dx7.unpack_aced(data)
    size = bytes([(len(data) >> 7) & 0x7F, len(data) & 0x7F])
    return (
        bytes([0xF0, 0x43, 0x00, fmt])
        + size
        + data
        + bytes([sysex.checksum(data), 0xF7])
    )


def universal_block(signature: bytes, payload_size: int) -> bytes:
    """One universal dump whose payload starts with its 10-byte ``LM`` name."""
    return message(0x7E, signature + bytes(payload_size - len(signature)))


def write(tmp_path, name: str, blob: bytes):
    path = tmp_path / name
    path.write_bytes(blob)
    return path


def voice_bank(names: list[str]) -> bytes:
    """A DX7 voice bank, with the names asked for in the first slots."""
    records = []
    for index in range(32):
        record = bytearray(dx7.INIT_VOICE)
        name = names[index] if index < len(names) else "INIT VOICE"
        record[118:128] = name.encode("ascii").ljust(10, b" ")[:10]
        records.append(bytes(record))
    return message(0x09, b"".join(records))


def voice_supplement() -> bytes:
    """One 49-byte ACED edit buffer, built from packed field test data."""
    record = bytearray(35)
    record[0] = 0x3F   # every fractional key scaling flag on
    record[34] = 0x08  # foot controller 1 used as CS1
    return message(0x05, bytes(record))


def performance_bank(name: str = "ONLY PERFORMANCE") -> bytes:
    """A performance bank with one programmed dual and 31 empty slots."""
    first = bytearray(dx7.INIT_PERFORMANCE)
    first[0] = 1  # dual
    first[1] = 0  # voice A, slot 1
    first[2] = 1  # voice B, slot 2
    first[31:51] = name.encode("ascii").ljust(20, b" ")[:20]
    return message(
        0x7E,
        dx7.PERFORMANCE_BANK_SIGNATURE
        + bytes(first)
        + dx7.INIT_PERFORMANCE * 31,
    )


def performance_edit_buffer(name: str = "ONLY PERFORMANCE") -> bytes:
    """One performance in the edit buffer: `PCED`, 51 bytes of record + its name."""
    record = bytearray(dx7.INIT_PERFORMANCE)
    record[0] = 1  # dual
    record[1] = 0  # voice A, slot 1
    record[2] = 1  # voice B, slot 2
    record[31:51] = name.encode("ascii").ljust(20, b" ")[:20]
    return message(0x7E, dx7.PERFORMANCE_EDIT_SIGNATURE + bytes(record))


def performance(**fields) -> bytes:
    """One 51-byte performance record: mode, two voices, and a name."""
    record = bytearray(51)
    record[0] = fields.get("mode", 1)  # 0 single, 1 dual, 2 split
    record[1] = fields.get("voice_a", 0)
    record[2] = fields.get("voice_b", 1)
    record[3] = fields.get("tuning_table", 0)
    record[4] = fields.get("tuning_key", 0)
    record[5] = fields.get("tuning_switch", 0)
    record[6] = fields.get("detune", 3)
    record[7] = fields.get("split", 60)
    record[13] = fields.get("shift_a", 24)
    record[14] = fields.get("shift_b", 24)
    record[15] = fields.get("balance", 56)
    record[31:51] = fields.get("name", b"Dual One").ljust(20, b" ")[:20]
    return bytes(record)


def performance_source(tmp_path, first: bytes | None = None, name: str = "perf.syx"):
    """One DX7 bank and 32 performances, the first one as asked."""
    performances = (first or performance()) + dx7.INIT_PERFORMANCE * 31
    path = tmp_path / name
    path.write_bytes(
        message(9, dx7.INIT_VOICE * 32)
        + message(0x7E, dx7.PERFORMANCE_BANK_SIGNATURE + performances)
    )
    return path


def change_stream(folder) -> bytes:
    """The parameter change files of one export, in block order, as one stream."""
    files = sorted(folder.glob("block-*.syx"))
    assert files, folder
    assert all(p.stat().st_size == 14 * 7 for p in files), "one setting a file"
    return b"".join(p.read_bytes() for p in files)
