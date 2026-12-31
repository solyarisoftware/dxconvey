---
document_type: "reference"
completeness: "partial"
completeness_scope: "Memory blocks, record relationships and file representation."
verification: "Local aggregate, codecs and memory-report implementation reviewed."
limitations: "Remaining SYS offsets, device-specific record compatibility and hardware tuning calibration are unverified."
---

# The memory of the instrument

A voice bank stores **128 bytes per voice** in `VMEM` on both instruments.
**[DX7II only]** A matching `AMEM` bank adds 35 packed bytes per voice. Some of
these settings, such as modulation wheel response, apply to the whole instrument
on a DX7. Others, such as unison detune, have no DX7 equivalent.

**[DX7II only]** A performance refers to voice slots rather than storing copies.
It uses A in single mode and both A and B in dual or split mode. Editing a shared
voice can therefore change several performances. A performance dump alone tells
you which slots to look for, not how their voices are programmed.

Use `dxconvey instrument memory` to see the layouts understood by the tool.
Use `show sysex` to check what a particular file contains. Offsets below start
at zero, relative to the record, not the start of the SysEx message.

The `VCED` operator table gives **relative** offsets 0–20. Add the operator's
base offset (§2) to locate a field. The second table gives **absolute** offsets
126–154 within the voice. The supplement table shows the packed `AMEM` layout,
not the expanded `ACED` layout.

```bash
dxconvey instrument memory            # the three figures and the map
dxconvey instrument memory voice      # VCED and the packed AMEM supplement
dxconvey instrument memory performance # a performance: PCED, byte by byte
dxconvey instrument memory data       # the twelve blocks, and what the tool does
dxconvey instrument memory map        # how the blocks stand to each other
```

## 1. Two vocabularies, both Yamaha's

