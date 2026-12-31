"""DX7 bank conversion: R1/R2 and a data-only register, without VCED normalisation.

The register is Markdown but has to stay readable in a plain text editor, so it
carries no tables and no prose beyond what reading the data requires.  The pitch
EG factor tables appear under abstract names; where those tables come from and
under which licences is documented in ``docs/tool/peg-tables.md``, which is the only
place the source tools are named.  Mapping decisions: docs/tool/remapping-decisions.md
and docs/tool/dx7ii-to-dx7-conversion.md.  The DX7 function parameters are listed in the
register and, with `--function-params sysex`, written as parameter-change files; the
contract is docs/tool/convert-requirements.md §4, R3.
"""

from __future__ import annotations

import math
import re
import textwrap
from pathlib import Path

from . import dx7, report, sysex
from .bundle import Bundle, VoiceBank
from .output import write_complete_file
from .text import plural

#: Pitch EG factor tables, by the name a report shows.  See docs/tool/peg-tables.md.
PEG_TABLES = {
    "proportional": (50.0, 25.0, 6.25, 3.125),
    "halving": (50.0, 32.0, 16.0, 8.0),
}
DEFAULT_PEG_TABLE = "proportional"
DEFAULT_PEG_FACTORS = PEG_TABLES[DEFAULT_PEG_TABLE]

#: The tool's bank-ID filename contract, not a MiniDexed parser limit.
BANK_ID_DIGITS = 6

#: The one statement the report makes that is not a number, as one sentence.
NOT_CLAIMED = (
    "Only AMS and pitch EG levels are rewritten in the DX7 voice data. The register "
    "lists settings that a DX7 voice cannot store. Fractional scaling and the "
    "performance layer are not part of that voice. The result is not a verified "
    "acoustic copy of the DX7II voice."
)

#: The same, for a source that already is a DX7: there is nothing to convert, and a
#: register that talked about DX7II slots and losses would describe another machine
NOTHING_TO_REMAP = (
    "This source carries no DX7II supplement, so the voices go out as they come and "
    "nothing is remapped. If the file is a DX7 one, nothing was lost; if it is a DX7II "
    "one whose supplement is not in it, what a DX7II voice would lose cannot be known "
    "from this file."
)


def source_problem(bundle: Bundle) -> str | None:
    """Why this source holds nothing to convert, or ``None`` when it does.

    Four shapes, and the tool knows all four, so it says which one it met: an
    empty file is not a dump that happens to hold no bank; a malformed one carries
    the first problem the parser found, in the words of the parser (`show` prints
    the same one); a file of another machine — a four-operator voice bank, a TX802
    performance — is neither, and it is named by the machine's own words, which is
    the sentence `show` gives; a file that is fine and holds no voice of
    the kind asked for is said by the caller, which is the one that knows what it
    looked for.
    """
    if not bundle.blob:
        return f"{bundle.path.name} is empty: there is nothing to convert"
    problems = bundle.problems
    if problems:
        return f"{bundle.path.name} is malformed: {problems[0]}"
    if not bundle.has_content and bundle.unread_blocks:
        # not empty and not malformed: another machine's, and `show` says which one with
        # the same sentence this one uses, plus the consequence for this verb
        return bundle.unread_sentence(", so there is nothing to convert")
    return None


def unread_blocks(bundle: Bundle) -> list[str]:
    """The blocks this file holds that dxconvey recognises and does not read.

    A TX802 performance is a performance: a file that holds one is not a file with
    none, and `convert performances` must not call it empty.  The names
    come from the same table the inventory prints (`sysex.LM_SIGNATURES`), rendered
    as a sentence instead of as a column: `TX802 performance (`LM  8952PM`)` here,
    `TX802 · TX802 performance [LM  8952PM]` in `show`.  Two renderings of one
    declaration, not two declarations — and the narrower one is this, which sees the
    `LM` blocks only.
    """
    names: list[str] = []
    for message in bundle.dump.messages:
        block = sysex.LM_SIGNATURES.get(message.lm_signature)
        if block is None or message.lm_signature not in sysex.UNREAD_SIGNATURES:
            continue
        name = f"{block[1]} (`{message.lm_signature.decode('ascii').strip()}`)"
        if name not in names:
            names.append(name)
    return names


def is_dx7ii_source(bundle: Bundle) -> bool:
    """Whether this file carries DX7II supplements — the only thing a conversion touches."""
    if bundle.supplement_banks or bundle.standalone_supplements:
        return True
    return any(bundle.supplement_for(voice) is not None for voice in bundle.voices)

class SourceError(ValueError):
    """The file was read, and it does not carry what the command asked for.

    A source with no bank, with four banks, with a malformed block, or a filter that
    matched nothing: the command line was right, the answer is "none".  It exits 1,
    like `show` when the dump does not hold the kind; only the command line's own
    mistakes exit 2.
    """


class InvalidVoiceData(SourceError):
    """Voice parameters in the source are outside their documented ranges."""


class SupplementWithoutVoice(SourceError):
    """Standalone ACED messages with no voice to convert."""

    def __init__(self, count: int):
        self.count = count
        what = "a DX7II voice supplement" if count == 1 else f"{count} DX7II voice supplements"
        super().__init__(f"this file contains {what} (ACED) but no voice data (VCED)")


class UnmatchedSupplements(SourceError):
    """An ACED or AMEM message has no matching voice or voice bank."""

    def __init__(self, voices: int, supplements: int, unmatched: int, *, banks: bool = False):
        voice, supplement = ("voice bank", "supplement bank") if banks else ("voice", "supplement")
        vfmt, afmt = ("VMEM", "AMEM") if banks else ("VCED", "ACED")
        self.summary = (f"this file contains {plural(voices, voice)} ({vfmt}) and "
                        f"{plural(supplements, supplement)} ({afmt})")
        verb = "has" if unmatched == 1 else "have"
        self.reason = f"{plural(unmatched, supplement)} {verb} no matching {voice}"
        super().__init__(f"{self.summary}: {self.reason}")


def _validate_source(bundle: Bundle) -> None:
    problem = source_problem(bundle)
    if problem is not None:
        raise SourceError(problem)
    supplements = len(bundle.supplement_banks)
    unmatched = supplements - len(bundle.paired_amem_banks)
    if unmatched:
        raise UnmatchedSupplements(len(bundle.voice_banks), supplements, unmatched, banks=True)


class VoiceDumpWithoutBank(SourceError):
    """The source contains VCED records that can be exported individually."""


#: Where the fourteen DX7 function parameters go: in the report only (the
#: default), also in a parameter change file, or nowhere.
FUNCTION_PARAM_MODES = ("register", "sysex", "off")
DEFAULT_FUNCTION_PARAMS = "register"

#: The limit R3 has to state, because it is the one thing about these fourteen
#: parameters that a file cannot fix.  The second half follows the mode of the run:
#: the register may not promise a file that this run did not write.
FUNCTION_PARAMS_CAVEAT = (
    "A DX7 keeps one set of function parameters for the whole instrument, while a "
    "DX7II keeps them per voice. Loading a voice does not restore these settings: "
    "check them when switching sounds. Controller proposals require configuration "
    "separately from the voice data; emulator instances need target-specific settings. "
    "Numeric preservation does not establish acoustic equivalence."
)


def setting_file(folder: str, number: int, total: int) -> str:
    """``<folder>/block-07.syx``: one setting, fourteen messages, sent as it is.

    One file per setting because a DX7 holds one set at a time: a stream of all of
    them, sent whole, would leave the instrument with the last one.
    """
    return f"{folder}/block-{number:0{max(2, len(str(total)))}d}.syx"


def _setting_files(folder: str, settings: list) -> list[tuple[str, bytes]]:
    return [
        (setting_file(folder, number, len(settings)),
         dx7.function_parameter_messages([params]))
        for number, (params, _) in enumerate(settings, 1)
    ]


def function_params_caveat(mode: str = DEFAULT_FUNCTION_PARAMS) -> str:
    """The caveat, plus what this mode did with the settings."""
    if mode == "sysex":
        return FUNCTION_PARAMS_CAVEAT + (
            " Each setting is a parameter change file of its own: send the one "
            "named for the voice about to be played."
        )
    if mode == "off":
        return FUNCTION_PARAMS_CAVEAT + (
            " The optional settings table and parameter change file are omitted; "
            "controller transfer evidence remains below."
        )
    return FUNCTION_PARAMS_CAVEAT + (
        " No parameter change file is written: the values are recorded here, not sent."
    )


def peg_table(factors: tuple[float, ...]) -> str:
    """Name of the table these factors are, or ``custom`` for explicit numbers."""
    for name, values in PEG_TABLES.items():
        if tuple(factors) == values:
            return name
    return "custom"


def parse_peg_factors(value: str) -> tuple[float, ...]:
    """Named tables or four finite numbers in 0..50 (no implicit clipping)."""
    if value in PEG_TABLES:
        return PEG_TABLES[value]
    parts = value.split(",")
    if len(parts) == 1:
        names = ", ".join(PEG_TABLES)
        raise ValueError(f"--peg-factors expects {names} or 4 numbers")
    if len(parts) != 4:
        raise ValueError(f"--peg-factors expects 4 numbers, got {len(parts)}")
    factors = []
    for index, part in enumerate(parts, 1):
        label = f"--peg-factors: factor {index}"
        token = part.strip()
        try:
            factor = float(token)
        except ValueError as error:
            quoted = ascii(token)
            detail = f" ({quoted})" if len(quoted) <= 30 else ""
            raise ValueError(f"{label}{detail} is not a number") from error
        if not math.isfinite(factor):
            raise ValueError(f"{label} must be a finite number in 0..50")
        if not 0 <= factor <= 50:
            shown = token if token.isascii() and len(token) <= 30 else repr(factor)
            raise ValueError(f"{label} is {shown}, expected a value in 0..50")
        factors.append(factor)
    return tuple(factors)


