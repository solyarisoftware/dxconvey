---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Fourteen separate DX7 settings and controller range/assign reconstruction."
verification: "Local field table, function-message implementation and regression tests reviewed."
limitations: "Real hardware response, including out-of-range values, remains unverified."
---

# The function parameters — the fourteen settings a DX7 keeps beside the voices

Loading a DX7 voice does not restore the mod wheel assignment, pitch bend
range or portamento time. **The DX7 shares these settings across all voices.**
The DX7II stores their counterparts with each voice, so two voices from the
same bank may need different settings when you play them on a DX7.

Neither the 128-byte packed DX7 voice nor the 155-byte edit buffer contains
the fourteen **function parameters** listed in group 2, numbers 64–77:

> Parameter Number 64: MONO/POLY MODE CHANGE 0-1 … 77: AFTERTOUCH ASSIGN 0-7 —
> *DX7 MIDI Data Format Sheet*, section E, *Function Parameters (g=2)*
> **[official, transcribed]**

Six settings cover mono/poly, pitch bend and portamento (64–69). The other
eight are four controller range/assign pairs (70–77). This is a MIDI address
list, not a count of the controls on the DX7's Function Mode pages.

> **If the mod wheel does nothing**, check both its range and its assignment.
> For vibrato, also check the voice's pitch modulation sensitivity. Raising the
> range alone cannot activate an unassigned destination.

**What belongs to another document.** This one deliberately stops where the
neighbouring files start:

| the subject | the document |
| --- | --- |
| the chain a controller walks, and the five destinations | [`controllers.md`](controllers.md) §1-§3 |
| which controller reaches what, and the DX7II's per-voice ranges | [`controllers.md`](controllers.md) §2-§4, [`operators.md`](operators.md) §6.5 |
| the rule that recomposes one DX7II controller into a DX7 range plus a 3-bit assign | [`dx7ii-to-dx7-conversion.md`](../tool/dx7ii-to-dx7-conversion.md) §4.1, [`remapping-decisions.md`](../tool/remapping-decisions.md) (R3) |
| the third parameter space, and why a voice dump cannot hold it | [`dx7-voice-as-pivot.md`](dx7-voice-as-pivot.md) §4.2 |
| the bytes: the VCED record, the supplement, the parameter-change encodings | [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §5-§6 |
| the pitch the master tune moves, and the detune that is not one | [`detune.md`](detune.md) §6 |
| the switches and the sliders a DX7II programs per performance | [`performance-display.md`](../tool/performance-display.md) §6 |

**How the two machines are marked.** **[DX7II only]** means the DX7II FD/D has it
and a DX7 has not; **[DX7 only]** means the opposite — and this is the document
where that tag is needed for the first time, for the glissando switch of §1.
**[both]** is written where a reader has a reason to suspect a difference. The
tags on the evidence are the repository's usual ones: **[official]** Yamaha
documentation, **[source]** another reference, **[verified]** checked against the
real dumps, **[open]** still a hypothesis.

**Where to see the settings.** `dxconvey show portability FILE.syx` reports
transfer issues without exporting files. `dxconvey convert voices FILE.syx`
writes voice files and a text register. The console summary names the register;
it does not print fourteen rows per voice. See §3 for optional SysEx output.

---

## 1. The fourteen, and where each one lives

The numbers are the parameter change numbers of group 2, which is also the order
the DX7's own sheet prints. The range column applies to the DX7. The DX7II
column gives corresponding **hexadecimal parameter change addresses**, not
byte offsets in packed AMEM or an index into a 49-byte ACED payload
(`docs/instrument/dx7ii-sysex-format.md` §6).

| n | parameter | range | a DX7 | a DX7II | machine |
| --- | --- | --- | --- | --- | --- |
| 64 | mono/poly (0 = poly) | 0-1 | function 64 | `0x18 0F` bit 0; bit 1 is unison, not copied to parameter 64 | [both] |
| 65 | pitch bend range | 0-12 semitones | function 65 | supplement: `pitch_bend_range` (`0x18 10`) | [both] |
| 66 | pitch bend step | 0-12 | function 66 | supplement: `pitch_bend_step` (`0x18 11`) | [both] |
| 67 | portamento mode (0 = retain) | 0-1 | function 67 | supplement: `portamento_mode` (`0x18 14`) — same numbering on both instruments | [both] |
| 68 | portamento glissando | 0-1 | function 68 | — the DX7II has a *portamento step* instead, and no glissando switch | **[DX7 only]** |
| 69 | portamento time | 0-99 | function 69 | supplement: `portamento_time` (`0x18 16`) | [both] |
| 70 | mod wheel range | 0-99 | function 70 | supplement: three ranges, `mod_wheel_pitch_mod` / `_ampl_mod` / `_eg_bias` (`0x18 17`-`19`) | [both] |
| 71 | mod wheel assign | 3 bits | function 71 | the three ranges above, one per destination | [both] |
| 72 | foot controller 1 range | 0-99 | function 72 | supplement: four ranges (`0x18 1A`-`1D`) | [both] |
| 73 | foot controller 1 assign | 3 bits | function 73 | as above | [both] |
| 74 | breath controller range | 0-99 | function 74 | supplement: four ranges (`0x18 1E`-`21`) | [both] |
| 75 | breath controller assign | 3 bits | function 75 | as above | [both] |
| 76 | after touch range | 0-99 | function 76 | supplement: four ranges (`0x18 22`-`25`) | [both] |
| 77 | after touch assign | 3 bits | function 77 | as above | [both] |

Four things about that table.

* **The two machines answer the same question in two shapes.** A DX7 has one
  range per controller and three bits that say which destinations it drives; a
  DX7II has one range *per destination*, so the same controller can be a strong
  vibrato and a weak tremolo at once. That asymmetry is the whole of rule R3, and
  [`controllers.md`](controllers.md) §4 has the four range/assign pairs (eight parameters) it recomposes.
* **The glissando is the one setting that goes the other way [DX7 only]**. On a
  DX7, `portamento glissando` forces the glide to move in semitone steps; a DX7II
  does the same job with `portamento step` (`0x18 15`, 0-12), a setting the DX7
  does not have. A conversion writes 0 for the glissando and says so, because the
  DX7II's step has no destination in the fourteen.
* **Two controllers of a DX7II are not in the list at all [DX7II only]**: foot
  controller 2 (`0x18 40`-`43`) and the MIDI in controller (`0x18 44`-`47`). A DX7
  has four controllers and no foot controller 2, so their ranges have nowhere to
  go — the register names them as not carried over rather than dropping them in
  silence.
* **[DX7II only] the `pitch_bend_mode`** (`0x18 12`) and the two extra
  destinations (`volume`, and `pitch bias` for the breath and the after touch) are
  DX7II additions with no DX7 field; the conversion reports them, it cannot carry
  them.

## 2. A third space: what a file can and cannot hold

DX7 function messages are separate from its 128-byte voice record. Their DX7II
counterparts largely live per voice in AMEM/ACED
([`dx7-voice-as-pivot.md`](dx7-voice-as-pivot.md) §4.2 does the arithmetic of the
155 bytes and shows the record is exactly full). On a DX7 they are transmitted as
parameter change messages — one `F0 43 1n 08 pp dd F7` per parameter — and their
life is the instrument's:

> Function parameters are memorized and maintained even when power to the DX is
> cut off. Unlike voice data, however, function parameters cannot be saved in
> internal or external memory. — *DX7 Operating Manual*, *Function Mode*
> **[official]**

Three consequences, and they are why this document exists:

* **a DX7 voice dump cannot say what an instrument will do with it.** A bank of
  32 voices cannot tell you whether the DX7's mod wheel introduces vibrato.
  Programmed vibrato can still sound with the wheel unassigned. On a DX7II,
  look for the per-voice ranges in the matching supplement;
* **a DX7II bank cannot hold the instrument's own set-up.** The system set-up
  (112 payload bytes: the 10-byte `LM  8973S_` identifier plus 102 data bytes) is a record of
  its own, which an assembled dump can include. **Master tune belongs there,
  not in the fourteen**: the DX7's function *mode* has a
  master tune screen, but the parameter change sheet gives it no number, and a
  DX7II keeps it with the instrument rather than with the voice;
* **the boundary of the fourteen is a Yamaha document, not a hardware one.** What
  a firmware does with a message the sheet does not list is not something these
  files can show.

## 3. What a conversion does with them

`--function-params` controls how `convert` exports the proposed DX7 settings:

| mode | result |
| --- | --- |
| `register` (default) | The text register summarises settings, highlighting departures from defaults rather than listing every number. |
| `sysex` | Keeps the register and **also** writes a separate parameter change file. Each settings block contains 14 seven-byte messages (98 bytes). |
| `off` | Omits the shared settings sections and parameter change files. Per-voice transfer findings remain. |

`convert` writes files; it does not send MIDI. Select the block for the voice
you intend to play. Sending successive blocks changes the same instrument-wide
settings, not a series of voice slots. Voices can share a block. Without a
supplement the proposed values come from the tool's DX7II defaults, not from
a reading of the source instrument.

**R3** reconstructs the four range/assign pairs (70–77). The range is the
largest of the destinations the DX7 knows, and the assign is a bit per
destination that was above zero: pitch modulation = 1, amplitude modulation = 2,
EG bias = 4. A weaker active destination therefore inherits the strongest
range; preserving the assignment does not preserve the balance. The contract, the example (pitch mod 51,
amplitude mod 45, EG bias 61 → range **61**, assign **7**) and the reason the
largest is taken instead of the sum are in
[`convert-requirements.md`](../tool/convert-requirements.md) §4 and
[`remapping-decisions.md`](../tool/remapping-decisions.md).

One of the fourteen is neither copied nor recomposed, and the register says so:
parameter 68 is written as **0** (the DX7's own default, since a DX7II has no
glissando switch). Parameter 67 is copied: both instruments number 0 = retain,
1 = follow (see [`controllers.md`](controllers.md) for the sources).

**An out-of-range numeric result is reported, not clipped.** For example, a
seven-bit controller field can hold 100–127 although the documented maximum
is 99. If R3 selects 110, the register flags it and the optional message
retains 110. DX7 acceptance is unknown. This is different from an undefined
mode mapping: `function_parameters()` rejects an expanded mono/poly–unison
byte outside 0–3 or a portamento mode outside 0–1 rather than inventing a mode.

## 4. What a corpus of patches does with it

The counts of the patches a lab may hold — which controllers its voices program,
and how many of them would ask a DX7 for a range it can hold — are kept beside the
corpus they describe, not in this document, which is about the instrument.

## 5. What is not verified

1. **DX7II parameter addressing.** The addresses in §1 follow the Tonmeister
   transcription. They do not establish which messages a physical unit accepts.
2. **Master tune's home on a DX7II.** That it is not in the voice is verified (no
   supplement field and no ACED address carries it); *which* byte of the 112-byte
   system set-up holds it is **[open]**. `show system` decodes the first twenty
   settings, but not master tune's location in the remaining bytes.
