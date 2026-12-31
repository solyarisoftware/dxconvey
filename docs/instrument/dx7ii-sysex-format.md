---
document_type: "reference"
completeness: "partial"
completeness_scope: "Packed voice, supplement and performance layouts with broader block references."
verification: "Local codecs, synthetic regressions and available source evidence reviewed."
limitations: "No hardware acceptance or calibration tests. Some printed ranges conflict with other Yamaha tables or tool coverage."
---

# Yamaha DX7II SysEx formats — what these files contain, byte by byte

Reference for reading and converting supported DX7/DX7II records. What a SysEx
file is before its bytes — messages, blocks and file classes — is in
[`sysex-files.md`](sysex-files.md). A **[verified]** label here describes the cited
software/data check, not hardware acceptance;

everything marked **[source]** comes from the references (see
[`references.md`](references.md) for the full list with links); everything
marked **[open]** is still a hypothesis.

---

## 0. Terminology: Yamaha's own names

The DX7II owner's manual's MIDI appendix is organised by **data type**, and each
data type has a name and an abbreviation. These are the official ones, and they
are the names used in this repository:

| Abbreviation | Yamaha's name | Size | What it is |
| --- | --- | --- | --- |
| **VCED** | Voice Parameters | 155 B | one voice, in the edit buffer: 6 operators × 21 + pitch EG 8 + algorithm…LFO PMS 10 + transpose 1 + name 10 = exactly 155. The DX7 *function* parameters are **not** in it: they are a separate parameter space (group 2, parameters 64-77), sent as parameter change messages |
| **ACED** | Additional Parameters | 49 B | expanded individual edit-buffer data; see §6 |
| **PCED** | Performance Parameters | 61 B | one performance, in the edit buffer |
| **PMEM** | Packed 32 Performance | 1,642 B | 32 performances |
| **VMEM** | Voice Data / Packed 32 Voice | 4,096 B | 32 voices, in the **DX7's own packed format** |
| **AMEM** | Additional Data | 1,120 B | 32 packed voice supplements of 35 bytes each |
| — | System Set-Up / Micro Tuning / Fractional Key Scaling | — | instrument level data, transmitted as "universal" dumps (`LM  xxxxxx`, §3) |
| — | **All Data** | depends on included blocks | assembled memory messages; the illustration below does not include SYS, tuning or FKS |

The word used by the manual for the transmission itself is **bulk dump**; the
dump of everything is the **All Data** bulk dump. In this repository that file
is called a **DX7II All Data bulk dump** (`DX7IIAllDataDump` in the code, shown
as "DX7II All-Data dump").

A DX7 (mk1) has only VCED and VMEM: no performance, no additional parameters.
That single sentence is the whole difference between the two synths.

---

## 0.1 Anatomy of a DX7II All Data bulk dump


seven messages — two halves of voice memory (32 voices each) plus the
performance bank:

```
offset 0 ────────────────────────────────────────────────────────────────────
│ 7 B     direct data change      F0 43 10 19 4D 00 F7
├─ offset 7 ───────────────────────────────────────────────────────────────
│ 1,128 B AMEM  additional data   32 slots × 35 B   ┐
├─ offset 1,135 ───────────────────────────────────┴──────────────────────
│ 4,104 B VMEM  voice data        32 slots × 128 B  ┘  both index voices  1-32
├─ offset 5,239 ──────────────────────────────────────────────────────────
│ 7 B     direct data change      F0 43 10 19 4D 01 F7
├─ offset 5,246 ──────────────────────────────────────────────────────────
│ 1,128 B AMEM  additional data   32 slots × 35 B   ┐
├─ offset 6,374 ───────────────────────────────────┴──────────────────────
│ 4,104 B VMEM  voice data        32 slots × 128 B  ┘  both index voices 33-64
├─ offset 10,478 ─────────────────────────────────────────────────────────
│ 1,650 B PMEM  packed 32 performance  "LM  8973PM" + 32 slots × 51 B
offset 12,128 ───────────────────────────────────────────────────────────

1,128 = 8 header/footer bytes + 1,120 data     4,104 = 8 + 4,096
1,650 = 8 + 1,642 = 8 + 10 identifier + 32 × 51
```


the pairing of AMEM with VMEM is by order, not by offset. `python3 -m dxconvey
show sysex FILE` lists the messages of any file, with these offsets.

Voice slot *n* of the first AMEM and voice slot *n* of the first VMEM are the
two halves of the same DX7II voice; same for the second pair. That is why the
strip of voice memory is numbered 1-64 while each message holds 32 records.

## 0.2 One voice: DX7 versus DX7II

```
DX7 (mk1) voice — one record of 128 bytes, the "packed" VMEM format
┌──────────┬──────────┬──────────┬──────────┬──────────┬──────────┬─────────────┐
│ OP6  17 B│ OP5  17 B│ OP4  17 B│ OP3  17 B│ OP2  17 B│ OP1  17 B│      26 B   │
└──────────┴──────────┴──────────┴──────────┴──────────┴──────────┴─────────────┘
                                                                     │
   pitch EG rates 1-4 + levels 1-4 (8 B) · algorithm · feedback/sync · LFO
   speed/delay/PMD/AMD · LFO wave+sync+pitch mod sens · transpose
   · voice name, 10 ASCII characters (bytes 118-127) ─────────────────┘

   Not in the record: the 14 "function parameters" of group 2
   (mono/poly, pitch bend, portamento, controller ranges…, numbers 64-77:
   `docs/instrument/function-parameters.md`). A DX7 sends them
   separately; a DX7II keeps its own, richer version of them in ACED/AMEM.

DX7II voice — the same 128 bytes, untouched, plus 35 more
┌───────────────────────────────────────────────┬────────────────────────────────┐
│ voice data (VMEM)      128 B                    │ packed AMEM record      35 B   │
│ the DX7 voice above, byte for byte             │ what a DX7 cannot store        │
└───────────────────────────────────────────────┴────────────────────────────────┘
        │                                                  │
        │ extract the first block → a DX7 plays it          │ nowhere to put it
        │ unchanged if the second block holds nothing       │ on a DX7 (see §6)
        └───────────────────────────────────────────────────┘
```

