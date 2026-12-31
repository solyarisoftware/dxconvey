---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Feedback paths, post-envelope behaviour and programming consequences."
verification: "Local routing, DX7 die analysis, three Dexed renderers and hexter source compared."
limitations: "Hardware feedback-depth calibration and long-loop spectral/listening comparisons remain unmeasured."
---

# Feedback: which signal comes back?

Raise `FB` to change the colour of a note. For a simple demonstration, use
algorithm 32, isolate OP6 and compare `FB` 0 with 7 at the same velocity.
Then lower OP6's output level: the signal coming back gets weaker too.
Feedback can make a note sound rough, but it does not hold a key down.

On both the DX7 and DX7II the algorithm chooses the path and the voice stores
one amount. **Algorithms 4 and 6 feed a carrier back into a modulator.** If
you audition them in Dexed, record which engine you use (§7).

## 1. What it is, and where it lives

The DX7 manual (*Edit Mode*, Feedback) gives the usual case:

> One operator in each of the 32 algorithms has its output fed back to its input.
> This is the feedback operator. The amount of feedback applied can be adjusted
> over a range of **0 to 7**. **By increasing the FEEDBACK level the harmonics
> are increased, resulting in the generation of noise-like sounds.**

Read this as **one feedback path** per algorithm. Only 30 of the 32 paths
start and end on the same operator. The [algorithm charts](dx7-algorithms.md)
show the exceptions. Arrows below follow the signal, not the drawing order.

| path | algorithms | effect |
| --- | --- | --- |
| self-feedback on a modulator | 1–3, 5, 7–31 (29 in all) | changes the signal modulating another operator |
| self-feedback on a carrier | 32 | changes OP6's audible waveform directly |
| feedback **across the whole stack** | 4: OP4 → OP6; 6: OP5 → OP6 | the carrier is both audible and the source of the return |

In a packed 128-byte voice, **offset 111** (zero-based) holds `FB` in bits
0–2 and oscillator key sync in bit 3. `dxconvey.dx7` reads `record[111] & 7`;
toggling sync cannot change the amount. This offset is relative to the voice,
not the SysEx header. See [the format reference](dx7ii-sysex-format.md) §5.

## 2. The circuit: phase, history and level

1. **Phase, not amplitude.** The returning signal changes the phase used for
   the next sine lookup. In a self-loop it comes from the same operator; in
   algorithms 4 and 6 it comes from the end of the stack.
2. **History.** In his analysis of the original DX7 OPS chip, Ken Shirriff
   describes two registers holding previous feedback values. The self-feedback
   path averages the two. He reports the patent's term *anti-hunting* and
   suggests that averaging suppresses alternating high and low values. Equal
   and opposite samples cancel in the average. This does not prove that the
   entire nonlinear loop is stable or that every renderer uses this filter.
3. **Amount.** Shirriff describes the FBL shifter as “dividing it by a power of 2”.
   In Dexed's generic path `FB` 0 disables feedback. For 1–7, `Dx7Note` sets
   the shift to `FEEDBACK_BITDEPTH − FB`. `FmOpKernel::compute_fb` shifts the
   sum of two previous outputs right by that shift plus one. For a given
   history, each increment nominally doubles the coefficient: six increments
   from 1 to 7 give a factor of 64. Neither loudness nor harmonic content
   doubles with each step. The formula is not a hardware calibration.

The returned sample already reflects the operator's level. In Dexed's generic
kernel the sine is scaled by gain before entering the history. In hexter the
saved value includes the envelope and feedback multiplier. That common feature
does not imply identical averaging, scaling or timing.

## 3. What it does to the sound

At `FB` 0 only the return is disabled. Other modulators can still make a
carrier rich in harmonics. With an isolated sine, increasing feedback can
produce a brighter, sometimes sawtooth-like tone, then a rough or noise-like
one. There is no universal setting at which this happens. Frequency, level,
envelope and implementation matter. Aliasing can contribute to roughness;
a noise-like sound alone does not establish its cause.

* **Algorithm 4:** OP6 → OP5 → OP4 → OP6. A slow rise in OP4 can increase
  the return after the attack while also raising the audible carrier level.
  OP2 is in the other stack.
* **Algorithm 6:** OP6 → OP5 → OP6. OP5 sets the level of both the audible
  carrier and the signal returned to OP6. The other two pairs are outside
  this loop.

Every operator in the loop can affect the result. Multiplying their output
levels does not predict the spectrum of a phase-modulated signal.

