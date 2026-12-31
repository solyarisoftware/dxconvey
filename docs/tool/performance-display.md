---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Performance fields, sheet composition and generated figures."
verification: "Local performance renderer, synthetic fixtures and cited format references."
limitations: "File presence varies by dump; software-target reconstruction needs separate checks."
---

# Reading a DX7II performance sheet

**[DX7II only]** A performance assigns one or two voices to the keyboard.
Start with `dxconvey show performance FILE` to find the performance slot.
Then use `dxconvey show performance FILE --slot N --sheet` to see which keys
play each voice and how the controls are assigned. Replace `FILE` with the dump
path and `N` with the performance slot, not a voice slot.

A DX7 has no performance memory. The sheet helps you plan a setup; it does not
create a loadable DX7 performance or verify that another instrument sounds the same.

| Mode | What plays |
| --- | --- |
| `single` | Voice A across the keyboard; Voice B is stored but silent |
| `dual` | Voice A and Voice B together across the keyboard |
| `split` | Voice A below the split point; Voice B from the split point upward |

The technical reference below specifies what the `performance` sheet shows,
how its figures are drawn, and what is stored in the file but not displayed. It
complements [`dx7ii-sysex-format.md`](../instrument/dx7ii-sysex-format.md) §8,
which owns the byte map of the 51-byte record, and the instrument references for
panning, envelopes, polyphony and micro tuning.



## 1. What a performance is made of

The DX7II gives every kind of data an acronym, and those names turn up in every
editor and librarian, so they are worth stating once. This is the family, what
each record can represent, and which part of the display owns it. Presence depends on
the actual dump; a performance record alone does not establish any parallel block:

| Block | What it represents | Display |
| --- | --- | --- |
| **PMEM** | 32 packed performance records, 51 B each | performance inventories and sheets |
| **PCED** | One performance edit-buffer record | listed without an invented memory slot; a sheet requires linked voices |
| **VMEM** | 32 packed voice records, 128 B each | voice list and `show voice FILE --sheet` |
| **VCED** | One unpacked voice | individual voice inspection |
| **AMEM** | 32 packed supplement records, 35 B each | responses and `show portability FILE` |
| **ACED** | 49-byte expanded ACED edit buffer; physical-device acceptance is not claimed | supplement-derived settings when readable |
| **Micro tuning** | Separate user-tuning data, if present | decoded record report; performance selection alone is not tuning-data presence |
| **FKS** | Separate fractional-scaling curves | performance-sheet curves when associated data is present |
| **SYS** | System set-up | `show system` and instrument data in `show all` |

The addressing rules the display has to respect, all of them from PMEM:

* a performance names **two voice slots, 1-64**, over the two voice banks of the
  All-Data dump (the DX7II calls them `1~32` and `33~64` — the label of the
  **`1~32/33~64` button** on the panel; *A* and *B* on that instrument are
  **Voice A** and **Voice B** of a dual/split performance, not banks) — the sheet
  prints the global slot, the voice bank the slot belongs to is implicit;
* single mode plays A only; its stored B reference is retained as inactive;
* a bank has 32 performance slots. Edit-buffer PCED has no memory slot; do not
  confuse a bank-relative slot with the file position of a standalone record.

## 2. What a sheet *is*

The sheet combines stored settings, inferred sound labels and simulated timing.
Read these as different kinds of evidence:

1. **The effective state, not the raw record.** Each line says what the instrument
   does, not which byte holds what: in `single` mode `settings` prints one note
   shift, not two. Only `dual` shows detune in `settings`. A nonzero dual
   detune in another mode appears under `stored` (§6.2); in a split it is called
   unresolved, and the list marks it `?`. The sheet also shows
   stored balance, total volume and foot-switch settings, including defaults.
   A displayed assignment does not establish that its target is active.
   Tuning, polyphony and key zones remain explicit even at their defaults.
2. **76 columns and one left margin.** Automated renderer tests reject any line
   longer than 76 columns. Fields begin at column 0 and
   figures align with their values.
3. **One fact per line.** The typographic heading identifies the performance;
   `LAYOUT` states only its stored structural mode; `SOUND` names the taxonomy
   tag and confidence of each sounding voice (`SOUND A`/`SOUND B` when both
   sound), and `BEHAVIOUR` gives one phrase per layer. The voice lines identify
   the referenced slots and voices.