A present supplement at factory defaults is still a real block; its absence
is different information and must not be replaced by assumed defaults.

## 0.3 One performance: how it points at two voices

A performance references slots across the complete voice memory, not a private copy of
its voices. As a synthetic example, A can reference slot 31 and B slot 34: the first
belongs to the first 32-voice bank, the second to the next. Single plays A only; dual
plays both; split plays A below its split point and B from that point upward.



---

## 1. Message framing

```
F0 43 ss ff msb lsb  <data …>  cs F7
 │  │  │  │  │   │              │  └ EOX, end of exclusive
 │  │  │  │  │   │              └ checksum: (-sum(data)) & 0x7F
 │  │  │  │  │   └ number of data bytes, 14 bit: (msb << 7) | lsb
 │  │  │  │  └───┘
 │  │  │  └ format number (see §2)
 │  │  └ substatus (high nibble) and MIDI channel (low nibble):
 │  │    0n = bulk/bank dump (the format above applies)
 │  │    1n = parameter change / direct data change: F0 43 1n gg pp dd F7
 │  │         (three payload bytes, *no* byte count and *no* checksum)
 │  │    2n = Yamaha request: F0 43 2n ff F7
 │  │         universal: F0 43 2n 7E <10-byte LM identifier> F7
 │  │         no byte count and no checksum (technical booklet p. 16)
 │  └ manufacturer ID 0x43 = Yamaha
 └ SOX, start of exclusive
```

Framing and checksum tests verify supported message shapes; actual input
validity is reported per file, not assumed from a collection-wide check.

In the example in §4 two 7-byte messages do *not* follow the bulk layout — they are
parameter changes:

```
first half:  F0 43 10 19 4D 00 F7
second half: F0 43 10 19 4D 01 F7
```

**[source-verified]** Address `0x19` means group 6, h=1; parameter `0x4D` is
77 decimal, `MRBFLG`, the MIDI Receive Block setting in Yamaha's technical booklet
p. 22. It selects the receiving internal-memory half; it is not an unknown
bookkeeping opcode. Independent reports of the prefix include:

* the author of DX7II-Librarian reports the header `F0 43 1F 19 4D 01 F7` in
  front of a half voice bank dumped from his own DX7II-FD (value `01`, then an
  1,128-byte AMEM message) — the device/channel byte differs (`1F` vs `10`),
  which simply means a different MIDI channel;
* on sysexdb a DX7 message uploaded by another user begins with
  `F0 43 10 19 4D 00 F7` followed by a universal dump (`F0 43 00 7E 03 76 …`).

Receive Block selects internal voices 1-32 or 33-64. A prefix occurrence alone
does not prove which librarian created the file. MK2toMK1 expects an "All dump" of exactly 12,114
bytes, without the two parameter changes. Fixed total-size expectations are a
secondary-tool convention, not proof that an instrument or librarian cannot add
valid setting changes to an assembled stream.

Do not decode the low bits of the DX7II group/h byte as an extra parameter bit
using the older DX7 parameter-space convention. The DX7II table identifies this
as group 6/h=1, parameter 77 (Receive Block), not an undocumented parameter 205.

## 2. Format numbers (`ff`)

| `ff` | Name | Content | Data bytes | Source |
| --- | --- | --- | --- | --- |
| `0x00` | VCED | DX7 single voice, edit buffer | 155 | Yamaha |
| `0x01` | PERF1 | TX7/TX816 performance, edit buffer | 94 | **[official]** TX7 manual |
| `0x02` | PERF64 | TX7/TX816 performance bank, 64 records of 64 B (the first 32 used) | 4,096 | **[official]** TX7 manual |
| `0x03` | VCED4 | 4-operator single voice (`DX21`, `TX81Z`, `DX11`, `V50`) | 93 | MK2toMK1 |
| `0x04` | VMEM4 | 4-operator voice bank, 32 voices | 4,096 | MK2toMK1 |
| `0x05` | ACED | DX7II expanded single voice supplement | 49 | Yamaha technical booklet p. 12 |
| `0x06` | AMEM | DX7II voice bank supplement, 32 records | 1,120 | **[verified]** |
| `0x09` | VMEM | DX7 voice bank, 32 voices x 128 bytes | 4,096 | Yamaha |
| `0x7E` | – | "universal dump": identified by a 10-byte `LM` signature | see §3 | MK2toMK1 |

The 4-operator family is not a supplement to this one but a different voice
record, and its *additional* voice data has no format number: it travels as a
universal dump (`LM  8976AE`, `LM  8023AE`, `LM  8073AE`). So `0x04` is the bank
and not a supplement ([`sysex-files.md`](sysex-files.md) §2).

## 3. Universal dumps (`0x7E`) and the `LM` signatures

The first 10 data bytes are an ASCII identifier; the ones relevant here
(the full list, including DX11/V50/TX81Z, is in MK2toMK1 `units/untDXUtils.pas`):

