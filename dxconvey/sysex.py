"""Yamaha SysEx framing, checksum and message classification.

Provenance of the byte-level facts encoded here
-----------------------------------------------
* Yamaha "DX7 MIDI Data Format" (framing, byte count, checksum and the packed
  VMEM layout) -- see ``docs/instrument/dx7ii-sysex-format.md`` for the reference list.
* MK2toMK1 (Boban Spasic), ``units/untDXUtils.pas``: the ``0x7E``
  "universal dump" ``LM  xxxxxx`` identifiers and their data sizes.
* DX7II All-Data dumps written by the instrument: the framing, the declared size and
  the checksum of their messages were validated.

Nothing here writes or interprets synth parameters; it only tells you *what a
file contains*, message by message.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .text import plural

SOX = 0xF0  # start of exclusive
EOX = 0xF7  # end of exclusive
YAMAHA_ID = 0x43

SUBSTATUS_DUMP = 0  # F0 43 0n ... : bulk/bank dump
SUBSTATUS_CHANGE = 1  # F0 43 1n ... : parameter change / direct data change
SUBSTATUS_REQUEST = 2  # F0 43 2n ... : dump request (no payload, no checksum)

HEADER_LEN = 6  # F0 43 ss ff msb lsb
TAIL_LEN = 2  # checksum F7


def checksum(data: bytes) -> int:
    """Yamaha checksum: masked two's complement of the sum of the data bytes."""
    return (-sum(data)) & 0x7F


@dataclass(frozen=True)
class FormatSpec:
    """Meaning of the ``f`` byte of a dump message (F0 43 0n f msb lsb ...)."""

    code: int
    abbr: str
    title: str
    data_size: Optional[int]  # expected number of data bytes, None = variable
    family: str  # dx7 | dx7ii | tx7 | fm4op | universal
    source: str = "yamaha"  # where the identification comes from


FORMATS: dict[int, FormatSpec] = {
    # Sizes of the TX7 formats are from its owner's manual, MIDI data format §2-5-1:
    # "94 bytes of function data sent" for 1 performance and "4096 bytes of data
    # sent" for 64, "listed in order for the 64 performances in units of 64 bytes"
    # with the note that "the TX7 uses the first 32 performance groups".  The two
    # are *not* the DX7II's PCED/PMEM, which travel as universal dumps
    # (LM  8973PE / LM  8973PM) and have sizes of their own.
    0x00: FormatSpec(0x00, "VCED", "DX7 single voice (edit buffer)", 155, "dx7"),
    0x01: FormatSpec(
        0x01,
        "PERF1",
        "TX7/TX816 performance (edit buffer)",
        94,
        "tx7",
        "tx7-manual",
    ),
    0x02: FormatSpec(
        0x02,
        "PERF64",
        "TX7/TX816 performance bank (64 records, the first 32 used)",
        4096,
        "tx7",
        "tx7-manual",
    ),
    0x03: FormatSpec(
        0x03, "VCED4", "4-operator single voice (edit buffer)", 93, "fm4op", "mk2tomk1"
    ),
    # The 4-operator family's additional voice data does not have a format number:
    # it travels as a universal dump (LM  8976AE, LM  8023AE, LM  8073AE).  `0x04`
    # is the packed 32-voice bank of the same machines, not a supplement.
    0x04: FormatSpec(
        0x04, "VMEM4", "4-operator voice bank (32 voices)", 4096, "fm4op", "mk2tomk1"
    ),
    0x05: FormatSpec(
        0x05,
        "ACED",
        "DX7II single voice supplement (edit buffer)",
        49,
        "dx7ii",
        "mk2tomk1",
    ),
    0x06: FormatSpec(0x06, "AMEM", "DX7II voice bank supplement", 1120, "dx7ii"),
    0x09: FormatSpec(0x09, "VMEM", "DX7 voice bank (32 voices)", 4096, "dx7"),
    0x7E: FormatSpec(
        0x7E, "UNIV", "Yamaha universal dump (LM identifier)", None, "universal"
    ),
}