def convert_voice(
    voice: dx7.Voice,
    supplement: dx7.Supplement | None,
    factors: tuple[float, ...] = DEFAULT_PEG_FACTORS,
) -> tuple[bytes, list[str]]:
    """Change only AMS bits and PEG levels; return output and mapping evidence."""
    # Validate even callers outside the CLI; factors above 50 could exceed 0..99.
    if len(factors) != 4 or any(not math.isfinite(f) or not 0 <= f <= 50 for f in factors):
        raise ValueError("PEG factors must be four finite numbers in 0..50")
    if len(voice.raw) != dx7.VOICE_SIZE or any(b > 127 for b in voice.raw):
        raise ValueError("voice must contain 128 seven-bit bytes")
    for index, level in enumerate(voice.raw[106:110], 1):
        if level > 99:
            number = voice.position if voice.standalone else voice.global_slot
            raise InvalidVoiceData(
                f"voice {number} pitch EG L{index} is {level}, expected 0..99"
            )
    if supplement is None:
        # a voice may come from a VMEM bank or from a VCED dump of one voice: the note
        # cannot name the record it did not see
        return voice.raw, ["Supplement absent: the voice is kept as it is; DX7II losses unknown."]

    out = bytearray(voice.raw)
    notes = []
    params = supplement.params
    for op in range(1, 7):
        offset = (6 - op) * 17 + 13
        vmem = voice.raw[offset] & 3
        amem = params[f"ams_op{op}"]
        if not 0 <= amem < len(dx7.AMS_TO_DX7):
            number = voice.position if voice.standalone else voice.global_slot
            raise InvalidVoiceData(
                f"voice {number} OP{op} AMS is {amem}, expected 0..7"
            )
        mapped = dx7.AMS_TO_DX7[amem or vmem]
        out[offset] = (out[offset] & ~3) | mapped
        if amem != vmem:
            source = "supplement" if amem else "VMEM (supplement=0 means keep)"
            notes.append(f"R1 OP{op}: VMEM={vmem}, supplement={amem} -> DX7={mapped}; source={source}")

    peg_range = params["pitch_eg_range"]
    if not 0 <= peg_range < len(factors):
        number = voice.position if voice.standalone else voice.global_slot
        raise InvalidVoiceData(
            f"voice {number} pitch EG range is {peg_range}, expected 0..3"
        )
    portamento_mode = params["portamento_mode"]
    if portamento_mode not in (0, 1):
        number = voice.position if voice.standalone else voice.global_slot
        raise InvalidVoiceData(
            f"voice {number} portamento mode is {portamento_mode}, expected 0..1"
        )
    if len(supplement.raw) == dx7.ACED_SIZE:
        mode_byte = supplement.raw[dx7.ACED_OFFSETS["poly_mode"]]
        if mode_byte & ~3:
            number = voice.position if voice.standalone else voice.global_slot
            raise InvalidVoiceData(
                f"voice {number} polyphony/unison byte is {mode_byte}, expected 0..3"
            )
    factor = factors[peg_range]
    before = tuple(voice.raw[106:110])
    # int truncates towards zero, including negative deltas; do not round/floor.
    after = tuple(int((level - 50) * factor / 50) + 50 for level in before)
    out[106:110] = bytes(after)
    if peg_range or before != after:
        label = supplement.supplement_field("pitch_eg_range").render(peg_range)
        notes.append(f"R2: range={label}, factor={factor:g}; PEG {before} -> {after}")
    if len(supplement.raw) == dx7.SUPPLEMENT_SIZE:
        represented = dx7.pack_aced(dx7.unpack_aced(supplement.raw))
        unused = [(index, before & ~after) for index, (before, after) in
                  enumerate(zip(supplement.raw, represented)) if before != after]
        for index, value in unused:
            notes.append(
                f"AMEM reserved/unused bits 0x{value:02X} at byte {index}: "
                "not carried in voice exports; sonic effect is unknown"
            )
    return bytes(out), notes


def build_bank(
    bank: VoiceBank,
    factors: tuple[float, ...] = DEFAULT_PEG_FACTORS,
    *,
    remap: bool = True,
) -> tuple[bytes, list[dict]]:
    """One VMEM message and per-voice evidence. ``remap=False`` is test-only."""
    if len(bank.voices) != 32:
        raise ValueError("a DX7 bank must contain exactly 32 voices")
    if bank.supplement:
        if len(bank.supplement.supplements) != 32:
            raise ValueError("a supplement bank must contain exactly 32 records")
        if any(b > 127 for b in bank.supplement.message.data):
            raise ValueError("supplement bank must contain only seven-bit bytes")
    records = []
    evidence = []
    for voice in bank.voices:
        supplement = bank.supplement.supplements[voice.index] if bank.supplement else None
        raw, notes = convert_voice(voice, supplement, factors) if remap else (voice.raw, [])
        records.append(raw)
        lost = []
        if supplement:
            for field, value, default in supplement.changed():
                if field.name not in dx7.REMAPPED_FIELDS:
                    lost.append((field.name, value, field.render(value), default, field.dx7))
        # The position inside the bank is what Dexed and a DX7 show; the DX7II
        # slot is provenance and does not exist in a DX7 bank.
        evidence.append({
            "controller_rows": _controller_transfer_rows(supplement),
            "function_params": dx7.function_parameters(supplement),
            "no_equivalent": _no_equivalent(supplement),
            "has_supplement": supplement is not None,
            "position": voice.index + 1,
            "slot": voice.global_slot,
            "name": voice.name,
            "portability": (
                supplement.portability().describe() if supplement
                else "unknown · supplement absent"
            ),
                "notes": notes,
            "lost": lost,
        })
    payload = b"".join(records)
    # Keep VMEM bytes intact outside R1/R2, including the unused packed bits.
    message = b"\xf0\x43\x00\x09\x20\x00" + payload + bytes([sysex.checksum(payload), sysex.EOX])
    if not sysex.parse(message).ok:
        raise ValueError("generated DX7 bank failed framing/size/checksum validation")
    return message, evidence


def _no_equivalent(supplement) -> list[tuple[str, str]]:
    """The settings of this voice a DX7 has no place for, one row per group.

    Neither in its voice data nor among its function parameters.  Unknown, not
    empty, without a supplement: the register says so elsewhere.
    """
    groups: dict[str, list[str]] = {}
    for field, value, _ in (supplement.changed() if supplement else ()):
        if field.name in dx7.REMAPPED_FIELDS or field.name in dx7.FUNCTION_SETTING_FIELDS:
            continue
        rendered = field.render(value)
        groups.setdefault(field.group, []).append(f"{field.short} {rendered}")
    return [(group[0].upper() + group[1:], " · ".join(items)) for group, items in groups.items()]


def _field_block(
    rows: list[tuple[str, str]],
    width: int = 76,
    indent: str = "",
    column: int | None = None,
) -> list[str]:
    """Aligned ``label  value`` rows, wrapping long values under themselves.

    ``column`` fixes the width of the label, so two blocks of the same document
    share one column even when one of them has a longer label than the other: a
    register whose field names move from entry to entry is a document that has to
    be read twice.
    """
    if not rows:
        return []
    column = column or max(len(label) for label, _ in rows) + 2
    lines = []
    for label, value in rows:
        head = f"{label:<{column}}"
        wrapped = _pack(value, width - column - len(indent))
        lines.append(indent + head + wrapped[0])
        lines.extend(indent + " " * column + part for part in wrapped[1:])
    return lines


def _pack(value: str, width: int) -> list[str]:
    """Wrap a value so that a ` · ` separator never starts a line.

    The registers list voices with a middle dot between them, and a wrapped line
    that *begins* with the dot reads as a bullet that lost its item
    (`· BRASS 1 (21) · BRASS 2 (22)`).

    The pieces of the list are atomic, because `E.PIANO 1 (7)` broken after the
    first word is a voice and a number nobody can put back together: a piece goes to
    the next line whole and the dot closes the line before it.  A piece *longer than
    the line* is not a name but a sentence (`remapped AMS, pitch EG; AMS 4-7 collapse
    to 3`), and that one is packed by words — which is the greedy wrap of any
    paragraph, with the dot before it and the hyphens of a name like `SYN-LEAD 1` kept.
    """
    lines: list[str] = []
    current = ""
    for piece in value.split(" · "):
        chunk = piece if not current else f" · {piece}"
        if len(current) + len(chunk) <= width - 2:
            current += chunk
            continue
        if len(piece) > width - 2:
            # prose: its words fill the rest of the line, and the dot closes the
            # line only where the wrap decides it
            held = f"{current} · {piece}" if current else piece
            wrapped = (
                textwrap.wrap(
                    held, width, break_on_hyphens=False, break_long_words=False
                )
                or [""]
            )
            lines.extend(wrapped[:-1])
            current = wrapped[-1]
        else:
            if current:
                lines.append(current + " ·")
            current = piece
    lines.append(current)
    return [line for line in lines if line]


