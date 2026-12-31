---
document_type: "reference"
completeness: "partial"
completeness_scope: "Message/block/file distinctions and supported format families."
verification: "Local parser, codecs and synthetic-format regression contracts reviewed."
limitations: "Source-verified framing is not physical-instrument acceptance; hardware tuning calibration remains unmeasured."
---

# SysEx files: the message, the block, the file

**One sentence: a `.syx` file is a row of Yamaha System Exclusive messages
written to disk; the file name says nothing about what is inside, the type is in
the bytes, and one file can hold one voice or a whole instrument.**

This page is the map of the **files**. Three neighbours, and the question each
one answers:

| question | where |
| --- | --- |
| what is a `.syx`, and which kinds exist? | this page |
| what are the bytes *inside* each block? | [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) |
| what is the data model the tool is built on? | [`dx7-voice-as-pivot.md`](dx7-voice-as-pivot.md) |


Status of every statement, as elsewhere in this repository: **[verified]** against
the dumps of this repository, **[source]** from a reference (the list is in
[`references.md`](references.md)), **[open]** still a hypothesis.

---

## 1. What a `.syx` file is

Not a container with a header: it is the bytes of a MIDI System Exclusive
transmission — or of several, one after the other — written to disk unchanged.
Nothing is added on the way: no length, no index, no type, no instrument name.
Three consequences, and between them they explain most of the surprises of this
field.

1. **The extension says nothing.** `.syx` promises "MIDI SysEx bytes" and nothing
   more. A dump can sit in a file with any extension, and a file *named* `.syx`
   can be a hex listing, a Standard MIDI File with the SysEx inside it, or a
   voice bank whose last byte was cut off.
2. **Read the framing, not the filename.** Bulk data includes a byte count
   per group. Parameter changes and requests carry no such count. That is why `dxconvey show` reports what a
   file **is**, not what it **was called**.
3. **A file can hold several messages.** So "the type of a file" is not a lookup
   in a table of types, it is a *combination*; and the same combination comes
   out of different instruments, while some combinations come out of no
   instrument at all (§3, §6).

### 1.1 One message

```
F0 43 ss ff msb lsb  <data …>  cs F7
```

| bytes | what it is |
| --- | --- |
| `F0` | start of exclusive |
| `43` | Yamaha |
| `ss` | substatus (high nibble) and MIDI channel (low nibble) |
| `ff` | the type of the block: a **format number** (bulk dumps only) |
| `msb lsb` | the declared number of data bytes, 14 bit: `(msb << 7) \| lsb` |
| `data` | block-specific payload; ordinary supported voice/tuning blocks are seven-bit, FKS has separate eight-bit handling |
| `cs` | checksum: `(-sum(data)) & 0x7F` |
| `F7` | end of exclusive |

The substatus says which of three messages it is:

* **`0n` — bulk dump** (Yamaha's word for the transmission; a message that carries
  a whole bank is also called a *bank dump*): the layout above, the payload being
  one of the twelve blocks of §2;
* **`1n` — parameter change** (a *direct data change* when it addresses the edit
  buffer): `F0 43 1n gg pp dd F7`, three payload bytes, **no byte count and no
  checksum**;
* **`2n` — Yamaha dump request**: `F0 43 2n ff F7`; a universal request is
  `F0 43 2n 7E` + ten-byte LM identifier + `F7`. Yamaha's technical booklet p. 16
  includes no byte count. `dxconvey` reads that form and a count-bearing variant,
  `F0 43 2n ff msb lsb …`, from a secondary source.

The parser checks declared byte count, framing and checksum. A file's extension
or origin does not establish that it passes those checks.

For a bulk dump the type of the block is read in one of two ways, and that is the
only branch that matters:

* **`ff` ≠ `0x7E`**: a **format number** — four values exist, §2;
* **`ff` = `0x7E`**: a **universal dump**, identified by a 10-byte ASCII
  signature that opens the payload (`LM  xxxxxx`) — eight values exist, §2.

Anything else belongs to another corner of the DX family, or to no DX at all.

### 1.2 The one message that is not a block

The following parameter changes have been observed before voice-bank halves;
they are not bulk dumps:

```
first half:  F0 43 10 19 4D 00 F7
second half: F0 43 10 19 4D 01 F7
```

