---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Keyboard scaling model, curves, grouping and fractional-scaling distinction."
verification: "Local scaling model, reference figures and cached manual evidence reviewed."
limitations: "Hardware slope/staircase boundaries and DX7II fractional-scaling calibration are unverified."
---

# keyboard-level-scaling.md — the level of an operator along the keyboard

A **DX7 voice does not sound the same in the bass and in the treble**, even when the
envelope is the same on every key: an operator can be asked to change its level as
you move along the keyboard. Yamaha calls it **keyboard level scaling**, and it is
one of two keyboard scaling controls shared by the **DX7** and **DX7II**.
Five parameters occupy four bytes of the voice record. **[DX7II only]**
Fractional scaling can replace the normal curves with a separate map (§7).

The sheet that prints the settings is `python3 -m dxconvey show voice FILE
--slot N --sheet`, but only as a table of the operator's own values; what they *do* to the
level, key by key, is not on any sheet — it is `python3 -m dxconvey instrument scaling` (§9).

The questions it answers: **what it is** (§0), **where the five parameters live** (§1),
**what shapes the four curves have** (§2), **how much a depth is worth in dB** (§3),
**what a real voice does with it** (§4), **what it changes in the envelope** (§5),
which of the three scalings is which (§6), what is DX7II-only (§7), what a corpus
says (§8), and where the data and the figure commands are (§9).

**How it is written.** Two reading levels, as in `docs/instrument/envelope-generator.md`:
every section opens with an **"In a player's words"** box — what happens and what
you hear, no formulas — and the technical detail follows. The figures are not drawn
by hand: above each one a comment carries the command that produces it, and
`tests/test_scaling.py` re-runs it and compares.

**The marks.** **[DX7II only]** means that the DX7II has it and a DX7 has not;
**[both]** is written where a reader has a reason to suspect a difference; what is
unmarked holds for the two machines. The rule is the one of `AGENTS.md` (rule 5),
and the tags are the same as in `docs/instrument/envelope-generator.md`.

---

## 0. The scaling in two minutes (for a player)

> **In a player's words.** Think of a **volume fader that moves by itself as your
> hands move along the keyboard**. You choose one key where nothing changes (the
> *break point*), how much the level moves to the left of it and how much to the
> right (the two *depths*), and how the movement is shaped (the two *curves*). On a
> piano it is what makes the low notes full and the high ones thin — except that
> here you can do the opposite, and choose the key where it happens.

**What it is for.** A voice is a stack of operators, and the level of an operator is
both its volume (if it is a carrier) and its brightness (if it is a modulator). So
the scaling is the way a DX7 voice imitates an instrument whose *character* changes
with the octave: a piano, a bass, a tabla, a string pad that must not become shrill
at the top. It is also the cheapest way to split the keyboard without a performance:
an operator that is silenced below the break point simply is not there.

**Five parameters in four bytes.**

| field | range | what it is |
| --- | --- | --- |
| **break point** (BP) | 0-99 | the key where the two sides meet: 0 is A0 and 99 is C9; the DX7 ships with C4 |
| **left depth** (LD) | 0-99 | how far the level moves left of it, in steps of the level scale |
| **right depth** (RD) | 0-99 | the same to the right |
| **left and right curve** (LC, RC) | 0-3 | `-LIN`, `-EXP`, `+EXP`, `+LIN`: the shape of the movement, and its direction |

**The break point is a note, not a number.** The byte is 0-99 and the note it means
is `byte + 21`: a break point of 39 is **C4**, the middle C, which is the value a
DX7 has in its init voice. On the instrument the display shows the note name; in the
files it is a number, and the two are easy to confuse (a range of 0-99 looks like a
MIDI note, and it is not).

**The two directions.** `-LIN` and `-EXP` take the level *down* away from the break
point, `+LIN` and `+EXP` take it *up* (table of §2). The sign is per side, so the
level can fall on both sides or only in the bass, as it does for OP5 in
`BASS 1` (§4).

**What to keep in mind, as a player.**

* **A rising curve cannot go above 99.** The level saturates: an operator already at
  output level 99 has no room for a positive scaling increase. The clipped model
  therefore predicts no scaling-induced level or timing change (§5).
* **A falling curve can silence the operator.** The saturation at 0 is what makes
  one modulation path fade: in `BASS 1`, OP5 reaches level 26 two octaves
  below the break point and 0 four octaves below it (§4).
