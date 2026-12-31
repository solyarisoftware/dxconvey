---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Controller sources, destinations, ranges and conversion boundaries."
verification: "Local implementation, tests and cached manual passages reviewed."
limitations: "Controller-response curves and intermediate pitch-bias calibration are unmeasured."
---

# The controllers — the wheel, the pedals, the breath, the pressure and MIDI

On a **DX7**, changing voices leaves the wheel, pedal, breath and after touch
assignments alone. On a **DX7II**, the same gesture can produce vibrato on one
voice and a swell on the next. Check the voice for controller ranges and the
performance for foot switch and slider assignments.

> The DX is designed to operate with many controllers, each of which can be set
> to perform one of a number of different effects. The settings for these
> controllers can be different for each Voice Memory or Performance Memory. —
> *DX7II FD/D Owner's Manual, p. 15*

That last sentence is the whole difference between the two machines, and the
manual states it again, more precisely, in the voice chapter:

> The original DX7 separated its operational parameters into two groups: Voice
> data and Function data. Voice data encompassed all parameters used to create a
> Voice, and Function data involved settings for the various performance
> Controllers. **The DX7 only had memory to store one set of Function settings,
> so all Controllers operated in the same way for all Voices.** In the new DX,
> Function data has been replaced by Voice Effect data … This Voice Effect data
> can be adjusted as part of each Voice Memory — **this means that each Voice can
> have its own Controller settings.** — *DX7II FD/D Owner's Manual, p. 53*

So this document is about the left half of that chain: **what you move**, what
each thing can be assigned to, and where the assignment lives. What a
destination then does to an operator — and the fact that two of them are the
*depth* of the LFO rather than a modulation of their own — is
[`operators.md`](operators.md) §6.4-§6.5; here the same five destinations are
seen from the other side, the controller's.

**What belongs to another document.** This one deliberately stops where the
neighbouring files start:

| the subject | the document |
| --- | --- |
| what a destination does to an operator: the level chain, `AMS`, why the tremolo and EG bias share one path | [`operators.md`](operators.md) §5, §6.4-§6.5 |
| the five destinations, and the reach of each (one operator, all six, the voice) | [`operators.md`](operators.md) §6.5, §6.8 |
| the delay and the waveforms of the thing two of the destinations drive | [`lfo.md`](lfo.md) §4-§5 |
| the foot switch as it reaches an envelope, and what a held pedal costs in voices | [`operators.md`](operators.md) §6.7, [`polyphony.md`](polyphony.md) |
| Continuous-slider parameter codes and A/B assignment | [`performance-display.md`](../tool/performance-display.md) §6.3 |
| the bytes: the 35-byte DX7II supplement (offsets 9–23 and 26–33, `FCCS1` at 34) and the DX7 function parameters | [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §5-§6 |
| what a conversion does with ranges that have no destination on a DX7 (rule R3) | [`dx7ii-to-dx7-conversion.md`](../tool/dx7ii-to-dx7-conversion.md) §4.1, [`remapping-decisions.md`](../tool/remapping-decisions.md) |
| the third space the DX7's function parameters live in | [`dx7-voice-as-pivot.md`](dx7-voice-as-pivot.md) §4.2 |
| the one performance-level thing that reads a controller of *another* kind: the pan, and its own `LFO / velocity / key` assign | [`panning.md`](panning.md) §1 |
| the words a classifier puts on a voice that moves: `#vibrato`, `#tremolo`, and the `EG bias` note of a sheet | [`sound-description.md`](../tool/sound-description.md) §3.2 |

**How the two machines are marked.** **[DX7II only]** means the DX7II FD/D has it
and a DX7 has not; **[both]** is written where a reader has a reason to suspect a
difference. The rest holds for the two machines in the same way. The tags on the
evidence are the repository's usual ones: **[official]** Yamaha documentation,
**[source]** another reference, **[verified]** checked against the real dumps,
**[open]** still a hypothesis.

**Where to see one.** `python3 -m dxconvey show portability FILE.syx --slot N`
explains the non-default controller settings and what a DX7 voice file can carry;
`python3 -m dxconvey show performance FILE.syx --sheet`
prints the `sliders`, `switches` and `volume` lines, i.e. what the two
continuous sliders move and what the two foot switches do;
`python3 -m dxconvey convert` recomposes the ranges into the DX7's function
parameters and says so in its register. There is no `dxconvey controller`
command: the facts are in those sheets, and this document is the reference that
reads them together.

---

## 0. For a player: what you plug in

| what you touch | a DX7 | a DX7II | what it is |
| --- | --- | --- | --- |
| the **pitch bend wheel** | yes | yes | the wheel at the far left: a bend of up to an octave, in steps you set (§7) |
| the **modulation wheel** | yes | yes | the wheel beside it: vibrato, tremolo or EG bias, by assignment |
| **after touch** | yes | yes | pressing the keys *after* they are down: the same three destinations, played with the hand |
| the **breath controller** | yes (BC-1) | yes (BC-1) | a small jack to the left of the phones plug: *"you must hold down keys and blow into the Breath Controller"* — a voice relying on breath for carrier level may be silent without it |
| **foot controller 1** | yes (FC-3A, FC-7) | yes | a continuous pedal: on a DX7II it can also be handed to `CS1` (§6) |
| **foot controller 2** | — | yes | a second continuous pedal, *"most often used as a volume pedal, but other effects are possible"* |
| the **data entry slider** | yes | yes | the front-panel slider: on both machines it is a *panel* control, and on a DX7 it is also one of the MIDI controllers (CC 6, §8) |
| **sustain foot switch** | dedicated input | FS 1 | sustain; on the DX7II select A, B, both or neither (§5) |
| **second foot switch** | dedicated portamento input | FS 2 | four selectable functions on the DX7II (§5) |
| the **continuous sliders** `CS1`/`CS2` | — | yes | two sliders beside the volume slider: each controls one selected target while you play (§6) |
| **MIDI in** | through the four controllers | a controller of its own | CC 1, 2, 4, after touch, the pedals — and on a DX7II a sixth controller with ranges of its own (§8) |

Two things are worth knowing before the tables, because they are the two reasons
a programmed controller does nothing:

* **A controller is a source. Check the sensitivity of its destination.** The
  pitch and amplitude sides of the LFO are multiplied by the voice's pitch
  sensitivity and by each operator's `AMS`: with those at zero the controller has
  no path to anything (`operators.md` §6.4-§6.5). The manual's own footnote says
  it twice: *"These parameters will have no effect if the PITCH MODULATION
  SENSITIVITY or the AMPLITUDE MODULATION SENSITIVITY of the voice used are
  zero"*;
* **A DX7 controller range of 0 is off.** For DX7II pitch bias, neutral is 50 (§3). *"Range can be set from 0 to 99. No effect is produced
  with a 0 setting, and a setting of 99 produces maximum effect"* (DX7 manual,
  Function Mode).

