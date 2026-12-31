---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Drawing primitives, their interfaces and reproducible examples."
verification: "Local drawing-layer tests and command-generated figures."
limitations: "Extreme coordinate/resource inputs are not universally supported."
---

# Reading and building figures

Read a **curve** to follow a change over time or across the keyboard. Use a
**strip** to compare individual keys or notes, **boxes** to trace connections,
and a **grid** to compare several plots. If a curve appears as empty squares,
try `--glyphs dot` on commands that offer it.

The examples below show the output and the Python interfaces that produce it.
The [original design](figures-requirements.md) records the migration, not the
current API.

```text
dxconvey/figures/
├── glyphs.py   what a cell is worth: BRAILLE (2 x 4 dots), BLOCK (a half block),
│               DOT (three thin marks, in every font)
├── canvas.py   the arithmetic over the dots: line, dot_row, spread
├── curve.py    a value over a continuous axis: Grid, Series, Axis, the rows
├── strip.py    one cell per item: diverging, categorical
├── boxes.py    nodes and lines: Boxes, columns
└── grid.py     a matrix of already drawn figures: grid
```

Plain data in, text out: no figure takes a dump, a voice or a performance, and the
dump/report adapters live in `report.py`; domain adapters may live with their models.  That is what makes a
figure callable by a program that has no file — which is the reason the layer exists.

## `curve` — how does it vary?

The axis is continuous and the value exists **between** two samples, so the shape is
the message.  `Grid` owns the canvas and the two mappings (`column`, `cell`, `row`),
`Grid.draw` joins a series dot to dot, `body_rows`/`axis_row`/`words_row` frame it.

```python
Grid(width, height, glyphs=BRAILLE)  # .draw(series, x, y), .text()
Series(points, name="", step=False)  # .step draws a staircase instead of a line
Axis(low, high, label="", ticks=())  # the range, the word on it, the values to write
body_rows(grid, labels, y, *, label_width=4, rows=None, scale=1.0, words=None)
axis_row(grid, x, *, marks=None, lead=4)
words_row(words, width, *, lead=5)
```

<!-- figure: dxconvey instrument envelope --plot --no-table --width 72 --height 8 --sustain 2 -->
```text
the six-operator line · [both]
the init voice, OP1 · the DX7 ships with this envelope

  dB
   0┤⡏⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⡇
 -20┤⡇ L1=99                                                              ⡇
    │⡇                                                                    ⡇
 -40┤⡇                                                                    ⡇
    │⡇                                                                    ⢽
 -60┤⡇                                                                    ⢽
    │⡇                                                               L4=0 ⢽
 -80┤⡇                                                                    ⢽⣀⣀
    └┴────────────────────────────────────────────────────────────────────┴──
                                    sustain
     R1 R2 R3                                                             R4
     0              0.5 s             1 s              1.5 s             2 s
     ↑ note-on (key down)                               note-off (key up) ↓
```

## `strip` — how much is each one?

The axis is a **finite enumeration** and nothing exists between two items: twelve
semitones, sixty-one keys, forty groups of three.  A curve here would interpolate a
value that does not exist.  Two shapes, because two questions are asked of a list.

`diverging` — a signed value per item, the **sign spatial**: a flat note hangs under
the zero line, a sharp one stands above it, and the axis says what the top and the
bottom are worth.

```python
def diverging(values, *, labels, numbers, limit, rows=4, cells_per_item=4, glyphs=BRAILLE) -> str
```

<!-- figure: dxconvey instrument tuning presets 3 -->
```text
the six-operator line · [DX7II only]
tuning     pure (minor) preset 3
           cents off equal temperament · up sharper, down flatter · the axis
           is ±40 · no preset asks for more than 50 (a quarter tone) ·
           Yamaha TX802 manual, theoretical values
+40 ┤
    │
    │     ⣶                        ⣤
    │     ⣿                        ⣿                   ⣀
  0 ┼────────────────────────────────────────────────────────────
    │⣿         ⣿         ⣿    ⣿         ⣿    ⠉    ⣿         ⣿
    │⠛         ⠉         ⣿    ⠿         ⠉         ⣿         ⣿
    │                    ⣿                        ⣿         ⠿
-40 ┤                                             ⠉
     C    C#   D    D#   E    F    F#   G    G#   A    A#   B
     -16  +18  -12  0    -29  -18  +16  -14  -2   -31  +2   -27
```

