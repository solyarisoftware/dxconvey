---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Initial velocity, operator sensitivity and modeled level response."
verification: "Local operator decoding, velocity model and cached source evidence reviewed."
limitations: "Hardware response distribution and DX7II pitch-EG velocity calibration are unmeasured."
---

# Key velocity — the keyboard as a level input, operator by operator

**[both]** The note supplies the velocity; the voice stores how each operator
responds. `KVS` (`KEY VELOCITY SENSITIVITY`) uses three bits per operator. KVS responds to initial velocity; aftertouch is a separate
continuously read controller, and DX7II adds other velocity-sensitive features (§5):

> The keyboard itself is a very powerful and expressive controller. Its sensors
> can read both "velocity" (the speed with which a key is struck) and
> "aftertouch" (the additional pressure applied to keys that are already held
> down). … Key Velocity Sensitivity is programmed into each operator. —
> *Advanced Controller Usage*, the DX7II booklet **[official]**

Velocity is part of a MIDI Note On, not a Control Change. Each operator has
its own sensitivity, so playing harder can change the balance between the
components of a sound as well as its overall volume.

> **In a player's words.** Play harder and the note is **louder** on the
> operators that are heard (the carriers) and **brighter** on the operators that
> are not (the modulators) — one number per operator, decided when the voice was
> programmed. Set `KVS` high and soft playing does not simply get softer: the
> operator is moved a long way down, and a soft note can disappear. **[DX7II only]** Velocity can also affect the
> pitch envelope and performance pan.

**What belongs to another document.** This one deliberately stops where the
neighbouring files start:

| the subject | the document |
| --- | --- |
| where the level sits in the operator: the chain of terms, and the two clamps | [`operators.md`](operators.md) §5 |
| what a level is worth in time: a shorter distance is a shorter envelope | [`envelope-generator.md`](envelope-generator.md) §2, §4 |
| the keyboard scaling, the other per-operator level input | [`keyboard-level-scaling.md`](keyboard-level-scaling.md) |
| the sensitivity of the amplitude side to the LFO (`AMS`), which shares the byte | [`operators.md`](operators.md) §6.4, [`lfo.md`](lfo.md) §5 |
| the controllers that *are* assignable, and why velocity is not one of them | [`controllers.md`](controllers.md) §2, §9 |
| the sensor: three contacts per key, the timer, the value that reaches the voice | [`hardware.md`](hardware.md) §4-§5 |
| the DX7II bit and the envelope it moves | [`envelope-generator.md`](envelope-generator.md) §7 |
| what the pan of a performance can be driven by | [`panning.md`](panning.md) §1 |
| the bytes: the packed operator block, field by field | [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §5 |
| the words a description puts on a voice that follows the touch | [`sound-description.md`](../tool/sound-description.md) |

**How the two machines are marked.** **[DX7II only]** means the DX7II FD/D has it
and a DX7 has not; **[both]** is written where a reader has a reason to suspect a
difference. `KVS` itself is **[both]**, byte for byte the same field, and a DX7
keeps it in the voice — there is no function parameter involved. The DX7II adds
one bit (§5) and one reader of velocity that is not an operator (§5). The tags on
the evidence are the repository's usual ones: **[official]** Yamaha
documentation, **[source]** another reference, **[verified]** checked against the
real dumps, **[open]** still a hypothesis.

**Where to see it.** Run `dxconvey show voice FILE.syx --slot 1 --sheet`.
The `vel` column beside `level` gives each operator's `KVS` (0–7), not the
velocity of a played note. The description can group several operators by
role and sensitivity.

---

## 1. From contact timing to initial velocity

The DX7 keyboard has two contacts per key that matter here, and the number is not
a pressure: it is the **time** between them.

> The time it takes for the transfer contact to connect with the make contact
> after separating from the break contact is recorded by the sub-CPU timer. This
> value is the Touch data. — *DX7 & DX9 Service Manual*, DX7 Circuit Description
> §2 **[source]**

**[DX7 only]** Yamaha specifies a 500 µs keyboard scan cycle **with the
keyboard and panel untouched**. This is the interval between readings under
that condition, not a specification of the timer tick or of the quantisation
of a keystroke. The timer resolution remains unverified.

The sub CPU reports `01H` (strongest) through `7FH` (weakest) to the main CPU,
with `00H` for key off. This is an internal code, not the MIDI velocity used
in §3. Higher nonzero MIDI velocities indicate harder strikes.

* **velocity is one number per key event**, taken before the note sounds. Nothing
  in the machine keeps measuring it: a note held for a minute has the velocity of
  its first millisecond. That is what makes it different from after touch, which
  is a pressure read continuously (and shares one eight-bit converter with the
  wheel, the breath sensor and the pedals);
* **The keyboard's MIDI output distribution is a separate question.** A
  seven-bit field does not show which values a player can actually produce.

## 2. The field: `KVS` 0-7, one per operator, on both machines

`KEY VELOCITY SENSITIVITY` is a three-bit field, so 0-7, and it is one of the 21
parameters of each operator: in the packed 128-byte voice it is the three bits
above `AMS` in the operator's byte 13, `|00|KVS(3)|AMS(2)|`, and the two bits below
it are the amplitude modulation sensitivity — the two sensitivities of one
operator share a byte and have nothing else in common
(`docs/instrument/dx7ii-sysex-format.md` §5). It is **[verified]** byte-identical
on a DX7 and a DX7II: the DX7II supplement neither rewrites nor extends it.

Three facts about where it lives:

* **it is a voice property, not a performance one.** It travels in the 128 bytes,
  so a conversion DX7II → DX7 keeps it as it is, and nothing a performance holds
  can rewrite those bits. Performance pan can still respond to velocity (§5);
* **0 means "the operator ignores the touch"**, so six zero
  KVS values make operator levels ignore initial velocity. Other DX7II
  features, including pitch-EG velocity and pan, may still respond;
* **it is per operator, so the same note can be louder *and* brighter, or
  brighter without being louder** — the combination is the point of the field.

## 3. What the term does: a level, added low, clamped twice

`KVS` does not scale the note: it adds a **level** to one operator, in the same
decibel domain where `OL`, the keyboard level scaling and the envelope levels add
up (`operators.md` §5 draws the chain). The manual's own description of *why* the
field exists is the sentence that surprises programmers:

> Since the maximum output level of any operator is always 99, if an operator is
> already set to 99, it might seem that no further output can be achieved using
> the velocity sensitivity. To get around this problem, the DX7 is designed so
> that the **nominal operator output level decreases as you program the operator
> for more key velocity sensitivity.** — *DX7 Operating Manual*, *Programming
> velocity sensitivity* **[official]**

The stored `OL` is not a ceiling on the model's velocity term. Soft strikes
usually reduce the effective level. Two models implement that mechanism with different
arithmetic, and the difference is worth stating because it decides how much a
soft note loses:

| | where the velocity term enters | the term |
| --- | --- | --- |
| **Dexed** (`dx7note.cc`) | the operator level, **after** the clamp at the top and **before** the clamp at silence | `((KVS · (velocity_data[v>>1] − 239) + 7) >> 3) << 4`, in microsteps (32 per internal level step) |
| **hexter** (`dx7_voice.c`) | the four **EG levels**, not the operator level | `level = level · scaled_output_level/99 + vel_adj`, with `vel_adj = velocity_ol_adjustment[v] · KVS` |

Dexed-model offsets from `dxconvey.envelope.scale_velocity`, divided by 32.
These are **internal steps before the lower clamp**, not edits to `OL`, dB
values or measurements of either keyboard.

| MIDI Note On velocity | KVS 1 | KVS 7 |
| --- | ---: | ---: |
| 1 | −14.5 | −104.5 |
| 64 | −2 | −14 |
| 98 | 0 | 0 |
| 100 | +0.5 | +0.5 |
| 127 | +1 | +7 |

The largest changes occur at low velocities. Adjacent even and odd velocities
share a table entry, and rounding means the two columns are not exact multiples.

One consequence is not about loudness alone. The operator level enters the envelope
as a **constant term added to every level**. During a falling segment between
two stored levels, that term cancels in the distance: if neither endpoint is
clamped at silence, the decay keeps its time. This does not apply to every
intermediate segment: a rising segment's speed also depends on its absolute
level, so its time can change even when the distance between levels does not.
What a lower level can shorten includes the parts that meet a **fixed edge** — the attack,
which starts from a fixed point in the **level** scale (about 50 dB below the top
at the nominal level, less at a lower one), and the fall to silence, which ends at
the floor.  Measured with the model on `R 50`,
`L 99, 85, 0, 0`: at velocity 64 with `KVS` 7 the attack falls from 155 to 92 ms
and the fall to silence (`R3`) from 1.10 to 0.954 s, while `L1`→`L2` stays at
146 ms.  The offset is applied by `dxconvey instrument envelope --velocity` (with `--kvs`)
to study an operator in isolation. Voice and performance sheets use stored
levels and do not accept a live-velocity override. The arithmetic is in
[`envelope-generator.md`](envelope-generator.md) §2 and §10.  On a modulator,
where the level is the brightness, a soft note is not only duller but also
*quicker to arrive*.

## 4. Carrier and modulator: louder against brighter

The rule is Yamaha's, and it is one sentence:

> If a carrier operator is controlled by Velocity Sensitivity, the result is a
> change in volume; if a modulator operator is controlled by Velocity
> Sensitivity, the result is a change in timbre. — *Advanced Controller Usage*
> **[official]**

The mechanism behind it is the one of [`operators.md`](operators.md) §4.2: a
carrier's output level is the volume of a component that is heard, a modulator's
output level is the depth of a phase deviation, i.e. how far the sidebands are
pushed. Three practical readings:

* **a `KVS` on a modulator is a touch-sensitive timbre** — the electric piano that
  barks, the brass that opens up, the bell that only rings when struck hard. The resulting
  spectrum depends on the routing and the frequency ratios;
* **`OL` 99 with a high `KVS` is a headroom decision**, and the manual warns about
  exactly that: the operator is quieter than 99 for every ordinary note, and only
  a hard hit brings it back to the top. A voice that "should be at 99" and sounds
  dull with soft playing is not broken; it is programmed;
* **`KVS` is not a velocity switch.** Whether a soft note remains audible
  depends on the combined levels of the carriers and their envelopes.

## 5. What a DX7II adds: one bit, and one reader that is not an operator

Two things on a DX7II relate velocity to something other than an operator level,
and both are **[DX7II only]**:

* **pitch EG by velocity** — a bit of the voice's supplement (`VPSW`, byte 4 bit 3
  of the packed record, `0x18 0E` in the parameter-change group). It makes *the
  pitch envelope follow how hard you play*: with it on, a note's pitch movement
  at the start is a function of the touch as well as of the four levels. What it
  scales exactly — the levels, the depth, the rates — is not in the sources this
  repository holds, and the field is declared **[open]** there
  ([`envelope-generator.md`](envelope-generator.md) §7 owns the parameter);