---

## 1. The chain: from a hand to an operator

```text
   from a hand to an operator: available paths (see §2 for allowed combinations)
   ──────────────────────────────────────────────────────────────────────────────
   the controller       its range, and where it lives  the destination
   ┌──────────────┐     ┌──────────────────┐    pitch mod  ──►  LFO pitch depth
   │ mod wheel    │     │ DX7: one range   │    ampl mod   ──►  LFO amplitude depth
   │ foot ctrl 1  │     │ per controller   │    EG bias    ──►  the operators' level
   │ foot ctrl 2  │──►  │ DX7II: per voice │──► volume     ──►  the voice output
   │ breath       │──►  │ and destination  │──► pitch bias ──►  note pitch
   │ after touch  │     │                  │
   │ MIDI in      │     └──────────────────┘
   └──────────────┘
   ┌──────────────┐
   │ CS1 · CS2    │                             one selected parameter per slider
   │ (FC1 as CS1) │                             with performance routing (§6)
   └──────────────┘
   volume and pitch bias are [DX7II only]: a DX7 has the other three destinations.
```

Read the diagram as three facts. The **destination decides what is reached**, not
the controller: each DX7II controller can be assigned to its listed destinations — three for
the modulation wheel, four for each of the other five paths. The destination
sets the scope: note pitch, operators with `AMS` above zero or voice output
(`operators.md` §6.8). The **range is per destination and per voice on a DX7II**,
and one set for the whole instrument on a DX7: that is §4. And the **sliders go
around the chain**: they do not add a modulation, they control a parameter in real time
(§6).

---

## 2. The controllers, one by one

Each row starts with **pitch modulation, amplitude modulation and EG bias**, in
that order. The last field, where present, is the extra DX7II destination.
Offsets are decimal and zero-based; parameter change addresses are hexadecimal.

| source | DX7 range/assign | DX7II AMEM | DX7II ACED | address in group `0x18` | extra destination | machine |
| --- | --- | --- | --- | --- | --- | --- |
| modulation wheel | 70/71 | 9–11 | 23–25 | `17–19` | — | [both] |
| foot controller 1 | 72/73 | 12–15 | 26–29 | `1A–1D` | volume | [both] |
| breath controller | 74/75 | 16–19 | 30–33 | `1E–21` | pitch bias | [both] |
| after touch | 76/77 | 20–23 | 34–37 | `22–25` | pitch bias | [both] |
| foot controller 2 | — | 26–29 | 39–42 | `40–43` | volume | [DX7II only] |
| assignable MIDI in | — | 30–33 | 43–46 | `44–47` | volume | [DX7II only] |

Both instruments also receive ordinary MIDI controller messages (§8).
* **The DX7II's controllers are per voice, and the manual names the group** it
  lives in: the *Voice Effect data*, adjusted with the voice-edit buttons 24-26 —
  *"Most of the Voice Effect parameters are exactly the same as the Function
  parameters of the original DX7"* (p. 53).
* **Two of the DX7II's controllers are not in the voice at all**: the foot
  switches and the continuous sliders are adjusted in **Performance Edit Mode**
  — *"The settings for Footswitches 1 and 2 and Continuous Sliders 1 and 2 are
  adjusted in Performance Edit Mode, using button 27. (The other controller
  settings are accessed in Voice Edit Mode.)"* (p. 38). A file can therefore hold
  a voice with programmed breath response and a performance that also says what
  the sliders do, and the two are stored in different records
  (`dx7ii-sysex-format.md` §5-§6).
* **After touch has its own pair on the DX7**, independent of the wheel (§10).

---

## 3. The five destinations

| destination | what it moves | which operators | machine |
| --- | --- | --- | --- |
| `pitch mod` | the depth of the LFO's pitch side, i.e. the vibrato's depth | note pitch; see §12 for fixed mode | [both] |
| `amplitude mod` | the depth of the LFO's amplitude side, i.e. the tremolo's depth | all six, then each one in proportion to its own `AMS` | [both] |
| `EG bias` | an offset on the level of every operator: a swell on a carrier, a wah on a modulator | only those whose `AMS` is above zero | [both] |
| `volume` | the output level of the voice | the whole voice | [DX7II only] |
| `pitch bias` | an offset on the pitch of the note away from its centre | note pitch; fixed response unverified | [DX7II only] |