def _prose(value: str, width: int, indent: str = "") -> list[str]:
    """A sentence wrapped by words, with a ` · ` separator never starting a line.

    `_pack()` is for a list of items, whose pieces are atomic because a voice and its
    slot number belong together; this is for prose, where every word is a place to
    break.  The space before the dot is held out of the wrap with a sentinel and put
    back, so the dot closes a line instead of opening the next one.
    """
    held = value.replace(" · ", "\x00· ")
    return [
        indent + part.replace("\x00", " ")
        for part in textwrap.wrap(
            held, width, break_on_hyphens=False, break_long_words=False
        )
        or [""]
    ]


def function_param_settings(entries: list[tuple[bool, list, object]]) -> list[tuple[list, list]]:
    """The settings a run asks for, in first-seen order: ``(values, members)``.

    This is D4 of `docs/tool/remapping-decisions.md`: a DX7 holds one set of
    function parameters for the whole instrument, so the unit of both the report
    and the parameter change file is the *setting*, not the voice.  The key carries
    whether the source had a supplement.  A voice without one asks for nothing:
    "the file cannot say" is not "the voice asks for the factory values".
    """
    seen: dict[tuple, tuple[list, list]] = {}
    for has_supplement, params, member in entries:
        if not has_supplement:
            # unknown is not the factory setting: nothing to send
            continue
        key = (bool(has_supplement), tuple(item.value for item in params))
        seen.setdefault(key, (params, []))[1].append(member)
    return list(seen.values())


def _controller_transfer_rows(supplement: dx7.Supplement | None) -> list[tuple[str, str]]:
    """Per-source evidence, never grouped by target setting or hidden by ``off``.

    Equal target values do not imply equal source ranges. Numeric preservation
    is not a claim about acoustic equivalence or emulator configuration.
    """
    if supplement is None:
        return [("controller transfer", "source supplement absent: controller ranges unknown; "
                 "no DX7 value is proposed")]
    params = supplement.params
    target = {item.number: item for item in dx7.function_parameters(supplement)}
    rows = []
    inactive = []
    for number, label, fields in dx7.FUNCTION_CONTROLLERS:
        ranges = [params[field] for field in fields]
        source = ", ".join(
            f"{destination} {value}"
            for destination, value in zip(dx7.CONTROLLER_DESTINATIONS, ranges)
        )
        active = {value for value in ranges if value}
        if len(active) > 1:
            verdict = "approximation: unequal active ranges share the largest range"
        elif active:
            verdict = "active numeric ranges retained; sound equivalence unverified"
        else:
            inactive.append(label)
            continue
        rows.append((
            "controller transfer",
            f"{label}: source {source}; proposed DX7 range {target[number].value}, "
            f"assign {target[number + 1].value}; {verdict}"
            + _outside_flag(target[number]),
        ))
    if inactive:
        rows.append((
            "controller transfer",
            f"{', '.join(inactive)}: source pitch 0, amplitude 0, EG bias 0; "
            "proposed DX7 range 0, assign 0; inactive for these destinations",
        ))
    controller_groups = {label for _, label, _ in dx7.FUNCTION_CONTROLLERS}
    controller_groups.update(("foot controller 2", "MIDI in controller"))
    for field, value, _ in supplement.changed():
        if (
            field.group in controller_groups and field.dx7 == dx7.NOT_CARRIED
            and field.name != "foot_ctrl_as_cs1"
        ):
            rows.append((
                "controller transfer",
                f"{field.label}: source {value}; {field.dx7}",
            ))
    return rows


def _outside_flag(item) -> str:
    """One sentence when a proposed value leaves the DX7's documented range.

    The bytes are reported unchanged — this tool does not clip a source value — so the
    only honest answer is to say that a DX7 may not accept what the file asks for.
    """
    if not item.out_of_range:
        return ""
    low, high = dx7.FUNCTION_PARAMETER_RANGES[item.number]
    return (
        f"; outside the DX7's documented {low}-{high}: the parameter change carries the "
        "value unchanged and a DX7 may not accept it"
    )


def _setting_values(params: list, *, has_supplement: bool) -> str:
    """The values one setting changes, and nothing else: the fourteen are in the file.

    Known defaults need no repeated values. Missing source data is not a known
    default. Controller source evidence stays per voice: target grouping alone
    cannot prove that two voices asked for the same source ranges.
    """
    if not has_supplement:
        return "source supplement absent: controller ranges unknown; no DX7 value is proposed."
    defaults = {item.number: item.value for item in dx7.function_parameters(None)}
    return "; ".join(
        f"{item.name} = {item.value}"
        + (f" · {item.evidence}" if item.number < 70 else _outside_flag(item))
        for item in params
        if item.value != defaults[item.number]
    ) or "use the factory values for all fourteen function settings"


FUNCTION_SETTINGS_KEY = (
    "Pitch modulation varies pitch (typically vibrato); amplitude modulation varies "
    "level (typically tremolo). EG bias changes operator levels, affecting loudness "
    "or brightness according to the voice. A controller range is a parameter value, "
    "not a percentage; portamento time is not in seconds. Only settings that differ "
    "from the factory values are listed. Other function settings require the factory "
    "values, which are not necessarily the settings currently stored on your DX7. "
    "A shared controller range cannot retain different amounts for each destination; "
    "the per-voice controller transfer notes identify any approximation. Portamento "
    "retain/follow keeps the source's mode and numeric code. "
    "Technical reference retains the numeric codes and mapping evidence."
)


def _setting_lines(params: list, *, has_supplement: bool) -> list[str]:
    """Playing instructions first, unchanged mapping evidence in a separate layer."""
    if not has_supplement:
        return _prose("Unknown: this voice has no DX7II supplement in the dump.", 76)
    defaults = {item.number: item.value for item in dx7.function_parameters(None)}
    by_number = {item.number: item for item in params}
    changed = {item.number for item in params if item.value != defaults[item.number]}
    if not changed:
        return _prose(
            "Use the factory values for all fourteen function settings. "
            "Loading this voice does not reset the DX7's current settings.", 76,
        )
    rows = []
    descriptions = {
        64: lambda value: "poly" if value == 0 else "mono" if value == 1 else str(value),
        65: lambda value: f"{value} semitone" + ("s" if value != 1 else ""),
        66: lambda value: "continuous" if value == 0 else (
            f"{value} semitone" + ("s" if value != 1 else "")
        ),
        67: lambda value: dx7.DX7_PORTAMENTO_MODES[value],
        68: lambda value: "off" if value == 0 else "on",
        69: str,
    }
    labels = {
        64: "Keyboard mode", 65: "Pitch bend range", 66: "Pitch bend step",
        67: "Portamento mode", 68: "Portamento glissando", 69: "Portamento time",
    }
    for number in range(64, 70):
        if number in changed:
            item = by_number[number]
            rows.append((labels[number], descriptions[number](item.value)))
    destinations = ("pitch modulation", "amplitude modulation", "EG bias")
    for number, label, _ in dx7.FUNCTION_CONTROLLERS:
        if not changed.intersection((number, number + 1)):
            continue
        assignment = by_number[number + 1].value
        active = [name for bit, name in enumerate(destinations) if assignment & (1 << bit)]
        value = (
            f"controls {', '.join(active)}; "
            f"{'shared ' if len(active) > 1 else ''}DX7 range {by_number[number].value}"
            if active else "no destination enabled"
        )
        rows.append((label.capitalize(), value))
    lines = _field_block(rows)
    lines += ["", *_prose("Other function settings: factory values.", 76)]
    for item in params:
        if item.out_of_range:
            lines += _prose(f"Warning: {item.name} {item.value}" + _outside_flag(item), 76)
    lines += ["", "Technical reference", *_prose(
        _setting_values(params, has_supplement=True), 76,
    )]
    return lines


def _conversion_rows(voice: dict) -> list[tuple[str, str]]:
    """What the conversion did to one voice, as aligned rows.

    Optional settings and essential controller evidence stay beside their voice,
    even when several voices share the same target parameter-change block.
    """
    rows = [("conversion", voice["portability"]), *voice["controller_rows"]]
    for note in voice["notes"]:
        label, separator, value = note.partition(": ")
        rows.append((label, value) if separator else ("", note))
    if voice["lost"]:
        rows.append((
            "not in DX7 voice data",
            ", ".join(f"{name}={value}" for name, value, *_ in voice["lost"]),
        ))
    return rows


