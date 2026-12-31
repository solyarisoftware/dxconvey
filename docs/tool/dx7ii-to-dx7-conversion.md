---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Conversion rules, separate function settings and format limits."
verification: "Local converter, tests and the cited format/rule provenance."
limitations: "AMS and pitch EG mappings are model choices, not validated acoustic equivalence."
---

# Converting DX7II voices for the DX7

## In brief

`convert` creates DX7 voice files from DX7II voices. The core voice data is
retained, with specific adjustments where the two instruments represent a
setting differently. The report identifies those adjustments and any settings
the DX7 voice file cannot carry.

Some settings stored per voice on a DX7II are shared by the whole instrument
on a DX7. The register proposes DX7 function settings. `--function-params sysex`
also writes them as separate parameter changes. Loading a DX7 voice does not
apply those changes, and a DX7 has only one active set at a time.

The pitch EG is one specific conversion choice: `proportional` is the default
scaling table, and `halving` is an explicit alternative. These are not two modes
of the overall conversion. The sections below explain the musical consequences
first, then the data and implementation details. Provenance is marked on each
technical rule (see [`references.md`](../instrument/references.md)).

## 0. Scope

Format `0x05` uses Yamaha's documented **49-byte expanded ACED edit buffer**;
AMEM bank records remain 35 packed bytes. The parser refuses earlier 35-byte
format-05 files; there is no automatic legacy fallback. The layout is checked
against the technical booklet p. 12/18/21 and independent synthetic field oracles,
not certified by a physical-instrument trial.

Four output layouts for the same conversion:

```
dxconvey convert banks FILE.syx         # one or two DX7 voice banks (32 voices each)
dxconvey convert voices FILE.syx        # one DX7 file per voice
dxconvey convert performances FILE.syx  # the voices of each performance
dxconvey convert package FILE.syx       # the banks and the source in a folder to hand over
```

**Current implementation:** the four kinds `banks`, `package`, `voices` and
`performances`, with `--slot` (repeatable, one slot or one range per option),
`--peg-factors {proportional,halving,a,b,c,d}`,
`--function-params {register,sysex,off}` and `--bank-id N` (the number MiniDexed
reads in the file name). `convert` applies the AMS remapping and
pitch EG rescaling, keeps INIT voices and every `close` voice unless filtered, and
refuses to overwrite existing output paths. The function-parameter options record or
emit DX7 settings separately; they do not add those settings to a DX7 voice file.
`voices` writes VCED and, when available, the converted ACED in the same file. PEG factors
can be selected by table name or supplied explicitly in the supported range.

The four layouts control how the output is organized, not which conversion rules
apply. All exported voice files use the DX7 voice format; the
report explains what that format can preserve, what must be adjusted, and what
cannot be carried in a voice file.

## 1. What a DX7 file can and cannot carry

```
DX7 voice                          VCED 155 bytes  = 6 operators x 21 (126)
                                                     + pitch EG 8
                                                     + algorithm…LFO PMS (10)
                                                     + transpose 1
                                                     + name 10
                                                    ---------------
                                                     exactly 155, no room left

DX7 packed voice (in a bank)       VMEM 128 bytes  = the same content, operators
                                                    packed into 17 bytes each:
                                                    155 − 27 = 128
```

**[verified, arithmetic]** There is **no room in either format for the DX7's
"function parameters"**. They are a separate parameter space (group `2`,
parameters 64-77: mono/poly, pitch bend range and step, portamento mode, gliss
and time, and the range + assign of mod wheel, foot control, breath control,
aftertouch) and they travel as *parameter change* messages
`F0 43 1n 08 pp XX F7` (group byte `(2 << 2) | 0`, `pp` = 0x40-0x4D).

So, for a DX7II voice:

| DX7II setting | What happens when converting to DX7 |
| --- | --- |
| Core voice data: operators, algorithm, LFO, pitch EG, transpose, and name | Written as a DX7 voice. AMS values and pitch EG levels are adjusted where required by the rules below. |
| Amplitude modulation sensitivity (AMS) | **Remapped** from the DX7II's 0–7 scale to the DX7's 0–3 scale (§2). |
| Pitch EG range | **Rescaled** into pitch EG levels because the DX7 has a fixed range (§3). The selected table controls the scaling. |
| DX7 function settings, such as pitch bend and controller assignments | Not part of the voice file. They can be recorded in the register or emitted separately as parameter changes (§4.1), with mapping and per-instrument limits. |
| Settings with no DX7 voice equivalent | **Not carried over** to the DX7 voice (§4.2). The report names active source settings. |

