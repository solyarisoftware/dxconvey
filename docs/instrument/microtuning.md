---
document_type: "reference"
completeness: "partial"
completeness_scope: "Preset identities and available published tuning values."
verification: "Generated from the tuning reference data; output has regression tests."
limitations: "Some preset values are unpublished; target reconstruction is not verified."
---

# Micro tuning: the eleven presets, and the cents Yamaha publishes

**[DX7II only]** Selecting an intonation does not switch it on. Check the
switches for voice A and voice B; in single mode only A applies. A performance
stores the table selector, key and switches, not the pitches of a user memory. A
DX7 voice cannot carry these settings.

**[official]** The switch decides what is heard. *"In order to hear the sound of
these presets, it is necessary to turn Micro Tuning on for Voice A, Voice B, or
both ... When Micro Tuning is not on, the DX automatically operates in Equal
Temperament"* (DX7II FD/D Owner's Manual, p. 40).  A performance can therefore
name a table and still play in equal temperament, so a sheet has to be read with
both halves of the record in view: the preset says which intonation was chosen,
the switch says whether it applies to a voice.

The [DX7II manual][dx7ii] (p. 40) names the presets and says *"The DX is
equipped with eleven preset Micro Tunings as part of its permanent memory ... In
presets 2 ~ 5, the tuning can be adjusted according to the key of the music
being played"*. For presets 1–8 we use the [TX802 manual][tx802], printed p. 28
(PDF page 30). Its **Micro Tuning Data Table** says:

> This table shows the theoretical values. Actual data in the TX802 is in
> steps of 1.1719 cents.

The model uses 1200 / 1024 = 1.171875 cents, consistent with that rounded TX802
step. This does not establish the DX7II storage unit. The table below gives
theoretical cents **from C**, with two editorial corrections explained below.

| note | equal temperament | pure (major) | pure (minor) | mean tone | Pythagorean | Werckmeister | Kirnberger | Vallotti & Young |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| C# | 100 | 70.673 | 70.673 | 76.049 | 113.685 | 90.225 | 90.225 | 94.135 |
| D | 200 | 203.91 | 182.404 | 193.1569 | 203.91 | 192.18 | 193.157 | 196.09 |
| D# | 300 | 315.641 | 315.641 | 310.2647 | 294.135 | 294.135 | 294.135 | 298.045 |
| E | 400 | 386.314 | 386.314 | 386.3137 | 407.82 | 390.225 | 386.314 | 392.18 |
| F | 500 | 498.045 | 498.045 | 503.4216 | 498.045 | 498.045 | 498.045 | 501.955 |
| F# | 600 | 568.718 | 568.718 | 579.4706 | 611.73 | 588.27 | 590.224 | 592.18 |
| G | 700 | 701.955 | 701.955 | 696.5784 | 701.955 | 696.09 | 696.578 | 698.045 |
| G# | 800 | 772.628 | 772.628 | 772.6274 | 815.64 | 792.18 | 792.18 | 796.09 |
| A | 900 | 884.359 | 884.359 | 889.7353 | 905.865 | 888.27 | 889.735 | 894.135 |
| A# | 1000 | 1017.596 | 1017.596 | 1006.8432 | 996.09 | 996.09 | 996.09 | 1000 |
| B | 1100 | 1088.269 | 1088.269 | 1082.8921 | 1109.775 | 1092.18 | 1088.269 | 1090.225 |

For E, the printed values conflict with the adjacent intervals on the same page.
Both neighbours give **386.314 cents** in each case:

| Column | Printed E | D# plus D#–E | F minus E–F |
| --- | ---: | ---: | ---: |
| Pure A minor | 384.314 | 315.641 + 70.673 | 498.045 − 111.731 |
| Kirnberger | 286.314 | 294.135 + 92.179 | 498.045 − 111.731 |

These corrections reconcile the table, not a hardware measurement. Pure minor is
printed for A, but the values are measured from C.

## What each preset is worth, in cents off equal temperament

`dx7.microtuning_deviation(table, key)` answers this for the twelve notes by
subtracting 100 cents per semitone from the positions above. For presets 2–5 the
model rotates these deviations to the selected key. The reference command
`dxconvey instrument tuning` uses C, so its pure minor row is rotated relative
to the printed A column.