## 4. Why it is not a self-oscillation

A DX operator has its own phase accumulator. It does not need feedback to
start oscillating. Conversely, if the returning operator's effective gain is
zero, no new nonzero samples enter the return history. Phase modulation cannot
open a silent carrier. This is not a self-oscillation test for a resonant filter.

If a note lingers, check the sustain pedal, `R4` and `L4` on the carriers
before changing feedback. A slow fixed-frequency modulator can make a sounding
note move, but cannot make a silent carrier audible by itself. See
[envelopes](envelope-generator.md) §8 and [polyphony](polyphony.md).

## 5. Empirical scope

Patch counts are kept beside the corpus they describe. A stored amount does
not show whether the loop was audible: the returning operator may be quiet.



## 6. What changes between DX7II and DX7

`dxconvey convert` preserves the algorithm and feedback amount. There is no
separate return address to translate. This does not establish identical sound
on the two chip generations. See [conversion](../tool/dx7ii-to-dx7-conversion.md).


## 7. Algorithms 4 and 6: which engine are you hearing?

The following comparison is based on source inspection, not listening. It
assumes feedback is enabled and the relevant operators are active.

| implementation | algorithm 4 return | algorithm 6 return |
| --- | --- | --- |
| instrument chart and `dxconvey` graph | OP4 → OP6 | OP5 → OP6 |
| Dexed `FmCore` | OP6 → OP6 | OP6 → OP6 |
| Dexed `EngineOpl` | OP6 → OP6 | OP6 → OP6 |
| Dexed `EngineMkI` | OP4 → OP6 (`compute_fb3`) | OP5 → OP6 (`compute_fb2`) |
| hexter | OP4 → OP6 | OP5 → OP6 |

**Table versus renderer.** In Dexed's shared table OP6 has `0xC1` in both
rows. OP4 in algorithm 4 and OP5 in algorithm 6 have `0x94`. These are
software flags, not Yamaha voice bytes. `dxconvey.algorithms.decode_dexed_table`
reads the return across operators. The generic and OPL renderers instead
require both feedback flags on the same operator: `(flags & 0xc0) == 0xc0`.
OP6 qualifies; `0x94` does not. The ordinary forward chain still operates.

**The Mk I exception.** With feedback active, `EngineMkI::render` changes the
local OP6 flags to `0xC4` for zero-based indices 3 and 5. Its special routines
compute the whole stack before saving the last output in the feedback buffer.
They also adjust the shift. In hexter, cases 3 and 5 use `op_sfb` on OP4 and
OP5 respectively and pass the stored feedback to OP6. Matching endpoints do
not establish equal gain, delay or sound.

**Listening test to run.** Within one engine, compare algorithms 3 and 4,
then 5 and 6. Each pair shares its forward routing. Keep all other voice
parameters, note, velocity and oscillator sync fixed. Start at `FB` 0 as a
control, then repeat at the same nonzero amount with the relevant stack
audible. Repeat in another engine and record its version. Compare within each
engine first: changing engines can also change the oscillator and gain model.
No hardware or listening comparison has been performed here.

## 8. Sources

* Yamaha [DX7 Operating Manual, Edit Mode](https://www.chipple.net/dx7/english/edit.mode.html)
  (transcription), Feedback; DX7 algorithm chart for the actual return paths.
* Ken Shirriff, [Yamaha DX7 chip reverse-engineering, part 4](https://www.righto.com/2021/12/yamaha-dx7-chip-reverse-engineering.html):
  DX7 OPS feedback registers, FBL and footnote 4 on anti-hunting.
* Dexed: [algorithm table and generic renderer](https://github.com/asb2m10/dexed/blob/master/source/msfa/fm_core.cc),
  [shift selection](https://github.com/asb2m10/dexed/blob/master/source/msfa/dx7note.cc),
  [generic kernel](https://github.com/asb2m10/dexed/blob/master/source/msfa/fm_op_kernel.cc),
  [Mk I](https://github.com/asb2m10/dexed/blob/master/source/engine/EngineMkI.cpp)
  and [OPL](https://github.com/asb2m10/dexed/blob/master/source/engine/EngineOpl.cpp).
* hexter: [rendering routines](https://github.com/smbolton/hexter/blob/master/src/dx7_voice_render.c),
  `op_sfb` and cases 3 and 5.
* `dxconvey/algorithms.py`: `Feedback.source`, `Feedback.target` and the
  [generated reference](dx7-algorithms.md). These describe routing, not audio.
