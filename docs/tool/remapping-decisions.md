---
document_type: "design"
completeness: "substantial"
completeness_scope: "The chosen remapping rules, alternatives, evidence and decision limits."
verification: "Local conversion rules and regression evidence; historical measurements retain their scope."
limitations: "Decided rules are not measurements of DX7II firmware or acoustic equivalence."
---

# Remapping a DX7II voice for a DX7: the decision register

A DX7 can keep the six operators and their routing yet respond differently to
modulation or pitch changes. `dxconvey` maps amplitude modulation sensitivity
from 0–7 to 0–3 (R1) and adjusts the four pitch EG levels for the DX7's fixed
range (R2). A separate set of rules proposes instrument-wide settings (R3).

Read the loss register beside your export for the result on your voices. This
page explains why the rules were chosen and what the tests establish. See the
[technical specification](dx7ii-to-dx7-conversion.md) for the calculations and
the [conversion contract](convert-requirements.md) for the files and options.

Nothing here claims that a converted voice **sounds** like the voice it came from.
The rules are written to keep what the two machines can share; the acoustic
equivalence has not been measured on either instrument (§4, D6).

## 0. Where to resume

**Framing is separate from remapping:** ACED uses Yamaha's documented 49 expanded
bytes; AMEM uses 35 packed bytes per bank record. Earlier 35-byte format-05 inputs
are refused. Original input bytes remain available for inspection; new individual
exports use the standard representation, without rewriting earlier exports.

**The state of the decisions.** D1-D6 are closed. Each one carries, in §3, its
choice, its reason, its limit, its impact and its evidence: the default and the
alternative of the pitch EG (D1), how the register says where an AMS came from
(D2), what "an acceptable loss" is and why nothing selects on it (D3), the form of
the function parameter file and the two parameters that are not copied (D4), the
two extra corrections of DXConvert (D5), and what "accepted" means when there is no
hardware (D6).

**What the implementation does today.** `convert` has four kinds — `banks` (the
default, and what `convert FILE` means), `voices`, `performances`, `package` — and
five options: `-o/--out`, `--function-params register|sysex|off` (default
`register`), `--slot N` (repeatable: `--slot 3 --slot 45-50`), `--bank-id N` (the
number MiniDexed reads in the file name, off by default), and
`--peg-factors proportional|halving|a,b,c,d` (default `proportional`, D1).

* `banks` writes one DX7 bank per source bank, and one report beside each: the
  numbering is per bank, so a report that mixed two banks would be ambiguous
  exactly where it matters. The report identifies the **position inside the bank**
  (1-32, what Dexed and a DX7 show) and gives the DX7II slot in parentheses as
  provenance.
* `voices` writes VCED followed by converted ACED when a supplement is available.
  Identical exported content under the same name shares a file. The register
  keeps the source references.
* `performances` writes one folder per performance: the voice files it plays and a
  register that says how to play it, with an index of the folders at the root.
* `package` puts the banks and their reports under `DX7/`, the source and its own
  report under `DX7II/`, and a `README.txt` beside them.
* `--slot` selects voices in `voices` and performances in `performances`;
  `banks` and `package` refuse it by name, with
  exit 2: a bank is 32 slots written whole. Nothing selects on the portability
  verdict (D3).
* R1 and R2 can change the voice bytes (§1). R3 groups proposed DX7 function
  settings in the default register. `--function-params sysex` also writes the
  parameter changes. `off` omits the optional table and files, not essential
  per-voice evidence.

**Verification boundary.** The historical DXConvert comparison is a transcription
check, not an independent validator or an acoustic comparison. Current correctness
and usability require tests and the declared instrument/target checks. To inspect
the source tree:

```bash
python3 -m pytest -q
python3 -m dxconvey help
python3 -m dxconvey convert banks FILE.syx --peg-factors halving -o ours/
```

## 1. The frozen rules, and their evidence

### R1 — amplitude modulation sensitivity: 0-7 on the DX7II, 0-3 on a DX7

```
value = supplement.ams[op] or voice_ams_in_128_bytes      # 0 = "not specified"
new   = AMS_TO_DX7[value]                                 # (0,1,2,3,3,3,3,3)
```

The table is the **identity on 0-3** and saturates 4-7 to 3: it is the faithful
choice, because a value a DX7 can represent is kept as it is, while the variant
commented out in DXConvert `(0,1,1,2,2,2,3,3)` would coarsen it. Only the low two
bits of byte `+13` of each operator are written; bits 2-4 of that byte are the key
velocity sensitivity and are preserved.