| Signature | Content | Data bytes |
| --- | --- | --- |
| `LM  8973PE` | DX7II performance, edit buffer | 61 |
| `LM  8973PM` | DX7II performance bank, 32 performances | 1,642 | 
| `LM  8973S_` | DX7II system setup | 112 |
| `LM  MCRYE_` | DX7II micro tuning, edit buffer | 266 |
| `LM  MCRYM0` / `LM  MCRYM1` | DX7II micro tuning memory 0 / 1 | 266 |
| `LM  MCRYC_` | DX7II micro tuning cartridge | 266 |
| `LM  FKSYE_` / `LM  FKSYC_` | DX7II fractional key scaling | 502 |
| `LM  8952PM` | TX802 performance | 171 |

Yamaha's *MIDI Technical Data and Charts*, p. 13, prints `9873PM`.
The signature in the files checked and in `sysex.LM_SIGNATURES` is `8973PM`;
the reader does not treat the two spellings as aliases. The table above uses
the reader's signature notation, not a literal transcription of the booklet.

For universal bulk transfers Yamaha brackets **byte count through checksum**
as a repeat group (pp. 12–13). The framing in §1 shows one group. The parser
reads one group per frame or several; see [SysEx files](sysex-files.md) §2.

PMEM declares 10 + 32 × 51 = **1,642 payload bytes**. Header, checksum and EOX
bring the framed message to **1,650 bytes**; checksum is not part of declared data.

The 256 data bytes of a micro tuning block are 128 keys of two, and the tool decodes them
(`dx7.decode_micro_tuning`); what a position is worth is a model, and
[`sysex-files.md`](sysex-files.md) §2 says which and why.

A missing tuning-data message means no stored user-table contents were read.
It does not imply that enabled preset tuning was inaudible.

## 4. The DX7II All-Data dump (one `.syx`)

The illustrated assembled example contains these seven messages:

| # | Offset | Length | Format | Content |
| --- | --- | --- | --- | --- |
| 1 | 0 | 7 | – | direct data change `0x19 0x4D 0x00` |
| 2 | 7 | 1,128 | `0x06` | AMEM supplement bank for voices 1-32 (1,120 B) |
| 3 | 1,135 | 4,104 | `0x09` | VMEM DX7 bank, voices 1-32 (4,096 B) |
| 4 | 5,239 | 7 | – | direct data change `0x19 0x4D 0x01` |
| 5 | 5,246 | 1,128 | `0x06` | AMEM supplement bank for voices 33-64 |
| 6 | 6,374 | 4,104 | `0x09` | VMEM DX7 bank, voices 33-64 |
| 7 | 10,478 | 1,650 | `0x7E` | PMEM performance bank (`LM  8973PM`) |


the pairing of AMEM with VMEM is by order, not by offset.

Model of the data:

```
DX7II voice  =  VMEM record (128 B: the complete DX7 voice)
              + AMEM record ( 35 B: the DX7II-only parameters)
performance  =  mode (single/dual/split) + voice A + voice B + performance data
```

Yamaha lists **0–127** for both voice numbers (p. 19). The internal 64-voice
set covers raw 0–63: displayed slots 1–32 in the first bank and 33–64 in the
second. The reader adds one without wrapping. A reference outside the supplied
banks does not identify a voice in the file or an edit-buffer position.

## 5. VMEM record: the DX7 voice, 128 bytes

**[source]** "DX7 Data Format" packing table (Dexed `doc/sysex-format.txt`),
identical to the record in MK2toMK1 `units/untDX7Voice.pas`. **[verified]** the
factory `INIT VOICE` record decodes to a single sine (OP1 output 99, ratio 1,
all other operators at output 0, algorithm 1).

| Offset | Content |
| --- | --- |
| 0-16 | OP6: R1 R2 R3 R4, L1 L2 L3 L4, BP, LD, RD, `\|000\|RC\|LC\|`, `\|DET(4)\|RS(3)\|`, `\|00\|KVS\|AMS\|`, OL, `\|0\|FC(5)\|M(1)\|`, FF |
| 17-33 | OP5, same 17 fields |
| 34-50 | OP4 |
| 51-67 | OP3 |
| 68-84 | OP2 |
| 85-101 | OP1 |
| 102-105 | pitch EG rates 1-4 (what the pitch EG is: `envelope-generator.md` §6.1) |
| 106-109 | pitch EG levels 1-4 |
| 110 | algorithm, stored 0-31 (displayed 1-32) — what the number means: [`dx7-algorithms.md`](dx7-algorithms.md) |
| 111 | `\|000\|OKS(1)\|FB(3)\|` — oscillator key sync, feedback |
| | **[verified, and repaired]** bit 3 is `OKS` and bits 0-2 are `FB`; the two were read the other way round until the Dexed field cross-check (see below). Dexed's `packProgram` writes `(feedback & 7) \| ((sync & 1) << 3)`, and the DX7 Owner's Manual §5-1 prints the same `\|000\|OKS(1)\|FB(3)\|` |
| 112 | LFO speed |
| 113 | LFO delay |
| 114 | LFO pitch modulation depth |
| 115 | LFO amplitude modulation depth |
| 116 | `\|LPMS(3)\|LFW(3)\|LKS(1)\|` — pitch mod sens, waveform, LFO sync |
| 117 | transpose (0-48, 24 = C3/centre) |
| 118-127 | voice name, 10 ASCII characters |

Per-operator fields, with the value packed in the two composite bytes:

| Field | Range | Notes |
| --- | --- | --- |
| R1-R4, L1-L4 | 0-99 | EG rates and levels |
| BP | 0-99 | keyboard level scaling break point, C3 = 39 |
| LD, RD | 0-99 | left/right depth |
| LC, RC | 0-3 | left/right curve (0 = -LIN, 1 = -EXP, 2 = +EXP, 3 = +LIN) |
| DET | 0-14 | 7 = no detune |
| RS | 0-7 | keyboard rate scaling |
| KVS | 0-7 | key velocity sensitivity |
| AMS | 0-3 | amplitude modulation sensitivity — **in DX7II the supplement can extend this to 0-7** |
| OL | 0-99 | operator output level |
| FC | 0-31 | frequency coarse |
| M | 0-1 | oscillator mode (0 = ratio, 1 = fixed) |
| FF | 0-99 | frequency fine |

### 5.1 In fixed mode the frequency is a number of Hz

When `M` = 1 the operator does not follow the key: its frequency is a fixed
number of Hz, and both `FC` and `FF` are read differently. Only the **low two
bits** of the coarse pick the decade, and the fine walks up inside it in steps of
`log2(10)/100` = 39.86 cents:

```text
logfreq = (4458616 * ((FC & 3) * 100 + FF)) >> 3       # 2^24 per octave
hertz   = 2 ** (logfreq / 2**24)
```

| `FC & 3` | the decade it starts in | with `FF` = 99 |
| --- | --- | --- |
| 0 | 1 Hz | 9.77 Hz |
| 1 | 10 Hz | 97.7 Hz |
| 2 | 100 Hz | 977 Hz |
| 3 | 1000 Hz | 9,772 Hz |

**[official]** both ends and the four decades are what the DX7 Operating Manual
publishes: *"FREQUENCY COARSE 0.5-31 (1 Hz -10 kHz)"* and *"In Fixed Frequency
mode, this lets you set the beginning frequency to 1 Hz, 10 Hz, 100 Hz, or 1000
Hz"*; the manual also says what it is for — *"Fixed frequency carriers and
modulators are used for a lot of different things — adding grit to a tone, adding
fixed-frequency formants to vocal sounds, adding the sound of a pick on a guitar.
You can create a chorusing effect by putting the carrier in fixed-frequency mode
below 3Hz"* (the same archive as the factory banks, Yamaha Black Boxes).
**[source: two implementations]** the formula itself is the one the MSFA/Dexed
engine uses (`source/msfa/dx7note.cc`, `osc_freq`: the constant is commented as
`((1 << 24) * log(10) / log(2) * .01) << 3`) and the Faust port of that engine
(`dx7/operator.lib`), which is where we read the `& 3`.

Consequences we use: `dx7.fixed_frequency()` computes the number, the `voice`
sheet prints it instead of the word `fixed` (`OP6  modulator d1    234Hz`), and
the sound classifier's "slow modulator" rule is now a threshold in Hz (below
20 Hz) rather than on the coarse byte
(`docs/tool/sound-description.md` §3.3).

Two things this does not settle: the **DX7II** shares the voice format and this
function, but our sources are about the DX7 mk1 (the range table is the same in
both manuals we have); and the **detune** of a fixed operator: hexter ignores
it, while Dexed adds a tiny amount for positive detune only
(`logfreq += 13457 * (detune - 7)`, about one cent per step) and the manual says
nothing, so we neither confirm nor use it.

The name of the record is at offset 118; a slot is considered "factory INIT"
when the whole 128 bytes equal the template `INIT_VOICE` in `dxconvey/dx7.py`
(template identity is a software predicate, not a hardware allocation claim).

## 6. AMEM record: the DX7II supplement, 35 bytes

**[source: two independent implementations, consistent]**
MK2toMK1 `units/untDX7IISupplement.pas` (record layout) and DXConvert 3.2.4
`DXconvert/dx7.py` (`amem2aced`) + `DXconvert/DXC.py` (`pre_write`) agree on
every field. Bit fields are packed low to high, as usual for Yamaha data.

| Offset | Field | Range | Notes |
| --- | --- | --- | --- |
| 0 | scaling mode, per operator | bits 0-5 | **bit 5 = OP1 … bit 0 = OP6**; 0 = normal, 1 = fractional.  AMEM carries these flags; curves require separate FKS messages, which an assembled dump can include |
| 1 | AMS of OP5 (bits 3-5) and OP6 (bits 0-2) | 0-7 | amplitude modulation sensitivity |
| 2 | AMS of OP3 (3-5) and OP4 (0-2) | 0-7 | |
| 3 | AMS of OP1 (3-5) and OP2 (0-2) | 0-7 |  |
| 4 | bits 0-1 `PEGR`, bit 2 `LTRG`, bit 3 `VPSW`, bits 4-6 `RNDP` | | pitch EG range (0 = 8va, 1 = 4va, 2 = 1va, 3 = 1/2va), LFO trigger, **pitch EG by velocity** (`VPSW`), random pitch fluctuation |
| 5 | bits 0-1 `PMOD`, bits 2-5 `PBR` | | poly/mono and unison (bit 0 = poly/mono, bit 1 = unison), pitch bend range (0-12) |
| 6 | bits 0-3 `PBS`, bits 4-5 `PBM` | | pitch bend step 0-12; modes 0-3: normal, low, high, key on (`controllers.md` §7) |
| 7 | bit 0 `PORM`, bits 1-4 `PQNT` | | portamento mode, portamento step |
| 8 | portamento time | 0-99 | |
| 9-11 | modulation wheel: pitch mod, ampl mod, EG bias range | 0-99 | |
| 12-15 | foot controller 1: pitch mod, ampl mod, EG bias, volume | 0-99 | |
| 16-19 | breath controller: pitch mod, ampl mod, EG bias, pitch bias | 0–99; pitch bias 0–100 | `BCPB` at 19, neutral 50 |
| 20-23 | after touch: pitch mod, ampl mod, EG bias, pitch bias | 0–99; pitch bias 0–100 | `ATPB` at 23, neutral 50 |
| 24 | pitch EG rate scaling depth | 0-7 | |
| 25 | reserved | | |
| 26-29 | foot controller 2: pitch mod, ampl mod, EG bias, volume | 0-99 | |
| 30-33 | MIDI controller: pitch mod, ampl mod, EG bias, volume | 0-99 | |
| 34 | bits 0-2 unison detune depth, bit 3 `FCCS1` | 0-7 / 0-1 | how much the two layers of a unison voice are detuned; foot controller 1 used as CS1 |

