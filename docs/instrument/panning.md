---
document_type: "reference"
completeness: "substantial"
completeness_scope: "DX7II performance pan modes, sources and report illustrations."
verification: "Owner's Manual pp. 36–37 compared with performance decoding and sheet rendering."
limitations: "Pan-envelope timing and axis calibration in illustrations are report conventions, not hardware measurements."
---

# Panning: where a performance puts its sound

**[DX7II only]** To hear Pan, connect **both audio outputs** and check that the
light above the Pan button is on. Switch Pan on or off in Play Mode; in Edit
Mode the button acts as a cursor key. The stored performance cannot tell you
whether the cables are connected or the light is on.

Choose mode 0 to move the sound between outputs. In dual or split, choose
modes 1–3 to leave the voices on separate outputs and change their levels
instead. The DX7 has no corresponding performance layer.

## What the instrument can do

Yamaha's *DX7II FD/D Owner's Manual*, printed p. 36:

> There are four basic Pan Modes. Mode 0 can be used with all Voice Modes,
> while Modes 1 ~ 3 operate only in Dual and Split Modes.

> If you select Pan Modes 1 ~ 3, the two voice outputs remain separated,
> and the relative level of the two voices is determined by the Pan/Level
> effect selected.

| Mode | Sheet label | What the effect controls |
| --- | --- | --- |
| 0 | `mix` | Position of the single voice or the combined A+B signal |
| 1 | `on-on` | Both voice levels |
| 2 | `on-off` | Voice A level only |
| 3 | `off-on` | Voice B level only |

`OFF` in the mode table identifies a voice not selected for level control.
It is not a mute instruction. Output A and B are jack names; which one you
hear on the left depends on your wiring.

### Control source and range

`Range` sets the intensity of the selected effect. The sheet says `control off`
when the range is zero. That does not describe the Pan button or the Pan EG.

| Assign | Mode 0: position | Modes 1–3: level |
| --- | --- | --- |
| 0 · LFO | The voice LFO sweeps the position | The LFO changes the selected levels |
| 1 · velocity | Softer strikes favour A, harder strikes favour B | Touch controls the selected levels |
| 2 · key | Lower keys favour A, higher keys favour B | Key number controls the selected levels |

In dual and split the LFO source is **voice A**. For key control in mode 0,
Yamaha uses its own octave numbering (printed p. 37):

> Notes played to the left of C3 will position the sound more in output jack A,
> while notes played to the right of C3 will position the sound more in output
> jack B.

These controls are **global**, not separate for each note. Hold a chord and
play one more note: with velocity or key control, the new note can change the
position or level of all notes still sounding.

## What the sheet prints

Run `dxconvey show performance FILE.syx --slot 1 --sheet`. The `pan` line
identifies the mode and control source. The Pan EG is a separate four-stage
envelope for automatic position or level changes.

* **Single, modes 1–3:** the sheet reports the effect as inactive and lists
  stored levels and rates without drawing a curve.
* **Mode 0:** the `pan EG` axis runs from 0 (A) to 99 (B); **50 is the centre**
  in the report model.
* **Dual or split, modes 1–3:** `level EG` shows a level, not a stereo position.
  A value of 50 does not mean that the voices are equally loud.
* **Four identical levels:** the sheet reports a constant envelope even if
  the rates differ. The selected control source can still cause movement.

For examples of the generated figures, see the [performance sheet guide](../tool/performance-display.md#71-the-pan-eg).
The illustration starts at L1. Stage widths depend on the distance between
levels and the operator-envelope rate model. The report uses voice A's
computed key-up for release, starting from the level reached at that instant.
These are drawing conventions, not a measured DX7II timing or gain law.

## Not portable

A DX7 voice cannot store this routing, the control assignment or the Pan EG.
To reproduce the movement, use external mixing or automation. Independent
level control requires separate signals for the two voices.

## Sources

* Yamaha *DX7II FD/D Owner's Manual*, [p. 36, Basic Pan Functions and Pan Modes](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=42)
  and [p. 37, Key Number, Range and Pan EG](https://www.manualslib.com/manual/802737/Yamaha-Dx7-Ii-Fd.html?page=43).
  The [scan](https://archive.org/details/manualzilla-id-7449864) preserves the mode table's columns.
* [Performance data layout](dx7ii-sysex-format.md) §7: mode at byte 20,
  control range 21, assignment 22, rates 23–26 and levels 27–30.
* `dxconvey/report.py`: `pan_eg_moves`, `pan_eg_lines` and `_eg_track` define
  the report's drawing rules.