It is a parameter change to DX7II group 6/h=1, parameter 77 (`MRBFLG`, Receive
Block), documented on p. 22 of the technical booklet. It selects internal-memory
voices 1-32 or 33-64. The group/h byte is not an extra high bit of parameter 205;
use the DX7II address encoding, not an assumed DX7 interpretation.

The prefix is a real setting change. Its presence does not alone establish
which program created the file or an acknowledgement/pacing protocol.

### 1.3 What a file cannot carry

A dump is not a photograph of an instrument.  What a reader may look for and not
find, and where the answer actually lives:

| what the file cannot say | where it lives | the document that owns it |
| --- | --- | --- |
| **master tune** | **not in a voice**, and not in a bank: a DX7II carries it in its own **system set-up** record (`LM  8973S_`, 112 bytes, `MSTUNE`), a DX7 in the function memory that travels as a parameter change.  A voice dump is therefore silent about the absolute pitch of the voice it holds | [`function-parameters.md`](function-parameters.md) §1–§3, [`midi.md`](midi.md) §4 |
| **the fourteen function parameters** (64-77: the DX7's controller ranges, the bend, the portamento) | the DX7's function memory, which is not part of a voice: transmitted as **parameter change** messages, not as a dump | [`dx7-voice-as-pivot.md`](dx7-voice-as-pivot.md) §4.2, [`function-parameters.md`](function-parameters.md) |
| **user-tuning contents from a performance alone** | a performance selects a memory; its actual scale can be carried in a separate micro-tuning block | [`microtuning.md`](microtuning.md) |
| **the fractional key scaling curve** | an FKS-formatted cartridge.  A file **can** carry one (a record of its own, §2), and then the curve is in the file; the flag in a voice is not the curve | [`keyboard-level-scaling.md`](keyboard-level-scaling.md) |
| **the number the DX7II listens to for its MIDI controller** | the system set-up record, not the voice: the supplement holds four *ranges*, and the two numbers (`MCONTA`, `MCONTB`, 11-31) are system set-up parameters | [`midi.md`](midi.md) §1, [`controllers.md`](controllers.md) §8 |
| **the velocity the player used** | nowhere — and that is the point: a file holds each operator's *sensitivity* to velocity (`KVS`), a property of the voice, not the note that was played | [`key-velocity.md`](key-velocity.md) |
| **intermediate pitch-bias response** | the file stores controller depth; Yamaha publishes an aftertouch endpoint, not a complete cents-per-stored-step response law | [`detune.md`](detune.md) §10.3 **[open]** |

Two of those rows are the reason the missing thing is sometimes mistaken for a
decoding bug.  A **voice file cannot hold the DX7's function parameters** because
they are not part of a voice: the interface that carries them is a parameter
change, one number at a time, which is why a conversion to a DX7 has to
*recompose* them from the supplement rather than copy them
([`convert-requirements.md`](../tool/convert-requirements.md) §4).  And an **FKS
curve is not missing from the format**, only from most files: it travels as a
record of its own, so a dump that carries one is fully readable and a dump that
carries the flag alone is not a shortened file — it is a file whose voice memory
was saved without the scaling memory.

---

## 2. The twelve blocks Yamaha defines

**ACED and AMEM are different representations:** Yamaha's technical booklet p. 12
gives format 5 a 49-byte edit buffer (`F0 43 0n 05 00 31 … checksum F7`, 57 total).
AMEM has 1,120 bytes = 32 × 35 packed records. The codec implements that distinction
and refuses historical 35-byte format-05 records; no legacy inference is made.

The MIDI appendix of the DX7II is organised by **data type**, and each type has a
name and an abbreviation. These are the official ones, and they are the names
used in this repository.

**Four format numbers** — the block type is in the `ff` byte, the message is
`F0 43 0n ff msb lsb …`:

| `ff` | Yamaha's name | abbr | data B | on the wire | produced by |
| --- | --- | --- | --- | --- | --- |
| `0x00` | Voice Parameters (voice edit buffer) | **VCED** | 155 | 163 B | DX7 mk1, DX7II, TX802 |
| `0x05` | Additional Parameters (additional voice edit buffer) | **ACED** | 49 | 57 B | DX7II; TX802 specifics need separate verification |
| `0x06` | Additional Data (packed 32 additional voice) | **AMEM** | 1,120 | 1,128 B | DX7II |
| `0x09` | Voice Data (packed 32 voice) | **VMEM** | 4,096 | 4,104 B | DX7 mk1, DX7II, TX802 |

**Eight universal dumps** — the block type is in the `ff` byte (`0x7E`), the
message is `F0 43 0n 7E msb lsb` + the signature:

| signature | Yamaha's name | abbr | data B | on the wire |
| --- | --- | --- | --- | --- |
| `LM  8973PE` | Performance edit buffer | **PCED** | 61 | 69 B |
| `LM  8973PM` | Packed 32 performance | **PMEM** | 1,642 | 1,650 B |
| `LM  8973S_` | System set-up | **SYS** | 112 | 120 B |
| `LM  MCRYE_` | Micro tuning edit buffer | **MTE** | 266 | 274 B |
| `LM  MCRYM0` / `M1` | Micro tuning with memory 0 / 1 | **MTMEM** | 266 | 274 B |
| `LM  MCRYC_` | Micro tuning in cartridge | **MTC** | 266 × 64 | 17,221 B grouped |
| `LM  FKSYE_` | Fractional scaling edit buffer | **FKSE** | 502 | 510 B |
| `LM  FKSYC_` | Fractional scaling in cartridge | **FKSC** | 502 × 32 | 16,165 B grouped |

**A group need not be a complete message.** Yamaha's DX7II FD/D
[MIDI Technical Data and Charts](https://yamahablackboxes.cdn.prismic.io/yamahablackboxes/761b868d-3951-4181-ba59-dd3dae5e16d5_10+MIDI+Technical+Data+and+Charts.pdf),
printed pp. 12–13, places the repeat bracket around the two count bytes,
the declared data (including the signature) and the checksum. The four-byte
prefix and final `F7` occur once. For *n* equal groups of *d* declared bytes,
the grouped length is `5 + n × (d + 3)`. Two user tunings grouped this way
occupy 543 bytes, versus 548 for two separate messages.

**Reading:** `dxconvey` reads both layouts, one message per group (274 bytes per
tuning or 510 per scaling pair when separately framed).
The grouped totals are derived from Yamaha's diagram, not hardware captures.
Yamaha writes the memory number of `MCRYMx` as a binary 0 or 1 (p. 13); the digits
`0` and `1` are read as the same two blocks.
For the PMEM identifier discrepancy see [the format reference](dx7ii-sysex-format.md) §3.

**A micro tuning block is a table of 128 keys.** The 256 data bytes are two per key —
the high seven bits then the low, key *n* at bytes 2n and 2n+1 — and a key's position
runs 0-10794 (MSB 0-84, LSB 0-127). **[official]** Yamaha, *MIDI Technical Data and
Charts*, 5-7 (p. 23): the table gives the byte, the key and the two data bytes for the
whole keyboard, and its own offsets confirm the mapping — C0 at byte 48, C2 at 96, C4 at
144, C6 at 192, C8 at 240.

**What a position is worth is not documented.** The step the instrument publishes for its
own intonation table is 1200 / 1024 = 1.1719 cents (*TX802 Owner's Manual*, *Micro Tuning
Data Table*, p. 28), and a position that spans 0-10794 of them covers ten and a half
octaves. The tool therefore models each value as an absolute position relative
to the lowest key, not a deviation. That is a **model**, not a calibration, and the sheet says `[model]` beside the
arithmetic: `dx7.decode_micro_tuning` returns the 128 positions and
`dx7.micro_tuning_cents` the cents at that step. No dump written by an instrument has been
through a hardware calibration check here, so the unit stays a model
and not a measurement.

Four plus eight is twelve, and the manual counts it exactly that way: *"There are
4 format numbers as follows"* and, separately, *"There are 8 types of format"*.
**[source]** DX7s Owner's Manual, *MIDI Data Formats* (p. 93, the table, and
p. 97, the list of the eight signatures), and the Yamaha *AfterTouch* booklet
*MIDI Technical Data and Charts*, which reproduces the same table.

**A DX7 (mk1) has two of the twelve** — `VCED` and `VMEM` — and nothing else: no
performance layer, no supplement, no instrument-level memory. That single
sentence is the whole difference between the two synths, and it is also why a
conversion exists at all.

Two families sit just outside the table, and are named here because a file can
carry them:

* **TX7 / TX816** (a DX7 with 32 voices and 32 memories of their *function*
  parameters, "stored in pairs") add the format numbers `0x01` (one performance,
  94 data bytes) and `0x02` (the bank: 64 records of 64 bytes, of which the TX7
  uses 32). They are the ancestors of the DX7II performance — the manuals call
  the data *function* parameters and the DX7II calls the successor *performance*
  parameters — but they are **not** its `PCED`/`PMEM`, which travel as universal
  dumps with sizes of their own. **[official]** TX7 Owner's Manual, *MIDI data
  format* §2-5-1. (This is where the format table of `sysex.py` was wrong until
  an earlier implementation: it carried 61 and "unknown", misread from the entry beside the
  DX7II's `PCED`.)
* **The 4-operator family** (`DX21`, `DX27`, `DX100`, `TX81Z`, `DX11`, `V50`)
  uses the format numbers `0x03` (one voice) and `0x04` (the 32-voice bank), and
  sends its *additional* data as a universal dump instead. It is a **different
  voice record**, not a supplement to this one: converting between the two
  families is a mapping between engines, not a subtraction
  ([`dx7-voice-as-pivot.md`](dx7-voice-as-pivot.md) §4.3). **[source]** DX21
  Owner's Manual, *MIDI bulk data* (`f=3`, one voice) and MK2toMK1
  (`f=3` single voice, `f=4` bulk voice).

  > **Not a supplement, and not `ACED`.** The 4-operator family has no additional
  > voice block with a format number: its additional data travels as a universal
  > dump (`LM  8976AE` for the TX81Z, `LM  8023AE` for the DX11, `LM  8073AE` for
  > the V50), and `0x04` is the packed bank. `sysex.FORMATS` in this repository
  > previously said otherwise.

---

## 3. Three axes, and a fourth variable

"Which type of file is this?" is a question with three separate answers, and most
of the confusion in this field comes from mixing them.

| axis | the question | where the answer is |
| --- | --- | --- |
| **message** | which SysEx message is this? | the framing: substatus, then `ff` or the `LM` signature |
| **block** | which data type does it carry? | §2 — twelve values, with names Yamaha gave |
| **file** | what does the *file* hold, as a whole? | the combination of its messages |

And a fourth variable that is **not in the bytes at all**:

* **the writer** — the instrument, or an editor / librarian. An editor can
  concatenate dumps the instrument sends one at a time, can add its own
  bookkeeping messages, and can leave out a block the instrument would include.
  §1.2 is one of its traces, and §5 shows the arithmetic.

Two facts follow, and both are load-bearing for the tool:

* **A VMEM-only file does not establish which instrument produced it.** A
  bank extracted from DX7II data can have the same 4,104-byte message shape as
  a DX7 bank. Nothing in either file says which
  instrument wrote it. A tool that claimed one would be wrong half the time, so
  the honest verdict is "DX7 voice bank dump", and that is what `dxconvey show`
  prints.
* **A VMEM-only file does not establish the source instrument.** A present
  default supplement is structurally distinguishable from an absent one, even
  when it requires no adaptation under the tool's rules.

---

## 4. The four classes of input

For the tool the twelve blocks collapse into four classes, and the collapse is
what makes an input policy possible:

| class | what it holds | blocks | our name | the community also says |
| --- | --- | --- | --- | --- |
| **A** | **one voice** | `VCED`; `VCED` + `ACED` | **voice dump** | *single voice dump* — the DX7 Data Format Sheet calls it *"Single Voice Dump"* and *"Bulk Data for 1 Voice"*; in Dexed's issue tracker, *single patch sysex* |
| **B** | **voices, in banks** | 1..N × `VMEM`, each with its `AMEM` when it has one | **bank dump** | *32 voice bank*, *voice bank*, *bank sysex*; Dexed prints **cartridge** in its UI for exactly this, see §6 |
| **B'** | **voices and performances** | B + `PMEM` | **all-data dump** | *All Data*, *all data dump* — the manual's *All Data bulk dump* |
| **C** | **no voice at all** | `PCED`, `PMEM`, `SYS`, `MTE`/`MTMEM`/`MTC`, `FKSE`/`FKSC` | **instrument dump** | named one by one: *system dump*, *micro tuning dump*, *fractional scaling dump*, *performance dump* |
| **D** | — | 4-operator blocks, TX7/TX816, headerless payloads, Standard MIDI Files, hex listings | **out of the perimeter** | recognised and named, not read: a file made of these blocks is refused by name and not reported on (`bundle.Bundle.unread_blocks`, `sysex.UNREAD_SIGNATURES`, `sysex.UNREAD_FAMILIES`) |

Three notes on the names:

* **C is a grouping of ours**, not a Yamaha word. It is the *instrument level* of
  the data — everything above voice memory — and the phrase is already used in
  that sense in §6 of this page and in
  [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §0, whose terminology table
  calls these three dumps *"instrument level data"*. The community and the
  manuals name the individual dumps instead, and so should the tool's output: a
  *"micro tuning dump"*, not *"an instrument dump"*.
* **A performance is not a voice, and cannot become one.** It is a *pointer*: a
  mode (single / dual / split), voice A, voice B, performance data. A dump of
  performances alone carries no voice data at all, and a name like
  `single-performance-voice.syx` describes nothing that exists. The two things
  are separate: `PCED`/`PMEM` for a performance, `VCED`+`ACED` for a voice.
* **B and B' are the same file with different tails.** A DX7II bank dump and an
  All-Data dump of the same instrument share the voice memory block for block;
  the All-Data dump adds the performance bank (and, in the files of §5, the two
  bookkeeping messages).

---

## 5. The file types, instrument by instrument

The sizes are on the wire, framing and checksum included. A cell left `[open]` is
one this repository has no source for.

**DX7 (mk1) and DX9** — two of the twelve blocks, so two file types and no more:

| file | holds | size |
| --- | --- | --- |
| single voice | 1 × `VCED` | 163 B |
| bank of 32 voices | 1 × `VMEM` | 4,104 B |
| a DX7 ROM cartridge | 2 × `VMEM` (banks A and B) | 8,208 B, or two files |

**TX7 / TX816** — a DX7 plus its function memory: 32 voices and 32 *function*
memories, "stored in pairs" (the TX7 manual):

| file | holds | size |
| --- | --- | --- |
| single performance | 1 × `ff 0x01` | 102 B (94 data) **[official]** TX7 manual |
| the performance bank | 1 × `ff 0x02`, 64 records of 64 B | 4,104 B (4,096 data) **[official]** TX7 manual, and the TX7 itself uses the first 32 |

**DX7II-D / DX7II-FD** — the complete block family below; DX7s support must be verified separately:

| file | holds | size |
| --- | --- | --- |
| individual voice with supplement | `VCED` + expanded `ACED` | 220 B |
| voice bank, DX7 half | 1 × `VMEM` | 4,104 B |
| voice bank, DX7II | `VMEM` + `AMEM` | 5,232 B |
| half bank (what the panel calls `1~32`) | `VMEM` + `AMEM` + `PMEM` | 6,882 B |
| **All Data** — as the instrument sends it | 2 × (`VMEM`+`AMEM`) + `PMEM` | **12,114 B** |
| **All Data** — as an editor writes it | the same, plus two 7-byte messages §1.2 | **12,128 B** |
| a cartridge written in DX7 mode | 4 × `VMEM` — 128 voices | 16,416 B |
| voice & performance memory of a cartridge | the whole instrument, 64 voices and 32 performances | see the All-Data rows |
| performance bank | 1 × `PMEM` | 1,650 B |
| single performance | 1 × `PCED` | 69 B |
| system set-up | 1 × `SYS` | 120 B |
| micro tuning | 1 × `MTE`, or `MTMEM` | 274 B |
| micro tuning, cartridge | `MTC` | 17,221 B grouped; 274 B × 64 separately framed |
| fractional scaling | 1 × `FKSE` | 510 B |
| fractional scaling, cartridge | `FKSC` | 16,165 B grouped; 510 B × 32 separately framed |

**One VCED and one ACED pair in either order.** This does not generalize to
multiple voices: the reader uses message order to associate supplements, not
a voice name or stored slot number. See [Memory](memory.md) §5 for the rule.
The accepted orders do not establish which order the instrument transmits.

**TX802** — the reader recognizes `LM  8952PM` as TX802 performance data,
not DX7II PMEM. The listed 171 bytes include the signature (179 B framed).
The reader does not decode its contents. Recognition of common voice formats
does not verify every TX802 layout. **[source]** MK2toMK1, whose table reads
*TX802 Performance*, 171 byte. The same source notes that a TX802 dump may leave
the `F7` off the end of that block, a shape this tool does not read.

The two illustrated assembled layouts differ by two seven-byte parameter changes:

```
as the instrument sends it   2 × (4,104 + 1,128) + 1,650        = 12,114 B
as these files are written   12,114 + 7 + 7                     = 12,128 B
                             └ the two messages of §1.2 ┘
```

A librarian records a dump per half — the instrument sends one kind at a time —
and writes the halves into one file, adding a bookkeeping message in front of
each. A file assembled from those blocks may contain extra parameter changes.
Validate its messages rather than requiring one fixed total file size.

---

## 6. "Cartridge" is not a format

A cartridge is a piece of hardware: memory you plug in. What it holds is a
**memory block of the instrument**, and which block depends on the instrument and
on how the cartridge was formatted:

| what holds it | what one bank holds |
| --- | --- |
| DX7 cartridge | **32 voices**, and nothing else — a DX7 has no performance layer and no additional parameters |
| DX7II cartridge | **Voice & Performance Memory**: 64 voices (each one a `VMEM` record *and* its `AMEM` supplement), 32 performances, 1 system set-up, 2 user micro tunings. The manual defines that block as the contents of the internal memory and adds *"Voice & Performance Memory can also be stored in Cartridge Memory or in Disk Memory"*; a ROM cartridge carries **two** such banks (banks 1 and 2), so a DX7II cartridge is 128 voices and 64 performances |
| RAM4, formatted for something else | **Fractional Scaling Memory**: up to 64 scalings, tied to the 64 voices of internal memory — or **Micro Tuning Memory**: up to 63 tunings. The same cartridge, another data type |

```text
   one cartridge bank                     what a file can carry
 ┌──────────────────────────────────────┐
 │ VOICE & PERFORMANCE MEMORY           │
 │                                      │
 │  voices 1-64   VMEM 128 B + AMEM 35 B│──► VMEM 0x09   4,104 B  voices 1-32
 │                VMEM 128 B + AMEM 35 B│──► VMEM 0x09   4,104 B  voices 33-64
 │  32 performances                     │──► LM  8973PM  1,650 B
 │  1 system set-up                     │──► LM  8973S_    120 B
 │  2 user micro tunings                │──► LM  MCRYM0/M1 274 B each
 └──────────────────────────────────────┘
   (the AMEM messages of a dump ride beside the VMEM ones: 1,128 B each)

   a DX7 cartridge, same column           what a file can carry
 ┌──────────────────────────────────────┐
 │ VOICE MEMORY                         │
 │  32 voices     VMEM 128 B each       │──► VMEM 0x09   4,104 B  (one bank)
 └──────────────────────────────────────┘
   nothing else to carry: a DX7 has no performance layer, no supplement,
   no system set-up and no micro tuning memory.
```

So a DX7II cartridge is **not a bank of voices**: it is the whole instrument
below the instrument level — and the two blocks that *are* instrument level
(fractional scaling, micro tunings) have signatures of their own when they
travel, `LM  FKSYC_` and `LM  MCRYC_`. "Cartridge" says where the data sits, not
what shape it has. **[official]** DX7II-D Owner's Manual, *Memory Layout* and
*Types of Media* (the *Memory Management* booklet of the AfterTouch supplementals
says the same thing); **[source]** the
[RAM4 page](https://yamahablackboxes.com/collection/yamaha-ram4-cartridge/),
which lists the three data types in one paragraph.

**Two warnings about the word.**

* **A cartridge file is a stack of files.** The DX7II reads and writes the DX7's
  own voice record unchanged, so two 32-voice DX7 banks are how a 64-voice bank
  of the cartridge is written to a file or sent over MIDI: `A 1-32`, `A 33-64`,
  `B 1-32`, `B 33-64`, four files per cartridge, 128 voices. **But those
  four files are not a cartridge dump**, and this is the part worth knowing
  before reading them as one: the cartridge also held the `AMEM` supplement of
  each voice, the performances, the system set-up and the two user micro
  tunings, and none of that is in the files. What they contain is the **DX7 half**
  of 128 DX7II voices. Two consequences:

  * a VMEM-only extraction lacks the supplement; this is absent information,
    not evidence that the original voice had no DX7II settings;
  * complete cartridge reconstruction needs the other blocks as well.

  **[open]** whether the site extracted the voice data in DX7 mode or converted a
  DX7II dump by dropping the `AMEM` messages; either way the result is the same
  4,096 bytes per bank.

* **Dexed prints `cartridge` for a bank dump.** In Dexed's UI the word means
  "load a 32-voice `.syx`", i.e. class B, and its validation is on the size
  (4,104 / 4,096 bytes). It is a legitimate use of the word *file*, and it
  collides with the hardware sense above. In this repository *cartridge* keeps
  the hardware sense only, and the file is a **bank dump**; when a message must
  be understood by a Dexed user, the alias is named rather than the rule bent.

So: **the bank format is not "the DX7 format"**. It is the voice format of both
instruments. What is DX7-only is the *absence* of the second half:

```
DX7 voice       ┌───────────────────────────────────────┐
                │ voice data          VMEM     128 B    │  what a DX7 stores and plays
                └───────────────────────────────────────┘

DX7II voice     ┌───────────────────────────────────────┬───────────────────────┐
                │ voice data          VMEM     128 B    │ additional   AMEM  35 B│
                │ the same 128 bytes, byte for byte     │ what a DX7 cannot keep│
                └───────────────────────────────────────┴───────────────────────┘
                     │                                        │
                     │ a DX7 plays this, unchanged, when       │ nowhere to put it:
                     │ the second block holds nothing          │ AMS above 3, pitch EG
                     └───────────────────────┐                 │ range, EG bias, unison
                                             ▼                 │ detune, fractional scaling…
                                      the conversion ───────────┘
```

---

## 7. What the tool does with each class

`show` reads one file and reports what it holds; `show KIND` asks for one kind of
entity inside it; `convert` writes DX7 banks (`banks`) or one DX7 file per voice
(`voices`). What comes out depends on the class, and where the file cannot
answer, the command says so instead of printing zeros.

**[verified]** on synthetic inputs of each kind (built for this page) and on the
`.syx` files of this repository, which `tests/test_corpus.py`,
`tests/test_factory.py` and `tests/test_single_voice.py` pin.

| input | class | `show summary FILE` says | `convert` |
| --- | --- | --- | --- |
| 1 × `VCED` (163 B) | A | "voice dump (1 × VCED, 1 voice)", and the sheet is headed `VOICE ·` — no slot number | `voices`: one **163-byte** VCED file, and the register says "position 1 of the file (a voice dump has no slot number)" |
| `VCED` + `ACED` (220 B) | A | "voice dump (1 × VCED + 1 × ACED, 1 voice)", and the sheet describes the 49-byte expanded supplement | `voices`: one **220-byte** file with the documented 49-byte expanded supplement — so the export explains its own conversion |
| 1 × `VMEM` (4,104 B) | B | "DX7 (mk1) voice bank dump" | `banks`: a bank **identical byte for byte** — nothing to remap, and the register says `portability — unknown · supplement absent` |
| `VMEM` + `AMEM` (5,232 B) | B | "partial DX7II dump: …" | `banks`: a DX7 bank and a register distinguishing adaptations, separate settings and unsupported features |
| 2 × (`VMEM`+`AMEM`) + `PMEM` | B' | "DX7II All-Data dump", with 64 voices and 32 performances | `banks`: DX7 banks, plus the register |
| 4 × `VMEM` (16,416 B) | B | "DX7 (mk1) voice bank dump, **4 banks (128 voices)**" | `banks` **refused**: three or more banks are neither one nor two, and the message gives the count and says what to do instead |
| 1 × `PMEM` (1,650 B) | C | "DX7II performance bank dump"; `show performance` lists the 32 performances and marks missing voices with `?` beside their slot numbers. A full sheet requiring a missing voice is refused | `banks` refused, and `voices` too: *no voice in this source* |
| 1 × `PCED` (69 B) | C | standalone performance, no memory slot; inspection does not invent referenced voices | conversion requiring voices refuses if they are absent; no DX7 performance record is generated |
| 1 × `AMEM` (1,128 B) | B/C | "partial DX7II dump: 1 voice supplement bank (AMEM, 32 × 35 B)" | `banks` refused: there is no voice bank to convert |
| 1 × `ACED` (57 B) | C | "partial DX7II dump: 1 single voice supplement (ACED, no voice beside it)" | `voices`: *no voice in this source* |
| `FKSE`/`FKSC`, `MTE`/`MTMEM`/`MTC`, `SYS` | C | the inventory names the block ("DX7II system set-up dump", "DX7II micro tuning dump", …), and `show micro-tuning`, `key-scaling`, `system` list it | not exported |
| 0 bytes | — | *the file is empty*, and the command refuses it | refused: `NAME is empty` |
| 4,096 bytes with no framing | D | *the file is malformed*: junk before a message could be read, and the command refuses it | refused: `NAME is malformed:` and the first problem the parser found |
| a dump request, `F0 43 2n …` | D | *dump request: DX7 voice bank (32 voices), 4,096 data bytes* — it asks for a block, and it is not mistaken for a parameter change | — |

The perimeter of the tool, in one line: **it assembles class A, B and B' from
`VCED`, `ACED`, `VMEM`, `AMEM` and `PMEM`, reads the one `PCED` of the edit buffer
as the performance it is, and lists the rest of class C.** Class A
holds individual voices; a voice dump is the shape in
which single voices are published, and `convert voices` is what needed it.

`convert banks` accepts **one or two** `VMEM` banks and nothing else, which is
the shape of an All-Data dump and of a DX7 cartridge, and it now says what it
found instead of naming the count it wanted: a file of single voices is told to
use `voices`, and four banks are told they are four. It is why a DX7II
cartridge written in DX7 mode (4 × `VMEM`, 128 voices, §5) is a *readable* file
that `show` reports, `voices` converts and `banks` declines.

A directory is not an input of `show`: an input is one `.syx` file. To read a
whole folder, one line per file:

```bash
for f in YOUR_DIRECTORY/*.syx; do python3 -m dxconvey -q show all "$f"; done
```

---



---
## 9. Out of the perimeter

Named here so that the tool can recognise them and say so, instead of reporting
"not a DX7/DX7II dump file" about a file that *is* a Yamaha dump:

* **the 4-operator family** — `DX21`, `DX27`, `DX100`, `TX81Z`, `DX11`, `V50`:
  blocks `0x03`/`0x04` and the universal dumps `LM  8976AE`, `LM  8023AE`,
  `LM  8073AE`, `LM  8976PE`, `LM  8073PE`, `LM  8976PM`, `LM  8073PM`,
  `LM  MCRTE0/1`, `LM  8023S0`, `LM  8073S0`. A different voice record;
* **TX802 performance data, sequences and patterns** — `LM  8952PM` identifies
  TX802 performance data; other `LM` signatures belong to sequencers. **[source]** MK2toMK1 keeps a list
  of the ones it refuses to parse;
* **headerless payloads** — a bare 4,096-byte bank, a 4,103-byte frame
  missing its checksum, a bare 128-byte voice, a bare 155-byte `VCED`. They
  circulate, they are recoverable by writing the framing back, and they are *not*
  `.syx` files in the sense of §1. **[source]** MK2toMK1 `RepairDX7SysEx` repairs
  exactly these four sizes;
* **other containers** — a Standard MIDI File (`.mid`) with the SysEx inside, a
  hex listing in a text file, a `.dxc` voice file. Same data, different envelope.

---

## 10. Open points

* **[source-verified]** §1.2's changes select Yamaha Receive Block (group 6/h=1,
  parameter 77). Writer provenance and transfer pacing remain separate questions;
* **[open]** whether a DX7s voice is a DX7II voice with the supplement, or a DX7
  voice ([`dx7-voice-as-pivot.md`](dx7-voice-as-pivot.md) §7);
* **[closed]** the two options this document used to list as missing, and both
  are implemented: `performances` is implemented (one folder per
  performance, with its register and its index), and `--single-format vmem` was
  **decided against** — a framed VCED is the only form `voices` writes, and a
  bare 128-byte record would be a file no DX7 sends
  ([`convert-requirements.md`](../tool/convert-requirements.md) §2,
  [`dx7ii-to-dx7-conversion.md`](../tool/dx7ii-to-dx7-conversion.md) §5.2);

---

Where to read more:

* [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) — the bytes: framing, the
  format byte, the record layouts of `VMEM`, `AMEM` and `PCED`, the `LM`
  signatures, and the anatomy of an All-Data dump with offsets.
* [`dx7-voice-as-pivot.md`](dx7-voice-as-pivot.md) — the data model: why the
  128-byte voice is the pivot, what a supplement is, and where the model stops.
* [`references.md`](references.md) — the sources, manual by manual.
* [`remapping-decisions.md`](../tool/remapping-decisions.md) and
  [`peg-tables.md`](../tool/peg-tables.md) — what the conversion to a DX7 does with the
  parameters a DX7 has no place for.
