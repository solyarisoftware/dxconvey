---
document_type: "reference"
completeness: "substantial"
completeness_scope: "All four export kinds, file safety and loss-register requirements."
verification: "Local conversion implementation and automated acceptance tests."
limitations: "File and reporting checks do not establish hardware or acoustic equivalence."
---

# The `convert` contract: DX7II dumps for a DX7

For a dump containing voice banks, `dxconvey convert DUMP.syx` writes a DX7
bank of 32 voices and a text report for each source bank. Start with the
[quickstart](quickstart.md) to choose between whole banks, individual voices,
performance folders and a package. Read the report before loading the files:
the shared voice format does not guarantee the same sound.

This contract defines outputs, filenames and checks. See the [technical
specification](dx7ii-to-dx7-conversion.md) for the mapping rules, the
[decision register](remapping-decisions.md) for their rationale and the
[pitch EG tables](peg-tables.md) for a worked example.

**For the instrument.** The exported data preserves routing and applies explicit
mapping choices, without claiming measured acoustic equivalence: the AMS arrives on four steps instead of eight, and the pitch EG
travels over the DX7's fixed eight octaves instead of the span the voice chose.
The DX7II settings with no destination on a DX7 — the DX7II-only controller
ranges, unison, the LFO trigger mode, fractional key scaling, the performance
layer with its detune, split and intonation — remain on the DX7II, and the register
names each one that is set.

The reading order for whoever restarts: this file (the contract), then
[`dx7ii-to-dx7-conversion.md`](dx7ii-to-dx7-conversion.md) (the specification and
the provenance), then the code.

---

## 0. Export choices and defaults

**ACED wire contract:** individual supplements use 49 expanded data bytes, as Yamaha
specifies on p. 12; packed AMEM records remain 35 bytes. Earlier 35-byte format-05
inputs are malformed and refused, not guessed at or silently accepted. Exported
VCED+ACED pairs are 220 framed bytes. Existing files are never rewritten in place.

**State of the implementation.** All four kinds are implemented — `banks`,
`package`, `voices`, `performances` — and so are the five options `-o`,
`--peg-factors`, `--function-params`, `--slot` and `--bank-id`. The kinds are
**words**, not flags (permanent rule 7): `dxconvey convert banks DUMP.syx`, and a
file alone means `banks`. The map is below, and §2.1 has the detail:

| `dxconvey convert …` | the answer |
| --- | --- |
| `banks DUMP.syx` (also `convert DUMP.syx`) | one or two 32-voice DX7 cartridges, one per source bank, and a report beside each |
| `package DUMP.syx` | the same banks in the tree to hand over (§5.1): `DX7/`, `DX7II/` and `README.txt` in a folder named after the dump |
| `voices DUMP.syx` | one file per distinct name and exported content — VCED plus converted ACED when available — and one register of the run |
| `performances DUMP.syx` | one folder per performance: the voice files it plays, and the register that says how to play it; plus the index of the folders |

**The options.** `-o` defaults to a folder named after the dump with `-dx7`
beside it. `--peg-factors` defaults to `proportional` (`50,25,6.25,3.125`), with
`halving` (`50,32,16,8`) or four explicit numbers as the alternative; the names are
those of the flag, and the provenance of the two tables is in
[`peg-tables.md`](peg-tables.md). `--function-params` defaults to `register`.
`--slot` picks the voices of `voices` and the performances of `performances`, and is
refused by `banks` and `package`: a bank is 32 slots written whole. `--bank-id N` numbers
the bank files from N, for a card that takes the number from the name (§5, **the
bank number**), and is refused by `voices` and `performances`.

**`--single-format` was decided against** (see
[`dx7ii-to-dx7-conversion.md`](dx7ii-to-dx7-conversion.md) §5.2: individual
voice files start with VCED, not a padded bank), and `--json` was
removed from every command. The extraction without remapping is not a user option
either: it is an internal path the tests use to check that the extracted bytes are
identical to the dump.

**The registers.** Conversion reports identify what was exported, the pitch EG
table when used, the changes per voice and settings outside DX7 voice data.
A package README or a performance folder index helps locate those reports;
it is not itself the per-voice loss register.

**Two input classes beyond the all-data dump** are legitimate sources: a **DX7
bank** (one half of a cartridge, 32 voices, no supplement) and a **single voice
dump** (a VCED of 163 bytes, or a VCED with its ACED, 220 bytes) — the class A of
[`../instrument/sysex-files.md`](../instrument/sysex-files.md) §4. A source without
a DX7II supplement undergoes no AMS or pitch EG remapping. This refers to voice
data, not the original file's framing or unused bits. The register explains what
cannot be inferred (§2.5).

**The conversion decisions are closed**: D1-D6, that is the default of
`--peg-factors`, how the register says where an AMS came from, what "acceptable
loss" is (and why nothing selects on it), the shape of the function-parameter
output, the two extra corrections of DXConvert (not adopted) and the acceptance
protocol.
The register in [`remapping-decisions.md`](remapping-decisions.md) keeps the
reasons, the evidence and the measurements of the sessions.

**VCED↔VMEM packing is implemented**, rewritten from the Yamaha field list and
checked against Dexed: the round trip is exact except for the don't-care bits the
packed format does not carry (§7, item 1). The packing table is in
[`../instrument/dx7ii-sysex-format.md`](../instrument/dx7ii-sysex-format.md) §5, and
the correspondence is compared with Dexed's `vmem2vced`/`vced2vmem`, cited in
[`../instrument/references.md`](../instrument/references.md).

**Shared settings and essential evidence.** The D4 target-setting groups now appear
in bank, voice and performance registers: each target setting is listed once,
with its source voices. `register` includes that optional table, `sysex` also writes the
parameter-change file, and `off` omits both while retaining essential per-source evidence.
Different source ranges can share a target setting without sharing their source explanation.