# The 0x7E message carries a 10-byte ASCII identifier as its first data bytes.
# Sizes come from the comment block of MK2toMK1 units/untDXUtils.pas.
LM_SIGNATURES: dict[bytes, tuple[str, str, int]] = {
    b"LM  8973PE": ("PCED", "DX7II performance (edit buffer)", 61),
    b"LM  8973PM": ("PMEM", "DX7II performance bank (32 performances)", 1642),
    b"LM  8973S_": ("SYS", "DX7II system setup", 112),
    # The five universal blocks of a DX7II carry the names the MIDI appendix gives
    # them, and no second set: §2 of `docs/instrument/sysex-files.md` and the figures
    # of `instrument memory` print these, so `Message.abbr` cannot print another
    b"LM  MCRYE_": ("MTE", "Micro tuning edit buffer", 266),
    b"LM  MCRYM0": ("MTMEM", "Micro tuning memory 0", 266),
    b"LM  MCRYM1": ("MTMEM", "Micro tuning memory 1", 266),
    b"LM  MCRYC_": ("MTC", "Micro tuning in cartridge", 266),
    b"LM  FKSYE_": ("FKSE", "Fractional scaling edit buffer", 502),
    b"LM  FKSYC_": ("FKSC", "Fractional scaling in cartridge", 502),
    b"LM  8952PM": ("PMEM802", "TX802 performance", 171),
    b"LM  8976AE": ("ACED", "TX81Z additional voice data", 33),
    b"LM  8023AE": ("ACED2", "DX11 additional voice data", 20),
    b"LM  8073AE": ("ACED3", "V50 additional voice data", 30),
    b"LM  8976PE": ("PCED", "DX11 performance (edit buffer)", 120),
    b"LM  8073PE": ("PCED2", "V50 performance (edit buffer)", 43),
    b"LM  8976PM": ("PMEM", "DX11 performance bank", 2442),
    b"LM  8073PM": ("PMEM2", "V50 performance bank", 810),
}

_BINARY_MEMORY_NAMES = {
    b"LM  MCRYM" + bytes([number]): b"LM  MCRYM%d" % number for number in (0, 1)
}

#: The signatures of the *other* machines of the family: this package recognises
#: them and does not read them.  A file made of these blocks is not a DX7II file,
#: and the inventory says so by name instead of reporting on blocks it never read.
UNREAD_MACHINES: dict[bytes, str] = {
    b"LM  8952PM": "TX802",
    b"LM  8976AE": "TX81Z",
    b"LM  8023AE": "DX11",
    b"LM  8073AE": "V50",
    b"LM  8976PE": "DX11",
    b"LM  8073PE": "V50",
    b"LM  8976PM": "DX11",
    b"LM  8073PM": "V50",
}

#: ``signature -> "TX802 · TX802 performance"``: the machine and the block, built
#: from the table above so that the two cannot diverge.
UNREAD_SIGNATURES: dict[bytes, str] = {
    signature: f"{machine} · {LM_SIGNATURES[signature][1]}"
    for signature, machine in UNREAD_MACHINES.items()
}

#: The ``FORMATS`` families this package recognises and does not read: the TX7's two
#: performance formats and the four-operator machines' voice formats
#: (``docs/instrument/sysex-files.md`` §4, class D).  The other families are read:
#: ``dx7`` and ``dx7ii`` by ``dx7.py``, and ``universal`` by its ``LM`` identifier.
UNREAD_FAMILIES = ("tx7", "fm4op")

#: The two universal dumps that carry fractional key scaling.  Each record is 246
#: bytes (``dx7.FKS_SIZE``, the DX7s Owner's Manual MIDI DATA FORMAT *5-8*), and
#: the declared 502 bytes are the 10-byte ``LM`` signature plus two of them: the
#: edit buffer holds the two voices of the performance being played.
FKS_SIGNATURES = (b"LM  FKSYE_", b"LM  FKSYC_")

#: Ordinary bulk payloads documented as seven-bit in
#: ``docs/instrument/sysex-files.md`` §1.1/§2. Universal policy is keyed by the
#: exact identifier, not 0x7E alone: FKS carries 0-255 levels and signed offsets
#: (``dx7.Fks``), while unknown and recognised-unread formats remain unvalidated.
SEVEN_BIT_FORMATS = (0x00, 0x05, 0x06, 0x09)
SEVEN_BIT_LM_SIGNATURES = (
    b"LM  8973PE", b"LM  8973PM", b"LM  8973S_",
    b"LM  MCRYE_", b"LM  MCRYM0", b"LM  MCRYM1", b"LM  MCRYC_",
)