32 records of 35 bytes = 1,120 bytes per bank; the records are indexed like the
voices of the matching VMEM bank. Individual format `0x05` instead uses 49 expanded
data bytes (`00 31` count, 57 framed bytes): Yamaha's *MIDI Technical Data and Charts*,
p. 12. Page 18 lists parameter numbers 0-38 then 64-73; the reserved address gap
is not bulk padding. The packed layout is on p. 21. The codec preserves original
49-byte inputs and rejects old 35-byte format-05 records, while bank AMEM remains
format `0x06`. Physical-instrument acceptance has not been tested.

These fields are not in a DX7 voice record. Some have separate DX7 function
counterparts, others need remapping or have no target. `INIT_SUPPLEMENT` is a
decoding/comparison template, not proof of unknown source settings.

**What a corpus of DX7II records contains** — how many slots hold a non-default
value in each field — is a count of the patches, not of the format, and is kept
beside them.

### ACED parameter addresses (group `0x18`)

**[source]** The DX7II manual appendix (as transcribed in the references) lists
every additional parameter with the parameter change message that sets it. These
are the addresses, and they confirm the layout above independently:

| Address | Parameter |
| --- | --- |
| `0x18 00`-`0x18 05` | scaling mode, OP6 → OP1 (so the bit order of AMEM byte 0 runs OP6 = bit 0 … OP1 = bit 5) |
| `0x18 06`-`0x18 0B` | amplitude modulation sensitivity, OP6 → OP1 |
| `0x18 0C` | pitch EG range (`PEGR`) |
| `0x18 0D` / `0x18 0E` | LFO trigger / pitch EG by velocity |
| `0x18 0F` | poly/mono and unison |
| `0x18 10` / `0x18 11` / `0x18 12` | pitch bend range / step / mode |
| `0x18 13` | random pitch fluctuation |
| `0x18 14`-`0x18 16` | portamento mode / step / time |
| `0x18 17`-`0x18 19` | modulation wheel: pitch mod, amplitude mod, EG bias range |
| `0x18 1A`-`0x18 1D` | foot controller 1: pitch mod, amplitude mod, EG bias, volume |
| `0x18 1E`-`0x18 21` | breath controller: pitch mod, amplitude mod, EG bias, pitch bias |
| `0x18 22`-`0x18 25` | after touch: pitch mod, amplitude mod, EG bias, pitch bias |
| `0x18 26` | pitch EG rate scaling depth |
| `0x18 40`-`0x18 43` | foot controller 2: pitch mod, amplitude mod, EG bias, volume |
| `0x18 44`-`0x18 47` | MIDI in controller: pitch mod, amplitude mod, EG bias, volume |
| `0x18 48` | unison detune depth |
| `0x18 49` | foot controller 1 used as CS1 |

Do not equate the 25 reserved **parameter numbers** 39–63 with the single
reserved **AMEM byte** 25. Neither occupies a slot in the 49-byte ACED payload.
Parameter 64 (`0x40`, FC2 pitch modulation) is at decimal ACED offset 39.

For `BCPB` and `ATPB`, Yamaha pp. 18 and 21 give the ranges and packed
locations respectively. Page 18 explicitly includes 100 (`0x64`) for both,
unlike the Tonmeister transcription ending at `0x63`. The decoder follows Yamaha.

**[resolved]** `UDTN` is unison detune depth, not a micro-tuning table number.
Its stored nonzero value is effective only when unison mode is active. Micro-tuning
data, if present, is carried by separate messages.

A performance carries the tuning selection and an enable switch per voice. A nonzero
selection alone does not establish audible tuning; only active, enabled voices use it.
Published TX802 theoretical values are used for tabulated presets; user-memory values
need matching data and unpublished presets remain unknown.



### Implemented in code, and checked against the data

The table above is `AMEM_FIELDS` in `dxconvey/dx7.py`: one descriptor per
field (offset, mask, shift, value labels), plus `Supplement.changed()`, which
returns the fields that differ from the factory default. The map is exercised
by codec and synthetic-source tests:

* scaling flags are checked against operator numbering: bit 5 = OP1;
* the factory defaults are physically meaningful: pitch bend range 2, the two
  bipolar pitch bias fields at 50 (centre), pitch EG range 8 octaves;
* representable source values are preserved; documented-range violations are
  reported rather than silently normalized or treated as an offset proof.