**Reading the settings.** The register presents playing instructions before technical
codes: controller destinations are named (pitch modulation, amplitude modulation, EG bias)
with the proposed DX7 range. Shared ranges and their limits are explicit. Each voice
retains its parameter-change block number when applicable. In bank
registers (also inside `package`), instructions belong to each complete voice sheet,
not to a grouped settings inventory at the top. Common explanations appear once in the
opening; each sheet has settings to recreate, conversion changes and technical reference.
Voices sharing a parameter-change block each name that same run-wide block. Individual
`voices` exports use the same ordering inside each output file's detail, without adding
full graphical voice sheets. Shared-file source positions remain listed together; the
settings and conversion evidence appear once per output file, not in a separate opening
inventory. Performance registers also include complete graphical sheets of the active
exported voices: A only in single, A and B in dual/split. Performance settings, tuning and
slider evidence remain at the top. Each voice sheet is rendered from the same converted
VCED+ACED data written to its file (VCED alone if the source has no supplement), then
followed by its own settings, conversion changes and technical reference. No inactive B
sheet is added in single. A separate technical reference keeps the numeric assignment
codes and mapping evidence. Factory settings are instructions to check, not a claim about
the DX7's current state; missing
source settings remain unknown. The bank registers retain every complete voice sheet,
including algorithm diagrams, timing and envelopes. This presentation changes no exported
SysEx bytes and does not add target or acoustic validation.

**Performance sliders.** **[DX7II only]** The CS1/CS2 assignments do not travel inside a
DX7 voice file. `convert performances` reports non-default stored codes/parameters and A/B
routing, active assignments, inactive B-in-single settings, no-effect/unassigned states
and unknown codes/bits. A known active assignment is not recreated by the voice export;
host mapping is unverified, not a confirmed impossibility. No substitute MIDI mapping or
emulator customisation is invented. These rows remain in all three function-setting modes.
The practical explanation comes first: what each slider changes and what loading the
voice does not restore. Inactive assignments follow in plain words; a final `source` row
retains codes and stored routing. The same source evidence appears separately from
confirmed target losses in the full recipe; see [`performance-display.md`](performance-display.md) §6.3 and
[`recipe.md`](recipe.md) §3. The optional performance SysEx note counts the exported
voices and blocks: a single names one voice, not two; all settings are described as
proposed. A voice whose supplement is absent is named as unknown and gets no file.

**Minimum tuning provenance for 0.1.** **[DX7II only]** Stored tuning assignments to B in
single are inactive, not audible losses. The same effective A/B routing feeds summaries,
indexes, conversion and recipe evidence. A selected user memory is called present only
when a valid matching `MTMEM` record exists (User 1/2 = memory 0/1), not merely because
some micro-tuning block is present. These identity checks do not verify the pitch-unit
model or acoustic reconstruction and do not reopen the full tuning review.

**Code entry points already in place:**

