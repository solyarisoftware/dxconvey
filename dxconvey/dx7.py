"""Record level decoders: DX7 voice (128 B), DX7II supplement (35 B),
DX7II performance (51 B).

Layouts
-------
* ``VMEM`` 128-byte voice: per Ewan Macpherson's "DX7 Data Format" (the packing
  table in Dexed ``doc/sysex-format.txt``), confirmed by MK2toMK1
  ``units/untDX7Voice.pas``.  The whole packing is cross-checked against Dexed's
  own ``Cartridge::packProgram`` / ``unpackProgram`` (``source/PluginData.cpp``):
  the two agree field by field
  (``tests/test_dx7.py::test_the_packing_matches_dexed``).
* ``AMEM`` 35-byte supplement and ``PMEM`` 51-byte performance: MK2toMK1
  ``units/untDX7IISupplement.pas`` and ``units/untDX7IIPerformance.pas``.
  For these two the field names come from that source; the ones marked
  ``verified=False`` have not been cross-checked against data yet.
* ``INIT_VOICE`` / ``INIT_PERFORMANCE`` templates: the factory initialisation
  records as they recur, byte for byte, in the unused slots of DX7II All-Data
  dumps -- see ``tests/test_dx7.py``.  The voice template matches
  the ``(INIT)`` column of the DX7 Owner's Manual §5-1 (EG 99/99/99/0, break
  point C3 = 39, both scaling depths 0, rate scaling 0, output level 0 except
  OP1 = 99, algorithm 1, feedback 0, oscillator key sync on, LFO 35/0/triangle,
  pitch mod sens 3, transpose 24).
* The 155-byte ``VCED`` (single voice dump) is not a separate layout: it is the
  same voice, unpacked.  ``unpack_vced`` / ``pack_vced`` below transcribe
  Dexed's ``unpackProgram`` / ``packProgram`` and are the shape ``convert --voices``
  writes (``docs/tool/dx7ii-to-dx7-conversion.md`` §1.2, §5.2).
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Optional

from .text import plural

VOICE_SIZE = 128
SUPPLEMENT_SIZE = 35  # one packed AMEM record
ACED_SIZE = 49  # Yamaha MIDI Technical Data and Charts p. 12

# Expanded edit-buffer order: parameter numbers 0-38, then 64-73.
# The reserved address gap is not padding in the 49-byte bulk payload.
_ACED_NAMES = (
    *(f"scaling_mode_op{op}" for op in range(6, 0, -1)),
    *(f"ams_op{op}" for op in range(6, 0, -1)),
    "pitch_eg_range", "lfo_trigger", "pitch_eg_by_velocity", "poly_mode",
    "pitch_bend_range", "pitch_bend_step", "pitch_bend_mode", "random_pitch",
    "portamento_mode", "portamento_step", "portamento_time",
    "mod_wheel_pitch_mod", "mod_wheel_ampl_mod", "mod_wheel_eg_bias",
    "foot1_pitch_mod", "foot1_ampl_mod", "foot1_eg_bias", "foot1_volume",
    "breath_pitch_mod", "breath_ampl_mod", "breath_eg_bias", "breath_pitch_bias",
    "aftertouch_pitch_mod", "aftertouch_ampl_mod", "aftertouch_eg_bias", "aftertouch_pitch_bias",
    "pitch_eg_rate_scaling_depth", "foot2_pitch_mod", "foot2_ampl_mod",
    "foot2_eg_bias", "foot2_volume", "midi_pitch_mod", "midi_ampl_mod",
    "midi_eg_bias", "midi_volume", "unison_detune_depth", "foot_ctrl_as_cs1",
)
ACED_OFFSETS = {name: index for index, name in enumerate(_ACED_NAMES)}
ACED_OFFSETS["unison"] = ACED_OFFSETS["poly_mode"]
PERFORMANCE_SIZE = 51
PERFORMANCE_BANK_SIGNATURE = b"LM  8973PM"
#: the same performance **before** it is stored in a bank: the edit-buffer block, `PCED`
PERFORMANCE_EDIT_SIGNATURE = b"LM  8973PE"

#: Factory initialisation voice, as a DX7II dump stores it.
#: The tag of a statement that holds on both machines, and of one that holds only on
#: the DX7II.  The tag is the code's verdict, printed where the statement is,
#: so an answer about the machine cannot be silent about *which* machine it describes.
BOTH = "[both]"
DX7II_ONLY = "[DX7II only]"

#: The family the tags are about: the six-operator line, whose voice data the DX7 and
#: the DX7II share and which the TX802 carries as its rack version.
FAMILY = "the six-operator line"


INIT_VOICE = bytes.fromhex(
    "6363636363636300270000003800000200"
    "6363636363636300270000003800000200"
    "6363636363636300270000003800000200"
    "6363636363636300270000003800000200"
    "6363636363636300270000003800000200"
    "6363636363636300270000003800630200"
    "63636363323232320008230000003118494e495420564f494345"
)

#: Factory initialisation supplement (AMEM) record.
INIT_SUPPLEMENT = bytes.fromhex(
    "00 00 00 00 00 08 00 00 00 00 00 "
    "00 00 00 00 00 00 00 00 32 00 00 "
    "00 32 00 00 00 00 00 00 00 00 00 00 00"
)

#: Factory initialisation performance record (named "INIT PERF").
INIT_PERFORMANCE = bytes.fromhex(
    "010000000000003c0003010300181832630000000100006363636332323232"
    "494e495420504552462020202020202020202020"
)

LFO_WAVEFORMS = ("triangle", "saw down", "saw up", "square", "sine", "sample&hold")


def _printable(chunk: bytes) -> str:
    return "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)


def _name(chunk: bytes) -> str:
    return _printable(chunk).rstrip()


def sha1(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def voice_heading(voice: "Voice") -> str:
    """How a report names a voice: ``VOICE 12 · Name``, or ``VOICE · Name``.

    A voice of a bank is named by the slot the DX7II displays, which is what a
    reader of a sheet matches against the instrument.  A voice that came from a
    single voice dump has no slot number, and a number there would be a claim the
    file does not make (docs/instrument/sysex-files.md §4); ``slot_label`` prints ``-`` in the
    tables, and this leaves the number out of the heading.
    """
    if voice.global_slot:
        return f"VOICE {voice.global_slot} · {voice.name}"
    return f"VOICE · {voice.name}"


def performance_heading(perf: "Performance") -> str:
    """How a report names a performance: ``PERFORMANCE 3 · Name``, or without a number.

    A performance of a bank is named by the slot the DX7II displays; a performance that
    came alone, in a ``PCED`` message, is the **edit buffer** — the record the instrument
    is playing — and it has no slot number, so the heading leaves it out, exactly as
    `voice_heading` does for a voice of a single voice dump.
    """
    if perf.slot:
        return f"PERFORMANCE {perf.slot} · {perf.name}"
    return f"PERFORMANCE · {perf.name}"


@dataclass
class Voice:
    """One DX7 voice of a VMEM bank (128 bytes, DX7 mk1 format)."""

    raw: bytes
    index: int  # 0-based slot inside its bank
    bank: int  # 0-based bank number
    operators: list[dict] = field(default_factory=list)
    algorithm: int = 0
    feedback: int = 0
    oscillator_sync: bool = False
    lfo_speed: int = 0
    lfo_delay: int = 0
    lfo_pitch_mod_depth: int = 0
    lfo_amp_mod_depth: int = 0
    lfo_sync: bool = False
    lfo_waveform: str = ""
    pitch_mod_sensitivity: int = 0
    transpose: int = 0
    pitch_eg_rates: tuple = ()
    pitch_eg_levels: tuple = ()
    name: str = ""
    #: A voice of a single voice dump (a ``0x00`` VCED message): it has no bank
    #: and no slot number, because the file that carried it does not say where it
    #: lives (docs/instrument/sysex-files.md §4, class A).
    standalone: bool = False

    @property
    def hash(self) -> str:
        return sha1(self.raw)

    @property
    def is_init(self) -> bool:
        """True when the slot still holds the factory initialisation voice."""
        return self.raw == INIT_VOICE

    @property
    def global_slot(self) -> int:
        """1-based voice number as displayed by the DX7II (1..64), or 0.

        Only a voice of a bank has one: it is the number the DX7II itself shows,
        and it is *provenance*, not identity — a DX7 bank carries no slot number
        at all (``VoiceBank.position_range``).  A voice that came from a single
        voice dump has none, and that absence is 0; ``slot_label`` prints it as
        ``-``.
        """
        return 0 if self.standalone else self.bank * 32 + self.index + 1

    @property
    def position(self) -> int:
        """1-based position inside the container that holds this voice."""
        return self.index + 1

    @property
    def slot_label(self) -> str:
        """The slot number for a report, and ``-`` when the file carries none."""
        return str(self.global_slot) if self.global_slot else "-"

    def as_dict(self) -> dict:
        return {
            "bank": self.bank + 1,
            "slot": self.index + 1,
            "global_slot": self.global_slot,
            "name": self.name,
            "init": self.is_init,
            "hash": self.hash,
            "algorithm": self.algorithm,
            "algorithm_display": self.algorithm + 1,
            "feedback": self.feedback,
            "oscillator_sync": self.oscillator_sync,
            "transpose": self.transpose,
            "pitch_eg_rates": list(self.pitch_eg_rates),
            "pitch_eg_levels": list(self.pitch_eg_levels),
            "lfo_speed": self.lfo_speed,
            "lfo_delay": self.lfo_delay,
            "lfo_pitch_mod_depth": self.lfo_pitch_mod_depth,
            "lfo_amp_mod_depth": self.lfo_amp_mod_depth,
            "lfo_sync": self.lfo_sync,
            "lfo_waveform": self.lfo_waveform,
            "pitch_mod_sensitivity": self.pitch_mod_sensitivity,
        }


def decode_voice(record: bytes, index: int = 0, bank: int = 0, standalone: bool = False) -> Voice:
    if len(record) != VOICE_SIZE:
        raise ValueError(f"voice record must be {VOICE_SIZE} bytes, got {len(record)}")
    voice = Voice(raw=bytes(record), index=index, bank=bank, standalone=standalone)

    for op in range(6):
        base = op * 17
        chunk = record[base : base + 17]
        voice.operators.append(
            {
                "operator": 6 - op,  # record order is OP6 ... OP1
                "eg_rate_1": chunk[0],
                "eg_rate_2": chunk[1],
                "eg_rate_3": chunk[2],
                "eg_rate_4": chunk[3],
                "eg_level_1": chunk[4],
                "eg_level_2": chunk[5],
                "eg_level_3": chunk[6],
                "eg_level_4": chunk[7],
                "kbd_lev_scl_break_point": chunk[8],
                "kbd_lev_scl_left_depth": chunk[9],
                "kbd_lev_scl_right_depth": chunk[10],
                "kbd_lev_scl_left_curve": chunk[11] & 0x03,
                "kbd_lev_scl_right_curve": (chunk[11] >> 2) & 0x03,
                "osc_detune": (chunk[12] >> 3) & 0x0F,
                "osc_rate_scaling": chunk[12] & 0x07,
                "key_vel_sensitivity": (chunk[13] >> 2) & 0x07,
                "amp_mod_sensitivity": chunk[13] & 0x03,
                "output_level": chunk[14],
                "osc_freq_coarse": (chunk[15] >> 1) & 0x1F,
                "osc_mode": chunk[15] & 0x01,
                "osc_freq_fine": chunk[16],
            }
        )

    voice.pitch_eg_rates = tuple(record[102:106])
    voice.pitch_eg_levels = tuple(record[106:110])
    voice.algorithm = record[110] & 0x1F
    # Byte 111 is `|000|OKS(1)|FB(3)|`: bit 3 is oscillator key sync and bits 0-2
    # are the feedback amount (docs/instrument/dx7ii-sysex-format.md §5, the Yamaha table
    # transcribed in the references, and Dexed's `packProgram`, which writes
    # `(feedback & 7) | ((sync & 1) << 3)`).
    voice.feedback = record[111] & 0x07
    voice.oscillator_sync = bool((record[111] >> 3) & 0x01)
    voice.lfo_speed = record[112]
    voice.lfo_delay = record[113]
    voice.lfo_pitch_mod_depth = record[114]
    voice.lfo_amp_mod_depth = record[115]
    voice.pitch_mod_sensitivity = (record[116] >> 4) & 0x07
    voice.lfo_waveform = LFO_WAVEFORMS[(record[116] >> 1) & 0x07] if (
        (record[116] >> 1) & 0x07
    ) < len(LFO_WAVEFORMS) else f"unknown({(record[116] >> 1) & 0x07})"
    voice.lfo_sync = bool(record[116] & 0x01)
    voice.transpose = record[117]
    voice.name = _name(record[118:128])
    return voice


#: The unpacked single voice dump: 6 operators x 21 bytes, pitch EG 8, algorithm
#: to transpose 10, name 10.  `FO 43 0n 00 01 1B` frames it (163 bytes on the wire).
VCED_SIZE = 155


def _normparm(value: int, maximum: int) -> int:
    """Dexed's ``normparm``: a value beyond the documented range is rescaled.

    It only ever fires on corrupted data (a byte that is not a parameter), and
    is transcribed because it decides whether a round trip is exact.
    """
    if value <= maximum:
        return value
    return int(value / 255 * maximum)


def unpack_vced(record: bytes) -> bytes:
    """The 128-byte packed voice as the 155-byte VCED (the single voice dump).

    Transcribed from Dexed's ``Cartridge::unpackProgram`` (``source/PluginData.cpp``,
    master), which is the same packing as the DX7 Owner's Manual §5-1 parameter
    chart and MK2toMK1's ``untDX7Voice.pas``.  The 128 bytes carry the same
    parameters, bit packed; the VCED gives each parameter a byte of its own.

    The opening ``normparm`` loop of Dexed's function is immediately overwritten
    by the ``memcpy`` that follows it, so the first 11 bytes of an operator are a
    plain copy in both implementations.
    """
    if len(record) != VOICE_SIZE:
        raise ValueError(f"voice record must be {VOICE_SIZE} bytes, got {len(record)}")
    out = bytearray(VCED_SIZE)
    for op in range(6):
        packed, unpacked = op * 17, op * 21
        out[unpacked : unpacked + 11] = record[packed : packed + 11]
        curves = record[packed + 11] & 0x0F
        out[unpacked + 11] = curves & 3  # left curve
        out[unpacked + 12] = (curves >> 2) & 3  # right curve
        detune_rs = record[packed + 12] & 0x7F
        out[unpacked + 13] = detune_rs & 7  # rate scaling
        kvs_ams = record[packed + 13] & 0x1F
        out[unpacked + 14] = kvs_ams & 3  # amplitude modulation sensitivity
        out[unpacked + 15] = (kvs_ams >> 2) & 7  # key velocity sensitivity
        out[unpacked + 16] = record[packed + 14] & 0x7F  # output level
        coarse_mode = record[packed + 15] & 0x3F
        out[unpacked + 17] = coarse_mode & 1  # oscillator mode (0 = ratio)
        out[unpacked + 18] = (coarse_mode >> 1) & 0x1F  # frequency coarse
        out[unpacked + 19] = record[packed + 16] & 0x7F  # frequency fine
        out[unpacked + 20] = (detune_rs >> 3) & 0x7F  # detune
    for i in range(8):
        out[126 + i] = _normparm(record[102 + i] & 0x7F, 99)  # pitch EG
    out[134] = _normparm(record[110] & 0x1F, 31)  # algorithm
    keys_feedback = record[111] & 0x0F
    out[135] = keys_feedback & 7  # feedback
    out[136] = keys_feedback >> 3  # oscillator key sync
    for i in range(4):
        out[137 + i] = record[112 + i] & 0x7F  # LFO speed, delay, pitches
    lfo = record[116] & 0x7F
    out[141] = lfo & 1  # LFO key sync
    out[142] = (lfo >> 1) & 7  # waveform
    out[143] = lfo >> 4  # pitch modulation sensitivity
    out[144] = record[117] & 0x7F  # transpose
    for i in range(10):
        out[145 + i] = record[118 + i] & 0x7F  # name
    return bytes(out)


def pack_vced(vced: bytes, *, op_switch: str = "111111") -> bytes:
    """The 155-byte VCED packed back into the 128-byte voice record.

    Transcribed from Dexed's ``Cartridge::packProgram``.  ``op_switch`` is the
    DX7's operator on/off flag (six characters, ``"0"`` mutes an operator by
    zeroing its output level); the default keeps all six.

    ``pack_vced(unpack_vced(x)) == x`` for voice data written by the instrument:
    the only bits it cannot restore are bits 4-7 of the four 'don't care' fields,
    which the packed form does not carry.
    """
    if len(vced) != VCED_SIZE:
        raise ValueError(f"VCED must be {VCED_SIZE} bytes, got {len(vced)}")
    if len(op_switch) != 6:
        raise ValueError(f"op_switch must be six characters, got {op_switch!r}")
    out = bytearray(VOICE_SIZE)
    for op in range(6):
        packed, unpacked = op * 17, op * 21
        out[packed : packed + 11] = vced[unpacked : unpacked + 11]
        out[packed + 11] = (vced[unpacked + 11] & 3) | ((vced[unpacked + 12] & 3) << 2)
        out[packed + 12] = (vced[unpacked + 13] & 7) | ((vced[unpacked + 20] & 0x0F) << 3)
        out[packed + 13] = (vced[unpacked + 14] & 3) | ((vced[unpacked + 15] & 7) << 2)
        level = 0 if op_switch[op] == "0" else vced[unpacked + 16]
        out[packed + 14] = level & 0x7F
        out[packed + 15] = (vced[unpacked + 17] & 1) | ((vced[unpacked + 18] & 0x1F) << 1)
        out[packed + 16] = vced[unpacked + 19] & 0x7F
    out[102:111] = vced[126:135]
    out[111] = (vced[135] & 7) | ((vced[136] & 1) << 3)
    out[112:116] = vced[137:141]
    out[116] = (
        (vced[141] & 1) | ((vced[142] & 7) << 1) | ((vced[143] & 7) << 4)
    )
    out[117] = vced[144] & 0x7F
    end = False
    for i in range(10):
        char = vced[145 + i]
        if char == 0:
            end = True
        if end or char < 32 or char > 127:
            out[118 + i] = ord(" ")
        else:
            out[118 + i] = char
    return bytes(out)


@dataclass(frozen=True)
class AmemField:
    """One field of a packed AMEM record or expanded ACED edit buffer.

    Offsets, masks and shifts follow the table in
    ``docs/instrument/dx7ii-sysex-format.md`` §6, which comes from the DX7II manual's
    parameter list, cross-checked against MK2toMK1 and DXConvert.
    """

    name: str
    label: str
    offset: int
    mask: int = 0x7F
    shift: int = 0
    values: tuple = ()  # optional labels for small enumerations
    group: str = ""  # family, for the report (mod wheel, after touch, ...)
    short: str = ""  # short label inside its group
    dx7: str = ""  # "remapped: ..." or "not carried over: ..." on a DX7
    hi: int | None = None  # the top of the range, where the mask reaches further

    def get(self, record: bytes) -> int:
        if len(record) == ACED_SIZE:
            value = record[ACED_OFFSETS[self.name]]
            if self.name == "poly_mode":
                return value & 1
            if self.name == "unison":
                return (value >> 1) & 1
            return value  # retain representable expanded values, even out of range
        return (record[self.offset] & self.mask) >> self.shift

    def set(self, record: bytearray, value: int) -> None:  # noqa: A003 - the write of get
        """Write a field in its representation, preserving unrelated bits."""
        if len(record) == ACED_SIZE:
            index = ACED_OFFSETS[self.name]
            if self.name in {"poly_mode", "unison"}:
                shift = 1 if self.name == "unison" else 0
                record[index] = (record[index] & ~(1 << shift)) | ((value & 1) << shift)
            else:
                record[index] = value
            return
        record[self.offset] = (record[self.offset] & ~self.mask) | (
            (value << self.shift) & self.mask
        )

    def render(self, value: int) -> str:
        if self.values and value < len(self.values):
            return self.values[value]
        return str(value)


def _ams(op: int) -> AmemField:
    byte = {1: 3, 2: 3, 3: 2, 4: 2, 5: 1, 6: 1}[op]
    return AmemField(
        name=f"ams_op{op}",
        label=f"amplitude modulation sensitivity OP{op}",
        offset=byte,
        mask=0x38 if op % 2 else 0x07,
        shift=3 if op % 2 else 0,
        group="AMS",
        short=f"OP{op}",
        dx7="remapped: 0-7 on the DX7II, 0-3 on a DX7",
    )


#: short labels used by the report, to keep a voice block on one line per family
CONTROLLER_SHORTS = {
    "pitch_mod": "pitch mod range",
    "ampl_mod": "amplitude mod range",
    "eg_bias": "EG bias range",
    "volume": "volume range",
    "pitch_bias": "pitch bias range",
}


NOT_CARRIED = "not carried over: no destination on a DX7"
FUNCTION = "not carried over: a DX7 function parameter, not in the 128-byte voice data"


#: The 35 bytes of the DX7II additional voice data, field by field.
AMEM_FIELDS: tuple[AmemField, ...] = (
    *(
        AmemField(
            name=f"scaling_mode_op{op}",
            label=f"fractional key scaling OP{op}",
            offset=0,
            mask=1 << (6 - op),  # bit 5 = OP1 ... bit 0 = OP6
            shift=6 - op,
            values=("normal", "fractional"),
            group="key scaling",
            short=f"OP{op}",
            dx7="not carried over: a DX7 only scales normally",
        )
        for op in range(1, 7)
    ),
    *(_ams(op) for op in range(1, 7)),
    AmemField(
        "pitch_eg_range",
        "pitch EG range",
        4,
        0x03,
        values=("8 octaves", "4 octaves", "1 octave", "1/2 octave"),
        group="pitch EG",
        short="range",
        dx7="remapped: the pitch EG levels are rescaled",
    ),
    AmemField(
        "lfo_trigger",
        "LFO trigger",
        4,
        0x04,
        2,
        values=("single", "multi"),
        group="LFO",
        short="trigger",
        dx7="not carried over: a DX7 runs one LFO for every voice, i.e. single",
    ),
    AmemField(
        "pitch_eg_by_velocity",
        "pitch EG by velocity",
        4,
        0x08,
        3,
        values=("off", "on"),
        group="pitch EG",
        short="by velocity",
        dx7=NOT_CARRIED,
    ),
    AmemField(
        "random_pitch",
        "random pitch fluctuation",
        4,
        0x70,
        4,
        group="pitch",
        short="random fluctuation",
        dx7=NOT_CARRIED,
    ),
    AmemField(
        "poly_mode",
        "poly/mono mode",
        5,
        0x01,
        0,
        values=("poly", "mono"),
        group="voice mode",
        short="poly/mono",
        dx7=FUNCTION,
    ),
    AmemField(
        "unison",
        "unison",
        5,
        0x02,
        1,
        values=("off", "on"),
        group="unison",
        short="mode",
        dx7=NOT_CARRIED,
    ),
    AmemField(
        "pitch_bend_range",
        "pitch bend range",
        5,
        0x3C,
        2,
        hi=12,
        group="pitch bend",
        short="range",
        dx7=FUNCTION,
    ),
    AmemField(
        "pitch_bend_step",
        "pitch bend step",
        6,
        0x0F,
        0,
        hi=12,
        group="pitch bend",
        short="step",
        dx7=FUNCTION,
    ),
    AmemField(
        "pitch_bend_mode",
        "pitch bend mode",
        6,
        0x30,
        4,
        # the four the manual names on its table of pitch bend modes (p. 53):
        # `key on` is the value the SysEx documentation leaves unnamed, and the
        # one many stored voices hold (docs/instrument/controllers.md §7)
        values=("normal", "low", "high", "key on"),
        group="pitch bend",
        short="mode",
        dx7=FUNCTION,
    ),
    AmemField(
        "portamento_mode",
        "portamento mode",
        7,
        0x01,
        0,
        values=("retain", "follow"),
        group="portamento",
        short="mode",
        dx7=FUNCTION,
    ),
    AmemField(
        "portamento_step",
        "portamento step",
        7,
        0x1E,
        1,
        hi=12,
        group="portamento",
        short="step",
        dx7=FUNCTION,
    ),
    AmemField(
        "portamento_time",
        "portamento time",
        8,
        hi=99,
        group="portamento",
        short="time",
        dx7=FUNCTION,
    ),
    AmemField(
        "mod_wheel_pitch_mod",
        "mod wheel pitch mod range",
        9,
        hi=99,
        group="mod wheel",
        short="pitch mod range",
        dx7=FUNCTION,
    ),
    AmemField(
        "mod_wheel_ampl_mod",
        "mod wheel amplitude mod range",
        10,
        hi=99,
        group="mod wheel",
        short="amplitude mod range",
        dx7=FUNCTION,
    ),
    AmemField(
        "mod_wheel_eg_bias",
        "mod wheel EG bias range",
        11,
        hi=99,
        group="mod wheel",
        short="EG bias range",
        dx7=FUNCTION,
    ),
    *(
        AmemField(
            name=f"foot1_{what}",
            label=f"foot controller 1 {CONTROLLER_SHORTS[what]}",
            offset=12 + index,
            hi=99,
            group="foot controller 1",
            short=CONTROLLER_SHORTS[what],
            dx7=NOT_CARRIED if what == "volume" else FUNCTION,
        )
        for index, what in enumerate(("pitch_mod", "ampl_mod", "eg_bias", "volume"))
    ),
    *(
        AmemField(
            name=f"breath_{what}",
            label=f"breath controller {CONTROLLER_SHORTS[what]}",
            offset=16 + index,
            hi=100 if what == "pitch_bias" else 99,
            group="breath controller",
            short=CONTROLLER_SHORTS[what],
            dx7=NOT_CARRIED if what == "pitch_bias" else FUNCTION,
        )
        for index, what in enumerate(
            ("pitch_mod", "ampl_mod", "eg_bias", "pitch_bias")
        )
    ),
    *(
        AmemField(
            name=f"aftertouch_{what}",
            label=f"after touch {CONTROLLER_SHORTS[what]}",
            offset=20 + index,
            hi=100 if what == "pitch_bias" else 99,
            group="after touch",
            short=CONTROLLER_SHORTS[what],
            dx7=NOT_CARRIED if what == "pitch_bias" else FUNCTION,
        )
        for index, what in enumerate(
            ("pitch_mod", "ampl_mod", "eg_bias", "pitch_bias")
        )
    ),
    AmemField(
        "pitch_eg_rate_scaling_depth",
        "pitch EG rate scaling depth",
        24,
        0x07,
        group="pitch EG",
        short="rate scaling depth",
        dx7=NOT_CARRIED,
    ),
    *(
        AmemField(
            name=f"foot2_{what}",
            label=f"foot controller 2 {CONTROLLER_SHORTS[what]}",
            offset=26 + index,
            hi=99,
            group="foot controller 2",
            short=CONTROLLER_SHORTS[what],
            dx7=NOT_CARRIED,
        )
        for index, what in enumerate(("pitch_mod", "ampl_mod", "eg_bias", "volume"))
    ),
    *(
        AmemField(
            name=f"midi_{what}",
            label=f"MIDI in controller {CONTROLLER_SHORTS[what]}",
            offset=30 + index,
            hi=99,
            group="MIDI in controller",
            short=CONTROLLER_SHORTS[what],
            dx7=NOT_CARRIED,
        )
        for index, what in enumerate(("pitch_mod", "ampl_mod", "eg_bias", "volume"))
    ),
    AmemField(
        "unison_detune_depth",
        "unison detune depth",
        34,
        0x07,
        group="unison",
        short="detune depth",
        dx7=NOT_CARRIED,
    ),
    AmemField(
        "foot_ctrl_as_cs1",
        "foot controller 1 used as CS1",
        34,
        0x08,
        3,
        values=("off", "on"),
        group="foot controller 1",
        short="used as CS1",
        dx7=NOT_CARRIED,
    ),
)

AMS_TO_DX7 = (0, 1, 2, 3, 3, 3, 3, 3)  # DX7II 0-7 -> DX7 0-3

#: The only fields a converter can carry over to a DX7: the amplitude modulation
#: sensitivity (0-7 → 0-3) and the pitch EG range (the levels are rescaled).
REMAPPED_FIELDS = frozenset(
    ["pitch_eg_range"] + [f"ams_op{op}" for op in range(1, 7)]
)

#: Portability of a voice to a DX7, one word: what a DX7 gets.
#: ``exact``  the voice as programmed — nothing set, or values that land exactly on
#:            the DX7's own values, so a converter carries nothing over;
#: ``close``  everything arrives, on coarser values: nothing is lost and the values
#:            move (the amplitude modulation sensitivity collapses, the pitch EG
#:            levels are rescaled);
#: ``lossy``  something is set that has no destination in DX7 voice data.
#: The line between the first two is *not* how many bytes are set — that is the
#: register's business — so the vocabulary is the one `show voice` prints.
PORTABILITY_LEVELS = ("exact", "close", "lossy")


@dataclass(frozen=True)
class Portability:
    """What a DX7 can take of one DX7II voice.

    ``level`` is ``exact`` (a DX7 plays it as programmed: nothing is set, or the
    fields the converter remaps land exactly on DX7 values), ``close`` (everything
    arrives, but a remapped field does not come over unchanged — ``notes`` says
    which) or ``lossy`` (a field has no destination and is lost).
    """

    level: str
    remapped: tuple  # AmemField that a converter carries over
    lost: tuple  # AmemField with no destination on a DX7
    notes: tuple = ()

    @property
    def remapped_groups(self) -> tuple:
        return tuple(sorted({field.group for field in self.remapped}))

    @property
    def lost_groups(self) -> tuple:
        return tuple(sorted({field.group for field in self.lost}))

    @property
    def identity(self) -> bool:
        """True when a DX7 plays the voice exactly as programmed."""
        return self.level == "exact"

    def describe(self) -> str:
        """One-line voice-file portability verdict and any unavailable settings."""
        parts = []
        # an AMS of 1-3 keeps its number: beside a loss or a rescaling it is not
        # a thing that was remapped.  Alone, `exact` says why a byte is set.
        groups = [
            group for group in self.remapped_groups
            if group != "AMS" or self.level == "exact"
            or "AMS 4-7 collapse to 3" in self.notes
        ]
        if groups:
            parts.append("remapped " + ", ".join(groups))
        if self.lost:
            parts.append(
                f"{plural(len(self.lost), 'setting')} not in DX7 voice data ("
                + ", ".join(self.lost_groups)
                + ")"
            )
        parts.extend(self.notes)
        if self.level == "exact" and self.remapped:
            # a byte is set, and the DX7's own values are the same numbers: the
            # verdict is exact and the reason has to be beside it
            parts.append("the DX7 has these values too")
        if not parts:
            parts.append("no DX7II-only voice settings are set")
        # the middle dot is the separator of every report row, and this sentence is
        # printed in two of them: the register of a conversion and the `--details`
        # sheet of a voice.  It used to be a hyphen, and the register replaced it by
        # hand — one phrase must have one punctuation
        return f"{self.level} · " + "; ".join(parts)


@dataclass
class Supplement:
    """A packed AMEM bank record (35 bytes) or expanded ACED edit buffer (49).

    The decoded fields are the parameters a DX7 does not have: controller
    ranges, scaling mode, pitch EG range, unison, portamento, and so on. A slot
    whose record still equals the factory default (``INIT_SUPPLEMENT``) holds a
    plain DX7 voice: it transfers to a DX7 unchanged.
    """

    raw: bytes
    index: int
    bank: int
    #: A supplement that came alone, in a ``0x05`` ACED message: it belongs to a
    #: voice of a single voice dump, and it has no slot number either.
    standalone: bool = False

    @property
    def params(self) -> dict:
        return {field.name: field.get(self.raw) for field in AMEM_FIELDS}

    def supplement_field(self, name: str) -> AmemField:
        for field in AMEM_FIELDS:
            if field.name == name:
                return field
        raise KeyError(name)

    @property
    def hash(self) -> str:
        return sha1(self.content_bytes)

    @property
    def content_bytes(self) -> bytes:
        """Representation-neutral identity when expanded values fit packed fields.

        Invalid expanded values retain their source identity instead of being clipped.
        Packed unused bits remain significant, as they were before this codec change.
        """
        if len(self.raw) != ACED_SIZE:
            return self.raw
        try:
            packed = pack_aced(self.raw)
            return packed if unpack_aced(packed) == self.raw else self.raw
        except ValueError:
            return self.raw

    @property
    def is_init(self) -> bool:
        return self.content_bytes == INIT_SUPPLEMENT

    @property
    def global_slot(self) -> int:
        """The slot number of the voice this supplement belongs to, or 0.

        See ``Voice.global_slot``: a supplement that travelled alone has none.
        """
        return 0 if self.standalone else self.bank * 32 + self.index + 1

    @property
    def ams(self) -> dict:
        """AMS per operator (1-based) for the operators set in the supplement."""
        values = {}
        for op in range(1, 7):
            value = _ams(op).get(self.raw)
            if value:
                values[op] = value
        return values

    def changed(self, default: "Supplement | None" = None) -> list[tuple]:
        """Fields that differ from the factory default.

        Returns a list of ``(AmemField, value, default_value)``.
        """
        if default is None:
            default = DEFAULT_SUPPLEMENT
        changed = []
        if self.raw == default.raw:
            return changed
        for field in AMEM_FIELDS:
            value = field.get(self.raw)
            reference = field.get(default.raw)
            if value != reference:
                changed.append((field, value, reference))
        return changed

    def portability(self, default: "Supplement | None" = None) -> Portability:
        """How much of this voice survives on a DX7 (see ``Portability``)."""
        changed = self.changed(default)
        if not changed:
            return Portability("exact", (), ())
        remapped = tuple(field for field, _, _ in changed if field.name in REMAPPED_FIELDS)
        lost = tuple(field for field, _, _ in changed if field.name not in REMAPPED_FIELDS)
        notes = []
        if remapped and any(self.params[f"ams_op{op}"] >= 4 for op in range(1, 7)):
            notes.append("AMS 4-7 collapse to 3")
        for field, value, default_value in changed:
            if field.name == "pitch_eg_range":
                notes.append(f"pitch EG levels rescaled ({field.render(value)})")
        # `close` is the only word for values that move: a remapped field that
        # lands exactly on a DX7 value leaves a voice a DX7 plays as programmed,
        # whatever the file happened to set.
        level = "lossy" if lost else ("close" if notes else "exact")
        return Portability(level, remapped, lost, tuple(notes))

    def as_dict(self, *, params: bool = True) -> dict:
        data = {
            "bank": self.bank + 1,
            "slot": self.index + 1,
            "global_slot": self.global_slot,
            "init": self.is_init,
            "hash": self.hash,
            "raw": self.raw.hex(" "),
        }
        if params:
            data["params"] = self.params
        return data


def ams_of(voice: Voice, supplement: "Supplement | None" = None) -> dict[int, int]:
    """The amplitude modulation sensitivity of the six operators, 1-based keys.

    A DX7II holds three bits per operator in the supplement it keeps beside the voice
    and a DX7 two in the voice block, and a file can state both: the two fields can
    disagree in both directions.  The supplement wins where it is set, and a 0 there is
    *not specified* — the ``or`` of `convert` rule R1
    (``docs/tool/remapping-decisions.md``) — so the block's value stands.  One rule,
    because the sheet of `instrument lfo voice`, the ``lfo_motion`` axis of the
    taxonomy and the register of a conversion must not read one voice three ways.

    Without a supplement the two bits of the block are all the file can say: a DX7
    file, a VMEM bank of a DX7II that came alone, or a voice dump with no ACED.
    """
    block = {op: voice.operators[6 - op]["amp_mod_sensitivity"] for op in range(1, 7)}
    if supplement is None:
        return block
    written = supplement.ams
    return {op: written.get(op) or block[op] for op in range(1, 7)}


LAYER_MODES = ("single", "dual", "split")
PAN_MODES = ("mix", "on-on", "on-off", "off-on")
FOOT_SWITCH_ASSIGN = ("sustain", "portamento", "key hold", "soft")
PAN_ASSIGN = ("LFO", "velocity", "key")

#: The operator parameters the two Continuous Sliders can be assigned to, in the
#: order the manual prints them.  **[official]** DX7II FD/D Owner's Manual p. 39,
#: table *FM Parameters Assignable to CS1 and CS2*.
CS_OPERATOR_PARAMETERS = (
    "Total level",
    "AMP MOD SENS",
    "Key velocity",
    "EG Level 4",
    "EG Level 3",
    "EG Level 2",
    "EG Level 1",
    "EG Rate 4",
    "EG Rate 3",
    "EG Rate 2",
    "EG Rate 1",
    "OSC detune",
    "Frequency fine",
    "Frequency coarse",
)

#: The whole-voice parameters of the same list, in the same order.  The DX7s copy
#: of the list is three entries shorter (`Dual detune`, `PAN select`, `Output
#: balance (A/B)`, which that instrument does not have) and calls the total 103.
CS_VOICE_PARAMETERS = (
    "Portamento time",
    "Pitch EG Level 4",
    "Pitch EG Level 3",
    "Pitch EG Level 2",
    "Pitch EG Level 1",
    "Pitch EG Rate 4",
    "Pitch EG Rate 3",
    "Pitch EG Rate 2",
    "Pitch EG Rate 1",
    "LFO AMD",
    "PMD",
    "PMS",
    "Delay",
    "Speed",
    "Wave",
    "Feedback level",
    "Algorithm",
    "Dual detune",
    "PAN select",
    "Output balance (A/B)",
    "Total volume",
)

#: The six operators, from the one the manual prints first to the last: the table
#: gives each parameter once with the operator range under it (`OP6 … ↕ … OP1`).
CS_OPERATORS = (6, 5, 4, 3, 2, 1)

#: The 105 parameters a continuous slider code selects, in code order: the 14
#: operator parameters for each of the six operators (84), then the 21 whole-voice
#: ones.  The code the PCED record stores is 0 for *No effect* — the
#: initialisation value, `0 - 105 (NO EFC)` in the MIDI appendix of the same
#: generation — and the 1-based position in this list otherwise.
#: 14 x 6 + 21 = 105, the count the manual states in words.  See
#: ``docs/tool/performance-display.md`` §6.3.
CS_PARAMETERS = tuple(
    f"OP{op} {parameter}"
    for parameter in CS_OPERATOR_PARAMETERS
    for op in CS_OPERATORS
) + CS_VOICE_PARAMETERS


def cs_parameter_name(code: int) -> str:
    """What a Continuous Slider / Foot Controller 1 CS code selects.

    0 is *No effect* (the initialisation value); 1-105 index
    ``CS_PARAMETERS``; anything else is named as unknown rather than guessed.
    """
    if code == 0:
        return "No effect"
    if 1 <= code <= len(CS_PARAMETERS):
        return CS_PARAMETERS[code - 1]
    return f"unknown parameter {code}"


#: Byte 19 of a performance: which voice each continuous slider moves, one bit
#: per slider per voice.  **[official]** DX7s Owner's Manual, MIDI DATA FORMAT
#: 5-3: *"CONTINUOUS SLIDER, ASSIGN SWITCH b0: CS1A, b1: CS1B, b2: CS2A,
#: b3: CS2B"* — the same record the DX7II writes.
CS_ASSIGN_BITS = {1: ((1, "A"), (2, "B")), 2: ((4, "A"), (8, "B"))}


def cs_assign_voices(value: int, slider: int = 1) -> str:
    """Which voices one slider moves: ``A+B``, ``A``, ``B`` or ``none``.

    ``slider`` is 1 for CS1 or 2 for CS2, ``value`` the whole byte 19.
    """
    chosen = [tag for bit, tag in CS_ASSIGN_BITS[slider] if value & bit]
    return "+".join(chosen) if chosen else "none"

@dataclass(frozen=True)
class SliderAssignment:
    """Stored routing and mode-active voices; neither proves a target mapping."""

    number: int
    code: int
    stored: tuple[str, ...]
    active: tuple[str, ...]
    inactive: tuple[str, ...]


def slider_assignments(performance: "Performance") -> tuple[SliderAssignment, ...]:
    """Decode both sliders without treating silent B assignments as active in single."""
    assignments = []
    for number, code in enumerate((
        performance.continuous_slider_1, performance.continuous_slider_2,
    ), 1):
        stored = tuple(
            tag for bit, tag in CS_ASSIGN_BITS[number]
            if performance.continuous_slider_assign & bit
        )
        active = tuple(tag for tag in stored if performance.layer_mode != 0 or tag == "A")
        assignments.append(SliderAssignment(
            number, code, stored, active, tuple(tag for tag in stored if tag not in active),
        ))
    return tuple(assignments)


#: The micro tuning a performance selects, by the number the PCED record stores
#: in ``microtuning_table``.  **[official]** The DX7II FD/D Owner's Manual lists
#: the presets in this order: *"The DX is equipped with eleven preset Micro
#: Tunings as part of its permanent memory"* — 1 Equal Temperament, 2 Pure
#: (Major), 3 Pure (Minor), 4 Mean tone, 5 Pythagorean, 6 Werckmeister,
#: 7 Kirnberger, 8 Vallotti & Young, 9 1/4 Shifted equal, 10 1/4 Tone, 11 1/8
#: Tone — plus two user tables (*"two User-defined Micro Tunings are stored as
#: part of Voice & Performance Memory"*, User 1 and User 2).  **[source]** The
#: stored number is 0 based: 0 is equal temperament (MK2toMK1, quoted in
#: ``docs/instrument/dx7ii-sysex-format.md`` §7) and is what the factory performance uses,
#: so the manual's preset *n* is stored as *n - 1* and the two user tables are
#: 11 and 12.
MICRO_TUNINGS = (
    "equal temperament",
    "pure (major)",
    "pure (minor)",
    "mean tone",
    "Pythagorean",
    "Werckmeister",
    "Kirnberger",
    "Vallotti & Young",
    "1/4 shifted equal",
    "1/4 tone",
    "1/8 tone",
    "user 1",
    "user 2",
)

#: micro tuning numbers whose data is not a preset: it lives in the instrument
#: (or on a RAM cartridge) and is not part of an All-Data dump of voices
USER_MICRO_TUNINGS = (11, 12)

#: Yamaha's DX7II table (technical booklet p. 19) gives ``MCTB`` 0-74.  The Owner's
#: Manual lists presets, user memories and then cartridge tunings, so the codes
#: above the user ones are read as cartridge selections.  Which cartridge memory a
#: code names is not established: the manual counts 63, the table stops at 74.
MICRO_TUNING_HIGHEST = 74


#: The cent values of the presets, as Yamaha publishes them.  **[official]**
#: The DX7II FD/D Owner's Manual names the eleven presets but prints no numbers;
#: the TX802 Owner's Manual (same generation, same preset list, *"P01 Equal
#: temperament ... P11 1/8 tone"*, p. 16) does, in its **Micro Tuning Data
#: Table**, p. 28.  Each row is the twelve degrees of the octave in cents, with a
#: footnote worth quoting: *"This table shows the theoretical values. Actual data
#: in the TX802 is in steps of 1.1719 cents"* (1200 / 1024).  Presets 9-11 (1/4
#: shifted equal, 1/4 tone, 1/8 tone) and the two user tables are not in the
#: table, so ``microtuning_deviation`` returns ``None`` for them and the sheet
#: says the numbers are not published instead of inventing them.
#: **[source]** `https://assets.ctfassets.net/xuyhid33lzft/6J7zGNlMkgwEG2eeWqAy8K/`
#: `6870fa491c99534087d1a8076e367f32/yamaha-tx802-manual.pdf`, p. 28 (and p. 16
#: for the preset list and the key ranges).
MICRO_TUNING_CENTS = {
    "equal temperament": (
        0.0, 100.0, 200.0, 300.0, 400.0, 500.0,
        600.0, 700.0, 800.0, 900.0, 1000.0, 1100.0,
    ),
    # the manual prints the pure major column for the key of C, and the pure
    # minor column for the key of A: the values are cents from C either way
    "pure (major)": (
        0.000, 70.673, 203.910, 315.641, 386.314, 498.045,
        568.718, 701.955, 772.628, 884.359, 1017.596, 1088.269,
    ),
    "pure (minor)": (
        # TX802 p. 28 prints E as 384.314; both adjacent intervals give 386.314.
        0.000, 70.673, 182.404, 315.641, 386.314, 498.045,
        568.718, 701.955, 772.628, 884.359, 1017.596, 1088.269,
    ),
    "mean tone": (
        0.0000, 76.0490, 193.1569, 310.2647, 386.3137, 503.4216,
        579.4706, 696.5784, 772.6274, 889.7353, 1006.8432, 1082.8921,
    ),
    "Pythagorean": (
        0.000, 113.685, 203.910, 294.135, 407.820, 498.045,
        611.730, 701.955, 815.640, 905.865, 996.090, 1109.775,
    ),
    "Werckmeister": (
        0.000, 90.225, 192.180, 294.135, 390.225, 498.045,
        588.270, 696.090, 792.180, 888.270, 996.090, 1092.180,
    ),
    # TX802 p. 28 prints E as 286.314; both adjacent intervals give 386.314.
    "Kirnberger": (
        0.000, 90.225, 193.157, 294.135, 386.314, 498.045,
        590.224, 696.578, 792.180, 889.735, 996.090, 1088.269,
    ),
    "Vallotti & Young": (
        0.000, 94.135, 196.090, 298.045, 392.180, 501.955,
        592.180, 698.045, 796.090, 894.135, 1000.000, 1090.225,
    ),
}

#: the pitch class each published column is written against: the pure major,
#: mean tone and Pythagorean columns are for the key of C, the pure minor one
#: for the key of A.  **[official]** the manual says *"In presets 2 ~ 5, the
#: tuning can be adjusted according to the key of the music being played"* and
#: the TX802 lists the allowed keys (P02 C..B, P03 A..G#, P04 C..B, P05 C..B).
MICRO_TUNING_TONIC = {
    "pure (major)": 0,
    "pure (minor)": 9,
    "mean tone": 0,
    "Pythagorean": 0,
}

#: TX802 resolution model, not a verified DX7II user-memory unit.
MICRO_TUNING_QUANTUM = 1200 / 1024


#: a micro tuning block carries a table of **128 keys**, two bytes each: the MSB
#: (0-84) and the LSB (0-127) of one position, key *n* at bytes 2n and 2n+1
#: (Yamaha, *MIDI Technical Data and Charts*, 5-7, p. 23 — [official]).
MICRO_TUNING_KEYS = 128
MICRO_TUNING_TABLE_SIZE = 2 * MICRO_TUNING_KEYS


def decode_micro_tuning(data: bytes) -> list[int]:
    """The 128 positions of a micro tuning block, from note 0 (C-2) up.

    The layout is Yamaha's and it is documented: 256 bytes, two per key, the high
    seven bits then the low.  The **unit** is not: no source found states what a
    position means.  The step the instrument publishes for its own intonation table
    is 1200/1024 cents, and a position that spans 0-10794 of them covers ten and a
    half octaves — the keyboard — so a position can only be an absolute pitch above
    C-2, never a deviation.  That is the model `micro_tuning_cents` applies, and the
    sheets print it as a model (`docs/instrument/sysex-files.md` §2).
    """
    body = data[10:] if len(data) == MICRO_TUNING_TABLE_SIZE + 10 else data
    if len(body) != MICRO_TUNING_TABLE_SIZE:
        raise ValueError(
            f"a micro tuning table is {MICRO_TUNING_TABLE_SIZE} bytes "
            f"(128 keys, two each), not {len(body)}"
        )
    return [(body[2 * key] << 7) | body[2 * key + 1] for key in range(MICRO_TUNING_KEYS)]


def micro_tuning_cents(position: int) -> float:
    """Cents above C-2 of a stored position: the published step, applied as a model."""
    return position * MICRO_TUNING_QUANTUM


def micro_tuning_deviations(positions: list[int]) -> list[float]:
    """Cents each of the 128 keys is off equal temperament, under the same model."""
    return [
        round(micro_tuning_cents(position) - 100 * key, 3)
        for key, position in enumerate(positions)
    ]


def microtuning_deviation(table: int, key: int = 0):
    """Cents each of the twelve notes is off equal temperament, or ``None``.

    ``table`` is the number the performance stores and ``key`` its root (0-11,
    as stored).  The presets Yamaha publishes a table for are transposed by the
    root when the root is one the manual allows: the published column gives the
    intervals, and the pattern is moved so that its tonic lands on the key.
    ``None`` means no preset figure: equal temperament, an unknown selector,
    a preset outside the reference table or a separately stored user memory.
    """
    if not 0 <= table < len(MICRO_TUNINGS):
        return None
    name = MICRO_TUNINGS[table]
    published = MICRO_TUNING_CENTS.get(name)
    if published is None or name == "equal temperament":
        return None
    # the column is a list of detunings per pitch class, printed for one tonic:
    # these are theoretical deviations, not measured pitches
    # four decimals: the manual prints the mean tone column that precisely
    base = tuple(round(value - 100 * index, 4) for index, value in enumerate(published))
    tonic = MICRO_TUNING_TONIC.get(name)
    if tonic is None:
        return base
    # another key moves the whole pattern: what sat on the tonic now sits on it
    shift = (key - tonic) % 12
    return tuple(base[(index - shift) % 12] for index in range(12))


def microtuning_name(value: int, in_a_dump: bool = True, in_file: bool = False) -> str:
    """The micro tuning behind a performance's ``MicrotuningTable`` number.

    ``in_a_dump`` says where the name is printed: inside a sheet of a file the
    two user memories are *"data not in this dump"*, while the reference of
    ``dxconvey tuning`` has no dump in front of it and names them for what they
    are — a scale that lives in the instrument.

    ``in_file`` says the selected user memory has a matching valid ``MTMEM``
    record in this file (User 1/2 = memory 0/1). Merely carrying an edit-buffer,
    cartridge or other-memory tuning block does not establish that identity.
    Presence does not validate the pitch-unit model or acoustic reconstruction.
    """
    if 0 <= value < len(MICRO_TUNINGS):
        name = MICRO_TUNINGS[value]
        if value in USER_MICRO_TUNINGS:
            if in_a_dump and in_file:
                return f"{name} (the scale is in this file)"
            if in_a_dump:
                return f"{name} (data not in this dump)"
            # the reference has no file in front of it, and the scale is
            # not unreadable: it is a block of its own
            return f"{name} (user-defined: a separate micro tuning block)"
        return f"{name} preset {value + 1}"
    if len(MICRO_TUNINGS) <= value <= MICRO_TUNING_HIGHEST:
        missing = " (data not in this dump)" if in_a_dump else ""
        return f"cartridge micro tuning, code {value}{missing}"
    return f"unknown micro tuning {value}"


#: The groups of `AMEM_FIELDS` whose fields are a controller range: one range per
#: destination, 0-99 (`docs/instrument/dx7ii-sysex-format.md` §6).
CONTROLLER_GROUPS = (
    "mod wheel",
    "foot controller 1",
    "breath controller",
    "after touch",
    "foot controller 2",
    "MIDI in controller",
)


#: The documented range of the fields **whose byte can hold more** than the manual
#: allows.  Everything else in a record is either exactly as wide as its bits or
#: out of scope here.  A value outside its range is representable and the
#: instrument does not document what it means: the sheets name it instead of
#: printing it in silence, and the pass of `out_of_range` is what counts them.
RANGES: dict[str, dict[str, tuple[int, int]]] = {
    "operator": {
        "eg_rate_1": (0, 99),
        "eg_rate_2": (0, 99),
        "eg_rate_3": (0, 99),
        "eg_rate_4": (0, 99),
        "eg_level_1": (0, 99),
        "eg_level_2": (0, 99),
        "eg_level_3": (0, 99),
        "eg_level_4": (0, 99),
        "kbd_lev_scl_left_depth": (0, 99),
        "kbd_lev_scl_right_depth": (0, 99),
        "output_level": (0, 99),
        "osc_freq_fine": (0, 99),
        "osc_detune": (0, 14),
    },
    "voice": {
        "pitch_eg_rates": (0, 99),
        "pitch_eg_levels": (0, 99),
        "lfo_speed": (0, 99),
        "lfo_delay": (0, 99),
        "lfo_pitch_mod_depth": (0, 99),
        "lfo_amp_mod_depth": (0, 99),
        "lfo_waveform": (0, 5),
        "transpose": (0, 48),
    },
    "performance": {
        "layer_mode": (0, 2),
        "voice_a": (0, 127),
        "voice_b": (0, 127),
        "microtuning_table": (0, MICRO_TUNING_HIGHEST),
        "microtuning_key": (0, 11),
        "microtuning_switch": (0, 3),
        "dual_detune": (0, 7),
        "split_point": (0, 127),
        "eg_forced_damping": (0, 1),
        "sustain_foot_switch": (0, 3),
        "foot_switch_assign": (0, 3),
        "foot_switch": (0, 3),
        "soft_pedal_range": (0, 7),
        "note_shift_a": (0, 48),
        "note_shift_b": (0, 48),
        "volume_balance": (0, 100),
        "total_volume": (0, 99),
        "continuous_slider_1": (0, 105),
        "continuous_slider_2": (0, 105),
        "continuous_slider_assign": (0, 15),
        "pan_mode": (0, 3),
        "pan_control_range": (0, 99),
        "pan_control_assign": (0, 2),
        "pan_eg_rates": (0, 99),
        "pan_eg_levels": (0, 99),
    },
    # built from the field table, so a field added there is checked at once
    "supplement": {
        field.name: (0, field.hi if field.hi is not None else field.mask >> field.shift)
        for field in AMEM_FIELDS
    },
}


def out_of_range(values: dict | object, kind: str) -> list[tuple[str, int, tuple[int, int]]]:
    """The fields of a decoded record outside the range the manual documents.

    ``values`` is a decoded record: a mapping (``Supplement.params``,
    ``Voice.as_dict()``, the operator dicts of ``Voice.operators``) or the object
    itself (``Voice``, ``Performance``, ``Supplement``), read by attribute.  A
    field whose value is a sequence is checked element by element and named
    ``field[i]``.  The answer is ``(field, value, (low, high))`` per offender, in
    the table's order, and it is empty for a record the instrument documents.
    """
    source = values if isinstance(values, Supplement) else None
    if isinstance(values, Supplement):
        # the fields of a supplement live in `.params`, not on the record: reading
        # attributes returned nothing and made every supplement look in range
        values = values.params
    found: list[tuple[str, int, tuple[int, int]]] = []
    for name, (low, high) in RANGES.get(kind, {}).items():
        value = (
            values.get(name) if isinstance(values, dict) else getattr(values, name, None)
        )
        if value is None:
            continue
        sequence = isinstance(value, (list, tuple))
        for index, item in enumerate(value if sequence else [value]):
            if isinstance(item, bool) or not isinstance(item, int):
                continue
            if not low <= item <= high:
                found.append((f"{name}[{index}]" if sequence else name, item, (low, high)))
    if source is not None and len(source.raw) == ACED_SIZE:
        mode = source.raw[ACED_OFFSETS["poly_mode"]]
        if mode & ~3:
            found.append(("poly_mode", mode, (0, 3)))
    return found


@dataclass
class Performance:
    """One DX7II performance record (51 bytes, packed PMEM format)."""

    raw: bytes
    index: int
    layer_mode: int = 0
    voice_a: int = 0  # 0-based voice number, 1..64 as displayed
    voice_b: int = 0
    microtuning_table: int = 0
    microtuning_key: int = 0
    microtuning_switch: int = 0
    dual_detune: int = 0
    split_point: int = 0
    eg_forced_damping: int = 0
    sustain_foot_switch: int = 0
    foot_switch_assign: int = 0
    foot_switch: int = 0
    soft_pedal_range: int = 0
    note_shift_a: int = 0
    note_shift_b: int = 0
    volume_balance: int = 0
    total_volume: int = 0
    continuous_slider_1: int = 0
    continuous_slider_2: int = 0
    continuous_slider_assign: int = 0
    pan_mode: int = 0
    pan_control_range: int = 0
    pan_control_assign: int = 0
    pan_eg_rates: tuple = ()
    pan_eg_levels: tuple = ()
    name: str = ""
    #: A performance that came alone, in a ``PCED`` message: the edit buffer of the
    #: instrument, which has no slot number in a bank (``Voice.standalone``).
    standalone: bool = False

    @property
    def hash(self) -> str:
        return sha1(self.raw)

    @property
    def is_init(self) -> bool:
        """True when the slot still holds the factory performance ("INIT PERF")."""
        return self.raw == INIT_PERFORMANCE

    @property
    def slot(self) -> int:
        """The 1-based slot in a bank, or 0 for the performance of the edit buffer."""
        return 0 if self.standalone else self.index + 1

    @property
    def position(self) -> int:
        """1-based position among the ``PCED`` records of the file, no slot."""
        return self.index + 1

    @property
    def slot_label(self) -> str:
        """The slot number for a report, and ``-`` when the file carries none."""
        return str(self.slot) if self.slot else "-"

    @property
    def mode(self) -> str:
        return (
            LAYER_MODES[self.layer_mode]
            if self.layer_mode < len(LAYER_MODES)
            else f"?{self.layer_mode}"
        )

    @property
    def microtuning_voices(self) -> tuple[str, ...]:
        """Switch assignments on voices this key mode actually plays, not silent B."""
        return tuple(
            tag for bit, tag in enumerate(("A", "B"))
            if self.microtuning_switch & (1 << bit) and (self.layer_mode != 0 or tag == "A")
        )

    @property
    def microtuning_active(self) -> bool:
        """True when an alternate tuning selector is enabled on a sounding voice.

        A user memory may itself contain equal temperament: this is switch activity,
        not proof that its pitches differ or that reconstruction was verified.

        The record stores a table, a key and an on/off switch per voice; a stored
        table with the switch at 0 is not heard at all, because **[official]** —
        *"when Micro Tuning is not on, the DX automatically operates in Equal
        Temperament"* (DX7II FD/D Owner's Manual, p. 40).  Both halves are needed,
        and real dumps do store the first without the second.
        """
        return bool(self.microtuning_table and self.microtuning_voices)

    @property
    def voice_slots(self) -> tuple:
        """1-based global voice numbers; a single performance uses one voice."""
        if self.layer_mode == 0:
            return (self.voice_a + 1,)
        return (self.voice_a + 1, self.voice_b + 1)

    def as_dict(self) -> dict:
        return {
            "slot": self.slot,
            "position": self.position,
            "standalone": self.standalone,
            "name": self.name,
            "init": self.is_init,
            "mode": self.mode,
            "voice_a": self.voice_a + 1,
            "voice_b": self.voice_b + 1,
            "dual_detune": self.dual_detune,
            "split_point": self.split_point,
            "note_shift_a": self.note_shift_a - 24,
            "note_shift_b": self.note_shift_b - 24,
            "volume_balance": self.volume_balance - 50,
            "total_volume": self.total_volume,
            "microtuning_table": self.microtuning_table,
            "microtuning_key": self.microtuning_key,
            "microtuning_switch": self.microtuning_switch,
            "pan_mode": PAN_MODES[self.pan_mode]
            if self.pan_mode < len(PAN_MODES)
            else f"?{self.pan_mode}",
            "eg_forced_damping": self.eg_forced_damping,
            "sustain_foot_switch": self.sustain_foot_switch,
            "foot_switch_assign": FOOT_SWITCH_ASSIGN[self.foot_switch_assign]
            if self.foot_switch_assign < len(FOOT_SWITCH_ASSIGN)
            else f"?{self.foot_switch_assign}",
            "foot_switch": self.foot_switch,
            "soft_pedal_range": self.soft_pedal_range,
            "continuous_slider_1": self.continuous_slider_1,
            "continuous_slider_2": self.continuous_slider_2,
            "continuous_slider_assign": self.continuous_slider_assign,
            "pan_control_range": self.pan_control_range,
            "pan_control_assign": PAN_ASSIGN[self.pan_control_assign]
            if self.pan_control_assign < len(PAN_ASSIGN)
            else f"?{self.pan_control_assign}",
            "pan_eg_rates": list(self.pan_eg_rates),
            "pan_eg_levels": list(self.pan_eg_levels),
            "continuous_slider_1_name": cs_parameter_name(self.continuous_slider_1),
            "continuous_slider_2_name": cs_parameter_name(self.continuous_slider_2),
            "continuous_slider_voices": {
                "CS1": cs_assign_voices(self.continuous_slider_assign, 1),
                "CS2": cs_assign_voices(self.continuous_slider_assign, 2),
            },
            "raw": self.raw.hex(),
            "hash": self.hash,
        }


def decode_performance(record: bytes, index: int = 0,
                       standalone: bool = False) -> Performance:
    if len(record) != PERFORMANCE_SIZE:
        raise ValueError(
            f"performance record must be {PERFORMANCE_SIZE} bytes, got {len(record)}"
        )
    p = Performance(raw=bytes(record), index=index, standalone=standalone)
    p.layer_mode = record[0]
    p.voice_a = record[1]
    p.voice_b = record[2]
    p.microtuning_table = record[3]
    p.microtuning_key = record[4]
    p.microtuning_switch = record[5]
    p.dual_detune = record[6]
    p.split_point = record[7]
    p.eg_forced_damping = record[8]
    p.sustain_foot_switch = record[9]
    p.foot_switch_assign = record[10]
    p.foot_switch = record[11]
    p.soft_pedal_range = record[12]
    p.note_shift_a = record[13]
    p.note_shift_b = record[14]
    p.volume_balance = record[15]
    p.total_volume = record[16]
    p.continuous_slider_1 = record[17]
    p.continuous_slider_2 = record[18]
    p.continuous_slider_assign = record[19]
    p.pan_mode = record[20]
    p.pan_control_range = record[21]
    p.pan_control_assign = record[22]
    p.pan_eg_rates = tuple(record[23:27])
    p.pan_eg_levels = tuple(record[27:31])
    p.name = _name(record[31:51])
    return p


def split_bank(data: bytes, record_size: int, start: int = 0) -> list[bytes]:
    """Split a bank payload into fixed size records."""
    if len(data) % record_size:
        raise ValueError(
            f"payload of {len(data)} bytes is not a multiple of {record_size}"
        )
    return [data[i : i + record_size] for i in range(start, len(data), record_size)]


def decode_voice_bank(data: bytes, bank: int = 0) -> list[Voice]:
    return [decode_voice(r, i, bank) for i, r in enumerate(split_bank(data, VOICE_SIZE))]


def decode_vced(record: bytes, index: int = 0) -> Voice:
    """One voice from a ``0x00`` VCED payload: the single voice dump.

    The 155 payload bytes are the same voice unpacked — one byte per parameter
    instead of bit fields — and ``pack_vced`` is the machine form of it, which is
    what a bank holds.  The voice gets no bank and no slot number: the file says
    what it is, not where it lives (docs/instrument/sysex-files.md §4, class A).  A file can
    hold several VCED messages (32 of them are the 4,960-byte dump a repair tool
    writes back), and then ``index`` is the position in the file, 0-based.
    """
    return decode_voice(pack_vced(record), index=index, bank=0, standalone=True)


def decode_supplement(record: bytes, index: int = 0, bank: int = 0, standalone: bool = False) -> Supplement:
    if len(record) != SUPPLEMENT_SIZE:
        raise ValueError(
            f"supplement record must be {SUPPLEMENT_SIZE} bytes, got {len(record)}"
        )
    return Supplement(raw=bytes(record), index=index, bank=bank, standalone=standalone)


#: The factory default supplement, the reference for "what did he change here".
DEFAULT_SUPPLEMENT = Supplement(raw=INIT_SUPPLEMENT, index=0, bank=0)


# --- the DX7 function parameters (group 2, 64-77) ---------------------------
#
# They are **not** in the 128-byte voice record and not in the 35-byte supplement
# either: on a DX7 they are instrument level, changed one at a time by
# ``F0 43 1n gg pp dd F7``, where the group byte is ``(2 << 2) | (number >> 7)`` —
# so ``F0 43 10 08 40 XX F7`` for parameter 64 (docs/tool/dx7ii-to-dx7-conversion.md §4.1,
# and the DX7 MIDI Data Format Sheet in docs/instrument/references.md).  A DX7II keeps its
# own, richer version *per voice*, in the ACED block, which is why five of the
# fourteen have to be recomposed and the rest are copied.

#: The destinations a DX7 controller can be assigned to, in the bit order of the
#: assignment mask: bit 0 pitch mod, bit 1 amplitude mod, bit 2 EG bias.
CONTROLLER_DESTINATIONS = ("pitch", "amplitude", "EG bias")

#: The four controllers of a DX7 function memory, and the DX7II ranges each one
#: is recomposed from.  The number is the function parameter of the *range*; the
#: assignment is the one next to it.  The fourth range of a DX7II controller —
#: volume for the foot controllers and the MIDI one, pitch bias for breath and
#: after touch — has no destination on a DX7 and takes no part.
FUNCTION_CONTROLLERS = (
    (70, "mod wheel", ("mod_wheel_pitch_mod", "mod_wheel_ampl_mod", "mod_wheel_eg_bias")),
    (72, "foot controller 1", ("foot1_pitch_mod", "foot1_ampl_mod", "foot1_eg_bias")),
    (74, "breath controller", ("breath_pitch_mod", "breath_ampl_mod", "breath_eg_bias")),
    (76, "after touch", ("aftertouch_pitch_mod", "aftertouch_ampl_mod", "aftertouch_eg_bias")),
)

#: the supplement fields a DX7 takes as function parameters (64-77), by setting
FUNCTION_SETTING_FIELDS = {
    "poly_mode": 64, "pitch_bend_range": 65, "pitch_bend_step": 66,
    "portamento_mode": 67, "portamento_time": 69,
    **{field: number for number, _, fields in FUNCTION_CONTROLLERS for field in fields},
}

#: The DX7's documented range of each function parameter (group 2, 64-77), the
#: table of `docs/instrument/function-parameters.md` §1: **[official]** DX7 MIDI
#: Data Format Sheet, *Function Parameters (g=2)*.  It is the range a *parameter
#: change* must respect, which is not the width of the DX7II field it came from.
FUNCTION_PARAMETER_RANGES = {
    64: (0, 1),
    65: (0, 12),
    66: (0, 12),
    67: (0, 1),
    68: (0, 1),
    69: (0, 99),
    70: (0, 99),
    71: (0, 7),
    72: (0, 99),
    73: (0, 7),
    74: (0, 99),
    75: (0, 7),
    76: (0, 99),
    77: (0, 7),
}


#: Portamento mode, name by value: the same order on both machines.  Yamaha's
#: DX7II technical booklet p. 18 prints ``rtn/fllw`` for ACED ``PORM``; the TX816
#: manual numbers 0 retain and 1 follow.  Not verified on an instrument.
DX7_PORTAMENTO_MODES = ("retain", "follow")


@dataclass(frozen=True)
class FunctionParameter:
    """One DX7 function parameter: the value to send, and where it came from.

    ``evidence`` is one line for the register: the rule of R3 says the register
    must name which AMEM values produced the value, so a recomposed parameter is
    never a number out of nowhere.
    """

    number: int  # 64-77, the parameter number in group 2
    name: str
    value: int
    evidence: str
    #: True when the source value (or the recomposed one) is outside the range the
    #: DX7 documents for this parameter. The bytes are still reported unchanged, and
    #: a register says so instead of presenting an invalid setting as a DX7 setting.
    out_of_range: bool = False

    def message(self, channel: int = 0) -> bytes:
        """The parameter change that sets it: ``F0 43 1n 08 pp dd F7``.

        The literals are in ``sysex``; they are written out here so that this
        module keeps its distance from the framing layer (``dx7.py`` is the data,
        ``sysex.py`` the transport) and the message stays one line.
        """
        return bytes([0xF0, 0x43, 0x10 | (channel & 0x0F), 0x08, self.number, self.value, 0xF7])


def function_parameters(supplement: "Supplement | None" = None) -> list[FunctionParameter]:
    """The fourteen DX7 function parameters a voice asks for, 64 to 77.

    A DX7II keeps these **per voice**, a DX7 keeps **one set for the whole
    instrument** — that limit is real and the register says it.  Eight of the
    fourteen are a *recomposition* (four range/assign pairs): a DX7II controller has one range per
    destination while a DX7 has one range per controller plus a three bit
    assignment, so the range is the largest of the destinations a DX7 has and the
    assignment has a bit for each of them that was above zero.  Taking the
    largest keeps the strongest effect that was programmed; the minimum would
    water it down and "the first non zero" would be arbitrary
    (docs/tool/convert-requirements.md §4, rule R3).

    Two parameters are neither copied nor recomposed.  Parameter 68, portamento
    glissando, stays at the DX7's 0: a DX7II has the same idea in
    ``portamento_step`` (0-12) *with a size*, and a DX7 glissando is a glide in
    semitone steps with nothing to size.  The step is not carried over, and
    claiming the glide survived while its size did not would be claiming a
    fidelity that is not there (docs/tool/remapping-decisions.md, D4).  Parameter 67,
    portamento mode, is copied: both machines number the two behaviours alike
    (`DX7_PORTAMENTO_MODES`).

    Without a supplement the DX7II factory values are used as inputs, not
    as evidence of the original instrument's settings.
    """
    params = (supplement or DEFAULT_SUPPLEMENT).params
    factory = DEFAULT_SUPPLEMENT.params
    out: list[FunctionParameter] = []

    def emit(number: int, name: str, value: int, evidence: str) -> None:
        low, high = FUNCTION_PARAMETER_RANGES[number]
        outside = not low <= value <= high
        if outside:
            evidence += f"; outside the DX7's documented {low}-{high}"
        out.append(FunctionParameter(number, name, value, evidence, outside))

    def copied(number: int, name: str, field: str) -> None:
        value = params[field]
        if supplement is None:
            evidence = "no ACED in this file: the DX7II factory value"
        else:
            evidence = f"{field} = {value}"
            if value == factory[field]:
                evidence += " (factory)"
        emit(number, name, value, evidence)

    if supplement is not None and len(supplement.raw) == ACED_SIZE:
        mode_byte = supplement.raw[ACED_OFFSETS["poly_mode"]]
        if mode_byte & ~3:
            raise ValueError(f"poly_mode/unison byte {mode_byte} is outside 0-3; no mapping is defined")
    copied(64, "mono/poly (0 = poly)", "poly_mode")
    copied(65, "pitch bend range", "pitch_bend_range")
    copied(66, "pitch bend step", "pitch_bend_step")
    mode = params["portamento_mode"]
    if mode not in (0, 1):
        raise ValueError(f"portamento_mode {mode} is outside 0-1; no mapping is defined")
    emit(
        67,
        "portamento mode (0 = retain)",
        mode,
        f"portamento_mode = {DX7_PORTAMENTO_MODES[mode]} on the DX7II; the DX7 "
        "numbers the two modes the same way",
    )
    emit(
        68,
        "portamento glissando",
        0,
        "portamento_step is the size of the step, which a DX7 glissando cannot "
        "express: the glide is not carried over",
    )
    copied(69, "portamento time", "portamento_time")
    for number, label, fields in FUNCTION_CONTROLLERS:
        ranges = [params[field] for field in fields]
        assign = sum(1 << bit for bit, value in enumerate(ranges) if value)
        listed = ", ".join(
            f"{CONTROLLER_DESTINATIONS[bit]} {value}" for bit, value in enumerate(ranges)
        )
        emit(
            number,
            f"{label} range",
            max(ranges),
            f"the largest of {listed}" if any(ranges) else f"all of {listed}: control off",
        )
        emit(
            number + 1,
            f"{label} assign",
            assign,
            "no destination above zero: control off"
            if not assign
            else "a bit per destination above zero: "
            + " + ".join(
                CONTROLLER_DESTINATIONS[bit] for bit in range(3) if assign & (1 << bit)
            ),
        )
    return out


def function_parameter_messages(
    settings: list[list["FunctionParameter"]], channel: int = 0
) -> bytes:
    """The parameter changes of one *setting* per block, in one stream.

    A DX7 holds one function set at a time, so a stream is a row of blocks: the
    fourteen messages of the first setting, then those of the second, and so on —
    the register says the order and the block size, and the player sends the block
    of the voice about to be played.  Not one block per voice: two voices that ask
    for the same fourteen values ask for the same block, and SysEx has no way to
    say "this set is over" (`docs/tool/remapping-decisions.md`, D4).
    """
    stream = bytearray()
    for parameters in settings:
        for parameter in parameters:
            stream += parameter.message(channel)
    return bytes(stream)


#: One fractional key scaling: 246 bytes, the level map of **one voice**.
#: **[official]** DX7s Owner's Manual, MIDI DATA FORMAT *5-8 Fractional Key Level
#: Scaling Parameter*: for each operator one offset byte (``OFS``, -127..+127)
#: followed by 40 levels of 0-255, one per group of three keys.  The operator
#: columns of that table run OP6, OP5, OP4, OP3, OP2, OP1, and the byte offsets it
#: prints (0, 41, 82, 123, 164, 205) are the offset byte of each operator's block.
#: The instrument keeps this data on an FKS cartridge — *"Fractional Scaling data
#: cannot be stored in the DX's Internal Memory"*, and *"The RAM Fractional
#: Scaling Memory holds up to 64 Fractional Scalings, which are tied to the 64
#: Voices in the DX's Internal Memory"* — and the universal message carries two
#: of them (``sysex.FKS_SIGNATURES``).
#: The manual's own labels for the first and the last group are ``C-2`` and
#: ``G8``: they cannot both be right for 40 groups of three keys, and the first is
#: the one that agrees with the instrument's note naming (the manual calls the
#: 61-key keyboard ``C1~C6``, which is MIDI 36..96, so its ``C-2`` is MIDI 0), so
#: the groups tile the keyboard from the bottom and group 13 is MIDI 36.
FKS_SIZE = 246
FKS_GROUPS = 40
FKS_GROUP_NOTES = 3
FKS_OPERATORS = (6, 5, 4, 3, 2, 1)


def fks_group_of(note: int) -> int:
    """The 1-based group of three keys a MIDI note belongs to."""
    return note // FKS_GROUP_NOTES + 1


@dataclass(frozen=True)
class Fks:
    """One fractional key scaling record: what one voice scales, and by how much.

    ``offset[op]`` is -127..+127, ``levels[op]`` the 40 group levels 0-255.
    """

    raw: bytes
    index: int
    offset: dict  # operator number -> -127..127
    levels: dict  # operator number -> 40 levels 0-255

    @property
    def flat(self) -> bool:
        """True when every operator scales the same level everywhere."""
        return all(
            len(set(self.levels[op])) == 1 and not self.offset[op]
            for op in FKS_OPERATORS
        )

    def as_dict(self) -> dict:
        return {
            "index": self.index,
            "offset": {f"OP{op}": self.offset[op] for op in FKS_OPERATORS},
            "levels": {f"OP{op}": list(self.levels[op]) for op in FKS_OPERATORS},
            "raw": self.raw.hex(" "),
        }


def decode_fks(record: bytes, index: int = 0) -> Fks:
    """Decode one 246-byte fractional key scaling record."""
    if len(record) != FKS_SIZE:
        raise ValueError(
            f"fractional key scaling record must be {FKS_SIZE} bytes, got {len(record)}"
        )
    offset: dict[int, int] = {}
    levels: dict[int, tuple] = {}
    for position, op in enumerate(FKS_OPERATORS):
        base = position * (FKS_GROUPS + 1)
        value = record[base]
        offset[op] = value - 256 if value > 127 else value
        levels[op] = tuple(record[base + 1 : base + 1 + FKS_GROUPS])
    return Fks(raw=bytes(record), index=index, offset=offset, levels=levels)


#: The system set-up: the DX7II's memory of the settings that are not a voice —
#: its MIDI configuration, and the DX7 function memory it inherited.  112 bytes on
#: the wire: ``LM  8973S_`` and **102** bytes of payload.  Offsets 0-19 are the
#: MIDI block; the map and the rest of the record are in
#: `docs/instrument/dx7ii-sysex-format.md` §6.1.
SYSTEM_SETUP_SIZE = 102

#: ``(offset, name, low, high, factory value, what it is)`` — **[official]** DX7II
#: FD/D *MIDI Technical Data and Charts* §5-6, "System Set-up Parameters (g=6 h=1)",
#: which prints the number, the name, the range and the factory value of each.  The
#: names are the booklet's own, because they are what a reader can look up.
SYSTEM_SETUP_FIELDS = (
    (0, "TXCH", 0, 15, 0, "MIDI transmit channel"),
    (1, "CVMSW", 0, 1, 1, "MIDI channel voice message transmit switch"),
    (2, "RXCHA", 0, 16, 0, "MIDI receive channel, 16 = off"),
    (3, "RXCHB", 0, 16, 0, "MIDI receive channel, 16 = off"),
    (4, "OMNI", 0, 1, 1, "MIDI omni mode, 0 = off, 1 = on"),
    (5, "MCONTA", 11, 31, 12, "MIDI controller number"),
    (6, "MCONTB", 11, 31, 13, "MIDI controller number"),
    (7, "MCSNUM1", 11, 31, 14, "continuous slider 1 controller number"),
    (8, "MCSNUM2", 11, 31, 15, "continuous slider 2 controller number"),
    (9, "MKOEFG", 0, 2, 0, "key on/off mode, 0 = normal, 1 = odd, 2 = even"),
    (10, "PPCMOD", 0, 2, 1, "program change mode, 0 = off, 1 = normal, 2 = program"),
    (11, "LOCAL", 0, 1, 0, "local switch, 0 = off, 1 = on"),
    (12, "MTBFLG", 0, 1, 0, "MIDI transmit block flag"),
    (13, "MRBFLG", 0, 1, 0, "MIDI receive block flag"),
    (14, "SCMCH", 0, 15, 0, "system common receive channel, the device number"),
    (15, "SCMSW", 0, 1, 1, "system common message switch"),
    (16, "APTBNK1", 0, 15, 0, "cartridge appoint bank number"),
    (17, "APTBNK2", 0, 15, 2, "cartridge appoint bank number"),
    (18, "APTBNK3", 0, 15, 3, "cartridge appoint bank number"),
    (19, "PROTECT", 0, 3, 3, "memory protect, bit 0 = internal, bit 1 = cartridge"),
)


@dataclass(frozen=True)
class SystemSetting:
    """One setting of the system set-up, with the range the booklet prints."""

    offset: int
    name: str
    value: int
    low: int = 0
    high: int = 0
    factory: int = 0
    about: str = ""

    @property
    def out_of_range(self) -> bool:
        return not self.low <= self.value <= self.high

    @property
    def is_factory(self) -> bool:
        return self.value == self.factory

    def render(self) -> str:
        """``TXCH = 0 (0-15, factory 0)`` — value, range, the factory value, and a mark
        when the setting is not it.

        The factory number used to be replaced by the bare word ``factory`` when the
        value matched, so the line said ``(0-15, factory)``: a phrase that stopped
        where the number should be, and hid the factory value from the one case in
        which a reader wants to compare.
        """
        note = f"factory {self.factory}" + ("" if self.is_factory else ", changed")
        flag = "  ** OUT OF RANGE **" if self.out_of_range else ""
        return f"{self.name} = {self.value} ({self.low}-{self.high}, {note}){flag}"


def system_setup_fields(record: bytes) -> list[SystemSetting]:
    """The twenty settings of the MIDI block of a system set-up record.

    ``record`` is the message payload: 112 bytes with the ``LM  8973S_`` signature
    in front, or the 102 bytes of memory alone.  The other 82 bytes of the record
    hold the DX7 function memory and the program change buffer — the booklet lists
    their parameter numbers but **not their offsets here**, so they are not read
    and the report says so rather than printing numbers it cannot place.
    """
    if len(record) == SYSTEM_SETUP_SIZE + 10:
        record = record[10:]
    if len(record) != SYSTEM_SETUP_SIZE:
        raise ValueError(
            f"system set-up record must be {SYSTEM_SETUP_SIZE} bytes, "
            f"or {SYSTEM_SETUP_SIZE + 10} with its LM signature, got {len(record)}"
        )
    return [
        SystemSetting(offset, name, record[offset], low, high, factory, about)
        for offset, name, low, high, factory, about in SYSTEM_SETUP_FIELDS
    ]


def decode_supplement_bank(data: bytes, bank: int = 0) -> list[Supplement]:
    return [
        decode_supplement(r, i, bank)
        for i, r in enumerate(split_bank(data, SUPPLEMENT_SIZE))
    ]


def unpack_aced(record: bytes) -> bytes:
    """Expand one 35-byte AMEM record into Yamaha's 49-byte ACED order.

    Unused AMEM bits and reserved byte 25 have no expanded parameter destination.
    """
    if len(record) == ACED_SIZE:
        return bytes(record)
    if len(record) != SUPPLEMENT_SIZE:
        raise ValueError(f"packed supplement must be {SUPPLEMENT_SIZE} bytes, got {len(record)}")
    out = bytearray(ACED_SIZE)
    for field in AMEM_FIELDS:
        field.set(out, field.get(record))
    return bytes(out)


def pack_aced(record: bytes) -> bytes:
    """Pack expanded parameter values without silently clipping invalid fields."""
    if len(record) != ACED_SIZE:
        raise ValueError(f"ACED must be {ACED_SIZE} bytes, got {len(record)}")
    if record[ACED_OFFSETS["poly_mode"]] & ~3:
        raise ValueError("PMOD has bits outside its documented poly/unison field")
    out = bytearray(SUPPLEMENT_SIZE)
    for field in AMEM_FIELDS:
        value = field.get(record)
        if value > field.mask >> field.shift:
            raise ValueError(f"{field.name} value {value} does not fit packed AMEM")
        field.set(out, value)
    return bytes(out)


def decode_aced(record: bytes, index: int = 0) -> Supplement:
    """Read 49 expanded data bytes. Legacy packed format-05 input is refused."""
    if len(record) != ACED_SIZE:
        raise ValueError(f"ACED edit buffer must be {ACED_SIZE} bytes, got {len(record)}")
    return Supplement(raw=bytes(record), index=index, bank=0, standalone=True)


def decode_performance_bank(data: bytes) -> list[Performance]:
    """Decode a 0x7E ``LM  8973PM`` payload: 10-byte signature + 32 records."""
    if not data.startswith(PERFORMANCE_BANK_SIGNATURE):
        raise ValueError("not a DX7II performance bank (missing LM  8973PM)")
    body = data[len(PERFORMANCE_BANK_SIGNATURE) :]
    return [
        decode_performance(r, i) for i, r in enumerate(split_bank(body, PERFORMANCE_SIZE))
    ]


#: The fixed-frequency constant of a DX7 operator in the instrument's own log
#: domain, where one octave is ``1 << 24``.  In **fixed** oscillator mode the
#: frequency of an operator does not follow the key: it is
#:
#:     logfreq = (FIXED_LOG_UNIT * ((coarse & 3) * 100 + fine)) >> 3
#:     hertz  = 2 ** (logfreq / (1 << 24))
#:
#: so ``coarse & 3`` picks the decade (1, 10, 100, 1000 Hz) and ``fine`` walks up
#: within it in steps of ``log2(10)/100`` = 39.86 cents, from 1 Hz to 9,772 Hz.
#: **[verified]** the two ends and the four decades are what the DX7 Operating
#: Manual gives ("In Fixed Frequency mode, this lets you set the beginning
#: frequency to 1 Hz, 10 Hz, 100 Hz, or 1000 Hz"; "FREQUENCY COARSE 0.5-31
#: (1 Hz -10 kHz)"), and the formula is the one both the MSFA/Dexed engine and the
#: Faust port of it use (`osc_freq`, `EngineMkI`).  The DX7II shares the voice
#: format and the function; see ``docs/instrument/dx7ii-sysex-format.md``.
FIXED_LOG_UNIT = 4458616


def operator_ratio(block) -> float:
    """The ratio-mode frequency ratio of one operator: ``coarse × (1 + fine/100)``.

    ``coarse`` 0 means **0.5** (the manual's *"0.5-31"*), and the fine
    **multiplies**: the manual says *"FINE adjustment is possible over a range of
    from 1 to 1.99 times"*, Dexed adds the two in the log domain
    (``logfreq += coarsemul[coarse]``, then ``log(1 + 0.01 * fine)``) and hexter
    writes it as a product (``freq *= (1.0 + fine / 100.0)``).  A **sum** is a
    different number for every coarse above 1 — 2.50 against **3.00** at `FC` 2
    `FF` 50 — and the difference is a tuning one: see
    ``docs/instrument/detune.md`` §1.
    """
    coarse = block["osc_freq_coarse"] or 0.5
    return coarse * (1 + block["osc_freq_fine"] / 100)


#: The detune of one operator **measured on a real DX7 mk1**: the half range in
#: cents of the `-7` to `+7` field, at the six keys a tuner was read at.  It is a
#: 0.1 Hz reading, so its own resolution is ~2.7 cents at MIDI 36 and ~0.1 at
#: MIDI 96; the two directions differ a little and the mean of them is kept here.
#: **[source: measurement]** (Dexed issue 88), not our own measurement and not a
#: DX7II: ``docs/instrument/detune.md`` §4 has the table and the three other
#: readings of the same thing.
DETUNE_MEASURED_HALF_CENTS = {
    36: 12.7,   # C2 · the two directions it was read in: -12.5 and +12.9
    48: 10.55,  # C3 · -10.6 and +10.5
    60: 9.3,    # C4 · -9.4 and +9.2
    72: 7.15,   # C5 · -6.9 and +7.4
    84: 4.65,   # C6 · -4.4 and +4.9
    96: 2.45,   # C7 · -2.4 and +2.5
}

#: Dexed's ratio-mode osc_freq multiplies detuneRatio by the original
#: log frequency before adding the coarse and fine terms (detune.md §4).
DETUNE_DEXED = (0.0209, 0.396)


def operator_detune_cents(key: int, detune: int = 7, model: str = "measured") -> float:
    """What one operator's `DET` is worth at this key, in cents.

    ``detune`` is the byte of the operator (0-14, 7 = no detune) and ``key`` the
    MIDI note played: the offset is **relative**, so the same number is wider in
    the bass and narrower in the treble.

    Two models, because the sources disagree and the disagreement is the subject:

    * ``"measured"`` (the default) reads the six tuner values of
      :data:`DETUNE_MEASURED_HALF_CENTS`, interpolates them **linearly in the key**
      and extends the two end segments outside them.  At middle C the whole span
      of the field (`DET` 0 against 14) is ~19 cents;
    * ``"dexed"`` approximates ratio mode in floating point at A4 = 440 Hz:
      about 8.37 cents at middle C for seven steps in either direction.

    What this is *not*: a measurement of a DX7II, or of our own making. See
    ``docs/instrument/detune.md`` §4.
    """
    steps = detune - 7
    if model == "dexed":
        frequency = 440.0 * 2 ** ((key - 69) / 12)
        a, b = DETUNE_DEXED
        log_frequency = math.log2(frequency)
        detune_ratio = a * math.exp(-b * log_frequency) / 7
        return 1200.0 * detune_ratio * log_frequency * steps
    if model != "measured":
        raise ValueError(f"unknown detune model: {model!r}")
    return _detune_half_range(key) * steps / 7


def _detune_half_range(key: int) -> float:
    """The measured half range at a key: linear between the six readings.

    Outside 36..96 the closest segment is **extended**, and the result is floored
    at zero: nothing was measured below C2 or above C7, and an extension that
    went negative would be a physically impossible reading.  The extension, and
    the 0.1 Hz resolution of the readings themselves, are the two weak points of
    the model — ``docs/instrument/detune.md`` §4 and §10 say so.
    """
    keys = sorted(DETUNE_MEASURED_HALF_CENTS)
    if key <= keys[0]:
        low, high = keys[0], keys[1]
    elif key >= keys[-1]:
        low, high = keys[-2], keys[-1]
    else:
        low = max(k for k in keys if k <= key)
        high = min(k for k in keys if k > key)
    a, b = DETUNE_MEASURED_HALF_CENTS[low], DETUNE_MEASURED_HALF_CENTS[high]
    return max(0.0, a + (b - a) * (key - low) / (high - low))


def fixed_frequency(coarse: int, fine: int) -> float:
    """The frequency in Hz of an operator in fixed mode (OSC MODE = fixed)."""
    logfreq = (FIXED_LOG_UNIT * ((coarse & 3) * 100 + fine)) >> 3
    return 2 ** (logfreq / (1 << 24))


def hz_label(value: float, compact: bool = False) -> str:
    """A frequency: ``1.23 Hz``, ``316 Hz``, ``9.77 kHz``.

    ``compact`` drops the space and one decimal so that the whole label fits the
    six columns the operator table of a sheet gives to the ratio: ``1.23Hz``,
    ``316Hz``, ``9.8kHz``.
    """
    if compact:
        if value < 10:
            return f"{value:.2f}Hz"
        if value < 999.5:
            return f"{value:.0f}Hz"
        return f"{value / 1000:.1f}kHz"
    if value < 10:
        return f"{value:.2f} Hz"
    if value < 1000:
        return f"{value:.0f} Hz"
    return f"{value / 1000:.2f} kHz"


def fixed_decade(coarse: int) -> int:
    """The decade a fixed operator starts in: 0 = 1 Hz, 1 = 10, 2 = 100, 3 = 1k."""
    return coarse & 3


#: the twelve pitch-class names, with no octave: one spelling for the sheets
PITCH_CLASSES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def note_name(value: int) -> str:
    """Split point / break point style value (0-127) to a MIDI note name."""
    return f"{PITCH_CLASSES[value % 12]}{value // 12 - 1}"
