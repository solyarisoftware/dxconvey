---
document_type: "design"
completeness: "partial"
completeness_scope: "Shared voice-core architecture and device-extension boundaries."
verification: "Compared with local decoding, conversion and function-setting implementation."
limitations: "Source-verified wire layouts and shared-core architecture do not establish physical device compatibility."
---

# The DX7 voice is the pivot — the data model behind this project

**[both]** The DX7 and DX7II use the same 128-byte packed voice layout in a
bank. That lets you carry the operators and their routing across to a DX7
without rebuilding the sound. It does not guarantee that the patch will play
or sound the same.

**[DX7II only]** A parallel bank holds additional voice settings. Some can be
approximated in the DX7 voice, others must be set separately, and some have no
DX7 equivalent. The loss register tells you which is which.

---

## 1. The evidence, byte by byte

An assembled DX7II dump can contain the following seven messages (12,128 bytes);
this example does not contain SYS, tuning or fractional-scaling blocks
([`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §0.1):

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
```

The diagram counts complete messages. The following sizes count payloads only
([Yamaha format summary](dx7ii-sysex-format.md) §0):

1. **[both] `VMEM`** holds 32 × 128 = 4,096 bytes of packed voice data.
2. **[DX7II only] `AMEM`** holds 32 × 35 = 1,120 bytes of packed additional data.
3. **Pair banks first, then slots.** In this example each `AMEM` precedes its
   `VMEM`. Within each pair, record *n* belongs to voice *n* in that bank.
   The second pair supplies slots 33–64. `PMEM` need not come last.
   

The two records below are shown together for comparison, not as contiguous bytes:

```
DX7II voice — shared layout plus additional settings
┌────────────────────────────────────────┬───────────────────────────────┐
│ voice data (VMEM)                128 B │ packed supplement       35 B │
│ the DX7 voice, byte for byte           │ what a DX7 cannot store       │
└────────────────────────────────────────┴───────────────────────────────┘
```

---

Yamaha's *MIDI Technical Data and Charts*, p. 12, specifies a **49-byte ACED
edit buffer**, versus 35 packed bytes per AMEM record. The codec distinguishes
them and refuses historical 35-byte format-05 inputs. Shared-core architecture
alone does not establish device compatibility.

## 2. The model

From that evidence:

```
Bank slot   = VMEM record (128 B) + AMEM record (35 B) if paired
Edit buffer = VCED payload (155 B) + ACED payload (49 B) if paired
```

These are alternative representations, not four blocks required in every dump.
A performance refers to voices; it is not another record per voice.

| instrument | core | supplements / other layers |
| --- | --- | --- |
| DX7 (mk1) | VMEM: 128-byte packed record; VCED: 155-byte expanded record | — nothing else, in voice memory |
| DX7II (D/FD) | the same 128 B | 35-byte packed supplement per voice in `AMEM`; 49-byte expanded `ACED` edit buffer; `PMEM` performances, 51 B each; system setup, micro tuning and fractional key scaling as their own dumps |
| TX7 (comparison only) | 128-byte packed voice | 32 paired function memories; performance formats `0x01` (94 B) and `0x02` (64 × 64 B, first 32 groups used) |

The [TX7 Owner's Manual](references.md) describes the TX7, not the TX816.
Recognising a format number and length does not establish support for a device.

---

## 3. What the model buys

### 3.1 A conversion becomes subtraction, not synthesis

If the core is already the target format, converting a DX7II voice to a DX7 voice
is **dropping the supplement** and rewriting the few core fields whose *meaning*
differs between the two machines. From
[`dx7ii-to-dx7-conversion.md`](../tool/dx7ii-to-dx7-conversion.md) §1:

| part of a DX7II voice | where it goes on a DX7 |
| --- | --- |
| the 128 bytes (operators, algorithm, LFO, pitch EG levels, transpose, name) | supplies the target voice; only AMS bits and four pitch-EG levels change when remapping requires it |
| **AMS** (supplement, 0-7) | into the file, **remapped** to 0-3 — rule R1 |
| **pitch EG range** (supplement) | into the file, as **rescaled pitch EG levels** — rule R2 |
| parameters a DX7 keeps as *function* parameters | not in the file: register or parameter change messages |
| parameters a DX7 does not have at all | lost, and named in the register |

R1 and R2 are conversion choices, not Yamaha compatibility guarantees.
The [comparison with other tools](../tool/other-tools.md) describes alternative
mappings. The register records what the target voice cannot retain.

### 3.2 The architecture follows the model

The parser is not organised by file type or by instrument. It is organised by
**what a record is**:

* a **record kind** (voice, supplement, performance, system data) with its size
  and its field map;
* the **bundle**: the banks a dump contains, joined by slot index
  (`Bundle.voice_banks`, `Bundle.supplement_at(slot)` in the code);
* the **join rule** in `bundle.py`: an incoming `AMEM` attaches to the most
  recent unpaired `VMEM`, if any. Otherwise it occupies a single pending slot
  for the next `VMEM`. A second pending `AMEM` replaces the first. This is a
  parser convention, not proof of the intended pairing in a reordered file.

The architectural intent is to add an instrument through a **specification**: the field
map of its supplement (offsets, masks, value labels, and what the DX7 does with
each field — see `AMEM_FIELDS` in `dx7.py`) and, if it has them, its performance
layout. A shared core and names in the format table do not implement or verify
device-specific records and behaviour; TX802 and TX816 support needs that work.

---

## 4. What the model does not say

The thesis is strong enough to be dangerous, so its limits belong here, in the
same document.

### 4.1 The same bytes are not the same sound

Identical 128 bytes do not mean an identical voice. A DX7II voice differs from
its own converted DX7 twin in ways the *core* cannot express:

* AMS sets sensitivity to amplitude modulation, not its depth. The pitch EG
  range changes how far the envelope travels;
* **[DX7II only]** fractional scaling curves travel separately from the voice
  supplement. Panning is a performance setting, not a byte in the core;
* micro tuning is instrument-level data, outside the voice, and a DX7 without it
  plays the same bytes in equal temperament;
* the machines differ in output stage and behaviour when the voices run out.

So: **the same data is not the same voice.** The core makes the conversion
possible; it does not make it transparent. This is exactly why the register is
part of the product, and why the conversion's decisions (which pitch EG table,
for instance) are named options rather than invisible defaults.

### 4.2 The function parameters live in a third space

The 155 payload bytes of a `VCED` message contain the voice and nothing else —
6 operators × 21 (126) + pitch EG 8 + algorithm…LFO PMS 10 + transpose 1 + name
10 = **155, exactly**. The DX7's *function* parameters (mono/poly, pitch bend
range and step, portamento, the controller ranges: group 2, parameters 64-77) are
a **separate parameter space**, transmitted as parameter change messages, and
they are not in the 128-byte record. Their DX7II counterparts are largely
represented per voice in the supplement.
The byte count checks the layout; the [function parameter map](function-parameters.md)
establishes the separate addresses.

The model therefore has to admit three things, not two: the core, the
supplements, and the parameter spaces that are neither. A conversion that
pretends otherwise will lose the function parameters without saying so.

### 4.3 Where the pivot stops: the 4-operator machines

The DX7II-to-DX7 conversion relies on a shared record layout, not just the
number of operators. A four-operator voice such as a TX81Z voice needs a
mapping between engines. Dropping a supplement cannot produce that mapping.
Conversely, six operators alone do not establish format compatibility.

---

## 5. What follows for this project

| consequence | where it shows |
| --- | --- |
| the core is the target, the supplement is the variable | `dxconvey convert banks`, and the per-slot register |
| losses are data, not accidents | the register, and the decision register in the conversion spec |
| decisions are named, not hidden | `--peg-factors proportional \| halving \| a,b,c,d` |
| a new instrument needs its own layout and pairing checks | `AMEM_FIELDS`, the format table, the bundle join |

---

## 6. How these claims are checked

* the anatomy above is printed by the tool itself: `dxconvey show sysex FILE.syx`
  lists the messages of a file, one row each;
* `Bundle.supplement_at(slot)` looks up the paired record.
  `dxconvey show portability FILE` reports the implications for transfer to a DX7;
* the arithmetic of §4.2 is in the conversion spec §1, and the field maps are in
  `dx7.py` (`AMEM_FIELDS`) and `sysex.py` (`FORMATS`);
* [`references.md`](references.md) lists the Yamaha DX7II booklets and the
  TX7 manual used for comparison.

---

## 7. Open points

* **[open]** Verify the TX802 and DX7S layouts independently before extending
  the model. Distinguish voice, performance and system settings on each device;
* The fourteen DX7 function settings (§4.2) are reconstructed and optionally
  emitted as parameter changes. **[open]** Hardware acceptance and response
  remain unverified.
