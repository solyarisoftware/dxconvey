---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Operator envelope model, timing arithmetic, generated figures and release conventions."
verification: "Local numerical implementation, regression tests and cited model sources reviewed."
limitations: "Pitch-EG and controller-timing generalizations need narrowing; DX7II hardware timing is unmeasured."
---

# envelope-generator.md — the operator EG of a DX7 and DX7II voice

On both the **DX7** and **DX7II**, set four target levels and four rates per
operator. The times below are estimates from `dxconvey`, not measurements of
either instrument. The rates and levels are voice parameters
and live in the 128 bytes of the voice record, not in the 51 bytes of a
performance. The DX7II FD/D documented here adds, among other things, two
**Continuous Sliders** assignable in real time even to a single EG rate or level of
one operator **[DX7II only]**; a DX7 has no such function. §7 separates this
assignment from the other controllers and says how to use it.

**How the two machines are marked.** The tag is written where the statement is, not
in a table of its own. **[DX7II only]** means that the DX7II FD/D has it and a DX7
does not: no such setting, or no such function. **[both]** is written where a reader
has a reason to suspect a difference — the shape of the segments (§3.1) and the
control of an EG parameter while the note sounds (§5, §7). **[DX7 only]** exists as
the third tag and this document does not need it, because for the operator EG the
DX7II is a superset and §7 is the list of what it adds. The rest of the document
carries no tag because it holds for the two machines in the same way: the four rates
and four levels per operator, the level scale in decibels, the shape of the segments
and the times computed from them. The tag repeats the `dx7=` verdict that `dxconvey`
carries on every field of the AMEM supplement (`dx7.AMEM_FIELDS`), so the document
and the conversion report cannot drift apart.

The sheet that prints the values is `python3 -m dxconvey show voice FILE --slot N --sheet`,
which lists the four rates and the four levels of every operator; the command that
turns them into **seconds and a drawing** is `python3 -m dxconvey instrument envelope` (§10).

The questions it answers: **what it is and how to read it** (§0), **what the
parameters are** (§1-§2), **what shape the curves have and why the shape is not a
setting** (§3), **how long an envelope lasts, in seconds** (§4-§5), who changes
them (§6-§7), why a sound sometimes *seems* not to stop (§8), what is not verified
yet (§9), and a handful of EG types (§12).

**How it is written.** The document has two reading levels. Every section from §1 to §9
opens with an **"In a player's words"** box: what happens and what you hear,
with no formulas. Below it is the **technical detail** — numbers, model, sources.
A player can read §0 and the boxes; whoever implements, converts or verifies reads
the rest too. The examples of §12 carry a box each as well. The figures are not
drawn by hand: above each one a comment carries
the command that produces it, and a test regenerates it and compares (§10).

---

## 0. The envelope in two minutes (for a player)

**What it is.** An envelope says **how one thing changes over time while a note
sounds**: from the moment you press the key, for as long as you hold it down, until
after you let it go. On a DX7 and on a DX7II alike that "thing" is the intensity of
an *operator* (one of the six oscillators of a voice), and every operator has its
own envelope. Yamaha calls it **EG**, *envelope generator*. The structure they
share is R1-R4 and L1-L4; the DX7II adds the Continuous Sliders assignable in real
time to EG rates or levels **[DX7II only]** (§7), not a different basic model.

**What it is for, in two roles.** An operator can do one of two jobs
(`docs/instrument/dx7-algorithms.md` says which one in every algorithm):

* as a **carrier** it is heard directly, and its EG is the **volume** of the note:
  how the attack is, how long it lasts, how it fades;
* as a **modulator** it is not heard on its own, but it colours the sound of the
  carriers, and its EG is the **timbre**: when it is high the sound is rich and
  bright, when it falls it becomes softer and purer.

As a comparison: the EG of a carrier is the hand moving the **volume fader**, the
EG of a modulator is the hand moving the **brightness knob**.

**How it is made: a journey in four stages.** Imagine driving from home to four
stages one after the other. For every stage you decide two things: **where to
arrive** (a *level*, `L`) and **how fast to get there** (a *rate*, `R`).

| stage | what happens | parameters |
| --- | --- | --- |
| 1 · **attack** | you press the key: the sound rises towards its peak | `R1` (how fast), `L1` (how high, usually the maximum) |
| 2 · first fall | from the peak the sound settles | `R2`, `L2` |
| 3 · second fall | and keeps going towards the sustain level | `R3`, `L3` |
| **sustain** | while you hold the key the sound stays at `L3` | (none: it is `L3`) |
| 4 · **release** | you lift your finger: the sound heads for the end | `R4` (how long the tail lasts), `L4` (where it ends: usually 0 = silence) |

<!-- figure: dxconvey instrument envelope --rates 45,36,30,38 --levels 99,75,60,0 --axis level --plot --no-table --sustain 2 -->
```text
the six-operator line · [both]
   L
  99┤  ⢀⠗⠤⡀       ⠈            ⠈                  ⠅
    │  ⡎⠁ ⠈⠒⢄⡀    ⠈            ⠈                  ⠅
    │ ⢰⠁⠁    ⠈⠢⢄⡀ ⠈            ⠈                  ⠅
  75┤ ⡜ ⠁L1=99  ⠈⠢⡈ L2=75      ⠈                  ⠅
    │ ⡇ ⠁         ⠈⠉⠑⠢⢄⣀⡀      ⠈                  ⠅
    │ ⡇ ⠁         ⠈     ⠈⠉⠒⠢⢄⡀ ⠈L3=60             ⠅
    │⢸  ⠁         ⠈          ⠈⠉⠙⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠗⢄
  50┤⢸  ⠁         ⠈            ⠈                  ⠅ ⠑⠢⢄
    │⡜  ⠁         ⠈            ⠈                  ⠅   ⠈⠒⢄⡀
    │⡇  ⠁         ⠈            ⠈                  ⠅      ⠘⠢⣀
    │⡇  ⠁         ⠈            ⠈                  ⠅         ⠑⢄
  25┤⡇  ⠁         ⠈            ⠈                  ⠅           ⠉⠢⡀
    │⡇  ⠁         ⠈            ⠈                  ⠅             ⠈⠑⢄⡀
    │⡇  ⠁         ⠈            ⠈                  ⠅                ⠈⠑⠢⢄⣀
    │⡇  ⠁         ⠈            ⠈                  ⠅                     ⠉⠒⠢⢄⡀ L4=0
   0┤⡇  ⠁         ⠈            ⠈                  ⠅                         ⠈⠉⠉⠒⠒⠢⣀⣀⣀
    └┴──┴─────────┴────────────┴──────────────────┴───────────────────────────────┴──
     R1     R2         R3            sustain                     R4
     0                 2 s               4 s                6 s                8 s
     ↑ note-on (key down)                         ↓ note-off (key up)
```

Above, as an example, `R 45/36/30/38` and `L 99/75/60/0`: the vertical axis is the
**level `L`**, the one the instrument's display shows (99 the maximum, 0 silence).
The attack rises to the peak `L1=99` in 0.3 s; the sound settles at `L2=75`, then at
`L3=60` (the two falls); it stays there for as long as the key is down; when you
lift it (`↓ note-off`) the level falls to `L4=0` in about 3.4 s. The dotted vertical
lines are the borders between the stages; the arrows below the plot are the two
gestures of the player (`↑ note-on`, the key goes down; `↓ note-off`, the key comes
back up), at the exact point where they happen.

**Three rules for reading the numbers.**

1. **A large rate is fast.** It is the opposite of what happens on almost every
   other synthesizer, where the attack or release number is a *time*: here `R` is a
   **speed**, like a car's speedometer. `R=99` is almost instantaneous (a few
   milliseconds, and with a level jump you hear a *click*), `R=50` is about a second
   to cross the whole dynamic range, `R=0` is so slow that it lasts **minutes**.
2. **Level 0 is silence, 99 is the maximum.** They are not volume percentages (§2),
   but they are the numbers the display shows and the `voice` sheet prints.
3. **You do not write the time: it comes out.** A DX7 does not ask you for "one
   second": it asks you *where* to go and *how fast*, and the time is the **distance
   divided by the speed**. Same speed and a long way: it takes a while. Same speed
   and a short way: it takes little. That is why changing a level also changes the
   duration of that stretch (§1.2).

**If you come from an ADSR.** For a familiar attack, decay, sustain and release
shape, start with `L1 = 99`, `L2 = L3` and `L4 = 0`. The rates set how fast the
level moves, not a duration in seconds:

| in an ADSR | in the DX7 EG |
| --- | --- |
| attack (time) | `R1` — and you choose the destination `L1`, usually 99 |
| decay (time) | `R2` — with `L2` = the level it settles at |
| **sustain** (level) | `L3` — with `L2 = L3`, the third segment has no further level change |
| release (time) | `R4` — with `L4 = 0` |

The DX7 gives you more: an intermediate destination (the first fall can go
somewhere other than the sustain), the possibility of **rising** instead of falling,
and an `L4` other than zero (and we shall see that it is not harmless).

**What to keep in mind, as a player.**

* **The release can last minutes.** With a low `R4` the tail does not end, and the
  note *takes one of the 16 voices* of the instrument until the envelope has reached
  the bottom (§1.4, §5, §8).
* **With `L4` other than zero the release arrives at a non-zero level and the voice
  stays busy** even after that segment (§1.4, §8).
* **The keyboard speeds the envelopes up towards the treble**, never towards the
  bass: what is stored in the voice is the duration on the low notes (§4).
* **Output level, velocity and keyboard scaling can change modeled duration**,
  especially at fixed boundaries. Controller EG bias is applied after envelope
  advancement in the cited Dexed model; the same timing consequence is not established.

From here on comes the detail: what the parameters are, the level scale in decibels,
the shape of the curves, the times in seconds, and how they were verified.

---

## 1. The name: EG, not ADSR

> **In a player's words.** In an ADSR you say **how long** every stage lasts: "a
> half-second attack, a two-second release". The *where* is fixed: the attack always
> arrives at the maximum, the release always arrives at zero. In a DX7 it is the
> other way round: you say **where to go and how fast**, and the duration is a
> consequence. It is the difference between "I give you two seconds to go up" and
> "go up to the tenth floor at the speed of this lift": in the second case, if the
> floor is lower you arrive sooner. And since the destinations are four and you
> choose them, a DX7 envelope can do things an ADSR cannot: fall, rise, stop
> halfway, never switch off.

Yamaha calls it **EG** (*envelope generator*). It is not an ADSR — and that is not
a matter of vocabulary: it is a **different model**, and until that is clear the
numbers cannot be read.

### 1.1 Two ways of thinking about an envelope

An **ADSR** is made of **times** that lead to **fixed destinations**:

* the attack always goes to the maximum: you only choose its speed;
* the fall always goes to the *sustain* level, the only level you choose;
* the release always goes to zero: here too you only choose the speed.

A **DX7 EG** is made of **destinations** and **speeds**, four of each, and none of
them is fixed. Bo Tomlyn — one of the programmers of the DX7 factory patches — put
it like this in *Keyboard Magazine* in June 1985:

> On the ADSR, we have no control of the destination of the attack segment… The
> attack always goes to the same point; we can only control its speed. … Then
> when we take our finger off the key, the envelope is always going to go back
> down to zero, so again we have no control of the destination. We control only
> the rate of speed, using the release control. … But the Japanese sat back and
> said, "No, we think there is another approach to this concept." They gave us
> what are called levels and rates. **Envelope levels are actually controllable
> destination points. Instead of having one controllable destination, called
> sustain, we now have four.** Once we have set these levels, we then go on to
> say how fast we will get to each destination, using the four rate controls.

And he, in the same article, gives the key to reading them:

> for the rates, 00 is slow and 99 is fast, **just like on a car's speedometer**.
> In using the DX envelopes, you need to be aware that **time is equal to
> distance divided by rate of speed. That is, T=d/r**. … the rate setting actually
> determines the **angle or slope** of the envelope segment; lower rate settings
> approach closer to the horizontal. Since the angle is constant, when the levels
> are closer together vertically they will also be closer together on the
> horizontal (time) axis.

Three sentences worth a manual: **the rate is the angle of the segment, the level
is where the segment ends, and the duration is the distance divided by the speed.**

| | classic ADSR | DX7 EG |
| --- | --- | --- |
| what you write | 3 times + 1 level | 4 speeds + 4 levels |
| the number you write | a time (in ms or in time units) | a speed 0-99 (0 = slow, 99 = fast) |
| destination of the attack | fixed (the maximum) | **you choose it**: L1 |
| destination of the release | fixed (zero) | **you choose it**: L4 |
| how many targets in all | one, the sustain | four |
| how many segments | 3 (A, D, R) | 4 (R1-R4) |
| duration of a segment | *is* the parameter | is the **result**: distance ÷ speed |
| the sustain | is a level, and the envelope stays there by construction | is L3, and it stays there **only because the key is still down** |
| parameters to write | 4 | 8, for each of the 6 operators (plus the pitch EG) |

### 1.2 The practical consequence

> **In a player's words.** Take three envelopes with the **same `R2`**, falling from
> the peak to three different levels: one down to silence, one down to `L=70`, one
> down to `L=85`. They have the same slope, but not the same time: whoever has
> further to go falls for longer. So on a DX7 **moving a level also changes the
> duration of that stretch**, even if you have not touched the rate. They are two
> knobs on the same phenomenon: the speed and the distance to travel.

Since you cannot write "attack = 1 second", **the same speed gives different
durations**. With R2 = 50 (which is worth 72 dB/s):

| the fall goes from | to | distance | it lasts |
| --- | --- | --- | --- |
| 99 | 0 | 90 dB | **1.25 s** |
| 99 | 70 | 21 dB | **0.29 s** |
| 99 | 85 | 10.5 dB | **0.15 s** |

<!-- figure: dxconvey instrument envelope --rates 50 --levels 99,0,0,0 --levels 99,70,70,0 --levels 99,85,85,0 --plot --no-table --sustain 0.3 -->
```text
the six-operator line · [both]
  dB
   0┤   ⢀⠎⠢⡀                               L2=L3=85 ⠅
    │  ⢀⠇  ⠈⠢⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⡅
    │  ⡸     ⠈⠢⣀                           L2=L3=70 ⠝⠢⡀
 -20┤  ⡇        ⠑⢄⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⡅ ⠈⠢⡀
    │ ⢸           ⠑⢄                                ⠍⠢⡀ ⠈⠢⡀
    │ ⡇             ⠑⠤⡀                             ⠅ ⠈⠒⢄ ⠈⠑⢄
    │⢸                ⠈⠢⡀                           ⠅    ⠑⢄  ⠑⢄
 -40┤⢸                  ⠈⠢⡀                         ⠅      ⠑⢄  ⠑⢄⡀
    │⡎                    ⠈⠒⢄                       ⠅        ⠉⠢⡀ ⠈⠢⡀
    │⡇                       ⠑⢄                     ⠅          ⠈⠢⡀ ⠈⠢⡀
 -60┤⡇                         ⠑⢄                   ⠅            ⠈⠢⣀ ⠈⠢⢄
    │⡇                           ⠉⠢⡀                ⠅               ⠑⢄  ⠑⢄
    │⡇                             ⠈⠢⡀              ⠅                 ⠑⢄  ⠑⢄
    │⡇                               ⠈⠢⣀            ⠅                   ⠑⠤⡀ ⠑⠢⡀
 -80┤⡇                                  ⠑⢄  L2=L3=0 ⠅                     ⠈⠢⡀ ⠈⠢⡀
    │⡇                                    ⠑⢄⣀⣀⣀⣀⣀⣀⣀⣀⣅⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣈⣢⣀⣀⣈⣢⣀⣀⣀
    └───────────────────────────────────────────────┴────────────────────────────────
     0           0.5 s         1 s          1.5 s          2 s          2.5 s
     ↑ note-on (key down)                           ↓ note-off (key up)
```

The three curves start together, have **the same slope** (the same `R2`) and each
stops at its own level: `L2=L3=85` after 0.15 s, `L2=L3=70` after 0.29 s, `L2=L3=0`
after 1.25 s. Then the sustain, and at `↓ note-off` the three fall with the same
`R4`: the three release lines are parallel.

And that is why "changing a level" in a hand-edited patch **also changes the
duration** of that segment. In a DX7 the two parameters are two knobs on the same
phenomenon: the speed and the distance to travel.

### 1.3 The map

> **In a player's words.** The figure below is the one from §0, but with the vertical
> axis in **decibels** instead of levels `L`. It is a scale that matches how the ear
> hears volume: from the maximum (0 dB) downwards, every 6 dB the amplitude halves.
> Down there (−90 dB) is silence. The stages are read from left to right as before;
> the table below says, for each of them, **what you hear**.

<!-- figure: dxconvey instrument envelope --rates 40,35,30,35 --levels 99,70,60,0 --plot --no-table --sustain 2 -->
```text
the six-operator line · [both]
  dB
   0┤   ⢠⠓⠢⢄⡀        ⠈       ⠈               ⠨
    │  ⢠⠃⠁  ⠈⠒⠤⡀     ⠈       ⠈               ⠨
    │ ⢀⠇ ⠁     ⠈⠑⠢⣀  ⠈L2=70  ⠈               ⠨
 -20┤ ⢸  ⠁L1=99    ⠉⠒⢌⣀      ⠈               ⠨
    │ ⡇  ⠁           ⠈ ⠉⠑⠒⠤⢄⣀⠈L3=60          ⠨
    │ ⡇  ⠁           ⠈       ⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠩⠒⠤⡀
    │⢸   ⠁           ⠈       ⠈               ⠨  ⠈⠑⠢⢄
 -40┤⢸   ⠁           ⠈       ⠈               ⠨      ⠉⠒⢄⡀
    │⡎   ⠁           ⠈       ⠈               ⠨         ⠈⠑⠢⣀
    │⡇   ⠁           ⠈       ⠈               ⠨             ⠉⠢⢄⡀
 -60┤⡇   ⠁           ⠈       ⠈               ⠨                ⠈⠒⠤⣀
    │⡇   ⠁           ⠈       ⠈               ⠨                    ⠑⠢⢄
    │⡇   ⠁           ⠈       ⠈               ⠨                       ⠉⠒⠤⡀
    │⡇   ⠁           ⠈       ⠈               ⠨                          ⠈⠑⠢⣀  L4=0
 -80┤⡇   ⠁           ⠈       ⠈               ⠨                              ⠉⠢⢄⡀
    │⡇   ⠁           ⠈       ⠈               ⠨                                 ⠈⠑⠤⣀⣀⣀
    └┴───┴───────────┴───────┴───────────────┴────────────────────────────────────┴──
      R1      R2        R3       sustain                      R4
     0              2 s             4 s             6 s             8 s
     ↑ note-on (key down)                    ↓ note-off (key up)
```

The vertical axis is in dB below the maximum (not in amplitude: §2); the horizontal
axis is time, in seconds. The plot is computed with `R 40/35/30/35` and
`L 99/70/60/0`. Reading from the left:

| segment | rate | goes to | what you hear | notes |
| --- | --- | --- | --- | --- |
| 1 · attack | **R1** | **L1** | the sound is born and rises to the peak | it starts from where the envelope is: **from silence**, for a new voice |
| 2 · first fall | **R2** | **L2** | from the peak the sound falls | if L2 > L1 it is a rise instead |
| 3 · second fall | **R3** | **L3** | it settles at the sustain level | if L3 > L2 it is a rise instead (it is legal, and it is used) |
| *sustain* | — | — | the sound stands still while you hold the key | **it is not a parameter**: it is the level L3, and it stays there only because the key is still down |
| 4 · release | **R4** | **L4** | you lift your finger and the sound fades | it starts from wherever you are at that moment, not from L3 |

The DX7 manual (text version, *Edit Mode*) is explicit about the two nibbles:

> The parameters which determine the "shape" of the envelope are RATE 1 through
> RATE 4 and LEVEL 1 through LEVEL 4. **The RATE parameters determine how long it
> takes the envelope to reach one LEVEL from another.**

> RATE: … Each RATE parameter can be set from 0 to 99. **A 0 setting produces the
> longest (slowest) RATE, and a 99 setting produces the fastest RATE.**

> LEVEL: … Each LEVEL parameter can be set from 0 to 99. **0 is no output, while
> 99 is maximum level.** Normally LEVEL 4 will be set at "0". In this case LEVEL 1
> should be greater than "50" to ensure proper EG operation.

The last line is a warning about *distances*: if L1 is too close to L4 (normally 0),
the attack has little way to go and with a low rate it is not heard. The manual
advises L1 > 50. *(Our reading, consistent with the model of §3: an attack starts at
once from about −50 dB, which corresponds to L≈32; an L1 below that threshold is
reached at once, whatever R1 is. The manual does not explain it.)*

**In this example the initial rise jumps to about −50 dB.** The model applies
that jump only to a rise starting below 1716 units. A rise starting above
that point continues from its current level. In the example, the vertical stroke at the left edge of a figure is that jump, drawn in one
column because it costs no time. A rise that aims below that point is over at once,
whatever its rate. That is also why the note-on has no vertical line of its own: the
first dot of the time axis carries the tick and the arrow of the last row names the
event, while a line through every row said that something happened there without
saying where the level starts.

**Legend.** The dotted vertical lines are the borders of the segments, the key up the
firmer one. Under the axis there is one mark for each border, with the name of the
segment (`R1`…`R4`, `sustain`) in the middle of its stretch, then the times, then the
arrows. The labels `L1=99`… say at which level each segment arrives; where there is no
room next to the curve they are left out, and the table of `dxconvey instrument envelope` gives
them all. The figures are computed with the model of §4.

### 1.4 `L4` is not just "the end"