#: The instrument-level blocks of a DX7II that have no voice or performance bank,
#: grouped as the report prints them.  Class C of the file taxonomy
#: (``docs/instrument/sysex-files.md`` §4): no voice at all, but not no content.
INSTRUMENT_DATA_GROUPS = (
    (
        "micro tuning",
        (b"LM  MCRYE_", b"LM  MCRYM0", b"LM  MCRYM1", b"LM  MCRYC_"),
    ),
    ("fractional key scaling", FKS_SIGNATURES),
    ("system set-up", (b"LM  8973S_",)),
)


@dataclass
class Message:
    """One F0...F7 message of a dump, validated as far as possible."""

    offset: int
    raw: bytes
    substatus: int
    channel: int
    problems: list[str] = field(default_factory=list)

    # dump messages only
    format: Optional[int] = None
    declared_size: Optional[int] = None
    data: bytes = b""
    stored_checksum: Optional[int] = None

    @property
    def _request_prefix(self) -> int:
        """Bytes before the ``LM`` name of a request: ``ff``, or ``ff msb lsb``."""
        return 1 if len(self.data) == 1 or self.data[1:3] == b"LM" else 3

    # --- helpers ---------------------------------------------------------
    @property
    def length(self) -> int:
        return len(self.raw)

    @property
    def is_dump(self) -> bool:
        return self.substatus == SUBSTATUS_DUMP

    @property
    def is_request(self) -> bool:
        """True for a dump request: ``F0 43 2n ff [LM  xxxxxx] F7``.

        Yamaha's DX7II booklet (p. 16) gives no byte count; a variant with
        ``msb lsb`` after ``ff`` is read too.  The message carries no payload and
        no checksum, so ``data`` holds the header bytes and, for a universal
        block, the LM signature.
        """
        return self.substatus == SUBSTATUS_REQUEST

    @property
    def spec(self) -> Optional[FormatSpec]:
        return FORMATS.get(self.format) if self.format is not None else None

    @property
    def lm_signature(self) -> Optional[bytes]:
        """The 10-byte ``LM  xxxxxx`` identifier of a ``0x7E`` message.

        A universal dump opens its payload with it; a universal *request* carries
        the same identifier after ``ff`` (or after ``ff msb lsb``).
        """
        if self.format != 0x7E:
            return None
        start = self._request_prefix if self.is_request else 0
        if len(self.data) < start + 10:
            return None
        name = bytes(self.data[start : start + 10])
        # Yamaha writes the memory number of `MCRYMx` in binary (p. 13); files
        # also carry it as a digit.  Both name the same block.
        return _BINARY_MEMORY_NAMES.get(name, name)

    @property
    def requested_size(self) -> Optional[int]:
        """The data size a request asks for, when it carries ``msb lsb``."""
        if not self.is_request or len(self.data) < 3 or self._request_prefix == 1:
            return None
        return (self.data[1] << 7) | self.data[2]

    @property
    def block_name(self) -> str:
        """Human readable name of the block this message carries or asks for."""
        if self.format == 0x7E:
            lm = self.lm_signature
            if lm is None:
                return "universal dump"
            entry = LM_SIGNATURES.get(lm)
            if entry:
                return f"{entry[1]} [{lm.decode('ascii')}]"
            return f"unknown universal dump [{lm.decode('ascii', 'replace')}]"
        spec = self.spec
        if spec:
            return spec.title
        if self.format is None:
            # Too short to name the block: the problem is already on the message.
            return "unidentified block"
        return f"unknown dump format 0x{self.format:02X}"

    @property
    def abbr(self) -> str:
        """Short name of the message content, e.g. ``VMEM`` or ``PMEM``."""
        if self.is_request:
            return "DUMP-REQ"
        if self.substatus == SUBSTATUS_CHANGE:
            return "DATA-CHG"
        if not self.is_dump:
            return "?"
        lm = self.lm_signature
        if lm is not None:
            entry = LM_SIGNATURES.get(lm)
            return entry[0] if entry else "UNIV?"
        spec = self.spec
        if spec:
            return spec.abbr
        return f"0x{self.format:02X}" if self.format is not None else "?"

    @property
    def title(self) -> str:
        """Human readable description of the message content."""
        if self.is_request:
            size = self.requested_size
            asked = f", {size:,} data bytes" if size else ""
            return f"dump request: {self.block_name}{asked}"
        if self.substatus == SUBSTATUS_CHANGE:
            payload = " ".join(f"0x{b:02X}" for b in self.data)
            return f"parameter change / direct data change: {payload}"
        if not self.is_dump:
            return (
                f"unsupported Yamaha substatus 0x{self.substatus:X} "
                f"(status 0x{self.raw[2]:02X})"
            )
        return self.block_name

    @property
    def expected_size(self) -> Optional[int]:
        """Data size declared by the spec (None if variable/unknown)."""
        if not self.is_dump:
            return None
        lm = self.lm_signature
        if lm is not None:
            entry = LM_SIGNATURES.get(lm)
            return entry[2] if entry else None
        spec = self.spec
        return spec.data_size if spec else None

    @property
    def records(self) -> Optional[int]:
        """Number of records in a bank message (32 for VMEM/AMEM/PMEM)."""
        expected = self.expected_size
        if expected is None:
            return None
        lm = self.lm_signature
        if lm == b"LM  8973PM":
            return 32
        return None

    @property
    def size_ok(self) -> bool:
        return self.declared_size is None or self.declared_size == len(self.data)

    @property
    def checksum_ok(self) -> Optional[bool]:
        if self.stored_checksum is None:
            return None  # parameter change messages carry no checksum
        return checksum(self.data) == self.stored_checksum

    @property
    def ok(self) -> bool:
        return (
            not self.problems
            and self.size_ok
            and self.checksum_ok is not False
            and (self.expected_size is None or self.expected_size == len(self.data))
        )