* **The keyboard speeds the envelope up as well**, but that is another parameter
  (keyboard *rate* scaling, §6): here only the level moves.
* **The scaling is not on the sheet** in a readable form: the five parameters are in
  the operator block, and `dxconvey instrument scaling` turns them into a map (§9).

From here on comes the detail: the fields, the curves, the numbers in dB, a real
voice, and what all this does to the envelope.

---

## 1. Where the five parameters live

**[both]** The break point, the two depths and the two curves are fields of the
**operator block** of the voice record: byte 8 the break point, 9 the left depth, 10
the right depth, and byte 11 the two curves packed in four bits, the left in bits
0-1 and the right in 2-3 (`dxconvey/dx7.py`, the same fields that Dexed unpacks, and
`docs/instrument/dx7ii-sysex-format.md` §5 for the layout). Each operator has its own settings:
a voice can scale one modulator and leave the other five operators alone.

The value of the curve field is a small number with a name:

| value | curve | what it does |
| --- | --- | --- |
| 0 | `-LIN` | the level falls away from the break point, in a straight line |
| 1 | `-EXP` | the level falls, gently near the break point and faster further out |
| 2 | `+EXP` | the same, rising |
| 3 | `+LIN` | the level rises, in a straight line |

On a DX7 the four choices are printed on the instrument: the KEYBOARD LEVEL SCALING
buttons are three (break point, depth, curve) and each of them walks through its
fields, the curve one offering the four shapes above (manual, button 21).

## 2. The shape of the four curves

> **In a player's words.** The two linear curves are a **fader**: every octave you
> move away from the break point, the level moves by the same amount, so the sound
> gets quieter (or louder) at a constant rate. The two exponential curves are **the
> ear's fader**: near the break point almost nothing happens, and only in the last
> octaves does the level really move. If you want an instrument that keeps its
> character and then gives up in the extreme keys, that is the exponential; if you
> want a split, that is the linear.

The four curves at their maximum depth, mirrored on the two sides (a voice with
`LC = RC`), against the whole span a break point can take:

<!-- figure: dxconvey instrument scaling --curves all --plot --no-table --height 16 -->
```text
the six-operator line · [both]
  dB
    │                               ⠨                               ⢠⠤⠤⠏⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉
  60┤⠉⠧⠤⡄                           ⠨                          ⢠⠤⠤⠏⠉⠉        +LIN 99
    │   ⠓⠒⠲⠤⠤⡄                      ⠨                      ⡤⠤⠖⠒⠚
  40┤        ⠓⠒⢲⣀⣀⡀                 ⠨                 ⣀⣀⣰⠒⠒⠃                 +EXP 99
    │             ⠓⠒⢲⣀⣀             ⠨            ⣀⣀⣰⠒⠒⠃                            ⣀⣀
  20┤                 ⠘⠒⠒⣆⣀⣀        ⠨       ⢀⣀⣀⡖⠒⠃                            ⣀⣀⣰⠒⠒⠃
    │                      ⠘⠒⠒⣆⣀⣀   ⠨  ⢀⣀⣀⡖⠒⠚                          ⣀⣀⣠⠤⠴⠒⠒⠃
    │⠒⠦⠤⠤⠤⠤⠤⠤⣄⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀    ⠸⠤⢤ ⠨⡤⠤⠼    ⢀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⡤⠤⠤⠤⠤⠤⠤⠖⠒⠚⠉⠉⠁
   0┤⠥⠖⠓⠒⠓⠒⠓⠒⠋⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⢹⠛⠛⠉⠩⠛⠛⢻⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠓⠒⠓⠒⠓⠒⠓⠦⠥⢤⣁⣀⡁ ⠁ ⠁ ⠁ ⠁ ⠁ ⠁
    │                      ⢠⠤⠤⠏⠉⠉   ⠨  ⠈⠉⠉⠧⠤⢤                          ⠉⠉⠙⠒⠲⠤⠤⡄
 -20┤                 ⢠⠤⠤⠏⠉⠉        ⠨       ⠈⠉⠉⠧⠤⡄                            ⠉⠉⠹⠤⠤⡄
    │             ⡤⠤⠼⠉⠉             ⠨            ⠉⠉⠹⠤⠤⡄                            ⠉⠉
 -40┤        ⡤⠤⠼⠉⠉⠁                 ⠨                 ⠉⠉⠹⠤⠤⡄                 -EXP 99
    │   ⡤⠤⠼⠉⠉⠁                      ⠨                      ⠉⠉⠧⠤⢤
 -60┤⣀⡖⠒⠃                           ⠨                          ⠘⠒⠒⣆⣀⣀        -LIN 99
    │                               ⠨                               ⠘⠒⠒⣆⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀
    └──┴─────────┴────────┴─────────┴─────────┴────────┴─────────┴─────────┴────────┴
       C1        C2       C3        C4        C5       C6        C7        C8       C9
                         break point C4 (MIDI 60)
      the keys of a DX7: C2 ... C7 (MIDI 36 ... 96)
```