The three shared ranges and the DX7II volume range run from 0 to 99.
`PMS` gates LFO pitch modulation; `AMS` gates amplitude modulation and EG bias
per operator. Modulating a modulator can change timbre rather than loudness
([`operators.md`](operators.md) §6.4–6.5).

**[DX7II only]** Pitch bias sets a controller-driven pitch change, not an LFO
oscillation. Yamaha lists 0–100, with 50 neutral (`BCPB`, `ATPB`, technical booklet p. 18); a non-neutral setting alone does not
prove an offset on an untouched note.

---

## 4. Where the settings live: one set, or one per voice

This is the structural difference, and it is a difference of *scope*:

| | DX7 | DX7II |
| --- | --- | --- |
| what the ranges are called | **function parameters**, 70-77, group 2 of the parameter space | **Voice Effect data**, inside the voice (the 35-byte supplement) |
| how many sets | **one for the whole instrument**, 32 voices at once | one per voice, 32 per AMEM block, 64 in two blocks |
| where they live in a file | **nowhere**: a DX7 voice is 155 bytes of voice data and the function parameters are not in it (`dx7-voice-as-pivot.md` §4.2) | AMEM 9–23 and 26–33; ACED 23–37 and 39–46 (§2) |
| what survives a power cycle | *"Function parameters are memorized and maintained even when power to the DX is cut off. Unlike voice data, however, function parameters cannot be saved in internal or external memory"* | the voice, so a bank carries them |
| destinations | 3: pitch mod, amplitude mod, EG bias | wheel has 3; other paths add volume (foot/MIDI) or pitch bias (breath/aftertouch) |

The DX7's four range/assign pairs — eight of its **fourteen** function
parameters, 70-77 ([`function-parameters.md`](function-parameters.md) has the
whole set, 64-77, and where each one lives on the two machines) — and the DX7II
fields a conversion recomposes them from:

| DX7 function parameter | what it holds | recomposed from (DX7II) |
| --- | --- | --- |
| 70 mod wheel range | 0-99 | the largest of `mod_wheel_pitch_mod`, `mod_wheel_ampl_mod`, `mod_wheel_eg_bias` |
| 71 mod wheel assign | 3 bits: pitch, amplitude, EG bias | a bit per destination above zero |
| 72 foot controller range | 0-99 | the largest of `foot1_pitch_mod`, `foot1_ampl_mod`, `foot1_eg_bias` |
| 73 foot controller assign | 3 bits | idem |
| 74 breath range | 0-99 | the largest of `breath_pitch_mod`, `breath_ampl_mod`, `breath_eg_bias` |
| 75 breath assign | 3 bits | idem |
| 76 after touch range | 0-99 | the largest of `aftertouch_pitch_mod`, `aftertouch_ampl_mod`, `aftertouch_eg_bias` |
| 77 after touch assign | 3 bits | idem |

**Why a recomposition is needed.** A DX7 has *one range for a controller*, which
all the destinations its assignment switches on share; a DX7II has *one range per
destination*. A wheel with pitch mod 51, amplitude mod 45 and EG bias 61 is three
different depths at once, and no single DX7 range can be all three. The rule the
conversion applies is **the largest range and a bit per destination above zero**
— the example in `convert-requirements.md` §4 recomposes that wheel into range
**61**, assign **7**. It is a decision and not a measurement: it keeps the
strongest effect the voice programmed, where the minimum would water it down and
"the first non-zero" would be arbitrary (`remapping-decisions.md`, rule R3).

Three smaller consequences of the same difference:

* the **volume** ranges of foot controller 1, foot controller 2 and MIDI, and the
  **pitch bias** ranges of breath and after touch, have no destination on a DX7
  at all: they do not enter the recomposition and the register names them;
* **foot controller 2 and the MIDI in controller** have no DX7 counterpart
  either: a DX7 has four controllers, and two of them are not these;
* a DX7 bank therefore **cannot** be a complete record of a DX7II performance's
  controller set-up. The separate function-parameter output (`--function-params
  register|sysex|off`) can only propose settings the DX7 supports.

---

## 5. The two foot switches

The DX7 has separate sustain and portamento inputs. **[DX7II only]** The
performance selects A, B, both or neither for each switch. FS 1 always means
sustain; only FS 2 has a choice of function. Sustain delays release without
freezing a decay already in progress.

| switch | what the manual says | what it reaches | machine |
| --- | --- | --- | --- |
| `FS 1` | *"Footswitch 1 is set to operate as a Sustain pedal. In Dual and Split Modes, FS 1 can be selected to affect Voice A, Voice B, or both"* | the envelope's time: while the pedal is down a released key does not start `R4` | [DX7II only] |
| `FS 2` = `SUS` | *"If Sustain is selected, FS 2 operates as a Sustain pedal (just like FS 1)"* | idem | [DX7II only] |
| `FS 2` = `POR` | *"Voice Portamento effects will operate only when the pedal is depressed"* | the glide (§13) | [DX7II only] |
| `FS 2` = `KHLD` | *"only notes that are being held when the pedal is engaged will sustain. This effect is similar to a piano's sostenuto pedal"* | the envelope's time, for the notes held when the pedal went down | [DX7II only] |
| `FS 2` = `SFT` | *"the pedal will soften the timbre and volume of the sound, to a degree determined by the Range parameter"* | the level, over a range of 0-7 | [DX7II only] |

