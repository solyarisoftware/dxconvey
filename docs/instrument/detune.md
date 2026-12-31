---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Operator ratios, detune and voice-level tuning interpretation."
verification: "Local tuning implementation and cited/cached source evidence reviewed."
limitations: "Controller-response interpolation and hardware detune calibration are unverified."
---

# Detune — the pitch of one operator, and how far a voice sits from equal temperament

A DX7 voice is six operators, and each of them can be tuned three ways: by a
**ratio** against the key played, by a **detune** around it, or by leaving the
keyboard altogether and sitting on a frequency in hertz. This document is the
first two — the half of the pitch that belongs to *one* operator — and the
question a player asks about it: *is this voice in tune?*

That question turns out to be two questions, and keeping them apart is most of
this document:

* **the note** — does the key sound where equal temperament puts it? The answer
  is decided *once for the whole voice* by a chain of fields and settings (§6):
  master tune, transpose, note shift, the micro tuning, the pitch bias, the pitch
  bend, the pitch EG, the LFO. Fixed-mode response is separately qualified;
* **the partials** — do the carriers sit on a harmonic grid, and are they
  together or beating against each other? The answer is *per operator* (§1-§4),
  and it is what makes a detuned pair a chorus and a ratio of 3.5 a bell.

> **In a player's words.** The **ratio** says which partial an operator is: the
> key's own, an octave up, a fifth above, or something off the harmonic series
> that no tuning system can fix. The **detune** says whether it is exactly there
> or a hair above or below, so that two operators beat against each other. Three
> things are worth knowing before the numbers: the detune is **small** — a few
> cents, wider in the bass (§4); the fine frequency is **not** a fine detune —
> one step of `FF` at `FC` 1 is 17 cents (§2); and a **fixed** operator has no
> ratio at all, so the question of being in tune does not apply to it (§5).

**What belongs to another document.** This one deliberately stops where the
neighbouring files start:

| the subject | the document |
| --- | --- |
| the ratio as a *timbre* decision: what a 3.5 does to the spectrum | [`operators.md`](operators.md) §3.1 |
| the operator's other parameters: level, envelope, key scaling, `AMS` | [`operators.md`](operators.md) §2, §5-§6 |
| the fixed frequency in hertz: the formula, the four decades, the uses | [`operators.md`](operators.md) §3.3, [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §5.1 |
| the eleven intonation presets, the cents Yamaha publishes, and the figure the sheet draws | [`microtuning.md`](microtuning.md) |
| the LFO's pitch side, the controllers' `pitch mod`, and the pitch bias as a destination | [`lfo.md`](lfo.md) §5, [`controllers.md`](controllers.md) §3 |
| the pitch EG: four rates, four levels around 50, and ±4 octaves of reach | [`envelope-generator.md`](envelope-generator.md) §6.1, [`peg-tables.md`](../tool/peg-tables.md) |
| the bytes: the packed operator block and the 35-byte supplement | [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §5-§6 |
| what a conversion does with a pitch setting a DX7 has not | [`dx7ii-to-dx7-conversion.md`](../tool/dx7ii-to-dx7-conversion.md) §4 |

**How the two machines are marked.** **[DX7II only]** means the DX7II FD/D has it
and a DX7 has not; **[both]** is written where a reader has a reason to suspect a
difference. The ratio, the fine, the detune and the transpose are **[both]** and
byte-identical; the micro tuning, the pitch bias, the note shift, the random
fluctuation and the two detunes *between layers* — the dual detune and the unison
detune depth — are **[DX7II only]**. The tags on the evidence are the
repository's usual ones: **[official]** Yamaha documentation, **[source]**
another reference, **[verified]** checked against the real dumps, **[open]**
still a hypothesis.

**Where to see one.** `python3 -m dxconvey show voice FILE.syx --slot N --sheet`
prints effective coarse×fine ratios and signed detune. `instrument tuning` prints
preset references; `show performance FILE.syx --sheet` prints tuning and dual-detune
context. Stored settings and model output are not listening measurements.

---

## 1. The ratio: two numbers, and they multiply

`FC` (`FREQUENCY COARSE`) and `FF` (`FREQUENCY FINE`) are two fields of the
operator, and the frequency they describe is a **product**:

```text
ratio = FC × (1 + FF / 100)          coarse 0 counts as 0.5
```

**[official]** the DX7 Operating Manual says both halves of that sentence
(*Edit Mode*, `OSCILLATOR`):

> If MODE is set to FREQUENCY (RATIO) the operators are set to a standard
> frequency of 1.00 (8 feet) when the PITCH COARSE key is pressed. The frequency
> can then be varied from by one half (0.5 times) to 32 times. FINE adjustment
> is possible over a range of from 1 to 1.99 **times**.

Two readings of the same field exist in the wild, and they differ for every
coarse above 1: a **sum** (`FC + FF/100`) gives 2.50 at `FC` 2 `FF` 50, the
**product** gives 3.00. The product is what the manual's word *times* says and
what both implementations compute **[source: two implementations]**:

* **Dexed / music-synthesizer-for-android**, `source/msfa/dx7note.cc`,
  `osc_freq`: a table `coarsemul[]` is added to the log frequency and then
  `log(1 + 0.01 * fine)` is added too — i.e. the two are multiplied;
* **hexter**, `src/dx7_voice.c`, `dx7_op_recalculate_increment`:
  `freq = freq * coarse; freq *= (1.0 + fine / 100.0);`.

This repository has one function for it, `dx7.operator_ratio()`, and a test pins
the case that tells the two readings apart (`FC` 2 `FF` 50 → 3.00).

## 2. What a ratio is worth, in cents

A ratio is an interval, and it is worth `1200 · log2(ratio)` cents above the key.
The **distance from the nearest tempered note** is what decides whether a
carrier is in tune with the keyboard, and it is not small:

| `FC` | `FF` | ratio | cents above the key | from the nearest tempered note |
| --- | --- | --- | --- | --- |
| 0 | 0 | 0.500 | −1200.00 | **0** (an octave below) |
| 1 | 0 | 1.000 | 0.00 | **0** (the key) |
| 1 | 1 | 1.010 | +17.23 | **+17.2** |
| 1 | 25 | 1.250 | +386.31 | −13.7 |
| 1 | 50 | 1.500 | +701.96 | +2.0 |
| 1 | 99 | 1.990 | +1191.32 | −8.7 |
| 2 | 0 | 2.000 | +1200.00 | **0** (an octave) |
| 2 | 50 | 3.000 | +1901.96 | +2.0 |
| 2 | 99 | 3.980 | +2391.32 | −8.7 |
| 3 | 0 | 3.000 | +1901.96 | +2.0 |
| 5 | 0 | 5.000 | +2786.31 | −13.7 |
| 31 | 99 | 61.690 | +7136.36 | +36.4 |

Three things follow, and they are the practical content of this section:

* **the fine is coarse.** The first step of `FF` is **17.2 cents** of interval
  (`1200·log2(1.01)`) and the last is 8.7, so the whole `FF` range is nearly an
  octave at `FC` 1: it is a tuning tool for *partials* — a quarter-tone fifth, a
  stretched octave — not a chorus knob. `FC` 1 `FF` 1 against `FC` 1 `FF` 0 is a
  fifth of a semitone, and a carrier can sit 36 cents from the nearest tempered
  note with no detune at all (the `FC` 31 `FF` 99 row of the table);
* **a ratio is not "in tune" because it is whole.** 1.5 (the fifth) and 3.0 (the
  twelfth) are **2.0 cents sharp** of equal temperament, which is what makes them
  sound so good: they are the *just* intervals; 1.25 and 5.0 are 13.7 cents flat,
  i.e. audibly out — a "bell" interval, not a wrong note;
* **an octave is exactly an octave**: 0.5, 1, 2, 4 are the ratios that leave the
  tuning alone, and they are where a carrier that must stay in tune with the
  keyboard lives.

**[verified]** the ratio a sheet prints is the **effective** one — the product of
`FC` and `FF`, `dx7.operator_ratio()` — so an operator at `FC` 1 `FF` 1 reads
`1.01`, and the column is the same number this document computes. What no sheet
prints yet is the interval in **cents**: that is the arithmetic of §2, between the
reader and the tool until a measure of intonation exists (§8).

## 3. The detune field

`DET` is a four-bit field of each operator block (`docs/instrument/dx7ii-sysex-format.md`
§5), and the manual is one line long (*Edit Mode*):

> The operator frequencies as determined by the FREQUENCY COARSE and FREQUENCY
> FINE controls can be detuned over a `-7` to `+7` range. — **[official]**

So the byte holds 0-14 with **7 as the centre** — 0 is the lowest, 14 the
highest, and the manual's `+7` is the byte's 14. The field is four bits, so 15 is
representable although the manual stops at 14; a value outside the documented
range is an observation of the data, not documented behaviour of the instrument,
and `dxconvey` prints it as it is.

In Dexed's ratio model the offset is applied
before the coarse and fine ratio, so it is the same number of cents whatever the
operator's ratio is. It is one of the four fields that move the pitch of a
single operator; other controls have note/voice scope, with fixed-mode response
separately qualified (§5–§6).

## 4. Maximum detune in ratio mode

The table compares the distance from centre at seven steps. The DX7 row
averages the magnitudes of the reported endpoints. Software values assume
equal temperament, A4 = 440 Hz, and no other pitch offsets.

| source | what it is | ±7 at middle C | at the bottom | at the top |
| --- | --- | --- | --- | --- |
| DX7 mk1 | reported mean magnitude | 9.30 cents | 12.70 (MIDI 36) | 2.45 (MIDI 96) |
| Dexed `osc_freq` | model | ±8.37 cents | ±13.88 | ±3.51 |
| hexter `dx7_op_recalculate_increment` | model, positive endpoint | +1.45 cents | +5.78 | +0.18 |

Dexed multiplies `detuneRatio` by the original log frequency. With `x = log2(f)`
for note frequency `f` in Hz, the offset in cents is
`1200 · x · 0.0209 · exp(−0.396 · x) · (DET − 7) / 7`, ignoring fixed-point
rounding. Hexter instead adds `(DET − 7) / 32` **Hz** before multiplying by
the ratio. Its positive and negative offsets are not quite symmetric in cents.

The following are the signed readings reported by `asb2m10` in Dexed issue
88. Only the endpoints were reported, not the intermediate steps:

| key | note | ±7 measured | `DET` 0 against `DET` 14 |
| --- | --- | --- | --- |
| MIDI 36 | C2 | −12.5 / +12.9 cents | ~25 cents |
| MIDI 48 | C3 | −10.6 / +10.5 | ~21 |
| MIDI 60 | C4 | −9.4 / +9.2 | ~19 |
| MIDI 72 | C5 | −6.9 / +7.4 | ~14 |
| MIDI 84 | C6 | −4.4 / +4.9 | ~9 |
| MIDI 96 | C7 | −2.4 / +2.5 | ~5 |

The posted frequencies are rounded; the tuner resolution is not specified.
These DX7 observations do not calibrate the DX7II. The ±2 cents mentioned by
the issue author is a second-hand manual claim without a key or page number.

**How the tool reads it.** `dx7.operator_detune_cents(key, det)` implements the
measured column: the **mean** of the two directions at the six keys,
interpolated linearly in the key, extended at the two ends and floored at zero;
intermediate `DET` steps are assumed linear. `model="dexed"` uses the formula
above. `tests/test_dx7.py` checks the default span and the Dexed approximation
at MIDI 36, 60 and 96.

Two consequences for reading a voice:

* **the detune is a chorus, not a tuning.** Full `DET` 0 against `DET` 14 at
  middle C is some 19 cents: two carriers at ratio 1 so detuned beat at
  about **3 Hz** — a wide, slow, unmistakable chorus. Two carriers two steps
  apart beat several times slower, which is the range a player hears as "alive"
  rather than as "out of tune";
* **it is a *relative* detune, so a given `DET` offset is a wider interval in the
  bass**: `DET` 0 against `DET` 14 is some 25 cents at C2 and some 5 at C7. The
  beating rate still rises with the key — the frequency does — but far more
  slowly than a chorus unit set to a fixed number of cents would: two operators
  25 cents apart beat at ~1 Hz at C2, and a still-25-cent pair at C7 would beat
  at some 31 Hz, where a DX7 pair beats at some 6.

## 5. Fixed: the operator that leaves the keyboard

With `M` = 1 (`OSC MODE` = fixed) the operator ignores the key and sits on a
frequency in hertz — `coarse & 3` picks the decade (1, 10, 100, 1000 Hz) and
`fine` walks up inside it, from 1 Hz to 9,772 Hz
(`docs/instrument/dx7ii-sysex-format.md` §5.1). Such an operator has **no ratio
against the key**, so equal temperament has nothing to say about it: a fixed
carrier is a formant or a noise band, and a fixed modulator is a texture that the
keyboard does not transpose. In the terms of this document it is not "out of
tune" — it is **off the keyboard**.

Hardware `DET` behaviour is **[open]**. Dexed adds about 0.96 cents per
positive step only; hexter leaves fixed frequency unchanged by `DET`
(`docs/instrument/dx7ii-sysex-format.md` §5.1 keeps the question).

There is one more pitch question the model answers for a fixed operator: it
**follows master tune and the pitch bend**, and it does **not** follow the LFO's
pitch side, the pitch EG or the portamento. That is the reading of Dexed's render
loop (`if (opMode[op])` takes `basepitch + pitch_base`, where `pitch_base` is
bend plus master tune) and it is what `operators.md` §9.9 declares `[open]` — a
difference one can hear on any voice with a fixed modulator.

## 6. Pitch controls at note and voice scope

Only four fields move the pitch of *one* operator: `FC`, `FF`, `M` and `DET`.
The following controls operate at note or voice scope. Their effects on fixed-mode
operators are not all established; §5 describes the exceptions in the cited Dexed
model. This is the chain, with where each link lives:

| control | machine | range, and where it lives | what it does |
| --- | --- | --- | --- |
| `KEY TRANSPOSE` | [both] | ±2 octaves in semitones, in the voice (stored centre 24) | transposes the note; fixed-mode operators are separately qualified in §5 |
| `MASTER TUNE` | [both] | an instrument setting: the function *mode* on a DX7, the system set-up on a DX7II ([`function-parameters.md`](function-parameters.md) §1-§2) | detunes the whole instrument; **not in a voice dump** |
| pitch bend | [both] | DX7: function parameters 65 (range 0-12 semitones) and 66 (step); DX7II: range, step and a mode, in the supplement | bends the note, live |
| portamento | [both] | DX7: function parameters and the foot switch; DX7II: mode, step and time, in the supplement | glides the note from the previous key |
| pitch EG | [both] | four rates and four levels around 50, in the voice | a short pitch envelope at the start of the note |
| pitch EG *range* | [DX7II only] | 8, 4, 1 or ½ octave, in the supplement | how far a pitch EG level of 0 or 99 takes the pitch |
| micro tuning | [DX7II only] | the performance: preset + key + which voice, and the eleven presets plus two user tables | retunes the notes of the scale themselves |
| note shift | [DX7II only] | the performance, per voice, in semitones | transposes a layer of a dual or split |
| pitch bias | [DX7II only] | the supplement: a range for the breath controller and one for after touch | moves the note away from its centre, live |
| random pitch fluctuation | [DX7II only] | the supplement, 0-7 | a small random offset per note |
| unison detune | [DX7II only] | the supplement, 0-7, and a key mode | detunes the layered copies of a unison note |
| dual detune | [DX7II only] | the performance, 0-7 | shifts voice A up and voice B down (Owner's Manual p. 32, which draws 7 as a quarter step each way); whether it acts in Split is **[open]**, since p. 30 offers it in Dual only |
| the LFO's pitch side | [both] | `PMD` in the voice, `PMS` with it, and the controllers' `pitch mod` ranges | the vibrato; it reaches ratio-mode operators only (§5) |

The order of that table is not the order of the arithmetic; what matters is the
reach. Note-level controls need not reach fixed and ratio-mode operators in the
same way; the four fields in §1-§3 independently set each operator's tuning.

Two of those rows deserve a sentence about **what a file can and cannot say**,
because intonation is where the file is at its thinnest:

* **a voice bank does not carry master tune.** A DX7II system-set-up dump can
  carry it, but this tool does not decode its location in the remaining SYS bytes.
  Voice data alone cannot establish the instrument's master tuning;
* **the played key is not in the file either.** Every cents value in §4 depends
  on the key, so a measure of intonation has to declare the key it speaks about.

## 7. Pitch settings a file can carry

Keep controller-driven pitch changes separate from transposition and active detune.
A stored controller depth alone does not establish an untouched-note offset:

| field | machine | where | the rest position |
| --- | --- | --- | --- |
| `pitch bias` (after touch and breath) | [DX7II only] | supplement, offsets 19 and 23 | stored **50** is neutral; a non-neutral depth needs controller input |
| `note shift` | [DX7II only] | performance, per voice | 24 = no shift, in semitones |
| `dual detune` | [DX7II only] | performance, 0-7 | 0 = no additional dual detune |
| `unison detune depth` | [DX7II only] | supplement, 0-7 | 0 = the copies at the same pitch |

**[DX7II only]** Yamaha's *Advanced Controller Usage*, p. 8, describes Pitch Bias
as a controller-driven bend and gives a 25-semitone endpoint at the ±50 panel
setting for aftertouch. It does not establish a linear cents-per-stored-step law,
the complete stored-byte/panel mapping or the intermediate controller response.
A non-neutral stored value therefore does not prove that an untouched note moves.
The cents calibration of unison/dual detune remains separately unverified.

## 8. How far a voice is from equal temperament

The two questions of the introduction can now be answered for a voice, and the
answer has four parts. They are **computed**: `dxconvey.intonation` is the
arithmetic of §2 and §4 applied to the carriers of one voice.
`dxconvey instrument tuning voice FILE --slot N` prints it. The construction sheet
(`show voice FILE --slot N --sheet`) prints effective frequency ratios.

1. **Where the note is.** Master tune is not in the file; the micro tuning, the
   note shift and the dual detune are (the performance), and the pitch bias is
   (the supplement). A voice whose fields are at their rest positions and whose
   performance selects equal temperament is **on the tempered grid**, and its
   absolute pitch depends on master tune, which voice data alone does not establish.
   This tool does not decode master tune's location in remaining SYS data.
2. **What the carriers are.** For each carrier in ratio mode, `1200·log2(FC ×
   (1 + FF/100))` gives its interval above the key and its distance from the
   nearest tempered note (§2). Octaves and the key itself are the "in tune"
   ones; the fifth and the twelfth are the *just* intervals, 2 cents off; the
   quarter-tone family is a different partial, not a wrong pitch.
3. **How far apart the carriers are.** The detune spread of two carriers at the
   same ratio is a beating rate, and it is what a listener hears as a chorus
   (§4). It has to be computed **at a declared key**, because that is what the
   cents depend on.
4. **What the carriers cannot be.** A fixed carrier (§5) is off the keyboard
   grid entirely, and a carrier at output level 0 is silent: both are "not
   applicable", and a measure that folded them into a number would lie.

The one-line verdict this document would support for a voice is **in tune** (all
carriers on the grid, no detune), **chorused** (carriers a few cents apart:
deliberate, and it is what the voice is for), **off the grid** (a carrier more
than a few cents from the nearest tempered partial, which is a choice — a bell,
a honky-tonk piano — or a mistake), and **not on the keyboard** (a fixed
carrier). The thresholds are a decision, not a measurement, and the sheet that prints them
declares them: **C4** (MIDI 60, the key the counts of the corpus are measured at)
and **1 cent** for *in tune*, **5 cent** for *off the grid* — the second settable
with `--snap`, because a bell and a honky-tonk piano want different ones. The
measure never folds into its number the things nobody has measured: a `pitch bias`
off its centre and a unison detune depth come out as notes (§10.3).

## 9. What a corpus of patches does with it

The counts of the patches a lab may hold — how many voices detune, how far, and
which of them carry a `pitch bias` off its centre — are kept beside the corpus
they describe, not in this document, which is about the instrument.

## 10. What is not verified

1. **Only the endpoints were reported for a DX7 mk1** (§4). The
   instrument's own scale is not in any manual we hold, and nobody here has
   measured a DX7II. The function of §4 rounds that measurement into a curve:
   the mean of the two directions, a linear interpolation between six keys, and
   an extension outside them that is an extrapolation (floored at zero, because a
   negative reading would be impossible).
2. **The ±2 cents of the DX7II manual** is a sentence quoted in a community
   thread about the mk1, not a page read here, and it is not clear whether it
   describes the DX7II, the mk1, or a range at a particular key. **[open]**
3. **What a unit of `pitch bias` is worth** in cents, and what a unit of the two
   detunes (dual, unison) is worth remains unmeasured. Yamaha's published
   aftertouch endpoint does not establish intermediate scaling (§7), so the
   measure of §8 **reports both as notes instead of assuming a value** for them:
   the number it prints is the ratio and the detune, and nothing else.
4. **The detune of a fixed operator** differs between the two programs (§5).
5. **What a fixed operator follows** — the model gives it master tune and the
   pitch bend and nothing else — is a reading of one implementation
   (`operators.md` §9.9).
6. **The fine frequency of a `FC` 0 operator**: the ratio `0.5 × (1 + FF/100)`
   is what the two implementations compute, and it is what this document uses;
   the manual's own table of ratios does not reach down there.
7. **No figure** in this document is produced by a command, and the numbers of
   §1-§7 are read from the sources above: this document is about the instrument.
   The command for one voice at a declared key is
   `dxconvey instrument tuning voice FILE --slot N`.

---

## 11. Sources

**Yamaha**

* **DX7 Operating Manual**, *Edit Mode*, `OSCILLATOR` **[official]**: the ratio
  (mode, `FREQUENCY COARSE` 0.5-31, *"FINE adjustment is possible over a range of
  from 1 to 1.99 times"*) and the detune (*"can be detuned over a `-7` to `+7`
  range"*). Transcription:
  [chipple.net, Edit Mode](https://www.chipple.net/dx7/english/edit.mode.html).
* **DX7II FD/D Owner's Manual**, *Voice Effect data* (printed p. 53)
  **[official]**: the micro tuning is part of the new voice parameters, and the
  pitch bend modes of [`controllers.md`](controllers.md) §7 are the table of the
  same page.
  [page 53](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=58).
* **DX7II FD/D Owner's Manual**, *Micro Tuning* (printed p. 40)
  **[official]**: *"The DX is equipped with eleven preset Micro Tunings as part
  of its permanent memory"* — the presets, the key and which voice the tuning
  applies to. The cents Yamaha publishes for eight of them are the subject of
  [`microtuning.md`](microtuning.md), from the TX802 manual.
* **DX7 MIDI Data Format Sheet**: the packed operator block, `DET` in four bits
  **[transcription]**
  ([abdn copy](https://homepages.abdn.ac.uk/d.j.benson/pages/dx7/sysex-format.txt)).

**Measurements and implementations**

* **Dexed issue #88, "Detune doesn't work like a DX7"**
  **[discussion, measurement]**
  ([asb2m10/dexed#88](https://github.com/asb2m10/dexed/issues/88)):
  the tuner readings of §4 on a DX7 mk1 (six keys, ±7 each way), and the
  sentence *"According to the DX7II manual, the range is +/- 2 cents"* that the
  table of §4 quotes as **[open]**.
* **Dexed / music-synthesizer-for-android** (Apache-2.0),
  [`source/msfa/dx7note.cc`](https://github.com/asb2m10/dexed/blob/master/source/msfa/dx7note.cc) **[tool, primary evidence]**: `osc_freq` — the
  `coarsemul[]` table plus `log(1 + 0.01 * fine)` in the log domain (the
  product of §1), the detune as
  `detuneRatio = 0.0209 · exp(-0.396 · log2 f) / 7` (the model of §4), the
  fixed-frequency formula and the `detune > 7 ? 13457 * (detune - 7) : 0` of §5,
  and `if (opMode[op])` in the render loop — what a fixed operator follows.
* **hexter** (GPL-2.0), `src/dx7_voice.c` **[tool, primary evidence]**:
  `dx7_op_recalculate_increment` — the ratio as a product
  (`freq *= (1.0 + fine / 100.0)`) and the detune as
  `freq += (detune - 7.0) / 32.0` in Hz, with the author's own
  *"-FIX- is this correct?"* next to it, which is why §4 calls it a model and not
  a measurement.
* **`dxconvey/dx7.py`** **[verified]**: `operator_ratio()` (the product of §1,
  with the test that pins `FC` 2 `FF` 50), `fixed_frequency()`, and the decoded
  operator fields; `tests/test_dx7.py` keeps the three of them.

**This repository**

* `operators.md` §3 (the ratio, the detune, the fixed frequency, and the table of
  what moves the pitch), §6.2 (velocity, the other per-operator level input),
  §9.9 (what a fixed operator follows).
* `microtuning.md` (the presets and their cents), `lfo.md` §5 and §8.6 (the pitch
  side and the sensitivity), `controllers.md` §3 and §7 (the destinations and the
  pitch bend), `dx7ii-sysex-format.md` §5-§7 (the fields and the performance),
  `panning.md` §1 (the pan assign, the one performance control that reads
  velocity).