The DX7 «separated its operational parameters into two groups: **Voice data** and
**Function data**»; on the DX7II «Function data has been replaced by **Voice Effect data**
… This Voice Effect data can be adjusted as part of each Voice Memory» (*DX7II FD/D
Owner's Manual*, p. 53). Those are the **conceptual** names, and they are the ones this
tool's prose uses.

The **block** names come from the MIDI appendix — *"4 format numbers"* and *"8 types of
format"* — and they are what a file says:

| block | Yamaha's name | data | the tool |
| --- | --- | ---: | --- |
| `VCED` | Voice Parameters, the edit buffer | 155 B | reads; `convert` writes |
| `ACED` | Additional Parameters, the edit buffer | 49 B | reads; `convert` writes |
| `VMEM` | Voice Data, a bank of 32 voices | 4,096 B | reads; `convert` writes |
| `AMEM` | Additional Data, 32 voice effects | 1,120 B | reads |
| `PCED` | Performance Parameters, the edit buffer | 61 B | reads |
| `PMEM` | Packed 32 Performance, a bank | 1,642 B | reads |
| `SYS` | System set-up | 112 B | reads |
| `MTE` | Micro tuning edit buffer | 266 B | reads |
| `MTMEM` | Micro tuning memory 0 and 1 | 266 B each | reads |
| `MTC` | Micro tuning in cartridge | 266 B × 64 | reads |
| `FKSE` | Fractional scaling edit buffer | 502 B | reads |
| `FKSC` | Fractional scaling in cartridge | 502 B × 32 | reads |

`convert banks` writes `VMEM` (two banks for a complete 64-voice set).
`convert voices` writes one file per voice: the converted `VCED` and, **if the
source has a supplement**, an expanded `ACED`. The latter retains additional
settings for compatible readers; a DX7 does not use them. AMS and pitch EG
range are normalized to describe the converted voice. The current format `0x05`
implementation writes Yamaha's documented 49-byte individual edit buffer.
Packed AMEM remains 35 bytes per bank record; earlier 35-byte format-05 inputs
are refused rather than silently reinterpreted.

Stored tuning blocks are decoded into 128 positions (256 table bytes).
Their conversion to cents uses an explicitly declared model. Performance sheets
also print the intonation a performance *selects* and the corresponding theoretical
values Yamaha publishes; a selection alone is not user-memory contents.

`VCED`, `ACED`, `VMEM` and `AMEM` have distinct format numbers. The other eight
families share format `0x7E` and use an `LM` signature to identify the data. `docs/instrument/sysex-files.md` §2 has the message framing
and the bytes on the wire.

**The size is the data size the message declares**, and the eight `LM` blocks declare it
with their ten-byte name, so the number is not the payload of the record: a `PCED` is
51 B of record and 61 B with its signature (69 B fully framed on the wire), a `PMEM` is 32 of those records (1,632 B) under one
name, and a `FKSE` is two 246-byte curves under one name. The four dedicated formats have no `LM` signature. Cartridge multipliers count **groups**. Yamaha pp. 12–13 show repeated groups
inside one frame. The reader currently requires separately framed groups;
see [SysEx files](sysex-files.md) §2 for both lengths.

## 2. A voice: one block, or two

**A DX7 voice is `VCED`, 155 bytes**: six operators of 21 bytes — their envelope, their
level, their frequency, their keyboard scaling — then the pitch EG (8), the algorithm
(1), feedback (1), oscillator key sync (1, offset 136), the LFO (6), pitch modulation
sensitivity (1), transpose (1) and the name (10). That is 126 + 29 = 155 bytes.
In a bank, fields share bytes: six 17-byte operator records plus 26 voice bytes
make **128 bytes** per voice, or 4,096 bytes for 32 voices in `VMEM`. The packing is a
transcription of the parameter chart (`dx7.unpack_vced` / `dx7.pack_vced`).
Round trips normalize unused packed bits rather than promising arbitrary byte identity.

**[DX7II only]** A voice has additional parameters beside the core. In a bank,
the packed supplement is 35 bytes. It includes per-destination controller ranges
(three for the mod wheel, four for foot 1, breath and aftertouch), a second foot controller and a MIDI-in controller, the AM
sensitivity at 3 bits instead of 2, the LFO trigger, the pitch EG range and its rate
scaling depth, the pitch bend and portamento settings, unison, the voice mode, and one
fractional-key-scaling bit per operator.

Two properties of that block are worth knowing before reading its figure:

* **it uses packed bit fields**: nine of the 35 bytes (0–7 and 34) share
  per-operator flags or multiple parameters. Byte 4 carries four of them — the pitch EG range, the pitch EG by
  velocity, the LFO trigger and the random pitch fluctuation; byte 5 carries three, and
  bytes 6, 7 and 34 two each. A field is a mask and a shift, which is why the tool's
  table (`dx7.AMEM_FIELDS`) declares both;
* **it is parallel to the core bank**: `AMEM` is 32 packed records of 35 bytes.
  First `dxconvey` associates whole blocks by message order (§5). Only then
  does slot *i* in one block match slot *i* in the other. Neither names its partner.

A DX7 bank cannot store `AMEM`. Conversion can remap AM sensitivity and pitch EG
levels into the core and propose separate DX7 function settings. The loss
register distinguishes these from settings with no DX7 counterpart — [`../tool/convert-requirements.md`](../tool/convert-requirements.md).

### The block one field at a time

`--details` opens the packed block: one row per field with the offset, the **mask and the
shift** that find it, and what it is worth.  The mask is the part that matters — byte 4
holds four parameters, and without it a reader cannot say which bits are the pitch EG
range and which the LFO trigger:

```bash
dxconvey instrument memory voice --details
```

The command refuses `--details` on `data`, `map` and `performance`: a table of blocks, a
drawing of their links and the performance layout have no extra AMEM field table.
Some performance bytes do contain masks: offset 19, for example, selects the
A/B assignments for both sliders.

### The same table, with the bytes of one voice

The tables above are the **law**: they say what any voice holds, and they are the same for
every dump.  To read the bytes of *one* voice in that order — the order the manual's chart
prints, and the way to check a dump against it line by line — `show sysex` takes the entity
and puts a fourth column beside the rows:

```bash
dxconvey show sysex FILE.syx --slot 1        # the messages, then the voice's bytes
dxconvey show sysex FILE.syx --slot 1 --op 6 # select OP6 for the operator table
```

```
│ R1-R4 · the four rates           │ 0-99          │   0-3 │ 75 55 50 34 │
│ algorithm                                 │ 0-31, shown 1-32 │     134 │ 9          │
```

Three things a reader has to know about that column:

* the VCED keeps the six operators **6 → 1**, as the charts print them: bytes 0-20 are
  OP6 and 105-125 are OP1, so `--op 1` reads the last block and `--op 6` the first;
* the **byte is the value** in the `VCED`, which gives every parameter a byte of its own —
  so the column is the stored value in decimal. AMEM uses masks/shifts in its
  packed record; expanded ACED usually has one value per byte, with the shared
  PMOD byte split into poly/unison bits;
* a range that is a list of names is decoded beside the number (`1 (dual)`, `1 (fixed)`),
  because a byte chart and a front panel count the same thing in two languages.

## 3. A performance: 51 bytes that name voices

**[DX7II only]** `PCED` is one performance (61 bytes with its signature), `PMEM` is 32 of them (1,642
bytes). The record is the same in both — `dxconvey` decodes it with the same function —
and only the **place** differs: a `PMEM` record lives in a bank and has a slot number,
a `PCED` captures the edit buffer without a bank slot. It does not establish
what the instrument is playing now. A sheet prints `-` where it would print a slot, and the heading leaves the number
out. The 51 data bytes are:

| bytes | what |
| --- | --- |
| 0 | the key mode: 0 single, 1 dual, 2 split |
| 1-2 | **Voice A and Voice B**: internal references 0–63 correspond to displayed slots 1–64 |
| 3-5 | the micro tuning: table 0-12, key 0-11, switch |
| 6 | Dual detune, A against B (Dual; unresolved in Split) |
| 7 | the split point, a MIDI note |
| 8 | EG forced damping |
| 9-12 | the switches: sustain A/B, the foot switch and what it is assigned to, the soft pedal |
| 13-14 | the note shifts of A and B, 24 being none |
| 15-16 | the balance and the total volume |
| 17-19 | the two continuous sliders and their assignment |
| 20-22 | the pan: mode, control range, assign |
| 23-30 | the pan EG: four rates and four levels |
| 31-50 | the name, 20 characters |

**A reference is not proof that the voice is present.** The two internal banks
cover slots 1–32 and 33–64. Yamaha's technical booklet p. 19 specifies 0–127 for
`VNMA` and `VNMB`, and `instrument memory performance` prints that range.
The decoder accepts that range and the sheet adds one without wrapping:
raw 64 means a lookup for slot 65, not slot 1. This does not establish how the
hardware resolves higher values. In Single, byte 2 remains stored but voice B
is not played.

## 4. The instrument-level blocks

**[DX7II only]** `SYS` contains a ten-byte signature and a 102-byte system
set-up record. `show system` decodes 20 fields at offsets 0–19, including MIDI
channels, omni, local control and memory protect. It does not decode master tune
at offset 37 or the program change buffer at 38–101 (Yamaha p. 22). A voice alone cannot establish the instrument's
absolute tuning. See [the format reference](dx7ii-sysex-format.md) for coverage.

`MTE`, `MTMEM` and `MTC` are the intonations — 266 bytes each, one in the edit buffer,
two user memories, and a cartridge of 64. Each `FKSE` or `FKSC` message holds
**two** 246-byte fractional key scaling records plus the ten-byte signature.
For two records the tool uses the A/B part when supplied. For a full cartridge
(32 messages, 64 records) it looks up the voice slot
([`keyboard-level-scaling.md`](keyboard-level-scaling.md)).

## 5. What composes, and what refers

`instrument memory map` distinguishes composition from reference. Neither
relation guarantees that all required messages are present.

**How the reader pairs blocks.** In file order, `Bundle` attaches an `AMEM` to
the most recent `VMEM` still lacking a supplement, if any. Otherwise it keeps
one pending `AMEM` for the next `VMEM`. The same rule applies separately to
`ACED` and `VCED`. This is a reader convention, not a Yamaha identifier:
reordering messages can change the result.

* **composition** — `VCED` + `ACED` are one voice; `VMEM` + `AMEM` are the same voices
  packed into a bank, slot *i* with slot *i*. Nothing is named: the two halves are one
  object. A missing parallel block means absent information, not automatically
  malformed framing. Standalone VCED, ACED and AMEM inputs can be read; the tool
  reports partial content and limits what it can infer. A **performance is one block and not two**: `PCED` is its edit buffer,
  and the 51 bytes of its record are packed 32 times in `PMEM` behind a single ten-byte
  name — which is why a bank of performances is 1,642 bytes and not 32 × 61;
* **reference** — a performance stores two voice numbers and selects one
  intonation; a voice asks for fractional scaling through packed AMEM byte 0 or expanded ACED bytes 0-5.
  The flags do not contain the scaling curves. Editing a shared voice can affect
  every performance that uses it.

`MTE`/`MTMEM`/`MTC` and `FKSE`/`FKSC` appear on the right of an arrow only: they are where
a performance or a voice *points*, not part of what it is. `SYS` is in neither half — the
instrument's own set-up, which composes nothing and is named by nothing.

PCED/PMEM carry the pan-envelope rates and levels (bytes 23–30), not a sampled
audio curve. A target without this performance layer needs host-side reconstruction
— [`../tool/recipe.md`](../tool/recipe.md).

## 6. What a DX7 has, and what the rack unit has

A DX7 (mk1) has **two of the twelve**: `VCED` and `VMEM`. No performance layer, no Voice
Effect data, no instrument-level block — its controller ranges are *function parameters*,
one set for the whole instrument, transmitted as parameter-change messages and never saved
in a voice or a bank ([`function-parameters.md`](function-parameters.md)).

For the TX802 the reader supports shared voice formats, not every device-specific
layout. It recognizes TX802 performance data (`LM  8952PM`, 171 declared bytes
including the ten-byte signature, 179 framed) but does not decode it into a sheet ([`sysex-files.md`](sysex-files.md) §4).

## 7. Where these numbers come from

| claim | source |
| --- | --- |
| the two vocabularies: Voice data and Voice Effect data | DX7II FD/D Owner's Manual p. 53, quoted in [`controllers.md`](controllers.md) |
| the twelve blocks, their format numbers, signatures and sizes | DX7s Owner's Manual, *MIDI Data Formats* (p. 93, p. 97), in [`sysex-files.md`](sysex-files.md) §2 |
| the implemented packed supplement layout | [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §6, from the manual's parameter list, cross-checked against MK2toMK1 and DXConvert |
| the VCED and VMEM layouts | the DX7 Owner's Manual §5-1 parameter chart, through Dexed's `unpackProgram` (the code says so at `dx7.unpack_vced`) |
| the performance record, byte by byte | [`../tool/performance-display.md`](../tool/performance-display.md) §3 |
| the system set-up's parameters | the *Memory Management* and *MIDI Technical Data and Charts* booklets, in [`references.md`](references.md) |

The detailed AMEM rows use `dx7.AMEM_FIELDS`. The performance table in
`dxconvey/memory.py` describes the offsets read by `dx7.decode_performance`;
it is not generated from the decoder. `memory.BLOCKS` lists the twelve families. `tests/test_memory.py` holds the figures to the width of a drawing, and checks
that every field of the table appears in the figure and that the page names every block.