The rule `0 = keep` chooses the voice-block value when the supplement is zero.
It is the tool's explicit interpretation, not verified DX7II firmware behaviour.



### R2 — the pitch EG levels

```
PEG_DX7 = int((PEG_DX7II - 50) * factor / 50) + 50         # 0-99, 50 = 0 cent
```

`int` truncates towards zero, including for a negative delta: it does not round and
it does not floor. Only bytes 106-109 of the record are written. The DX7II reads
those four levels against an excursion it can set per voice (8, 4, 1 or 1/2 octave
around the same centre); a DX7 reads them against one fixed excursion, 8 octaves.

**One of the two sets of factors is derived from the nominal ratio of the
ranges.** If the four ranges are spans of 8, 4, 1 and 1/2 octave around the same
centre, the nominal ratio is `factor/50 = R/8`, i.e. `50 × R/8`. Equivalence in
cents also requires the relation between a PEG level and the pitch excursion to
follow the model the formula assumes, on both instruments: that has not been
verified on hardware.

| range | nominal ratio (`50 × R/8`) | MK2toMK1 | DXConvert |
| --- | --- | --- | --- |
| 8 octaves | 50 | 50 | 50 |
| 4 octaves | **25** | 25 | 32 |
| 1 octave | **6.25** | 6.25 | 16 |
| 1/2 octave | **3.125** | 3.125 | 8 |

The default decided is **MK2toMK1's `50,25,6.25,3.125`**, which is what
`proportional` means, because it follows the nominal ratio of the ranges.
DXConvert's `50,32,16,8` — `halving` — stays available as the alternative: with the
same formula it keeps more pitch movement, and it is MK2toMK1's author's note that
says so, as a defect: *"For PEGR conversion, Martin uses the factors of 50, 32, 16
and 8. I trust Martin's experience, but this gave for me too much 'slide' effect
for many voices. Some voices are also sliding with my settings, but far less
compared to the Martin's factors."* (`Settings_file_format.txt`, quoted through
[`peg-tables.md`](peg-tables.md).) The note is the one first-hand report we have
and it is not a controlled comparison; it supports the default in that the smaller
factors slide less, and it also says they still slide. **Both** tables leave some
voices sliding, and we do not promise the same sonic excursion as the DX7II without
a check on the instrument.

The factor is validated at the edge: the name of a table, or four finite numbers in
0..50. Anything else is refused with a sentence and exit 2, never clipped, because
a factor above 50 can push a level outside 0..99. A set of four explicit numbers is
reported as the table `custom`.

A centre level of 50 stays unchanged with either table, and the 8-octave range uses
50 in both; the register identifies source ranges requiring rescaling.

### R3 — the fourteen function parameters

They enter no voice file (a DX7 voice is exactly 155 bytes full, and the Yamaha
manual lists them in a separate group): they are **documented** in the register and, on
request, emitted as parameter change messages.

The rule, from the DX7II (one range *per destination*) to the DX7 (one range *per
controller* plus a three-bit mask): **range = the largest of the ranges of the
destinations a DX7 knows** (pitch mod, amplitude mod, EG bias), **assign = the bits
of the destinations whose range is above zero**; if all of them are zero, range 0
and assign 0, i.e. the controller off. The maximum, because on a DX7 one range
governs all the assigned destinations at once: the maximum keeps the strongest
effect that was programmed, the minimum would water it down, and "the first
non-zero" would be arbitrary. *Example*: a mod wheel with pitch mod 51, amplitude
mod 45 and EG bias 61 becomes range **61**, assign **7** (pitch + amplitude + EG
bias); with pitch mod 51 and the other two at 0, range 51 and assign 1.

Volume range and pitch bias range have no destination on a DX7 and are recorded as
not carried over. The register names the source values each recomposed parameter was
made from (`FunctionParameter.evidence`), so a value is never a number out of
nowhere.

The limit is real and the register says it: a DX7II keeps these parameters **per
voice**, a DX7 keeps **one set for the whole instrument**. Two voices may ask for
different settings and only one set can be active — which is what D4 is about.

### Settings not carried over by R1–R3

Everything the supplement holds that R1 and R2 do not remap and R3 does not carry
is *not carried over*: the register lists it per voice, with the field names and
the values the source had, using the verdict the code puts on every field of the
DX7II supplement (`dx7.AMEM_FIELDS`, the `dx7=` string of each field).