| preset | key the table is printed for | range of the deviation |
| --- | --- | --- |
| equal temperament | — | all zero |
| pure (major) | C | -31.282 .. +17.596 |
| pure (minor) | A | -31.282 .. +17.596 |
| mean tone | C | -27.373 .. +10.265 |
| Pythagorean | C | -5.865 .. +15.640 |
| Werckmeister | — | -11.730 .. +0.000 |
| Kirnberger | — | -13.686 .. +0.000 |
| Vallotti & Young | — | -9.775 .. +1.955 |

## The figure

The sheet draws this by itself, the way it draws a pan envelope that moves: an
enabled preset with known deviations is followed by a **strip**, one column per
note of the octave, with a bar standing above a zero line for a note that is
sharp and hanging below it for a note that is flat — the sign is where the bar
is, not a glyph to interpret — and the cents of every note written as integers
under the names. The vertical axis is adaptive: it snaps to the next ten cents
and is capped at ±50 (a quarter tone). The limit is written on the axis, so two
figures with different limits cannot be confused. Equal temperament draws
nothing (the line says it is the default), and a preset without published values
is named and marked `· not published`.

### Pythagorean

```text
tuning     Pythagorean preset 5
           cents off equal temperament · up sharper, down flatter · the axis
           is ±20 · no preset asks for more than 50 (a quarter tone) ·
           Yamaha TX802 manual, theoretical values
+20 ┤                                        ⣀
    │     ⣶                        ⣀         ⣿
    │     ⣿              ⣤         ⣿         ⣿    ⣀         ⣿
    │     ⣿    ⣶         ⣿         ⣿    ⣤    ⣿    ⣿         ⣿
  0 ┼────────────────────────────────────────────────────────────
    │               ⣿         ⠛                        ⠿
    │               ⠉
    │
-20 ┤
     C    C#   D    D#   E    F    F#   G    G#   A    A#   B
     0    +14  +4   -6   +8   -2   +12  +2   +16  +6   -4   +10
```

### Werckmeister

```text
tuning     Werckmeister preset 6
           cents off equal temperament · up sharper, down flatter · the axis
           is ±20 · no preset asks for more than 50 (a quarter tone) ·
           Yamaha TX802 manual, theoretical values
+20 ┤
    │
    │
    │
  0 ┼────────────────────────────────────────────────────────────
    │     ⣿    ⣿    ⣿    ⣿    ⠛    ⣿    ⠿    ⣿    ⣿    ⠿    ⣿
    │     ⣿    ⠛    ⠉    ⣿         ⣿         ⠛    ⣿         ⠛
    │                              ⠉              ⠉
-20 ┤
     C    C#   D    D#   E    F    F#   G    G#   A    A#   B
     0    -10  -8   -6   -10  -2   -12  -4   -8   -12  -4   -8
```

## Presets without published values

Three of the eleven presets — 9 **1/4 shifted equal**, 10 **1/4 tone**, 11 **1/8
tone** — are absent from the TX802 table on p. 28. The two user memories (what a
performance selects as *user 1* / *user 2*) are not held in a performance
record. Separate user-memory messages can be included in an assembled dump;
`dxconvey show micro-tuning FILE.syx` decodes them. A scale name alone does not
establish the keyboard mapping or reference pitch. The sheet does not infer a
curve from the name.

**[open]** candidates, in order of value:

1. Confirm with a dump written by a real instrument **what a position of a
   stored table is worth**. The layout is Yamaha's and it is decoded — 128
   keys, two bytes each (`LM  MCRYM0` / `LM  MCRYM1`, `sysex-files.md` §2)
   — but the TX802 step is a **model** for DX7II user data. Compare a
   known tuning with its dump and measured pitches. That would not by
   itself establish the mapping of presets 9–11.
2. Verify on hardware that the *key* field rotates the pattern as this document
   assumes, and that a preset's tonic is the pitch the table anchors.
3. Decide whether to show a declared, arithmetic model for 1/4 and 1/8 tone,
   marked as a model and not as Yamaha data.



[dx7ii]: https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=46
[tx802]: https://assets.ctfassets.net/xuyhid33lzft/6J7zGNlMkgwEG2eeWqAy8K/6870fa491c99534087d1a8076e367f32/yamaha-tx802-manual.pdf

Regenerate with `python3 -m dxconvey docs tuning`.