> **In a player's words.** If the release does not lead to silence — `L4` other than
> zero — the R4 segment still ends: the envelope reaches L4 and stays at that level,
> so the sound **does not fade** and the voice stays busy. Even with `L4` close to
> zero and a very low `R4`, the tail can last minutes. That is why a pad can "hang",
> and why after a few notes the instrument starts taking away the oldest ones (§8).

The DX7 manual (p. 34):

> Normally Level 4 will be set to zero because if it is at a non-zero point the
> sound will not fall to silence when you release the key.

**A nonzero `L4` can leave a tail, but does not guarantee audible sound.**
The operator's effective target and its role matter. The manual (p. 32)
warns about the following case:

> If you program a carrier envelope so LEVEL 4 is greater than 0, the sound will
> not die. If you program RATE 4 at or near 0, the sound will seem to last
> "forever". Even if you then reset LEVEL 4 to 0 and RATE 1 to 99, the sound will
> continue until you play 16 notes, the 16th note cancels the last "lingering"
> note that was programmed with the previous settings.

Dexed's `Env::isActive()` tests an initialised envelope's stage and stored
`L4`, not its amplitude. After R4 it returns true for `L4 > 0`. At `OL=99`
without velocity adjustment, `L4=1` and `L4=0` both reach the same 16-unit
floor, yet only the former passes that test. This is not a hardware voice
allocation rule.The numbers over a corpus are kept beside the corpus.

## 2. The level scale: about 0.75 dB per step on average

> **In a player's words.** Levels 0-99 **are not volume percentages**: they are the
> marks on a logarithmic scale. Above the low-level region and away from the
> floor, **lowering `L` by 8 halves the amplitude**. At `OL=99`, `L=91` gives
> half the amplitude of `L=99`, `L=70` about one eleventh and `L=50` one
> sixty-fourth. On a modulator this changes the depth of modulation.

The default plot shows dB relative to `L=99`, `OL=99` without velocity or
key scaling. **−6.02 dB means half the amplitude**, not necessarily half the
perceived loudness. In the local model:

* inside the operator the step is **0.0235 dB**, 256 of which make one halving of
  the amplitude;
* from `L=20`, consecutive changes alternate between 0 and about 1.505 dB;
* from `OL=20`, each output-level step contributes about 0.7526 dB before
  the floor is applied. The envelope and output contributions add in dB;
* the whole L 0→99 field covers **~90 dB**, and the last stretch (L below 20) is
  nonlinear. At the reference settings `L=0` and `L=1` both hit the **floor**.
  The table treats this as silence, not a measured zero signal.

| L | 0-1 | 5 | 10 | 20 | 30 | 40 | 50 | 60 | 70 | 80 | 90 | 99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dB below the maximum | −90 (silence) | −80 | −72 | −59 | −51 | −44 | −36 | −29 | −21 | −14 | −6 | 0 |
| amplitude against the maximum | 0 | 1/10 000 | 1/4 000 | 1/850 | 1/360 | 1/150 | 1/64 | 1/27 | 1/11 | 1/5 | 1/2 | 1 |

*(The values are those of the Dexed model, which quantises the level in pairs: for
`L ≥ 20` an even `L` and the odd one after it give the same internal level, as `L=90`
and `L=91`; the average step stays 0.75 dB.)*

**What it means in practice.** L=70 is **21 dB below the maximum** (about one
eleventh of the amplitude); from L=99 to L=91 the operator is already at **half**;
and the last 10 points (L 90→99) are worth **6 dB in all**: they are the final
stretch of every attack, the one that on modulators is not heard as "louder" but as
"brighter". The output level behaves the same way: an operator with L1=99 and OL=70
sounds ~22 dB below the maximum.

Tomlyn again, because the point is counter-intuitive:

> the operator's output level control interacts with its envelope settings. When
> you reduce the output level, you are actually lowering all four envelope level
> settings in some proportion… **So lowering the output level of an operator will
> speed up its entire envelope.**

The mechanism is simple. **The output level and the EG levels add up in dB**:
above `OL=20`, lowering OL by N steps moves unclamped targets down by about
N·0.75 dB, provided OL stays in that range. The
**floor** (silence) does not move instead. So a stretch that fell to silence now has
less way to go, and an attack that started at −50 dB has less way to go to reach the
peak, which is now lower; and since the duration is the distance divided by the
speed, **the parts that meet a fixed edge last less** — the attack and the fall to
silence. A decay between two stored levels keeps its time, because the output-level
term cancels between them. With `R=50`, taking the OL from 99 to 70
shortens the fall from 99 to 0 from 1.25 s to 0.94 s and the attack from 155 ms to
54 ms, and a decay `L 99→85` stays at 146 ms. Velocity and keyboard level
scaling can similarly change modeled durations. Controller EG bias is applied
after envelope advancement in the cited Dexed implementation; the same timing
consequence is not established for it.

## 3. The shape of the segments

> **In a player's words.** The fall of a sound that dies away — the release of a
> string, of a bell, of a pad — the DX7 does **at a constant speed in decibels**: to
> the ear it is a regular and natural fall, because the ear hears in decibels. On a
> plot with a linear amplitude axis that fall becomes a curve that slows down as the
> sound approaches zero (it is an *exponential*). The attack is another story: it
> starts from a point already fairly high (about −50 dB, not from absolute silence),
> rises quickly and slows down approaching the peak. It is this initial "snap" that
> makes the DX7 attack crisp even when the rate is not extreme.