def _voice_detail_lines(
    item: dict, mode: str, blocks: dict | None = None,
    *, column: int | None = None, indent: str = "",
) -> list[str]:
    """Keep playing instructions and conversion evidence beside their own voice."""
    lines = []
    technical_settings = []
    if mode != "off":
        settings = _setting_lines(
            item["function_params"], has_supplement=item["has_supplement"],
        )
        if "Technical reference" in settings:
            split = settings.index("Technical reference")
            settings, technical_settings = settings[:split], settings[split + 1:]
        if mode == "sysex" and not item["has_supplement"]:
            settings += ["No parameter change file is written for it."]
        lines += ["Settings to recreate on the DX7", "─" * 68, ""]
        if mode == "sysex" and blocks is not None and item["has_supplement"]:
            key = (bool(item["has_supplement"]),
                   tuple(param.value for param in item["function_params"]))
            lines += [f"Parameter change file: {blocks[key]}", ""]
        lines += settings + [""]
    if item["no_equivalent"]:
        width = max(13, max(len(group) for group, _ in item["no_equivalent"]) + 2)
        lines += ["No DX7 equivalent", "─" * 68, ""]
        for group, text in item["no_equivalent"]:
            lines += _joined_block(group, text.split(" · "), column=width)
        lines += [""]
    lines += ["What the conversion changes", "─" * 68, "",
              *_field_block([("conversion", item["portability"])],
                            column=column, indent=indent), "",
              "Technical reference", "─" * 68, ""]
    if technical_settings:
        lines += ["DX7 function settings", *technical_settings, ""]
    lines.extend(_field_block(_conversion_rows(item)[1:], column=column, indent=indent))
    return lines + [""]


def _conversion_column(voices: list[dict]) -> int:
    """The label width of a register: the widest label that any entry will print."""
    return max(
        (len(label) for voice in voices for label, _ in _conversion_rows(voice)),
        default=0,
    ) + 2


def not_carried(bundle: Bundle) -> list[tuple[str, str]]:
    """What the source holds and a DX7 file cannot: blocks, and the reason for each.

    A bank is 32 voices, and the DX7II settings beside them are instrument settings
    with no DX7 counterpart — a system set-up, a tuning, a fractional key scaling.  A
    record this package recognises and does not read is a third case and is said as
    such.  Dropped in silence, they would make a source that holds a system set-up
    indistinguishable from one that holds nothing but voices.
    """
    rows: list[tuple[str, str]] = []
    settings = [name for name in bundle.instrument_blocks if name != "performance (edit buffer)"]
    if settings:
        rows.append((
            ", ".join(settings),
            "DX7II instrument settings: a DX7 file holds voices and has nowhere to "
            "put them",
        ))
    if "performance (edit buffer)" in bundle.instrument_blocks:
        rows.append((
            "performance (edit buffer)",
            "a DX7 has no performance memory",
        ))
    unread = unread_blocks(bundle)
    if unread:
        rows.append((
            ", ".join(unread),
            "recognised, and this package does not read the record",
        ))
    return rows


def bank_report(
    source: Bundle,
    bank: VoiceBank,
    converted: Bundle,
    evidence: list[dict],
    factors: tuple[float, ...],
    function_params: str = DEFAULT_FUNCTION_PARAMS,
    blocks: dict | None = None,
) -> list[str]:
    """One DX7 bank: where it comes from, then the sheet of each of its voices.

    The sheets are rendered from the **converted** bytes, read back as a DX7 bank,
    so a sheet describes what the file actually holds; the evidence beside it comes
    from the source dump, so the losses are the ones the DX7II voice had.  This is
    the contract's report (docs/tool/convert-requirements.md §5.1): plain text, no
    markup, the same document whether it lands flat in ``-o`` or below ``DX7/`` in
    the package, which is why both paths build it here.
    """
    stem = f"{source.path.stem}_{bank.slot_range()}"
    title = f"{stem} — DX7 bank {bank.number} of {len(source.voice_banks)}"
    factors_text = ", ".join(f"{f:g}" for f in factors)
    has_supplement = any(item["has_supplement"] for item in evidence)
    origin = "DX7II" if has_supplement else "source"
    if has_supplement:
        caveat = textwrap.wrap(NOT_CLAIMED, width=74)
    elif source.supplement_banks:
        caveat = [
            "This bank has no matching DX7II supplement (AMEM).",
            "Its 32 voices are exported unchanged. No AMS or pitch EG remapping",
            "is applied. Any loss of DX7II-specific settings cannot be determined",
            "from the available voice data.",
        ]
    else:
        caveat = textwrap.wrap(NOTHING_TO_REMAP, width=74)
    lines = [
        title,
        "=" * len(title),
        "",
        f"- source dump — {source.path.name}",
        f"- positions in this bank — 1-{len(converted.voices)}"
        f" ({origin} slots {bank.slot_range()})",
        *([f"- pitch EG table — {peg_table(factors)} · {factors_text}"] if has_supplement else []),
        "- a voice is identified by its position inside this bank, which is what Dexed, a",
        "  DX7 and any librarian show",
        f"- the {origin} slot in parentheses is where it came from: provenance, not position",
        "- what this does not claim",
        *(f"  {part}" for part in caveat),
        *(
            f"- not carried over — {name}"
            for name, _ in not_carried(source)
        ),
        *(
            f"  {part}"
            for _, reason in not_carried(source)
            for part in textwrap.wrap(reason, width=74)
        ),
        "",
    ]
    if function_params == "off":
        lines += [*_prose(function_params_caveat("off"), 76), ""]
    if function_params != "off":
        lines += [
            "- Before you play",
            *(
                f"  {part}"
                for part in textwrap.wrap(
                    function_params_caveat(function_params), width=74
                )
            ),
            "",
            *_prose(FUNCTION_SETTINGS_KEY, 76),
            "",
        ]
    conversion_column = _conversion_column(evidence)
    for voice, item in zip(converted.voices, evidence):
        lines.append(report.render_voice(
            converted, voice,
            title=f"VOICE {item['position']} ({origin} {item['slot']}) · {item['name']}",
        ))
        lines.append("")
        lines.extend(_voice_detail_lines(
            item, function_params, blocks, column=conversion_column,
        ))
    return lines


def validate_bank_id(value: int | None) -> None:
    """Refuse a starting bank ID outside the six-digit filename range."""
    if value is not None and not 1 <= value < 10**BANK_ID_DIGITS:
        raise ValueError(
            f"--bank-id is a bank number from 1 to {10**BANK_ID_DIGITS - 1}, the "
            f"six digits of the name: not {value}"
        )


def bank_stem(bundle: Bundle, bank: VoiceBank, bank_id: int | None = None) -> str:
    """The name a bank's two files share: `<stem>_<range>`, numbered when asked.

    One function because two writers need the same answer: the artefacts of the run
    (`<stem>.syx` and `<stem>.txt`) and the package's `README.txt`, which lists the
    banks it carries.  With `--bank-id` the number goes in front, six digits the way
    MiniDexed reads it off the card — and a README that names the unnumbered stem is
    a document pointing at two files that are not in the package.
    """
    stem = f"{bundle.path.stem}_{bank.slot_range()}"
    if bank_id is not None:
        stem = f"{bank_id + bank.number - 1:06d}_{stem}"
    return stem


def bank_artifacts(
    bundle: Bundle,
    factors: tuple[float, ...] = DEFAULT_PEG_FACTORS,
    function_params: str = DEFAULT_FUNCTION_PARAMS,
    bank_id: int | None = None,
) -> list[tuple[str, bytes]]:
    """The file and the report of every bank, as ``(name, bytes)``, without writing.

    One builder for the two destinations — flat in ``-o`` and below ``DX7/`` in the
    package — so the report of a bank is one document and not two dialects of it.

    ``bank_id`` numbers the files the way MiniDexed reads them off the SD card
    (``000007_mybank_1-32.syx``): the first bank of the dump takes that number and
    the second the one after it.  The number is part of the name here, so the sheet
    beside the bank names the file the card will hold. Every generated ID must
    stay within the tool's 1..999999 filename contract, checked before building.
    """
    _validate_source(bundle)
    banks = len(bundle.voice_banks)
    if not banks:
        # What is missing is said, not the rule that was broken: the refusal used
        # to name "one or two" banks whether the file held none or four.
        if bundle.voice_dumps:
            raise VoiceDumpWithoutBank(
                f"this file contains {plural(len(bundle.voices), 'voice')} (VCED), "
                "not a 32-voice bank (VMEM)"
            )
        raise SourceError("no VMEM voice bank in this source: there is nothing to convert")
    if banks > 2:
        # the count and what can be done with it: "a cartridge written out in DX7
        # mode" was said for any count above two, and a file of three banks is not
        # a cartridge — the claim was in the message and in no file
        raise SourceError(
            f"this source holds {banks} voice banks: one or two are converted at a "
            "time, so use `voices` or split the source"
        )
    validate_bank_id(bank_id)
    if bank_id is not None:
        for bank in bundle.voice_banks:
            number = bank_id + bank.number - 1
            if not 1 <= number < 10**BANK_ID_DIGITS:
                raise ValueError(
                    f"--bank-id generates bank number {number}: the six-digit "
                    f"filename range is 1 to {10**BANK_ID_DIGITS - 1}"
                )
    artifacts: list[tuple[str, bytes]] = []
    everything: list[dict] = []
    built: list[tuple[VoiceBank, bytes, list[dict]]] = []
    for bank in bundle.voice_banks:
        message, evidence = build_bank(bank, factors)
        built.append((bank, message, evidence))
        everything.extend(evidence)
    # the parameter change file is one for the run and holds one block per setting,
    # so the number of a block is known only after every bank has been built: the
    # reports are written in a second pass, with the map
    blocks: dict[tuple, str] = {}
    setting_folder = f"{bundle.path.stem}--function-params"
    if function_params == "sysex":
        wanted = function_param_settings([
            (item["has_supplement"], item["function_params"], item) for item in everything
        ])
        for number, (params, members) in enumerate(wanted, 1):
            key = (bool(members[0]["has_supplement"]),
                   tuple(item.value for item in params))
            blocks[key] = setting_file(setting_folder, number, len(wanted))
    for bank, message, evidence in built:
        # The name carries the bank's own label (the range it holds in the dump):
        # the positions inside the file are always 1-32, so repeating them would
        # add nothing.
        stem = bank_stem(bundle, bank, bank_id)
        converted = Bundle.from_bytes(message, Path(f"{stem}.syx"))
        lines = bank_report(
            bundle, bank, converted, evidence, factors, function_params, blocks
        )
        artifacts.append((f"{stem}.syx", message))
        artifacts.append((f"{stem}.txt", ("\n".join(lines) + "\n").encode("utf-8")))
    if function_params == "sysex":
        # One file per setting for the whole dump: what repeats is not worth
        # repeating, and both banks point at the same files.
        artifacts.extend(_setting_files(setting_folder, function_param_settings([
            (item["has_supplement"], item["function_params"], None) for item in everything
        ])))
    return artifacts


