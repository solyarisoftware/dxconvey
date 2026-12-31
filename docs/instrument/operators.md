---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Operator parameters, modulation, level paths and machine differences."
verification: "Local codecs, ratio arithmetic and cited/cached rendering evidence reviewed."
limitations: "Controller-combination law, fixed-mode response and hardware calibration remain unmeasured."
---

# The operator — one sine oscillator, its level, and the two jobs it can do

A DX7 voice is not one oscillator: it is **six**, and every one of them is
called an *operator*. One operator is a sine wave whose frequency you set, whose
level you shape with its own envelope, and whose output goes wherever the
algorithm routes it — to the phase of another operator, or to the audio output.

This document is about **one** of them: what is inside it (§1), the twenty-one
parameters it carries in the voice and what each one does (§2-§5), the two jobs
it can be given and how they change the meaning of the *same* parameter
(§4), what moves it while a note sounds — its own envelope, the keys, velocity,
the LFO, the controllers (five destinations, three of them on a DX7 and five on
a DX7II), the foot switch and the continuous sliders (§6, which opens with the
block diagram of who reaches what) — and what a DX7II adds to all of this (§7).

**What belongs to another document.** This one deliberately stops where the
neighbouring files start:

| the subject | the document |
| --- | --- |
| the wiring of the 32 algorithms: who modulates whom, which operator is a carrier, how each one sounds | [`dx7-algorithms.md`](dx7-algorithms.md) |
| the envelope as a curve: the four rates and four levels, the shape of the segments, how long they last in seconds | [`envelope-generator.md`](envelope-generator.md) |
| the keyboard level scaling: the five parameters, the shape of the curves, what a depth is worth in dB | [`keyboard-level-scaling.md`](keyboard-level-scaling.md) |
| the one closed loop: which operator carries the feedback, and what it does to the waveform | [`feedback.md`](feedback.md) |
| the bytes: the 128-byte voice record and the 35-byte DX7II supplement, field by field | [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §5-§6 |
| what a conversion does with what lives only on a DX7II | [`dx7ii-to-dx7-conversion.md`](../tool/dx7ii-to-dx7-conversion.md), [`remapping-decisions.md`](../tool/remapping-decisions.md) |
| the LFO itself: the six waveforms, the speed in hertz, the delay, key sync and the single/multi mode of a DX7II | [`lfo.md`](lfo.md) — §6.4 here is only the operator's side of it |
| the controllers themselves: which ones exist on each machine, the two switches, the two sliders, MIDI, and where a range lives | [`controllers.md`](controllers.md) — §6.5 here is the destinations seen from the operator |
| how many notes at once, and what a held sustain pedal costs | [`polyphony.md`](polyphony.md) |

**How the two machines are marked.** **[DX7II only]** means the DX7II FD/D has it
and a DX7 has not; **[both]** is written where a reader has a reason to suspect a
difference. The rest holds for the two machines in the same way — the operator
block of a voice is the same 17 bytes on both. The tags on the evidence are the
repository's usual ones: **[official]** Yamaha documentation, **[source]** another
reference, **[verified]** checked against the real dumps, **[open]** still a
hypothesis.

**Where to see one.** `python3 -m dxconvey show voice FILE.syx --slot N --sheet` prints
the six operators of a voice (role, coarse ratio, detune, output level, R1-R4,
L1-L4, rate scaling);
`python3 -m dxconvey instrument envelope --in FILE.syx --slot N --op M --plot` draws the
envelope of one of them; `python3 -m dxconvey instrument scaling` draws the level it takes
away (or adds) along the keyboard; `python3 -m dxconvey instrument algorithm N` says what
that operator's output is wired to. `python3 -m dxconvey show portability FILE.syx`
explains what a DX7 voice file preserves or omits from the supplement: operator
AMS and controller ranges (§6.5-§6.6). `python3 -m dxconvey show
performance FILE.syx --sheet` prints the `sliders` line of a performance, i.e. which
parameter each of the two continuous sliders moves and on which voice.

---

## 0. The operator in two minutes (for a player)

**What it is.** An operator is a **sine oscillator with a volume control and a
frequency control of its own**. It sounds from the moment the key goes down until
its envelope has finished, and it does exactly one of two things with what it
produces: it is either heard (it is a *carrier*) or it is used to bend another
operator (it is a *modulator*). Yamaha's own definition:

> A special oscillator unit called an "operator" can be used as either a carrier
> or modulator in the DX7. — *DX7 Operating Manual, FM Tone Generation*

**The three things you set on it.** Everything else in the operator block is one
of these three, or a helper for them:

| what you are setting | the parameters | what it decides |
| --- | --- | --- |
| **how high it sounds** | output level `OL` 0-99, and the four envelope levels `L1`-`L4` | on a carrier: the volume of its component; on a modulator: **how much** it modulates |
| **how it moves over time** | the envelope rates `R1`-`R4` | where the level goes, and how fast — on a carrier the attack and the release you hear, on a modulator the way the timbre evolves |
| **at what frequency it oscillates** | frequency coarse and fine (a *ratio* to the key), or a fixed frequency in Hz, plus detune | on a carrier: the pitch of that partial; on a modulator: **where the sidebands land** |

and around them: the keyboard (level scaling and rate scaling, §6.3), velocity
(§6.2), the LFO's vibrato and tremolo (§6.4), controller destinations (§6.5)
and foot switches (§6.7). **[DX7II only]** Two continuous sliders can also
change individual parameters as you play (§6.6).

**The one table worth memorising.** The *same* parameter means different things
in the two jobs, and this is the whole difference between "loud" and "bright":

| parameter | on a carrier | on a modulator |
| --- | --- | --- |
| output level | the volume of this component | the depth of the modulation → brightness |
| envelope | the volume envelope you hear | the timbre envelope: bright attack, soft body |
| ratio / detune | the pitch of an audible partial | which harmonics or inharmonic partials appear |
| velocity | louder notes | brighter notes |
| keyboard level scaling | a keyboard follower on the volume | the timbre opens up towards one end of the keyboard |
| EG bias from a pedal | volume swell | brilliance swell (a wah) |
| self-feedback | can brighten the carrier directly (algorithm 32) | changes the spectrum fed into the next operator |

In Yamaha's diagrams, algorithm 4 returns OP4 to OP6 (three operators in
the loop); algorithm 6 returns OP5 to OP6 (two). An emulator may implement
these paths differently (see [`feedback.md`](feedback.md) §7).

**What to keep in mind, as a player.**

* **An operator never "starts" and never "stops" on its own.** Its oscillator
  runs as long as the voice exists; what makes it silent is the envelope at zero.
  There is no threshold to cross, which is why the feedback does not make a DX7
  self-oscillate (see [`feedback.md`](feedback.md) §4).
* **On a modulator, the level is a depth, not a volume.** Turning it up does not
  make the note louder, it makes it sharper — and beyond a point it stops being
  "sharp" and starts being noise.
* **The frequency *ratio* makes the sound musical or metallic.** Whole multiples
  of the key frequency keep the note's pitch; anything else (3.50, 7.01, 11.13)
  puts partials between the harmonics: bells, gongs, glass.
* **Some level inputs also change modeled durations.** Velocity, the
  keyboard scaling and output level can change duration at fixed boundaries.
  Unclamped falls between targets may keep their duration. Controller EG bias
  is post-envelope attenuation in the cited model, not a proven timing input.
* **Every operator has its own envelope, and there are six of them**: a voice has
  as many volume envelopes as it has carriers and as many timbre envelopes as it
  has modulators.

---

## 1. What is inside one operator