* **the pan of a performance can be driven by velocity** — the pan control's
  assign field is `0 = LFO, 1 = velocity, 2 = key`
  ([`panning.md`](panning.md) §1, the manual's *"Velocity"* of the pan/level
  effects). It is not a per-note effect: the manual's own note says that *"each
  new Velocity input … will reposition the audio … of **all notes currently
  sounding**"*, so the touch of the last key moves the whole mix.

The shared `KVS` layout does not establish that the keyboard sensors or the
velocity response curves are identical.

## 6. What a file holds, and what it never holds

The two halves of the subject live in different places, and only one of them is
in a `.syx`:

* **the sensitivity is in the file.** `KVS` is three bits per operator in the
  voice, so a dump says which operators follow the touch and how much;
* **a MIDI file can store a note's velocity; a voice dump cannot.** The
  Note On event records the strike, not the sensitivity settings;
* **`KVS` is not a DX7 function parameter.** A DX7's 128-byte voice carries `KVS`
  like any other operator parameter, and its function memory — one set for the
  whole instrument — has no velocity field to hold.

So the honest sentence about a dump is: *this voice was programmed to respond to
the touch this way*, never *this voice was played like this*.

## 7. What a corpus of patches does with it

The counts of the patches a lab may hold — how many operators follow the velocity,
with which sensitivity, and how often the headroom case of §3 occurs — are kept
beside the corpus they describe, not in this document, which is about the
instrument.

## 8. What is not verified

1. **The response curve is a model.** `velocity_data[64]` and the arithmetic of
   §3 are Dexed's, and the file's own comment sends the reader to its notes; no
   number in this document was measured on a DX7 or a DX7II here.
2. **Where the term enters, and how much it can exceed `OL`.** That the operator
   level is where the velocity is added, that the term is negative below ~velocity
   100 and that a hard hit can push it 7 steps above the stored `OL`, are the
   model's arithmetic; the manual describes the *effect* (*"the nominal operator
   output level decreases"*) and not the numbers, and hexter implements the same
   effect on the EG levels instead. The two readings should be compared before a
   conversion or a report claims anything about a level in dB.
3. **The DX7II's own law.** The DX7II has the same field and different chips; that
   its velocity curve is Dexed's is an assumption, not a measurement.
4. **What `VPSW` scales** in the pitch EG: the name (*pitch EG by velocity*) and
   the bit are verified, the behaviour is not documented in the sources held here.