class OutputConflictError(FileExistsError):
    """An existing output, retaining its path separately from the API message."""

    def __init__(self, path: Path):
        self.path = path
        super().__init__(f"refusing to overwrite {path}: name another directory with -o OUT")


def preflight_output(out: Path, artifacts: list[tuple[Path, bytes]]) -> None:
    """Refuse deterministic output conflicts before either writer creates anything.

    Resolve existing directory symlinks for plan comparisons only; written paths stay
    unchanged. This is not protection against concurrent ancestor replacement.
    """
    for path, _ in artifacts:
        if path.exists() or path.is_symlink():
            raise OutputConflictError(path)
    if out.exists() and not out.is_dir():
        # Python's own `[Errno 17] File exists` names the errno and not the mistake
        raise ValueError(f"-o names a file, not a directory: {out}")
    directories = {out, *out.parents}
    for path, _ in artifacts:
        directories.update(path.parents)
    for directory in sorted(directories):
        if (directory.exists() or directory.is_symlink()) and not directory.is_dir():
            raise ValueError(
                f"output requires a directory, not a file or broken symlink: {directory}"
            )
    try:
        planned: set[Path] = set()
        for path, _ in artifacts:
            target = path.resolve(strict=False)
            if target in planned:
                raise ValueError(f"duplicate output path in export plan: {path}")
            planned.add(target)
        for directory in sorted(directories):
            if directory.resolve(strict=False) in planned:
                raise ValueError(f"output path is both a file and a directory: {directory}")
    except RuntimeError as error:
        # Path.resolve reports symlink loops as RuntimeError on supported Python versions.
        raise ValueError(f"cannot resolve export output paths: {error}") from error


def _write(out: Path, artifacts: list[tuple[Path, bytes]]) -> list[Path]:
    """Preflight, then publish complete files; earlier files may remain on failure.

    Every artifact's own folder is created, because `--performances` writes one
    folder per performance and not everything lands flat in ``out``.
    """
    preflight_output(out, artifacts)
    out.mkdir(parents=True, exist_ok=True)
    for path, content in artifacts:
        write_complete_file(path, content)
    return [path for path, _ in artifacts]


def convert_banks(
    bundle: Bundle,
    out: Path,
    factors: tuple[float, ...] = DEFAULT_PEG_FACTORS,
    function_params: str = DEFAULT_FUNCTION_PARAMS,
    bank_id: int | None = None,
) -> list[Path]:
    """Export in original slot order, including INIT/partial slots; never overwrite.

    One report per bank: the numbering is per bank, so a report that mixed both
    banks would be ambiguous exactly where it matters.
    """
    artifacts = [
        (out / name, content)
        for name, content in bank_artifacts(bundle, factors, function_params, bank_id)
    ]
    return _write(out, artifacts)


#: What a file name may keep of a voice name.  A voice name is ten ASCII
#: characters and can hold anything the instrument's keyboard offered: spaces,
#: a slash, a colon.  The rest becomes a dash, and dashes are not doubled.
_UNSAFE_IN_NAME = re.compile(r"[^A-Za-z0-9_-]+")


def voice_slug(name: str) -> str:
    """A voice name as it can appear in a file name (docs/tool/convert-requirements.md §5).

    The case is kept, because the name is the name of the sound and a lowercased
    one is harder to recognise in a directory listing; nothing about the slot goes
    in, because a DX7 voice file carries no slot number and the register has the
    provenance.  Two names that differ only in case are **one name** to the
    uniqueness check in :func:`convert_voices`: the same file name has to mean the
    same file on every filesystem, and on a case-insensitive one it would.
    """
    slug = _UNSAFE_IN_NAME.sub("-", name).strip("-_")
    return slug or "untitled"


def converted_supplement(supplement: dx7.Supplement, raw: bytes) -> bytes:
    """The packed or expanded source representation describing a converted voice.

    Two fields decide whether converting twice equals converting once: the AMS a
    DX7 reads comes from the supplement whenever it is not zero (R1), and the pitch
    EG range decides the factor (R2).  So the ACED written beside a converted voice
    carries the AMS the conversion produced — it is in the converted 128 bytes — and
    the DX7's own range, which is what the DX7II encodes as 0.  Every other field is
    the source's: those are what say what the voice asked for and a DX7 cannot hold.
    """
    out = bytearray(supplement.raw)
    for operator in range(1, 7):
        offset = (6 - operator) * 17 + 13
        supplement.supplement_field(f"ams_op{operator}").set(out, raw[offset] & 0x03)
    supplement.supplement_field("pitch_eg_range").set(out, 0)
    return bytes(out)


def single_voice_message(raw: bytes, supplement: bytes | None = None) -> bytes:
    """One voice as a file: the VCED, and the ACED beside it when the voice has one.

    163 bytes for a voice on its own — what a DX7 sends and accepts, and what a
    DX7II can read as voice data — and 220 for a pair including the documented
    49-byte expanded additional edit buffer
    (docs/instrument/sysex-files.md §5).  The ACED is what lets the file explain its own
    conversion: read back without it, the same bytes can only say `on a DX7: ?`,
    because the file does not hold the parameters that decide the verdict.
    """
    vced = dx7.unpack_vced(raw)
    messages = [
        b"\xf0\x43\x00\x00\x01\x1b" + vced + bytes([sysex.checksum(vced), sysex.EOX])
    ]
    if supplement is not None:
        supplement = dx7.unpack_aced(supplement)
        messages.append(
            b"\xf0\x43\x00\x05\x00\x31"
            + supplement
            + bytes([sysex.checksum(supplement), sysex.EOX])
        )
    message = b"".join(messages)
    if not sysex.parse(message).ok:
        raise ValueError(
            "generated single voice file failed framing/size/checksum validation"
        )
    return message


def voice_selection(bundle: Bundle, slots: set[int] | None = None) -> list:
    """The voices a `--voices` run asked for: the slots, and nothing else.

    One function for the selection, because two callers need the same answer: the
    converter, which writes the files, and the report, which says how many voices
    those files carry.  A second copy of this rule would drift the day one of them
    changed.

    There is no filter on the portability verdict, on purpose: a lossy voice
    is the reason this verb exists, not a reason to leave it out, and "which voices
    survive exactly" is a question for `show voice`, one verb away.
    """
    _validate_source(bundle)
    if not bundle.voices:
        if bundle.standalone_supplements:
            raise SupplementWithoutVoice(len(bundle.standalone_supplements))
        raise SourceError("no voice in this source: there is nothing to convert")
    # Validate the whole source before filtering. A VCED may stand alone, but
    # an unassigned ACED must not disappear from an otherwise successful export.
    supplements = len(bundle.standalone_supplements)
    paired = bundle.paired_aced_count
    if supplements > paired:
        raise UnmatchedSupplements(len(bundle.voice_dumps), supplements, supplements - paired)
    return [voice for voice in bundle.voices if _selected(voice, slots)]


def _voice_row(
    bundle,
    voice,
    filename,
    raw,
    notes,
    supplement,
    duplicate: tuple[int, int] | None = None,
) -> dict:
    """One voice of the register: where it ended up, and what it cost."""
    lost = []
    if supplement:
        for field, value, default in supplement.changed():
            if field.name not in dx7.REMAPPED_FIELDS:
                lost.append((field.name, value, field.render(value), default, field.dx7))
    return {
        "file": filename,
        "position": voice.position,
        "slot": voice.global_slot,
        "standalone": voice.standalone,
        "name": voice.name,
        "portability": (
            supplement.portability().describe() if supplement
            else "unknown - supplement absent"
        ),
        "notes": notes,
        "lost": lost,
        "duplicate": duplicate,
        "controller_rows": _controller_transfer_rows(supplement),
        "function_params": dx7.function_parameters(supplement),
        "no_equivalent": _no_equivalent(supplement),
        "has_supplement": supplement is not None,
    }


def _joined_block(
    label: str, items: list[str], width: int = 76, column: int = 0
) -> list[str]:
    """One field whose value is a `·`-joined list, wrapped between the items.

    `split point C4` is one setting: a break between the two words makes the file
    say `split point` on one line and `C4` on the next, which reads like two
    settings and leaves the value unlabelled.
    """
    column = column or len(label) + 2
    rows: list[str] = []
    current = ""
    for item in items:
        candidate = f"{current} · {item}" if current else item
        if current and len(candidate) > width - column:
            rows.append(current)
            current = item
        else:
            current = candidate
    rows.append(current)
    out = [f"{label:<{column}}{rows[0]}"]
    out += [" " * column + row for row in rows[1:]]
    return out