The two reference converters, **MK2toMK1** and **DXConvert**, apply the core
voice-data adjustments in §§2–3. `dxconvey` also reports the other DX7II
settings and can handle DX7 function settings separately (§4.1). The sources
and the decisions derived from them are documented in the cited technical
sections and in [`references.md`](../instrument/references.md).

### 1.1 What the algorithm does to all of this

The **algorithm does not change**: both machines have the same 32 routings, and
the number lives in the 128-byte DX7 half (offset 110), not in the supplement.
What changes is the *meaning* of the parameters the rules above touch, and it
depends on the algorithm: on a carrier the output level is a volume, on a
modulator it is a brightness. So:

* R1 (AMS) matters on a sounding **carrier or modulator** when amplitude
  modulation reaches it: a carrier changes level directly, while a modulator
  changes the timbre of its downstream carrier;
* R2 changes pitch-envelope levels under the declared mapping. Stack structure
  influences the resulting timbre, but its depth is not a numeric multiplier
  of pitch error. Fixed-mode response remains separately qualified.

`dx7-algorithms.md` states, for each of the 32 algorithms, which operators are
carriers and which are modulators, and which DX7II-only parameter lands where.
That is the file to read when a conversion "sounds wrong but has the right
numbers".

### 1.2 Dexed: cartridge files and single-voice messages

The two shapes are not interchangeable at the *file* level, and this decides how
the output is used. From Dexed's own code (`source/PluginData.h`,
`CartManager.cpp`, `PluginProcessor.cpp`, master):

| Entry point in Dexed | Shape | Check in the code |
| --- | --- | --- |
| Menu *Import original DX sysex…*, drag and drop, cartridge browser | **cartridge only** | `Cartridge::load()`: `if (size < 4096) { ... return 2; }`, then it scans for `F7` at offset 4103 and needs `sysexChecksum(data, 4096) == pos[4102]` → `0`. The browser itself filters `.syx` **and `size >= 4096`** |
| MIDI input (`sysexMessageReceived`) | **single voice** `case 0` | `if (sz < 156) { wrong single voice datasize; return; }` then `updateProgramFromSysex(buf + 6)`; banks are `case 9`, `sz >= 4104` |
| Dexed sending a program to a DX7 | **the VCED shape** | `uint8_t msg[163]; exportSysexPgm(msg, unpackPgm); ... send(MidiMessage(msg, 163));` |

The table records a source inspection on 2026-09-17. For the later cartridge
loader check see [the comparison with other tools](other-tools.md) §3.6.
For cartridge import, choose `banks`: a 163-byte single-voice message is not
a 4,104-byte cartridge. The MIDI handler is a separate path. Its recognition
of VCED does not establish support for a following ACED message or validate a
particular plug-in and host setup. `dxconvey` writes files; it does not send MIDI.

## 2. Rule R1 — amplitude modulation sensitivity

The DX7II has AMS 0-7 per operator; the DX7 has 0-3. The tool's rule uses a
nonzero supplement value, otherwise the voice-block value. Which of those fields
DX7II firmware actually uses remains unverified; this is an explicit model rule.

```python
AMS_TO_DX7 = (0, 1, 2, 3, 3, 3, 3, 3)     # DX7II → DX7        [both tools agree]
value = supplement.ams[op] or voice_ams_in_the_128_bytes
new_ams = AMS_TO_DX7[value]
```

Bytes touched: for each operator, the field `AMS` in the packed record, i.e. the
low two bits of the byte at `op_offset + 13` (bits 2-4 of that byte are the key
velocity sensitivity and must be preserved).

Provenance: MK2toMK1 `Mk2ToMk1(..., aAMS_table)` with the same table, applied only
when the value is `<> 0`; DXConvert `DXC.py::pre_write`, same table, with a
commented alternative `(0,1,1,2,2,2,3,3)`.

*A detail worth knowing when reading the Pascal:* `Mk2ToMk1` exists in two
overloads. The one without tables tests `if aAMS1 <> -1` — a byte compared with
-1, which is always true, so it overwrites the AMS of every operator; the
overload with the tables tests `<> 0`, which is the rule above and the one this
spec follows.

Collection-specific measurements are omitted from the public version.

## 3. Rule R2 — pitch EG levels from the pitch EG range

The DX7II can hold a pitch EG spanning 8, 4, 1 or 1/2 octaves; the DX7 always
spans 8 octaves. The four levels are therefore rescaled around the 50 = centre
value:

```
PEG_DX7 = int((PEG_DX7II - 50) * factor[range] / 50) + 50      # 0-99, 50 = 0 cents
factor  = 50, 32, 16, 8        (DXConvert)
factor  = 50, 25, 6.25, 3.125  (the `proportional` table; MK2toMK1's default,
                               configurable in its INI file)
```

