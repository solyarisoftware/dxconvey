---
document_type: "reference"
completeness: "partial"
completeness_scope: "Published note capacities, unison allocation and release discussion."
verification: "Retained Yamaha excerpts compared with capacity arithmetic, local sheets and envelope timing."
limitations: "Hardware allocation/freeing, stealing damping and click behaviour are not measured."
---

# Polyphony: how many notes, and what happens when they run out

Both the DX7 and DX7II can play **16 notes** in ordinary polyphonic play
with one voice. **[DX7II only]** Layer two voices in Dual and the limit drops
to eight keys. In Split you can still play sixteen, but only eight on each
side. Hold the sustain pedal and earlier notes can be cut off even if your
hands have left the keys.

The following modes, performance settings and stealing example refer to the
DX7II FD/D. A *voice* here is a sound program; a *tone channel* is one of the
sixteen resources used to play it.

## How many notes at once

The DX7II FD/D Owner's Manual prints this table under *Voice Features* — *Key
Modes* (the Poly/Mono/Unison setting and the Single/Dual/Split voice mode
together decide the polyphony):

| Voice mode | Polyphonic | Monophonic | Unison poly | Unison mono |
| --- | --- | --- | --- | --- |
| **Single** | **16** | 1 | 4 | 1 |
| **Dual** | **8** | 1 | 2 | 1 |
| **Split** | **8 + 8** | 1 + 1 | 2 + 2 | 1 + 1 |

And, in Yamaha's words:

> The new DX offers two Unison Key Modes, which create "fatter" sounds. Since
> these new Modes use more than one note of the DX's sixteen-note capacity, they
> will affect the total number of notes available at any one time

> In Split Mode, the actual number of voices available will depend on the
> settings for the two voices involved. For example, if Voice A is set to
> Polyphonic and Voice B is set for Unison poly, a total of 10 notes can be
> played simultaneously (8 for Voice A and 2 for Voice B).

The DX7II-FD Service Manual states the same figure in its specifications, with
the name of the allocation rule:

> Simultaneous Note Output (Reverse priority) … 1-voice: 16 notes (Single play)
> 2-voice: 8 notes (Dual play) 2-voice: 16 notes (Split play)

Read the first column of figures as ordinary polyphonic play:

* **SINGLE — 16 notes.** All sixteen are available to one voice across the keyboard.
* **DUAL — 8 notes.** Every key asks for *both* voices, so it spends two voices
  per note, using two tone channels from a shared budget. There is no left/right quota.
* **SPLIT — 8 + 8, that is 16 notes in total but at most 8 on each side.** The
  sixteen voices are divided between the two halves of the keyboard, so a
  left-hand cluster cannot borrow the right hand's voices — and again, the split
  is computed per voice: the manual's example gives 10 notes when voice A is
  polyphonic (8) and voice B is in unison poly (2).
* **Monophonic** = 1 note (per voice: 1 + 1 in split).
* **Unison poly** uses four tone channels per voice-note: four Single notes,
  two Dual keys (eight channels each), or two notes per Split side. This is the mode that surprises people most: with
  unison on, a Dual performance can hold just **two** notes.

`dxconvey show performance FILE.syx --sheet` reports the capacity of the
performance from the key modes of its voices:

```
polyphony  8 notes · 2 voices per note
polyphony  A 8 notes (poly) · B 2 notes (unison poly)
polyphony  10 notes · A 8 (poly) + B 2 (unison poly)
```

The first is a Dual with both voices polyphonic, the second a Dual with voice B
in unison poly, the third Yamaha's mixed Split. A Dual with two different modes
is given per voice, since the manual's table does not combine them. When a voice
or its supplement is absent, the line gives the whole table for the layout. It
does not count currently sounding notes.

## Unison detune and EG forced damping [DX7II only]

**Neither setting reduces polyphony.** The key mode (AMEM offset 5, bits 0–1)
selects poly/mono and unison. The following settings affect what you hear:

* **Unison detune depth** (AMEM byte 34, one per voice, 0-7) detunes allocated
  copies of a voice. A nonzero stored value is not active unison by itself:
  the unison key mode must also be enabled. The
  sheet reports nonzero depths on the `unison` line, not as evidence of active unison.
* **EG forced damping** (PCED offset 8, one per performance) controls retriggering
  when a channel is reused. Look for `EG forced damping on` under `switches`.



## What happens when they run out: notes cut, and clicks

Yamaha documents the mechanism itself, under *EG Forced Damp* (DX7II FD/D
reference section, page 40):