@dataclass
class Dump:
    """A parsed stream of SysEx messages (one file, or one pasted stream)."""

    blob: bytes
    messages: list[Message] = field(default_factory=list)
    junk: list[tuple[int, int]] = field(default_factory=list)  # (offset, length)
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems and not self.junk and all(m.ok for m in self.messages)

    def messages_of(self, abbr: str) -> list[Message]:
        return [m for m in self.messages if m.abbr == abbr]

    @property
    def bank_messages(self) -> list[Message]:
        """Messages that carry bank content (VMEM/AMEM/PMEM)."""
        return [m for m in self.messages if m.abbr in ("VMEM", "AMEM", "PMEM")]


def _parse_dump_message(offset: int, raw: bytes) -> Message:
    if len(raw) < 4:  # F0, manufacturer, substatus/channel, F7
        return Message(
            offset=offset, raw=raw, substatus=SUBSTATUS_DUMP, channel=0,
            problems=["dump message too short"],
        )
    stat = raw[2] >> 4
    chan = raw[2] & 0x0F
    msg = Message(offset=offset, raw=raw, substatus=stat, channel=chan)

    if stat not in (SUBSTATUS_DUMP, SUBSTATUS_CHANGE, SUBSTATUS_REQUEST):
        msg.data = raw[3:-1]
        msg.problems.append(msg.title)
        return msg

    if stat == SUBSTATUS_REQUEST:
        # F0 43 2n ff [LM  xxxxxx] F7, or with `msb lsb` after `ff`: a declared
        # size is the size *asked for*, so it takes no part in the framing checks.
        if len(raw) != 5 and len(raw) < HEADER_LEN + 1:
            msg.problems.append("dump request too short")
            msg.data = raw[3:-1]
            return msg
        msg.format = raw[3]
        msg.data = raw[3:-1]
        if msg.format not in FORMATS:
            msg.problems.append(f"unknown format 0x{msg.format:02X}")
        if msg.format == 0x7E and msg.lm_signature is None:
            msg.problems.append("universal dump request without an LM identifier")
        return msg

    if stat == SUBSTATUS_CHANGE:
        # F0 43 1n gg pp dd F7 : no byte count, no checksum
        msg.data = raw[3:-1]
        if len(msg.data) != 3:
            msg.problems.append(
                f"parameter change with {len(msg.data)} payload bytes (expected 3)"
            )
        return msg

    if len(raw) < HEADER_LEN + TAIL_LEN:
        msg.problems.append("dump message too short")
        msg.data = raw[3:-1]
        return msg

    msg.format = raw[3]
    msg.declared_size = (raw[4] << 7) | raw[5]
    msg.data = raw[HEADER_LEN:-TAIL_LEN]
    msg.stored_checksum = raw[-2]

    if msg.format not in FORMATS:
        msg.problems.append(f"unknown format 0x{msg.format:02X}")
    if msg.format == 0x7E and msg.lm_signature is None:
        msg.problems.append("universal dump without an LM identifier")
    if not msg.size_ok:
        msg.problems.append(
            f"declared size {msg.declared_size} != actual data {len(msg.data)}"
        )
    if msg.checksum_ok is False:
        msg.problems.append(
            f"checksum 0x{msg.stored_checksum:02X} != "
            f"0x{checksum(msg.data):02X} (calculated)"
        )
    expected = msg.expected_size
    if expected is not None and expected != len(msg.data):
        msg.problems.append(f"data size {len(msg.data)} != expected {expected}")
    if msg.format in SEVEN_BIT_FORMATS or msg.lm_signature in SEVEN_BIT_LM_SIGNATURES:
        for index, value in enumerate(msg.data):
            if value > 0x7F:
                # Keep the bytes inspectable, but bound diagnostics to the first error.
                msg.problems.append(
                    f"non-seven-bit payload byte 0x{value:02X} at data offset {index} "
                    f"(file offset {offset + HEADER_LEN + index})"
                )
                break
    return msg