The DX7II performance also holds an
**EG forced damping** switch, which is about what a *stolen* voice does with its
envelope rather than about a pedal (`polyphony.md`). The envelope's side of all
this — what "holding the release" means to a curve — is `operators.md` §6.7.

---

## 6. The two continuous sliders and foot controller 1

**[DX7II only]** `CS1` and `CS2` control selected parameters in Performance Mode:

> The two Continuous Sliders give you access to **real-time control of FM Voice
> parameters**. There are a total of 105 different possibilities … — *DX7II FD/D
> Owner's Manual, p. 39*

and about what "real-time" means there:

> The Continuous Sliders … can be programmed to give you control over many
> aspects of the timbre of the sounds, and can even be used to **alter parameters
> of a voice in real time**. — *p. 16*

Real-time control does not imply a write to memory. Codes 1–84 select 14
parameters for each of six operators. Codes 85–101 select other voice settings;
102–105 select Dual detune, PAN select, Output balance (A/B) and Total volume.
Code 0 is `No effect`. The full list, the code order
and the A/B mask that says which voice each slider moves are in
[`performance-display.md`](../tool/performance-display.md) §6.3, with the slider
codes and assignment mask. Here is how those controls fit:

* **FC1 shares a target, not a third assignment.** One bit of the voice's supplement
  (`FCCS1`, byte 34 bit 3, address `0x18 49`) hands foot controller 1 to `CS1`:
  *"It can be set to control the same Voice parameter as that of Continuous
  Slider 1. … Since CS 1 operates in Performance Mode, this use of Foot
  Controller 1 is also confined to Performance Mode"* (p. 53). The bit belongs to the voice; the target and A/B routing belong to the performance;
* **the `CS` assignment is a performance property**, so it cannot travel to a DX7
  in a voice. The DX7 has no CS1/CS2 assignments; panel editing and SysEx
  parameter changes are separate mechanisms;
* **what a slider does to a note that is already sounding** is one of the open
  points of the envelope document (`envelope-generator.md` §9), because the
  response may depend on the parameter and the current envelope segment.

---

## 7. The pitch bend wheel

The wheel is in the controller chapter of the manual, and it is the one control
that is *not* assigned to a destination: its range sets how far it bends (zero disables the bend), and its step
sets the increments.

| | DX7 | DX7II | machine |
| --- | --- | --- | --- |
| range | function parameter 65: 0-12 semitones | the voice's `pitch bend range`, 0-12 | [both] |
| step | function parameter 66: 0-12, where 1 is 100 cents and 0 is smooth | the voice's `pitch bend step`, 0-12 | [both] |
| mode | — | `normal`, `low`, `high`, `key on` | [DX7II only] |
| what it moves | note pitch, without rewriting oscillator settings | note pitch subject to mode (§12 for fixed operators) | [both] |

The **mode** is the DX7II's addition and it is about chords: *"The Pitch Bend
Wheel in the new DX functions in one of four basic Modes"*. The manual's table has
one column for the notes the wheel takes and one for a note the foot switch is
holding, and the printed page 53 carries all three of them:

| Pitch Bend Mode | Chord notes affected | Applied to sound, sustained by foot switch? |
| --- | --- | --- |
| `Normal` | all notes | yes |
| `Low` | lowest note only | yes |
| `High` | highest note only | yes |
| `Key on` | all notes | **no** |

Read together, the four rows say that the choice is **which notes of a chord**
follow the wheel, and that `Key on` is the one mode that bends *only what the hand
is playing*: a note the sustain pedal is holding keeps its pitch while the wheel
moves. `Normal` bends the whole chord and ignores how the notes are being held.
The four names are the manual's; the SysEx table of the same instrument lists the
field with no names at all, which is why the fourth value went unnamed until this
document (§15).

---

## 8. MIDI

MIDI can drive the four DX7 controller paths and send other messages, including
CC 7 volume. Receiving CC 7 does not make volume a DX7 assignment bit. The **DX7's own implementation chart** lists what it transmits
(`o`) and receives (`o`) **[official]**:

| CC | what it is | DX7 transmits | DX7 receives |
| --- | --- | --- | --- |
| 1 | modulation wheel | yes | yes |
| 2 | breath controller | yes | yes |
| 4 | foot controller | yes | yes |
| 5 | portamento time | — | yes |
| 6 | data entry knob | yes | yes, *only when master tune is selected by panel button* |
| 7 | volume | — | yes |
| 64 | sustain foot switch | yes | yes |
| 65 | portamento foot switch | yes | yes |
| 96 / 97 | data entry +1 / −1 | yes | yes |
| — | after touch | yes (channel pressure) | yes (channel pressure) |
| — | pitch bender | yes | yes, 0-12 semitones, 7-bit resolution |

A **DX7II** receives the same set plus the two pedals a DX7 does not have, per
the official MIDI booklet of the same series: modulation wheel `01`, breath
controller `02`, foot controller `04`, portamento time `05`, data entry `06`,
main volume `07`, then `40` sustain, `41` portamento, `42` sostenuto, `43` soft,
`60`/`61` data increment and decrement. Those numbers are **hexadecimal**: `40`
to `43` are CC 64-67, which are exactly the four functions of foot switch 2 of
§5, and `60`/`61` are CC 96/97, the two the DX7's own chart calls *data entry +1*
and *−1*. After touch arrives as channel pressure on both
machines, and *"The DX7 II FD/D will respond to Control Change messages received
from external MIDI equipment"*.