| File | What it holds for `convert` |
| --- | --- |
| `dxconvey/dx7.py` | `AMEM_FIELDS` (every AMEM field with offset and mask, and its `dx7=` verdict), `AMS_TO_DX7`, `REMAPPED_FIELDS`, `Portability` with its three levels, `decode_voice`, `decode_supplement`, the `INIT_*` templates, `function_parameters`, `function_parameter_messages` |
| `dxconvey/bundle.py` | `Bundle.from_file`, `.voice_banks`, `.voices`, `.performances`, `.voice_at(slot)`, `.supplement_for(voice)`, `.is_factory_slot()`, `.blob`, `.stats()` |
| `dxconvey/convert.py` | the three rules, `PEG_TABLES`, `parse_peg_factors`, `function_param_settings`, the file names, the registers, and the writers of the four kinds |
| `dxconvey/package.py` | the tree of §5.1 and `package_readme()` (§5.2) |
| `dxconvey/report.py` | `convert_report` (the verb's answer), `render_voice`, `render_performance`, `render_diagram`, `tuning_summary` |
| `dxconvey/sysex.py` | `checksum()`, the framing, `Message` (to build and re-read the output messages) |
| `tests/test_convert.py`, `tests/test_single_voice.py`, `tests/test_corpus.py` | what the rules, the names, the registers and the counts are pinned by |

Verification, current: `python3 -m pytest -q`. For the syntax of the commands:
`python3 -m dxconvey help`, `python3 -m dxconvey convert -h`.

## 1. Objective

From a DX7II dump with voice data, from a DX7 bank, or from a single voice dump,
produce **DX7 voices** ready to load in Dexed or in a real DX7. It is not a tool to
play the DX7II, and not a tool to edit the dump: `convert` reads and writes files,
and that is all.

Out of scope (decided): `.mid` files, writing back to the instrument, automatic
reconstruction of a performance on a DX7, and export to the formats of other
instruments.

**[both]** The 32 algorithms, the operator parameters, the LFO and the voice name
are the same data on the two machines, and they are copied untouched: what changes
is the meaning of two fields, and what is left behind is the second block of
parameters that only a DX7II has.

## 2. Interface

```text
dxconvey convert DUMP.syx                    # the cartridge: banks
dxconvey convert banks DUMP.syx              # the same, written in full
dxconvey convert package DUMP.syx            # the banks in the tree to hand over
dxconvey convert voices DUMP.syx             # one DX7 voice file per voice
dxconvey convert performances DUMP.syx       # one folder per performance
```

and the options come after the kind and the file: `-o OUT`, `--peg-factors`,
`--function-params`, `--slot`, `--bank-id`. `-q`, the one global option of the
command line, goes **before** the verb and prints the paths written, one per line,
instead of the report.

The kind is a **word**, not a flag, because a kind is a different answer and an
option is a variation of the same answer (permanent rule 7). `package` is not a
fourth conversion: it is `banks` with another destination, so what it exports is the
same two banks and the same two reports (§5.1). One `.syx` is converted at a time —
`show counts` counts multiple dumps and `search` locates voices across them. With the file
alone the answer is `banks`, the musician's first command; `dxconvey convert` with
no file prints the page of the four shapes and exits 0. One kind and one file: two
kinds, or two files, are refused with exit 2 and the shape to write instead.

### 2.1 The kinds

`banks` exports one 32-voice DX7 cartridge per source bank — one or two, according
to the dump — and a report beside each; `package` is `banks` with the destination of
§5.1; `voices` exports one file per distinct sound, with one register for the whole
run; `performances` exports one folder per programmed performance, with a
`register.txt` inside it and an index at the top of `-o`. §3 gives the names of the
files and §5.1 the shape of the package.

Empty slots are not performances and are not exported by `performances`; `banks`
keeps them, because a cartridge is 32 positions and INIT is a voice of the bank.

### 2.2 The options

| Option | Default | Meaning |
| --- | --- | --- |
| `-o, --out DIR` | the folder `<DUMP>-dx7` **beside the dump** | where the files go. Existing files are never overwritten (§2.3) |
| `--peg-factors` | `proportional` = `50,25,6.25,3.125` | the pitch EG factors of R2: `proportional`, `halving` (`50,32,16,8`), or four explicit numbers in 0..50. Alternatives of one rule, not conversion modes |
| `--function-params` | `register` | `register` groups proposed DX7 function settings in the reports; `sysex` also writes one parameter-change file per setting, fourteen messages each; `off` omits the optional settings table and files. All three retain per-voice controller source ranges, proposed values, adaptations and uncertainty |
| `--slot N` | every slot | the DX7II voice slots (1-64) with `voices` — or the positions of a single voice dump — and the performance slots (1-32) with `performances`. Repeatable, and one slot or one range per option: `--slot 3 --slot 45-50`. A bank is 32 slots written whole, so `banks` and `package` refuse it |
| `--bank-id N` | no number | number the banks from N, six digits in front of the name: `000007_<DUMP>_1-32.syx`, the second bank of the dump taking N+1. It is the number MiniDexed reads off the card (§5, **the bank number**), and the `README.txt` of a package lists the numbered names. Refused by `voices` and `performances`, and 0 is not a number |

Decided against, and kept here so that nobody reintroduces them:

| Option | Why not |
| --- | --- |
| `--single-format` | `voices` always writes framed VCED followed by converted ACED if available, never a padded cartridge ([`dx7ii-to-dx7-conversion.md`](dx7ii-to-dx7-conversion.md) §5.2) |
| `--json` | removed from every command: the registers are the machine-readable form, and a second schema would have to be kept aligned with them |

A granularity filter is not an option of `convert` either: what a kind exports is
what the kind is *for*, and the old flags `--without voice` and `--without
performance` are gone from the whole command line — `show` chooses what to show with
`--all` and the filters of a kind, and there is no flag that removes a section
(permanent rule 7, `depth, not subject`).

### 2.3 Refusals and exit codes

The exit codes are those of the command line (permanent rule 7, `exit codes`):

* **0** — done;
* **1** — the file was read and the answer is "none": no VMEM bank to convert, more
  than two voice banks, a `--slot` that matched nothing, a malformed payload;
* **2** — the command line: a word that is not a kind, a kind without a file, a slot
  outside 1-64 (voices) or 1-32 (performances), a slot list written with commas
  instead of repeated options, `--slot` with `banks` or `package`, `--bank-id`
  outside 1-999999 or on a kind that writes no bank,
  `--function-params` or `--peg-factors` outside its values, a path that is not a
  file, a destination that exists as a file.

The **destination is never overwritten**: every planned file and required directory
is checked before anything is created. An existing artifact path — a file, directory,
or symlink, even dangling — stops the run with a sentence naming the directory to
choose with `-o`. Duplicate planned files, planned file/directory conflicts, and existing
non-directory or dangling-symlink ancestors also stop the run before writing. Existing
directory symlinks remain supported; aliases that make planned files collide are refused.
These comparisons follow existing symlinks, not a portable case-insensitive naming policy.
For an existing-output refusal whose path exceeds the report width, the CLI prints
`directory` and `file` separately, without abbreviation. A field that is itself too long
continues under its value; concatenate its value lines without adding spaces, then join
directory and filename to recover the path. Short refusals retain their compact form.
The Python API still raises a `FileExistsError` subclass with the complete original path
in its message. This formatting does not change preflight or file-writing guarantees.

Each file is published **complete, without replacement**: its bytes are written to an
exclusively created temporary file in a private directory beside the destination, and
its buffered stream must close successfully before a hard link gives it the final name.
A short write, write/close error or failed publication leaves that final name absent;
a late competing creator's file, directory or symlink is never overwritten or removed.
The temporary file and its empty private directory are cleaned up on ordinary failures.
Cleanup failures are reported alongside the original error and may leave private temporary
entries for inspection. No existing final-name file is removed, even during cleanup.

This is **single-file publication, not a whole-run transaction or a race-proof directory
boundary**. Earlier complete files and created directories may remain after failure;
nothing is rolled back. The CLI reports this on stderr, exits 2 and prints no success
report or quiet paths. Inspect the destination before retrying; choose another directory
to keep existing content.

Unix requires directory-relative `open`, `mkdir`, `link`, `unlink` and `rmdir`,
and directory descriptors (`O_DIRECTORY`). Native Windows uses absolute paths in
one destination directory instead of descriptors. It requires Windows support for
`mkdir(mode=0o700)` (Python 3.11.10+, 3.12.4+ or 3.13+) and has been tested on
local NTFS. Directory names must remain stable throughout the write. Windows path
comparisons can reject a source and report differing only in case, such as
`source.TXT` and `source.txt`, before writing. Each actual no-replace `os.link` publication
also checks hard-link support on that destination filesystem at runtime. Unsupported APIs
or filesystem hard links stop the run safely: there is no overwrite/rename fallback.
This is not a promise of support on every OS or filesystem. Existing valid directory
symlinks work, but concurrent ancestor replacement and hostile same-user manipulation of
the private temporary namespace are outside the guarantee. No `fsync` or power-loss
durability is promised.

### 2.4 What the command prints

The answer of `convert` is a **report**, not a list of files. It names the source
and the destination, how many entities were carried — banks and voices, voice
files, or folders — the portability counts as `N exact, N close, N lossy`,
the slots the run was asked for (`slots 3, 45-47`), and where the registers
and the parameter-change file are.
The list of files is `-q`, one path a line, for a script — and its **order is part of
the interface**, because a script reads it: the artefacts of each bank (the bank, then
its register), then the settings file; the voices in the order of the register, then the
register, then the settings; the files of each performance folder, then the index
Paths are printed as `-o` was written, and every one of them exists by
the time the line is printed. With no file — the page of kinds — `-q` is the four kinds
alone, without the heading and the legend.

For `banks` and `package`, portability counts cover all source voices. For
`voices`, they cover only the selected source voices, before identical voices
are merged into one file: the count can therefore exceed the number of files.
For `performances`, the counts describe the source dump, not the selected
performances; a selected run labels them `the dump: N exact, …`.

When some of the counted voices have no supplement, the summary adds `N unknown`
so the counts account for every voice. If none has a supplement, it prints
`no DX7II supplement · voice data unchanged` instead of portability counts and
an unused pitch EG table. A register scopes this absence to its bank or exported
voices; it does not claim that the entire source lacks supplements when other
banks or voices carry them.

### 2.5 What can be read

| Source | What `convert` does with it |
| --- | --- |
| a DX7II all-data dump (VMEM banks, each with its AMEM supplement bank when the dump carries one) | the whole conversion: R1 and R2 apply |
| a DX7 bank (32 voices, no supplement) | voice data unchanged; the register says that nothing was remapped, and that a file without a supplement cannot say which losses a DX7II voice would have had |
| a single voice dump (a VCED, or a VCED with its ACED) | one voice, at position 1 of the file, and no slot number: the file says what the voice is, not where it lived |

A DX7II all-data dump that carries no supplement is the second case in disguise:
there is nothing to remap, and "the losses of a DX7II voice" cannot be known from
that file. The register states both readings, as one sentence, because "the file is
a DX7" and "the file is a DX7II whose supplement is missing" are different claims
that would otherwise print the same zeros.

## 3. What is written

| Kind | Files, below `-o` unless said otherwise |
| --- | --- |
| `banks` | `<DUMP>_<range>.syx` per source bank, and `<DUMP>_<range>.txt` beside it |
| `package` | the same pairs below `DX7/`, `DX7II/<DUMP>.syx` and `DX7II/<DUMP>.txt`, `README.txt` and — when the author left one beside the dump — `LICENSE.txt`, all inside `<DUMP>/` |
| `voices` | `<DUMP>_<voice>.syx` per distinct sound, and `<DUMP>_voices.txt` |
| `performances` | `<DUMP>_<slot>-<performance>/` with the voice files it plays and `register.txt`, plus `<DUMP>_performances.txt`, the index |
| any kind, with `--function-params sysex` | one parameter-change file per setting, `block-NN.syx`, in `<DUMP>--function-params/` (below `DX7/` in a package), `<DUMP>_voices--function-params/` with `voices`, `function-params/` in each performance folder |

**The bank.** `F0 43 00 09 20 00` + 32 × 128 bytes + checksum + `F7` = **4,104
bytes**, the DX7 bank format: one file per source bank, so one or two per dump.

**The voice.** A VCED with header `F0 43 00 00 01 1B … F7`, **163 bytes** of
framed DX7 voice data — and, when a supplement is present, 49 expanded ACED bytes
beside it (`F0 43 00 05 00 31 … F7`), 57 framed ACED bytes and **220 bytes** for
the pair. A voice with no supplement is a VCED of 163 bytes. A raw 128-byte
record (`--single-format vmem`) was decided against (§2.2).

A loss describes what the DX7 voice cannot store, not necessarily what the file
omits. The DX7 uses the VCED. For `voices` and `performances`, an accompanying
ACED retains the DX7II supplement with AMS and pitch EG range adjusted. A bank
export does not include that companion message.

A VCED can stand alone. An ACED needs a matching VCED. If any ACED is unmatched,
`convert voices` stops before writing any files (exit 1), even with `--slot`.
An AMEM supplement bank also needs a matching VMEM voice bank. An unmatched
AMEM stops all four export kinds before any file is written. `show` reports the
unmatched bank separately and counts only attached records against voice slots.
Use `show` to inspect the source before retrying.

The parameter change sets the fourteen function parameters on the DX7:
`F0 43 1n 08 pp dd F7`, group 2, `pp` = 0x40-0x4D, channel 0 by default. The unit is
the **setting**, not the voice: a DX7 keeps one set at a time, so the file carries
**one block of fourteen messages per distinct setting**, and two voices that ask for
the same fourteen values ask for the same block
([`remapping-decisions.md`](remapping-decisions.md), D4). The register says the
order and the block size **and numbers every block**, with the files that ask for it,
so the block of the voice about to be played can be found — the numbering runs over
the whole run, which is why the report of the second bank continues the first's
No `.mid`: SysEx only.

**Every textual report/register is plain text.** The registers, the reports of the dump and
`README.txt` are the sheets the command line already draws — headings underlined
with `=`, aligned `label value` blocks, figures in indented blocks, no Markdown, no
table syntax — because they have to read the same in Notepad and in a terminal.

**The ACED beside a converted voice is the converted one.** It carries the AMS the
conversion produced (the value that is now in the converted 128 bytes) and the
DX7's own pitch EG range, which a DX7II encodes as 0; every other field is the
source's, because those are what say what the voice asked for and a DX7 cannot
hold. The file therefore explains its own conversion, and converting an exported
voice again changes nothing.

## 4. The three conversion rules

The rules are frozen, and a byte of the DX7 half outside the two places R1 and R2
touch is a defect, not a decision (§7, item 3). A voice whose supplement is absent is
exported as it is, with a note saying that its DX7II losses are unknown.

### R1 — amplitude modulation sensitivity (AMS), 0-7 → 0-3

The AMS is one field per operator **[both]**. **[DX7II only]** The DX7II holds it
in the 35-byte supplement on a 0-7 scale, where the DX7 has four steps, 0-3, in the
128 bytes.

```text
AMS_TO_DX7 = (0, 1, 2, 3, 3, 3, 3, 3)
value  = supplement value, if it is not zero; else the value in the 128 bytes
```

The tool's rule uses a nonzero supplement AMS, otherwise the voice-block value.
Which field DX7II firmware itself uses is unverified. The rationale and limits are in
[`dx7ii-to-dx7-conversion.md`](dx7ii-to-dx7-conversion.md) §2.

Only the **two low bits** of byte `+13` of each operator are rewritten: bits 2-4 of
that byte are the key velocity sensitivity and must be preserved. The register
carries a row per operator **only where the two source fields differ**, because the
output file cannot say which of them a value came from (D2):

```text
R1 OP3  VMEM=0, supplement=1 -> DX7=1; source=supplement
```

### R2 — the four pitch EG levels

**[DX7II only]** A voice chooses how far its pitch envelope travels — 8, 4, 1 or
1/2 octave — while the DX7 has the eight-octave span only.

```text
PEG(DX7) = int((PEG(DX7II) - 50) × factor / 50) + 50
```

on the four levels (bytes 106-109), with the factor of the range the voice declares,
`int` truncating towards zero and never rounding to the nearest.

| pitch EG range | `proportional` | `halving` |
| --- | ---: | ---: |
| 8 octaves | 50 | 50 |
| 4 octaves | 25 | 32 |
| 1 octave | 6.25 | 16 |
| 0.5 octave | 3.125 | 8 |

**`proportional` is the default**, and it follows the nominal ratio of the ranges
(`factor = 50 × range / 8`) with the intent of keeping the original movement of the
pitch. It is not a claim of equivalence in cents or in sound: the relation between
the PEG levels and the travel of the two instruments has not been verified on
hardware. `halving` keeps more movement under the same formula, and it is the table
the acceptance diff selects explicitly, without binding the default. The names and
their provenance are in [`peg-tables.md`](peg-tables.md).

Four explicit factors are accepted as well, and they must be **finite and in
0..50**: a value that could take a level out of 0..99 is refused with exit 2 rather
than silently clipped.

When at least one exported voice has a supplement, the register carries the
selected table in its head (`pitch EG table —
proportional · 50, 25, 6.25, 3.125`, or `custom` for four numbers) and, per voice
whose range is not the eight-octave one, the range, the factor applied and the four
levels before and after:

```text
R2  range=1 octave, factor=6.25; PEG (44, 50, 50, 56) -> (50, 50, 50, 50)
```

### R3 — the fourteen DX7 function parameters

These fourteen parameters **do not enter the voice file**, and that is arithmetic,
not an omission: a DX7 voice is exactly 155 bytes with no room left, and the manual
lists them in a separate parameter space (group 2, 64-77). They are therefore
**documented** in the register and, on request, emitted as parameter changes. The
full table of the fourteen — name, range, where each one lives on the two machines,
and what the conversion does with it — is in
[`../instrument/function-parameters.md`](../instrument/function-parameters.md);
here stays the rule.

**The rule, in plain words.** **[DX7II only]** Every DX7II controller (mod wheel,
foot controller 1, breath, after touch) has *one range per destination*: pitch
modulation, amplitude modulation, EG bias, and for some of them a volume or a pitch
bias range. **[DX7 only]** A DX7 controller has *one range* and a *three-bit
assignment mask* saying what it is assigned to (bit 0 pitch, bit 1 amplitude, bit 2
EG bias). So, to fill the DX7 from the DX7II:

* **range** = the largest of the ranges of the destinations the DX7 knows (pitch
  modulation, amplitude modulation, EG bias). A volume range or a pitch bias range
  has no destination and goes into the register as not carried over;
* **assign** = one bit on for each destination whose DX7II range is above zero;
* every destination zero → range 0 and assign 0, which is a controller switched
  off, and also the DX7's own default.

*Example.* A mod wheel with pitch mod 51, amplitude mod 45 and EG bias 61 becomes
range **61** and assign **7** (pitch + amplitude + EG bias). With pitch mod 51
alone it becomes range **51** and assign **1**.

*Why the largest?* On a DX7 one range governs every assigned destination at once:
taking the largest keeps the strongest effect that was programmed, taking the
smallest would water it down, and "the first non-zero" would be arbitrary. It is a
choice and not a truth, so the register always says which DX7II values produced it.
Unequal non-zero destination ranges are explicitly an **approximation**: the smaller
active ranges cannot stay independent. Equal active ranges, including a single active
destination, retain their numeric values; this is not a claim of acoustic equivalence.
Zero destinations stay unassigned. An inactive controller is inactive **for these three
destinations**, not necessarily for an extra DX7II volume or pitch-bias destination.
A source value outside its documented range is reported with the field, the value and
the documented limits; it is not clipped or normalised. For the proposed function
settings the same rule applies: the value travels unchanged into the register and into
the optional parameter-change file, where the register says a DX7 may not accept it.
The policy retains the unchanged message and reports documented limits and
uncertain hardware acceptance. Nothing is silently clipped or omitted.

Changed ranges with no DX7 destination are named separately: foot controller 1 volume,
breath/after-touch pitch bias, foot controller 2 and MIDI-in controller. Their field
verdict is `not carried over: no destination on a DX7`, not a promise that a separate
DX7 function setting can restore them. These are **[DX7II only]** destinations; emulator
substitutes are not inferred from the existence of a MIDI connection.

**Essential evidence, independent of the option.** Every exported voice's conversion
rows identify its controller source ranges, proposed DX7 range/assign values and the
adaptation or uncertainty. This applies to `banks`, `voices`, `performances` and
`package`, including `--function-params off`. The values are settings to configure
**separately from the voice data**, not fields secretly added to it. A DX7 keeps one
set for the whole instrument; an emulator instance needs target-specific configuration.
A single performance reports A only; dual and split report A and B.

A missing supplement means **unknown source ranges**, not known factory settings.
No DX7 value is proposed for such a voice and no parameter-change file is written
for it: sending factory values would replace the instrument's own settings with
values the voice never asked for (decided in acceptance case 12, replacing the earlier
DX7II-factory fallback). The `recipe` contract is likewise known-only: absent
supplements produce an explicitly incomplete full sheet, and absent required voices
stop reconstruction; see [`recipe.md`](recipe.md) §1.

The other parameters are copied, inverted, or dropped, and the register names the
source field of each:

| DX7 parameter | Source on the DX7II | What happens |
| --- | --- | --- |
| 64 mono/poly | `poly_mode` | copied |
| 65 pitch bend range | `pitch_bend_range` | copied |
| 66 pitch bend step | `pitch_bend_step` | copied |
| 67 portamento mode | `portamento_mode` | copied: both machines number 0 = retain, 1 = follow |
| 68 portamento glissando | `portamento_step` | **written 0**: a DX7II step has a size (0-12) and a DX7 glissando has none, so the glide is not carried over |
| 69 portamento time | `portamento_time` | copied |
| 70/71 mod wheel range/assign | `mod_wheel_*` | recomposed |
| 72/73 foot controller 1 range/assign | `foot1_*` | recomposed, ignoring the volume range |
| 74/75 breath range/assign | `breath_*` | recomposed, ignoring the pitch bias range |
| 76/77 after touch range/assign | `aftertouch_*` | recomposed, ignoring the pitch bias range |

Three kinds of DX7II setting have no counterpart at all and reach no parameter of
the fourteen: foot controller 2, the MIDI-in controller, and foot controller 1 used
as CS1. They appear in the register as not carried over, per voice.

**The limit, and it is real.** **[DX7II only]** On the DX7II those parameters are
*per voice*; **[DX7 only]** on the DX7 they belong to *the instrument*. Two voices
can therefore ask for two different settings and a DX7 can hold one at a time —
unless the parameter changes are sent before each voice, which is exactly the use
of `--function-params sysex`. Every register says so in one sentence, and the
sentence follows the mode of the run, because a register may not promise a file
that this run did not write.

The unit of the register, of the parameter-change file and of the count is the
**setting**: two voices that ask for the same fourteen values are one setting with
two voices, and the row names them, compacted into ranges (`voice 1`, `voices 2,
4-5`). The rows name only the values that differ from the DX7's own defaults; a
setting with nothing to set says so in words (`nothing to set: the factory values
of all fourteen`), because a row of zeros would be a table pretending to be data.
That sentence is reserved for **known** source settings; absent supplements are labelled
as unknown instead. `voices` groups the settings just as `banks` does; a performance
register identifies the A/B members of each setting. Controller source evidence stays
**per voice**, not in the shared target row: two different source range combinations
can produce one target setting and therefore share a SysEx block without sharing a
source explanation. `off` omits this optional table, not the essential evidence.

### What the DX7 voice file cannot hold

A setting absent from the DX7 voice file is not necessarily lost. Some controller
settings can be configured separately for the whole instrument. Others have no DX7
equivalent. Without a supplement the source settings are unknown, not confirmed
losses. When present, the register prints the fields that differ from the
factory default, per voice, and the verdict line carries the count and the groups:

```text
conversion             lossy · 11 settings not in DX7 voice data (LFO,
                       after touch, mod wheel, pitch, pitch bend)
not in DX7 voice data  lfo_trigger=1, random_pitch=1, mod_wheel_pitch_mod=51, ...
```

Three levels of portability are used everywhere in the tool, and they are the
tool's, not this verb's: `exact` (structural transfer without adaptation or
omission under the declared rules), `close` (everything arrives, on
coarser values), `lossy` (a field has no destination). The fractional key scaling
has no destination in a DX7 voice, so a converted voice scales normally and the
register names the flag; the performance layer — dual and split, detune, balance,
split point, panning, the intonation — is not converted at all, and `performances`
writes it as instructions for the player instead (§5).

**A lossy voice is exported anyway, and there is no filter on the verdict** (D3, revised
by the source-author choice). The tool declares losses and does not judge them, so the register is the
place to read the loss. Nothing selects on the verdict: a lossy voice is the case this
verb exists for — the conversion is what carries it to the DX7 as faithfully as the
instrument allows — and the question "which voices survive exactly" belongs to
`show voice`, one verb away, whose answer names the surviving slots for `--slot`.

## 5. File naming

In this document `DUMP` stands for the input file name without `.syx`, and
`<range>` for the DX7II slots a bank holds.

**The bank number.** No target asks anything of a name but one: MiniDexed, the
Dexed engine running on the bare metal of a Raspberry Pi, reads the **bank number
from the beginning of the file name** (`000001_filename.syx`, its *Files* page) and
loads one 4,104-byte DX7 bank per file, `Format == 0x09` (`sysexfileloader.cpp`); a
file whose name does not begin with a number is skipped with `Invalid filename
format` in the log, and the number is what a tone generator answers to over MIDI.
`--bank-id N` therefore writes `000007_DUMP_1-32.syx` and `000008_DUMP_33-64.syx`
for `--bank-id 7`: six digits, then the name the other destinations already read.
The rule is about the **name of the file and not its bytes** — the same bank, the
same report — which is why it is an option and not a kind, and why `voices` and
`performances`, which write no bank, refuse it. The number is 1 to 999,999: six
digits are what the card sorts by, and 0 is a bank no menu can show. The register
keeps the number too, so the pair travels together and the folder sorts by bank.
See [`targets.md`](targets.md) for what each destination asks of a file.

* **banks**: `DUMP_1-32.syx` and `DUMP_33-64.syx`. The name carries the **range of
  the dump** the file holds — the label the DX7II itself gives its two banks, after
  the `1~32/33~64` button — and **not** the positions inside the file, which are
  always 1-32: repeating them would add nothing, because every DX7 bank has 32
  voices in those positions. A DX7 bank carries no slot numbers, so the range of
  the dump is the one thing the file cannot say by itself. A single-bank source
  gives `DUMP_1-32.syx`, one file and not two.

  > **Naming rationale.** Earlier naming corrections came from inspection of
  > the banks in Dexed. The first: the rule used to be `DUMP_voices_1-32.syx` /
  > `DUMP_voices_33-64.syx`, where the `_33-64` file holds positions **1-32** and
  > the voice at slot 61 of the dump appears as position **29** in Dexed. The
  > second: for a while the files were named `DUMP_bank1_…` / `DUMP_bank2_…`, but
  > `bank1`/`bank2` is an invented numbering — the DX7II does not number its banks
  > that way. The name now uses the range, which is also how the register heads
  > each bank (`DUMP_33-64 — DX7 bank 2 of 2`, `positions in this bank — 1-32
  > (DX7II slots 33-64)`). The report followed the same path:
  > `DUMP_1-32--register.txt` became `DUMP_1-32.md` and then `DUMP_1-32.txt`
  > in the implemented form; in its current
  > form it is no longer a list of data but **the sheet of each voice** (§5.1).

* **voices**: **the name of the voice alone**: `DUMP_Soft-Pad.syx`. The name is
  what the DX7II prints on its display, made usable in a file: letters and digits
  stay as they are, hyphen and underscore stay, and any other run of characters
  becomes one hyphen (`SOFT PAD` → `SOFT-PAD`, `Pad.1` → `Pad-1`, `:Lead` → `Lead`,
  a name with nothing usable in it → `untitled`). **The case is kept** — a name in
  lower case is harder to recognise in a listing — but **two names that differ only
  in case are one name** for the sake of collisions: `PAD` and `Pad` give
  `DUMP_PAD.syx` and `DUMP_PAD-2.syx`, because on a case-insensitive filesystem
  (macOS, Windows) they would be the same file. No slot in the name: a DX7 voice
  file carries no slot number, and the provenance is in the register.

  **Standalone re-export exception.** For a voice from a VCED dump, the source
  stem is reused when it already equals the usable voice name or ends in that
  name after an underscore, compared case-insensitively. For example,
  `DUMP_Soft-Pad.syx` containing `Soft Pad` produces `DUMP_Soft-Pad.syx`, not
  `DUMP_Soft-Pad_Soft-Pad.syx`. A source named `solo.syx` containing `Solo` also
  keeps its stem. Different contents still receive numeric collision suffixes.
  This exception does not change naming for voices extracted from VMEM banks.

* **collisions of names** (decided): the content is looked at first.
  * same name **and** same content (voice plus supplement) = the same sound →
    **one file**, and the register says which position shares it (`identical to
    slot 1 (position 1 in its bank): same name, same bytes — one file, not two`);
  * same name but **different** content = two different sounds → two files, the
    second with a progressive suffix (`DUMP_PAD-2.syx`), and the register maps file
    → slot. The suffix numbers the clash on the name of the **first** voice, so the
    two files read as one base name and one suffix instead of two spellings. It
    applies across banks as well.

* **performances**: `DUMP_31-Performance-I/` with `voice-a_56-Voice-A.syx`,
  `voice-b_52-Voice-B.syx` and `register.txt`. The slot the DX7II shows comes
  first, because that is the number the player looks for; the voice files carry the
  slot they play, because in a performance the number is the point.

The register is the source of truth: file, bank, **position in the bank**, slot of
the dump, name, the outcome of the conversion (what was remapped, what was lost),
and the portability. **One register per bank**, because the numbering restarts at 1
in every file and one register for both banks would be ambiguous exactly where it
matters; each register carries the legend of the two numberings, so a bank read
alone stays readable.

### 5.1 The tree of the package

`package` writes one folder per instrument instead of a flat list of files. The root
of the package is **a subfolder of `-o` named after the dump**, inherited from it:
`-o OUT` with `DUMP.syx` produces `OUT/DUMP/`, so the name is typed once,
where it is already implied. Another dump produces another folder, and two packages
cannot land on top of each other. Source stems `.` and `..` are refused rather than
used as package folders; rename such a source before converting it. A source named
`source.txt` is also refused because its source copy and generated report would have
the same planned path; neither is renamed or silently deduplicated. `OUT` is a
new destination chosen by the user, not a predefined release directory.

```text
OUT/                            <- -o, the folder that CONTAINS the package
└── DUMP/                       <- the root, name inherited from the dump
    ├── README.txt              the only prose of the package (§5.2)
    ├── LICENSE.txt             the licence of the patches, verbatim, or absent
    ├── DX7/
    │   ├── DUMP_1-32.syx       the converted banks
    │   ├── DUMP_1-32.txt       the report: the 32 voice sheets + the conversion
    │   ├── DUMP_33-64.syx
    │   └── DUMP_33-64.txt
    └── DX7II/
        ├── DUMP.syx            the starting dump, as it arrived
        └── DUMP.txt            the block map of the dump + the performance sheets
```

The dump travels **byte for byte**, so a reader can compare it with the two banks
and with the registers. The `DX7II/` folder holds the source whatever machine it
is, which is how a package built from a DX7 bank still carries the file it came
from. The report of the dump names the **DX7II slots** the performances use (1-64),
and the registers name those same slots as the provenance of a voice (`29 (DX7II
61)`): from a performance one arrives at the DX7 bank that carries it.

**Shape of the reports.** The two reports are
**plain text** (`.txt`), not Markdown: they are the sheets the command line already
draws, written to a file. They have to read the same in Notepad and in a terminal,
so there is no syntax to render, no Markdown table, and the figures sit in
indented blocks.

`DX7/<DUMP>_<range>.txt` — a head (source, positions, the table of the factors when used,
the legend of the two numberings, the fourteen function parameters when the mode is
not `off`, the controller context in every mode, **what the conversion does not claim**,
and one **`not carried over`** row
for every block the source holds and a DX7 file has nowhere to put — a system
set-up, a micro tuning, a fractional key scaling, a performance edit buffer, or a
record this package recognises and does not read), then **one sheet per
voice**: the algorithm diagram, the carriers, the table of the operators with their
envelopes. Under each sheet, **the conversion block** of that voice: the
portability, the `R1`/`R2` rows saying what was rewritten, and the list of the
settings not carried over. The sheets are rendered **from the converted bytes**,
read back as a DX7 bank, so they describe the file that exists; the evidence comes
from the dump, and the comparison of the two is what the register says.

**The same document goes to both destinations.** `banks` writes
`<DUMP>_<range>.txt` flat in `-o`, `package` puts it below `DX7/`: there is **one
renderer** (`convert.bank_artifacts`), and
`test_flat_and_package_reports_are_the_same_document` pins it by comparing the
bytes. The paragraph about what is not claimed exists in both, because the flat
path has no `README.txt` in which to put the reservation.

The register of `voices` follows the same conventions in one file for the whole run,
`<DUMP>_voices.txt`: a head — which carries the same `not carried over` rows, since
one file per voice has even less room for an instrument setting — then for each file
the voice it holds (with `where`,
`identical to` when it shares a file, the conversion, controller transfer evidence,
`R1`/`R2`, and the settings outside the DX7 voice file). It is a map and not a collection of sheets, because there every file holds
**one** voice: the sheet is asked of the file, `dxconvey show voice FILE`.

`DX7II/<DUMP>.txt` — the **block map of the dump** (the blocks with their sizes and
offsets), then the **performance sheets**: the layout and the sound of the two
voices, the MIDI response, the timing, the settings, the sliders, the switches,
polyphony, pan, tuning, the keyboard with the split, the pan EG, and the two
algorithm diagrams side by side. It is the whole dump described,
and the two halves of the package hook together because the performances name the
DX7II slots that the bank reports give as provenance.

### 5.2 The `README.txt` of the package

The prose of the package lives **in one file**, at the root: the registers stay
data. The README is **in English**, because it travels with the banks to whoever
downloads DX7 patches, and it is generated by `package.package_readme()`, so the
date and the counts are not maintained by hand. It contains, in this order:

1. **what it is** — the voices of the dump, the file they came from, and that they
   are a DX7II All-Data dump converted for the DX7 (a DX7 source is the other case:
   a bank split so that a librarian can load it, below);
2. **what is in it** — the tree, as an indented block;
3. **how to load a bank in Dexed** — the menu entry, the drag and drop, and the fact
   that Dexed holds **one 32-voice cartridge at a time**; plus the explanation of
   the two numberings (position 1-32 against the DX7II slot in parentheses);
4. **how the conversion works** — the two fields that change (R1) and the table of
   the four pitch EG factors (R2), with what `proportional` means and how `halving`
   differs; the paragraph of the fourteen function parameters in the words of the
   mode the package was built in; and the note that the performances of the dump are
   not converted, with the file that draws them;
5. **what it does not claim** — the limit, at length;
6. **the licence** — the first line of the licence file, then one sentence sending
the reader to `LICENSE.txt`. The terms are **not in the code** and not even
paraphrased: they are the author's, they cover the data and not the tool, and the
README prints the *name* it reads off the first line of the file. No licence file
beside the dump means no section and no file in the package — the same rule as the
credits below, and for the same reason: a package made from somebody else's bank
must not inherit the licence of these patches;
7. **credits, at the end** — first the credits of the **patches**, which are also
   where the date of programming and the collection they belong to are told, then
   those of the **tool**, and the date of the conversion as the last line. The credits of the patches are **not in the code**: they are read from
   a `CREDITS.txt` file **beside the dump**, if it is there, and inserted as a
   block. If the file is not there, the block simply does not appear.

   ⚠️ **No default, on purpose.** The tool must not presume who programmed the
   voices: today that would be right, but the day someone downloads the script and
   runs it on *their* bank, a built-in default would attribute another person's
   patches to us. A shorter block is better than a wrong one. The credits of the
   **tool** (`Converted with dxconvey`, plus the URL of the repository once it is
   public) are constants of the tool instead: they do not change with the patches.
   And the credits stay **only in the README**: repeating them in the two DX7
   reports would put them inside technical sheets, and omitting them would lose the
   attribution.

A source that is already a DX7 gets the same package with a different second half:
`What is in the files` in place of `How the conversion works`, one bank instead of
two, and the credits of the tool alone unless the dump has a `CREDITS.txt` beside
it.
⚠️ The README is **`README.txt`**, like everything else: plain text, titles
underlined with `=` and `-`, figures in indented blocks, no `#`, no `**bold**`, no
backticks. Its description of the two tables is the only place where those tables
are explained to whoever receives the package: when a table of factors changes,
this text changes with it.

## 6. Choose a new destination

The output directory is chosen with `-o`; the package is its `DUMP/` subdirectory.
Existing output files are refused. To regenerate, preserve the previous export and
choose a new destination rather than deleting an existing package blindly.



## 7. Verification (definition of done)

1. **Round trip** `pack(unpack(vmem)) == vmem` on tested records, except for
   documented unused bits that the unpacked representation does not preserve. Pinned by
   `tests/test_dx7.py::test_the_vced_packing_round_trips_the_collection`.
   
2. **Extraction without remapping** is byte-identical to the `0x09` messages of the
   dump: `build_bank(remap=False)`, a path for the tests and not a user option.
3. **After `banks`, the diff against the dump touches only** the AMS bits (byte
   `+13` of each operator, bits 0-1) and the four pitch EG levels (bytes 106-109).
   Regression cases check unchanged records and changes confined to those fields. This is the byte identity of the conversion and it is **not** the
   portability verdict over the distinct voices: the two measures count different
   things. Pinned by
   `tests/test_convert.py::test_corpus_no_remap_is_byte_identical_and_r1_r2_are_the_only_changes`.
   
4. **Diff against the reference tool** on the 4,096-byte payloads, voice by voice,
   with `--peg-factors halving` — the table that is the other tool's, selected
   explicitly because the factors are the one choice on which the two disagree. The
   tool is `tools/acceptance-diff.py`, the outcome is in
   [`remapping-decisions.md`](remapping-decisions.md), comparison methodology. The diff is a
   transcription check and not a validation: the other tool is a co-author of the
   rules. Three classes of difference are legitimate — R1, R2, and its "+1 on an
   output level", which is not adopted; anything else is `UNEXPLAINED` and is a
   defect or a decision not yet written down.
5. **Output validity**: checksum and framing are recomputed and verified by reading
   written files back. Data-transfer verdicts do not establish acoustic equivalence.
   
6. **Listening** (the maintainer) — and the *how* was established in the source of
   Dexed: a converted bank **opens as a file** (Dexed accepts only cartridges
   ≥ 4,096 bytes, and our file is 4,104 bytes with a verified checksum), while a
   VCED single-voice file does **not** open from the menu: it is **sent** as a MIDI
   message (Dexed accepts it with `sz >= 156`, and it is the same 163-byte shape
   Dexed itself sends to a DX7). Listening to a single voice in Dexed therefore
   needs a virtual MIDI port and a librarian (or `sendmidi`). This is a check for
   gross errors and not a demonstration of acoustic equivalence.

## 8. The implementation sequence (complete)

1. `pack`/`unpack` VCED↔VMEM and the round-trip test — **done**.
2. `banks` with R1+R2, the report, and verifications 2, 3 and 5 — **done**.
3. `voices` with the VCED, the naming and the collision rules — **done**;
   `--single-format` was not adopted.
4. `performances` with the register and the index — **done**.
5. `--function-params {register,sysex,off}` — **done**: the fourteen parameters are
   recorded, or written as parameter changes separate from the voices.
6. The historical DXConvert comparison checks transcription, not independent acoustic
   validity. Its methodology and limits are in [`remapping-decisions.md`](remapping-decisions.md).