`categorical` — an item belongs to one of a few named things, one band per thing:
**the row is the legend**.  Single is one band, dual one band called `A+B`, split two
bands with the step at the split point and a `│` through both. The `▲` stays
under the split key even when the caption must move to its left. These
performance modes are **[DX7II only]**.

```python
def categorical(rows: list[Row], *, ticks=(), marker=None, marker_caption="", label_width=4) -> str
Row(label, cells)   # cells: one glyph per item, "" for an item this band does not hold
```

<!-- figure: python3 tools/strip-demo.py -->
```text
single
    C2          C3          C4          C5          C6         C7
A   █████████████████████████████████████████████████████████████

dual
    C2          C3          C4          C5          C6         C7
A+B █████████████████████████████████████████████████████████████

split
    C2          C3          C4          C5          C6         C7
A   ████████████████████████│
B                           │████████████████████████████████████
                            ▲ split at C4
```

## `boxes` — how is it built?

Nodes and connections: the topology is the message.  `Boxes` is a character grid where
a cell is a **set of line directions**, rendered as the box-drawing character that
joins them. `line` adds directions to a cell, `frame` draws a rectangle and
`write` places text.  `columns` is
the same idea from the other side: a row of framed cells, one per message of a file.

```python
Boxes(width, height)                 # .line(x, y, *directions) .write(x, y, text)
                                     # .frame(x, y, w, h) .render() -> list[str]
UP, DOWN, LEFT, RIGHT                # the four directions, GLYPHS maps the rest
columns(cells, *, lead=2, foot=None) # one list of lines per box, a foot row under them
```

<!-- figure: dxconvey instrument algorithm 5 -->
```text
the six-operator line · [both]
  the factory voices named in these notes are the 32 of Yamaha's DX7 ROM1A cartridge; the DX7II's
  VRC banks reuse several of those names with other contents

  algorithm 5  ·  three 2-operator pairs
    carriers    OP1 OP3 OP5
    modulators  OP2 → OP1 · OP4 → OP3 · OP6 → OP5
    feedback    OP6 on itself
    structure   3 stacks of 2: OP2 → OP1, OP4 → OP3, OP6 → OP5

    ┌─────┐  ┌─────┐  ┌─────┐
    │ OP2 │  │ OP4 │  │ OP6 │◀─╮
    └──┬──┘  └──┬──┘  └──┬──┴──╯
       │        │        │
    ┌──▼──┐  ┌──▼──┐  ┌──▼──┐
    │ OP1 │  │ OP3 │  │ OP5 │
    └──┬──┘  └──┬──┘  └──┬──┘
       └────────┼────────┘
                ▼
             OUTPUT

    how it sounds
      Three independent pairs, each a modulator onto its own carrier. Nothing is shared, so the
      result is close to additive synthesis with three coloured partials: each pair can be tuned to
      its own ratio and given its own envelope, and the feedback on OP6 makes the third pair the
      'sawtooth' one. It is the most used and the most forgiving algorithm of the DX7: almost any
      harmonic recipe can be built here, and one pair can be left as a pure sine for the
      fundamental.

    typical sounds
      · organs and flutes with several registrations
      · tubular bells, glockenspiel, celesta: the factory ORCH-CHIME and TUB BELLS use it
      · electric piano: the factory E.PIANO 1 has OP2 at ratio 14.00 modulating OP1 for the tine;
        the other operators are at 1.00
      · two- and three-part additive pads, choirs

    programming it
      Set the pairs to harmonic ratios of the fundamental (1, 2, 3, 4, 6, 8) and shape them with
      their own envelopes; OP2, OP4, OP6 control the brightness of their own pair only. Feedback on
      OP6 turns that pair into a near-sawtooth, which is the fastest route to a rich 'analogue'
      sound on the DX7.

    note
      The DX9 (4 operators) borrowed this one as its algorithm 5.
```

## `grid` — comparison

A composition of the three above: blocks of text in a matrix, each column as wide as
its widest block, aligned at the top or at the bottom.  It arranges figures and knows
nothing about them — a grid that knew what an operator is would be a fourth kind in
disguise.

```python
def grid(blocks: list[list[str]], *, columns=2, gap=2, align="top") -> list[str]
```