def _signed(value: int) -> str:
    """`+12`, `-3`, and `0` — a sign says a direction, so zero does not carry one."""
    return f"{value:+d}" if value else "0"


def _voice_where(row: dict) -> str:
    """A missing supplement does not identify the source instrument."""
    if row["standalone"]:
        return f"position {row['position']} of the file (a voice dump has no slot number)"
    machine = "DX7II" if row["has_supplement"] else "source"
    return f"{machine} slot {row['slot']} · position {row['position']} in its bank"


def _slot_listing(slots: set[int] | None) -> str:
    """`--slot 3 --slot 40`, the way the reader has to write it again."""
    return " ".join(f"--slot {number}" for number in sorted(slots or ()))


def _selected(voice, slots: set[int] | None) -> bool:
    """`--slot`: the DX7II slot in a bank, the position in a voice dump."""
    if slots is None:
        return True
    return (voice.position if voice.standalone else voice.global_slot) in slots


def voice_number_word(bundle: Bundle) -> str:
    """`slot` or `position`: what a number of `--slot` means in *this* file.

    A DX7II bank numbers its voices in DX7II slots, and a DX7 bank in DX7 slots — the
    numbers the instrument shows.  A **voice dump** has no slot number at all: the model
    says so (`dx7.Voice.global_slot`), the register says so in the row of the voice, so
    the line above that row must not say `slot 1`.  The two words are the file's, not
    the tool's.
    """
    return "slot" if bundle.voice_banks else "position"


def _asked(
    bundle: Bundle, slots: set[int] | None, word: str | None = None
) -> list[tuple[str, str]]:
    """The row that names the slots a register was asked for, or nothing.

    The register is the document that travels away from the run, so a register of
    three voices has to say that three were asked for and not that the file holds
    three: `what this does not claim` says the rest.  The row is absent when the run
    took the whole file, because a filter that took nothing away is not a fact about
    the file.
    """
    parts: list[str] = []
    if slots:
        numbers = sorted(slots)
        word = word or voice_number_word(bundle)
        if len(numbers) > 1:
            word += "s"
        parts.append(f"{word} " + ", ".join(str(number) for number in numbers))
    return [("asked for", " · ".join(parts))] if parts else []


def _voice_file_note(rows: list[dict]) -> list[str]:
    """Explain what the DX7 reads without implying the companion ACED was discarded."""
    paired = sum(row["has_supplement"] for row in rows)
    if not paired:
        return []
    if paired != len(rows):
        contents = "Only voices with a source supplement have an ACED alongside the VCED."
    elif len({row["file"] for row in rows}) == 1:
        contents = "The exported file contains both VCED and ACED."
    else:
        contents = "Each exported voice file contains both VCED and ACED."
    return [
        *_prose(contents + " The DX7 uses the VCED voice data. The accompanying ACED "
                "retains the DX7II supplement, with AMS and pitch EG range adjusted.", 76),
        "",
        *_prose("Settings listed as lost are unavailable in the DX7 voice, "
                "not necessarily absent from the exported file.", 76),
        "",
    ]


def _conversion_context(
    factors: tuple[float, ...], has_supplement: bool, *, source_has_supplement: bool = False,
) -> list[tuple[str, str]]:
    if not has_supplement:
        caveat = (
            "None of the exported voices has a matching DX7II supplement. Their voice "
            "data is exported unchanged. No AMS or pitch EG remapping is applied. "
            "DX7II-specific losses cannot be determined for these voices."
            if source_has_supplement else NOTHING_TO_REMAP
        )
        return [("what this does not claim", caveat)]
    values = ", ".join(f"{f:g}" for f in factors)
    return [("pitch EG table", f"{peg_table(factors)} · {values}"),
            ("what this does not claim", NOT_CLAIMED)]


def voice_register(
    bundle: Bundle,
    rows: list[dict],
    factors: tuple[float, ...],
    function_params: str = DEFAULT_FUNCTION_PARAMS,
    slots: set[int] | None = None,
) -> str:
    """The register of a ``--voices`` run: which file holds which voice.

    Plain text with no markup, like the bank report
    (docs/tool/convert-requirements.md §5.1): a title under its own
    rule, aligned ``label  value`` blocks, the numbers the tool prints.  **One
    register for the run**, because every file holds one voice and this is the map
    from file to provenance.  The bank reports are one per bank for the opposite
    reason: there the voices of a file share one numbering, which restarts at 1.
    """
    files = sorted({row["file"] for row in rows})
    has_supplement = any(row["has_supplement"] for row in rows)
    title = f"{bundle.path.stem} — the voices, one DX7 file each"
    lines = [
        title,
        "=" * len(title),
        "",
        *_field_block([
            ("source dump", bundle.path.name),
            *_asked(bundle, slots),
            ("voices exported", str(len(rows))),
            ("files written", str(len(files))),
            *_conversion_context(
                factors, has_supplement, source_has_supplement=is_dx7ii_source(bundle),
            ),
            *[
                (f"not carried over ({name})", reason)
                for name, reason in not_carried(bundle)
            ],
            (
                "controller context" if function_params == "off" else "function settings",
                function_params_caveat(function_params),
            ),
        ]),
        "",
        *_voice_file_note(rows),
        "Each file holds one voice and no slot number. This register records where",
        "each voice came from. `dxconvey show voice FILE` draws its sheet.",
        "",
    ]
    setting_blocks = None
    if function_params != "off":
        # one entry per *file*, in the order the file names give — which is the order
        # of the parameter change file too, and the reason the register can say which
        # block belongs to which voice (`convert_voices` sorts by file name as well)
        ordered = [
            row
            for name in files
            for row in rows
            if row["file"] == name and not row["duplicate"]
        ]
        settings = function_param_settings([
            (row["has_supplement"], row["function_params"], row) for row in ordered
        ])
        if function_params == "sysex" and not settings:
            lines += _prose(
                "No parameter change file is written: the dump has no DX7II "
                "supplement, so the settings of these voices are unknown.", 76,
            ) + [""]
        elif function_params == "sysex":
            lines += textwrap.wrap(
                f"This run asks for {plural(len(settings), 'setting')}, one parameter "
                "change file each, fourteen messages a file. Send the file named for "
                "the voice about to be played, and only that one: a DX7 holds one set "
                "at a time.",
                76,
                break_on_hyphens=False,
            ) + [""]
        else:
            lines += _prose(
                "Settings to recreate are listed with each file below. A DX7 holds "
                "one set at a time, so check the settings when switching sounds.", 76,
            ) + [""]
        lines += [*_prose(FUNCTION_SETTINGS_KEY, 76), ""]
        folder = f"{bundle.path.stem}_voices--function-params"
        setting_blocks = {
            (bool(members[0]["has_supplement"]), tuple(item.value for item in params)):
                setting_file(folder, number, len(settings))
            for number, (params, members) in enumerate(settings, 1)
        }
    blocks: list[tuple[str, list[tuple[str, str]], dict]] = []
    for filename in files:
        members = [row for row in rows if row["file"] == filename]
        block = [("voice", members[0]["name"])]
        for row in members:
            block.append(("where", _voice_where(row)))
            if row["duplicate"] is not None:
                position, slot = row["duplicate"]
                same = (
                    f"position {position} of the file"
                    if not slot
                    else f"slot {slot} (position {position} in its bank)"
                )
                block.append((
                    "identical to",
                    f"{same}: same name, same bytes — one file, not two",
                ))
        blocks.append((filename, block, members[0]))
    # One label column for provenance and conversion evidence across the register.
    column = max(
        (len(label) for _, block, row in blocks
         for label, _ in [*block, *_conversion_rows(row)]), default=0,
    ) + 2
    for filename, block, row in blocks:
        lines += [filename, "", *_field_block(block, indent="    ", column=column), ""]
        lines.extend(_voice_detail_lines(
            row, function_params, setting_blocks, column=column, indent="    ",
        ))
    return "\n".join(lines)