| setting | machine | what a DX7 does |
| --- | --- | --- |
| fractional key scaling (`scaling_mode_op1..6`) | **[DX7II only]** | a DX7 only scales normally: the mode is lost, and the per-key data (FKS) is a separate record that a voice-only dump may omit |
| LFO trigger | **[DX7II only]** | `multi` is lost: a DX7 runs one LFO for every voice, i.e. `single` |
| random pitch fluctuation | **[DX7II only]** | no destination |
| pitch EG by velocity, pitch EG rate scaling depth | **[DX7II only]** | no destination |
| unison mode, unison detune depth | **[DX7II only]** | no destination |
| foot controller 1 used as CS1, foot controller 2, MIDI-in controller | **[DX7II only]** | no destination: none of their four ranges has a counterpart, so R3 does not recompose them |
| the volume and pitch-bias ranges of the controllers R3 recomposes | **[DX7II only]** | no destination; the three destinations a DX7 has are the ones R3 keeps |
| the intonation a performance selects | **[DX7II only]** | no micro tuning in a DX7 voice file; separate messages can carry table data. Active enabled voices determine attribution; target reconstruction remains unverified. |
| the performance layer: mode, voice A and B, balance, detune, split point | **[DX7II only]** | a DX7 has no performance layer, so the register describes it and two instruments are set by hand |

## 2. The two approaches in circulation, and what we take from each

| | **MK2toMK1** (Pascal) | **DXConvert 3.2.4** (Python) | `dxconvey` |
| --- | --- | --- | --- |
| AMS 0-7 → 0-3 | `0,1,2,3,3,3,3,3`, applied **only when ≠ 0** | the same table, `<> 0`; carries the alternative `0,1,1,2,2,2,3,3` commented out | R1: the same table (identity on 0-3) |
| pitch EG factors | default **`50,25,6.25,3.125`** = `50 × R/8`, configurable in its INI file | `50,32,16,8`, in line in the code | default `proportional`, `--peg-factors halving` as the alternative: **D1 closed** |
| scaling mode | — | does not carry it (LIMITATIONS), so its output scales normally too | a DX7 voice file has no scaling-mode field at all, so the output scales normally by construction, and the register names the fractional setting as not carried over |
| output level, the "Rocksplit" correction | — | **+1** on a list of voices (a heuristic) | **D5**: not adopted |
| output format | VMEM banks | VMEM banks | VMEM banks, plus **VCED** for a single voice |
| DX7II performances | — | ignores them (LIMITATIONS) | we read them and keep them in the register |

Note on method: DXConvert was run as an **external tool** for the acceptance diff
(§4). It is not a runtime dependency and its code is not incorporated; it is not
kept on disk, so it has to be downloaded again when it is needed (the URL is in
[`references.md`](../instrument/references.md)).

## 3. The decisions (D1-D6, closed)

### D1 — the default of `--peg-factors` — CLOSED, confirmed with the maintainer

* **Choice A, the default:** `proportional` = `50,25,6.25,3.125`.
* **Choice B, optional:** `--peg-factors halving` = `50,32,16,8`.
* The explicit form `--peg-factors a,b,c,d` is supported as well: four finite
  numbers in 0..50.

> **Descriptive table names.** The two sets of factors are called
> `proportional` and `halving` on the command line and in the reports; the report
> that leaves the package **does not name** the programs the values come from.
> What each table does, where the numbers come from and under which licences is in
> [`peg-tables.md`](peg-tables.md).

* **Reason:** A follows the nominal ratio of the ranges (`50 × R/8`) instead of
  taking B's larger factors only to replicate another converter. The intent is to
  keep the original movement of the pitch.
* **Limit:** the nominal ratio does not by itself prove equivalence in cents; the
  relation between a PEG level and the pitch excursion on the two machines, and the
  audible fidelity, have not been verified on a DX7II. We do not call the
  conversion "exact" in an acoustic sense.
* **Impact:** the slots whose range is not 8 octaves are the only ones the choice
  touches at all, and a centre level (50) stays unchanged. For the
  8-octave range both tables use 50.
* **Traceability required:** the export register must give the selected table and,
  for each remapped voice, the source range, the applied factor and the four PEG
  levels before and after. Implemented in the register of `banks`.
* **Evidence:** the acceptance diff against DXConvert uses `--peg-factors halving`
  explicitly, so it does not depend on the default. The remaining differences are
  classified in the comparison methodology; the diff checks the transcription of the rules, not the
  acoustic equivalence.

### D2 — how the register says where an AMS came from — decided