The vertical axis shows the **unclipped offset** multiplied by 0.7526 dB
per step. This is a linear reference scale, not a measured gain change: the
output level clips at 0 and 99 and its mapping below 20 is nonlinear (§2 of
`docs/instrument/envelope-generator.md`). The horizontal axis is not
the keyboard but the range a break point may be set in, A0 to C9; the keys of a
DX7, C2 to C7, are the middle part of it. The two falling curves are below the line
of the break point, the two rising ones above it, and the two exponential ones hug
that line until the last octaves.

**The curve is a staircase.** The level does not move per key: the keyboard is cut
into **groups of three keys** and the scaling is a table of one entry per group.
The DX7 ROM builds a 43-entry curve per operator from two 36-entry tables — one
linear, one exponential — multiplied by the depth
(`PATCH_LOAD_OPERATOR_KBD_SCALING`, 0xDBE8 in the 1.8 ROM, *"The following loop
computes the 43 byte keyboard scaling curve"*), and the same three-key granularity
comes back on a DX7II as the 246-byte map of fractional scaling
(`docs/tool/performance-display.md` §8). In `dxconvey`, keys in a group share a distance
reference, not necessarily a level. The actual key selects the side first.
For example, with BP 40 (MIDI 61) and right `+LIN` depth 99, notes 61–63
all map to group 63. Note 61 has zero offset; 62 and 63 both add four steps.

## 3. How much a depth is worth

> **In a player's words.** A depth of 99 is the maximum the instrument offers, and it
> is *a lot*: the model reaches a nominal offset of 99 steps at a grouped
> distance of 45 semitones (three octaves and a major sixth) for a linear
> curve and 72 semitones (six octaves) for an exponential one. The output
> level can hit its limit sooner.

`dxconvey/scaling.py` follows the grouped curves in hexter's
`dx7_op_envelope_prepare`. The local calculation for a MIDI note is:

```
bp = stored_break_point + 21                 # MIDI 21 = A0
group = ((note + 2) // 3) * 3               # integer division
if note == bp: offset = 0
otherwise:
    select left if note < bp, right otherwise
    d = max(0, bp - group) on the left, max(0, group - bp) on the right
    depth = min(99, selected_depth)
    linear magnitude      = int(d / 45 * depth)
    exponential magnitude = int(exp((d - 72) / 13.5) * depth)
    offset = -magnitude for -LIN/-EXP, +magnitude for +LIN/+EXP
level = min(99, max(0, output_level + offset))
```

Unlike hexter's signed expression, the local model rejects nonpositive
distances. For BP 41 (MIDI 62), note 61 groups to 63. The left distance
would be −1; `dxconvey` returns zero rather than reversing a linear curve.
Neither boundary convention has been verified on hardware.

The table shows **raw offsets** at grouped distances, before clipping. The
per-octave column is the average magnitude over that distance.

| distance from the break point | `-LIN` at depth 99 | per octave | `-EXP` at depth 99 | per octave |
| --- | ---: | ---: | ---: | ---: |
| 1 octave (12 keys) | −26 steps (−19.6 dB) | 19.6 dB | −1 step (−0.8 dB) | 0.8 dB |
| 2 octaves (24 keys) | −52 (−39.1 dB) | 19.6 dB | −2 (−1.5 dB) | 0.8 dB |
| 3 octaves (36 keys) | −79 (−59.5 dB) | 19.8 dB | −6 (−4.5 dB) | 1.5 dB |
| 4 octaves (48 keys) | −105 (−79.0 dB) | 19.8 dB | −16 (−12.0 dB) | 3.0 dB |
| 6 octaves (72 keys) | −158 (−118.9 dB) | 19.8 dB | −99 (−74.5 dB) | 12.4 dB |
| **the DX7 manual, for the linear curve** | | **22 dB** | | — |

The exponential curve takes 72 keys to travel the whole depth, so its line is much
flatter for most of the keyboard: at one octave it is worth 0.8 dB, and only in the
last two octaves does it move as much as a linear curve. That is the difference
between "a fader" and "the ear's fader" of §2, in numbers.

The same thing as a figure, against the depth instead of the keyboard — one line per
shape, since the two linear curves are one line and the two exponential ones
another:

<!-- figure: dxconvey instrument scaling --curves all --slope --plot --no-table --octaves 4 -->
```text
the six-operator line · [both]
  dB
    │                                                                      ⢀⣀⣠⠖⠚⠉⠉⠉⠉⠉
    │                                                                ⣀⣀⡤⠴⠒⠋⠉
  60┤                                                          ⢀⣀⡤⠖⠚⠉⠁
    │                                                    ⣀⣀⡤⠴⠒⠋⠉   -LIN at 4 octaves
    │                                               ⢀⡤⠤⠞⠉⠁
    │                                         ⣀⣠⠤⠖⠒⠋⠉
  40┤                                   ⢀⡤⠴⠒⠚⠉⠁
    │                             ⣀⣠⠤⠖⠚⠉⠉
    │                        ⣀⡴⠒⠚⠉⠁
  20┤                 ⢀⣀⣠⠤⠖⠚⠉⠁                                     -EXP at 4 octaves
    │            ⣀⡤⠴⠒⠋⠉                                                     ⢀⣀⣀⣀⣀⣀⣀⣀⣀
    │     ⢀⣀⡤⠤⠖⠚⠉⠁                    ⢀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣠⠤⠤⠤⠤⠤⠤⠤⠤⠤⠖⠒⠒⠒⠒⠒⠒⠒⠒⠋⠉⠉⠉⠉⠉⠉⠉⠉⠉
   0┤⣀⣤⣴⣒⣋⡭⠤⠤⠤⠤⠤⠤⠤⠤⠴⠒⠒⠒⠒⠒⠒⠒⠒⠒⠋⠉⠉⠉⠉⠉⠉⠉⠉⠉
    └┴───────────────┴───────────────┴───────────────┴───────────────┴───────────────
      0              20              40              60              80
      the depth of the curve: 0 ... 99
```

Two things are worth saying about the numbers above, because they are the two places
where the sources do not agree:

* **The manual's 22 dB per octave lies between two estimates.** At depth 99,
  the first 12 grouped semitones give 26 steps (19.6 dB) here. Dexed's
  `ScaleCurve` uses `(group * depth * 329) >> 12`: group 4 gives 31 steps
  (23.3 dB on the same scale). Before truncation the slopes are about 19.9
  and 23.9 dB/octave respectively. These are not measurements;
* **Clipping depends on the starting level and the available distance.** At
  `OL=99`, `-LIN` depth 99 reaches zero at a grouped distance of 45. At
  `OL=62` it reaches zero sooner. A smaller depth can delay clipping.

The depth is clamped at 99 in the model, like hexter's `limit(eb_op[9], 0, 99)`: the
byte is seven bits, so a file can carry 127 where the panel stops at 99.

## 4. One operator of a factory voice

> **In a player's words.** `BASS 1` is the factory's own bass, and its modulator OP5
> is scaled the way a bass is built: **all of it in the treble, less and less as you go
> down**. OP5 starts at 62 at `C#5` (MIDI 73), falls to 26 two octaves below
> and reaches 0 four octaves below. Only this branch disappears: OP2 and OP3
> still feed OP1. Above `C#5` the scaling leaves OP5 at 62.

`BASS 1` is voice 15 of `rom1a.syx`, the first of Yamaha's own voice ROMs (algorithm
16, where the relevant path is `OP6 → OP5 → OP1`), and its OP5
carries:

```text
OP5 of 'BASS    1' · break point C#5 (MIDI 73) · left -LIN 75 · right -LIN 0
output level 62 · key rate scaling 7
```

<!-- figure: dxconvey instrument scaling --in DX7Patches/DX7/factory/rom1a.syx --slot 15 --op 5 --plot --no-table -->
```text
the six-operator line · [both]
OP5 of 'BASS    1' · break point C#5 (MIDI 73) · left -LIN 75 · right -LIN 0
  dB
   0┤                                       ⢰⠒⠒⠏⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉
    │                                  ⢀⣀⣀⡏⠉⠉  ⠅
    │                                ⡖⠒⠚       ⠅
    │                           ⢀⣀⣸⠉⠉⠁         ⠅
 -20┤                         ⡤⠤⠼              ⠅
    │                      ⢰⠒⠒⠃                ⠅
    │                 ⢀⣀⣀⡏⠉⠉                   ⠅
    │               ⢠⠤⠼                        ⠅
 -40┤             ⡖⠒⠚                          ⠅
    │        ⣀⣀⣸⠉⠉⠁                            ⠅
    │     ⢠⠤⠤⠇                                 ⠅
 -60┤   ⡖⠒⠚                                    ⠅
    │⣀⡏⠉⠁                                      ⠅
    └──┴─────────┴────────┴─────────┴─────────┴┴───────┴─────────┴─────────┴────────┴
       C1        C2       C3        C4        C5       C6        C7        C8       C9
                                    break point C#5 (MIDI 73)
      the keys of a DX7: C2 ... C7 (MIDI 36 ... 96)
```