5. **The actual DX7 keyboard velocity distribution** is not measured here;
   MIDI charts do contain note/velocity rows but do not measure that distribution.
6. Yamaha's DX7II technical booklet p. 15 documents `9n` velocity zero as key-off.
   That event is distinct from release-velocity support.

---

## 9. Sources

**Yamaha**

* **DX7 Operating Manual**, *Edit Mode*, `KEY VELOCITY SENSITIVITY`
  **[official]**: the field 0-7 and its *"Adjusting touch response"*; the same
  manual's *Programming velocity sensitivity* is the page of the headroom
  sentence quoted in §3.
  [chipple.net, Edit Mode](https://www.chipple.net/dx7/english/edit.mode.html).
* **Advanced Controller Usage** (the DX7II supplemental booklet)
  **[official]**: *"The keyboard itself is a very powerful and expressive
  controller … Key Velocity Sensitivity is programmed into each operator"*, and
  the carrier/modulator rule of §4.
  [PDF](http://www.keyops.com/aftertouch/DX_Supplemental_Booklets/07_Advanced_Controller_Usage.pdf).
* **DX7II FD/D Owner's Manual**, *Voice Effect data* (printed p. 53)
  **[official]**: the new voice parameters of a DX7II, the micro tuning and the
  pitch bend modes among them.
  [page 53](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=58).
* **DX7II FD/D Owner's Manual**, the *New* chapter **[official]**: *"The basic
  Voice of the new DX is almost exactly the same as that of the original DX7"* —
  general context, not evidence for the bit positions. See the [packed
  format](dx7ii-sysex-format.md) §5 for those.
  [PDF](https://usa.yamaha.com/files/download/other_assets/7/320817/DX7IIE.PDF).
* **DX7 Technical Analysis**, *Scan Cycle Time* and *Keyboard Operation*
  **[DX7 only]**: idle scan conditions and timing between contacts.
  [Yamaha booklet transcription](https://archive.org/stream/yamaha-dx-7-technical-analysis/Yamaha_DX7_Technical_Analysis_djvu.txt).
* **DX7 & DX9 Service Manual**, DX7 Circuit Description §2 **[source]**: the
  three key contacts and the sentence that the touch *"is recorded by the
  sub-CPU timer"*; §3 for the seven analog inputs of the converter, which do not
  include the keyboard. Summary in [`hardware.md`](hardware.md) §4-§5.
  [PDF](https://manuals.fdiskc.com/flat/Yamaha%20DX-7%20&%20DX-9%20Service%20Manual.pdf).
* **DX7 MIDI Data Format Sheet**: the packed operator block, `|00|KVS(3)|AMS(2)|`
  **[transcription]**
  ([abdn copy](https://homepages.abdn.ac.uk/d.j.benson/pages/dx7/sysex-format.txt)).

**Implementations**

* **Dexed / music-synthesizer-for-android** (Apache-2.0),
  [`source/msfa/dx7note.cc`](https://github.com/asb2m10/dexed/blob/master/source/msfa/dx7note.cc) **[tool, primary evidence]**: `velocity_data[64]` and
  `ScaleVelocity` (the curve of §3), and the order of `Dx7Note::update` —
  `scaleoutlevel` → `ScaleLevel` → `min(127, …)` → `<< 5` → `+= ScaleVelocity` →
  `max(0, …)` — which is where the two clamps of §3 come from.
* **hexter** (GPL-2.0), `src/dx7_voice.c` **[tool, primary evidence]**:
  `dx7_op_envelope_prepare` — `vel_adj = dx7_voice_velocity_ol_adjustment[velocity]
  * op->velocity_sens`, added to the four EG levels scaled by the output level
  (the second model of §3) — and `dx7_voice_recalculate_frequency`, which is the
  product of `docs/instrument/detune.md` §1.
* **`dxconvey/dx7.py`** **[verified]**: `key_vel_sensitivity` decoded from the
  packed byte, `docs/instrument/dx7ii-sysex-format.md` §5, and the supplement field
  `pitch_eg_by_velocity` of §5.

**This repository**

* `operators.md` §5 (the level chain and the clamps), §6.2 (the velocity at the
  operator, the sentence this document expands), §4.2 (the same parameter in the
  two roles).
* `envelope-generator.md` §2 (level against duration) and §7 (the DX7II
  parameters, `VPSW` among them), `keyboard-level-scaling.md` (the other level
  input, with the same level-to-time consequence), `hardware.md` §4 (the sensor),
  `panning.md` §1 (velocity as a pan source), `docs/tool/sound-description.md`
  (the description of touch response).