The two-bit pitch-bend mode field holds 0-3; the fourth named mode is key on.
Yamaha's technical booklet p. 18 prints 0–2 for `PBM`; the Owner's Manual
p. 53 names four modes. The tool uses the four-mode interpretation; see
`controllers.md` §7. The same technical table abbreviates `PORM` as `rtn/fllw`,
read as `0 = retain`, `1 = follow`; see `controllers.md` §7.

`show portability FILE` explains the non-default supplement settings voice by
voice, separating what stays unchanged, what is adapted and what is not included
in the DX7 voice file. Musical explanations precede values. Some excluded settings
can be handled separately as DX7 function parameters; they are not voice data.

`show summary FILE` reports supplement and portability counts, while
`show all FILE` composes the inventories and message table without another
parameter appendix.



### Portability of a single voice to a DX7

`Supplement.portability()` classifies every voice by **what a DX7 gets** — not by
how many of the 35 bytes are set. `show voice FILE` prints the verdict and
`show portability FILE` explains it voice by voice. The default omits factory
slots; `--all` includes them:

| Level | Meaning |
| --- | --- |
| `exact` | structural transfer without adaptation or omission under the declared mapping rules; not acoustic equivalence |
| `close` | only AMS and/or the pitch EG range are set, and they do not land as they were: an AMS value of 4-7 collapses to 3, a pitch EG range other than 8 octaves is rescaled. Nothing is lost, the values move |
| `lossy` | anything else is set: on a DX7 it is lost, the voice keeps its 128 bytes but answers differently |

The line between the first two is **not** how many bytes are set: a voice whose
only setting is AMS 3 has a byte set and is still `exact`, because the DX7's own
AMS 3 is the same number. A structural transfer verdict is not a listening test.



### Going back to a DX7

Two parameters have to be remapped, and the two implementations differ on one of
them:

* **AMS** (0-7 → 0-3): both use the table `0,1,2,3,3,3,3,3` (DXConvert also
  carries a commented alternative `0,1,1,2,2,2,3,3`). When the supplement says
  0, DXConvert keeps the value found in the VMEM record.
* **Pitch EG levels**: the DX7 has no pitch EG range, so the levels are rescaled
  to the 8-octave span of the DX7:

  ```
  PEG(DX7) = int((PEG(DX7II) - 50) * factor / 50) + 50
  factor = 50, 32, 16, 8      (DXConvert, for PEGR = 8, 4, 1, 1/2 octave)
  factor = 50, 25, 6.25, 3.125 (MK2toMK1 defaults, adjustable in Settings file)
  ```

  MK2toMK1 documents the difference: "Martin uses the factors of 50, 32, 16 and
  8. I trust Martin's experience, but this gave for me too much 'slide' effect
  for many voices". MK2toMK1 makes the four factors configurable for this reason,
  which is the argument for exposing the same knob in our converter.
* Two extra corrections DXConvert applies when writing DX7 data: scaling mode is
  forced to normal (`amem[0] = 0`), and a list of output levels ("Rocksplit")
  gets a +1 correction.

### The VCED (155 bytes), and the cross-check against Dexed

The 155-byte **VCED** (`F0 43 0n 00 01 1B` + 155 + checksum + `F7` = 163 bytes on
the wire) is not a second layout: it is *the same voice*, unpacked — one byte per
parameter instead of bit fields. `dx7.unpack_vced()` / `dx7.pack_vced()`
transcribe Dexed's `Cartridge::unpackProgram` / `packProgram`
(`source/PluginData.cpp`), which are the shape Dexed itself sends to a DX7 and
the shape `convert voices` writes.

Codec tests compare field decoding with the cited implementation. Unused packed
bits may not survive unpacking; round-trip equality is scoped to represented fields.

| Check | Result |
| --- | --- |
| `pack(unpack(x)) == x` | equality is checked with documented unused-bit exceptions |
| our `decode_voice` against Dexed's unpacked bytes, field by field (algorithm, feedback, oscillator key sync, LFO, pitch EG, transpose, name, and for each operator: rates, levels, break point, curves, detune, rate scaling, AMS, key velocity sensitivity, output level, mode, coarse, fine) | **no difference** |
| the unpacked voice of Dexed's `resetToInitVoice`, packed again, against `dx7.INIT_VOICE` | equal except the break point: Dexed writes 0 (A-1), our template 39 (**C3**) — which is what the DX7 Owner's Manual §5-1 `(INIT)` column prints. With both scaling depths at 0 the difference is inaudible |

This cross-check exposed a swapped decoding of feedback and oscillator key sync
in byte 111. The fields are now independently checked; data agreement does not
establish identical feedback spectra across hardware generations.

### 6.1 The system set-up, `LM  8973S_`: 102 bytes of memory

SYS carries instrument-level MIDI/system configuration. Per-voice counterparts
of DX7 function settings are largely in AMEM; see
[`function-parameters.md`](function-parameters.md).  It travels as a universal dump of **112 bytes** — the ten
of the signature and these 102 — and it is the record
[`sysex-files.md`](sysex-files.md) §1.3 counts among the things a voice file cannot
carry.

**[official]** DX7II FD/D *MIDI Technical Data and Charts* §5-6, "System Set-up
Parameters (g=6 h=1)": for each setting the booklet prints its number, its name, its
range and its factory value.  Offsets 0-19 are the MIDI block:

| offset | name | range | factory | what it is |
| --- | --- | --- | --- | --- |
| 0 | `TXCH` | 0-15 | 0 | MIDI transmit channel |
| 1 | `CVMSW` | 0-1 | 1 | MIDI channel voice message transmit switch |
| 2 | `RXCHA` | 0-16 | 0 | MIDI receive channel, 16 = off |
| 3 | `RXCHB` | 0-16 | 0 | MIDI receive channel, 16 = off |
| 4 | `OMNI` | 0-1 | 1 | MIDI omni mode, on/off |
| 5 | `MCONTA` | 11-31 | 12 | MIDI controller number |
| 6 | `MCONTB` | 11-31 | 13 | MIDI controller number |
| 7 | `MCSNUM1` | 11-31 | 14 | continuous slider 1 controller number |
| 8 | `MCSNUM2` | 11-31 | 15 | continuous slider 2 controller number |
| 9 | `MKOEFG` | 0-2 | 0 | key on/off mode: normal, odd, even |
| 10 | `PPCMOD` | 0-2 | 1 | program change mode: off, normal, program |
| 11 | `LOCAL` | 0-1 | 0 | local switch, off/on |
| 12 | `MTBFLG` | 0-1 | 0 | MIDI transmit block flag |
| 13 | `MRBFLG` | 0-1 | 0 | MIDI receive block flag |
| 14 | `SCMCH` | 0-15 | 0 | system common receive channel, the device number |
| 15 | `SCMSW` | 0-1 | 1 | system common message switch |
| 16 | `APTBNK1` | 0-15 | 0 | cartridge appoint bank number |
| 17 | `APTBNK2` | 0-15 | 2 | cartridge appoint bank number |
| 18 | `APTBNK3` | 0-15 | 3 | cartridge appoint bank number |
| 19 | `PROTECT` | 0-3 | 3 | memory protect: bit 0 internal, bit 1 cartridge |
| 20-101 | — | | | remaining system data, not decoded here |

**[verified]** the factory values decode a record of defaults to "factory" on every
line, and a value outside its range is retained and flagged
(`dx7.SYSTEM_SETUP_FIELDS`, `dx7.system_setup_fields`, `show system`).

**Printed layout versus decoder coverage.** On p. 22 the `MSTUNE` row reads
`64 37` under group 1, h = 0. As in the preceding rows, the first number is
the parameter number and the second is the memory position. This places master
tune at offset 37 (0–127, initial 64) and `PPCBUF` at 38–101 (64 bytes).
The table does not identify offsets 20–36. `show system` stops at offset 19:
it leaves all 82 subsequent bytes uninterpreted, including those named fields.

## 7. PCED record: the DX7II performance, 51 bytes

The offsets below start at the first byte of the 51-byte record, after the
10-byte identifier in a PCED payload. That makes 61 bytes of data, or 69 bytes
for the complete SysEx message. PMEM shares one identifier across 32 records.

Use `show performance FILE` to list references, even without the voices. `show performance FILE --sheet` also reports unavailable voices; their sound
and timing cannot be inferred from the references.
Related values may share a line; the last column below identifies their section.
Some fields are printed only where they do something, and the sheet says so:
`MicrotuningKey` and `MicrotuningSwitch` are inert while the table is 0 (equal
temperament), and `PanControlAssign` is inert while the range is 0 (`control
off`), because the manual's effects need a non-zero range to move anything.  The
bytes an *inactive* field still holds are not thrown away: when one of them is not
at its factory default the sheet prints a `stored` line for it (`docs/tool/performance-display.md`
§5.2), and the two continuous sliders have a line of their own (§5.3).

**[source]** MK2toMK1 `units/untDX7IIPerformance.pas` describes the 51-byte
performance record used here; source values and standalone/banked identity are
tested without inventing missing parallel data.

**The ranges below describe tool coverage.** Yamaha's DX7II table (p. 19)
prints `MCTB` 0–74, `CSLD2` 0–109 and `CSSW` 0–3. The tool names tuning
selections 0–12, reads 13–74 as cartridge tunings by their code, and names slider
targets 1–105 plus 0 for no effect. The Owner's Manual counts 105 destinations for
both sliders, so the printed `CSLD2` limit stays unresolved. It reads four
assignment bits, consistent with the bit labels on that same page and the DX7s
chart cited below. A value outside the tool's table is not by itself proof of
a corrupt dump. The printed `NSFTB` description specifies Split B; a stored B
shift shown in Dual does not establish an audible shift there.