3. **What a DX7 does with a parameter change it cannot hold.** The sheet lists
   fourteen; a message for another number is outside this document.
4. **The `pitch_bend_mode` range.** The DX7II's supplement field is two bits (0-3)
   and the manual names four values, while the parameter change sheet prints
   `0x18 12` as 0-2 (`controllers.md` §7, §15 keeps the question).
5. **A DX7's reaction to the recomposed ranges.** The recomposition of R3 is this
   repository's reading, not a measurement on hardware: it is the same `[open]` as
   `controllers.md` §15, point 1.

---

## 6. Sources

**Yamaha**

* **DX7 MIDI Data Format Sheet**, section E, *Function Parameters (g=2)*
  **[official, transcribed]** — the table of §1: the fourteen numbers with their
  names and ranges, and section C for the parameter change message
  (`F0 43 1n gg pp dd F7`, where `g = 2` gives the group byte `08`).
  [abdn copy](https://homepages.abdn.ac.uk/d.j.benson/pages/dx7/sysex-format.txt),
  [Dexed copy](https://github.com/asb2m10/dexed/blob/master/doc/sysex-format.txt).
* **DX7 Operating Manual**, *Function Mode* **[official]**: the same settings on
  the panel, the sentence *"Function parameters are memorized and maintained even
  when power to the DX is cut off … they cannot be saved in internal or external
  memory"*, and the controllers' `RANGE`/`ASSIGN` pages.
  Transcription:
  [chipple.net, Function Mode](https://www.chipple.net/dx7/english/function.mode.html).
* **DX7II FD/D Owner's Manual**, *Voice Effect data* (printed p. 53)
  **[official]**: *"Function data has been replaced by Voice Effect data … each
  Voice can have its own Controller settings"* — the sentence that makes a DX7II
  bank 32 answers instead of one.
  [page 53](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=58).
* **DX7II MIDI System Exclusive information** **[transcription]**: the ACED
  addresses of §1 — `0x18 0F` mono/poly and unison, `0x18 10`-`12` pitch bend,
  `0x18 13` random pitch, `0x18 14`-`16` portamento, `0x18 17`-`19` mod wheel,
  `0x18 1A`-`1D` foot controller 1, `0x18 1E`-`21` breath, `0x18 22`-`25` after
  touch, `0x18 26` pitch EG rate scaling, `0x18 40`-`47` foot controller 2 and the
  MIDI in controller, `0x18 48`/`0x18 49` unison detune and `FCCS1`.
  [tonmeister](http://www.tonmeister.ca/personal/geoff/emusic/dx7iisysex.html).
* **DX7 & DX9 Service Manual** and **DX7 Technical Analysis** **[source]**: the
  instrument-wide function memory, the battery-backed RAM it lives in and what the
  machine does with it at power-up — summarised in [`hardware.md`](hardware.md) §6.

**Implementations**

* **`dxconvey/dx7.py`** **[verified]**: `FUNCTION_CONTROLLERS` (the four pairs,
  numbers 70-77), `function_parameters()` (the fourteen, with the inversion of 67
  and the zero of 68), `function_parameter_messages()` (the `08 pp dd` stream) and
  `DX7_PORTAMENTO_MODES`; `tests/test_dx7.py` pins the count, the rule of R3 and
  the message encoding (`F0 43 1n 08 pp dd F7`).
* **DXConvert** and **MK2toMK1** **[tool, primary evidence]**: the two
  conversions whose reading of these settings this repository cross-checks —
  `DXconvert/dx7.py` (`amem2aced`) and `units/untDX7IISupplement.pas`. Their
  limits are named in [`peg-tables.md`](../tool/peg-tables.md).

**This repository**

* `controllers.md` §4 (the four range/assign pairs, the recomposition, and what survives a
  power cycle), `dx7-voice-as-pivot.md` §4.2 (the third space and the arithmetic
  of the 155 bytes), `dx7ii-sysex-format.md` §1 and §6 (the blocks and the
  supplement), `convert-requirements.md` §4 (rule R3, frozen),
  `remapping-decisions.md` (the decision register), `docs/tool/cli.md` (the
  `--function-params` option, regenerated from the parser).