Yamaha describes the operator by its inputs, and there are three of them
(*FM Tone Generation*): **pitch frequency data** (*"determines the operator's
oscillation frequency"*), **modulation data** (*"the modulation data received
from the previous operator's (modulator) output"*) and **envelope data**. The
figure the manual draws is this one, with the pieces named the way the service
manual and the chip analysis name them:

```text
   the operator as the chip computes it: a phase, a table, an added level
   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐
   │ phase       │   │ −log2(sin)  │   │ add the     │   │ exponential │
   │ accumulator │──►│ ROM: 1024   │──►│ level, in   │──►│ ROM: back to│──► out
   │ + modulation│   │ values of 14│   │ the log, so │   │ a linear    │
   │             │   │ bits        │   │ add = ×     │   │ amplitude   │
   └──────▲──────┘   └─────────────┘   └──────▲──────┘   └─────────────┘
          │                                   │
   the modulator's output is        the level, as a sum of logarithms:
   *added to the phase*, in the     EG level + output level + velocity +
   units of the phase word          key level scaling + … (§5)
```

Where each of those two inputs comes from — which of them is written per
operator and which once for all six — is the block diagram of §6.

Three things in that diagram are worth a paragraph each.

**The operator is a phase accumulator and a table, not an oscillator with a
capacitor.** The chip keeps 96 phase values (16 voices × 6 operators), adds an
increment every clock cycle and reads a sine out of a ROM
**[analysis, die-level: righto.com]**. The increment is the frequency; the
output of a modulator is *added to the phase* before the lookup. That is why the
DX7 is a **phase** modulation synthesizer and not a frequency modulation one, even
though everybody — Yamaha first — calls it FM: *"the underlying frequency of the
oscillator stays the same during modulation, but the phase is changed"*. On the
die the whole machine is 6 operators × 16 voices computed one at a time, operator
6 first, at **49,096 Hz** per cycle.

**The sine and the level live in the same ROM, and the level is a logarithm.**
Multiplying the sine by the envelope would have needed a multiplier the silicon
could not afford, so the ROM stores **−log₂(sin)** instead of the sine (1024
values of 14 bits, a quarter wave plus symmetry, delta-encoded into 5,344 ROM
bits) and the level is *added* to it; an exponential ROM turns the sum back into
a linear amplitude. The consequence is the one every level table in this
repository inherits: **levels add in decibels, and 8 level steps halve the
amplitude** (`envelope-generator.md` §2 has the table of the whole scale).

**What one operator cannot do.** It has no filter, no waveform selection, no
pulse width, no ring modulator of its own. It is a sine, a level and a
frequency — everything else in a DX7 sound is *other operators*, wired by the
algorithm, or the level controls listed in §6.

---

## 2. The operator in the voice: 17 bytes, 21 parameters

Six operator blocks take the first **102 bytes** of the 128-byte voice record
(offsets 0-101, in the order OP6 → OP1); the remaining 26 bytes are the pitch EG
(8), the algorithm (1), the feedback and oscillator key sync (1), the LFO (5),
the transpose (1) and the name (10) — `dx7ii-sysex-format.md` §5. The block of
one operator is 17 bytes and carries **21 parameters**, packed by sharing bytes
(`DET`+`RS`, `KVS`+`AMS`, `FC`+`M`, `LC`+`RC`). The DX7II does **not** change this
block: it writes its additions beside it, in the 35-byte supplement
(`dx7ii-sysex-format.md` §6).

| group | parameter | range | what it is |
| --- | --- | --- | --- |
| envelope | `R1`-`R4` | 0-99 | the speed of each segment (0 = slowest, 99 = fastest) |
| | `L1`-`L4` | 0-99 | the level each segment aims at (0 = silence, 99 = maximum) |
| keyboard level scaling | `BP` | 0-99 | break point: 39 = MIDI note 60 (middle C, `C4` in dxconvey) |
| | `LD`, `RD` | 0-99 | how much the level falls or rises to the left and to the right of it |
| | `LC`, `RC` | 0-3 | the curve of each side: 0 `−LIN`, 1 `−EXP`, 2 `+EXP`, 3 `+LIN` |
| sensitivity | `KVS` | 0-7 | key velocity sensitivity (§6.2) |
| | `AMS` | 0-3 on a DX7, 0-7 on a DX7II (§7) | amplitude modulation sensitivity: how much this operator follows the LFO tremolo and the EG bias (§6.4) |
| | `RS` | 0-7 | keyboard rate scaling: the keyboard speeds the envelope up, never down (`envelope-generator.md` §4) |
| level | `OL` | 0-99 | output level: the depth of the operator (§5) |
| oscillator | `FC` | 0-31 | ratio mode: 0 = ×0.5, 1-31 = ×1 … ×31; fixed mode: low two bits select the decade |
| | `FF` | 0-99 | fine frequency: ×1.00-1.99 in ratio mode (§3.1); hundredths of a decade in fixed mode (§3.3) |
| | `M` | 0-1 | oscillator mode: 0 = ratio to the key, 1 = fixed frequency in Hz (§3.3) |
| | `DET` | 0-14, 7 = none | detune, ±7 steps (§3.2) |

Three notes on the table.

* **The ranges describe stored values**, not necessarily panel readings:
  `DET` 7 means no detune and `FC` 0 in ratio mode means ×0.5.
  The `AMS` field in the voice record is only two bits (0-3): the DX7II keeps the
  three-bit value in its supplement [verified against the bytes, and against
  `dx7ii-sysex-format.md` §6].
* **Representability is not the documented range:** the four-bit DET field can
  store 15, although its documented range stops at 14.
* **`OL` is not "how loud the operator is"** in a voice with several carriers:
  the chip scales the carriers by their number (§4.4), and the factory INIT voice
  already prints its carrier levels at 1/2 or 1/6 of the maximum.

---

## 3. The oscillator: at what frequency

> **In a player's words.** Two numbers decide where an operator sits: the
> **ratio** (is it at the pitch of the key, an octave above, three times the key,
> or off the harmonic grid entirely?) and the **detune** (is it exactly there, or
> a hair above/below, so that it beats against the others?). A third choice, the
> **fixed frequency**, takes the operator off the keyboard altogether and nails it
> to a number of hertz.

### 3.1 The ratio, and what it does to the timbre

The manual's own sentences (*Edit Mode*, `OSCILLATOR`):

> If MODE is set to FREQUENCY (RATIO) the operators are set to a standard
> frequency of 1.00 (8 feet) when the PITCH COARSE key is pressed. The frequency
> can then be varied from by one half (0.5 times) to 32 times. FINE adjustment is
> possible over a range of from 1 to 1.99 times. If the frequency is increased by
> 2 times, for example, the pitch will increase by one octave.

So `FC` picks the multiple of the key frequency (0 → ×0.5, 1 → ×1, 2 → ×2 …
31 → ×31, so the top of the range with the fine reaches about ×62) and `FF`
refines it as a factor between 1.00 and 1.99 — the model (Dexed, an empirical fit
to a DX7) adds the two **in the logarithmic domain**,
`logfreq += log2(coarse) + log2(1 + fine/100)`, i.e. multiplies them. The `voice`
sheet prints the effective coarse×fine ratio or, for a fixed
operator, the hertz.

What the ratio *does* depends on the job, and this is FM theory rather than a
Yamaha peculiarity: a sine modulated by a sine of frequency `fm` produces
sidebands at `fc ± n·fm`. Assume a carrier at the key frequency (ratio 1),
no detune and a single modulator. The table gives possible frequencies, not
amplitudes: depth and cancellation determine which components stand out.

| ratio | where the partials land | the sound |
| --- | --- | --- |
| 1.00 | on the harmonic series of the note: the classic FM tone, from a soft sine to a brass-like or saw-like spectrum as the depth rises | brass, strings, bass, electric piano |
| 2.00, 3.00, 4.00 … | still harmonic, with a different formant: the modulation puts energy into the harmonics the ratio selects | organs, clarinet-ish reeds, thin "digital" tones |
| 0.50 | the first lower sideband is at half the key frequency | a possible sub-octave |
| 3.50 | the first pair falls at 2.5 and 4.5 times the key frequency after reflection; all components are multiples of half the key frequency | a harmonic grid an octave lower, even if its fundamental is absent |
| 7.01, 11.13 | sidebands fall off the key's harmonic grid | can sound metallic without losing a clear pitch |

**A constant frequency ratio means a constant musical interval.** With both
operators in ratio mode and no detune, the pattern transposes with the key.
Changing the modulator ratio moves the sidebands — the DX7II booklet's
example of a slider assignment is exactly this
(*"CS1 is set to control the Coarse Frequency of operator 5; this allows you to
change the timbre and create a 'filter sweep' effect"*, §6.6).

The two fields **multiply**, and that is the sentence to remember: the ratio is
`(0.5 if FC = 0 else FC) × (1 + FF/100)`, so `FC` 2 `FF` 50 is **3.00** and not 2.50 — the manual's
*"from 1 to 1.99 **times**"*, and what both implementations compute
(`dx7.operator_ratio()`, the one function of the package). What the product is
worth in cents, and why the fine is *not* a fine detune, is
[`detune.md`](detune.md) §1-§2.

### 3.2 Detune

> **In a player's words.** Detune is the "slightly out of tune" knob, and on a
> DX7 it is small: it is there to make two operators beat against each other, not
> to transpose anything.

The manual is one line long (*Edit Mode*):

> The operator frequencies as determined by the FREQUENCY COARSE and FREQUENCY
> FINE controls can be detuned over a `-7` to `+7` range.

Stored `DET` = 7 is panel 0. In ratio mode lower and higher values move the operator down and up, and
the offset in Dexed's ratio model is independent of the operator's ratio.
At middle C, the reported DX7 endpoints average 9.3 cents from centre;
Dexed gives 8.37 cents. The second-hand DX7II figure of ±2 cents remains
unverified. The readings, the
numbers and the `[open]` verdicts are in [`detune.md`](detune.md) §4; what this
document keeps is the shape: the detune is **small** — a chorus of a few cents,
some twenty at the bottom of the keyboard — it grows towards the bass, and it is
what makes two operators at the same ratio beat against each other.

In a voice it is used two ways: **between two carriers** at the same ratio (the
classic two-oscillator chorus, and the reason a DX7 "detuned" patch sounds wide),
and **against a modulator** at the same ratio (the timbre itself pulses, because
the sidebands move). 
(§8). The detune of a **fixed** operator is [open]: Dexed adds about one
cent per positive step, whereas hexter ignores the field in fixed mode
(`dx7ii-sysex-format.md` §5.1, [`detune.md`](detune.md) §5).

### 3.3 Fixed frequency: taking the operator off the keyboard

With `M` = 1 the operator ignores the key: it sits on a frequency in hertz. Only
the **low two bits** of `FC` are read, as the decade (1, 10, 100 or 1000 Hz) and
`FF` walks up inside it to ×9.772, with the formula that `dx7ii-sysex-format.md`
§5.1 spells out. The manual says what it is for:

> Fixed frequency carriers and modulators are used for a lot of different things
> — adding grit to a tone, adding fixed-frequency formants to vocal sounds,
> adding the sound of a pick on a guitar. You can create a chorusing effect by
> putting the carrier in fixed-frequency mode below 3Hz.

In a voice it is used two ways: a **carrier** in fixed mode is a component that
is not transposed by the keyboard (a formant, a noise band, a percussive thump),
while a **modulator** in fixed mode sets the sideband spacing in hertz.
Against a ratio-mode carrier the interval changes with the key, so some notes
may sound more metallic than others. Slow modulation can sound like vibrato.
The 20 Hz boundary in `sounds.py` is a classification rule, not a hearing
threshold: below it the tool calls this a *slow modulator*
(`sound-description.md` §3.3).


### 3.4 Key sync: where the wave starts

One bit, next to the feedback in byte 111 of the record (`|000|OKS(1)|FB(3)|`),
and it is **per voice**, not per operator: either all six oscillators obey it or
none does. The manual (*Edit Mode*, `SYNC`):

> When the SYNC function is ON, all oscillators begin operation from the same
> phase angle (0 degrees). With SYNC OFF the phase angle at which an operator
> begins oscillation is carried over smoothly from the preceding note. In the
> polyphonic mode, for example, maximum simultaneous output is 16 notes. If a
> 17th key is pressed the first note makes a smooth transition to the 17th note.

**Sync on** resets oscillator phase at note-on. This makes the starting phase
repeatable, not the whole attack: velocity and modulation can still vary. A fast
attack may produce a click. With **sync off**, the starting phase depends on
where the oscillator is in its cycle. Being a voice-level field, it is not something one operator can have and
another not — the same is true of the feedback (see [`feedback.md`](feedback.md))
and of the LFO, which is why the DX7 manual's phrase is "all oscillators".

### 3.5 Everything else that moves the frequency

Four fields set one oscillator's frequency: `FC`, `FF`, `M` and `DET`.
The controls below act at note, voice or instrument scope. Shared settings
need not affect fixed and ratio modes alike (Dexed example in §6.4):

| control | machine | range / where it lives | effect on the operators |
| --- | --- | --- | --- |
| `KEY TRANSPOSE` | [both] | ±2 octaves in semitones, C3 = standard in Yamaha's notation, in the voice | transposes the key reference for ratio mode |
| pitch EG | [both] | four rates and four levels around 50, in the voice | note-scope pitch movement; fixed-mode response is separately qualified |
| pitch EG *range* | [DX7II only] | 8, 4, 1 or ½ octave, in the supplement | total span from level 0 to 99; the DX7 has a fixed 8-octave span (±4), and `convert` rescales the four levels |
| pitch bend | [both] | function parameter (range 0-12 semitones, step); on a DX7II also a mode and a per-voice range | Dexed applies bend in both modes |
| portamento | [both] | function parameter on a DX7, per voice on a DX7II | glides ratio-mode operators in the cited model; hardware fixed response remains unmeasured |
| `MASTER TUNE` | [both] | an instrument setting: the function *mode* on a DX7 (no parameter number — CC 6 while the screen is selected), the system set-up on a DX7II | detunes the whole instrument; **not in a voice dump**, and not one of the fourteen function parameters ([`function-parameters.md`](function-parameters.md)) |
| micro tuning | **[DX7II only]** | the performance: preset, key and which voice (`microtuning.md`) | retunes the notes of the scale themselves; a DX7 has master tune and nothing else ([`detune.md`](detune.md) §6) |
| random pitch fluctuation, pitch bias from breath and after touch | [DX7II only] | in the voice | per-note or controller-driven pitch offsets; fixed response unverified |

This is the answer to a question that looks odd the first time: *why can't I
detune one operator while another holds pitch?* You can — `DET`, `FC`, `FF`, and
in fixed mode the hertz — but everything that is *musical* about pitch (the
bend, the vibrato's pitch side, the pitch EG, the tuning) is decided once for the
voice, not six times.

---

## 4. Carrier and modulator: the same operator in two jobs

> **In a player's words.** A carrier is heard; a modulator is not heard at all —
> it only changes the sound of the operator it is aimed at. The same box does
> both, and the algorithm decides which.

### 4.1 The two jobs

The manual is explicit that this is one component with two uses (*FM Tone
Generation*):

> In the DX7, the carrier signal determines the pitch of the note produced and
> modulator determines the shape of the waveform produced and therefore its
> timbre. This explanation may make it look like the carrier and the modulator
> are two entirely separate things. In fact, they are one and the same.

and it gives the rule for finding them in a chart (*Basic Operator Functions*):

> In the FM system, the last operator in a chain of two or more operators is the
> carrier.

```text
    ┌─────┐
    │ OP5 │   modulator: never reaches the output; its only consumer
    └──┬──┘   is the operator below it in the algorithm
       │
       │   the modulation is *added to the phase* of the operator below,
       │   in the units of the phase word: never to its level (§4.3)
       ▼
    ┌─────┐
    │ OP3 │   modulator: the last one of the chain above OP1
    └──┬──┘
       │
       ▼
    ┌─────┐
    │ OP1 │   carrier: where the chain ends. Its output goes to the voice
    └──┬──┘   output, and its envelope is a volume envelope
       │
       ▼
    OUTPUT    (dx7-algorithms.md draws all 32 chains)
```

Two operators of the same chain therefore differ in *everything you hear*, even
when their parameter values are identical. The rest of this section is that
sentence, table by table.

### 4.2 The same parameter in the two roles

| parameter | on a carrier | on a modulator |
| --- | --- | --- |
| `OL` output level | the volume of this component: 0 silences it | the modulation depth (the modulation index): 0 turns the operator off as a modulator |
| `R1`-`R4`, `L1`-`L4` | the **volume envelope**: attack, decay, release of the note | the **timbre envelope**: bright attack and soft body, or a timbre that opens later |
| `FC`, `FF` | the pitch of an audible partial: 1.00 is the key frequency, 2.00 is an octave above | where the sidebands appear (harmonic or not, §3.1) |
| `M` fixed | a fixed-frequency component that does not follow the keys: formant, noise band, thump | a texture the keyboard does not transpose: grit, "metal", a moving tremolo line |
| `DET` | a chorus/beating against the other carriers | the timbre itself breathes: the sidebands drift in and out of phase |
| `KVS` velocity | louder on hard playing | brighter on hard playing |
| `BP`, `LD`, `RD`, `LC`, `RC` keyboard level scaling | a keyboard follower on the volume | brightness that opens up towards one end of the keyboard |
| `RS` rate scaling | shorter release in the treble: the note dies away like a piano | the timbre's decay shortens in the treble |
| `AMS` | tremolo on that component | a periodic "wah" (the manual's word is *wow*) |
| EG bias from a controller | volume swell | brilliance swell |
| feedback, if it is the loop's operator | the carrier's waveform leaves the sine: brighter, then rough (`feedback.md`) | a whole harmonic series injected into the modulation, i.e. a spectrum of its own |
| CS1/CS2 assignment **[DX7II only]** | one of the assignable parameters in §6.6 | same list |

The `voice` sheet prints `role` in one word for exactly this reason: *carrier*,
or `modulator d1`, `d2`, `d3` — the *depth*, i.e. how many operators are between
this one and the carrier it eventually reaches.

### 4.3 What "modulating" means, mechanically

The modulator's output is **added to the phase** of the operator below it before
the sine lookup — not to its amplitude. For feedback the algorithm also
routes a previous result back to the loop input (see [`feedback.md`](feedback.md)).

1. **The depth is a phase deviation, not a volume.** In Dexed's
   `Sin::lookup` path, 2²⁴ phase units represent one cycle (2π radians).
   This is a unit conversion, not the peak signal at `OL` 99. The envelope,
   scaling and velocity all affect the actual deviation.
2. **Several modulators on one carrier add up.** The chip sums their outputs on a
   modulation bus (the selector's `SEL=2` path) before the phase addition, so
   signals can reinforce or cancel. Two modulators at 90 need not produce
   a greater deviation than either alone. Balance their levels together
   (`dx7-algorithms.md`, and the `formula`/`structure` lines of every sheet).
3. **The modulation is taken after the modulator's own envelope and level**, so
   the *timbre* of the note follows the modulator's EG (and its velocity, its
   key scaling, its LFO tremolo) — which is the whole point of §6.

### 4.4 The output side: how many carriers, and why the level is divided

In the DX7 chip, compensation reduces the gain of each output according to
how many carriers the algorithm routes to the mix. Shirriff explains the aim: *"an algorithm with 6 output oscillators (e.g. #32) would be
six times as loud as an algorithm with 1 oscillator (e.g. #16) … the levels of
output oscillators in algorithm #32 are scaled by 1/6"* **[analysis: righto.com;
the manual states the same as advice to the programmer]**:

> In order to maintain the same total output level regardless of which algorithm
> is selected, the OUTPUT LEVEL of each carrier operator is initially set to 1/2
> or 1/6 depending on the configuration of the algorithm. — *DX7 Operating
> Manual, OPERATOR / OUTPUT LEVEL*

The DX7 applies `COM` as an attenuation in the logarithmic level domain.
It counts output paths, not audible operators: silencing five carriers in
algorithm 32 does not remove the sixth carrier's attenuation. Modulators have
`COM` 0. This is not loudness matching: the summed waveform still depends on
phase, spectrum and the six envelopes.

---

## 5. The level: what makes an operator loud or bright

> **In a player's words.** `OL` and the four `L` values are the same kind of
> number and they **add up**: the envelope moves the operator's level between the
> four levels you wrote, and the output level decides where that whole ladder
> sits.

Dexed converts the stored values to internal logarithmic units before
combining them. The order matters: a limit before velocity is not a limit
after velocity. This is the Dexed path, not a timing diagram of Yamaha's chips.
DX7 carrier compensation (§4.4) is separate.

```text
   the level of one operator, in the order the terms are computed
   ──────────────────────────────────────────────────────────────────────────
     scaleoutlevel(OL) stored 0-99 mapped to internal steps                (§2)
   + key scaling       BP · LD · RD · LC · RC, per operator                (§6.3)
   ───────────────────► clamp at the top: nothing rises above it
   × 32                convert to finer units
   + ScaleVelocity     signed offset from velocity and KVS                 (§6.2)
   ───────────────────► clamp at zero
   = effective output level, used to set all four EG targets               (§6.1)
     L1..L4            map each target, apply its floor, run the envelope
   − AM / EG bias      max(LFO amplitude, EG bias) × AMS: cuts only        (§6.4-6.5)
   ══════════════════════════════════════════════════════════════════════════
   = the level the sine of this operator is multiplied by
```

The clamp is not cosmetic, and the model implements it (`outlevel = min(127, …)`
after the scaling, `max(0, …)` after the velocity): the level is capped at the
scaling maximum before velocity is applied. Positive scaling is capped, but the
cited model can exceed stored nominal OL at high velocity; a lower clamp prevents
negative input to the envelope. Two consequences for programming:

* **`OL` and the EG levels add** — `L1` 99 at `OL` 70 is about 22 dB below the
  maximum — and since a segment's *duration* is a distance divided by a rate,
  lowering output level can shorten stages meeting a fixed boundary
  (`envelope-generator.md` §2, the Tomlyn quotation), which is the single least
  obvious interaction in the instrument.
* **`OL` = 0 does not always mean silence.** If the operator's key level scaling
  is a `+LIN` or `+EXP` curve with a depth, the scaling adds level back and the
  operator is heard anyway. The DX7 manual warns about exactly this:

  > Setting a large DEPTH value and either the +LIN or +EXP curve will result in
  > output from the operator even if the operator's output level is set to "0".
  > — *DX7 Operating Manual, OPERATOR*


  (§8). The manual's advice for silencing an operator is therefore two steps —
  output level 0 *and* keyboard level scaling depth 0 — and not the `OPERATOR
  ON-OFF` keys, which *"operate only in the EDIT mode and … data is not stored in
  memory"*.

In Dexed, `L` 0 and 1 map to the same low target. At the top, going from
`L` 91 to 99 adds about 6 dB away from the floor (`envelope-generator.md` §2). On a
**modulator** those last points are not heard as "louder" but as "brighter", and
that is where most of the DX7's "digital" edge lives.

---

## 6. What steers an operator while the note sounds

Everything in §3-§5 is a static setting. This section is the set of things that
*move* an operator — and the list is short and closed: the envelope, the
keyboard, velocity, the LFO, the controllers, foot switches and
(only on a DX7II) a slider aimed at
one parameter. There is no filter, no aftertouch matrix, no modulation
routing to invent: an operator has these inputs and no others.

Everything that follows reaches an operator through one of these doors, and this
is the whole map, with the reach of each line on its right:

```text
   what can move an operator while the note sounds
   ────────────────────────────────────────────────────────────────────────────
   frequency   FC · FF · M · DET                       one operator
               key transpose · pitch EG · pitch bend ·
               portamento · master tune · micro tuning ·
               LFO pitch (PMD × sensitivity) · breath
               and after touch pitch bias [DX7II only] shared settings (§3.5)
   phase       a modulator's output: the operator      two operators
               above it, added to the phase
                                                  ┌─────────────────────────┐
                                                  │ phase accumulator       │
                                                  │ and the −log2(sin) ROM  │
                                                  └────────────┬────────────┘
                                                               ▼
   level       L1..L4 · OL · key level scaling ·       one operator
               velocity × KVS
               − COM                                   the algorithm
               − LFO amplitude × AMS · EG bias × AMS   AMS above zero
                                                               │
                                                  ┌────────────▼────────────┐
                                                  │ add the level in the log│
                                                  │ add = multiply          │  ──► out
                                                  └─────────────────────────┘
```

Three things the diagram says that are worth saying again in words:

* **The two doors are not equal in size.** An operator has four pitch fields and
  six level inputs of its own, but everything *musical* about pitch — the
  transpose, the bend, the vibrato, the tuning — uses shared settings.
  There is no per-operator LFO pitch sensitivity (§6.4).
* **A modulator enters through the phase and never through the level.** What
  makes a timbre is a phase deviation, so the *depth* of a modulation is the
  *level* of the modulator — and the level of the operator it is aimed at has
  nothing to do with it (§4.3).
* **The last line is the one the controllers share with the LFO.** The two of
  them are not two attenuations added up: they meet on one line, scaled by the
  operator's own `AMS` (§6.4-§6.5).

Two pieces of the picture are *not* in the diagram, because neither is an input.
A **continuous slider** adds nothing to an operator: it **moves one of the
parameters written above** — a ratio, an EG rate, a level — while a note sounds
(§6.6). A **sustain foot switch** delays release after key-up without
freezing an attack or decay already in progress (§6.7).

### 6.1 The operator's own envelope

One per operator, and it is the only thing *inside* the operator that changes
with time. It has four rates and four levels, its shape is not a parameter (the
law belongs to the instrument, never to the voice), and the `L` it aims at is one
of the levels that add up to the operator's level (§5). As a modulator it is the
timbre envelope, as a carrier the volume envelope — the manual's two sentences:

> When the operator is used as a carrier the envelope data determines the volume
> envelope of the note produced. When the operator is used as a modulator the
> envelope data determines the timbre envelope of the note produced.

The whole of it — the shape of the segments, the times in seconds, the maximum of
twelve minutes, the `L4 > 0` tail that keeps a voice busy — is
[`envelope-generator.md`](envelope-generator.md).

### 6.2 Velocity (`KVS` 0-7): the keyboard as a level input

The note has one velocity; each operator has its own sensitivity. A harder
strike can make a carrier louder or change a modulator's depth — the DX7II booklet states it as a rule, and the
DX7 manual as a consequence of the level chain:

> If a carrier operator is controlled by Velocity Sensitivity, the result is a
> change in volume; if a modulator operator is controlled by Velocity
> Sensitivity, the result is a change in timbre. — *Aftertouch booklet, Key
> Velocity*

The DX7 manual recommends allowing headroom (*Programming velocity
sensitivity*). **The stored `OL` is not a hard ceiling in Dexed.** With no
key scaling, `OL` 99 maps to 127 internal steps. At `KVS` 7, velocities
64, 98 and 127 add −14, 0 and +7 steps respectively, giving 113, 127 and
134 before the envelope. These are neither panel values nor measurements
of the keyboards. At `KVS` 0 all three strikes give 127.


The field, the sensor that feeds it, the two models' arithmetic, what it does to
the *times* of an envelope and the separate DX7II pitch EG velocity switch are
[`key-velocity.md`](key-velocity.md); what belongs here is where the term enters
the chain of §5, and the fact that the same number is a change of volume on a
carrier and of brightness on a modulator (§4.2).

### 6.3 The keyboard: level scaling and rate scaling

**Level scaling** is a per-operator curve of the level against the key. Yamaha's
own description (*Edit Mode*, `KEYBOARD LEVEL SCALING`):

> Permits raising or lowering the EG levels for keys to the left and right of any
> key specified as the "Break Point". This is basically a highly advanced version
> of the keyboard follower function found on some conventional synthesizers,
> permitting much finer scaling control.

Five parameters make it up: the **break point** (`BP` 39 = MIDI 60), two **depths**
(`LD`, `RD` — 0 is a flat curve, 99 the maximum) and two **curves**, each of them
one of the four the manual shows and names: 0 `−LIN`, 1 `−EXP`, 2 `+EXP`,
3 `+LIN`. The sign decides whether the level rises or falls going away from the
break point; the four curves differ in *shape*: in the model a linear side moves
the level by a constant amount per three keys, while an exponential side stays
near the break-point level for the first stretch and then moves faster
**[source: Dexed `ScaleCurve`, whose 3-key grouping is the granularity of the
field]**. How far each curve travels, and where it stops, are not in the manual
and the models do not agree on them: the repository's own reading of both curves,
key by key and depth by depth, is the subject of
[`keyboard-level-scaling.md`](keyboard-level-scaling.md) and of the command it
documents, `python3 -m dxconvey instrument scaling` (the model is hexter's, with the
measurements of Pinkston and Harrington behind it). Because it is
per operator, this is where a DX7 gets its "split-like" behaviour without a
split: a carrier that stays flat with a modulator that opens up in the treble is
one voice, six parameters at a time.
With zero left/right depth, the stored break point does not create a level curve.

**Rate scaling** (`RS` 0-7) is the same idea applied to the *speed* of the
envelope: the keyboard makes the EG faster going up, never slower, so the value
in the voice is the value of the low notes (the arithmetic and the times are in
`envelope-generator.md` §4). It is per operator, and it is the field that
separates a bass with a long decay from a treble with a short one — *"The EG for
each operator can be set for a long bass decay and short treble decay - as in an
acoustic piano"*. Note that the two scaling fields are not interchangeable:
**level scaling** moves the level the operator aims at, and therefore also the
distance it has to travel, and therefore the duration of its segments as well;
**rate scaling** changes the speed alone, so it changes the durations and touches
no level. Both are on every operator, and a voice normally uses them together.

**What a DX7II adds here [DX7II only]**: the `BP`/`LD`/`RD` curve above is still
there, and beside it the DX7II has **fractional key scaling**, per operator,
which replaces the coarse curve with a level for **each group of three keys**
(0-255 instead of 0-99):

> Fractional Scaling allows you to adjust the output level of each operator for
> three-note groups … the resolution of the level settings has been expanded from
> 0~99 to 0~255. — *DX7II FD/D Owner's Manual, Fractional Scaling*

The *flag* that says which operators use it lives in the voice's supplement; the
curve itself is a separate FKS record (which is why `convert` reports it as
"forced to normal", `dx7ii-to-dx7-conversion.md` §4.2).

### 6.4 The LFO: shared vibrato settings, a tremolo operator by operator (`AMS`)

The LFO makes vibrato and tremolo, and it reaches an operator in two ways that are
**not** symmetric:

* the **pitch** side uses **one sensitivity per voice**. The DX7 manual is explicit that this is not a
  per-operator setting: *"This value sets the modulation sensitivity for all
  operators"*. No operator can have its own vibrato depth;
* the **amplitude** side (LFO `AMD` × **amplitude modulation sensitivity, `AMS`**)
  **is per operator**, and it is what the field in the operator block is for:

  > Amplitude modulation sensitivity is variable from 0 to 3. Amplitude
  > modulation sensitivity is set independently for each operator. Applying
  > amplitude modulation to a modulator creates "wow" effects, while applied to
  > a carrier it results in tremolo effects. — *DX7 Operating Manual, MOD.
  > SENSITIVITY*

`AMS` is where a voice decides *which* operators the tremolo touches: only the
carriers (a level tremolo), or a modulator (the timbre pulsing), or both. The
range is **0-3 on a DX7** (a two-bit field in the voice record) and **0-7 on a
DX7II** (three bits per operator in the AMEM supplement); `convert` remaps 0-7 → 0-3 on the way to a DX7, rule R1
(`remapping-decisions.md`).

**The controllers do not make a modulation of their own: they move the depth of
this one.** A `pitch mod` assignment on the modulation wheel (or on the foot
controller, the breath, the after touch — `controllers.md` §11 for the wheel and
§12 for the destination) is *the depth of the LFO's pitch side*,
and an `amplitude mod` assignment is *the depth of its amplitude side* — the same
quantity `PMD` and `AMD` program in the voice:

> The amount of LFO modulation applied can be controlled using the modulation
> wheel, foot controller, breath controller or keyboard after touch once
> appropriate WAVE, SPEED, DELAY and KEY SYNC parameters are set. — *DX7
> Operating Manual, LFO*

and the programmed depth does not stop applying when a controller moves:

> The PMD function is separate from the effect of the controllers, and can be
> used to apply vibrato effects that are entirely independent of the controller
> settings. — *DX7 Operating Manual, LFO*, and the same sentence stands for
> `AMD` and its tremolo

So a voice has two ways to ask for vibrato and both are in play at once: the
`PMD` written in the voice, and the amount the controller adds beside it. Neither
of them works unless the *sensitivity* of that side is above zero, and there the
two sides part company — the pitch sensitivity is one number for the whole voice,
the amplitude one is per operator (§2):

> This parameter must be greater than 0 before any amplitude or pitch modulation
> can be applied. — *DX7 Operating Manual, MOD. SENSITIVITY*

That warning is the most common reason a programmed controller seems dead: with
the pitch sensitivity at 0 no controller can make a vibrato, and with the
operator's `AMS` at 0 no controller can make a tremolo *or* an EG bias (§6.5).

Three details from the models, all of them **[open]** on hardware. **The two
contributions are combined by taking the larger, not by adding them**: the model
computes `pitch_mod = max(PMD path, controller path)` on the pitch side and
`amd_mod = max(AMD path, controller path)` on the amplitude side, and the same
maximum applies across the controllers themselves (`applyMod`: `amp_mod =
max(amp_mod, cc × range/100)`), so two controllers assigned to the same
destination do not add up either. A real DX7 could just as well sum them — the
manual's *"separate from the effect of the controllers"* fits both readings — and
nobody here has measured it. **The modulation only lowers the level** (the
operator's programmed level is its peak and the LFO carves it down — the
amplitude is subtracted in the log domain), and the LFO tremolo and the
controller EG bias share that one path, the **larger** of the two being applied
rather than their sum **[source: Dexed's `amd_mod = max(…)`]**. The DX7II
booklet's own sentence points the same way (*"EG Bias operates in conjunction
with the Amplitude Modulation Sensitivity setting for each operator"*), which is
also why an operator with `AMS` = 0 ignores both. **Dexed bypasses LFO pitch modulation in fixed mode**: what it is handed is the fixed
frequency plus the pitch bend and the master tune, with no LFO, no pitch EG and
no portamento **[source: Dexed `dx7note.cc`; open on hardware]**.

The LFO itself — its six waveforms, speed, delay, the key sync bit and the
single/multi mode a DX7II adds (the manual calls it *LFO Mode*, the SysEx list
calls the same address *LFO trigger*) — is the subject of [`lfo.md`](lfo.md).
What belongs here is only the interface: **an
operator has one LFO input, its amplitude, scaled by `AMS`; the pitch input is
not an operator's property — and both are depth controls the six controllers of
§6.5 are wired into.**

### 6.5 The controllers: five destinations, and where the ranges live

> **In a player's words.** The controllers are what you move while you play —
> the wheel, the pedals, the breath, the pressure on the keys — and not one of
> them reaches an operator. Each is *assigned* to a destination, and the
> destination is what reaches: the vibrato's depth, the tremolo's depth, the
> level (EG bias) or — only on a DX7II — the volume and the pitch.

**The five destinations.** Three exist on both machines. **[DX7II only]**
Volume acts on the voice output, not on modulation depth. Pitch bias acts on
note pitch, not just on carriers. (See `controllers.md` §3 for which
controller can be assigned to what, and where the range of each lives. Three of
those controllers are worth a section of their own over there — after touch
`controllers.md` §10, the modulation wheel §11, and the `pitch mod` destination
itself §12.)

| destination | what it moves | which operators | machine |
| --- | --- | --- | --- |
| **`pitch mod`** | the depth of the LFO's pitch side, i.e. the vibrato (§6.4) | shared sensitivity; ratio mode in Dexed | [both] |
| **`amplitude mod`** | the depth of the LFO's amplitude side, i.e. the tremolo (§6.4) | all six, and then each one in proportion to its own `AMS` | [both] |
| **`EG bias`** | a live offset on the level of every operator, taken from the programmed level: a swell on a carrier, a wah on a modulator (in the model it only ever takes level away, §9) | only those whose `AMS` is above zero | [both] |
| **`volume`** | the output level of the voice | the whole voice | [DX7II only] |
| **`pitch bias`** | an offset on the pitch of the note away from its centre | note pitch; fixed response unverified | [DX7II only] |

Two of the three shared destinations are not a modulation of their own but
**the depth of the LFO**, which is why a `pitch mod` or `amplitude mod`
assignment does nothing at all when the sensitivity of that side is zero (§6.4).
The third, **EG bias**,
is the only one that reaches an operator's *level* directly, and the DX7 manual
(*Function Mode*) describes it as the third destination of every controller,
next to the LFO's pitch and amplitude:

> When EG BIAS is ON, volume or brilliance (wow) variation effects can be added
> with the controllers by varying the level of each operator's envelope
> generator. … Applying EG BIAS to a modulator results in brilliance effects,
> while applied to a carrier it results in volume variation effects. In some
> cases, if the carrier sensitivity is maximum and the controller is set to its
> minimum, no sound will be produced.

Two responsibilities come with it: it is *scaled by `AMS`* — the manual's
footnote is unambiguous, *"These parameters will have no effect if … the
AMPLITUDE MODULATION SENSITIVITY of the voice used are zero"* — and it is **not
the LFO**: *"The LFO has no effect on EG Bias"* (Aftertouch booklet), it is the
controller's own amount, of range 0-99.

Where those amounts live is the one structural difference that matters to a
programmer, and it is a difference of *scope*:

| | DX7 | DX7II |
| --- | --- | --- |
| the controllers there are | 4: modulation wheel, foot controller 1, breath, after touch | 6: those four, plus foot controller 2 and the MIDI in controller |
| destinations | 3, the same three for all four | wheel: the shared three; foot 1, foot 2 and MIDI add volume; breath and after touch add pitch bias |
| where their ranges live | **function parameters 70-77** of the instrument: one range (0-99) and one 3-bit assignment (pitch mod / amplitude mod / EG bias) for each controller | in the **voice** itself, in the 35-byte supplement: one range per destination, per voice |
| who shares them | *"Function parameters are memorized and maintained even when power to the DX is cut off. Unlike voice data, however, function parameters cannot be saved in internal or external memory"* — **one set for the whole instrument**, 32 voices | each voice carries its own, so a performance can program them per voice |

The byte-level version of that table is `dx7ii-sysex-format.md` §6 (AMEM offsets 9–23 and 26–33);
`show portability FILE` explains the transfer voice by voice, and the recomposition rules for
a DX7 are `dx7ii-to-dx7-conversion.md` §4.1.  The counts of the patches a lab may
hold — which controller its voices program, and by how much — are kept beside the
corpus they describe, not in this document, which is about the instrument.


### 6.6 The continuous sliders: one parameter, under a hand [DX7II only]

> **In a player's words.** A slider can change a parameter directly as you
> play. For example, sweep a modulator's coarse frequency to move the sidebands
> rather than use the modulation wheel to bring in vibrato.

The DX7II manual (p. 39) lists **105 parameter targets** for `CS1` and `CS2`,
plus a separate `No effect` setting. **84 targets** address an individual
operator: 14 parameters × 6 operators.

| assignable to CS1/CS2, per operator | the parameter |
| --- | --- |
| level | output level (`Total level`), `AMS` |
| envelope | `L1`-`L4`, `R1`-`R4` |
| frequency | coarse, fine, detune |
| sensitivity | key velocity |

The remaining 21 targets are not specific to one operator: feedback level,
algorithm, LFO speed/delay/wave/`PMD`/`AMD`/pitch sensitivity, portamento time,
pitch EG rates and levels, dual detune, pan, balance and total volume.

The assignment lives in the **performance**, not in the voice, and the official
example is the one worth remembering:

> CS1 is set to control the Coarse Frequency of operator 5; this allows you to
> change the timbre and create a "filter sweep" effect. CS2 is set to control the
> EG Rate 1 of operator 1; this allows you to control the initial attack of the
> voice. — *Aftertouch booklet, Advanced Controller Usage*

The sweep is an analogy, not a filter. A slider can also target `AMS` or an
LFO parameter. Changing `AMS` changes how an operator responds to modulation;
it does not generate tremolo. Real-time control does not imply a write to
voice memory. The DX7 lacks these performance assignments but supports MIDI
parameter changes. How an EG rate edit affects a note already sounding is a
separate question (`envelope-generator.md` §9).

Two records are involved (`performance-display.md` §6.3; `controllers.md` §6):

* **which of the two voices it moves.** `CS1` and `CS2` are not a property of a
  voice: beside the parameter index the performance holds a four-bit mask, one
  bit per slider per voice, so a dual performance can put `CS1` on both voices
  and `CS2` on voice A alone. In a single performance the B bits do nothing and
  the sheet says `on A`;
* **Foot Controller 1 as CS1.** The **voice supplement** stores `FCCS1`
  (byte 34 bit 3, address `0x18 49`). In Performance Mode only, the pedal can
  control the same parameter as `CS1`, not a third independent target. `show performance FILE.syx --sheet` explains active
  assignments and stored routing without claiming verified target reconstruction.


### 6.7 Foot switches: sustain, glide and selective hold

**Sustain postpones release; it does not freeze the envelope.** If the key
comes up during the attack, the envelope can still progress towards `L1`,
`L2` and `L3`. A sound that decays to silence can die away with the pedal down.

| what the switch is assigned to | what it does to an operator | machine |
| --- | --- | --- |
| `SUS` sustain | delays the start of `R4` after key-up; sustained notes can consume polyphony | [both] |
| `POR` portamento | enables glide while pressed (§3.5) | [both] |
| `KHLD` key hold | sustains only notes held when the pedal goes down, like sostenuto; later notes release normally | [DX7II only] |
| `SFT` soft | Softens timbre and volume over the programmed 0-7 range. | [DX7II only] |

**[DX7II only]** In Performance Edit, `FS1` is dedicated to sustain; `FS2`
selects one of the four functions above. In Dual and Split each switch can
address A, B or both. The packed performance stores `FS1` routing at offset 9,
`FS2` function at 10 and `FS2` routing at 11. These are not voice parameters.
See `controllers.md` §5 for MIDI control changes 64–67. EG forced damping
concerns voice allocation, not pedal assignment (`polyphony.md`).

### 6.8 Who reaches what: the summary

| reaches … | the controls |
| --- | --- |
| **one operator only** | its 21 parameters (§2): EG, keyboard level and rate scaling, `KVS`, `AMS`, `OL`, ratio/detune/mode, and — on a DX7II — a `CS1`/`CS2` assignment aimed at one of 84 of them |
| **note/voice scope, with fixed-mode exceptions** | transpose, pitch EG, pitch bend, portamento, master tune, micro tuning, LFO pitch modulation and controller pitch paths; unison detune acts on allocated copies |
| **the level of every operator that has `AMS` > 0** | the LFO's amplitude modulation, its *depth* moved by the controllers' `amplitude mod`, and the controller EG bias — one shared path, per-operator sensitivity |
| **the whole voice** | the algorithm and its carrier compensation, the feedback amount, the oscillator key sync, the LFO itself, and on a DX7II the `volume` destination of a controller |

---

## 7. DX7 and DX7II at the operator

The core is the same, and Yamaha says so in one line:

> The basic Voice of the new DX is almost exactly the same as that of the
> original DX7. — *DX7II FD/D Owner's Manual*

Field by field, for the operator:

| the operator | DX7 | DX7II |
| --- | --- | --- |
| the 17-byte block: EG, `BP`/`LD`/`RD`/`LC`/`RC`, `DET`, `RS`, `KVS`, `OL`, `FC`, `FF`, `M` | yes | **identical** — the supplement adds fields, it rewrites none [verified byte by byte against Dexed] |
| `AMS` | 0-3 (two bits in the voice) | 0-7 (three bits in the supplement) |
| key level scaling | the `BP`/`LD`/`RD` curve | the same, **plus** fractional key scaling per operator (0-255 per group of three keys) |
| continuous slider assignments | no `CS1`/`CS2` | 105 targets, including 14 per operator (84 total); Foot Controller 1 can follow `CS1` (§6.6) |
| controllers | 4, as function parameters of the instrument: one range (0-99) and a 3-bit assignment each | 6, per voice, and the ranges are one per destination (§6.5) |
| destinations of a controller | 3: pitch mod, amplitude mod, EG bias | 5: those three, plus `volume` and `pitch bias` (§6.5) |
| pitch EG span | 8 octaves (±4) | 8, 4, 1 or ½ octave, in the supplement |
| random pitch fluctuation, pitch bias | — | present |
| unison detune | — | present (a performance/voice mode) |
| LFO key handling | LFO key sync | key sync plus supplementary single/multi trigger mode |
| the algorithms, the feedback, the key sync, the transpose, the pitch EG levels | unchanged | unchanged |

What the *chips* do with these fields is not the same, and it is worth stating
plainly: the DX7 draws the envelope with the **YM21290 EGS** beside the
**YM21280 OPS**, the DX7II with the **YM3609 EGM** and the **YM2604 OPS2**
(`envelope-generator.md` §5.2 lists the sources). *"The same operator"* here is a
statement about the parameter set and about the models everyone uses, not a
measurement of a DX7II — §9 keeps the point open.

**On the way back to a DX7.** Operator parameters are retained except the packed
AMS bits when R1 requires remapping. What cannot travel is everything the DX7II keeps beside
it, and the conversion has a rule for each: `AMS` 0-7 is **remapped** to 0-3
(R1), fractional key scaling is **forced to normal** and named in the register,
R3 **proposes** four instrument-wide range/assign pairs for the shared
controller paths (eight DX7 function parameters, not voice bytes; §6.5), and the `CS1`/`CS2` assignment is a performance property that has no
place to go. The rules and the reasons are in
[`dx7ii-to-dx7-conversion.md`](../tool/dx7ii-to-dx7-conversion.md) and
[`remapping-decisions.md`](../tool/remapping-decisions.md); `dxconvey convert` prints
them per voice.

---

## 8. What a corpus of patches does with it

The counts of the patches a lab may hold — how many voices program this and
how they do it — are kept beside the corpus they describe, not in this
document, which is about the instrument.
## 9. What is not verified

1. **No measurement of a DX7II.** The two machines' chips are different (§7);
   everything here that is about *sound* rather than about *bytes* comes from a
   DX7 (the models, the die analysis) or from Yamaha's own text.
2. **The modulation depth in absolute terms.** The phase units in §4.3 do not
   establish the modulation index of a real DX7 at `OL` 99.
3. **The AM / EG bias law.** The DX7II booklet links EG bias to `AMS`.
   Dexed takes the larger attenuation instead of summing both contributions; the exact
   arithmetic and its direction are not verified against hardware. The same
   question hangs over the *pitch* side (§6.4), where the model also takes the
   larger of the `PMD` contribution and the controllers' and the larger of two
   controllers between them, while the manual's *"separate from the effect of the
   controllers"* is equally consistent with the two adding up.
4. **The DX7II `AMS` 0-7.** That the field has three bits is verified; that the
   eight steps are a linear extension of the DX7's three, and what a rescale to
   0-3 should preserve, is a choice (rule R1), not a measurement.
5. **The velocity curve and the detune step.** Both numbers are the models' —
   Dexed's fit for the first, and for the second a measurement on one DX7 mk1
   compared with Dexed's ratio-mode fit — and neither is a measurement of ours;
   [`key-velocity.md`](key-velocity.md) §8 and [`detune.md`](detune.md) §4/§10
   keep the two questions, with the sources and the factors between them.
6. **The granularity of the level scaling curve.** That the scaling moves in
   groups of three keys is read out of the implementations, and the manual shows
   the four curves without publishing the numbers of any of them; how far each
   curve travels is a question of its own, owned by
   [`keyboard-level-scaling.md`](keyboard-level-scaling.md), and this document
   takes no position on it.
7. **Representable out-of-range fields** are not evidence of a documented
   instrument response. A positive scaling curve can add level to nominal OL 0;
   preserve the distinction between the stored field and effective level.
8. **The detune of a fixed-frequency operator**, where Dexed and hexter
   disagree and the hardware response is unverified
   (`dx7ii-sysex-format.md` §5.1).
9. **What a fixed-frequency operator follows.** The model hands it the pitch bend
   and the master tune but not the LFO, the pitch EG or the portamento (§6.4).
   Whether a real DX7 sends those three to a fixed operator is not measured here,
   and the audible effect depends on routing and modulation depth
   (`controllers.md` §12 has the reading of the one implementation that can be
   read, and what it does to a voice whose carriers are fixed).
10. **A DX7II controller with several destinations.** On a DX7 one range governs
   the destinations its 3-bit assignment switches on; on a DX7II each destination
   has a range of its own, so a wheel with pitch mod 51, amplitude mod 45 and EG
   bias 61 is three depths at once. For this example `dxconvey` proposes range 61
   with all three destinations enabled. Taking the maximum is a conversion
   policy (R3 in `remapping-decisions.md`), not Yamaha hardware behaviour.
   A separate question concerns the DX7II `volume` destination: what it scales in a dual performance (the voice it is assigned
   to, or the output) is not documented here.

---

## 10. Sources

**Yamaha**

* **DX7 Operating Manual**, *FM Tone Generation*: the definition of an operator,
  its three inputs (pitch frequency data, modulation data, envelope data), the
  carrier/modulator sentences, *"the last operator in a chain of two or more
  operators is the carrier"*, the carrier-with-carrier example (an organ).
  [text version in the manual library](https://usa.yamaha.com/support/manuals/index.html?c=music_production&k=dx7&l=en),
  transcription: [chipple.net, FM Tone Generation](https://www.chipple.net/dx7/english/fm.tone.generation.html).
  **[official]**
* **DX7 Operating Manual**, *Edit Mode*: `OSCILLATOR` (mode/sync, the ratio and
  fine sentences, detune), `KEYBOARD LEVEL SCALING`, `KEYBOARD RATE SCALING`,
  `OPERATOR` (output level, the 1/2-1/6 note, the `+LIN`/`+EXP` warning, key
  velocity sensitivity), `MOD. SENSITIVITY` (pitch for all operators, amplitude
  per operator, *"This parameter must be greater than 0 before any amplitude or
  pitch modulation can be applied"*), `LFO` (`PMD` and `AMD` *"separate from the
  effect of the controllers"*, the six waveforms, speed, delay, key sync),
  `EG`, `PITCH EG`, `FEEDBACK`. Transcription:
  [chipple.net, Edit Mode](https://www.chipple.net/dx7/english/edit.mode.html);
  scans: [manualsonline, p. 29-30](https://kitchen.manualsonline.com/manuals/mfg/yamaha/dx7.html?p=29)
  and [p. 50](https://kitchen.manualsonline.com/manuals/mfg/yamaha/dx7.html?p=50)
  (velocity sensitivity). **[official]**
* **DX7 Operating Manual**, *Function Mode*: the four controllers, their ranges
  and assignments (*"RANGE"*, *"PITCH"*, *"AMPLITUDE"*, *"EG (ENVELOPE
  GENERATOR) BIAS"*), *"The amount of LFO modulation applied can be controlled
  using the modulation wheel, foot controller, breath controller or keyboard
  after touch once appropriate WAVE, SPEED, DELAY and KEY SYNC parameters are
  set"*, EG bias, and *"function parameters cannot be saved in internal
  or external memory"*. Transcription:
  [chipple.net, Function Mode](https://www.chipple.net/dx7/english/function.mode.html).
  **[official]**
* **DX7 MIDI Data Format Sheet** (Ewan A. Macpherson's transcription, the same
  text Dexed ships): the 21 VCED parameters of one operator with their ranges,
  and the packed VMEM layout of the 17-byte block
  ([abdn copy](https://homepages.abdn.ac.uk/d.j.benson/pages/dx7/sysex-format.txt)).
  **[transcription]**
* **DX7II FD/D Owner's Manual**: *"The basic Voice of the new DX is almost
  exactly the same as that of the original DX7"*; the voice edit parameters, the
  `AMPLITUDE MODULATION SENSITIVITY` line, the voice controller ranges
  (mod wheel, foot 1, foot 2, breath, after touch, MIDI), the `CS1`/`CS2` list of
  105 assignable parameters with the 14 per operator, *Foot Controller 1 Used as
  `CS1`* (the `FCCS1` bit of the supplement, address `0x18 49`), and *Fractional
  Scaling* (3-note groups, 0-255). [PDF](https://spectralplex.com/wp-content/uploads/2019/07/dx7IId-synthesizer-manual.pdf),
  [Yamaha library](https://usa.yamaha.com/files/download/other_assets/7/320817/DX7IIE.PDF),
  [foot switches, p. 38](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=44),
  [sliders, p. 39](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=45),
  [Foot Controller 1, p. 53](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=58).
  **[official]**
* **Aftertouch supplemental booklets** (Yamaha's own DX7II series):
  *Advanced Controller Usage* — EG bias, *"EG Bias operates in conjunction with
  the Amplitude Modulation Sensitivity setting for each operator"*, the
  carrier/modulator rule for velocity,
  after touch and breath ranges, the `CS1` "Coarse Frequency of operator 5 → filter
  sweep" example ([PDF](http://www.keyops.com/aftertouch/DX_Supplemental_Booklets/07_Advanced_Controller_Usage.pdf));
  *Realtime Parameter Change* — what `CS1`/`CS2` are (a parameter moved, not a
  modulation added), that the assignment is a
  performance parameter, 105 FM parameters
  ([PDF](http://www.keyops.com/aftertouch/DX_Supplemental_Booklets/08_Realtime_Parameter_Change.pdf)).
  **[official]**

**The chip, die level**

* Ken Shirriff, [*Yamaha DX7 chip reverse-engineering, part 4: how algorithms are
  implemented*](http://www.righto.com/2021/12/yamaha-dx7-chip-reverse-engineering.html)
  **[analysis, die-level]**: the 96 phase accumulators processed one operator per
  clock (OP6 first, 49,096 Hz), phase modulation and not frequency modulation
  (*"the underlying frequency of the oscillator stays the same during
  modulation, but the phase is changed"*), the modulation selector (`SEL=1` a
  single modulator, `SEL=2` the summed bus, `SEL=4`/`SEL=5` the feedback), and
  the **COM** compensation of the carriers (*"the levels of output oscillators in
  algorithm #32 are scaled by 1/6"*, implemented as a logarithmic value added to
  the envelope).
* Ken Shirriff, [*part 3: the log-sine ROM*](http://www.righto.com/2021/12/yamaha-dx7-reverse-engineering-part-iii.html)
  **[analysis, die-level]**: the sine stored as `−log2(sin)` (1024 values of 14
  bits, a quarter wave plus symmetry, delta-encoded into 5,344 ROM bits), the
  adder that *"adds the envelope value to scale the signal level, taking
  advantage of the logarithmic representation"*, and the exponential ROMs that
  turn it back into a linear amplitude.
* **DX7 & DX9 Service Manual** **[official]**: the OPS/EGS pair (YM21280 /
  YM21290) and the operator cycle (*"The OPS permits combining the 6 operators in
  32 different combinations"*).

**Models and emulations** (listed as evidence, not as dependencies)

* **Dexed / music-synthesizer-for-android** (Apache-2.0): [`source/msfa/dx7note.cc`](https://github.com/asb2m10/dexed/blob/master/source/msfa/dx7note.cc)
  and [`env.cc`](https://github.com/asb2m10/dexed/blob/master/source/msfa/env.cc)
  — the level chain of an operator as the model computes it
  (`Env::scaleoutlevel(OL) + ScaleLevel(…) + ScaleVelocity(…)`, clamped twice),
  the two doors of §6 (`pitch_mod = pitchenv_.getsample() + max(pmod_1, pmod_2)`
  for ratio mode, `level -= ldiff` after the envelope for the amplitude
  side), the two contributions of the LFO to the amplitude
  (`amd_mod = max(amod_1, amod_2)`, then `max((1<<24) - amod_3, amd_mod)` with
  the controller EG bias), the fixed-frequency operator that is handed
  `basepitch + pitch_base` alone (pitch bend and master tune, no LFO, no pitch
  EG, no portamento), `ScaleCurve`/`ScaleLevel` (the four curves, the 3-key
  grouping), `ScaleRate` (keyboard rate scaling), `osc_freq` (the fixed-frequency
  formula and the detune step), `velocity_data`/`ScaleVelocity`,
  `ampmodsens_[op] = ampmodsenstab[byte & 3]` (the two-bit `AMS` of a DX7);
  `source/msfa/controllers.h` — one `FmMod` per controller (a `range` and the
  three flags `pitch`, `amp`, `eg`), `applyMod` with
  `total = cc × range/100` and a `max` per destination, and `eg_mod = 127` when
  no controller is assigned to EG bias;
  `source/msfa/fm_op_kernel.cc` and `sin.h` — `Sin::lookup(phase + input)`, a
  1024-entry table and a 24-bit phase word per cycle, the unit conversion
  used in §4.3. **[tool, primary evidence]**
* **Chowning, *The Synthesis of Complex Audio Spectra by Means of Frequency
  Modulation* (1973)** **[source]**: the sideband rule of §3.1 — `fc ± n·fm` —
  and the relation between frequency ratios and harmonic spacing. The same paper is quoted in `envelope-generator.md` §3 for the shape of
  the segments.

**This repository**

* `dx7ii-sysex-format.md` §5 (the 17-byte operator block and the per-operator
  field table), §5.1 (fixed frequency in hertz, the detune of a fixed operator
  left open) and §6 (the supplement: `AMS` 0-7, the scaling mode bit per
  operator, the six controllers with the destinations listed for each). **[verified]**
* `envelope-generator.md` §2 (the level scale in dB, the output level and the EG
  levels adding up, the floor), §4 (rate scaling), §6 (carrier against
  modulator), §7 (the per-operator table of what changes on a DX7II, and the
  amplitude-envelope model). **[verified]**
* `dx7-algorithms.md` (the carriers, the modulators, the depth of each operator
  in the 32 algorithms, and the four-operator machines that give the modulators
  two more bits of depth), `feedback.md` §4 (why a loop cannot self-oscillate:
  the oscillator always runs, the envelope is the gate),
  `lfo.md` (the oscillator behind the *AM / EG bias* line of §5: its six
  waveforms, what a speed is worth in hertz, and what the delay does to the
  first second of a note),
  `sound-description.md` §3.3 (the slow-modulator threshold in Hz),
  `performance-display.md` §6.3 (the two continuous sliders: the 105 codes, the
  four-bit assign mask),
  `dx7ii-to-dx7-conversion.md` §4 and `remapping-decisions.md` (rules R1, R2 and
  R3, the recomposition of the controller ranges into the DX7's function
  parameters).
* `dxconvey/dx7.py` (`decode_voice`, `AMEM_FIELDS`, `fixed_frequency`),
  `dxconvey/sounds.py` (the ratio, the fixed-modulator rule) and
  `dxconvey/scaling.py` (the keyboard level scaling curves) — the code the counts
  of §8 are computed from, and the sheets of §0's commands.