* **Choice: (a)** one row per voice in the register that already exists, **only
  where the two fields differ**: `OP3 1→2 from the supplement, OP5 0→3 from the
  128 bytes, …`.
* **Reason:** it is compact (one row per voice, only where the two fields differ),
  adds no option to the command line, and it keeps two jobs
  apart: `Portability` stays **the verdict**, the register becomes **the evidence**.
  A separate file (option c) would be a third register to keep aligned, and a
  column in the `Portability` table (option b) would merge verdict and evidence on
  one line.
* **Limit:** the row says *where the value comes from*, not *which of the two
  sounds*: if a voice carries its AMS in the supplement and an old value in the 128
  bytes, which of the two the DX7II reads depends on the firmware, and that is
  written in no file.
* **Impact:** the register identifies the operators the rule changes.
* **Done:** the row is in the register of `banks` since 2026-09 —
  `R1 OP3  VMEM=1, supplement=2 -> DX7=2; source=supplement` — and only where the
  two fields differ. The note "to be implemented" that stood here was stale.

### D3 — what an acceptable loss is, and why nothing selects on it

* **Choice: (a), then (d)** — always export and say in the register what is lost; the
  earlier loss-skipping flag is withdrawn: **nothing selects on the verdict**. The three levels stay as the words of the register.
* **Why the flag went, and why the reason that created it still holds.** The criterion
  of the three levels is **not ours, it is the data's**
  (`Supplement.portability()`: a field the DX7 does not have, set to something other
  than its factory value); a weighted score (option b) would be *invented
  precision* — we have no yardstick to say that losing unison weighs less than
  losing the pitch EG by velocity — and raising the threshold of `lossy` (option c)
  would hide losses the register already knows how to name.
* **The purpose decides the default**: *does skipping serve the purpose of this verb?* `convert` exists to carry a
  DX7II voice to a DX7 as faithfully as the instrument allows, and a `lossy` voice is
  its subject, not an exception to it. Filtering by acceptable loss is the user's
  decision, not an automatic judgement by the converter.

  

  And with `performances` it removed a whole performance when one of its two voices
  lost something, which is the case of the verb again.
* **Limit:** "acceptable" stays a word of the user, not of the program: the tool
  declares, it does not judge. Selection is separate from conversion: the
  query is one verb away — `show voice FILE` ends every row with `on a DX7: lossy`,
  and the surviving slots are what `--slot` then writes — instead of a flag on the
  verb that writes.
* **The three words**, and the reason they are not a byte count: `exact` is the
  structural transfer with no adaptation/omission under the declared mapping, `close` is everything arriving on coarser values, `lossy` is
  something with no destination in a DX7 voice file.
  The counts of the collection are omitted from the public version.

  The earlier vocabulary of this register (`full`, `converted`, `partial`) is gone:
  `close` is the only word for values that move, because a remapped field that lands
  exactly on a DX7 value leaves that field unchanged under the mapping; it does
  not establish acoustic equivalence.

### D4 — separate function-parameter files and their scope

* **Choice: (b) + the grouped register.** With `--function-params sysex`, `banks`,
  `voices` and `package` write one parameter-change file per setting, in one folder
  for the export. `performances` writes such a folder in each selected performance.
  These files are distinct from the individual voice files. The register names the
  file each voice needs: a DX7 uses **one set at a time** across the instrument, so
  a single stream of all the settings, sent whole, would leave only the last one.
* **The key of a setting carries whether the file had a supplement**, because "the
  file cannot say" and "the voice asks for the factory values" are two different
  claims that produce the same fourteen numbers.
* **`portamento glissando` (68): it stays lost, with the true reason.** The code
  used to say *"the DX7II has no glissando switch: the DX7 default (off)"*:
  **false** — the DX7II has `portamento_step` (0-12), which is the same idea *with a
  magnitude*, while a DX7's glissando is a glide in semitones **with no magnitude to
  set**. Mapping `step ≥ 1` onto `glissando = 1` would say that the glide was kept
  while its **size** was not, and the size is all the field holds. So the field
  stays *not carried over*, but the sentence is now the true one. Consequence for
  the acceptance diff: DXConvert does the same as we do on this parameter (it
  ignores it), and the point is verified there.
* **The order of the two modes (67): the same on both machines.** An earlier
  revision inverted the value and attributed this to the two converters; that was
  wrong. Yamaha's DX7II technical booklet p. 18 prints `rtn/fllw` for `PORM`, the
  TX816 manual numbers 0 retain and 1 follow, and DXconvert 3.2.4 labels and copies
  the value without inversion. Parameter 67 is copied. Not verified on hardware.