> Even though the DX is a 16-voice synthesizer, these voices can be used up
> quickly when you are in Dual Mode (or when you use a Sustain Footswitch pedal).
> When you do exceed the DX's note capacity, the first notes played will stop
> sounding to make way for the new notes being played. Under normal operating
> conditions, the DX considers these new notes to be continuations of the first
> notes; therefore, the initial portions of the attack envelope will not be
> retriggered: If you wish to avoid this effect, turn the Forced Damping function
> on. It will force the envelope to retrigger for each new note played: EG Forced
> Damping On

> \* 17th note in the case of single play mode.

In ordinary Single polyphonic play, hold sixteen different notes with sustain.
The **17th** needs a channel already in use. In Dual, try the same with eight
notes and listen to the ninth. Compare the new attack with damping off and on.

1. **Earlier notes can be cut short.** Yamaha describes the first notes giving
   way to new ones. This does not specify every priority decision among held,
   sustained, repeated and releasing notes.
2. **Key-up is not necessarily silence.** Sustain can delay release; a long
   carrier release can also remain audible after key-up. The duration of that
   tail does not establish when the allocator makes the channel available.
3. **Possible clicks.** Abruptly cutting a sounding note can create a discontinuity
   in the waveform. If the level is already low, the interruption may be inaudible.
   One player reports — *"when you stack or split the voices this
   gets reduced rather quickly which results in clicks that can be heard"*
   (Jim Atwood, SuperMAX review). Reports of clicks during attack or release do
   not by themselves identify voice stealing as the cause. The exact stealing/damping
   mechanism and any anti-click treatment are not established by these reports.

## How to read the timing without counting channels

`show performance FILE.syx --sheet` draws a timeline for each routed carrier
of each available active voice. The model releases each voice one second after
its last carrier reaches sustain. In Dual the two simulated key-up times can
therefore differ, even though a player releases both layers with one key.
The times at the right are measured **from note-on**, not from key-up.

For the actual `R1`–`R4` and `L1`–`L4` settings, use
`dxconvey show voice FILE.syx --slot N --sheet` with the **voice** slot.
Compare the carriers in the operator timing table. The lowest `R4` is the
slowest stored rate, not necessarily the longest audible tail. A carrier
already at its release target has no distance to travel, even at `R4 = 0`.
Conversely, a nonzero `L4` can leave a residual level. Neither a slow-rate
warning nor `does not reach silence` measures hardware channel occupancy.
See [Envelope generator](envelope-generator.md) for the model's limits.

## What to do about it

* **In ordinary Dual, budget eight notes across both hands** — or play the
  same material on a Single performance and layer it in the mix afterwards.
* **Review carrier releases for audible tails.** Modulator releases affect timbre.
  The longest audible carrier tail is useful musically, but it does not establish
  the hardware's allocation/freeing rule.
* **Turn EG forced damping on** when a stolen voice must be heard as a new note
  rather than as a continuation — worth it for percussive voices, where the
  missing attack is more obvious than the cut.
* **Watch the sustain footswitch**: a held pedal can exhaust the available tone
  channels even when the keys have been released.
* **Check active unison mode**, not detune alone, when counting tone-channel use.

## Sources

* Yamaha DX7II FD/D Owner's Manual, *Voice Features — Key Modes*, and
  *Performance Parameters — EG Forced Damp* (page 40) **[official]**: the two
  quotations above. [Text PDF](https://spectralplex.com/wp-content/uploads/2019/07/dx7IId-synthesizer-manual.pdf),
  [scan](https://archive.org/details/manualzilla-id-7449864).
* Yamaha DX7II-FD Service Manual, *Specifications — Simultaneous Note Output
  (Reverse priority)* **[official]**:
  [PDF](https://www.synthxl.com/wp-content/uploads/2018/02/Yamaha-DX-7-II-FD-Service-Manual.pdf).
* Jim Atwood, *SuperMAX for Yamaha DX7 expansion board ROCKS!* **[community]**:
  a player's report, not a controlled DX7II allocation test.
  [post](https://jimatwood.wordpress.com/2011/11/26/supermax-for-yamaha-dx7-expansion-board/).
* Vintage Synth Explorer forums, threads on DX7 clicks on attack and release
  **[community]**: symptoms, not evidence for a specific cause.
  [clicking on release](https://forum.vintagesynth.com/viewtopic.php?t=58519),
  [clicking noises](https://forum.vintagesynth.com/viewtopic.php?t=108235).
* `docs/instrument/dx7ii-sysex-format.md` §6 (unison detune depth) and §7 (EG forced damping)
  for where these two parameters live in a dump.
