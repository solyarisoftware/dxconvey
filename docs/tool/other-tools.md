---
document_type: "historical"
completeness: "partial"
completeness_scope: "Dated comparison of extraction, remapping and loss reporting in other tools."
verification: "Historical comparison with selected source checks on 2026-12-28; no new listening or hardware tests."
limitations: "Third-party software may have changed; recheck sources before relying on current support claims."
---

# Moving DX7II voices to a DX7: what other tools preserve

A file can contain a valid DX7 voice and still leave out settings that matter
when you play it. For editing on a DX7II, look for a tool that preserves the
supplement. For a DX7, check whether the exporter adapts modulation and pitch
settings. To rebuild a performance, keep the original dump: a DX7 voice alone
does not describe which keys play A or B.

## Summary for 0.1

`dxconvey` is not the first tool to handle these dumps, and several of the others do
things it does not. The table gives credit and helps you choose; it is not a ranking.

| tool | editing | DX7 bank from a DX7II dump | AMS and pitch EG mapping | performances | per-voice loss report | command line |
| --- | --- | --- | --- | --- | --- | --- |
| [DXconvert](https://dxconvert.martintarenskeen.nl/) (Martin Tarenskeen), 3.2.4 | partial | yes | yes | not found | not found | yes |
| [MK2toMK1](https://github.com/BobanSpasic/MK2toMK1) (Boban Spasic), 1.1.2 | no | yes | yes, configurable | not found | not found | yes |
| [Dexed](https://github.com/asb2m10/dexed), source read December 2026 | yes, DX7 voices | no: loads the DX7 voice data only | no | no | no | not applicable |
| [DXcompanion](https://dxcompanion.uk/), 1.69.1 | yes | partial: one 32-voice bank per export | no: keeps both blocks | not found | not found | no |
| [DX7II-Librarian](https://github.com/bladeSk/DX7II-Librarian), October 2026 | unverified | yes | not found | partial: shows the pairing | not found | no |
| [bipluk](https://bipluk.com/) | unverified | unverified | unverified | unverified | unverified | no |
| `dxconvey` 0.1 | no | yes | yes | partial: reports and setup notes | yes | yes |

The cells come from reading documentation and source in October–December 2026, not from
running every tool. **not found** means the feature was not seen in what was examined;
**unverified** means it was not checked. Versions change: check the project's own page.
The sections below give the detail behind some of these cells.

## Source checks — 2026-12-28

The main comparison dates from **2026-10-20**. These checks update specific
claims only. The original source hash and line numbers refer to the October
snapshot, not to the current files at the same URLs.

- DXcompanion's [version file](https://dxcompanion.uk/src/version.js) reported
  **1.84.0**; the [changelog](https://dxcompanion.uk/CHANGELOG.TXT) dates it
  2026-12-02. In the [DX7 profile](https://dxcompanion.uk/src/profiles/dx7.js),
  `splitBank` still pairs timbres and supplements by index. `serializeVoice`
  writes VCED plus ACED and `serializeBank` writes one 32-slot VMEM plus AMEM
  per call. No PMEM/PCED branch was found there.
- **Check the second bank before discarding anything.** In 1.84.0 the
  [library manager](https://dxcompanion.uk/src/ui/libraryManager.js) calls
  `serializeBank` once for *Export all*. With the DX7 profile and 64 populated
  voices, only the first 32 fit that output. Export two selections of 32 and
  verify both files. This follows from the source; the UI was not run.
- Dexed's [cartridge loader](https://raw.githubusercontent.com/asb2m10/dexed/master/source/core/Cartridge.cpp)
  and [header](https://raw.githubusercontent.com/asb2m10/dexed/master/source/core/Cartridge.h)
  support the parsing distinction in §3.6. This is a source reading, not a plug-in test.
- [MK2toMK1 settings](https://raw.githubusercontent.com/BobanSpasic/MK2toMK1/main/Settings_file_format.txt)
  list the four factors `50, 25, 6.25, 3.125`. The [DXconvert download page](https://dxconvert.martintarenskeen.nl/)
  lists 3.2.4 and 3.2.5 beta. The [pitch EG comparison](peg-tables.md) refers
  to 3.2.4, not the beta.
- The [DX7II-Librarian README](https://raw.githubusercontent.com/bladeSk/DX7II-Librarian/master/README.md)
  and [bipluk homepage](https://bipluk.com/) do not by themselves establish
  the current export paths or per-voice reporting. The October observations
  below are not current compatibility guarantees.

## 1. The question, and the shape of the answer

The question came from a reader's side: *`dxcompanion.uk` already manages DX7II
patches and already delivers them to a DX7 — so is the conversion a solved
problem?* Two things have to be kept apart, and the whole document hangs on the
distinction:

| Task | What to check |
| --- | --- |
| Extract | Does the file contain a complete DX7-compatible voice block? |
| Adapt | Which AMS value is used, and how are the four pitch EG levels mapped? |
| Report | Can you tell what was changed, omitted or unknown for each voice? |
| Reconstruct **[DX7II only]** | Can you identify the active voices, their key zones and settings? |

These are separate capabilities. A successful export alone answers none of the
questions about how the result will sound.

## 2. DXcompanion, in short

An editor and librarian for Yamaha FM instruments, free, no install, one page:
`https://dxcompanion.uk`. It talks to hardware through Web MIDI with SysEx, which
today means **Chrome or Edge only** — Firefox and Safari cannot do it. The manual
lists what it covers, and the profile registry in `src/profiles/index.js` confirms
it: Reface DX, DX7 / DX7II / TX802, DX11 / TX81Z, DX21 / DX27 / DX100 / V50, Korg
707 *(beta)*, SEQTRAK, M-Vave FM-1 — seven profiles, thirteen machines.

| fact | value | evidence |
| --- | --- | --- |
| version | **v1.69.1, dated 2026-09-09** | `https://dxcompanion.uk/CHANGELOG.TXT` (first entry) and `src/version.js` |
| cost | free, no account required (cloud sync is optional) | the manual, §8 |
| platform | Chrome / Edge, Web MIDI + SysEx | the manual, §1 |
| licence | **none stated** on the site (checked 2026-10-20); the code is served as readable ES modules, which is not a licence to reuse it | the site, and the absence of a `LICENSE` file |
| audition without hardware | since V1.54.0 (2026-08-03), a JavaScript port of Dexed's `msfa` core in an `AudioWorklet` | the changelog entry for V1.54.0 |
| libraries | per-synth ROM libraries, a User Library in IndexedDB, `.json` backup/restore, optional Google sync | the manual, §5 and §8 |

It is not an obscure tool: Gearnews put it in a 2026 round-up of browser tools
("Your Browser is Your New Best Friend", published in August) and called it
*"something of a revelation"*, singling out the breadth of instruments, the
visualisation and the embedded Dexed. That review is the reason to take it
seriously as a competitor rather than as a hobby page — and the reason the reading
below is worth writing down.

Its own manual is honest about its limits in the places that matter here:

> Hover the title of any of the five controller boxes (Mod Wheel, Foot Control,
> Foot Control 2, Breath, Aftertouch) for the caveat that matters on a PLAIN DX7:
> the original hardware has all these controls, but as a single global
> Function-mode setting rather than as per-voice data — so editing them here
> affects a DX7II or TX802, not a plain DX7. They are also not heard in the DEXED
> Audio Preview, which models the original DX7 voice.

and, in §4, of the preview itself: *"DEXED implements the original DX7 (VCED)
voice, so the DX7II-only parameters are editable and sent to the synth, but are
not heard in the preview."* The same sentence is in the changelog for V1.54.0:
*"a tooltip spelling out that the DX7II-only ACED parameters are not modelled
(still editable and still sent to the synth, just inaudible in the preview)"*.

That is a precise description of **why** the tool does not convert: it keeps both
blocks alive and lets the DX7II hear both. A plain DX7 hears one of them.

## 3. What DXcompanion does with a DX7II, read in its source

The DX7 profile is `src/profiles/dx7.js`, 688 lines, fetched on 2026-10-20 from
`https://dxcompanion.uk/src/profiles/dx7.js` (SHA-256 begins
`26eebf550a1482e8`). Its header states the wire formats it implements:

```
// Classic 6-operator FM, 32 algorithms. The SysEx is the original 1983 DX7
// format (no Yamaha "group" bytes, no model id):
//   Parameter Change : F0 43 1n gg pp vv F7      (gg pp = 14-bit param number)
//   Voice dump (VCED) : F0 43 0n 00 00 9B <155 data> cksum F7
//   Bank dump (VMEM)  : F0 43 0n 09 20 00 <4096 data> cksum F7   (32 packed voices)
```

and then, in the block that follows:

> The DX7 mark II (DX7IID/DX7IIFD/TX802) layers a second per-voice block on top of
> the original VCED, carrying parameters the DX7 mk1 has no concept of:
> per-operator Scaling Mode + AM Sensitivity (0-7), Pitch EG Range / by-Velocity /
> Rate Scaling, mono/poly + unison, pitch-bend, portamento and the assignable
> controller depths (mod wheel / foot / breath / aftertouch / MIDI). On the wire
> it appears as the bulk AMEM (35 packed bytes/voice, format 0x06 / count 0x0860)
> and the single-voice supplement (49 expanded bytes, format 0x05 / count 0x0031).
> The AMEM bit-packing below was validated byte-for-byte against real DX7II banks;
> the 49-byte single supplement ordering is the documented "expanded ACED" layout.

That paragraph is the best short description of the DX7II supplement found in a
third-party source, and it agrees with `docs/instrument/sysex-files.md` down to the
core layout. Its 49-byte ACED length matches Yamaha's technical booklet p. 12;
this implementation now distinguishes that expanded edit buffer from 35-byte AMEM
records. The historical comparison did not itself verify Yamaha framing. It is also the statement of the tool's design: the
two blocks are **kept side by side, never composed**. The parameter tables say the
same thing in the language of the code:

| parameter | identifier | block | range |
| --- | --- | --- | --- |
| amplitude modulation sensitivity, DX7 | `ampModSens` (`dx7.js:117`) | VCED, per operator | 0–3 |
| amplitude modulation sensitivity, DX7II | `amsDX2`, labelled **"AMS II"** (`dx7.js:126`) | ACED, per operator | 0–7 |
| pitch EG range | `pegRange` (`dx7.js:155`) | ACED, one per voice | 8, 4, 1, ½ octave |

They are two parameters, not one parameter with two ranges: `encodeVCED` writes
`d[t + 14] = p[s + 13] & 0x03  // AMS` (`dx7.js:280`), so the 128-byte record can
only ever hold 0–3, and the value 4–7 exists only in the supplement.

### 3.1 Import: an all-data dump arrives as its voices (C1)

`splitBank()` (`dx7.js:488`) walks the messages of a file and collects four kinds:

> Return one self-contained single-voice `.syx` (VCED + supplement) per voice in
> the stream, so callers can `parseVoice()` each slice uniformly. Pairs each timbre
> (VCED / unpacked VMEM) with its additional data (single ACED / unpacked AMEM).

The library manager's *Import `.syx`…* calls exactly that (`src/ui/userLibrary.js`,
`importSyxBytes`), so a DX7II file drops in as 64 voices, each with its supplement
attached by position. Nothing in the interface says the file was a DX7II all-data
dump rather than a DX7 bank, because after this step the difference no longer
exists for the editor: both are "a voice with an optional supplement".

### 3.2 Export: a superset, not a conversion (C2)

```js
// A voice serializes to VCED + its DX7II supplement, so DX7II additional params
// round-trip through .syx files. A plain DX7 ignores the unknown 0x05 message.
function serializeVoice(v, ch = 0) {
```

(`dx7.js:463`). A bank is written the same way, `serializeBank()` (`dx7.js:511`):
one VCED-equivalent VMEM message plus one AMEM message.

The recorded historical experiment found byte agreement for its tested VMEM/AMEM
inputs. This is not a guarantee for every stream or a current release. Byte
preservation and what a DX7 plays remain different questions.

This is why "DXcompanion converts DX7II voices to DX7" *appears* to be true: what it
writes **is** a valid DX7 dump with an extra message glued on, and the DX7, which
never asked for format `0x05`/`0x06`, ignores the extra message without complaint.
The voice loads, the name comes through, and 128 of the 128 bytes the DX7 keeps are
the bytes the file already carried. It is an extraction, and a clean one — but the DX7II
half is **carried**, not translated. The only place the tool composes anything is
live MIDI, and there it declines to:

> DX7II additional (ACED) params aren't sent as live single-param changes; they
> travel with the whole voice (serializeVoice) on Send / file save.

(`dx7.js:551`).

### 3.3 The two decisions the tool does not take (C3, C4)

Two parameters cannot simply be carried; they have to be *decided*, because their meaning
is relative to a range the DX7 does not have. Both decisions are already written
down for this project, in `docs/tool/dx7ii-to-dx7-conversion.md` — rule **R1** for
the amplitude modulation sensitivity, rule **R2** for the pitch EG levels — and the
contrast with DXcompanion is exact:

| parameter | what a DX7 needs | what DXcompanion writes |
| --- | --- | --- |
| AMS (R1) | the tool uses nonzero supplement AMS, otherwise voice-block AMS; DX7II firmware precedence is unverified | examined code retains VCED and supplement separately; a DX7 reads its own field, not the DX7II supplement |
| pitch EG (R2) | `dxconvey` scales four levels according to the source range | levels unchanged; the range selector remains in the supplement |

Neither of the two is a bug in DXcompanion: on a DX7II both blocks are played, so
there is nothing to decide. It is the reason the tool is an editor and not a
converter, and the reason its export cannot be read as a statement about the sound.

The nominal range ratios are not measured sweep ratios. A voice with all four
pitch EG levels at 50 stays neutral under either mapping. See the [worked
example](peg-tables.md) for the effects of rounding towards zero.

### 3.4 What is not read at all: the performances (C5)

A DX7II all-data dump also carries **performance memory**: 32 performances of 51
bytes (`PMEM`), each naming two voices, a key mode, a split point, detunes, a
tuning and twenty characters of name — the block that turns 64 voices into 32 things
you can play. `splitBank()` has no branch for it, `classify()` (`dx7.js:431`)
returns nothing for its format, and the string `PMEM` does not occur in
`src/profiles/dx7.js`; nor does `PCED`, its single-performance sibling. The
changelog — 1,376 lines, from V1.54.0 to V1.69.1 — never mentions either, and the
manual has no performance section at all.

The consequence is quiet and total: a Dual or Split performance becomes **two
voices with no relation**, the pairing (which voice is A, which is B, which keys
each one plays, the split point, the pan, the tuning, the name) is gone, and
nothing in the tool says it was there. For a bank whose performances are the reason
the voices were grouped, the export is a copy with a piece missing.

**The scope of that claim**, since a grep is not a proof of absence: it holds for
the DX7 profile and for everything the app documents about it. The application does
not parse the block, and no changelog entry claims it does. If a future version
adds it, this paragraph is the one to change — with the version that adds it.

### 3.5 The offline path: yes, with two traps (C6)

A question that sounds like a feature question and is a workflow question: *can a
DX7II all-data dump become DX7 banks with no hardware attached?* **Yes** — and it
is worth writing down where, because the button that looks right is the wrong one.

| step | where | MIDI needed |
| --- | --- | --- |
| *Open `.syx`* | the Library row of the toolbar | no — but it loads **one voice** |
| *Import `.syx`…* | Library manager | no |
| *Export selected* / *Export all* | Library manager | no |
| *Send Bank to DX* / *Send selected…* | Library manager | **yes** |
| *Read from DX*, *Receive from DX*, *Live*, *Auto-send* | Device row | **yes** |

Evidence. `src/ui/fileIo.js::loadBytes()` sniffs the profile, calls `splitBank()`,
then `store.setVoice(fileProfile.parseVoice(voices[0]))` and reports
*"Loaded first of N voices"*: one voice into the editor, not a conversion. The
offline path is `src/ui/userLibrary.js`: `importSyxBytes()` places every voice it
finds into the first empty slots of the library, and `exportSelB` / `exportAllB`
call `saveSyxFile(store.profile().serializeBank(…))`. The phrase *"No MIDI output —
connect the DX first"* occurs in that file only on the send and read handlers
(`sendBankB`, `sendSelB`, `readB`), never on import or export. The two halves of
the workflow are therefore independent of the cable — which is exactly how
`dxconvey`'s answer to the same reading was possible before any hardware existed.

**Trap one: a bank is 32 voices.** `serializeBank()` loops
`for (let i = 0; i < VMEM_BANK_VOICES; i++)` and pads with Init voices, while
*Export all* hands it the whole library in a single call. A 64-voice all-data dump
therefore exports **32 voices, silently**: the second half is not written, and
nothing in the interface says it was left behind. The workaround is two passes
(select 1–32 and export, then 33–64), which produces exactly the two banks this
repository writes by itself.

**Trap two: the active synth chooses the serializer.** The export calls
`store.profile().serializeBank` — whichever model is in the Synth selector. Import a
DX7 file while another profile is active and `routeImportToProfile()` files the
voices in the DX7 library while the grid keeps showing the active synth's: the
voices are there, the export is not a DX7 bank. Select DX7 first, then import.

The October experiment is summarised in §9. The December source check above
covers the export call, not the complete browser workflow.

### 3.6 Dexed: what the cartridge loader reads (C7)

This section covers `Cartridge::load` only. It does not describe every import
path in Dexed or the behaviour of other emulators.

Dexed's cartridge format is one message: `source/core/Cartridge.h` defines
`SYSEX_HEADER { 0xF0, 0x43, 0x00, 0x09, 0x20, 0x00 }` and `SYSEX_SIZE 4104`, and
`Cartridge::load` (`Cartridge.cpp`) scans the stream for a message whose end marker
sits at index 4103, checks the two's-complement checksum, and `return 0` there. Two
consequences follow, and both matter:

- **AMEM first:** the first `F7` occurs too early. In the December source the
  inner scan breaks, then the outer loop breaks too. The fallback copies 4,096
  bytes from the start of the stream and returns 2, not a successful bank load.
- **VMEM first:** the loader copies the 4,104-byte message and returns 0 for a
  matching checksum or 1 for a mismatch. Neither branch reads trailing AMEM.

| Source data | Available from the leading VMEM message |
| --- | --- |
| Voice bytes | 32 packed voices of 128 bytes each |
| AMS | The two-bit voice field, not the three-bit supplement field |
| Pitch EG | Four levels, not the DX7II range selector |
| Controller ranges, fractional scaling and performance data | Not supplied by VMEM; separate setup or data may be needed |

The supplement can still be present in the file even when this loader does not
use it. Distinguish missing data from data ignored by one import path.

But *declared against silent* is only half of the comparison, and the weaker half:
another tool could declare everything and convert nothing. What `dxconvey` does with
a parameter of the supplement is one of three things, and the three are worth keeping
apart:

| what can be done with a DX7II parameter | which parameters | who does it |
| --- | --- | --- |
| **remap** it into the 128 bytes — a projection exists | `AMS` 0–7 → 0–3 (rule R1, the tool's nonzero-supplement/otherwise-block interpretation), the four pitch EG levels rescaled from the voice's range (rule R2, with the factor set named) | `dxconvey`, MK2toMK1, DXConvert — each by a different, written rule |
| **declare** it, because no projection exists | unison detune and its switch, portamento step, the controller ranges, fractional scaling, the LFO key trigger, the performances | `dxconvey` only, in the register |
| **silence** it | all of the above | DXcompanion, DX7II-Librarian |

R1 maps supplement values 4–7 to 3, losing distinctions. R2 uses the selected
factor table and integer truncation. Both rules are reproducible; neither proves
that the result is the closest possible acoustic match.

The comparison to keep is therefore not *lossless against lossy*, and not only
*declared against silent*, but **remapped and declared against silent**: one tool
reports the loss and the others do not, and one of the three that remap also keeps
the accounting.

### 3.7 Limits of the examined browser workflow (C8)

These observations concern the October workflow, not browser limitations:

- **no register**: what the conversion changed is not printed, so "does this DX7
  voice match the DX7II one" is answered by remembering the other instrument;
- **no batch**: one file at a time, chosen in a dialog; a folder of fifteen banks is
  fifteen dialogs;
- **no exit code, no diff**: nothing to put in a test, a CI run or a release
  archive, and no way to re-run the same conversion a year later and compare.

## 4. The other implementations

The following comparison covers extraction and conversion tools, checked on
2026-10-20; it is not a claim about their current releases.

| tool | what it is | reads | writes | reports |
| --- | --- | --- | --- | --- |
| **DXcompanion** | free web editor/librarian, v1.69.1, Chrome/Edge | VCED, VMEM, ACED, AMEM | VCED+ACED per voice, VMEM+AMEM per bank, its own library `.json` | nothing about the DX7II half (C3–C5) |
| **DX7II-Librarian** | free web librarian for DX7II/DX7s/DX7 ("cart manager in your browser"), source on GitHub, `bladeSk/DX7II-Librarian` | DX7II voices **and the performances**, so it can show the pair a performance points at | `.syx`, MIDI, *"Export to file… DX7"* | shows the pairing on screen; no register of what the DX7 loses — that is a display, not a measure |
| **MK2toMK1** | `BobanSpasic/MK2toMK1` — *"Convert DX7II files to DX7 format"*, the tool whose settings file the R2 rule quotes | DX7II files | DX7 files | a settings `.ini` (the PEG factors are configurable, *"this gave for me too much 'slide' effect"*), not a per-voice statement |
| **DXConvert** | Tarenskeen's Python toolkit, 70+ input formats, `dxconvert.martintarenskeen.nl` | DX7II among many others | DX7, DX7II, packed VMEM, MIDI files | no per-voice register; the PEG factors are a comment in the source |
| **Yamaha FM Converter** | official, for Montage/MODX | DX7II | Montage/MODX | a **class** list of what is not carried (micro tunings, fractional scaling, system set-up, the controller ranges…) — the closest thing to a register, and the one Yamaha itself publishes |
| **bipluk** | browser SysEx name-decoder / librarian, `bipluk.com` | *"Yamaha DX7 (and compatible synths like DX7II, TX7, TX81Z)"* — its own words, about **decoding patch names** | its own library format | — |



## 5. Eight checks from the October comparison

A `no` means the feature was not found in the workflow examined, not that no
version or alternative workflow can provide it. Export means file creation,
not successful playback on physical hardware.

| capability | DXcompanion | DX7II-Librarian | MK2toMK1 | DXConvert | Yamaha FM Converter | `dxconvey` |
| --- | --- | --- | --- | --- | --- | --- |
| reads a DX7II all-data dump | yes (as its voices) | yes | yes | yes | yes | yes |
| writes DX7 voice data | yes (as a superset) | yes | yes | yes | no (Montage) | yes |
| composes **AMS** by rule R1 | **no** | no | yes (the same table) | yes (the same table) | n/a | yes |
| rescales the **pitch EG** by rule R2 | **no** | no | yes (configurable) | yes (hard-coded) | n/a | yes, with the factor set named |
| states, per voice, what the DX7 will not play | **no** | no | no | no | class list only | **yes** |
| pairs the two voices of a performance | **no** | shows it | no | no | no | **yes**, in the sheet and the register |
| runs without a browser or GUI | **no** | no | yes | yes | no | yes; `convert` takes one input dump |
| documents its own decisions in a citable form | no (changelog, for users) | no | a settings file | comments in the source | a manual appendix | `docs/tool/` |

One row that this table hides, because the answer is a workflow rather than a
capability: **DXcompanion can import and export without connected hardware**
(§3.5) — import the `.syx` into its library manager and export. The objection to it
is not the cable; it is the 32-voice bank it writes and the two decisions it does
not take.

## 6. Choosing a workflow

**For extraction**, check the number of banks and whether the destination
accepts files with additional messages. **For conversion**, compare the mapping
rules and inspect the register. A readable bank does not settle either question.

**No equivalent register was found in the examined versions.** Their dated workflows do not print, voice by voice, what
the DX7 will not play, and the two remaps are taken without accounting: MK2toMK1
and DXConvert rescale the pitch EG by different factors and compose `AMS` with the
same table, and neither says so per voice; DXcompanion takes no decision at all and
lets a DX7 read the unadapted `AMS`. The register identifies those adaptations
instead of leaving the reader to infer them from the exported bytes.

**The performance layer is the sharpest edge, and it is where the two tools divide
cleanly.** DXcompanion cannot show you which two voices a performance joins;
DX7II-Librarian can, and prints nothing about what the pair loses on a DX7. The
sheet and the pairing are exactly the intersection of the two, and neither side
fills it.

Use `dxconvey show portability FILE` to inspect the proposed transfer before
writing anything. For performance assignments use `dxconvey show performance FILE`
**[DX7II only]**. The two lists answer different questions.

## 7. What to re-check before citing this page

1. **DXcompanion's version.** The October DXcompanion observations in §3 refer
   to v1.69.1 / 2026-09-09 and the file hash above. A live app changes: re-fetch `src/profiles/dx7.js` and the
   changelog, and if the hash differs, re-read §3.1–3.4 before quoting them. The
   claims that would change first are C5 (performances) and C3/C4 (a register of
   the two rules) — those are the features the project's argument depends on.
2. **`splitBank()`'s pairing is positional.** The two halves of a 64-voice dump are
   appended to one list, so voice *n* of the file's first half and its supplement
   pair by index. The order within each list matters, not the interleaving
   of VMEM and AMEM. A missing first supplement bank or reversed supplement
   order can associate later data with the wrong voices. Worth one test against a real
   64-voice bank before the claim "it imports all-data dumps correctly" is written
   unqualified.
3. **The AMS composition is a hardware question, not a code question.** Rule R1
   assumes the supplement is authoritative when non-zero and the VCED field
   otherwise; this is the tool's interpretation, not a verified reading of a
   DX7II's firmware. Any sentence that says what the *instrument* does with a
   non-zero supplement AMS needs the manual or a measurement behind it, not R1.
4. **The licence.** DXcompanion states none. Its code is readable and nothing may be
   copied from it into this repository until that changes; this memo quotes four
   comments and one table, which is citation, not reuse.
5. **bipluk.** The comparison in §4 concerns a changing page: re-check the source
   before making a present-day capability claim.
6. **The 32-voice export (C6).** `serializeBank()` writes one bank and drops the
   rest. Check both the profile and the UI caller: a future UI could split the
   input into several calls. Verify the number and order of exported voices.
7. **Dexed's loader (C7).** The `master` branch was read again on 2026-12-28,
   not run. Before claiming practical support, record the installed version and
   test both message orders in the plug-in. Check single-voice import separately.

## 8. How to cite this page, and what it does not say

The useful citation is the narrow one — the version, the file, the hash:

> DXcompanion v1.69.1 (2026-09-09), `src/profiles/dx7.js`, SHA-256
> `26eebf55…`: `serializeVoice()` writes VCED + ACED, and the comment says *"A plain
> DX7 ignores the unknown 0x05 message."* The tool carries the DX7II supplement; it
> does not translate it.

A sentence such as *"DXcompanion converts DX7II voices to DX7"*, without the
qualifier, is **not** a citation of this page: it is the claim §3.2 refutes. What
the serializer produces is a DX7 voice message followed by its supplement.
That is a file-format observation, not a hardware acceptance test.



This comparison does not rank editors. Keeping both blocks is useful for editing
on a DX7II. Mapping the settings into a DX7 voice is a different task.

## 9. Historical codec experiment

The recorded experiment is not a general guarantee for every stream or current release.
The generic format arithmetic is one 4,104-byte VMEM message plus one 1,128-byte AMEM
message per voice bank. File-specific measurements and source alignment remain internal.



## 10. Beyond the file: what a CC map could carry

This section records a historical reconstruction direction. The tool now implements
static Dexed/OPS7 recipe sheets; [`recipe.md`](recipe.md) defines their current known-only
behaviour and unverified target/host boundaries.

The rest of this page measures what a *file* can carry. This section records the
direction that a file cannot serve, because it is the obvious next question once §3.6
has been understood: if a DX7 voice cannot hold the DX7II's controllers, a software
DX7 does not have to — **one instance per voice can.**

### 10.1 The inversion that makes it work

The DX7II moved into the voice what a DX7 keeps in the global *Function memory*: the
five controller depths and their destinations (`docs/instrument/controllers.md` says
it structurally: *"one set for the whole instrument, against the DX7II's Voice Effect
data, one set per voice"*). A single DX7 instance therefore cannot hold two voices
with different controller ranges — but an instance is an instrument, so an instance
per voice has its own global set, and the per-voice data of the DX7II becomes the
instance setting where a counterpart exists. The table below lists candidate
controls, not one-to-one mappings: three independent depths cannot in general
be reproduced by one shared depth and three switches.

| ACED field, per voice | Dexed / DX7 mkI parameter of the instance |
| --- | --- |
| `mwPitch`, `mwAmp`, `mwEGBias` | `modWheel` (0–99) + `modWheelPitch`, `modWheelAmp`, `modWheelEgBias` |
| `fcPitch`, `fcAmp`, `fcEGBias`, `fcVolume` | `modFoot` + the three destination switches |
| `bcPitch`, `bcAmp`, `bcEGBias`, `bcPitchBias` | `modBreath` + the three switches (the *Pitch Bias* has no counterpart) |
| `atPitch`, `atAmp`, `atEGBias`, `atPitchBias` | `modAftertouch` + the three switches |

Evidence: `source/parameter/DexedApvts.cpp` (branch `master`, read 2026-10-20),
where the group is introduced as *"Modulation parameters (wheel, foot, breath,
aftertouch)"* and each controller is one depth parameter plus three booleans. The
second foot controller and the MIDI controller block have no equivalent and would be
left to the register.

### 10.2 Where a CC is actually needed, and where it cannot help

A CC message does not encode a performance. A host might combine routing,
instance settings and automation to recreate parts of one:

- split point and key range — the host's filter/track routing;
- detune, balance, pan mode — two channels and two instances;
- the pan envelope — an automation curve on a CC, which is the one ACED-adjacent
  thing a DX7 mkI cannot even express as a parameter;
- after touch as a *gesture*: a controller sends channel after touch, and a host can
  translate it to a CC bound to the instance's `modAftertouch` depth (Dexed supports
  user-mapped CCs to parameters: `source/midi/MidiCCHandler.h`, the `midiCCMappings`
  children of the profile).

What a CC cannot do is create a parameter the emulator does not model: fractional
key scaling, the LFO key trigger and single/multi mode, the pitch EG range, unison
detune, the pan envelope as a voice parameter, the 16-note allocation. Those stay in
the register, however the recipe is built — which is the reason the register exists
before the recipe.

### 10.3 It is a reconstruction, not a conversion — and there is a precedent

**[DX7II only]** Single uses A; dual and split use A and B. Their performance
settings are not stored in a DX7 voice. A proposed machine-readable map could
link each source field to a versioned target parameter and, where verified, a
CC. This is not a description of the current text recipe.

This has been built before, for another pair of machines. Difficult Audio publishes
*"Yamaha DX1/DX5 Factory Performances Recreated for Plogue's OPS7 plugin"* — 64
performances, *"with the performance data and modulation settings taken from the
original Performance cartridge"*, in OPS7's native preset format and Logic's
`aupreset`, and the author writes that *"in order to see the original performance
parameters without access to the hardware I had to write a custom tool to extract them
from the bulk sysex data"*. OPS7 carries a **dual-layer** system inherited from the
DX1/DX5, which is the same idea as a DX7II Dual performance at another vintage — the
natural target for a two-voice recipe, more than two Dexed instances. What that
example does not have is a register: it reconstructs, it does not account.

### 10.4 What would make it a test and not a wish

| step | evidence that closes it |
| --- | --- |
| the recipe prints every mapped field | a synthetic performance with a distinct value in each ACED field, and the map read back field by field |
| the two voices are the ones the performance names | the performance's slot numbers and the names in the two engines' banks, compared |
| the recipe is emulator-specific | one map for Dexed (CC binding + instance parameters), one for OPS7 (dual layer), and the differences written down |
| the loss is stated | the register names the fields no target models, and the count per voice |

The first two are file work and belong to this tool. The third is documentation of two
third-party programs, and the fourth is the register this project already knows how to
write.

### 10.5 The chain, end to end

This is the summary the rest of the page exists to support: what happens to one DX7II
all-data dump on its way to a DX7 emulator, by the two available routes.

| | DXcompanion | `dxconvey` |
| --- | --- | --- |
| step 1 | select **DX7** in the Synth selector, then *Library manager → Import `.syx`…* | one command on the dump |
| step 2 | *Export all* writes voices 1–32; the second file needs 33–64 ticked and *Export selected* | two banks, written in one run |
| what the file holds | VMEM and AMEM, 32 slots per serializer call | DX7 voice data with R1 and R2 applied where applicable |
| what the examined Dexed loader reads | leading VMEM, not trailing AMEM | VMEM containing the mapped values |
| performances | never read, never written | read, paired, printed |
| the loss | silent | in the register, voice by voice |
| what it cannot do | state anything about the DX7II half | put the 35 bytes on a DX7 — nobody can |

Both routes use the same voice format, with mapping choices that may change AMS
and the four pitch EG levels.
The comparison does not establish measured sound equivalence or guarantee a difference
for every patch.

## Sources

The table records the October snapshot. The December checks and direct links
are listed at the start of this page.

| source | what it gave | checked |
| --- | --- | --- |
| <https://dxcompanion.uk/> — the manual of the app, §1–15 | what the tool claims and what it admits (Chrome only, the DX7II parameters inaudible in the preview, the DX7II boxes on a plain DX7) | 2026-10-20 |
| <https://dxcompanion.uk/src/profiles/dx7.js> (688 lines; SHA-256 `26eebf55…`) | the two parameter tables, `splitBank()`, `serializeVoice()`, `serializeBank()`, `classify()`, the AMS packing at line 280, the absence of any PMEM/PCED branch | 2026-10-20 |
| <https://dxcompanion.uk/src/profiles/index.js>, `src/version.js`, `src/ui/userLibrary.js` | the profile registry (7 profiles), the version string, the import path of the library manager | 2026-10-20 |
| <https://dxcompanion.uk/CHANGELOG.TXT> (1,376 lines, V1.54.0 → V1.69.1) | the DEXED preview entry (V1.54.0), the AMEM/DX7II work, and the absence of any performance entry | 2026-10-20 |
| <https://www.gearnews.com/browser-best-friend-synth-journal-synths/> | the external review: *"something of a revelation"*, the list of covered instruments (the page carries no publication date in its markup; its asset paths are dated 2026/08) | 2026-10-20 |
| <https://bladesk.github.io/DX7II-Librarian/> and `github.com/bladeSk/DX7II-Librarian` | DX7II librarian with performances, *"Export to file… DX7"* | 2026-10-20 |
| <https://github.com/BobanSpasic/MK2toMK1> | *"Convert DX7II files to DX7 format"*; its settings file is the source of the R2 factors, quoted in `docs/tool/dx7ii-to-dx7-conversion.md` | 2026-10-20 |
| <https://dxconvert.martintarenskeen.nl/> | 70+ input formats, DX7/DX7II output, the tool whose PEG factors R2 compares | 2026-10-20 |
| <https://www.yamaha.com/us/downloads/FM-Converter-User-Guide-English.pdf> | the official list of DX7II parameters the Montage/MODX converter does not carry | 2026-10-20 |
| `github.com/asb2m10/dexed`, `source/core/Cartridge.cpp`, `Cartridge.h`, `source/core/Program.cpp` (branch `master`) | the emulator target of §3.6: `SYSEX_SIZE 4104`, the scan for an end marker at index 4103, the checksum test, the return on the first whole cartridge message, and no DX7II parameter anywhere in `unpackProgram` | 2026-10-20 |
| <https://bipluk.com/> and its DX7 page | *"Yamaha DX7 (and compatible synths like DX7II, TX7, TX81Z)"* — name decoding, not bank conversion | 2026-10-20 |
| `docs/tool/dx7ii-to-dx7-conversion.md` §2–3, `docs/instrument/sysex-files.md` | rules R1 and R2, and the block names and sizes this page uses instead of re-deriving them | in the repository |
| `github.com/asb2m10/dexed`, `source/parameter/DexedApvts.cpp`, `source/midi/MidiCCHandler.h` (branch `master`) | §10: the four controller depths with their three destination switches (*"Modulation parameters (wheel, foot, breath, aftertouch)"*), and the user-mapped CC → parameter mechanism | 2026-10-20 |
| <https://www.difficultaudio.com/sounds> | §10.3: the DX1/DX5 performances recreated for OPS7 — *"with the performance data and modulation settings taken from the original Performance cartridge"*, in OPS7's native preset format, from performance data pulled out of the bulk SysEx by a custom tool | 2026-10-20 |