* **Implemented.** One file per **setting**, `block-NN.syx` of fourteen messages
  (98 bytes), in `<dump>--function-params/`, and the register with one row per
  setting that names the voices (`voice 1 — mod wheel range = 61`,
  `voices 2-32 — nothing to set: the factory values of all fourteen`, with the
  positions compacted into ranges). `voices` writes `<dump>_voices--function-params/`
  for the settings of the voices it exported, and each performance folder gets its
  own `function-params/`, because a performance is the unit a player rebuilds.
  Settings are grouped by equal target values.

### D5 — the two extra corrections of DXConvert

* **Scaling mode:** a DX7 voice file cannot hold a scaling mode — the fractional
  key scaling is a separate record — so the converted voice scales normally by
  construction, and the register declares the source setting as not carried over.
  DXConvert does not carry the setting either, so its output is in the same case;
  ours is not a step of the code but the shape of the format.
* **"Rocksplit" +1 on the output levels: not adopted.** It is a heuristic on a list
  of voices, with no reason written by whoever put it in; adopting it would mean
  changing the levels of some voices **without being able to say why**, which is
  exactly what this register exists to prevent.
* **Traceability:** the correction is **named** in
  [`references.md`](../instrument/references.md) as something DXConvert does and we
  do not, so that the acceptance diff is explained byte by byte instead of
  "adjusting" the output.

### D6 — what accepted means when hardware has not been tested

Acceptance is **structural, plus a preliminary listen**. The five points are the
definition of the check: the first four are verified, the fifth is a manual listen
in Dexed — useful against gross errors, useless as proof of acoustic equivalence
with a DX7II.

1. where nothing should change, **nothing changes**: the extraction without
   remapping is byte-identical to the `0x09` messages — **done** (verifications 2
   and 3 of §4);
2. **every** byte that changes is explained by R1 or R2 (the diff is confined to
   bits 0-1 of byte `+13` of each operator, and to bytes 106-109) — **done**; the
   changed fields are identified per source voice in the register. This is
   not the portability verdict of D3, which counts voices and not bytes;
3. the output is **well formed**: checksum and framing recomputed and read back —
   **done**;
4. **diff against the reference tool** (DXConvert 3.2.4, the `halving` table
   selected explicitly) on the 4,096-byte payload of a bank — **done** on every
   tested input (comparison methodology);
5. **listen in Dexed**: the banks are **imported as files**, the VCED is **sent over
   MIDI** (a virtual port and a librarian) — one listens for gross errors (silence,
   garbage, the wrong formants), **not** for "it sounds like the DX7II"; partly
   manual, and declared as such.

Explicitly **not** promised: "it sounds the way it sounded on a DX7II". With 35
bytes of supplement that have no destination and 14 parameters that change address,
that is not something that can be asserted without the instrument.

## 4. The verification protocol

Check codec round trips with documented unused-bit exceptions, no-remap extraction,
changed-byte confinement, checksum/framing and output safety. Compare external converters
only as transcription evidence. Listening and hardware/target acceptance are separate.



### What the acceptance diff proves, and what it does not

DXConvert **is not a neutral judge: it is a co-author.** The AMS table is its too,
and the pitch EG factors `50,32,16,8` are its. So the diff is not a validation of the
conversion: it is the **transcription check** of the part of the rules we took from
it — a bit in the wrong place, a different rounding, a swapped byte. It cannot find
an error that DXConvert made and we copied: if its reading of the DX7II is wrong,
the diff will say that we agree.

For it to stay a check instead of becoming a hallucination, it is done like this:

* `--peg-factors halving` **explicitly**: the factors are the choice on which the
  two donors disagree (D1), and without the flag one would compare a *decision of
  ours* with an *implementation of theirs*, which is not a comparison;
* the **"Rocksplit"** correction of DXConvert (+1 on a list of output levels) is
  **expected** and must be **recognised**, not corrected (D5);
* the differences that remain are either explained by a decision of this register
  or a defect — ours or theirs. That is the reading rule, and it is not an opinion:
  the conversion touches **only** the AMS bits of byte `+13` of each operator and
  bytes 106-109 (verification 3), and the invariant test
  `tests/test_convert.py::test_corpus_no_remap_is_byte_identical_and_r1_r2_are_the_only_changes`
  pins it on every slot;
* the coverage is **every dump**, not a sample.