**The sixth controller of a DX7II is a MIDI-only one.** Its supplement carries
four ranges of its own (`midi_pitch_mod`, `midi_ampl_mod`, `midi_eg_bias`,
`midi_volume`, offsets 30-33 **[verified]**), and the manual's MIDI chapter lets
the number it listens to be set — *"Controller numbers appear in brackets and can
be set using the MIDI 1 button"* **[source, transcription]**. It is not foot
controller 2 over MIDI: foot controller 2 is a physical pedal, and the supplement
keeps the two sets of ranges apart — AMEM offsets 26–29 for FC2, 30-33 for the
MIDI one — so a file distinguishes a voice written for one from a voice written
for the other.

**[DX7II only]** External MIDI control can drive parameters assigned to CS1/CS2
in Performance Mode, using configured controller numbers (Owner's Manual,
*MIDI controller assignments*). This is distinct from arbitrary per-operator CC
routing: the assigned slider parameter and performance routing still determine
the destination.

---

## 9. What a controller cannot do

* **There is no general modulation matrix.** A standard range assignment
  cannot be assigned to "operator 3's output level", to "the algorithm", or to
  anything a voice does not already have a door for. The DX7II slider assignments are a separate route (§6);
* **Velocity comes with the note.** The voice stores each operator's sensitivity
  (`KVS`, [`key-velocity.md`](key-velocity.md)), with no range to set and no
  destination to choose;
* **The DX7 has no performance record.** DX7II switch and slider assignments
  live in the performance, but the FC1-as-CS1 flag lives in the voice;
* **Pan has its own assignment**: a DX7II performance can point the pan (or the level
  balance of the two voices) at the **LFO**, at velocity or at the key played —
  *"pan control assign … 0 = LFO, 1 = velocity, 2 = key"* — which is a
  performance setting, not a sixth
  destination (`panning.md` §1).

---

## 10. After touch: one channel, four ranges

**Pressing harder on one held key can affect the others.** Both keyboards
provide shared pressure, not independent values per note. The response depends
on the assignment and sensitivity, so two layers need not sound alike.

| | what the instrument senses | evidence |
| --- | --- | --- |
| DX7 scanner | `95H` identifies after touch data from one of seven inputs of the 8-bit `M58990P-1`. On the DX7, 4.5 ms is the external-terminal scan cycle with keyboard and panel untouched, not the ADC conversion time | `hardware.md` §5 |
| what MIDI carries | **channel pressure**: one byte for the whole channel | §8, and both machines' implementation charts |
| assignment | global on DX7; per voice on DX7II | §4 |
| machine | **[both]**: there is **no per-note after touch** — sixteen notes, one value | `hardware.md` §5 |

On the DX7 the modulation wheel and after touch share a multiplexed ADC.
Yamaha's diagnostics describe a
converter fault as *"the sound from the keyboard can be heard, but after touch is
not effective"* (`hardware.md` §5).

**Where the four ranges live.** The DX7II's supplement gives after touch four
ranges per voice, where a DX7 gives it one range and three bits, and the fourth
destination is the one it shares with the breath controller and not with the
pedals:

| | DX7 | DX7II |
| --- | --- | --- |
| the range | function parameter **76**: 0-99, one for the whole instrument | `aftertouch_pitch_mod`, 0-99, per voice — offset 20, address `0x18 22` |
| the assignment | function parameter **77**: three bits, pitch mod / amplitude mod / EG bias | one range per destination, so no bits to pack |
| the fourth destination | — | `aftertouch_pitch_bias` (offset 23): the `pitch bias` the breath controller also has, and the one the two pedals and the MIDI controller do not have |
| machine | [both] | [DX7II only] |

**[DX7II only]** Pitch bias is controller-driven. Stored 50 is neutral; changing
the stored setting determines direction/depth, not an unconditional tuning offset.
Yamaha's *Advanced Controller Usage*, p. 8, documents an aftertouch bend of
25 semitones at the ±50 panel setting. The intermediate response, stored-byte/panel
mapping and simultaneous-controller interactions are not established here; do not
infer a linear cents-per-stored-step law.

---

## 11. Mod wheel: the two depths together

**What the wheel is.** The wheel beside the bend wheel is the programmer's
control: it is assigned to a destination once, and the player then has that
destination's depth under the left hand for as long as the voice lasts. Where the
bend wheel bends and returns (§7), the mod wheel *adds* something that keeps
happening — and the manual's own list of what the LFO is for is the list of what
the wheel usually gets assigned to:

> The LFO waveform can be used to apply vibrato, tremolo or "wow" effects to the
> voices. — *DX7 Operating Manual, LFO*

**One gesture, two depths.** The wheel is a controller that can move the
LFO's two sides from a single movement, because both sides are destinations a
programmer can switch on **together**, and nothing in the instrument makes them
exclusive:

| what the wheel is assigned to | what the hand hears |
| --- | --- |
| `pitch mod` | the depth of the LFO's pitch side: **vibrato** |
| `amplitude mod` | the depth of the LFO's amplitude side: **tremolo** |
| both at once | vibrato and tremolo from one movement, in proportion to the voice's `PMS` and to each operator's `AMS` (`operators.md` §6.4) |
| `EG bias` | not a depth but a level offset on every operator: a swell on a carrier, a wah on a modulator (§3) |

Both depths are **depths of something already programmed**, not modulations of
their own: the LFO's wave, speed, delay and key sync belong to the voice
(`lfo.md`), and the wheel is added to them —