def convert_voices(
    bundle: Bundle,
    out: Path,
    factors: tuple[float, ...] = DEFAULT_PEG_FACTORS,
    *,
    slots: set[int] | None = None,
    function_params: str = DEFAULT_FUNCTION_PARAMS,
) -> list[Path]:
    """One file per voice, named after the voice, plus one register of the run.

    The collision rules are the contract's (docs/tool/convert-requirements.md §5):

    * same name **and** same content (voice plus supplement) is *the same sound*,
      and gets **one** file — the register says which position shares it;
    * same name with different content is two sounds and gets two files, the second
      with a progressive suffix;
    * nothing is overwritten.

    ``slots`` picks voices the way `show voice --slot` does — the DX7II slot in a
    bank, the position in a file that has no slots.  A voice that loses something on
    a DX7 is written anyway and flagged in its own sheet: the loss is what the report
    is for, not a reason to leave the voice out.

    A voice of a bank is named by the slot it came from; a voice of a single voice
    dump has no slot number and the register says so (docs/instrument/sysex-files.md §4).
    """
    chosen = voice_selection(bundle, slots)
    if not chosen:
        raise SourceError(
            f"no voice matches {_slot_listing(slots)}: "
            f"this source holds {plural(len(bundle.voices), 'voice')}"
        )

    stem = bundle.path.stem
    artifacts: list[tuple[Path, bytes]] = []
    written: dict[tuple[str, tuple[bytes, bytes]], str] = {}
    owners: dict[tuple[str, tuple[bytes, bytes]], tuple[int, int]] = {}
    bases: dict[str, str] = {}  # case-folded slug -> the slug of the first voice
    used: set[str] = set()
    rows: list[dict] = []
    for voice in chosen:
        supplement = bundle.supplement_for(voice)
        raw, notes = convert_voice(voice, supplement, factors)
        slug = voice_slug(voice.name)
        folded = slug.casefold()
        key = (folded, bundle.voice_key(voice))
        if key in written:
            # The same sound under the same name: one file, and the register is
            # where the second position is written down.
            rows.append(
                _voice_row(
                    bundle, voice, written[key], raw, notes, supplement,
                    duplicate=owners[key],
                )
            )
            continue
        # The suffix numbers the clash on the first voice's name, not on this
        # one: `LAMENTS` and `Laments` are one name to a filesystem, and the two
        # files then read as one name with a suffix instead of two spellings.
        base = bases.setdefault(folded, slug)
        # Re-exporting a VCED should not append its own name a second time.
        named = stem.casefold() == folded or stem.casefold().endswith(f"_{folded}")
        root = stem if voice.standalone and named else f"{stem}_{base}"
        count = 0
        while True:
            count += 1
            candidate = f"{root}.syx" if count == 1 else f"{root}-{count}.syx"
            if candidate.casefold() not in used:
                break
        written[key] = candidate
        owners[key] = (voice.position, voice.global_slot)
        used.add(candidate.casefold())
        artifacts.append((
            out / candidate,
            single_voice_message(
                raw, converted_supplement(supplement, raw) if supplement else None
            ),
        ))
        rows.append(_voice_row(bundle, voice, candidate, raw, notes, supplement))
    # Assign names in source order, then publish unique voices in register order.
    artifacts.sort(key=lambda artifact: artifact[0].name)
    artifacts.append((
        out / f"{stem}_voices.txt",
        (
            voice_register(
                bundle, rows, factors, function_params, slots
            ) + "\n"
        ).encode("utf-8"),
    ))
    if function_params == "sysex":
        by_file = {row["file"]: row for row in rows if not row["duplicate"]}
        ordered = [row for _, row in sorted(by_file.items())]
        settings = function_param_settings([
            (row["has_supplement"], row["function_params"], None) for row in ordered
        ])
        artifacts.extend(
            (out / name, content)
            for name, content in _setting_files(f"{stem}_voices--function-params", settings)
        )
    return _write(out, artifacts)


def _supplement_of(bundle: Bundle, row: dict) -> "dx7.Supplement | None":
    """The supplement of the voice a register row describes, by its coordinates."""
    for voice in bundle.voices:
        if voice.position == row["position"] and voice.global_slot == row["slot"]:
            return bundle.supplement_for(voice)
    return None


def performance_folder(stem: str, performance) -> str:
    """``mybank_31-E.PIANO-1``: the slot as the DX7II shows it, and the name."""
    return f"{stem}_{performance.slot}-{voice_slug(performance.name)}"


def _performance_settings_note(rows: list[dict]) -> str:
    """What `function-params.syx` in a performance folder holds, in one sentence.

    A dual performance whose two voices ask for the same fourteen values gives one
    block; two different voices give two, and then the reader has to know which to
    send.  The count is measured, not assumed, so the sentence cannot say "one block"
    beside a 196-byte file of two.
    """
    settings = function_param_settings([
        (row["has_supplement"], row["function_params"], row) for row in rows
    ])
    subject = "this voice" if len(rows) == 1 else "these two voices"
    unknown = [row["name"] for row in rows if not row["has_supplement"]]
    if unknown:
        note = (
            "No DX7 function setting is known for " + " and ".join(unknown)
            + ": the dump has no DX7II supplement for it, and no parameter change "
            "file is written."
        )
        if not settings:
            return note
        name = next(row["name"] for row in rows if row["has_supplement"])
        return (
            f"The file {setting_file('function-params', 1, 1)} in this folder holds the "
            f"settings of {name} only. {note}"
        )
    if len(settings) == 1:
        return (
            f"The file {setting_file('function-params', 1, 1)} in this folder holds the "
            f"DX7 function settings proposed for {subject}: fourteen messages, the set "
            "a DX7 holds for the whole instrument. Send it before playing."
        )
    which = ", ".join(
        f"{setting_file('function-params', number, len(settings))} for {row['name']}"
        for number, (_, members) in enumerate(settings, 1) for row in members
    )
    return (
        "The function-params folder here holds the DX7 function settings proposed "
        f"for {subject}, one file per voice ({which}). A DX7 holds one set at a "
        "time: send only the file of the voice being played."
    )


def _performance_not_recreated(performance) -> list[tuple[str, str]]:
    """The active performance settings two DX7s have no place for.

    Only what does something: a pan that neither moves nor separates, a total
    volume of 99 and a sustain pedal on every playing voice are not losses.
    """
    rows: list[tuple[str, str]] = []
    single = performance.layer_mode == 0
    if report.pan_is_active(performance):
        moving = " · pan EG moves" if report.pan_eg_moves(performance) else ""
        rows.append(("Pan", report.pan_line(performance) + moving))
    if performance.eg_forced_damping:
        rows.append(("EG forced damping", "on"))
    if performance.total_volume != 99:
        rows.append(("Total volume", f"{performance.total_volume} (the DX7II performance level)"))
    playing = 1 if single else 3
    if performance.sustain_foot_switch & playing != playing:
        rows.append((
            "Sustain pedal",
            f"acts on {report._voices_tag(performance.sustain_foot_switch & playing)} only",
        ))
    assign = dx7.FOOT_SWITCH_ASSIGN[performance.foot_switch_assign]
    if assign in ("key hold", "soft") and performance.foot_switch & playing:
        extra = f" · range {performance.soft_pedal_range}" if assign == "soft" else ""
        rows.append((
            "Foot switch",
            f"{assign} on {report._voices_tag(performance.foot_switch & playing)}{extra}",
        ))
    return rows


def performance_register(
    bundle: Bundle,
    performance,
    files: list[tuple[str, str]],
    rows: list[dict],
    factors: tuple[float, ...],
    function_params: str = DEFAULT_FUNCTION_PARAMS,
) -> str:
    """How to play one performance on a DX7, voice by voice.

    The performance layer is what a DX7 does not have at all: this file says what
    the DX7II did with the voices — which of them plays which keys, and how they
    are detuned and balanced — so that a player can rebuild it with two
    instruments, one bank each (docs/tool/dx7ii-to-dx7-conversion.md §5.3).
    """
    title = f'performance {performance.slot} "{performance.name}" — {performance.mode}'
    # the title already says the mode, and in `single` there is no voice B for a
    # note shift to belong to: the row would be a setting that does nothing
    setting = [f"note shift A {_signed(performance.note_shift_a - 24)}"]
    if performance.mode != "single":
        setting.append(f"note shift B {_signed(performance.note_shift_b - 24)}")
    setting.append(f"volume balance {_signed(performance.volume_balance - 50)}")
    if performance.mode == "dual":
        setting.append(f"dual detune {performance.dual_detune}")
    if performance.mode == "split":
        # the split point is the setting that matters; whether a stored dual detune
        # also sounds is unresolved (docs/tool/performance-display.md)
        setting.append(f"split point {dx7.note_name(performance.split_point)}")
        if performance.dual_detune:
            setting.append(
                f"dual detune {performance.dual_detune} "
                "(whether it sounds in a split is not established)"
            )
    # The intonation is named the way the sheet names it — stored table, root,
    # voices, or `off` when the switch is 0 — and a tuning in effect is one more
    # thing a DX7 cannot carry: the mk1 has no micro tuning at all.
    tuning = report.tuning_summary(
        performance, in_file=bundle.has_micro_tuning(performance.microtuning_table)
    )
    lost_tuning = (
        "the intonation: a DX7 has no micro tuning"
        if performance.microtuning_active
        and 0 < performance.microtuning_table < dx7.USER_MICRO_TUNINGS[0]
        else None
    )
    unknown_tuning = performance.microtuning_active and lost_tuning is None
    # every row of the head shares one label column: `voice A`, `setting`, `tuning`
    head_column = max(len("voice A"), len("setting"), len("tuning")) + 2
    lines = [
        title,
        "=" * len(title),
        "",
        *_field_block(
            [
                (f"voice {tag}", f"slot {slot} · {name} · {filename}")
                for tag, (name, filename), slot in zip(
                    ("A", "B"),
                    [(row["name"], row["file"]) for row in rows],
                    [row["slot"] for row in rows],
                )
            ],
            column=head_column,
        ),
        *_joined_block("setting", setting, column=head_column),
        *_field_block(
            [("tuning", tuning)] + ([("lost", lost_tuning)] if lost_tuning else [])
            + ([("unknown", "Actual pitch differences have not been verified; a DX7 voice "
                 "file cannot restore this tuning setup.")] if unknown_tuning else []),
            column=head_column,
        ),
        *(
            # the folder holds the blocks of these two voices, and a file nothing names
            # is a file a musician will not send — nor one whose block cannot be found
            [
                "",
                *textwrap.wrap(
                    _performance_settings_note(rows),
                    74,
                    break_on_hyphens=False,
                ),
            ]
            if function_params == "sysex"
            else []
        ),
        "",
    ]
    slider_rows = report.slider_transfer_rows(performance)
    if slider_rows:
        lines += [*_field_block(slider_rows, column=head_column), ""]
    lines += _voice_file_note(rows)
    lines += [*_prose(function_params_caveat(function_params), 76), ""]
    blocks = None
    if function_params != "off":
        settings_rows = rows
        if function_params == "sysex":
            wanted = function_param_settings([
                (row["has_supplement"], row["function_params"], row)
                for row in settings_rows
            ])
            blocks = {
                (members[0]["has_supplement"], tuple(item.value for item in params)):
                    setting_file("function-params", index, len(wanted))
                for index, (params, members) in enumerate(wanted, 1)
            }
        lines += [*_prose(FUNCTION_SETTINGS_KEY, 76), ""]
    conversion_column = _conversion_column(rows)
    for tag, row in zip(("A", "B"), rows):
        # Draw the same converted VCED+ACED pair that the folder receives, not
        # the source voice or an assumed DX7II setup.
        converted = Bundle.from_bytes(
            single_voice_message(*_converted_voice(bundle, row["slot"], factors)),
            path=row["file"],
        )
        origin = "DX7II" if row["has_supplement"] else "source"
        lines += [report.render_voice(
            converted, converted.voices[0],
            title=f"VOICE {tag} ({origin} {row['slot']}) · {row['name']}",
        ), ""]
        lines.extend(_voice_detail_lines(
            row, function_params, blocks, column=conversion_column, indent="    ",
        ))
    missing = _performance_not_recreated(performance)
    if missing:
        width = max(len(label) for label, _ in missing) + 2
        lines += ["No DX7 equivalent for the performance", "─" * 68, "",
                  *_field_block(missing, column=width), ""]
    shift_a, shift_b = performance.note_shift_a - 24, performance.note_shift_b - 24
    if performance.mode == "single":
        shift = f" The note shift ({_signed(shift_a)}) is one of them." if shift_a else ""
        caveat = (
            "on a DX7: one instrument (or one Dexed instance) and the voice file "
            "above. A DX7 has no performance layer: apply the applicable settings "
            "above separately; loading the voice does not recreate an active slider assignment."
            + shift
        )
    else:
        by_hand = (
            f"the balance ({_signed(performance.volume_balance - 50)}) and the detune "
            f"({_signed(performance.dual_detune)})"
            if performance.mode == "dual"
            else f"the balance ({_signed(performance.volume_balance - 50)}) and the "
            f"split point ({dx7.note_name(performance.split_point)})"
        )
        if shift_a or shift_b:
            by_hand += f", with the note shift (A {_signed(shift_a)}, B {_signed(shift_b)}),"
        caveat = (
            "on a DX7: two instruments (or two Dexed instances), one bank each, and "
            f"set {by_hand} by hand, because a DX7 has no performance layer at all."
        )
    lines += textwrap.wrap(caveat, width=78)
    return "\n".join(lines)