4. **Check the linked voices.** A performance record stores references, not
   the voices themselves. The list can show settings without the voices. The
   sheet needs A in every mode and B in `dual` and `split`. The CLI skips
   incomplete sheets and identifies missing parts and slots on stderr. Other
   selected sheets still print. If none can be shown, the command exits with 1.
5. **A figure appears only when it moves.** The pan EG that stays at 50/50/50/50
   prints the `flat` line, not a flat picture; the tuning figure only exists when
   an intonation is actually in effect — the table is not equal temperament *and*
   the switch is on, because with the switch off the instrument is at equal
   temperament whatever the table says (DX7II FD/D Owner's Manual, p. 40). No decorative rows: redundant rows are not drawn. The black-key row went first, and
   the earlier renderer included a **ruler** of white keys too, whose `│` ticks sat exactly under
   the octave labels that remain — two rows saying the same columns.

## 3. The heading and structure

The heading identifies the performance. `LAYOUT` reports the stored mode.
`SOUND` and `BEHAVIOUR` are experimental interpretations of the linked voices;
the classification can also use the voice name. See the [sound description
guide](sound-description.md). The following is a schematic excerpt, not CLI output:

```text
PERFORMANCE 1 · Example
LAYOUT     dual · Voice A and Voice B together across the keyboard
SOUND A    pluck · plausible
SOUND B    mallet · certain
BEHAVIOUR  A: instant hit, harmonic, bright, two layers
           B: decays, long tail, inharmonic, rich, no velocity
voice A     1 Example A · algorithm 1
```

The heading is not a simulation of the panel LCD or LED modules. Performance-level
settings follow below; voice references and key-zone behaviour are stated in their
own fields.

## 4. The three modes

| byte 0 | mode | what sounds |
| --- | --- | --- |
| 0 | **SINGLE** | voice A only; voice B may still be programmed and is silent |
| 1 | **DUAL** | voice A *and* voice B on every key, with detune and balance |
| 2 | **SPLIT** | voice A below the split point, voice B from it up |





## 5. The keyboard strip

Read the band labels as well as the number of rows: `single` and `dual` both
use one band.

| mode | rows |
| --- | --- |
| `single` | the octave labels, then one band called `A` |
| `dual` | the octave labels, then one band called `A+B` |
| `split` | the octave labels, then two bands, `A` and `B`, with a step at the split point and a `│` through both, then `▲ split at <note>` |

The categorical strip aligns B beneath the split point, not at the left edge.
See the command-generated keyboard example in [`figures.md`](figures.md).

What the strip used to be, and why it changed: one row of four glyphs — `█` voice A
only, `▒` voice B only, `▓` both voices, `·` nobody — which needed a legend line the
sheet never printed, and which made `single` and `dual` two shades of the same full
row. `·` was never reached: a performance gives every key an owner. The band's name
says the same thing in the place where the reader looks, and the drawing is one glyph.

The strip is derived from `layer_mode` plus the split point, and it says nothing the
`LAYOUT` line does not say in words — it is what makes the three modes recognisable at
a glance.

Normally the strip spans MIDI notes 36–96, one column per semitone. The tool
calls this C2–C7 (MIDI 60 = C4); the DX7II service manual calls it C1–C6.
For a split outside that span the strip shifts to centre the split key where
possible, staying within MIDI 0–127. The `keys` caption gives the displayed
range. Near the right edge the label moves to the left of `▲`; the pointer
stays under the split key.

## 6. The 51 bytes, field by field

### 6.1 Where each byte is printed

| Off | Field | Line | Rule |
| --- | --- | --- | --- |
| 0 | layer mode | `LAYOUT` | mode plus the key arrangement of voice A/B |
| — | tag (derived, not a byte) | `SOUND`, `SOUND A`, `SOUND B` | the taxonomy tag and its confidence, from the voice bytes: [`sound-taxonomy.md`](sound-taxonomy.md) §2 and §5; `single` prints one bare `SOUND` line |
| 1 | voice A | `voice A` | global slot number and voice name |
| 2 | voice B | `voice B` | global slot number and voice name; `not used` in `single` |
| 3 | micro tuning table | `tuning` | always, equal temperament stated |
| 4 | micro tuning key | `tuning` | only when the table is not 0 |
| 5 | micro tuning switch | `tuning` | `voice A + voice B`, `voice A`, `voice B`; at 0 the line says `off (equal temperament in effect)` — the table is stored, the instrument is not tuned |
| 6 | dual detune | `settings` / `stored` | always in dual; only as an inactive nonzero value in single or split |
| 7 | split point | `settings`, `▲` | only in split |
| 8 | EG forced damping | `switches` | both states are named |
| 9 | sustain foot switch | `switches` | `A+B`, `A`, `B`, `none`; the complete sheet retains defaults |
| 10 | foot switch assign | `switches` | decoded sustain / portamento / key hold / soft, with stored target in the complete sheet |
| 11 | foot switch | `foot switch` / `switches` | as above |
| 12 | soft pedal range | `switches` | stored value 0-7, including 0 |
| 13 | note shift A | `settings` | applicable stored shift, including zero in the complete sheet |
| 14 | note shift B | `settings` | applicable shifts in dual/split, including zero; B is inactive in single |
| 15 | volume balance | `settings` | stored `balance +n` (-50..+50), including 0 |
| 16 | total volume | `volume` | stored 0-99, including defaults in the complete sheet |
| 17 | continuous slider 1 | `volume` / `sliders` | 0-105: **0 = No effect**, 1-84 = an operator parameter, 85-105 = a whole-voice parameter (§6.3) |
| 18 | continuous slider 2 | `volume` / `sliders` | as above |
| 19 | continuous slider assign | `volume` / `sliders` | nibble 0-15 = which voice each slider moves: b0 CS1A, b1 CS1B, b2 CS2A, b3 CS2B |
| 20 | pan mode | `pan` | `mix` / `on-on` / `on-off` / `off-on` + what it does here |
| 21 | pan control range | `pan` | `control <source> range n`, or `control off` |
| 22 | pan control assign | `pan` | decoded; inert while the range is 0 |
| 23-26 | pan EG rates | `pan EG` / `level EG` | active: figure when it moves, one line when flat; single with pan modes 1-3: inactive notice, stored values in the sheet |
| 27-30 | pan EG levels | `pan EG` / `level EG` | as above |
| 31-50 | name | the typographic heading, `PERFORMANCE n · name` | 20 ASCII characters |

And the two lines that are not a byte: `keys` (the range and the rule of the strip,
§5) and `algorithms` (what the diagrams that follow draw, §7.3).

### 6.2 The `stored` line

`stored` lists selected inactive settings: nonzero detune in single, a split
point other than MIDI 60 outside split, and a nonzero pan source when its range
is zero. In single it can also flag a nonzero B shift or B routing for tuning
or sliders. The separate `voice B` line says `not used` and may identify the
silent voice. A nonzero detune in a split is listed there too, but not as inactive: the
Owner's Manual offers the setting in Dual only (p. 30) and says it acts in Dual
and Split (p. 32). The register and `recipe` say the same. The following illustrates the layout:

```text
settings   <active settings for this mode>
stored     inactive here: <non-default stored value>
```

### 6.3 The two continuous sliders (bytes 17, 18, 19)

The DX7II has two sliders next to the volume slider, **CS1** and **CS2**. In
performance mode each one is *assigned*, and the assignment is two different
things: **which** of the 105 FM voice parameters it moves (bytes 17 and 18) and
**which voices** it moves them on (byte 19: b0 = CS1 on voice A, b1 = CS1 on
voice B, b2 = CS2 on A, b3 = CS2 on B).

So `CS1 67 · CS2 68 · CS assign 7` is not three numbers to guess at. It says:
*slider 1 detunes OP6, slider 2 detunes OP5, the first on both voices and the
second on voice A only.*

The 105 parameters are the list printed in the manual, *FM Parameters Assignable
to CS1 and CS2* (p. 39, *"There are a total of 105 different possibilities"*):
**14 parameter types for each of the six operators (84) plus 21 whole-voice
parameters**. The manual prints each parameter once with the operator range
under it (`OP6 … ↕ … OP1`), exactly the way it compresses the four Pitch EG
levels into `Level 4 ↕ Level 1`, so the code order follows the printed order:

| code | what | order inside the group |
| --- | --- | --- |
| 0 | **No effect** | — (the init value: the DX7II factory performance stores `0 / 0`) |
| 1-84 | the 14 operator parameters, **parameter first, operator inside** | OP6, OP5, OP4, OP3, OP2, OP1 |
| 85-105 | the 21 whole-voice parameters, in the order printed | Portamento time · Pitch EG Level 4-1 · Pitch EG Rate 4-1 · LFO AMD, PMD, PMS, Delay, Speed, Wave · Feedback level · Algorithm · Dual detune · PAN select · Output balance (A/B) · Total volume |

The 14 operator parameters: Total level, AMP MOD SENS, Key velocity, EG Level 4,
EG Level 3, EG Level 2, EG Level 1, EG Rate 4, EG Rate 3, EG Rate 2, EG Rate 1,
OSC detune, Frequency fine, Frequency coarse. **14 × 6 + 21 = 105**, and with
*No effect* the code set is exactly the byte range the MIDI appendix of the same
generation gives for these two parameters — DX7s Owner's Manual, *5-3
Performance Parameter*: `0 - 105 (NO EFC)`, where the parenthesis is the
initialisation value.

The decoded line names each slider's assigned parameter, its code, and the voice
or voices it affects. This is more useful than the raw code alone, while retaining
the number so it can be checked against the manual.

**How it is printed** (the numbers stay, so the byte can still be checked):

```text
volume     total <value>
sliders    CS1 <parameter> (<code>) on <voice or voices>
           CS2 <parameter> (<code>) on <voice or voices>
```

In `single` mode, B routing is inactive. A slider routed to A or A+B reads
`on A`; one routed only to B reads `on no voice`. The `stored` line flags
B routing (§6.2). With both codes and the routing mask at zero, the sheet
says `neither slider is assigned`.
The parameter order follows the Yamaha manual's list. A hardware check is still
needed to verify the full assignment order against a DX7II.

**Transfer evidence.** **[DX7II only]** CS1/CS2 performance assignments do not travel
inside an exported DX7 voice. `convert performances` and the full `recipe` sheet use
the same decoded assignment data to name the stored parameter and code, stored A/B
routing and mode-active voices. In single, stored B assignments are explicitly inactive,
not audible losses. Code 0 means no programmed effect; an unassigned parameter is stored
but inactive; an unknown code or unknown assignment bits remain unknown, not guessed.
Defaults with no assignment or effect add no loss entry.

A known, active assignment is described as **not recreated by the voice export**.
Its host mapping remains **unverified**: the tool does not invent a MIDI CC or claim that
Dexed/OPS7 cannot implement it. The recipe shows this source/transfer context separately
from confirmed unsupported-target settings and does not add it to the target loss count.
The conversion evidence remains visible with `--function-params off`; the option controls
the function-settings table/file, not slider reporting. No target customisation or
virtual-instrument trial is performed by this offline check.

The transfer register is read in layers: first `CS1 changes … on voice A` (and CS2),
then a shared explanation that loading the voice does not restore these controls and
that software setup has not yet been verified. Stored inactive B assignments follow in
plain sentences. The final `source` row retains raw codes and stored routing for technical
checking; those numbers do not interrupt the musician's first reading. Unknown parameters
or routing are stated as unknown rather than presented as a playable effect.

**Tuning uses the same active-part distinction.** **[DX7II only]** A stored B tuning
switch in single is inactive. Tuning labels and figures do not attribute it to a sounding
voice B. For user tunings, a claim that the scale is in the file requires a valid matching
memory block; unrelated edit-buffer/cartridge/other-memory data is not sufficient. These
are source-identity checks, not validation of tuning values or a target reconstruction.

## 7. The figures

Every figure is text, indented to the column where the values of the fields start
(after 11 spaces), drawn inside the same 76 columns, and it appears
automatically — no flag selects it. A figure that has a heading of its own — the
`keys` line, the `pan EG` line, the `algorithms` line — prints it at the margin
like any other field, and what follows is its plot.

### 7.1 The pan EG

| pan mode | figure | axes |
| --- | --- | --- |
| 0 (`mix`) | position, `B 99` at the top, `A 0` at the bottom | time across, output position down |
| 1-3 (`on-on` …) | level, `99` to `0` | time across, level down |
| any, flat | the `flat` line | — |

A stage lasts as long as its distance divided by the speed of its rate — the same
table the operator-envelope software model uses, not `99 - rate`. This is a
report illustration; the pan hardware's timing law is not established here. The key-up is the `┴` on the
axis with its instant under it. If the EG reaches sustain earlier, that level is
held until the same key-up as voice A. In single mode, pan modes 1-3 are inactive:
the sheet states this instead of drawing, and retains stored levels and
rates under that notice. Mode 0 can still draw in single mode.
The release starts from wherever the level is
when the report model places key-up; this timing law is not a hardware measurement.
The end time is at the right of
the same row. In mode 0 the figure is the sound crossing from output A to output B;
in modes 1-3 the same four numbers are the level of the selected voices
(`docs/instrument/panning.md`).


### 7.2 The micro tuning cents

Twelve diverging columns, one per pitch class: negative values below zero,
positive values above, with integer cents beneath the notes and an adaptive scale.
The theoretical values are Yamaha's published TX802 table; unpublished presets
are named as such rather than drawn from invented values.


### 7.3 The envelope table and the algorithm diagram

For the six operators, their levels, rates and envelope settings, use
`dxconvey show voice FILE --slot N --sheet` with the linked **voice** slot.
The performance sheet shows carrier timing and algorithm diagrams, not the
voice's parameter table. Fractional scaling panels can follow the diagrams (§8).

The `algorithms` line identifies the algorithms used by Voice A and Voice B and, when they match,
reports how many voice bytes differ. Diagrams are side by side when they fit
within the sheet width; otherwise they stack. Every diagram is labelled A, B or
A+B for a shared algorithm; names and algorithm numbers accompany the labels when
there is room, without widening or shifting the drawings. Side-by-side diagrams are aligned **at the bottom**, with
their `OUTPUT` lines on one row. The output is the one point the two diagrams
have in common; their operator structures remain distinct.

### 7.4 Carrier timing timelines

The performance sheet draws one horizontal interval per carrier, grouped by A/B,
with a shared time scale from note-on. The note and `simulated note-off at` time are
stated once per group. That time is a demonstration convention: release the key one
second after the slowest carrier reaches sustain. It is not stored in the patch and
is not a recommended playing duration. The renderer uses C4 for single and dual,
and fixed examples C3 for A and C5 for B in split. These notes are not selected
from the split point and may fall outside the corresponding zone. Each layer has
its own simulated note-off. The drawings are time intervals, **not amplitude curves**:

- `↑` marks note-on at time zero; `↓` marks note-off (key-up);
- `─` is time with the key held, `╌` is release;
- `┤` marks the instant after which the trace remains at the silence floor;
- `∞` means the carrier does not reach silence, not a measured ending;
- the exact model time from note-on is printed on the right, in seconds or
  milliseconds for subsecond endings. Positions are rounded to the nearest cell.

A carrier already silent at key-up ends at the time derived from its trace,
which may be much earlier; it is not extended artificially to the key-up.
A carrier silent throughout has its endpoint at zero. When an ending rounds to the
note-on cell, the row keeps `↑` and the time caption adds `silence`. A note-off
that collides with note-on or the ending is retained in the caption with its exact
model time, rather than shifting an event to another cell. Captions wrap within the
sheet width. The silence floor is the
existing envelope model's floor, not a claim of measured acoustic silence.
Voice-sheet timing tables follow the same convention and remain
unchanged. The key-up is still the sheet's modelling convention, not a stored
performance parameter or a suggested musical note duration.

The pan EG's key-up caption is always shown. When it would collide with the
ending time, it occupies a second caption row rather than being dropped.

## 8. Fractional key scaling (FKS)

**What the instrument has.** Fractional key scaling is the DX7II's fine-grained
per-operator *level* scaling across the keyboard: instead of the DX7's break
point plus two curves, each operator gets its own level map over the keyboard,
which changes timbre (on a modulator) or loudness (on a carrier) by register. It
is not a pitch or a ratio parameter. The manual's chapter is *Fractional Scaling*
(pp. 54-59 of the DX7II FD/D Owner's Manual: *Fractional Scaling*, *Fractional
Scaling and Level Scaling*, *Fractional Scaling Editing and Storage*), and the
instrument keeps it in a memory of its own. The manual's own wording, as quoted
by users who hit the limit: *"Fractional scalings cannot be stored in the internal
memory. Make sure that a FKS-Y formatted cartridge is inserted"* — the manual's
sections are *Fractional Scaling Editing and Storage* and *Fractional Scaling
Memory*, and the instrument keeps FKS on an FKS-formatted cartridge.

**What a dump contains.** The per-operator **flag** is stored in AMEM byte 0:
one bit per operator, bit 5 = OP1 … bit 0 = OP6, 0 = normal, 1 = fractional
(`dxconvey/dx7.py`, `AMEM_FIELDS`). The curve is separate FKS data, carried in
its own SysEx message; a DX7II dump can contain that block as well.

**What the data is, byte for byte.** The layout is in the DX7s Owner's Manual,
MIDI DATA FORMAT *5-8 Fractional Key Level Scaling Parameter* — the same record
this instrument writes. One scaling is **246 bytes, one voice**:

| byte | what | range |
| --- | --- | --- |
| 0 | OP6 offset (`OFS`) | −127…+127 |
| 1-40 | OP6 levels, one per group of three keys, low to high | 0-255 |
| 41 | OP5 offset | −127…+127 |
| 42-81 | OP5 levels | 0-255 |
| 82 | OP4 offset | −127…+127 |
| 83-122 | OP4 levels | 0-255 |
| 123 | OP3 offset | −127…+127 |
| 124-163 | OP3 levels | 0-255 |
| 164 | OP2 offset | −127…+127 |
| 165-204 | OP2 levels | 0-255 |
| 205 | OP1 offset | −127…+127 |
| 206-245 | OP1 levels | 0-255 |

So 6 × (1 + 40) = 246, the offsets are the numbers the manual prints as the head
of each operator column (0, 41, 82, 123, 164, 205), and the resolution is the one
the chapter states: *"The level can be set independently in groups of three notes,
over the entire range of the keyboard. … the resolution of the level settings has
been expanded from 0 ~ 99 to 0 ~ 255"*. The universal message carries **two**
scalings: 502 declared bytes − 10 of the `LM` signature = 492 = 2 × 246, which
is what the edit buffer holds — the two voices of the performance being played.
A cartridge holds 64 of them (*"up to 64 Fractional Scalings, which are tied to
the 64 Voices in the DX's Internal Memory"*), so there the slot picks the record;
what that message declares is still **open** (a 64-record dump would be 15,754
bytes, and our parser, which has MK2toMK1's 502 for both signatures, flags it).

**What the offset does** (closed on 2026-10-20).  The offset is added to the
level of **every** key group of that operator, and the result stops at 255: the
effective level is `clamp(level + OFS, 0, 255)`.  It is a shift of the whole
curve, not of one group, and it is how an operator is made brighter or darker
without redrawing the curve.  Yamaha's own words, from the booklet the instrument
shipped with: *"Use the offset to brighten or darken the overall scaling once you
have set the curve. When a keygroup has reached its maximum level (255) a positive
offset won't make any change. … the keygroup at C1 is set to a value of 250 and
the offset of +10 already brings it up to its full level. Now try the same thing
while you play C6. You will immediately hear a big difference in the brightness
of C6 because you are changing the level of its keygroup from 200 to 255 as you
increase the offset"* (*Programming Fractional Scalings*, p. 25).  The sum and the
ceiling are quoted; the **floor at 0 is inferred** — the booklet says *"brighter
or darker"* and a level cannot be negative — and it is marked as inferred wherever
a figure depends on it.

Two notes on the manual's own text: its first and last group labels (**C-2** and
**G8**) cannot both be right for 40 groups of three keys, and the first is the one
that agrees with the instrument's note naming — the same manual calls the 61-key
keyboard *"C1~C6"*, which is MIDI 36..96, so its **C-2 is MIDI 0** and group 13 is
MIDI 36, the lowest key. The groups therefore tile the keyboard from the bottom,
which is what the figure's octave ticks rely on.

**Where the flag shows.** `show portability FILE` explains the supplement settings
voice by voice: what stays unchanged, what changes and what the DX7 voice file
cannot carry. Musical explanations precede parameter values. `show all FILE`
is the inventory, not a second transfer report.



A performance sheet describes its own settings and the relation between its
voices; it does not append the parameter tables of those voices. The voice sheet
has a `key scaling` note naming the affected operators, independently of the transfer assessment.



That note is the whole feature until an FKS dump turns up: when the bundle has
the data, the last line says so instead — `(the curve is drawn below)`, or
`(this dump carries fractional scaling data, not tied to a slot)` for a two-record
edit buffer seen from a `voice` sheet, which cannot know whether the voice is
A or B.

**The figure.** One braille panel per operator, over **the 61 keys the instrument
plays** (C2..C7, group 13 to 33) — the same axis as the keyboard strip, which is why
the split can be drawn through the rule under every panel. Panels share a vertical
scale; its numbers appear on the left panel of each row, not duplicated on the right, and the level 0 sits one dot off the bottom edge, so silence is a
line on the axis and not the edge of the drawing. The head of a panel carries the
operator, its offset (`▴12`, `▾20`) and `normal` when that operator keeps the DX7
level scaling — its curve is in the file and is not in use.

In a performance sheet the same panel carries **both voices**, one curve each, named
`A` and `B` where they end: the crossing is the reason a performance is looked at
(the figure requirements in `docs/tool/figures-requirements.md`). `A=B` says when the two are identical,
`normal A` / `normal B` when the flag differs between the voices, and `--per-voice` puts
the panels back one per voice. A record that scales nothing is stated in one line, like
a flat pan EG.
Schematic output, using constructed demonstration data; the levels illustrate the
renderer and are not a captured performance:

<!-- figure: python3 tools/fks-demo.py -->
```text
fks        61 keys, C2 to C7 · the fractional key scaling of each operator
           over the same keys, 0-255 · the rule under a panel is 0, the top
           of it is 255 · the level is the stored one after the offset,
           which cannot go past 255 · ▴▾ = the offset · normal keeps the DX7
           level scaling
  OP6                                      OP5
255 ┤                                     │
    │⠒⢆                                   │                              ⢀⠖⠒
    │ ⠈⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠙⣄⣀⣀⣀⣀⣀⣀⣀⣀⡀              │          ⣀⣀⣀⣀⣀⣀⣀⣀⣀⡜⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉
    │                      ⠘⠤⠤⠤⠤⠤⠤⠤⠤⠤⢄    │⠤⠤⠤⠤⠤⠤⠤⠤⠤⠜
    │                                ⠈    │
  0 ┤                                     │
    └┬─────┬──────┬─────┬──────┬─────┬    └┬─────┬──────┬─────┬──────┬─────┬
     C2   C3     C4    C5     C6    C7
  OP4 ▾20                                  OP3
255 ┤                                     │
    │                                     │
    │                                     │
    │⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒    │                             ⡤⠤⠤⠤
    │                                     │⠉⠉⠙⣄⣀⣀⣀⣀           ⢀⣀⣀⣀⣀⡜⠉⠉⠉⠉
  0 ┤                                     │       ⠈⠦⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠎
    └┬─────┬──────┬─────┬──────┬─────┬    └┬─────┬──────┬─────┬──────┬─────┬
     C2   C3     C4    C5     C6    C7
  OP2                                      OP1 ▴12
255 ┤                                     │
    │                                     │⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉
    │                                     │
    │                                     │
    │                                     │
  0 ┤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤    │
    └┬─────┬──────┬─────┬──────┬─────┬    └┬─────┬──────┬─────┬──────┬─────┬
     C2   C3     C4    C5     C6    C7
```

A flat record, in the same sheet:

```text
fks        flat: every operator keeps the same level (128) and no offset, so
           nothing is scaled by the keyboard
```

Implementation: `dx7.FKS_SIZE`, `dx7.FKS_GROUPS`, `dx7.fks_group_of()`,
`dx7.decode_fks()`, `Bundle.fks_records`, `Bundle.fks_for()` (slot or edit-buffer
part) and `report.fks_lines()`. Tests build a record from the manual's map, so the
decoder and drawing are checked against known input data.

**Still open.** Two things, and neither blocks the other: the *size a cartridge
dump declares* (15,754 bytes if it really carries 64 records, against the 502
MK2toMK1 documents for both signatures — our parser calls the difference a
problem until someone dumps a cartridge), and the *phase of the groups* if the
manual's last group label `G8` is right after all. Everything else is data we
have: the map is copied from the manual, the decoder and the figure are pinned by
tests built from that map, and the day a dump with an FKS message arrives the
curve appears on the sheets by itself.