> The amount of LFO modulation applied can be controlled using the modulation
> wheel, foot controller, breath controller or keyboard after touch once
> appropriate WAVE, SPEED, DELAY and KEY SYNC parameters are set. — *DX7
> Operating Manual, LFO*

— while the programmed depth keeps applying on its own: *"The PMD function is
separate from the effect of the controllers"* (`operators.md` §6.4). A wheel
assigned to a depth whose sensitivity is zero moves nothing, which is the
manual's footnote of §0 read as arithmetic.

**Where its three ranges live.** A DX7 has **one** range for the wheel, shared by
the destinations its bits switch on; a DX7II has one per destination, and the
wheel's three are exactly the three a DX7's bits can name — the wheel cannot reach
the two destinations a DX7II added:

| | DX7 | DX7II |
| --- | --- | --- |
| the ranges | function parameter **70**: 0-99, one for the controller | `mod_wheel_pitch_mod`, `_ampl_mod`, `_eg_bias` — offsets 9-11, addresses `0x18 17`-`19` |
| the assignment | function parameter **71**: three bits | — each destination has its range of its own, so all three can be active together |
| what it cannot be assigned to | — | `volume` and `pitch bias`: the wheel moves depths and levels, never the voice's output nor the note's place (§3) |
| machine | [both] | [DX7II only] |

**Conversion preserves the source but can lose the depth differences.** R3
works independently for each controller (§4). A wheel at 51/45/61 becomes
`70 = 61, 71 = 7`: all three destinations now share 61. After touch at 5/0/0
becomes `76 = 5, 77 = 1`: only pitch modulation is enabled.

---

## 12. Pitch mod: the whole note, not an operator

**What it moves.** `pitch mod` is a note/voice-scope control, not a separately
programmable vibrato for each operator. The cited model excludes fixed-mode
operators from this path; hardware response is separately qualified. Detuning a
single operator is the work of the fine frequency, of the detune (`detune.md` §2
and §5), or of an oscillator mode change. DX7II unison detune instead separates copies
of the note. In the model, LFO pitch modulation preserves the ratios among
ratio-mode operators.

| what a `pitch mod` assignment reaches | machine |
| --- | --- |
| the LFO's pitch depth on ratio-mode operators in the cited model | [both] |
| the same, in proportion to the voice's pitch modulation sensitivity `PMS`: at zero, this path adds no vibrato, but other wheel assignments can still act | [both] |
| no LFO pitch modulation on **fixed** operators in the cited model; hardware response unverified | [both] |

The **size** of the reach is the `PMS` table of `lfo.md` §8.6 — semitones at
`PMD` 99 — and what one step of a *controller's* amount is worth (§15.1 here,
open) is a different question: the table says how far the LFO is allowed to go,
not what the wheel adds to it. What is known
is the shape, and that is what separates it from the other two ways of moving a
note's pitch.

**Pitch modulation, pitch bias and bend are distinct paths.** Pitch bend follows
the bend message; **[DX7II only]** pitch bias follows its assigned controller;
pitch modulation varies at the LFO's waveform and speed. Stored destination depths
do not establish the live controller position or an untouched-note displacement.

**What a fixed operator hears.** A `fixed` operator does not follow the keyboard
at all, so "does the note's pitch move it?" has an answer that is not the obvious
one — and the one implementation that can be read says: **the bend and master
tune, and nothing else.**

```text
   Dexed, source/msfa/dx7note.cc   [reading of one implementation]
   ──────────────────────────────────────────────────────────────────────────────
   int32_t pitch_base = pb + ctrls->masterTune;   // the bend, and master tune:
   pitch_mod += pitch_base;                       //  how a note is tuned
   ...
   if ( opMode[op] ) {                            // "opMode" is the mode byte:
       freq = lookup(basepitch + pitch_base);     //  non-zero = FIXED, not ratio
   } else {                                       // ratio mode:
       ... portamento ...                         //  glides,
       freq = lookup(basepitch + pitch_mod);      //  the LFO, the pitch EG,
   }                                              //  the bend, master tune
```

Read as a sentence: an operator in ratio mode is moved by everything — the bend,
master tune, the micro tuning, the LFO's pitch side, the pitch EG, the portamento
(§13, the glide) — while an operator in fixed mode takes the first two and ignores
the rest. With a fixed carrier and a ratio-mode modulator, `pitch mod` can then
change the spacing of the **sidebands** while the carrier frequency stays fixed.
The result can sound like a change of timbre rather than ordinary vibrato.
Whether the hardware behaves the same way is not measured here — this is one
programmer's model, kept as such, and `operators.md` §9.9 and `detune.md` §9.5
already carry the same question from the side of the operator.
---

## 13. Portamento: the glide

**Portamento is separate from the five destinations.** Portamento is here
because a foot switch turns it on (§5, `FS 2` = `POR`) and because the manual lists
it among the controls — but it is not one of the five destinations of §3, and no
standard modulation range selects it. Its settings are programmed per
voice (or per instrument, on a DX7), and the pedal only decides whether the glide
happens at all. What it does to the note is [`operators.md`](operators.md) §3.5:
it acts at note/voice scope; the cited model's fixed-mode exceptions still apply.