What stays outside, declared: that a DX7 sounds like a DX7II. Two programs can agree
and be wrong together; fidelity needs ears or the instrument.

### Comparison methodology

A converter may reorder voices, so comparison by slot alone can invent differences.
Align corresponding contents, classify every changed field and retain unknown differences
rather than treating them as acceptable. Range normalization policies can also differ:
a transcription check must distinguish that policy from wrong offsets or rounding.



## 6. The map of the code and the state of the implementation

| part | where | state |
| --- | --- | --- |
| `unpack_vced` / `pack_vced` (+ `VCED_SIZE`, `_normparm`) | `dxconvey/dx7.py` | **done** (transcribed from Dexed, tests) |
| `AMS_TO_DX7`, `REMAPPED_FIELDS`, `Portability`, `decode_supplement`, `INIT_*` | `dxconvey/dx7.py` | ready |
| `AMEM_FIELDS` with the `dx7=` verdict of each field, `RANGES`, `out_of_range` | `dxconvey/dx7.py` | ready: it is where the tag of rule 5 and the register's "not carried over" come from |
| `function_parameters`, `function_parameter_messages`, `FUNCTION_CONTROLLERS`, `DX7_PORTAMENTO_MODES` | `dxconvey/dx7.py` | **done** (R3, D4) |
| `checksum()`, framing, `Message` | `dxconvey/sysex.py` | ready |
| `Bundle.voices` / `.performances` / `.supplement_for()` / `.supplement_at()` / `.is_factory_slot()` | `dxconvey/bundle.py` | ready |
| `PEG_TABLES`, `parse_peg_factors`, `peg_table`, `convert_voice`, `build_bank` | `dxconvey/convert.py` | **done** (R1, R2) |
| `banks` + the report of a bank | `dxconvey/convert.py` (`bank_report`), `dxconvey/report.py`, `dxconvey/cli.py`, `tests/test_convert.py` | **done**: one or two banks according to the source, with the register of each |
| `voices` (one VCED per voice, naming, collisions) | `dxconvey/convert.py` (`convert_voices`), `dxconvey/cli.py`, `tests/test_single_voice.py` | implemented; no raw-VMEM single-file option |
| `performances` (one folder per performance, with its register and the index) | `dxconvey/convert.py` (`convert_performances`), `tests/test_convert.py` | implemented |
| `package` | `dxconvey/package.py` | **done**: `DX7/`, `DX7II/`, `README.txt` |
| `--function-params register\|sysex\|off` | `dxconvey/convert.py` (`function_param_settings`, `_function_parameter_rows`), `dxconvey/cli.py` | **done**: file scope by export layout and rows grouped per setting (D2, D4) |
| the acceptance diff | `tools/acceptance-diff.py`, `tests/test_acceptance_diff.py` | **done** (private tool, tested on banks built on the spot) |
| `tests/test_corpus.py` (the expected numbers) | `tests/` | ready |

## 7. Sources

* **MK2toMK1** — `units/untDX7Voice.pas`, `units/untDX7IISupplement.pas`,
  `units/untConvMK2toMK1.pas`, `Settings_file_format.txt` (the note on the pitch EG
  factors). Cited in [`references.md`](../instrument/references.md).
* **DXConvert 3.2.4** — `DXconvert/dx7.py` (`amem2aced`), `DXC.py` (`pre_write`, the
  AMS and PEG tables, the "Rocksplit" correction, and the repair step `cleanaced`).
  An external tool for the acceptance diff, not a dependency.
* **Dexed** (master) — `source/PluginData.cpp` (`packProgram`, `unpackProgram`),
  `source/PluginData.h` (`Cartridge::load`, the 4,096-byte threshold),
  `source/PluginProcessor.cpp` (the `case 0` at 156 bytes; the VCED shape the plugin
  sends, `exportSysexPgm`), `source/ui/window/CartManager.cpp` (the import dialogue,
  `SyxFileFilter`), `doc/sysex-format.txt` (the table of the packed format,
  which is also the source of the packed layout this tool implements).
* **Yamaha manuals** — DX7 Owner's Manual §5-1 (PARAMETER CHART, column `(INIT)`:
  break point C3, etc.), DX7II FD/D Owner's Manual, DX7II-FD Service Manual.
* **The cross-check** — a scratch script, not in the repository: Dexed's
  `unpack`/`pack` pair transcribed, used to find the byte 111 bug and to verify the
  round trip of the 128-byte records. Its result is now pinned by
  `tests/test_dx7.py::test_the_vced_packing_round_trips_the_collection`.
