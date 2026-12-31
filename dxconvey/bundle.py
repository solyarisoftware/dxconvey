"""Assembly layer: what a DX7II dump file contains, and how the banks relate.

A "DX7II All-Data dump" (the full dump the synth/editor writes to disk) holds,
for the whole instrument:

* two DX7 voice banks   (``0x09`` / ``VMEM``, 32 voices x 128 bytes each),
* two voice supplements (``0x06`` / ``AMEM``, 32 records x 35 bytes each),
* one performance bank  (``0x7E`` / ``LM  8973PM``, 32 records x 51 bytes).

Voice slot *n* of bank *A* is the DX7II voice *n*; the supplement record with
the same index carries the extra DX7II parameters of that voice. Performances
address voices by a 0-based number over the whole 64-voice memory, which is why
the printed numbers are 1..64.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from . import dx7, sysex

#: The signatures of the four micro tuning messages: the edit buffer, memory 0,
#: memory 1 and the cartridge.
_MICRO_TUNING_SIGNATURES = frozenset(sysex.INSTRUMENT_DATA_GROUPS[0][1])

from .text import plural


@dataclass
class SupplementBank:
    """An ``0x06`` / AMEM bank: 32 supplement records (35 bytes each)."""

    number: int  # 1-based, in file order
    message: sysex.Message
    supplements: list[dx7.Supplement]


@dataclass
class VoiceBank:
    """An ``0x09`` / VMEM bank: 32 DX7 voices (128 bytes each)."""

    number: int  # 1-based, in file order
    message: sysex.Message
    voices: list[dx7.Voice]
    supplement: Optional[SupplementBank] = None

    @property
    def first_slot(self) -> int:
        return (self.number - 1) * 32 + 1

    @property
    def last_slot(self) -> int:
        return self.number * 32

    def slot_range(self) -> str:
        return f"{self.first_slot}-{self.last_slot}"

    @property
    def last_position(self) -> int:
        """How many voices a reader of *this file* finds, i.e. the last position."""
        return len(self.voices)

    @property
    def position_range(self) -> str:
        """Voice positions inside this bank, 1-based: what Dexed and a DX7 address.

        A DX7 bank carries no slot numbers of its own: the position inside the
        file is the only coordinate a reader has, and it restarts at 1 in every
        bank. ``slot_range()`` holds the DX7II provenance instead, which only
        means something in the source dump.
        """
        return f"1-{self.last_position}"

    @property
    def label(self) -> str:
        """Yamaha's own name for this bank: the range of voices it holds.

        The DX7II panel carries a ``1~32/33~64`` button, and the manual lists the
        internal voices as one run of 1..64.  ``A``/``B`` on this instrument are
        *Voice A* and *Voice B* of a dual/split performance, not banks; ``A``/``B``
        as a bank name is the DX7 mark I convention (A1-A16 / B1-B16), which a
        DX7II does not use.  The tilde is the glyph printed on the button.
        """
        return f"{self.first_slot}~{self.last_slot}"


@dataclass
class PerformanceBank:
    """A ``0x7E`` / ``LM  8973PM`` bank: 32 performance records (51 bytes each)."""

    number: int
    message: sysex.Message
    performances: list[dx7.Performance]


@dataclass
class PerformanceDump:
    """One ``0x7E`` / ``LM  8973PE`` message: a performance of its own, the edit buffer.

    This is class C of `docs/instrument/sysex-files.md` §4 as far as a *performance* is
    concerned: the 51-byte record a bank holds 32 times, sent alone.  The record is the
    same one — ``dx7.decode_performance`` reads both — and the performance has no slot
    number, because the file says what it *is*, not where it lives
    (`dx7.Performance.standalone`).
    """

    number: int
    message: sysex.Message
    performance: dx7.Performance


@dataclass
class VoiceDump:
    """One ``0x00`` / ``VCED`` message: a voice of its own, without a bank.

    This is class A of `docs/instrument/sysex-files.md` §4, the *voice dump*: what a DX7 and
    a DX7II send when one voice is asked for, and the shape a single voice is
    published in.  The file says what the voice *is*, not where it lives, so the
    voice has no bank and no slot number (`dx7.Voice.standalone`).

    The DX7II sends the 49 expanded supplementary bytes of the voice as an ``0x05``
    ``ACED`` message.  The two travel beside each other and the pair is joined by
    **type, not by order**: the sources disagree on which one comes first — the
    TX81Z report says VCED then ACED, DXConvert's format list writes ``ACED+VCED``,
    and the bank level analogue in DX7II dumps is ``AMEM`` before ``VMEM``.
    """

    number: int  # 1-based, in file order
    message: sysex.Message
    voice: dx7.Voice
    supplement: Optional[dx7.Supplement] = None
    supplement_message: Optional[sysex.Message] = None


@dataclass
class Bundle:
    """One parsed dump file: messages plus the banks they add up to."""

    path: Path
    blob: bytes = b""
    dump: sysex.Dump = field(default_factory=sysex.Dump)
    voice_banks: list[VoiceBank] = field(default_factory=list)
    supplement_banks: list[SupplementBank] = field(default_factory=list)
    performance_banks: list[PerformanceBank] = field(default_factory=list)
    performance_dumps: list[PerformanceDump] = field(default_factory=list)
    voice_dumps: list[VoiceDump] = field(default_factory=list)
    standalone_supplements: list[dx7.Supplement] = field(default_factory=list)

    # --- construction ---------------------------------------------------
    @classmethod
    def from_bytes(cls, blob: bytes, path: Path | str = "<memory>") -> "Bundle":
        bundle = cls(path=Path(path), blob=blob, dump=sysex.parse(blob))
        bundle._assemble()
        return bundle

    @classmethod
    def from_file(cls, path: Path | str) -> "Bundle":
        path = Path(path)
        return cls.from_bytes(path.read_bytes(), path)

    def _assemble(self) -> None:
        pending_supplement: Optional[SupplementBank] = None
        pending_aced: Optional[tuple[dx7.Supplement, sysex.Message]] = None
        for message in self.dump.messages:
            # A block of another machine, or a payload whose length is not the one
            # its format declares, is not decoded: the reader that would decode it
            # raises, and a malformed file is a report, never a traceback.  The
            # problem itself is recorded by the parser, which is where the sizes
            # are checked; a wrong checksum is not a reason to skip (the contents
            # are still readable, and the report marks the message).
            if self._unread_name(message) is not None:
                continue
            expected = message.expected_size
            if expected is not None and expected != len(message.data):
                continue
            abbr = message.abbr
            if abbr == "AMEM":
                bank = SupplementBank(
                    number=len(self.supplement_banks) + 1,
                    message=message,
                    supplements=dx7.decode_supplement_bank(
                        message.data, len(self.supplement_banks)
                    ),
                )
                self.supplement_banks.append(bank)
                # attach to a voice bank that has no supplement yet, else keep
                # it pending for the next VMEM message (usual file order).
                unattached = [b for b in self.voice_banks if b.supplement is None]
                if unattached:
                    unattached[-1].supplement = bank
                else:
                    pending_supplement = bank
            elif abbr == "VMEM":
                bank = VoiceBank(
                    number=len(self.voice_banks) + 1,
                    message=message,
                    voices=dx7.decode_voice_bank(message.data, len(self.voice_banks)),
                )
                if pending_supplement is not None:
                    bank.supplement = pending_supplement
                    pending_supplement = None
                self.voice_banks.append(bank)
            elif abbr == "VCED":
                dump = VoiceDump(
                    number=len(self.voice_dumps) + 1,
                    message=message,
                    voice=dx7.decode_vced(message.data, len(self.voice_dumps)),
                )
                # By type, not by order: an ACED that arrived first waits here.
                if pending_aced is not None:
                    dump.supplement, dump.supplement_message = pending_aced
                    pending_aced = None
                self.voice_dumps.append(dump)
            elif abbr == "ACED":
                supplement = dx7.decode_aced(
                    message.data, len(self.standalone_supplements)
                )
                self.standalone_supplements.append(supplement)
                unattached = [d for d in self.voice_dumps if d.supplement is None]
                if unattached:
                    unattached[-1].supplement = supplement
                    unattached[-1].supplement_message = message
                else:
                    pending_aced = (supplement, message)
            elif abbr == "PMEM" and message.lm_signature == dx7.PERFORMANCE_BANK_SIGNATURE:
                self.performance_banks.append(
                    PerformanceBank(
                        number=len(self.performance_banks) + 1,
                        message=message,
                        performances=dx7.decode_performance_bank(message.data),
                    )
                )
            elif (abbr == "PCED"
                  and message.lm_signature == dx7.PERFORMANCE_EDIT_SIGNATURE):
                # the performance the instrument is playing, alone: the same record a
                # bank holds 32 times, and no slot number
                self.performance_dumps.append(
                    PerformanceDump(
                        number=len(self.performance_dumps) + 1,
                        message=message,
                        performance=dx7.decode_performance(
                            message.data[len(dx7.PERFORMANCE_EDIT_SIGNATURE):],
                            len(self.performance_dumps),
                            standalone=True,
                        ),
                    )
                )

    # --- basic accessors ------------------------------------------------
    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.blob).hexdigest()

    @property
    def size(self) -> int:
        return len(self.blob)

    @property
    def ok(self) -> bool:
        return self.dump.ok

    @property
    def problems(self) -> list[str]:
        """What is wrong with this file, in file order: the dump, then each message.

        The parser records a problem where it meets it: a truncated message is the
        dump's, a checksum that does not match is the message's.  `show` prints them
        one by one in its report; a verb that writes files refuses with the first,
        because a sentence is not a log — but the sentence has to carry it, or the
        reader is told the file is "malformed" and never told how.
        """
        found = list(self.dump.problems)
        for message in self.dump.messages:
            found.extend(message.problems)
        return found

    @property
    def voices(self) -> list[dx7.Voice]:
        return [v for bank in self.voice_banks for v in bank.voices] + [
            dump.voice for dump in self.voice_dumps
        ]

    @property
    def paired_amem_banks(self) -> list[SupplementBank]:
        """Only AMEM banks actually attached to a VMEM, in voice-bank order."""
        return [bank.supplement for bank in self.voice_banks if bank.supplement is not None]

    @property
    def paired_aced_count(self) -> int:
        """Count actual VCED–ACED associations, not just messages of either type."""
        return sum(dump.supplement is not None for dump in self.voice_dumps)

    @property
    def supplements(self) -> list[dx7.Supplement]:
        """Every *bank* supplement record, in file order (the ``AMEM`` banks)."""
        return [s for bank in self.supplement_banks for s in bank.supplements]

    def supplement_for(self, voice: dx7.Voice) -> Optional[dx7.Supplement]:
        """The supplement of one voice, wherever the file carried it.

        A voice of a bank uses the record at its position in that bank's attached
        ``AMEM``. The attachment is established once, during assembly; AMEM file
        ordinals are not voice-bank coordinates. A voice of a single voice dump
        pairs with the ``ACED`` message beside it: it has no slot number to pair by, so the key is
        its position in the file *and* its bytes — which is what makes this answer
        the same for a voice read from this bundle and for a copy of it read from
        another one.

        ``None`` means the file carries no supplement for this voice, which is not
        the same as "this voice has no DX7II parameters": it means the file cannot
        say — the case `Supplement.portability()` reports as an absent supplement.
        """
        if voice.standalone:
            for dump in self.voice_dumps:
                if dump.voice.index == voice.index and dump.voice.raw == voice.raw:
                    return dump.supplement
        return self.supplement_at(voice.global_slot)

    @property
    def performances(self) -> list[dx7.Performance]:
        """Every performance the file holds: the banks, then the edit buffer.

        A ``PCED`` is read as the 51-byte record of a bank and keeps its distance: it is
        ``standalone``, so no sheet prints a slot number it does not have.
        """
        return [p for bank in self.performance_banks for p in bank.performances] + [
            dump.performance for dump in self.performance_dumps
        ]

    def voice_at(self, slot: int) -> Optional[dx7.Voice]:
        """Voice by 1-based global slot number (1..64)."""
        for voice in self.voices:
            if voice.global_slot == slot:
                return voice
        return None

    def supplement_at(self, slot: int) -> Optional[dx7.Supplement]:
        """Supplement attached to a bank voice's 1-based global slot, if present."""
        for bank in self.voice_banks:
            if bank.first_slot <= slot <= bank.last_slot:
                if bank.supplement is not None:
                    return bank.supplement.supplements[slot - bank.first_slot]
                return None
        return None

    def voice_key(self, voice: dx7.Voice) -> tuple[bytes, bytes]:
        """Content identity of a voice slot: DX7 half plus DX7II supplement."""
        supplement = self.supplement_for(voice)
        return (voice.raw, supplement.content_bytes if supplement else b"")

    @property
    def fks_records(self) -> list[dx7.Fks]:
        """The fractional key scaling records this dump carries, in file order.

        The universal FKS message holds 502 declared bytes: the 10-byte ``LM  FKS..``
        identifier and two 246-byte records (``dx7.FKS_SIZE``).  A dump without one of
        those messages has no fractional scaling data at all, which is why the sheets
        can only name the operators a voice scales, never draw the curve.
        """
        records: list[dx7.Fks] = []
        for message in self.dump.messages:
            if not message.is_dump or message.lm_signature not in sysex.FKS_SIGNATURES:
                continue
            body = message.data[len(message.lm_signature) :]
            for start in range(0, len(body) - dx7.FKS_SIZE + 1, dx7.FKS_SIZE):
                records.append(
                    dx7.decode_fks(body[start : start + dx7.FKS_SIZE], len(records))
                )
        return records

    def fks_for(self, slot: int, part: Optional[int] = None) -> Optional[dx7.Fks]:
        """The fractional scaling of a voice, when this dump carries it.

        Two layouts are possible and both are read: an FKS cartridge dump holds
        one record per voice of the 64 (*"64 Fractional Scalings, which are tied
        to the 64 Voices"*), so the slot picks it; a two-record dump is the edit
        buffer, and then ``part`` 0 or 1 picks the first or the second record,
        which is what voice A and voice B of a performance are.  ``None`` when
        this dump says nothing about this voice.  See
        ``docs/tool/performance-display.md`` §7.
        """
        records = self.fks_records
        if part in (0, 1) and len(records) == 2:
            return records[part]
        if len(records) >= 64 and 1 <= slot <= min(64, len(records)):
            return records[slot - 1]
        return None

    def is_factory_slot(self, voice: dx7.Voice) -> bool:
        """True when a slot still holds the factory voice *and* supplement."""
        if not voice.is_init:
            return False
        supplement = self.supplement_for(voice)
        return supplement is None or supplement.is_init

    @property
    def has_content(self) -> bool:
        """True when the file holds at least one block this package reads.

        A file of another machine of the family — a TX802 performance, a DX11
        voice, a four-operator bank — is well formed and holds nothing for the
        readers of `dx7` and `dx7ii`: `unread_blocks` names the blocks, and the
        commands refuse the file instead of printing a report of zeros.
        """
        return any(
            message.is_dump and self._unread_name(message) is None
            for message in self.dump.messages
        )

    def _unread_name(self, message: sysex.Message) -> Optional[str]:
        """The name of the block, when this message is one the package does not read."""
        if not message.is_dump or message.format is None:
            return None
        signature = message.lm_signature
        if signature is not None:
            named = sysex.UNREAD_SIGNATURES.get(signature)
            if named:
                return f"{named} [{signature.decode('ascii')}]"
            if signature not in sysex.LM_SIGNATURES:
                return f"unknown universal dump [{signature.decode('ascii', 'replace')}]"
            return None
        spec = message.spec
        if spec is None:
            return f"unknown dump format 0x{message.format:02X}"
        if spec.family in sysex.UNREAD_FAMILIES:
            return f"{spec.title} [format 0x{spec.code:02X}]"
        return None

    @property
    def unread_blocks(self) -> list[str]:
        """The blocks this package **recognises and does not read**, by name.

        Two ways of being recognised: an `LM` identifier of another machine (from
        `sysex.UNREAD_SIGNATURES`), or a format number of another family (`tx7`,
        `fm4op`: the four-operator machines, `sysex.FORMATS[...].family`).  The
        list is in file order and has no duplicates; it is empty for a file that is
        DX7 or DX7II only.
        """
        names = [self._unread_name(message) for message in self.dump.messages]
        return list(dict.fromkeys(name for name in names if name))

    def unread_sentence(self, consequence: str = "") -> str:
        """What this file is, when every block in it belongs to another machine.

        One sentence for every verb that refuses such a file: `show` stops and names what
        it holds, `convert` stops and adds what that means for the verb it was asked
        (`", so there is nothing to convert"`).  The words live here, beside the table
        they come from, because two renderings of one fact drift: without this sentence
        `convert` could call a four-operator voice bank *"no VMEM voice bank"* while
        `show` names the machine.
        """
        return (
            f"{self.path.name} holds "
            + ", ".join(self.unread_blocks)
            + f": this tool does not read it{consequence}"
            " (docs/instrument/sysex-files.md §4, class D)"
        )

    @property
    def classification(self) -> str:
        """Short name of what this file is, based on the blocks it contains.

        The name is a statement about the *file* and only about the file: the same
        structure comes out of two different instruments (§3 of
        docs/instrument/sysex-files.md), so it never claims which one wrote it.  A file that
        also holds single voices is not a bank dump of any kind: it is partial,
        and ``content_summary`` says of what.

        The names of the readable cases are *structural* — a combination of blocks
        that only one member of the family writes — while a file this tool cannot
        read is named from its ``FORMATS`` family and from its ``LM`` identifier
        (`unread_blocks`), which is where the table has to be read and not
        remembered.
        """
        banks = len(self.voice_banks)
        supplements = len(self.supplement_banks)
        perfs = len(self.performance_banks)
        dumps = len(self.voice_dumps)
        only_banks = not dumps
        if banks == 2 and supplements == 2 and perfs == 1 and only_banks:
            return "DX7II All-Data dump"
        if banks == 1 and supplements == 1 and perfs == 1 and only_banks:
            return "DX7II half bank (one voice bank + supplement + performance bank)"
        if banks and not supplements and not perfs and only_banks:
            # One bank is a cartridge half, and the name already implies its 32
            # voices; more than one is a cartridge written out in DX7 mode (or a
            # repair tool's output), and then the count is the whole point.
            more = f", {banks} banks ({len(self.voices)} voices)" if banks > 1 else ""
            return "DX7 (mk1) voice bank dump" + more
        if dumps and not banks and not perfs and not supplements:
            return "voice dump " + self._voice_dump_blocks()
        if perfs and not banks and not dumps:
            return "DX7II performance bank dump"
        if self.performance_dumps and not banks and not perfs and not dumps:
            # the edit buffer: the record a bank holds 32 times, sent once, with no slot
            # number to say where it lives.  Beside other instrument blocks the
            # file is an instrument dump, and the performance is one of them.
            instrument = self.instrument_blocks
            if instrument or self.standalone_supplements:
                return "DX7II instrument dump: " + ", ".join(
                    instrument + ["performance (edit buffer)"]
                )
            return "DX7II performance (edit buffer) dump"
        if banks or supplements or perfs or dumps or self.standalone_supplements:
            return "partial DX7II dump: " + ", ".join(self.content_summary)
        instrument = self.instrument_blocks
        if instrument:
            if len(instrument) == 1:
                return f"DX7II {instrument[0]} dump"
            return "DX7II instrument dump: " + ", ".join(instrument)
        requests = [message for message in self.dump.messages if message.is_request]
        if requests:
            asked = ", ".join(
                message.title.removeprefix("dump request: ") for message in requests
            )
            return "dump request: " + asked
        if self.unread_blocks:
            # a file of another machine: it is not a DX7II file, and saying *why*
            # is the whole content of this answer (the command also exits non-zero)
            return "not a DX7II file: " + ", ".join(self.unread_blocks)
        return "no DX7/DX7II bank content found"

    @property
    def instrument_blocks(self) -> list[str]:
        """The instrument-level blocks (class C) this file holds, by report name.

        A system set-up, a micro tuning or a fractional key scaling is content,
        although it holds no voice: naming it is what keeps the classification from
        saying *no content* about a file that has some.
        ``docs/instrument/sysex-files.md`` §4 calls this class C; the blocks are named
        one by one, as the manual names them.

        A **performance** of the edit buffer is not one of them: the tool reads the
        ``PCED`` record, so it is a performance like the ones of a bank
        (``performance_dumps``) and not an instrument block beside them.
        """
        return [
            name
            for name, signatures in sysex.INSTRUMENT_DATA_GROUPS
            if any(message.is_dump and message.lm_signature in signatures
                   for message in self.dump.messages)
        ]

    def _voice_dump_blocks(self) -> str:
        """``(1 × VCED + 1 × ACED, 1 voice)``: what a voice dump holds, counted."""
        dumps = len(self.voice_dumps)
        blocks = f"{dumps} × VCED"
        if self.standalone_supplements:
            blocks += f" + {len(self.standalone_supplements)} × ACED"
        voices = f"{dumps} voice" + ("" if dumps == 1 else "s")
        return f"({blocks}, {voices})"

    @property
    def content_summary(self) -> list[str]:
        parts = []

        def many(count: int, singular: str, plural: str | None = None) -> str:
            return f"{count} {singular if count == 1 else (plural or singular + 's')}"

        if self.voice_banks:
            parts.append(
                f"{many(len(self.voice_banks), 'voice bank')} "
                "(VMEM, 32 DX7 voices each)"
            )
        if self.voice_dumps:
            paired = self.paired_aced_count
            parts.append(
                f"{many(len(self.voice_dumps), 'single voice dump')} (VCED"
                + (f", {paired} with its ACED" if paired else "")
                + ")"
            )
            unpaired = len(self.standalone_supplements) - paired
            if unpaired:
                # An ACED with no VCED is counted, and named: it belongs to no
                # voice of this file, and a reader has to know it is there.
                parts.append(
                    f"{unpaired} ACED with no VCED beside it: it supplements no "
                    "voice this file holds"
                )
        elif self.standalone_supplements:
            parts.append(
                f"{plural(len(self.standalone_supplements), 'single voice supplement')} (ACED, "
                "no voice beside it)"
            )
        if self.supplement_banks:
            parts.append(
                f"{many(len(self.supplement_banks), 'voice supplement bank')} "
                "(AMEM, 32 × 35 B)"
            )
        if self.performance_banks:
            parts.append(
                f"{many(len(self.performance_banks), 'performance bank')} "
                "(PMEM, 32 performances each)"
            )
        if self.performance_dumps:
            parts.append(
                f"{many(len(self.performance_dumps), 'single performance')} "
                "(PCED, the edit buffer)"
            )
        # the parameter changes are one fact of the file, not one item each: two
        # rows of "parameter change / direct data change: 0x19 0x4D 0x00" said the
        # same sentence twice and split a payload across the fold
        changes = [message for message in self.dump.messages
                   if message.substatus == sysex.SUBSTATUS_CHANGE]
        if changes:
            # the count here, the payloads in the MESSAGES table: a payload split
            # across the fold (`0x19` / `0x4D 0x00`) names nothing
            parts.append(many(len(changes), "parameter change / direct data change"))
        for message in self.dump.messages:
            # the blocks counted above say their own line: the two banks, the single
            # voice, the supplement, and the performance of the edit buffer
            if message.abbr in ("VMEM", "AMEM", "PMEM", "VCED", "ACED", "PCED"):
                continue
            if not message.is_dump:
                continue  # not held instrument data
            parts.append(f"instrument: {message.title}")
        return parts

    @property
    def carries_micro_tuning(self) -> bool:
        """Does this dump carry a micro tuning block of its own?

        A performance's `MicrotuningTable` 11 and 12 are the two user memories,
        whose data is not in an All-Data dump: it travels in a `MTE`, `MTMEM` or
        `MTC` message, which a file may or may not hold.  The sheet reads the file
        to say which of the two sentences is true — and `show micro-tuning` decodes
        the block, so *data not in this dump* was wrong whenever one was there.
        """
        return any(message.is_dump and message.lm_signature in _MICRO_TUNING_SIGNATURES
                   for message in self.dump.messages)

    def has_micro_tuning(self, table: int) -> bool:
        """Does the selected user memory have a valid matching MTMEM record?

        User 1/2 are memory 0/1 on the wire. An edit-buffer, cartridge or other
        memory block proves only that some tuning data is present, not this table.
        This checks identity/framing, not the unverified pitch-unit model.
        """
        signatures = {11: b"LM  MCRYM0", 12: b"LM  MCRYM1"}
        signature = signatures.get(table)
        return signature is not None and any(
            message.is_dump and message.lm_signature == signature
            and len(message.data) == 10 + dx7.MICRO_TUNING_TABLE_SIZE
            and not message.problems
            for message in self.dump.messages
        )

    # --- statistics -----------------------------------------------------
    def stats(self) -> dict:
        voices = self.voices
        # Physical inventory includes unmatched records. Voice-slot counts in
        # the summary use only supplements actually attached to voices.
        supplements = self.supplements + self.standalone_supplements
        performances = list(self.performances)

        factory_slots = sum(1 for v in voices if self.is_factory_slot(v))
        programmed = [v for v in voices if not self.is_factory_slot(v)]

        # A voice slot is identified by its DX7 half *and* its DX7II supplement:
        # this is the metric for comparing how many different sounds two banks hold.
        keys: dict[tuple[bytes, bytes], int] = {}
        for voice in programmed:
            key = self.voice_key(voice)
            keys[key] = keys.get(key, 0) + 1
        distinct = len(keys)

        programmed_perfs = [p for p in performances if not p.is_init]
        modes = {"single": 0, "dual": 0, "split": 0}
        for perf in programmed_perfs:
            modes[perf.mode] = modes.get(perf.mode, 0) + 1
        # A stored intonation and an intonation in effect are two counts: with the
        # switch off the instrument is at equal temperament (DX7II FD/D Owner's
        # Manual, p. 40), so a dump can name a table in 70 performances and sound
        # only 43 of them.
        tuned = [p for p in programmed_perfs if p.microtuning_table]
        tuned_on = [p for p in tuned if p.microtuning_active]

        referenced = set()
        for perf in programmed_perfs:
            referenced.update(perf.voice_slots)

        # what a DX7 keeps of each programmed voice, the verdict `show portability`
        # prints: a voice whose supplement is missing in a file that carries them is
        # unknown, and a file with no supplement at all holds plain DX7 voices
        verdicts = {"exact": 0, "close": 0, "lossy": 0, "unknown": 0}
        for voice in programmed:
            supplement = self.supplement_for(voice)
            if supplement is not None:
                verdicts[supplement.portability().level] += 1
            else:
                verdicts["unknown" if supplements else "exact"] += 1

        adjusted = sum(
            1 for voice in programmed
            if (supplement := self.supplement_for(voice)) is not None and not supplement.is_init
        )

        return {
            "voices_dx7ii_settings": adjusted,
            "voice_slots": len(voices),
            "voice_dumps": len(self.voice_dumps),
            "voices_factory_init": factory_slots,
            "voices_programmed": len(programmed),
            "voices_distinct_programmed": distinct,
            "voices_duplicate_slots": len(programmed) - distinct,
            "voices_referenced": len(referenced),
            "voices_programmed_unreferenced": sum(
                1 for v in programmed if v.global_slot not in referenced
            ),
            "supplement_records": len(supplements),
            "supplements_non_default": sum(1 for s in supplements if not s.is_init),
            "voices_exact": verdicts["exact"],
            "voices_close": verdicts["close"],
            "voices_lossy": verdicts["lossy"],
            "voices_unknown": verdicts["unknown"],
            "performance_slots": len(performances),
            "performances_programmed": len(programmed_perfs),
            "performances_init": len(performances) - len(programmed_perfs),
            "performances_single": modes.get("single", 0),
            "performances_dual": modes.get("dual", 0),
            "performances_split": modes.get("split", 0),
            "performances_tuned": len(tuned),
            "performances_tuned_on": len(tuned_on),
        }


def load(paths: list[Path | str]) -> list[Bundle]:
    """Load one Bundle per file; directories expand to their ``*.syx`` files."""
    files: list[Path] = []
    for path in paths:
        path = Path(path)
        if path.is_dir():
            files.extend(sorted(path.glob("*.syx")))
        else:
            files.append(path)
    return [Bundle.from_file(p) for p in files]