The distance column counts semitones from MIDI 73. The calculation uses the
grouped note: MIDI 49 groups to 51, so `int((73 − 51) / 45 × 75) = 36`.
The steps and dB columns show raw offsets; only the last column clips.

| key | MIDI | distance from C#5 | level steps | dB | OP5 level |
| --- | ---: | ---: | ---: | ---: | ---: |
| A0 | 21 | −52 | −86 | −64.7 | **0** |
| C2 | 36 | −37 | −61 | −45.9 | **1** |
| C3 | 48 | −25 | −41 | −30.9 | **21** |
| C#3 | 49 | −24 | −36 | −27.1 | **26** |
| C4 | 60 | −13 | −21 | −15.8 | **41** |
| C5 | 72 | −1 | −1 | −0.8 | 61 |
| **C#5** | **73** | **the break point** | **0** | **0.0** | **62** |
| C6 | 84 | +11 | 0 | 0.0 | 62 |
| C7 | 96 | +23 | 0 | 0.0 | 62 |

Two readings of the same table:

* the **left** side is the `-LIN 75`: the level falls by 75 steps over 45 keys, so
  the low register loses the modulator and the level saturates at 0 — at the very
  bottom the curve keeps computing numbers the instrument cannot show;
* the **right** side is `-LIN 0`, i.e. **a side that is not used at all**: above the
  break point the operator sits at its programmed level 62 and the keyboard does not
  touch it. A scaling is written per side, and one of the two being off is the
  normal case, not an exception.

## 5. The level moves, so the times move

> **In a player's words.** On a DX7 the level and the time are the same coin: the
> envelope travels a *distance* at a *speed*, so moving the level also changes how
> long the segments last (§2 of `docs/instrument/envelope-generator.md`). Here it is the
> scaling that moves the level — and it does not move all the times: the two falls
> of the middle keep the same duration, the **release gets shorter** and the
> **attack gets much shorter**. The scaling is therefore not only a change of
> volume: it changes the shape of the note in time.

One envelope — `R 50/50/50/50` and `L 99/70/60/0` — at the break point, where the scaling does nothing (output level 99):

<!-- figure: dxconvey instrument envelope --rates 50 --levels 99,70,60,0 --output-level 99 --plot --no-table --height 9 -->
```text
the six-operator line · [both]
  dB
   0┤  ⢠⠊⠒⠤⡀   ⠁ ⠈                                             ⠅
    │ ⢀⠇⠈  ⠈⠑⠤⣀⠁L2=70                                          ⠅
 -20┤ ⡎ ⠈L1=99 ⠑⠢⢌⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⡅
    │⢠⠃ ⠈      ⠁ ⠈L3=60                                        ⠍⠑⠤⡀
 -40┤⡜  ⠈      ⠁ ⠈                                             ⠅  ⠈⠑⠢⣀
 -60┤⡇  ⠈      ⠁ ⠈                                             ⠅      ⠑⠢⢄
    │⡇  ⠈      ⠁ ⠈                                             ⠅         ⠉⠒⢄⡀ L4=0
 -80┤⡇  ⠈      ⠁ ⠈                                             ⠅            ⠈⠒⠤⡀
    │⡇  ⠈      ⠁ ⠈                                             ⠅               ⠈⠑⠤⣀⣀⣀
    └┴──┴──────┴─┴─────────────────────────────────────────────┴──────────────────┴──
     R1   R2                        sustain                            R4
               R3
     0        0.5 s       1 s        1.5 s       2 s       2.5 s        3 s
     ↑ note-on (key down)                                      ↓ note-off (key up)
```