| | DX7 | DX7II |
| --- | --- | --- |
| mode | function parameter **67**, 0-1: `0 = retain` | `portamento_mode` (supplement byte 7, bit 0) — `0 = retain`, `1 = follow` |
| the shape of the steps | function parameter **68**: **glissando**, on or off — the glide in semitone steps | a **portamento step** 0-12 instead (`PQNT`, supplement byte 7 bits 1-4): the same idea, with the size of the step as the setting |
| the time | function parameter **69**, 0-99 | `portamento_time`, 0-99 (supplement byte 8) |
| what starts it | portamento switch or CC 65; CC 5 sets time | FS 2 set to POR or CC 65; CC 5 sets time |
| machine | [both] | [DX7II only] for the step, and for the per-voice scope |

**The converter copies the mode bit** to DX7 function parameter 67
([function parameters](function-parameters.md)): `0 = retain`, `1 = follow` on
both. Yamaha's DX7II technical booklet p. 18 prints `rtn/fllw` and `fngrd/flltm`
for `PORM` (poly and mono readings); the DX7II Owner's Manual p. 48 lists retain
before follow; the TX816 manual numbers 0 pitch retain and 1 pitch follow.
DXconvert 3.2.4 labels the values the same way. **[inference]** for the numeric
value of `PORM`, which the booklet does not spell out; no hardware test.

**To whom it applies.** On a DX7 the three settings live in the **function
memory**, one set for the whole instrument — all 32 voices at once, and they cannot
be saved in a voice (§4). On a DX7II they live in the **voice**, in the supplement,
so a performance's two voices can glide differently: in a dual or a split, voice A
can slide in from the previous note while voice B does not. And as with every other
setting in this document, what a **file** can hold is the glide's parameters —
whether the pedal was down when a particular note was played is not in it
([`sysex-files.md`](sysex-files.md) §1.3). A voice can therefore be programmed with
a glide and nothing to trigger it, or with a pedal wired and nothing to glide.

**In this model, a fixed operator does not glide.** The model's render moves the pitch of the
operators in **ratio** mode together and leaves the `fixed` ones where they are —
the same rule as the LFO and the pitch EG, and §12 has the code that shows it. It
is the one place where the portamento differs from the **bend**, which moves a
fixed operator like every other one.

---

## 14. What a corpus of patches does with it

The counts of the patches a lab may hold — how many voices program this and
how they do it — are kept beside the corpus they describe, not in this
document, which is about the instrument.
## 15. What is not verified

1. **What a controller's amount is worth.** For unipolar ranges, 0 is off;
   pitch bias instead centres on 50. What the steps are worth in dB (EG bias), in cents
   (pitch bias) or in semitones (the pitch side of the LFO) is not measured here.
   The LFO model adopts the semitone table in `lfo.md` §8.6; controller response
   remains unmeasured. Yamaha's published aftertouch pitch-bias endpoint does not
   establish intermediate scaling.
2. **Several sources driving one destination.** When several controllers are
   assigned to the same destination, the model takes the largest and not the sum;
   the manual does not say (`operators.md` §9.3). A DX7 adds the reassignment of
   *one range over three destinations* on top of that.
3. **The pitch bend modes** — *documented on printed page 53.*
   The four names and the three columns are the manual's, and the page has a text
   layer: the third column reads `yes`, `yes`, `yes`, **`no`** for `Normal`, `Low`,
   `High` and `Key on`, which is what `key on` means — a note a foot switch is
   sustaining is not bent, while the whole chord is. What stays unverified is
   lighter, and it is the part no page can settle: the modes are read from a
   manual, not tried on an instrument, and the foot switch of that column is the
   **sustain** pedal of §5 (`FS 1`, or `FS 2` set to `SUS`) as the table's own
   wording implies — nothing here has held a chord under a pedal and moved the
   wheel.
4. **The settable MIDI control number of a DX7II** — *documented in the MIDI booklet.* That the `MIDI in controller` has four ranges is in the
   bytes; the number it listens to is a **system set-up** parameter of its own,
   `MCONTA` (11-31, 12 from the factory) beside `MCONTB` and the two numbers of the
   continuous sliders (`MCSNUM1`, `MCSNUM2`) — so the number *is* in a file, just not
   in a voice; actual SYS presence depends on the file
   ([`midi.md`](midi.md) §1 and §6).
5. **What `CC 6` (data entry) reaches on a DX7II**, and whether the DX7II's
   received controllers are remapped the way its panel controllers are. The DX7
   chart's footnote about master tune shows the field exists; nothing here
   measures it.
6. **What a `CS` move does to a note that is already sounding** — the parameter
   decides, and `envelope-generator.md` §9 keeps the question open.
7. **A DX7 voice record does not contain function settings.** Proposed settings
   come from R3 recomposition or explicitly labelled factory assumptions when
   no supplement is available, and the register
   says which. A DX7 function memory is transmitted as parameter change messages,
   not as a dump we have.

---

## 16. Sources

**Yamaha**