The two halves of the envelope **are not symmetric**, and it is this asymmetry that
makes the character of the DX7 (Chowning, 1973: *"A general characteristic of
percussive sounds is that the decay shape of the envelope is roughly
exponential"*, while the attacks of the brass and woodwind examples are *"much
closer to linear"*).

| | shape | evidence |
| --- | --- | --- |
| fall and release (R2, R3, R4) | **purely exponential**: a *straight line* in dB | measured on the signal of a DX7 (tlbflush, 2017: the segment is a straight line on a logarithmic scale); the same in the two independent models |
| attack (R1) | **not** the mirror image: faster and "straighter" | at the same rate number, the attack from silence to 99 lasts **~1/8** of the time of a fall across the whole scale (155 ms against 1.25 s at R=50) |

The attack and the fall **at the same rate** (R=50), in one continuous envelope: it
rises to 99 in 155 ms and comes back to zero in 1.25 s. Linear amplitude axis
(percentage of the maximum), so the attack looks almost a straight line and the fall
a curve:

<!-- figure: dxconvey instrument envelope --rates 50 --levels 99,0,0,0 --axis amplitude --plot --no-table --sustain 0.1 -->
```text
the six-operator line · [both]
   %
 100┤        ⣇                                                               ⠁    ⠅
    │       ⢰⢹ L1=99                                                         ⠁    ⠅
    │       ⢸⠁⡇                                                              ⠁    ⠅
    │       ⡜⠁⢸                                                              ⠁    ⠅
  75┤       ⡇⠁ ⡇                                                             ⠁    ⠅
    │      ⢰⠁⠁ ⠸⡀                                                            ⠁    ⠅
    │      ⢸ ⠁  ⢣                                                            ⠁    ⠅
    │      ⡎ ⠁  ⠈⡆                                                           ⠁    ⠅
  50┤     ⢀⠇ ⠁   ⠘⡄                                                          ⠁    ⠅
    │     ⢸  ⠁    ⠘⡄                                                         ⠁    ⠅
    │     ⡇  ⠁     ⠘⡄                                                        ⠁    ⠅
  25┤    ⢰⠁  ⠁      ⠈⢆                                                       ⠁    ⠅
    │    ⡜   ⠁        ⠑⡄                                                     ⠁    ⠅
    │   ⢠⠃   ⠁         ⠈⠑⢄⡀                                                  ⠁    ⠅
    │  ⢀⠎    ⠁            ⠈⠑⠢⢄⣀                                          L2=0⠁    ⠅
   0┤⣀⠤⠊     ⠁                 ⠉⠉⠒⠒⠒⠢⠤⠤⠤⠤⠤⠤⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣁⣀⣀⣀⣀⣅⣀⣀
    └┴───────┴───────────────────────────────────────────────────────────────┴────┴──
        R1                                  R2
                                                                             R3
     0       0.2 s     0.4 s      0.6 s     0.8 s      1 s      1.2 s      1.4 s
     ↑ note-on (key down)                                       note-off (key up) ↓
```

The flat tail on the right is the fall that has run out on the floor: the `%` sign at
the top left recalls that the axis is a percentage of the maximum amplitude, not in dB
as in the previous figures.

The mechanism, from the reverse-engineered model (msfa/Dexed): **falling**, the level
loses a fixed number of units per clock, so it goes down in a straight line in dB.
**Rising**, the step is not fixed: it is multiplied by `floor(17 − level/256)`, a
factor worth **10** just above the starting point (−50 dB) and going down in steps to
**2** at the top: the rise is much faster from low down than from high up, and it
slows down approaching the peak. Moreover the level is *pushed* at once out of the
silence floor, to about −50 dB, at note-on (and in every rise that starts below that
point): that is what makes the attack crisp even with rates that are not extreme.
(An attack that *aims* at a level below −50 dB, that is L1 below about 32, gets there
at once.)

There is one last detail of shape that some patches exploit: the crossing of levels
31→32 has a **compensation** (the rise is speeded up) and the boundary cases behave
irregularly — hexter emulates it with a table of its own and quotes the patch
*"Watergarden"* from the original ROM cartridge as an example of behaviour that is
deliberately exploited.

### 3.1 The shape is not a parameter

**[both]** Neither a DX7 nor a DX7II **lets you choose the shape** of a segment: the
law is a property of the instrument, not a setting of the voice. The operator block
of a voice record is 17 bytes and holds four rates, four levels and the scaling
fields, and nothing else (§10); the same block is the operator of a DX7 and of a
DX7II (`docs/instrument/dx7ii-sysex-format.md` §5, and the DX7II adds its 35 bytes of supplement
*beside* the voice, §6), and the field-by-field cross-check with Dexed finds no field
that one machine has and the other has not. There is no
"linear or exponential" switch to look for, on either machine: the question "can the
curve be edited?" has the same answer on the two, and the answer is **no**.

**The curves a voice does carry are a level map, not a shape.** Every operator has
`LC` and `RC` (0-3: −LIN, −EXP, +EXP, +LIN), the two **keyboard level scaling**
curves, and they are in the same 128 bytes on **both** machines; the DX7 manual
describes them in the same words as the DX7II one does (button 21):

> Either curve may then be set to any of the four characteristics: negative linear,
> negative exponential, positive exponential, positive linear.

They scale the **level** of the operator along the keyboard — and since a level is
also a distance to travel, a scaling curve changes the **duration** of the segments
as well (§2). That is an editable curve, and it is not the curve of the envelope:
the segment still reaches its target with the law of this section. It has a
document of its own, because the two curves of the keyboard level scaling, the
break point and the two depths are a subject in themselves:
`docs/instrument/keyboard-level-scaling.md`. What the DX7II
adds around the keys is not a curve of the EG but the *fractional* key scaling of
each operator **[DX7II only]**, which `convert` reports as "forced to normal" when a
voice goes back to a DX7 (`docs/tool/dx7ii-to-dx7-conversion.md`).

**The same law, in other silicon.** The two machines draw the envelope with
different chips — YM21290 EGS with the YM21280 OPS in the DX7, YM3609 EGM with the
YM2604 OPS2 in the DX7II and in the TX802 (§5.2, §11) — so "the same shape" is a
statement about the parameter set and about the model of §4, not a measurement of a
DX7II. What is measured is a DX7 (tlbflush, 2017); the model is the DX7's. §9 keeps
the point open.

## 4. The rate is a speed, not a time

> **In a player's words.** The number `R` is the speed with which the sound moves
> towards the next level, and every **6 points or so** of `R` the speed **doubles**.
> To get an idea, for a fall from the maximum to silence: **`R=0` is extremely slow
> (more than 5 minutes)**, `R=20` about 40 seconds, `R=30` about 11 seconds, `R=40`
> about 4 seconds, **`R=50` about 1.25 seconds**, `R=60` about half a second, `R=70`
> less than a fifth of a second, `R=99` a few milliseconds (a *click*). For an attack,
> at the same `R`, it takes about an eighth of the time. Remember the *rate scaling*
> (below): **on the keyboard the envelope speeds up as you go up**, so the times
> written here hold for the lowest notes.

`dxconvey` borrows the level mapping and rate quantisation from msfa/Dexed,
then computes travel times continuously between level boundaries. It uses
49,096 samples/s and a 64-sample reference block. This is not a sample-by-sample
Dexed render or a reconstruction of Yamaha's clock logic. The formulas below
omit velocity and keyboard level scaling:

```
L -> internal level, 256 units per halving of the amplitude (6.0206 dB):

    s(n) = 28 + n                      for n >= 20        (n = level 0...99)
    s(n) = 0 5 9 13 17 20 23 25 27 29 31 33 35 37 39 41 42 43 45 46   for n < 20
    units(L, OL) = max(16, ((s(L) >> 1) << 6) + (s(OL) << 5) - 4256)
    dB_below_top(units) = (units - 3840) * 20*log10(2)/256
                        = (units - 3840) * 0.0235180     1 unit = 0.0235180 dB
    L=99 at OL=99 is 3840 units (0 dB); 16 units is the floor (about -90 dB)

R -> speed, in dB/s, of a falling segment:

    q(R) = floor(R * 41 / 64)                            q = 0...63,  R = 0...99
    v(R) = (4 + (q mod 4)) * 2^floor(q/4) * 0.0704735    the speed doubles every
                                                         4 of q, i.e. every ~6.2
                                                         steps of R; the rounded
                                                         constant is derived from
                                                         49096 * UNIT_DB / (64 * 256)
    duration of a segment = distance in dB / v(R)        (the same T = d/r of
                                                         Tomlyn)

keyboard rate scaling (RS = 0...7) only adds to q, it can never slow down:

    q += (RS * min(31, max(0, floor(note/3) - 7))) >> 3  note = MIDI note number
    the inner term is 0 through MIDI note 23 and reaches 31 at note 114;
    with RS=7 the offset reaches +27, about 100 times the
    speed. The sum is then clamped to 63

any rising segment (including R4) uses the same v(R) with a variable multiplier:

    step * floor(17 - units/256)                         fast near silence, slow
                                                         near the top; a rise that
                                                         starts below 1716 units
                                                         (about -50 dB) jumps to
                                                         1716 units at once; the
                                                         implementation computes
                                                         ceil(17 - units/256) - 1,
                                                         which differs by one only
                                                         exactly on a band edge

if the key stays down through R3, sustain is the remaining hold time at L3.
earlier key-up interrupts the current segment and starts R4 from that level.
```

So **the speed doubles every 4 of q**, that is every ~6.2 steps of R. It is the same
`T = d/r` of Tomlyn, with `r` in dB/s. (The "smooth" formula `0.2819 · 2^(q/4)` dB/s,
found in the reverse engineers' notes and used by an earlier draft of this document,
coincides every 4 steps of q and departs from it by up to 6-7% in between: the
difference is the `4 + q mod 4`, which is linear instead of exponential.)

| R | speed | fall across the whole range (~90 dB) | one halving (6 dB) | attack 0→99 |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0.28 dB/s | 5 min 19 s | 21.4 s | 39.7 s |
| 10 | 0.85 dB/s | 1 min 46 s | 7.1 s | 13.2 s |
| 20 | 2.26 dB/s | 39.9 s | 2.7 s | 5.0 s |
| 30 | 7.9 dB/s | 11.4 s | 763 ms | 1.42 s |
| 40 | 22.6 dB/s | 3.99 s | 267 ms | 496 ms |
| 50 | 72.2 dB/s | 1.25 s | 83 ms | 155 ms |
| 60 | 216 dB/s | 415 ms | 28 ms | 52 ms |
| 70 | 577 dB/s | 156 ms | 10 ms | 19 ms |
| 80 | 2 021 dB/s | 45 ms | 3 ms | 5.5 ms |
| 90 | 5 773 dB/s | 16 ms | 1 ms | 1.9 ms |
| 99 | 16 165 dB/s | 5.6 ms | 0.4 ms | 0.7 ms |

(The "attack" column uses the rise model of §3, not the fall formula: they are two
different things, and it is the first place where an ADSR and an EG diverge. It
includes the initial jump to −50 dB. The duration columns are what
`dxconvey instrument envelope` prints; the 6 dB column is 6.0206 / v(R).)

At R=99 every segment is practically instantaneous, and the level jump is heard **as
a click** — Tomlyn already noted it in 1985: *"if any of the envelope rates is set to
99 and there is a difference between that level setting and the previous level
setting, you will get a click in your sound"*.

**The rate scaling cannot slow down.**

> **In a player's words.** On a real piano the low notes sound for a long time and
> the high ones die away quickly. The DX7 *rate scaling* does this, and **only**
> this: you get it by speeding the envelope up as you go up the keyboard. So the
> release you wrote in the voice is the release of the **lowest notes**; on the others it
> is shorter. The opposite (an envelope that slows down as you go up) does not
> exist. Example with `R=40` (a 4 s fall on the lowest A) and rate scaling 7:
>
> | note (MIDI, Yamaha name) | A−1 (21) | C1 (36) | C2 (48) | **C3 (60)** | C4 (72) | C5 (84) | C6 (96) |
> | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
> | the same fall lasts | 4.0 s | 2.0 s | 1.25 s | **0.62 s** | 0.36 s | 0.18 s | 0.10 s |
>
> That is, high up the sound is **forty times shorter** than low down.

The DX7 manual (p. 13):

> The minimum setting (0) produces no scaling, so rates R1, R2, R3 and R4 are the
> same on all keys, whereas the maximum setting (7) speeds up the rates more and
> more as you move from the lowest to the highest notes.

So the value stored in the voice **is the value of the low notes**: going up, the
rate grows (the offset is `(RS · min(31, note/3 − 7)) >> 3` on q, and with RS=7 at
the top of the keyboard it is worth **+27 of q, that is about 100 times the speed**:
102 times at low rates, less at high ones, because the sum is clamped to 63 — at
R=60 it is about 75 times, at R=90 about 3, at R=99 exactly 1). The manual sentence that describes the effect —

> The EG for each operator can be set for a long bass decay and short treble
> decay - as in an acoustic piano.

— must be read like this: **the bass is the programmed version, the treble is the
speeded-up one**. There is no rate scaling that slows down. (The times in the table
above are computed with the same rates and levels and `--rate-scaling 7 --note N`.)

## 5. How long an envelope can last

> **In a player's words.** On a DX7 a sound can last **much longer than you think**.
> A single release with `R4=0` lasts more than five minutes; the whole envelope of
> one operator, with every stage slow and a zig-zag path (up, down, up, down),
> reaches **almost twelve minutes** (§5.1).It is not a theoretical case: such voices exist. The other side of the coin is that the envelope of *one* voice
> does not tell you how long "the note lasts": you have to look at the carriers for
> the volume and at the modulators for the timbre (§6).

To compare the **maximum times per segment** the distance to travel has to be fixed:
rate and level together determine the duration. The table assumes the longest path,
about 90 dB (L=99 ↔ silence), output level 99, low notes and rate scaling 0. The
minimums quoted are those of the same path at R=99; if two consecutive levels
coincide, that segment lasts **0 ms** instead. On a DX7II the Continuous Sliders can
change a rate or a level while the note sounds, so even these times change in real
time **[DX7II only]** (§7); a DX7 has no such assignment, so its rates move only from
the panel, one parameter at a time — and what a note that is already sounding does
when a rate changes under it is one of the points left open in §9.

| segment | minimum on the full path | maximum on the full path |
| --- | --- | --- |
| attack R1 (rise from note-on to L1=99) | **0.7 ms** (R=99) | **39.7 s** (R=0) |
| fall R2/R3 (99 ↔ silence) | **5.6 ms** (R=99) | **5 min 19 s** (R=0) |
| release R4 (99 ↔ silence) | **5.6 ms** (R=99) | **5 min 19 s** (R=0) |

These are extremes of the model, not fixed durations of each stage: for instance, at
R=50 a 6 dB fall lasts about 83 ms, while the full 90 dB fall lasts 1.25 s. To
compare concrete examples in the appendix we assume that the player releases the key
**one second after L3 has been reached**; the sustain time adds to the time taken to
arrive at L3 and does not change the duration of the R4 segment itself. If the key is
released earlier, R4 starts from the level reached at that moment (§4).

The maximum of the release is not an oddity of the model: **the DX7 manual says it
itself** (p. 32) —

> At the slowest setting for RATE 4, the sound can linger for so long that you
> think the note is stuck (up to 3 minutes).

— and §5.2 has the double check of the numbers.

### 5.1 The maximum duration of one operator, in seconds

At `OL=99` with no velocity or scaling offsets, no early key-up and no
added sustain, the maximum **travel time** is obtained with every rate at 0 and the
longest possible path between the four levels. Since a segment can fall across the
whole range but has to *rise* in order to fall again, the longest path is not
monotone: it is a **zig-zag**. (Non-monotone EGs are no oddity: L2 below L1 and L3
above L2 is really used.)

| what is measured | value |
| --- | --- |
| the **four segments** of one operator, all at R=0 and zig-zag (`L 99/0/99/0`) | **717 s ≈ 11 min 57 s** |
| of which: two full falls | 2 × 319 s (the maximums of the table above) |
| of which: two rises | 2 × 39.7 s |
| the **sustain** in between | **however long you hold the key**: it is not a parameter, it is L3 |
| the tail with `L4 > 0` | R4 ends; the stored level keeps the Dexed envelope active, not necessarily audible (§1.4) |

```
R1  39.7 s (rise)  +  R2  319 s (fall)  +  R3  39.7 s (rise)  +  R4  319 s (fall)  ≈  717 s ≈ 11 min 57 s
```

Two warnings about the count:

* **splitting one fall in two adds nothing.** Falls are straight lines in dB, so
  `R2 = 99→40` and `R3 = 40→0` last together exactly as long as `R2 = 99→0`: with
  R=0, 319 s in both cases (154.8 s + 164.2 s). To get two full falls you have to rise
  in between, and that is why the maximum is the zig-zag;
* **the sustain adds** to these numbers and has no maximum. As long as the key is
  down the level stays at L3, so the time for which the voice stays busy can exceed
  the twelve minutes by as much as you like.

  The times are the ones `dxconvey instrument envelope`
produces from the parameters read out of the dumps.

### 5.2 The double check of the numbers

The times in this document come from a model, not from a stopwatch, so it is worth
saying on how many independent checks they rest.

| check | what it says |
| --- | --- |
| **The DX7 manual** (p. 32) | *"at the slowest setting for RATE 4, the sound can linger… (up to 3 minutes)"*: the minutes-long release is documented by Yamaha, not merely deduced |
| **hexter versus the local model** | The previously reported endpoint comparisons are close: 39.6 versus 39.7 s for the slowest full rise, 317 versus 319 s for the slowest full fall, about 6 ms for the fastest full fall. Intermediate rates have not been rechecked against hexter. |
| **Dexed `Env::init_sr` and `Env::advance`** | Dexed scales increments relative to 44.1 kHz and advances in blocks. With `ACCURATE_ENVELOPE`, `statics[]` handles equal targets and the special initial `L1=0` case. It does **not** time a normal rise to `L1=99`. `dxconvey` does not model these waits. |
| **Internal arithmetic check** | At `q=0`, one unit per 4096 reference samples gives `(3840 − 16) × 4096 / 49096 = 319.03 s`. This follows from §4, not an independent hardware measurement. |
| **The measurement on the signal** (tlbflush) | confirms the *shape* (a straight line in dB) and the speed for R=50 |
| **The raw bytes of the appendix examples** | R1-R4 and L1-L4 read back by hand from the 128-byte record of the `.syx` (offsets 0-7 of each 17-byte operator block) match what `dxconvey show voice` prints |
| **A third-party measurement** (Kodamo forum, with the PX7 software clone) | R1=0 → **42 s**, R1=10 → 13 s, R1=20 → 5 s, R1=30 → 1.5 s, R1=50 → 0.25 s. The model gives 39.7 / 13.2 / 5.0 / 1.4 / 0.15 s: within 6% from R1=0 to R1=30; at R1=50 the gap (0.25 s against 0.15 s) is of the order of a hand measurement on an attack of a tenth of a second |



Two points stay open: **no DX7II timing measurement was established here** (the chips are different:
YM2604 OPS2 + YM3609 EGM, against YM21280 + YM21290 in the DX7), and nobody has
compared the model with a stopwatch on hardware. For `convert` it is the right model
for software analysis: these are the times predicted by the declared DX7 model.

## 6. One envelope per operator: carrier and modulator

> **In a player's words.** A voice does not have *one* envelope, it has **six** (one
> per operator). Those of the **carriers** are the volume: the note is heard as long
> as *at least one* of them is above silence, and it changes character as the
> carriers fade one after the other (a soft attack on the first, a harder one on the
> second). Those of the **modulators** are the timbre: a modulator with a short
> envelope gives a bright attack that then softens, *without using a filter*. The
> `voice` sheet says which operators are carriers and which are modulators.