and two octaves below the break point with a `-LIN 99`, where the level has moved 52
steps down (output level 47):

<!-- figure: dxconvey instrument envelope --rates 50 --levels 99,70,60,0 --output-level 47 --plot --no-table --height 9 -->
```text
the six-operator line · [both]
  dB
   0┤⠈        ⠁ ⠈                                                        ⠨
    │⠈        ⠁ ⠈                                                        ⠨
 -20┤⠈L1=99   ⠁ ⠈                                                        ⠨
    │⢈        ⠁ ⠈                                                        ⠨
 -40┤⡜⠉⠒⠤⣀    ⠁L2=70                                                     ⠨
 -60┤⡏    ⠉⠒⠤⣀⡁ ⠈L3=60                                                   ⠨
    │⡏        ⠉⠒⠬⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠤⠬⣀   L4=0
 -80┤⡏        ⠁ ⠈                                                        ⠨ ⠉⠒⠤⣀
    │⡏        ⠁ ⠈                                                        ⠨     ⠉⠒⠤⣀⣀⣀
    └┴────────┴─┴────────────────────────────────────────────────────────┴────────┴──
        R2                               sustain                            R4
     R1       R3
     0           0.5 s          1 s          1.5 s          2 s           2.5 s
     ↑ note-on (key down)                              note-off (key up) ↓
```

The numbers of the four segments in the two cases, from the same command without
`--plot` (the table it prints):

| segment | at the break point (OL 99) | two octaves below (OL 47) | why |
| --- | ---: | ---: | --- |
| attack R1 | **155 ms** | **17 ms** | it starts from the −50 dB push, which does not move: the level it has to gain is now much smaller |
| fall R2 | 292 ms | 292 ms | it goes from `L1` to `L2`, and **both** targets moved down together: the distance is the same |
| fall R3 | 104 ms | 104 ms | the same |
| sustain | held | held | it is not a parameter |
| release R4 | **850 ms** | **308 ms** | it goes to the floor, which does not move: the distance is shorter |
| **whole envelope** | 3.40 s | 2.72 s | with the key released after two seconds of sustain |

The mechanism is the one of §2 of the envelope document: **the output level and the
EG levels add up in dB, and the floor stays where it is.** Here R2 and R3
are falls at constant speed with unchanged distances. R4 has less distance
to the floor and R1 less distance from the initial jump. This is not a rule
for all rises or releases. Positive scaling at `OL=99` cannot raise the
clipped output level in this model.

## 6. The three scalings of the keyboard, and they are not the same thing

> **In a player's words.** Three parameters of a DX7 voice relate the keyboard to an
> operator, and their names are one word apart: one moves the **level**, one moves
> the **speed of the envelope**, and the third is a DX7II way of drawing the first
> one with independently programmed three-note groups and 0–255 levels.

| name | what it moves | fields | machine | where it is written |
| --- | --- | --- | --- | --- |
| **keyboard level scaling** (KLS) | the **level** of an operator along the keyboard | BP, LD, RD, LC, RC | [both] | the 128 bytes of the voice, `docs/instrument/dx7ii-sysex-format.md` §5 |
| **keyboard rate scaling** (KRS) | the **speed** of the EG: higher notes can speed up the EG; with RS 0, within a rate band or at the rate ceiling, the speed stays the same | RS 0-7 per operator | [both] | the same 128 bytes; `docs/instrument/envelope-generator.md` §4 |
| **fractional key scaling** (FKS) | the **level**, with independent three-note groups and 0–255 resolution (a 246-byte map) | a per-operator flag in the supplement, and the map | **[DX7II only]** | AMEM flag and separate FKSE/FKSC data (`docs/tool/performance-display.md` §8) |

Two smaller traps sit next to these:

* the sheets of this tool write **"key scaling"** for fractional key scaling (the
  DX7II one), and the `voice` sheet writes **`RS`** for keyboard rate scaling: the
  three words of the table above are the names to use in prose;
* hexter uses `transposed_note`. `Scaling.offset()` uses the note passed
  to it. This comparison does not establish hardware ordering for transpose
  or note shift.

## 7. What is DX7II-only here