Bytes touched: the four pitch EG levels at offsets 106-109 of the 128-byte
record. Nothing else.

Provenance: MK2toMK1 `Settings_file_format.txt` explains the formula and why the
factors are configurable ("Martin uses 50, 32, 16 and 8 … this gave for me too
much 'slide' effect for many voices"); DXConvert has its factors commented
in line.

Collection-specific measurements are omitted from the public version.

**One factor set is derived from the nominal range ratio.** If the four ranges
are spans of 8, 4, 1 and 0.5 octaves around the same centre, the nominal scaling
is `R/8`, i.e. `factor/50 = R/8`. Matching the original *cents* also requires
the level-to-pitch relationship on both instruments to follow the model assumed
by this formula; that has not been verified on hardware.

| range | nominal ratio (`50 × R/8`) | MK2toMK1 | DXConvert |
| --- | --- | --- | --- |
| 8 octaves | 50 | 50 | 50 |
| 4 octaves | **25** | 25 | 32 |
| 1 octave | **6.25** | 6.25 | 16 |
| 0.5 octave | **3.125** | 3.125 | 8 |

MK2toMK1's default follows the nominal ratio; DXConvert's larger ratios
(0.64, 0.32, 0.16) retain **more** pitch movement under the same formula. This
is consistent with MK2toMK1's own note:
*"Martin uses 50, 32, 16 and 8 … this gave for me too much 'slide' effect for
many voices. Some voices are also sliding with my settings, but far less
compared to the Martin's factors."* A centre level of 50 stays unchanged with
either factor set.

**Decision:**
`--peg-factors proportional|halving|a,b,c,d`, default **`proportional`**
(`50,25,6.25,3.125`). The intent is to preserve the original pitch movement
using the nominal range ratio, not to claim acoustically exact conversion.
**`--peg-factors halving`** (`50,32,16,8`) remains the compatibility option
and is explicitly selected for the acceptance diff; verification does not
depend on the default. Four explicit factors are also supported.

**Required export register evidence:** the selected factor table and, for each
remapped voice, the source range, applied factor and four PEG levels before/after.
The implementation supports the named tables and four explicit finite factors
in 0..50; larger factors are rejected rather than silently clipping the PEG levels.

## 4. What cannot be carried over

### 4.1 DX7 function settings: separate from the voice file

Pitch bend, portamento, and controller settings are stored in the DX7's shared
function memory, not in a DX7 voice file. The register can document the settings
requested by each source voice; `--function-params sysex` can also write one
parameter-change file per setting. Send the file of the voice before playing it.
Because the DX7 holds one shared set at a time, settings requested by different
voices cannot all be active simultaneously.

Some source settings map directly, some are adapted, and some have no DX7
equivalent. The following table describes the current implementation:

| DX7II field (ACED/AMEM) | DX7 function parameter (group 2) | Conversion rule |
| --- | --- | --- |
| `poly_mode` (poly/mono) | 64 mono/poly (0 = poly) | direct |
| `pitch_bend_range` (0-12) | 65 pitch bend range (0-12) | direct |
| `pitch_bend_step` (0-12) | 66 pitch bend step (0-12) | direct |
| `portamento_mode` | 67 portamento mode (0 = retain, 1 = follow) | Copied: same numeric order on both instruments. |
| `portamento_step` | 68 portamento glissando (0-1) | Not equivalent: the DX7II step size has no DX7 counterpart; the DX7 glissando parameter is set to 0. |
| `portamento_time` (0-99) | 69 portamento time (0-99) | direct |
| `mod_wheel_pitch_mod`, `mod_wheel_ampl_mod`, `mod_wheel_eg_bias` | 70 mod wheel range, 71 assign (bit 0 pitch, bit 1 amp, bit 2 EG bias) | range = the largest of the three; assign = the bits of those that are not 0 |
| `foot1_*` (4 ranges) | 72 range, 73 assign | as above, ignoring `foot1_volume` (no DX7 equivalent) |
| `breath_*` (4 ranges) | 74 range, 75 assign | as above, ignoring `breath_pitch_bias` |
| `aftertouch_*` (4 ranges) | 76 range, 77 assign | as above, ignoring `aftertouch_pitch_bias` |
| `foot_ctrl_as_cs1`, `foot2_*`, `midi_*` | — | nothing: no DX7 counterpart |

Controller settings are recomposed because the DX7II has one range per
destination, while the DX7 has one range and an assignment mask per controller.
The DX7 range is the largest source range with a corresponding destination; the
assignment mask marks each destination whose source range is non-zero. Source
ranges with no DX7 destination are omitted. The register records which source
values produced each setting. The rationale and a worked example are in
[`convert-requirements.md`](convert-requirements.md) §4.

The three `--function-params` choices are:

* `register` (default): list the settings and their source evidence in the
  register; do not write a parameter-change file;
* `sysex`: also write one parameter-change file for the export, except that
  `performances` writes one in each selected performance folder. Each file groups
  settings into blocks of fourteen messages. Use the register to select the block
  for the voice you want to play; sending every block leaves only the last active;
* `off`: omit the optional grouped table and parameter-change files. The register
  still records per-voice adaptations, proposed values and unknowns.

These settings supplement the voice files; they do not make DX7 voice files
self-contained. Some are recomposed, and portamento step size is not preserved.

**Decided (2026-08-13):** no `.mid` output — SysEx only, because the goal is
import into emulators (Dexed) and into the instrument, not sequencing.

### 4.2 Settings with no DX7 voice equivalent

These settings are not represented in the converted DX7 voice, and the report
names active source settings that are not carried over:

* **Operator response and keyboard scaling:** fractional key scaling mode for
each operator. The per-key scaling data is a separate data type, not part of
the voice file.
* **LFO and pitch behaviour:** LFO trigger mode, random pitch fluctuation, pitch
EG by velocity, and pitch EG rate scaling depth.
* **Unison:** unison mode and unison detune depth.
* **Controller functions without a DX7 destination:** foot controller 1 as CS1,
foot controller 2, MIDI-in controller, and the controller volume or pitch-bias
ranges excluded from the DX7 function-setting mapping in §4.1.

Performance settings are a separate layer: a DX7 has no performance memory, so
performance routing and related settings must be described separately (§5.3).

## 5. The four export layouts

`-o DIR` is the destination. Existing files are never overwritten; the whole output
set is checked before writing, so a name collision does not leave a partial export.
`package` is a separate command kind built around the bank export. It creates
`DIR/DUMP/`, puts the bank
files and reports in `DX7/`, copies the source dump and its report to `DX7II/`, and
adds `README.txt`.

With the default `--function-params register`, each applicable report lists the
instrument-wide DX7 settings requested by the source voices. `sysex` also writes
parameter-change message files alongside the reports; the number and location of
those files depend on the export layout. `off` omits the shared-settings section
and those files, but keeps per-voice conversion findings.

| Layout | Files written under `-o DIR` |
| --- | --- |
| `banks` | One `DUMP_N-N.syx` bank and matching `.txt` report per source bank; with `sysex`, the folder `DUMP--function-params/` for the dump |
| `voices` | One `.syx` per distinct combination of voice name and content (including the supplement), plus `DUMP_voices.txt`; with `sysex`, `DUMP_voices--function-params/` |
| `performances` | One folder per selected performance, containing its voice files and `register.txt`; with `sysex`, a `function-params/` folder in each. The root has `DUMP_performances.txt`, the folder index |
| `package` | The bank export under `DUMP/DX7/`, the source dump and report under `DUMP/DX7II/`, and `DUMP/README.txt` |

`DUMP` stands for the input file name without `.syx`; `N-N` is the source-slot
range. With `voices`, identical voices with the same name share a file. If a
source name collides with different content, the later file gets a numeric suffix.

### 5.1 `banks`

For each of the one or two source banks, `banks` writes a DX7 bank file and its
matching report. A bank file has the format `F0 43 00 09 20 00` + 32 × 128 bytes +
checksum + `F7` = 4,104 bytes. Files are named for the source-slot range, such as
`dump_1-32.syx` and `dump_33-64.syx` (for a two-bank `DUMP.syx` input).
The name carries the range of the dump
that the bank holds — which is also how the DX7II labels its two banks, after the
`1~32/33~64` button; *A* and *B* on that instrument are Voice A and Voice B of a
dual/split performance, not banks. It does not carry the positions inside the
file, which are always 1-32. Provenance is the one thing a DX7 bank file cannot
carry: a DX7 cartridge is 32 voices and has no label, no name and no slot numbers
of its own.
**Position *n* inside the file — not the DX7II source slot — is the coordinate the
reader shows**: a source voice at slot 61 is position 29 inside the second bank.
Each bank therefore gets its own report, which preserves both coordinates, for
example `29 (DX7II 61): '<voice name>'`.
This is the format Dexed and a DX7 read directly (§1.2). Each bank has a matching
`.txt` report. With `--function-params sysex`, the folder
`DUMP--function-params/` holds one file of fourteen messages per distinct settings
set requested by the exported voices: `block-01.syx`, `block-02.syx`, … The function
parameters cannot be in the bank (§1): a DX7 keeps whatever it had, Dexed keeps its
own function settings.

### 5.2 `voices`

One file per voice, named after the voice name. If two voices have the same
name and identical voice-plus-supplement content, they share one file; if the
content differs, the later file gets a suffix. The register maps each file to
its source position.

Each file starts with one VCED message (163 bytes including framing). With a
linked supplement, whether from AMEM or ACED, a second message follows in the
same file: **[DX7II only]** ACED (49 data bytes, 57 framed; 220 bytes total).
This is the **converted** supplement: it carries the mapped AMS values and
pitch EG range code 0 (eight octaves). It is not a backup of the original.
A DX7 voice uses the VCED data, not the extra DX7II settings.

Neither the VCED nor the bank file carries DX7 function settings (§4.1). The
`DUMP_voices.txt` register documents the settings; with
`--function-params sysex`, `DUMP_voices--function-params/` holds one file for each
distinct settings set requested by the exported voices. Identical duplicate voices
share both their voice file and settings file.

### 5.3 `performances`

For every selected performance, the output has a folder containing the files of
the voices it uses (Voice A alone in `single`, Voice A + Voice B in `dual` and
`split`) and `register.txt`, which says how to play it. The root also has the
`DUMP_performances.txt` index linking to the folders. With
`--function-params sysex`, each performance folder also gets its own
`function-params/` with proposed instrument-wide settings, not a playable
performance. A DX7 has no performance layer.

**[DX7II only]** Read `tuning` together with the active parts. An enabled
non-equal preset on a playing part is a loss on a DX7. A user-memory selection
alone does not establish the pitch values: the register distinguishes unknown
tuning details from a confirmed preset loss. A B-only assignment in single is
inactive. With the switch off, equal temperament applies (DX7II FD/D Owner's
Manual, p. 40). See [micro tuning](../instrument/microtuning.md).

Schematic example of the information needed to rebuild a dual:

```
performance N "<performance name>"   dual
  voice A  slot N <voice A name>        note shift  +0   volume balance  -6
  voice B  slot N <voice B name>        note shift  +0   dual detune      0
  on a DX7: two instruments (or two Dexed instances), one bank each, and set the
  balance and detune by hand: a DX7 has no performance layer
```

## 6. Defaults chosen (best effort), and what is configurable

| Setting | Default | Configurable |
| --- | --- | --- |
| AMS table | `0,1,2,3,3,3,3,3` | no: it is the rule R1, and no option overrides it |
| pitch EG factors | `50,25,6.25,3.125` (`proportional`) | `--peg-factors proportional\|halving\|a,b,c,d` |
| AMS = 0 in the supplement | keep the value in the 128 bytes | no (the tool's documented interpretation; firmware behaviour is unverified) |
| function parameters | `register` | `--function-params register\|sysex\|off` |
| fractional key scaling | not reproduced by the DX7 voice; reported when active | no (a DX7 voice has no destination for separate FKS curves) |
| lossy voices | exported anyway, flagged in the register | no (nothing selects on the verdict) |

## 7. Verification

1. **Round trip**: compare `pack(unpack(vmem))` with the original record.
   The test allows differences only in documented unused bits. It checks
   packing, not whole-file byte identity or acoustic equivalence.
2. **No-remap extraction**: with both rules disabled the extracted banks are
   byte-identical to the `0x09` messages of the dump (test only; not a user
   option).
3. **Byte-diff report**: after `banks`, the diff against the source must touch
   *only* the AMS bits (byte `+13` of each operator: bits 0-1) and the four
   pitch EG levels (bytes 106-109). Any other changed byte is a bug. Byte identity
   is not the same as acoustic portability.
4. **Diff against the reference tool**: same input, `--peg-factors halving`, byte
   comparison of the 4,096-byte payloads, voice by voice.
5. **Listening check**: load the exported banks in a DX7 or Dexed, rebuild a
   dual performance using the report, and compare the result by ear.

## 8. Remaining verification

* The `proportional` default and `halving` alternative are implemented. Neither
  table claims acoustic equivalence to the DX7II; the pitch EG response still
  needs listening or hardware verification.
* DX7 parameter 68 is set to 0 because the DX7II portamento step size has no
  direct DX7 equivalent. The resulting behaviour should be checked on hardware.
* DX7 function settings are instrument-wide, not per voice. When using the
  parameter-change output, send the block for the voice about to be played; the
  DX7 cannot keep different settings active for different voices at once.