<!-- figure: dxconvey instrument lfo waves --plot --no-table --width 30 --height 5 --wave 0 --wave 3 -->
```text
the six-operator line · [both]
  0  triangle                           3  square
  mod
    1┤  ⡼⡀   ⡼⡀   ⡼⡀   ⣷    ⣷    ⣷     │⠉⠉⡇  ⡏⠉⡇  ⡏⠉⡇  ⡏⠉⡇ ⢸⠉⠉⡇ ⢸⠉⠉⡇
  0.5┤ ⢠⠃⢇  ⢠⠃⢇  ⢠⠃⢇  ⢸⠈⡆  ⢸⠈⡆  ⢸⠈⡆    │  ⡇  ⡇ ⡇  ⡇ ⡇  ⡇ ⡇ ⢸  ⡇ ⢸  ⡇
    0┤ ⡜ ⠸⡀ ⡜ ⠸⡀ ⡜ ⠸⡀⢀⠇ ⢱ ⢀⠇ ⢱ ⢀⠇ ⢱    │  ⢣ ⢠⠃ ⢣ ⢠⠃ ⢣ ⢠⠃ ⡇ ⢸  ⢣ ⢸  ⡇
 -0.5┤⢰⠁  ⢣⢰⠁  ⢣⢰⠁  ⢣⡸   ⡇⡸   ⡇⡸   ⡇   │  ⢸ ⢸  ⢸ ⢸  ⢸ ⢸  ⡇ ⢸  ⢸ ⢸  ⡇
   -1┤⡎   ⠘⡎   ⠘⡎   ⠘⡇   ⢸⠇   ⢸⠇   ⢸   │  ⢸⣀⣸  ⢸⣀⣸  ⢸⣀⣸  ⣇⣀⣸  ⢸⣀⣸  ⣇⣀⣀
     └┬────────────────────────────┬   └┬────────────────────────────┬
      0                       1.08 s
  2 shapes · speed 35 (5.566 Hz) · 6 cycles each
```

**[DX7II only]** The fractional key scaling figure uses `columns=2` to arrange
six curve panels over the standard 61-key range. See the [performance sheet
reference](performance-display.md) §8.

## The rules that hold everywhere

| rule | why |
| --- | --- |
| **plain data in, text out** | a figure is callable by a program that has no file; nothing under `figures/` imports a dump, the report or the CLI (`tests/test_figures_layer.py`) |
| **the kind is decided by the question**, not by the subject | a drawing of the wrong kind is a defect, not a style: the pan EG was `●` on five rows, which is a strip drawn where a curve belongs |
| **the alphabet follows the kind** | braille where a shape is drawn, a glyph-row where a value is listed, the box characters where a topology is drawn; the CLI exposes glyph selection for curve figures, with `braille`, `block` and `dot`; the lower-level strip API also accepts glyphs |
| **a figure keeps its own measure** | a drawing is a picture, not a paragraph: the report wraps its prose at `REPORT_WIDTH`, a figure keeps the geometry it needs |
| **every line of a figure is true of the file** | a number the figure did not print, a default dressed as a fact, or an inferred curve presented as a measurement can mislead the reader |
| **a figure in a document is the output of a command** | the blocks above carry their command; the test runs it and compares, so a page cannot age in silence |
| **a pin is a command, not a copy** | a figure is held in place by the command that produces it and the test that runs it; a stored copy of a drawing is a second thing to keep in step, and it goes when the layer is finished — as `tests/baseline/` did |

## Adding a figure

1. **Decide the kind first.**  The question decides it, and the question is the one the
   command answers: if the axis is continuous it is a `curve`, if it is a list of items
   it is a `strip`, if it is nodes it is `boxes`, and if it is a comparison it is a
   `grid` of the others.
2. **Call the layer, do not draw.**  A loop that builds rows of characters by hand is a
   figure that will disagree with its neighbours within a release.
3. **Keep dump/report adapters outside the drawing layer.** Report adapters live
   in `report.py`; other domain adapters may live with their models. Reading a
   `Bundle` or performance is the caller's responsibility, not the figure's.
4. **Pin it.**  A figure in a document carries the command that makes it and the test
   that runs it; a figure reachable only by a command carries its own test in
   `tests/test_<module>.py`.
5. **Say which machine.**  If the drawing is different on a DX7 and a DX7II, the tag is
   `**[DX7II only]**` where the statement is, not a footnote at the end (rule 5 of
   `AGENTS.md`).