The five parameters are [both]. Shared encoding does not prove identical
arithmetic. The DX7II FD/D manual describes the keyboard level scaling of an
operator exactly as the DX7 one does, with the same 0-99 depths and the same four
curves. What a DX7II adds is not another shape but another **resolution**, and it is
the third row of the table above:

* **fractional key scaling [DX7II only]** is a per-operator flag in the supplement
  (§8) plus a 246-byte curve per voice, one
  level for every three keys. On a DX7 the same job is done by the five parameters of
  this document, using its parametric curves — and `convert` reports the difference in its
  register: *"not carried over: a DX7 only scales normally"* (`dxconvey/dx7.py`,
  `docs/tool/dx7ii-to-dx7-conversion.md`);
* the flag and the curve are separate: FKSE/FKSC can carry the 246-byte curves.
  A voice-only dump may omit them; the sheet names missing data rather than
  assuming every dump lacks it (`docs/tool/performance-display.md` §8);
* nothing else. A DX7II → DX7 conversion of a voice **keeps the whole map of this
  document**: the break point, the two depths and the two curves travel in the 128
  bytes that are the DX7 half of the voice. The DX7II-only losses are elsewhere
  (AMS above 3, the pitch EG range, the controller ranges).

## 8. Our observations (internal, to verify before publishing)

> **To find your way around.** What follows are the properties of the *model*, not
> counts of patches: the four counts that were here (which curve is common, where the
> break point sits, how large the depths are) are kept beside the corpus they
> describe.












6. **The three-key boundary is the model's, not a measurement.** hexter's code says
   it plainly: *"the steps between levels may not occur at exactly the keys"*. The
   ROM groups by three keys and the fractional scaling map is a table every three
   keys per voice, so the granularity is certain; *which* key of the three starts a
   group is an inference, and in this document it is the one of hexter's formula.

7. **Dexed uses a different reference.** `ScaleLevel` subtracts `BP + 17`
   rather than `BP + 21` and groups the absolute offset as `(abs(offset) + 1) // 3`.
   The four-semitone difference in the reference is not a uniform shift of the
   plotted curve, since grouping and slope differ too.

8. **No DX7II calibration was performed here.** Neither the normal curve's
   gain in dB nor the fractional map's playback has been measured in this study.

9. **The naming of the keys was open, and is now closed.** This document used to
   carry a broken name — one voice described as scaled *"from break point G#1"* while
   its break point byte is 32, which is **F3** (MIDI 53): the byte read as if it were a
   MIDI note, 21 semitones apart. The sentence is gone from `describe`, and the open
   question behind it — the instrument's convention (MIDI 60 = C3, what the DX7 panel
   prints) or the scientific one (MIDI 60 = C4) — is **decided: one name, the
   scientific one**. `scaling.key_name` used to answer the Yamaha way
   while the keyboard strip, the fractional scaling panels and the voice sheet answered
   the other, so the same 61 keys were `C2 to C7` in one figure and `C1 ... C6` in
   another. There is one function now, `dx7.note_name`, and every name that is a
   *reference* carries its MIDI number beside it (`break point F3 (MIDI 53)`), which is
   what a musician at the instrument needs.

## 9. Where the data is, and the figures

* `Voice.operators[i]`: `kbd_lev_scl_break_point`, `kbd_lev_scl_left_depth`,
  `kbd_lev_scl_right_depth`, `kbd_lev_scl_left_curve`, `kbd_lev_scl_right_curve`
  (bytes 8-11 of the 17-byte operator block), decoded in `dxconvey/dx7.py`.
* `Supplement.params`: `scaling_mode_op1..6`, the fractional key scaling flag
  (**[DX7II only]**).