| Offset | Field | Range | Notes | in the sheet |
| --- | --- | --- | --- | --- |
| 0 | layer mode | 0-2 | 0 = single, 1 = dual, 2 = split | `mode` |
| 1 | voice A | 0-127 | 0-based; add one for display, see §4 | `voice A` |
| 2 | voice B | 0-127 | unused in single mode | `voice B` (`not used` in single) |
| 3 | micro tuning table | 0-74 | 0 = equal temperament; **[official]** the DX7II manual lists eleven presets (1 equal temperament, 2 pure major, 3 pure minor, 4 mean tone, 5 Pythagorean, 6 Werckmeister, 7 Kirnberger, 8 Vallotti & Young, 9 1/4 shifted equal, 10 1/4 tone, 11 1/8 tone) plus two user memories, so the stored 0-based values 0-10 are the presets and 11/12 are user 1 and user 2 (`dx7.MICRO_TUNINGS`); **[inference]** 13-74 select cartridge tunings, whose memory number is not established | `tuning` |
| 4 | micro tuning key | 0-11 |  | `tuning` (`root C`) |
| 5 | micro tuning switch | 0-3 | bit 0 = voice A, bit 1 = voice B. **[official]** the switch, not the table, decides what is heard: *"when Micro Tuning is not on, the DX automatically operates in Equal Temperament"* (Owner's Manual, p. 40) — so a stored table with the switch at 0 is silent | `tuning` (`voice A + voice B`, or `off (equal temperament in effect)`) |
| 6 | dual detune | 0-7 | **[open]** in a split: the Owner's Manual offers it in Dual only on p. 30 and says Dual and Split on p. 32 | `settings` (`detune N`) in dual; `stored` in split and single |
| 7 | split point | 0-127 | MIDI note number | `settings` (`split C4`) and the `▲` on the keyboard |
| 8 | EG forced damping switch | 0-1 |  | `switches` |
| 9 | sustain foot switch | 0-3 | bit 0 = A, bit 1 = B | `switches` |
| 10 | foot switch assign | 0-3 | 0 = SUS, 1 = POR, 2 = KHLD, 3 = SFT | `switches` |
| 11 | foot switch | 0-3 | bit 0 = A, bit 1 = B | `switches` |
| 12 | soft pedal range | 0-7 |  | `switches` |
| 13 | note shift range A | 0-48 | 24 = no shift | `settings` (`shift +0/+0`) |
| 14 | note shift range B | 0-48 | split(voice B) | `settings` |
| 15 | volume balance | 0-100 | 50 = centre (−50..+50) | `settings` (`balance +0`) |
| 16 | total volume | 0-99 |  | `volume` |
| 17 | continuous slider 1 | 0-105 | **0 = *No effect***, 1-84 = the 14 operator parameters for each of the six operators, 85-105 = 17 other voice targets and four performance targets, in the order of the manual's list *FM Parameters Assignable to CS1 and CS2* (p. 39, *"a total of 105 different possibilities"*, 14 × 6 + 21 = 105) — `dx7.CS_PARAMETERS`; **[official]** the MIDI appendix of the same generation gives the range as `0 - 105 (NO EFC)`, where *(NO EFC)* is the initialisation value, and the DX7II factory performance stores 0 there | `sliders` |
| 18 | continuous slider 2 | 0-105 | as above | `sliders` |
| 19 | continuous slider assign | 0-15 | **not 0-3**: one bit per slider per voice — b0 CS1→A, b1 CS1→B, b2 CS2→A, b3 CS2→B. **[official]** DX7s Owner's Manual, MIDI DATA FORMAT *5-3 Performance Parameter*: *"CONTINUOUS SLIDER, ASSIGN SWITCH b0: CS1A, b1: CS1B, b2: CS2A, b3: CS2B"*; the same table gives 17/18 as `0 - 105 (NO EFC)` | `sliders` (`CS1 … on A+B`) |
| 20 | pan mode | 0-3 | 0 = MIX, 1 = ON-ON, 2 = ON-OFF, 3 = OFF-ON | `pan` |
| 21 | pan control range | 0-99 |  | `pan` (`control ... range N`, `control off`) |
| 22 | pan control assign | 0-2 | 0 = LFO, 1 = velocity, 2 = key | `pan` |
| 23-26 | pan EG rates 1-4 | 0-99 |  | `pan EG` figure, or `flat` |
| 27-30 | pan EG levels 1-4 | 0-99 |  | `pan EG` figure, or `flat` |
| 31-50 | performance name | ASCII | 20 characters | the label of the `performance` display, `┌─ PERFORMANCE n · name ─...` |

A slot is treated as factory INIT when its complete record equals
`INIT_PERFORMANCE`, not merely because its name is blank.

## 8. What a DX7 loses

Each VMEM message in a complete DX7II All-Data dump is a DX7-format bank with
its own checksum. Copying it preserves the 128-byte voice records but ignores
their AMEM supplements. `convert` uses those supplements to adapt amplitude
modulation sensitivity and pitch EG levels. The register distinguishes settings
that can be configured separately from features the DX7 cannot reproduce.

**[DX7II only]** A performance uses voice A in single mode and voices A and B
in dual or split mode. Exporting the active voices does not recreate the
performance: a DX7 has no performance memory.

## 9. References

The full list, with links and with what each source provides, is in
[`references.md`](references.md):

* Yamaha DX7II FD/D, [MIDI Technical Data and Charts](https://yamahablackboxes.cdn.prismic.io/yamahablackboxes/761b868d-3951-4181-ba59-dd3dae5e16d5_10+MIDI+Technical+Data+and+Charts.pdf), printed pp. 12–13 (bulk groups), 18–22 (parameter and memory tables).
* Yamaha DX7II owner's manual (MIDI appendix: VCED, ACED, PCED, PMEM, VMEM,
  AMEM, system set-up, micro tuning, fractional key scaling) — archive.org scan
  and manualslib copy; DX7II-FD service manual; FM Legacy Converter guide.
* "DX7 Data Format", the DX7 MIDI Data Format Sheet typed out by
  Ewan A. Macpherson — the source of the packed VMEM layout of §5.
* DX7II parameter change list (group `0x00` VCED, group `0x18` ACED) — the
  source of the address table in §6.
* MK2toMK1 (Boban Spasic) — `untDX7IISupplement.pas`,
  `untDX7IIPerformance.pas`, `untDX7Voice.pas`, `Settings_file_format.txt`.
* DXConvert (Martin Tarenskeen) — `DXconvert/dx7.py` (`amem2aced`),
  `DXconvert/DXC.py` (`pre_write`), `FORMATS.txt`, `README.txt`.
* DX7II-Librarian (bladeSk) — bank anatomy and the classifier behind the
  published counts; the report of the 7-byte header in front of a dumped half.
* Yamaha Black Boxes — DX7II-FD pages, factory patches (a control set).