* **DX7II FD/D Owner's Manual**, *Using Controllers with the DX* (printed p. 15-16)
  **[official]**: *"The DX is designed to operate with many controllers, each of
  which can be set to perform one of a number of different effects. The settings
  for these controllers can be different for each Voice Memory or Performance
  Memory"*; the Pitch Bend Wheel, Modulation Wheel, Aftertouch, Breath Controller,
  Foot Controllers 1 and 2, *"Foot Controller 2 is most often used as a volume
  pedal, but other effects are possible"*, Footswitches 1 and 2, and the
  Continuous Sliders (*"can even be used to alter parameters of a voice in real
  time"*).
  [PDF](https://spectralplex.com/wp-content/uploads/2019/07/dx7IId-synthesizer-manual.pdf),
  [text copy, page 15](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=22)
  and [page 16](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=23).
* **DX7II FD/D Owner's Manual**, performance edit (printed p. 38) **[official]**:
  the Footswitches and the Continuous Sliders in Performance Edit Mode, FS 1 as a
  sustain pedal per voice, and the four functions of FS 2 (*"If Key Hold is
  selected, only notes that are being held when the pedal is engaged will
  sustain. This effect is similar to a piano's sostenuto pedal"*; *"If Soft is
  engaged, the pedal will soften the timbre and volume of the sound, to a degree
  determined by the Range parameter"*).
  [page 38](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=44).
* **DX7II FD/D Owner's Manual**, voice edit (printed p. 39 and 53) **[official]**:
  *"Function data has been replaced by Voice Effect data … each Voice can have
  its own Controller settings"*; the four pitch bend modes and their table —
  including the third column, *"Applied to sound, sustained by foot switch?"*,
  which reads `yes`, `yes`, `yes`, **`no`** and is what says what `key on` does;
  *"Foot
  Controller 1 also has a new parameter possibility: It can be set to control the
  same Voice parameter as that of Continuous Slider 1"*; and the two Continuous
  Sliders (*"a total of 105 different possibilities"*, with the list this
  repository's `dx7.CS_PARAMETERS` follows).
  [page 39](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=45),
  [page 53](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=58).
* **DX7 Operating Manual**, *Function Mode* **[official]**: the four controllers —
  *"The modulation wheel, foot controller, breath controller or keyboard after
  touch can be used to control LFO modulation depth applied to pitch, amplitude or
  envelope"*, *"Setting the RANGE, AMPLITUDE and ENVELOPE GENERATOR BIAS
  parameters for each controller is basically the same process"*, *"Range can be
  set from 0 to 99. No effect is produced with a 0 setting"*, the footnote on the
  two sensitivities, and *"function parameters cannot be saved in internal or
  external memory"*. Transcription:
  [chipple.net, Function Mode](https://www.chipple.net/dx7/english/function.mode.html).
* **DX7 Operating Manual**, *Edit Mode*, `PITCH BEND` and the foot switch
  **[official]**: the range and the step of the wheel, and the sustain/portamento
  switch.
  [chipple.net](https://www.chipple.net/dx7/english/edit.mode.html).
* **DX7 MIDI implementation chart** (the version shipped with the manual)
  **[official]**: the control-change rows of §8 — 1 modulation wheel, 2 breath
  control, 4 foot controller, 5 portamento time, 6 data entry knob (*"only when
  master tune is selected by panel button"*), 7 volume, 64 sustain foot switch,
  65 portamento foot switch, 96/97 data entry, channel after touch, pitch bender.
  [abdn copy](https://homepages.abdn.ac.uk/d.j.benson/pages/dx7/manuals/dx7-midi.txt).
* **DX7II FD/D MIDI Technical Data and Charts** (Yamaha's own supplementary
  booklet) **[official]**: the control change numbers a DX7II responds to — `01`
  modulation wheel, `02` breath controller, `04` foot controller, `05` portamento
  time, `06` data entry slider, `07` main volume, `40`-`43` sustain / portamento /
  sostenuto / soft, `60`/`61` data increment and decrement — *"The DX7 II FD/D
  will respond to Control Change messages received from external MIDI
  equipment"*.
  [PDF](http://www.keyops.com/aftertouch/DX_Supplemental_Booklets/10_MIDI_Technical_Data_and_Charts.pdf).
* **Aftertouch supplemental booklets** **[official]**: *Advanced Controller
  Usage* — EG bias (*"EG Bias operates in conjunction with the Amplitude
  Modulation Sensitivity setting for each operator"*), the carrier/modulator rule
  for velocity, and the `CS1` example; *Realtime Parameter Change* — what
  `CS1`/`CS2` are and that the assignment is a performance parameter.

**Transcriptions and implementations**

* **DX7II MIDI System Exclusive information**
  ([tonmeister](http://www.tonmeister.ca/personal/geoff/emusic/dx7iisysex.html))
  **[transcription]**: the ACED addresses of the controller ranges, `0x18 17` to
  `0x18 25` and `0x18 40` to `0x18 47`, and `0x18 49` for `FCCS1` — the addresses
  `dx7ii-sysex-format.md` §6 lists against the packed offsets.
* **`dxconvey/dx7.py`** **[verified]**: `AMEM_FIELDS` (three wheel ranges and
  four for each of the other five paths, the `LFO trigger` bit and the `FCCS1` flag),
  `FUNCTION_CONTROLLERS` and `function_parameters()` (the recomposition of §4,
  rule R3), `CS_PARAMETERS`/`cs_parameter_name` (the 105 codes), and
  `FOOT_SWITCH_ASSIGN`. `tests/test_dx7.py` and `tests/test_convert.py` pin
  decoding and controller recomposition.

**This repository**

* `operators.md` §6.4-§6.7 (the destinations at the operator, the sliders, the
  switch), §6.8 (who reaches what) and §9 (the open points of the arithmetic).
* `dx7ii-sysex-format.md` §5-§6 (the fields), `dx7ii-to-dx7-conversion.md` §4.1
  (the table of §4 recomposed) and `remapping-decisions.md` (rule R3, with the
  example).
* `performance-display.md` §6.3 (the sliders: the 105 codes, the mask, the
  counts), `panning.md` §1 (the LFO as the pan's source), `polyphony.md` (the
  sustain pedal and the voices it costs), `lfo.md` §5 (the two destinations that
  are the LFO's own depth).