* **The model and the figures**: `dxconvey/scaling.py` — the hexter model, the
  staircase figure in Braille characters and the table — and the command
  `python3 -m dxconvey instrument scaling`:

  ```
  dxconvey instrument scaling --curves all --plot --no-table            # the four shapes
  dxconvey instrument scaling --curves all --slope --plot --octaves 4   # dB per octave against the depth
  dxconvey instrument scaling --in FILE --name TEXT --op N --plot       # one operator of a dump
  dxconvey instrument scaling --left-depth 99 --note 48                 # what happens on one key
  ```

  without `--plot` it prints the table of the levels at every octave from the break
  point, with the level the operator has there at its own output level. The options:
  `--break-point`, `--left-depth`, `--right-depth`, `--left-curve`,
  `--right-curve` (a name like `-LIN` or a number 0-3; a minus sign needs quoting:
  `--curves=-LIN`), `--curves`, `--slope` with `--octaves`, `--output-level`,
  `--note`, `--axis db|level`, `--width`, `--height`, `--no-table`. The module is
  also usable as a library:

  ```python
  from dxconvey.scaling import Scaling, Run, render_plot

  tab = Scaling(break_point=39, left_depth=99, right_depth=50, left_curve=0, right_curve=1)
  print(render_plot([Run.of(tab)], break_point=tab.note))
  print(tab.level(48))     # 14: the level of the operator two octaves below
  ```

  `Scaling.offset(note)` is the level in steps, `Scaling.level(note, ol)` the level
  after the saturation. `--note` reads any MIDI key from 0 to 127 with that same
  model: an offset can exceed the level scale, but the resulting level is clipped
  to 0-99. `Run.at(note)` reads its underlying `Scaling` even outside the sampled
  span of the figure. The default figure and reference table still cover MIDI
  21-120, the break point range, not the full MIDI range. This lookup does not change
  the model's three-key grouping or establish hardware accuracy at the extreme keys.
* All tool figures use scientific note names: MIDI 60 is C4
  (`scaling.key_name = dx7.note_name`). MIDI numbers disambiguate reference labels.

## 10. Sources

* Yamaha **DX7 Operating Manual**, text version (`dx7e.zip` from the [Yamaha manual
  library](https://usa.yamaha.com/support/manuals/index.html?c=music_production&k=dx7&l=en)),
  *Edit Mode*: the three KEYBOARD LEVEL SCALING buttons, the four curves
  (*"Either curve may then be set to any of the four characteristics: negative
  linear, negative exponential, positive exponential, positive linear"*), *"a -LIN
  curve set to a depth of 99 produces a roll-off of 22 dB per octave"*, and the
  break point from A0 to C9. **[official]**
* Yamaha **DX7II FD/D Owner's Manual** (`DX7IIE.PDF`), the operator's keyboard level
  scaling page: the same five parameters and the same four curves, plus the fractional
  scaling of §7. **[official]**
* **hexter**, Sean Bolton (GPL-2.0+), [`src/dx7_voice.c`](https://github.com/smbolton/hexter/blob/master/src/dx7_voice.c)
  (`dx7_op_envelope_prepare`): the model of this document — the break point as
  `+ 21`, the groups of three keys (*"on the original DX7/TX7, keyboard level
  scaling calculations group the keyboard into groups of three keys"*), the linear
  `/45` and the exponential `exp((i - 72) / 13.5)`, the clamp of the depth and of
  the level. The numbers come from the measurements of Russell Pinkston and Jeff
  Harrington on a TX7. **[tool, primary evidence]**
* **Yamaha DX7 ROM 1.8, annotated disassembly**, Adrian (ajxs)
  (`PATCH_LOAD_OPERATOR_KBD_SCALING` at 0xDBE8, `TABLE_KBD_SCALING_CURVE_LIN/EXP`,
  `M_OPERATOR_KEYBOARD_SCALING`): *"Add 20 on account of the lowest breakpoint value
  being A(-1)"*, *"computes the 43 byte keyboard scaling curve"*, *"the MSB of the
  note pitch word is used as an index"*. **[primary evidence]**
* **Dexed**, [`source/msfa/dx7note.cc`](https://github.com/asb2m10/dexed/blob/master/source/msfa/dx7note.cc)
  (`ScaleLevel`, `ScaleCurve`, `exp_scale_data`), Apache-2.0: the alternative
  grouping and slope (§8, point 7).
  **[tool, primary evidence]**
* `docs/instrument/dx7ii-sysex-format.md` §5-§6: the bytes of the operator block and the
  supplement. `docs/instrument/envelope-generator.md` §2 and §4: the level scale, the rate
  scaling and the times. `docs/tool/performance-display.md` §8: fractional key scaling.
  **[this repository]**

## 11. See also

`docs/instrument/operators.md` §5 and §6.3 (where the level of an operator comes from and what
else steers it), `docs/instrument/envelope-generator.md` (the envelope, its times and the rate
scaling), the §6 of this document for the three scalings,
`docs/tool/dx7ii-to-dx7-conversion.md` (what a conversion loses),
`docs/tool/performance-display.md` §8 (fractional key scaling),
`docs/instrument/dx7-algorithms.md` (which operators are carriers).