The manual (text, *FM Tone Generation*, 3):

> When the operator is used as a carrier the envelope data determines the volume
> envelope of the note produced. When the operator is used as a modulator the
> envelope data determines the timbre envelope of the note produced.

And, from the edit chapter:

> The EG of a carrier affects the shape of the volume envelope of a voice. The EG
> of a modulator affects the shape of the timbre envelope of a voice.

A voice therefore has **as many volume envelopes as it has carriers** (from one to
six) and as many timbre envelopes as it has modulators, all in parallel:

* the note is heard as long as **at least one** carrier is above zero, and it changes
  character as the carriers arrive one after the other (the algorithms with several
  carriers are built on this: 5 has three, 22 four, 25 five, 32 all six;
  a real voice is one such case);
* a **modulator** with a short envelope is the way to get "bright attack and soft
  body" without a filter: the timbre decays while the volume holds.

### 6.1 The other envelope: the pitch EG

Everything above is about the envelope of a **level**: how a partial appears and
disappears. The voice carries a second envelope with the same shape and a
different job — it is the envelope of the **pitch**, one per voice and not one per
operator, and it is what makes a note arrive from somewhere. The manual introduces
it as one more envelope generator and nothing else:

> PITCH EG permits variation of pitch by **±4 octaves either side of standard
> pitch (50)**.  The RATE and LEVEL parameters of the PITCH EG can be set just as
> in the other DX7 envelope generators. … With a setting of 50 as standard, a
> setting of 99 permits +4 octaves pitch variation while a setting of 0 permits
> −4 octaves pitch variation.  **Set LEVEL 1 through LEVEL 4 to 50 to defeat the
> PITCH EG function.** — *DX7 Operating Manual, Edit Mode*

That one paragraph is most of the section, and the table adds where the bytes are
and what changes on a DX7II:

| | the pitch EG |
| --- | --- |
| what it moves | note pitch, not one partial; fixed-mode response is separately qualified below ([`operators.md`](operators.md) §3.5) |
| its four rates and four levels | the same four-rate/four-level stage structure, with 0-99 settings; pitch mapping and timing are distinct, so the operator-amplitude formulas above must not be applied directly |
| its levels | 0-99, and **50 is the note's own pitch** — the one level value that is not an amount but a position, which is why four levels at 50 *defeat the function* (the manual's own instruction) |
| its reach | ±4 octaves at the widest range, i.e. a span of 8 octaves from level 0 to level 99 |
| where the bytes are | the 128-byte voice: four rates at offsets 102-105, four levels at 106-109 ([`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §5) |
| the range | a **DX7 spans 8 octaves** and has nothing to set; a DX7II chooses per voice — 8, 4, 1 or ½ octave (`PEGR`, supplement byte 4) **[DX7II only]** |
| two more things to set | a **rate scaling depth** (0-7, supplement byte 24) that shortens the four spans going up the keyboard, and a switch that makes the envelope follow **velocity** (`VPSW`, supplement byte 4 bit 3) — both **[DX7II only]**, and both the same idea §3 and §4 describe for an operator's envelope ([`key-velocity.md`](key-velocity.md) §5) |
| what hears it | In the cited software model, the pitch EG affects ratio-mode operators but not fixed-mode operators. That distinction has not been verified on hardware ([`controllers.md`](controllers.md) §12). |

**It is where a conversion loses the most, and the loss is not a byte.** A DX7II at
8 octaves and a DX7 agree byte for byte; at any narrower range the same four
numbers cover a *wider* interval on a DX7 — half an octave of pitch EG written on a
DX7II, played on a DX7 without remapping, spans eight octaves — and the note overshoots the glissando it
was written for. `convert` rescales the four levels around 50 (rule **R2**,
[`../tool/remapping-decisions.md`](../tool/remapping-decisions.md)) with a factor
per range whose derivation is a choice and not a law: it assumes that the
level-to-pitch relationship is the same on the two instruments, which is not
verified on hardware. The factors of the two programs that do this, and what they
assume, are [`../tool/peg-tables.md`](../tool/peg-tables.md).

## 7. What changes on a DX7II (and what is lost in a conversion)

> **In a player's words.** The four rates and four levels of the operator EG are the
> common base of DX7 and DX7II **[both]**. On a DX7II you can also assign **CS1 or
> CS2** (*Continuous Slider*) — or the foot controller, used as CS1 — to a rate or a
> level of one operator and change it while you play **[DX7II only]**: it is direct
> control of an EG parameter, not an effect of the *rate scaling* or of the EG bias.
> Other behaviours depend on the keyboard, velocity, level scaling and on controllers
> assigned to EG bias. The DX7II therefore lets you both change the parameter with
> the slider and have automatic responses to your gesture: they are different
> functions. The documentation consulted confirms the assignment of the Continuous
> Sliders of the DX7II FD; we do not attribute this assignment to generic MIDI CC.

Everything that follows is in the voice or in the `dx7.AMEM_FIELDS` supplement, and
every row says which of the two machines has it: **[both]**, or **[DX7II only]** for
what a DX7 does not have. The counts over a corpus are kept beside the
corpus, and the table below is what each parameter does.

| | effect on the envelope | machine |
| --- | --- | --- |
| **keyboard rate scaling** (per operator, 0-7) | the stored value is that of the low notes; going up the envelope speeds up (up to ~100×) | [both] |
| **velocity sensitivity** (per operator, 0-7) | the level *reached* depends on how hard you play: the attack has a different distance to travel ([`key-velocity.md`](key-velocity.md)) | [both] |
| **keyboard level scaling** (per operator, with the `LC`/`RC` curves of §3.1) | scales the level reached along the keyboard (again: level → duration) | [both] |
| **EG bias** from the mod wheel | changes the level/output according to the controller; distinct from assigning a rate/level directly to CS1/CS2 | [both], see below |
| **Continuous Sliders CS1/CS2** | the performance can assign a slider to an EG rate or level of one operator for real-time control; a DX7 has no such function | **[DX7II only]** |
| **foot controller 1 used as CS1** | the same assignment, driven by the foot controller instead of a slider | **[DX7II only]** |
| **pitch EG** (separate, one per voice — §6.1) | four rates and four levels around 50 (`"A setting of 50 as standard"`); at the widest range, 99 = +4 octaves and 0 = −4 octaves: it is the envelope of the **pitch**, that of the attack glissandi | [both] |
| pitch EG **range** (8, 4, 1 or ½ octave) | how far a pitch EG level of 0 or 99 takes the pitch; a DX7 has one fixed range, and `convert` rescales the four levels (`docs/tool/remapping-decisions.md`) | **[DX7II only]** |
| **amplitude modulation sensitivity** | how much the operator follows the LFO tremolo; 0-7 on a DX7II, **0-3 on a DX7**, where the field is cut at 3 | [both], coarser on a DX7 |
| pitch EG **rate scaling depth** (0-7) | the pitch envelope speeds up going up the keyboard | **[DX7II only]** |
| pitch EG **by velocity** | the pitch envelope follows how hard you play ([`key-velocity.md`](key-velocity.md) §5) | **[DX7II only]** |

The **[both]** of the EG bias row is worth a note, because the value does not live in
the same place on the two machines: on a DX7 the controller ranges — the EG bias
range of the mod wheel, of the foot, of the breath and of the after touch — are
**FUNCTION parameters of the instrument**, one set shared by the 32 voices, with four
sources; on a DX7II the same ranges travel **with the voice**, in its 35 bytes of
AMEM supplement, and the sources are six (foot controller 2 and the MIDI in
controller are added). `dxconvey` writes the same verdict on those fields —
*"not carried over: a DX7 function parameter, not in the 128-byte voice data"*.

It is not in the voice either, but it decides what you hear when the key comes up:
an **EG forced damping [DX7II only]** (a *performance* parameter; a DX7 has
the same note stealing, without the switch:
there the stealing note continues the envelope of the note it takes). See
`docs/instrument/polyphony.md`.

## 8. The persistent tail: why it looks like self-oscillation

> **In a player's words.** Whoever has programmed a DX7 remembers sooner or later the
> feeling that *the instrument has started playing by itself*. Almost always it is not
> a self-oscillation: it is an **envelope that has not finished**. A note with a very
> slow release or a sufficiently high carrier target can linger after key-up.
> Tails may overlap and eventually compete with new notes for polyphony.

Check the sustain pedal first. Then use the symptom to narrow the search:

| what you hear | possible explanation | where to look |
| --- | --- | --- |
| a note that **does not fade** when the key is released | `L4 > 0` (§1.4), or a very slow `R4` (§5) | **this document** |
| the sound **piles up** as you play | overlapping tails and finite polyphony | [polyphony](polyphony.md) |
| an operator that "wobbles" on its own, with nobody playing | an operator in *fixed frequency* very low (below 20 Hz: the manual quotes 3 Hz for the chorus effect) used as a slow modulator | `docs/tool/sound-description.md` |
| a rough timbre, saw-like or noise-like, that "switches on" | the **feedback** (`FB 0-7`), not an oscillation: the waveform | **`docs/instrument/feedback.md`** |

The reason why the envelope hypothesis is the most likely one is that **the DX7
manual describes exactly this feeling**, in the same words (p. 32):

> If you program a carrier envelope so LEVEL 4 is greater than 0, the sound will
> not die. **If you program RATE 4 at or near 0, the sound will seem to last
> "forever".** … the sound will continue until you play 16 notes, the 16th note
> cancels the last "lingering" note that was programmed with the previous
> settings.

and again (p. 32, *Programming Voices*):

> At the slowest setting for RATE 4, the sound can linger for so long that **you
> think the note is stuck** (up to 3 minutes).

"Seem to last forever", "you think the note is stuck": Yamaha describes a note that
stays audible because of the EG, not a feedback that sustains it. **It is not
self-oscillation in the technical sense of feedback on the operator**: there is no
signal coming back into the input and sustaining itself. The EG has reached the final
level and holds it, or is still travelling a very slow release. The figure compares
three `L4` with the same rates and the same curve up to note-off. Here `L3=30`: with
`L4=0` R4 falls, with `L4=60` or `80` R4 instead **rises after you have lifted the
key**. It is not a special threshold at 60: it happens whenever the level at
note-off is lower than the target `L4`; if it is higher, the release falls.

<!-- figure: dxconvey instrument envelope --rates 40,30,30,30 --levels 99,70,30,80 --levels 99,70,30,60 --levels 99,70,30,0 --plot --no-table --sustain 2 -->
```text
the six-operator line · [both]
  dB
   0┤ ⢀⠏⠢⢄                                  ⠨
    │ ⡸   ⠉⠒⢄⡀                              ⠨                                  L4=80
    │ ⡇      ⠈⠒⠤⡀                           ⠨  ⢀⠖⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒
 -20┤ ⡇         ⠈⠑⠤⣀                        ⠨  ⡎
    │⢸              ⠑⠢⣀                     ⠨ ⢸                                L4=60
    │⢸                 ⠉⠢⢄                  ⠨ ⡏⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉
    │⢸                    ⠉⠢⢄⡀              ⠨⢸
 -40┤⡇                       ⠈⠒⢄⡀           ⠨⡇
    │⡇                          ⠈⠑⠤⡀        ⢸⠁
    │⡇                             ⠈⠉⠉⠉⠉⠉⠉⠉⠉⠩⠑⠤⡀
 -60┤⡇                                      ⠨  ⠈⠑⠢⣀
    │⡇                                      ⠨      ⠑⠢⢄
    │⡇                                      ⠨         ⠉⠢⢄
    │⡇                                      ⠨            ⠉⠒⢄⡀
 -80┤⡇                                      ⠨               ⠈⠒⠤⡀                L4=0
    │⡇                                      ⠨                  ⠈⠑⠤⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀
    └───────────────────────────────────────┴────────────────────────────────────────
     0                    5 s                  10 s                  15 s
     ↑ note-on (key down)                   ↓ note-off (key up)
```

The three curves coincide up to `↓ note-off`. From `L3=30`, `L4=0` falls in 4.91 s to
silence; `L4=60` rises in 343 ms to −28.6 dB and `L4=80` in 734 ms to −13.5 dB. Then
each stays at its own target. For `L4>0` the Dexed envelope remains active. If
the operator is a carrier, the rise can make the **volume come back or grow after
the release**; if it is a modulator, it can reopen the timbre while a carrier is still
audible.

### 8.1 Why "the system" seems to self-oscillate

The mechanism, in three steps:

1. **A carrier can linger.** A slow `R4` can take minutes to reach `L4`.
   A high enough final target can sustain a tone after the transition ends.
2. **Tails can overlap.** Even a slow arpeggio can leave several notes sounding
   after key-up. The result can resemble a growing drone.
3. **Polyphony is finite.** A new note may displace an earlier one. The EG
   calculation does not predict which note is stolen or how it is damped.
   See [polyphony](polyphony.md) for mode and instrument differences.



### 8.2 And the feedback?

Feedback changes the waveform, not the programmed release rate. The signal
returned to the phase input already reflects the source operator's level.
Averaging two previous samples can suppress rapid alternation; it is not a
proof of stability. See [feedback](feedback.md) §§2–4.

### 8.3 The sentence to remember

In a normal chain (modulator → carrier) the envelope of the modulator decides the
**timbre** and that of the carrier the **volume**: the signal goes in one direction
only. With self-feedback, the operator's level also affects the return. In
algorithms 4 and 6 the carrier feeds back to OP6, so several envelopes shape
the loop. The renderer matters ([feedback](feedback.md) §7).

## 9. Model readings and limits

These are conditional readings of programmed parameters and the declared model,
not frequency claims about a patch population or physical-hardware measurements.


1. **A "release time" is not one number.** Rate scaling accelerates release towards the treble; low notes are the unaccelerated baseline. Any sentence like "this voice releases in N seconds" is wrong twice over:
   the value depends on the note played, and it depends on *where* the release begins
   (L3, which velocity and level scaling move).
2. **An inaudible tail can still have programmed stages left.** The cited
   software model uses `Env::isActive` for eligibility; that does not establish
   the DX7II hardware's allocation/freeing rule. Do not infer physical note use
   from a stored R4 flag alone.
   
3. **Rate scaling shortens release towards the treble**; the low-note case is
   the unaccelerated baseline in this model.
   
4. **If a controller drives EG bias**, the heard level can change without
   changing the stored rates/levels. In the cited model this attenuation follows
   envelope advancement; a timing change is not established.
   
5. **A final target above the floor does not guarantee an audible tail.**
   Final level and allocation eligibility are separate model predicates; neither
   is a physical-instrument measurement.
   
6. The **DX7II-only** envelope parameters are the ones that get lost: AMS beyond the DX7 field (remapped), pitch EG rate scaling depth, and pitch EG by
   velocity.
7. **The four-rate four-level structure holds for DX7 and DX7II; the time curve
   computed here is the DX7 model instead (Dexed/msfa), not a comparative measurement
   of the two instruments.** For the DX7II the manual confirms the same family of
   parameters, but we have not yet verified with a stopwatch or an audio capture that
   every numeric duration matches on its hardware. See §5.2.
8. **Nobody has compared the sheet with a real instrument.** A listening test on
   three voices (a percussive one, a pad with R4=0, one with rate scaling 7) is the
   cheapest way of validating all the above: a long release and a voice
   that fades and comes back are the two obvious candidates, and they are named
   beside the corpus they come from.
9. **The times of an earlier draft were an approximation.** The numbers of §4-§5
   (slowest attack 34.9 s, falls and rate table up to 7% different) were computed with
   a smooth approximation; the current model integrates a stepped rate law
   in continuous time (§5.2). The counts were not affected.
10. **The shape of a segment is not a setting on either machine, and the two draw it
    in different silicon.** A voice carries four rates, four levels and the `LC`/`RC`
    curves of the level scaling, and nothing that selects the shape (§3.1): on a DX7
    and on a DX7II alike. What *differs* is the chip that draws it — YM21290 EGS in
    the DX7, YM3609 EGM in the DX7II and in the TX802 — and nobody has measured the
    EGM (§5.2, point 7). The second half of the same question is **when a change
    reaches a note that is already sounding**: the DX7 service manual describes a
    *"EGS Rate/Level Buffer"* inside the envelope chip, into which the CPU latches
    the data (§11), and our model can refresh the parameters of a note in progress
    (Dexed, `Env::update`) — but with an approximation that the code itself declares
    (*"for now we simply reset ourselves at level 3"*). What a sounding note does
    when a rate changes under it is written in no manual of the two, so the one
    experiment that closes it is a note held down while a rate is edited from the
    panel: on a DX7II the Continuous Sliders do it while you play (§7), which is a
    *performance* control and not evidence about the envelope already running.

## 10. Where the data is, and the figures

* `Voice.operators[i]`: `eg_rate_1..4`, `eg_level_1..4`, `osc_rate_scaling`,
  `key_vel_sensitivity`, `kbd_lev_scl_*` (a 17-byte operator block, offsets 0-11),
  decoded in `dxconvey/dx7.py`.
* `Voice.pitch_eg_rates` / `pitch_eg_levels`: bytes 102-109 of the voice.
* `Supplement.params`: the DX7II-only parameters (`ams_op1..6`,
  `scaling_mode_op1..6`, `pitch_eg_range`, `pitch_eg_rate_scaling_depth`,
  `pitch_eg_by_velocity`, `*_eg_bias`, `foot_ctrl_as_cs1`); every field carries the
  `dx7=` verdict that the tags of this document repeat (§3.1, §7).
* `Performance.eg_forced_damping`: byte 8 of the PCED record.
* The sheet: `python3 -m dxconvey show voice FILE --slot N --sheet`.  With `--plots` the sheet
  adds one figure per operator, in a 2 x 3 grid: six Braille figures at C4 that
  share one time axis, so the same segment is the same width in all of them.
  Both columns use the same level scale, labelled on the left. The grid fits the
  100-column report budget; a horizontal separator follows its introductory text.
  Each axis marks `↑` note-on and `↓` note-off at their actual time columns. If
  the two events round to the same cell, note-off has a second aligned row.
  Modulator panel titles spell out `depth`: the number of modulation links to a
  carrier along the longest path, not the amount of modulation. The footer
  explains this convention.
  The footer names the display window, not the lifetime of the sound: a carrier
  whose final level stays above the silence floor is named separately. Long
  modulator releases do not expand the window and are marked when cut.
* **The model and the figures**: `dxconvey/envelope.py` (the Dexed model solved in
  continuous time, and the drawing in **Braille** characters `U+2800`–`U+28FF`, a
  2×4 dot grid per character) and the command `python3 -m dxconvey instrument envelope`.
  `--glyphs` chooses the alphabet of the dots.  `block` draws the same figure with one
  half block per cell (`▀▄█`): two bands per cell, for a font that has no Braille — a
  page, a Windows console, a document rendered by an editor whose code font stops at
  Latin-1.  `dot` draws it with three thin marks per cell (`'`, `-`, `.`), all of them
  in Latin-1: three bands instead of two, and ink thin enough that a curve reads as a
  line.  It is the alphabet of a page: a browser's monospace font usually has no
  `U+2800`–`U+28FF` and falls back to one that draws the dots at another advance,
  which breaks the figure; of the two fallbacks `dot` is the finer, and its marks sit
  at the same height in Consolas, Liberation Mono and DejaVu Sans Mono within 0.05 em.

  ```
  dxconvey instrument envelope --rates 40,35,30,35 --levels 99,70,60,0 --plot      # the numbers by hand
  dxconvey instrument envelope --in FILE --op 1 --plot --window 2           # the first two seconds

  dxconvey instrument envelope --rates 40 --levels 99,70,60,60 --levels 99,70,60,0 --plot   # several curves together
  dxconvey show voice FILE --slot N --plots                             # all six, in a grid
  ```

  `--window SECONDS` draws only the first N seconds, which is how a long envelope is
  read at all: three minutes and forty-six seconds of envelope put the attack in four
  columns, and the window shows it while the table still names every segment. A
  key-up outside the window is not clamped to the edge — the row of the events says
  where it is (`the key goes up at 3 min 46 s, outside this window of 1.00 s`),
  because an arrow at the edge would say that something happens there.

  Without `--plot` it prints only the table of the times of every segment. The
  options: `--axis db|level|amplitude` (the vertical axis: dB, level 0-99 as on the
  display, or linear amplitude), `--sustain` and `--hold` (when you lift the key),
  `--note` and `--rate-scaling` (the keyboard that speeds up), `--output-level`,
  `--velocity` and `--kvs` (the key velocity and the sensitivity of the operator,
  applied before the levels are computed).

  **Immediate release.** `--hold 0` lifts the key at note-on: the model skips R1–R3
  and sustain, and runs only R4 from the new envelope's initial **0 internal units**,
  not from L4 or an assumed attack peak. R4 retains the rise rule of §4, including
  its instantaneous jump and clamp when its target is below 1716 units. With L4=0,
  the target is the 16-unit silence floor, reached in zero time; with L4=1 it is
  the same floor, but the Dexed envelope still counts as active because
  L4 is nonzero. A higher L4 can make R4 rise and remain above silence. The table
  names only R4; no note-on attack or interrupted segment is claimed. A zero-duration
  figure uses 50 ms of display space, not an extra envelope duration, and both key
  events stay at time zero. Every positive hold retains the ordinary attack path,
  however short. This coincident-event ordering is a **model convention**, not a
  measurement or a Yamaha guarantee for either the DX7 or the DX7II.

  The renderer is also a reusable Python function, without going through the CLI:

  ```python
  from dxconvey.envelope import render_plot, trace

  run = trace((40, 35, 30, 35), (99, 70, 60, 0), sustain=1)
  print(render_plot([run], axis="db"))
  ```

  `trace()` builds the model; `render_plot()` returns the text of the Braille figure,
  ready to print, save or embed in another interface. The CLI uses the same functions.
  Above every figure of this document there is, in an HTML comment, the exact command
  that produced it, and `tests/test_envelope.py` re-runs it and compares: if the model
  changes, the test says which figures and which numbers have to be revised.

## 11. Sources

* Yamaha **DX7 Operating Manual**, text version (`dx7e.zip` from the [Yamaha manual
  library](https://usa.yamaha.com/support/manuals/index.html?c=music_production&k=dx7&l=en)),
  chapter *Edit Mode* (the RATE/LEVEL definitions), the four curves of the keyboard
  level scaling (*"Either curve may then be set to any of the four characteristics:
  negative linear, negative exponential, positive exponential, positive linear"*,
  button 21), chapter *FM Tone Generation* (carrier/modulator), **p. 13** (keyboard
  rate scaling), **p. 32** (the release "up to 3 minutes", LEVEL 4 > 0 and the
  sixteenth note), **p. 34** (Level 4). **[official]**
* Yamaha **DX7/DX9 Service Manual**, section 10 *EGS*: the envelope chip and its
  *"EGS Rate/Level Buffer"* — *"Data received from the CPU is latched in the EGS &
  sent to the internal data buss"* — and the names of the two chips of the DX7,
  YM21290 EGS and YM21280 OPS (§3.1, §9). **[official]**
* **Bo Tomlyn**, *How to program the DX7*, Keyboard Magazine, June 1985
  ([Yamaha Black Boxes](https://yamahablackboxes.com/articles/how-to-program-yamaha-dx7/)):
  the ADSR/EG comparison, "the rates are like a car's speedometer", `T = d/r`, the
  rate as the *angle* of the segment, the output level that shortens the envelope,
  the click at R=99. **[official, historical — the author programmed the factory
  patches]**
* Yamaha **DX7II FD/D Owner's Manual** (`DX7IIE.PDF`), chapters *Voice Features* and
  *Performance Parameters — EG Forced Damp*. **[official]**
* Yamaha, *Aftertouch* supplemental booklet 08, **Realtime Parameter Change**
  ([keyops.com](http://www.keyops.com/aftertouch/DX_Supplemental_Booklets/08_Realtime_Parameter_Change.pdf)):
  how the assignment of CS1/CS2 is programmed, and the limit that fixes what "real
  time" means here — *"CS 1 and CS2 control Realtime Parameter Change ONLY in the
  Performance Play mode. In the Voice Play modes (Single, Dual, and Split), the two
  sliders have no effect."* **[official]**
* **hexter**, Sean Bolton (GPL-2.0+), `src/dx7_voice.c` and `src/dx7_voice_data.c`:
  `dx7_op_eg_set_increment` and the tables
  `dx7_voice_eg_rate_{rise,decay}_{duration,percent}`, derived from the measurements
  of Russell Pinkston and Jeff Harrington. It is the source of the "per segment"
  numbers and of the 31/32 compensation. **[tool, primary evidence]**
* **Dexed / music-synthesizer-for-android**, [`source/msfa/env.cc`](https://github.com/asb2m10/dexed/blob/master/source/msfa/env.cc)
  (`Env::init`, `Env::update`, `Env::advance`, `Env::getsample`, `levellut`,
  `statics`) and
  `source/msfa/dx7note.cc` (`ScaleRate`, the computation of `outlevel`), Apache-2.0.
  See §§4–5 for differences from `dxconvey/envelope.py`. **[tool, primary
  evidence]**
* **[Dx7Envelope](https://github.com/google/music-synthesizer-for-android/blob/master/wiki/Dx7Envelope.wiki)**
  (msfa wiki): the quantitative description — the level→internal dB map, 0.0235 dB
  per step, 256 steps per halving, the floor at 3824 steps, `0.2819·2^(q/4)` dB/s
  (the smooth approximation), the attack factor, the fractional clock patterns.
  **[measurements + reverse engineering]**
* [Gianluca Guida, *The Yamaha DX7 Envelope Generator*, I-III](http://tlbflush.org/post/dx7eg1/)
  (2017): a measurement on the signal of a DX7 — the falls are straight lines on a
  logarithmic scale, hence exponential; the attacks are not. **[independent
  measurement]**
* [Chowning, *The Synthesis of Complex Audio Spectra by Means of Frequency
  Modulation*](http://people.ece.cornell.edu/land/courses/ece4760/Math/GCC644/FM_synth/Chowning.pdf),
  JAES 1973: the shape of the envelopes the DX7 imitates. **[official, historical]**
* [Synth-DIY wiki, *Yamaha FM sound chips*](https://sdiy.info/wiki/Yamaha_FM_sound_chips):
  YM21280/YM21290 in the DX7, YM2604/YM3609 in the DX7II and TX802. **[community]**
* [DX7II FD Authorized Product Manual, p. 45](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=45):
  the two Continuous Sliders and the list of real-time destinations, which includes
  EG Level 1-4 and EG Rate 1-4 for each operator. It is a reproduction of the Yamaha
  manual; the [official Yamaha library](https://usa.yamaha.com/support/manuals/index.html?c=music_production&k=dx7&l=en)
  remains the reference catalogue. **[original manual, consultable reproduction]**
* [gnuplot 6.0, `block` terminal](http://www.gnuplot.info/docs_6.0/loc19815.html):
  the character sets for terminal drawing (`dot`, `half`, `quadrants`, `sextants`,
  `octants`, `braille`) and the note on the fonts that contain them (**unscii**, IBM
  3270, GNU Unifont, DejaVu Sans, FairfaxHD) — the source for the choice of Braille
  in the figures. **[tool, documentation]**

## 12. Appendix — kinds of EG and examples

### 12.1 Generic examples

To compare these archetypes we assume output level 99, rate scaling 0 and a note-off
**one second after L3 has been reached**. They are curves of the DX7 model, not fixed
presets: changing a level or a rate is enough to transform their duration and shape.
Every figure is produced by the command printed above it and checked by the test.

#### Percussive — attack and fall

A fast attack and a quick fall towards silence; the key stays down for a second after
L3, but in this example the note is already at silence. R3 and R4 have no way to go.

<!-- figure: dxconvey instrument envelope --rates 90,60,99,60 --levels 99,0,0,0 --plot --no-table --sustain 1 -->
```text
the six-operator line · [both]
  dB
   0┤⡗⢄                    ⠈                                                      ⠅
    │⡇⠈⢢                   ⠈                                                      ⠅
    │⡇  ⠑⡄                 ⠈                                                      ⠅
 -20┤⡇   ⠈⢆                ⠈                                                      ⠅
    │⡇     ⠱⡀              ⠈                                                      ⠅
    │⡇      ⠘⢄             ⠈                                                      ⠅
    │⡇        ⠣⡀           ⠈                                                      ⠅
 -40┤⡇         ⠑⢄          ⠈                                                      ⠅
    │⡇          ⠈⢢         ⠈                                                      ⠅
    │⡇            ⠑⡄       ⠈                                                      ⠅
 -60┤⡇             ⠈⢢      ⠈                                                      ⠅
    │⡇               ⠱⡀    ⠈                                                      ⠅
    │⡇                ⠈⢆   ⠈                                                      ⠅
    │⡇                  ⠣⡀ ⠈                                                      ⠅
 -80┤⡇                   ⠘⢄⠈L2=0                                                  ⠅
    │⡇                    ⠈⢪⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣅⣀⣀
    └┴─────────────────────┴──────────────────────────────────────────────────────┴──
               R2                                  sustain
     R1                    R3                                                     R4
     0       200 ms     400 ms    600 ms     800 ms     1000 ms    1200 ms    1400 ms
     ↑ note-on (key down)                                       note-off (key up) ↓
```

#### Organ / gate — a constant level and a release

L1=L2=L3 keeps the level as long as the key stays down; the only movement after the
note-off is R4, here about 1.25 s from the maximum to silence.

<!-- figure: dxconvey instrument envelope --rates 99,99,99,50 --levels 99,99,99,0 --plot --no-table --sustain 1 -->
```text
the six-operator line · [both]
  dB
   0┤⡏⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠩⠢⢄
    │⡇ L1=99                           ⠨  ⠑⠢⡀
    │⡇                                 ⠨    ⠈⠑⠤⡀
 -20┤⡇                                 ⠨       ⠈⠒⢄
    │⡇                                 ⠨          ⠉⠢⣀
    │⡇                                 ⠨             ⠑⠤⡀
    │⡇                                 ⠨               ⠈⠑⢄⡀
 -40┤⡇                                 ⠨                  ⠈⠢⢄
    │⡇                                 ⠨                     ⠑⠢⡀
    │⡇                                 ⠨                       ⠈⠑⠤⡀
 -60┤⡇                                 ⠨                          ⠈⠒⢄
    │⡇                                 ⠨                             ⠉⠢⣀
    │⡇                                 ⠨                                ⠑⠢⡀   L4=0
    │⡇                                 ⠨                                  ⠈⠑⢄⡀
 -80┤⡇                                 ⠨                                     ⠈⠢⢄
    │⡇                                 ⠨                                        ⠑⠢⣀⣀⣀
    └┴─────────────────────────────────┴──────────────────────────────────────────┴──
                  sustain                                  R4
     R1 R2 R3
     0              0.5 s             1 s             1.5 s             2 s
     ↑ note-on (key down)              ↓ note-off (key up)
```

#### Plucked — a two-stage fall

After the attack, R2 takes the level to L2=25 and R3 completes the decay quickly. It
is the EG that creates the plucked character, not an ADSR with a single decay stage.

<!-- figure: dxconvey instrument envelope --rates 75,65,99,50 --levels 99,25,0,0 --plot --no-table --sustain 1 -->
```text
the six-operator line · [both]
  dB
   0┤⢸⢢         ⠁                                                                 ⠅
    │⢸ ⢣        ⠁                                                                 ⠅
    │⢸  ⢣       ⠁                                                                 ⠅
 -20┤⢸   ⢣      ⠁                                                                 ⠅
    │⡏    ⢣     ⠁                                                                 ⠅
    │⡏     ⠱⡀   ⠁                                                                 ⠅
    │⡏      ⠱⡀  ⠁                                                                 ⠅
 -40┤⡏       ⠱⡀ ⠁                                                                 ⠅
    │⡏        ⠱⡀⠁L2=25                                                            ⠅
    │⡏         ⠱⡁                                                                 ⠅
 -60┤⡏          ⡇                                                                 ⠅
    │⡏          ⡇                                                                 ⠅
    │⡏          ⡇                                                                 ⠅
    │⡏          ⡇                                                                 ⠅
 -80┤⡏          ⡇ L3=0                                                            ⠅
    │⡏          ⣇⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣅⣀⣀
    └┴──────────┴─────────────────────────────────────────────────────────────────┴──
         R2                                  sustain
     R1         R3                                                                R4
     0         200 ms       400 ms       600 ms        800 ms       1000 ms
     ↑ note-on (key down)                                       note-off (key up) ↓
```

#### Pad — a slow attack and a slow release

R1/R2/R3 build the attack in three stages and R4 gives a soft tail. With these values:
R1 about 2.48 s, R2 8.01 s, R3 3.34 s; once L3 has been reached, R4 starts from
there. If the note-off comes earlier, it starts from the level reached at that moment.

<!-- figure: dxconvey instrument envelope --rates 25,20,20,25 --levels 99,75,65,0 --plot --no-table --sustain 1 -->
```text
the six-operator line · [both]
  dB
   0┤     ⢀⠎⠑⠒⠢⠤⣀⡀               ⠁       ⠈  ⠨
    │    ⡰⠁⠈     ⠈⠉⠑⠒⠤⢄⣀⡀        ⠁       ⠈  ⠨
    │   ⡜  ⠈L1=99       ⠈⠉⠒⠒⠤⢄⣀  ⠁L2=75  ⠈  ⠨
 -20┤  ⢰⠁  ⠈                   ⠉⠉⠓⠢⠤⣀⣀   ⠈  ⠨
    │  ⡇   ⠈                     ⠁    ⠉⠑⠒⠬⠤⠤⠬⣀
    │ ⢸    ⠈                     ⠁  L3=65⠈  ⠨ ⠑⠢⢄⡀
    │ ⡇    ⠈                     ⠁       ⠈  ⠨    ⠈⠒⠤⡀
 -40┤⢸     ⠈                     ⠁       ⠈  ⠨       ⠈⠑⠢⣀
    │⡎     ⠈                     ⠁       ⠈  ⠨           ⠉⠢⢄⡀
    │⡇     ⠈                     ⠁       ⠈  ⠨              ⠈⠒⠤⡀
 -60┤⡇     ⠈                     ⠁       ⠈  ⠨                 ⠈⠑⠢⣀
    │⡇     ⠈                     ⠁       ⠈  ⠨                     ⠉⠢⢄⡀
    │⡇     ⠈                     ⠁       ⠈  ⠨                        ⠈⠑⠤⣀
    │⡇     ⠈                     ⠁       ⠈  ⠨                            ⠑⠢⢄  L4=0
 -80┤⡇     ⠈                     ⠁       ⠈  ⠨                               ⠉⠒⢄⡀
    │⡇     ⠈                     ⠁       ⠈  ⠨                                  ⠈⠑⠤⣀⣀⣀
    └┴─────┴─────────────────────┴───────┴──┴─────────────────────────────────────┴──
       R1            R2             R3                        R4
                                         sustain
     0           5 s         10 s          15 s         20 s         25 s
     ↑ note-on (key down)                   ↓ note-off (key up)
```

#### Swelling — levels that rise even after the attack

R1 arrives at L1=90 slowly; R2 keeps rising to 99. A DX EG does not have to fall
before the note-off.

<!-- figure: dxconvey instrument envelope --rates 15,25,20,25 --levels 90,99,99,0 --plot --no-table --sustain 1 -->
```text
the six-operator line · [both]
  dB
   0┤           L1=90⠈⡠⠋⠉⠉⠕⠢⢄⡀
    │             ⢀⡠⠔⠊ ⠁  ⠅  ⠈⠑⠤⣀
    │          ⢀⠤⠊⠁  ⠈ ⠁  ⠅      ⠉⠒⢄⡀
 -20┤        ⡠⠒⠁  L2=99⠁  ⠅         ⠈⠑⠢⣀
    │      ⡠⠊        ⠈ ⠁  ⠅             ⠉⠒⠤⡀
    │    ⡠⠊          ⠈ ⠁  ⠅                ⠈⠑⠢⢄
    │  ⢀⠖⠁           ⠈ ⠁  ⠅                    ⠉⠒⠤⣀
 -40┤ ⢠⠊             ⠈ ⠁  ⠅                        ⠑⠢⢄⡀
    │⡠⠃              ⠈ ⠁  ⠅                           ⠈⠑⠤⣀
    │⡇               ⠈ ⠁  ⠅                               ⠉⠢⢄⡀
 -60┤⡇               ⠈ ⠁  ⠅                                  ⠈⠑⠢⣀
    │⡇               ⠈ ⠁  ⠅                                      ⠉⠒⢄⡀
    │⡇               ⠈ ⠁  ⠅                                         ⠈⠑⠢⢄
    │⡇               ⠈ ⠁  ⠅                                             ⠉⠒⠤⣀  L4=0
 -80┤⡇               ⠈ ⠁  ⠅                                                 ⠑⠢⢄⡀
    │⡇               ⠈ ⠁  ⠅                                                    ⠈⠒⠤⣀⣀⣀
    └┴───────────────┴─┴──┴───────────────────────────────────────────────────────┴──
            R1                                       R4
                     R2 R3 sustain
     0            5 s          10 s          15 s          20 s          25 s
     ↑ note-on (key down)
                          ↓ note-off (key up)
```

#### Evolving — a fall and a rise while the note sounds

L2=10 takes the level very low; R3 then rises to L3=85 while the key is still down.
The trajectory can change direction more than once, but it is not a periodic cycle
and it does not imply feedback.

<!-- figure: dxconvey instrument envelope --rates 40,20,20,30 --levels 99,10,85,0 --plot --no-table --sustain 1 -->
```text
the six-operator line · [both]
  dB
   0┤⢀⠗⠢⢄⡀                                                 L3=85⠁⠨
    │⢸⠁  ⠈⠉⠒⠤⣀                                             ⠁    ⣁⣨
    │⢸⠁L1=99  ⠉⠒⠤⣀                                         ⠁   ⡜⠁⠨⢣
 -20┤⢸⠁           ⠉⠒⠤⢄⡀                                    ⠁  ⡜ ⠁⠨ ⠱⡀
    │⢸⠁               ⠈⠑⠢⢄⡀                                ⠁ ⡸  ⠁⠨  ⠑⡄
    │⡇⠁                   ⠈⠑⠢⢄⡀                            ⠁⢰⠁  ⠁⠨   ⠘⢄
    │⡇⠁                       ⠈⠉⠒⠤⣀                        ⠁⡇   ⠁⠨    ⠈⢆
 -40┤⡇⠁                            ⠉⠒⠤⣀                    ⢹    ⠁⠨      ⢣
    │⡇⠁                                ⠉⠒⠤⢄⡀               ⡏    ⠁⠨       ⠱⡀
    │⡇⠁                                    ⠈⠑⠢⢄⡀           ⡇    ⠁⠨        ⠑⡄
 -60┤⡇⠁                                        ⠈⠑⠢⢄⡀       ⡇    ⠁⠨         ⠘⢄
    │⡇⠁                                            ⠈⠉⠒⠤⣀   ⡇    ⠁⠨          ⠈⢆
    │⡇⠁                                                 ⠉⠒⠤⡇    ⠁⠨            ⢣
    │⡇⠁                                               L2=10⠁    ⠁⠨             ⠱⡀
 -80┤⡇⠁                                                    ⠁    ⠁⠨              ⠑⡄
    │⡇⠁                                                    ⠁    ⠁⠨               ⠘⣄⣀⣀
    └┴┴────────────────────────────────────────────────────┴────┴┴────────────────┴──
                               R2                           R3          R4
     R1                                                         sustain
     0             10 s             20 s            30 s             40 s
     ↑ note-on (key down)                                        ↓ note-off (key up)
```
### 12.2 Analyses of voices of the collection

The case studies of single patches are kept beside the corpus they come
from, with the figure each one is drawn from; what stays here is §12.1 above; the
analyses themselves, with their names, live beside the corpus.

## 13. See also

`docs/instrument/dx7-algorithms.md` (carriers and modulators per algorithm),
`docs/instrument/keyboard-level-scaling.md` (the level of an operator along the keyboard, and
what it does to the times of §2 and §5),
`docs/tool/dx7ii-to-dx7-conversion.md` (what is lost in a conversion),
`docs/instrument/dx7ii-sysex-format.md` §5-§6 (the byte layout).