def _repeat_groups(blob: bytes, start: int) -> list[tuple[int, int]]:
    """The groups of a universal bulk dump that repeats them in one frame.

    Yamaha (DX7II booklet pp. 12-13) repeats byte count to checksum, with one
    header and one ``F7``: micro tuning memories and cartridges, fractional
    scaling cartridges.  Returns each group's ``(first, past-checksum)`` offsets,
    or nothing unless at least two whole groups end exactly on ``F7``.  Counts are
    followed, because fractional scaling data may itself contain ``0xF7``.
    """
    if blob[start + 1 : start + 2] != bytes([YAMAHA_ID]) or blob[start + 3 : start + 4] != b"\x7e":
        return []
    if blob[start + 2] >> 4 != SUBSTATUS_DUMP:
        return []
    groups: list[tuple[int, int]] = []
    pos = start + 4
    while blob[pos + 2 : pos + 6] == b"LM  ":
        high, low = blob[pos], blob[pos + 1]
        if high > 0x7F or low > 0x7F:
            return []
        past = pos + 2 + ((high << 7) | low) + 1
        if past >= len(blob):
            return []
        groups.append((pos, past))
        if blob[past] == EOX:
            return groups if len(groups) > 1 else []
        pos = past
    return []


def _parse_groups(blob: bytes, start: int, groups: list[tuple[int, int]]) -> list[Message]:
    """One :class:`Message` per group, each holding its own slice of the file."""
    head = blob[start : start + 4]
    messages = []
    for index, (first, past) in enumerate(groups):
        single = head + blob[first:past] + bytes([EOX])
        offset = start if index == 0 else first
        msg = _parse_dump_message(offset, single)
        end = past + 1 if index == len(groups) - 1 else past
        msg.raw = blob[offset:end]
        messages.append(msg)
    return messages


def parse(blob: bytes) -> Dump:
    """Split ``blob``, validating framing, sizes, checksums and ordinary payload bytes.

    Truncated dumps are handled defensively: when the declared byte count says a
    message is longer than the first EOX found, the EOX at the declared position
    is preferred (a data byte inside the payload may legitimately be 0xF7).
    """
    dump = Dump(blob=blob)
    i = 0
    n = len(blob)
    while i < n:
        if blob[i] != SOX:
            start = i
            while i < n and blob[i] != SOX:
                i += 1
            dump.junk.append((start, i - start))
            dump.problems.append(
                f"{plural(i - start, 'non-SysEx byte')} at offset {start} "
                f"(not a DX7/DX7II dump file?)"
            )
            continue

        groups = _repeat_groups(blob, i)
        if groups:
            dump.messages.extend(_parse_groups(blob, i, groups))
            i = groups[-1][1] + 1
            continue

        eox = blob.find(bytes([EOX]), i + 1)
        if eox == -1:
            dump.problems.append(f"unterminated SysEx message at offset {i}")
            break
        end = eox  # inclusive index of F7

        # Recover from a 0xF7 inside the payload: trust the declared byte count.
        if i + 6 <= eox and blob[i + 1] == YAMAHA_ID:
            stat = blob[i + 2] >> 4
            if stat == SUBSTATUS_DUMP:
                declared = (blob[i + 4] << 7) | blob[i + 5]
                # header(6) + declared data bytes + checksum, then F7
                want = i + HEADER_LEN + declared + 1
                if want != eox and want < n and blob[want] == EOX:
                    end = want

        raw = blob[i : end + 1]
        if raw[1] != YAMAHA_ID:
            dump.problems.append(
                f"message at offset {i} is not Yamaha (ID 0x{raw[1]:02X})"
            )
        dump.messages.append(_parse_dump_message(i, raw))
        i = end + 1
    return dump