def performance_selection(
    bundle: Bundle, slots: set[int] | None = None
) -> list:
    """The programmed performances of this source, or the ones the slots name.

    One function for the selection, because two callers need the same answer: the
    converter, which writes a folder each, and the report, which says how many the run
    holds (`2 folders, one per performance · slots 1, 2`).  The empty slots of a bank
    are not performances: they are the absence of one.
    """
    _validate_source(bundle)
    # the bank records only: `performances` writes a 32-slot `PMEM`, and a performance
    # of the edit buffer has no slot to be written into
    performances = [
        perf
        for bank in bundle.performance_banks
        for perf in bank.performances
        if not perf.is_init
    ]
    if not performances:
        # which file shape was read matters: a voice dump has no performance bank at
        # all, and "no programmed performance" would send the reader looking for one
        if not bundle.performance_banks:
            unread = unread_blocks(bundle)
            if unread:
                # a performance this package recognises and does not read is not the
                # same file as one that carries no performance at all
                raise SourceError(
                    "this source holds no DX7II performance bank: it holds "
                    + ", ".join(unread)
                    + ", which dxconvey recognises and does not read"
                )
            shape = (
                "holds a single voice and no performance bank"
                if bundle.voice_dumps and not bundle.voice_banks
                else "holds no performance bank"
            )
            raise SourceError(
                f"this source {shape}: `performances` has nothing to write"
            )
        raise SourceError(
            "no programmed performance in this source: `performances` has nothing "
            "to write"
        )
    if slots is None:
        return performances
    total = len(performances)
    chosen = [perf for perf in performances if perf.slot in slots]
    if not chosen:
        raise SourceError(
            f"no performance matches {_slot_listing(slots)}: this source holds "
            f"{plural(total, 'performance')}"
        )
    return chosen


def convert_performances(
    bundle: Bundle,
    out: Path,
    factors: tuple[float, ...] = DEFAULT_PEG_FACTORS,
    *,
    slots: set[int] | None = None,
    function_params: str = DEFAULT_FUNCTION_PARAMS,
) -> list[Path]:
    """One folder per performance: the voices it plays, and how to play it.

    A performance is a *pointer* — a mode, voice A and voice B — so this is the
    granularity where the performance itself is handed over: the folder holds the
    voice files it needs (one in `single`, two in `dual` and `split`) and a
    register that says what the DX7II did with them.  A DX7 has no performance
    layer, so the register is the deliverable and the caveat is inside it.

    ``slots`` picks performances by their bank slot (1-32, the number the DX7II
    shows).  A performance whose voice loses something on a DX7 goes out anyway, and
    its register says what the DX7 will not do: leaving it out would hide exactly the
    case this verb exists for.
    """
    performances = performance_selection(bundle, slots)

    stem = bundle.path.stem
    artifacts: list[tuple[Path, bytes]] = []
    index: list[tuple[str, str, str]] = []
    for performance in performances:
        folders: list[tuple[str, str]] = []
        rows: list[dict] = []
        for tag, slot in zip(("a", "b"), performance.voice_slots):
            voice = bundle.voice_at(slot)
            if voice is None:
                raise SourceError(
                    f"performance {performance.slot} points at voice {slot}, which "
                    "this file does not hold"
                    + ("" if slots is not None else
                       "; --slot exports the performances whose voices are here")
                )
            supplement = bundle.supplement_for(voice)
            raw, notes = convert_voice(voice, supplement, factors)
            folders.append((f"{voice.name}", f"voice-{tag}_{slot}-{voice_slug(voice.name)}.syx"))
            rows.append(_voice_row(bundle, voice, folders[-1][1], raw, notes, supplement))
        folder = performance_folder(stem, performance)
        for (_, name), row, voice_slot in zip(folders, rows, performance.voice_slots):
            artifacts.append((
                out / folder / name,
                single_voice_message(
                    *_converted_voice(bundle, voice_slot, factors)
                ),
            ))
        artifacts.append((
            out / folder / "register.txt",
            (performance_register(
                bundle, performance, folders, rows, factors, function_params
            ) + "\n").encode("utf-8"),
        ))
        if function_params == "sysex":
            supplements = [
                bundle.supplement_for(bundle.voice_at(slot))
                for slot in performance.voice_slots
            ]
            settings = function_param_settings([
                (supplement is not None, dx7.function_parameters(supplement), None)
                for supplement in supplements
            ])
            artifacts.extend(
                (out / folder / name, content)
                for name, content in _setting_files("function-params", settings)
            )
        index.append((
            f"{folder}/",
            performance.mode,
            " · ".join(
                f"voice {tag.upper()} {slot}" for tag, slot in
                zip(("a", "b"), performance.voice_slots)
            ),
        ))
    index_name = f"{stem}_performances.txt"
    artifacts.append((
        out / index_name,
        (
            _performances_index(
                bundle, index, factors, function_params, slots
            ) + "\n"
        ).encode("utf-8"),
    ))
    return _write(out, artifacts)


def _converted_voice(bundle: Bundle, slot: int, factors) -> tuple[bytes, "bytes | None"]:
    """The converted bytes of one voice and its supplement, for `--performances`."""
    voice = bundle.voice_at(slot)
    supplement = bundle.supplement_for(voice)
    raw, _ = convert_voice(voice, supplement, factors)
    return raw, converted_supplement(supplement, raw) if supplement else None


def _performances_index(
    bundle: Bundle,
    index: list[tuple[str, str, str]],
    factors: tuple[float, ...],
    function_params: str,
    slots: set[int] | None = None,
) -> str:
    """One line per performance folder: the way into a tree of folders."""
    title = f"{bundle.path.stem} — the performances, one folder each"
    width = max((len(folder) for folder, _, _ in index), default=24)
    lines = [
        title,
        "=" * len(title),
        "",
        *_field_block([
            ("source dump", bundle.path.name),
            *_asked(bundle, slots, word="slot"),
            ("performances exported", str(len(index))),
            ("folders written", str(len(index))),
            *_conversion_context(factors, is_dx7ii_source(bundle)),
        ]),
        "",
        "Every folder holds the voice files of one performance and a register that",
        "says how to play it: a performance is a pointer, and a DX7 has no layer to",
        "put one in.",
        "",
    ]
    for folder, mode, voices in index:
        lines.append(f"    {folder:<{width}}  {mode:<6} {voices}")
    return "\n".join(lines)
