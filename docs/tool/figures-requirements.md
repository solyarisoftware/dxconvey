---
document_type: "historical"
completeness: "substantial"
completeness_scope: "Accepted drawing-layer design and its completed migration sequence."
verification: "Historical design compared with the current layer reference and tests."
limitations: "Prototype signatures and dated migration steps are not the current API reference."
---

# Requirements of the figures — the drawing layer

**Frozen on 2026-10-20.** This file is the contract of work: the four kinds, one
signature each, the invariants that a drawing must respect, the ten drawings mapped
onto them, and how the result is verified. The prototypes that informed the shapes
are not in the repository; this document records the accepted design and its
verification criteria.

This is a historical design and migration record. All listed migrations are complete;
prototype signatures and dated steps below are not instructions for current API use.
Read [`figures.md`](figures.md) for the implemented interfaces.

---

## 0. Migration results

Each row pairs a drawing with its implementation at the end of the migration.
For current output, follow the examples in [the figure reference](figures.md).

| drawing | kind of §2 | the accepted shape is | implementation at migration | step |
| --- | --- | --- | --- | --- |
| the operator envelope | `curve` | unchanged | on the spine (`figures/curve.py`) | **3, done** |
| the six LFO shapes, `rates`, `ramps`, the delay | `curve` | unchanged (the ragged rows fixed) | on the spine | **3, done** |
| keyboard level scaling | `curve` | unchanged | on the spine | **3, done** |
| the pan EG | `curve` | **new**: a braille curve, not `●` on four rows | on the spine, with the accepted curve | **4, done** |
| the micro tunings | `strip` (diverging) | **new**: twelve columns, integer cents under them, an adaptive axis | `figures/strip.diverging`; all thirteen together are a table | **4, done** |
| keyboard and split | `strip` (categorical) | **new**: labelled rows (`A`, `A+B`, `A` and `B`), one glyph | `figures/strip.categorical` | **4, done** |
| the algorithm | `boxes` | unchanged | `algorithms.render_diagram`, on `figures/boxes.Boxes` | **5, done** |
| the container layout | `boxes` | unchanged | `report.render_diagram`, on `figures/boxes.columns` | **5, done** |
| fractional key scaling | `grid` of `curve` | **new**: six braille panels over C2..C7, **one** vertical axis per row, offsets, `normal`, the split line, two voices in one panel | `report.fks_figure` on `figures/grid`; `--per-voice` for twelve | **6, done** |

All drawings in this table are now on the shared layer. The step numbers record
the migration sequence, not outstanding implementation work.

**The baseline did its job and is gone** (2026-10-20): `tools/figures_baseline.py`
wrote the text of **18 figures** into `tests/baseline/` and
`tests/test_figures_baseline.py` compared them, so a refactor that moved a column
failed with the name of the figure that moved. The temporary baseline was retired.
The current tests regenerate the five examples in `figures.md` directly from their
commands rather than maintaining a second set of screenshots.

| what | where |
| --- | --- |
| the cell alphabets (`braille`, `block`, `dot`) | `dxconvey/figures/glyphs.py` |
| the arithmetic over the grid — `line`, `dot_row`, `spread` | `dxconvey/figures/canvas.py` — they were the envelope's private names until 2026-10-20 |
| the measure of the report | `dxconvey/text.py` (`REPORT_WIDTH = 100`) |
| the spine of a curve: `Grid`, `Series`, `Axis`, the rows and the axis | `dxconvey/figures/curve.py` — the envelope, the LFO and the level scaling draw on it |
| the two shapes of a strip: `diverging`, `categorical` | `dxconvey/figures/strip.py` — the micro tunings, the keyboard |
| the boxes: `Boxes` (a cell is a set of line directions) and `columns` (a row of framed cells) | `dxconvey/figures/boxes.py` — the algorithm and the container layout |
| the composition: `grid` (blocks in a matrix, aligned at the top or at the bottom) | `dxconvey/figures/grid.py` — the fractional scaling, the six operator envelopes, the six LFO shapes |
| the invariants of the layer | `tests/test_figures_layer.py` — the import graph first: nothing under `figures/` imports a dump, the report or the CLI |

**A grid writes its axis once.**  Six panels of one grid share one vertical scale, so
`mod` and its five numbers were written six times — 30 cells and 30 characters spent
repeating one axis.  The numbers are now on the **left column of each row**, the right
column keeps only the spine, and both columns keep the same number of cells of time, or
the two figures of a row could not be compared.  Applies to
`report.operator_envelope_grid` (5 + 45 + 2 + 2 + 45 = 99) and to `lfo.grid`
(6 + 45 + 2 + 2 + 45 = 100): both default grids fit the 100-column report.

**The window of a figure is part of its shape** (a shared-window design decision).  The grid of
the six operator envelopes shared a time axis that ran to the slowest *tail*: an operator
with `R4 = 0` takes minutes to fade, so in one voice the axis came out 305 s long and the
attack, the decay, the sustain and the key-up — the whole musical gesture — were squeezed
into the first 4% of it.  The axis is now the **life of the voice**: the last carrier to
fall silent, or the key-up when that is later.  A curve that outlasts the window is cut
at the edge of its panel and marked `▸`, and a foot line names it and its release; the
tail is measured, not silently dropped.  Same rule for any figure that shares an axis
with others: **the window is the thing the reader came to see**, not the longest number
the model can produce.

## 1. Objective

A drawing is not an output of the report: it is a **component the report uses**.  The
layer must be small, discoverable and callable without a dump — plain data in, text
out — so that an agent (or a later session) finds it and reuses it, and so that the
report, the CLI and the documents all draw the same thing.

Two measures of success, both mechanical: **one place to look** for "how is a curve
drawn", and **a signature an agent guesses** without reading the implementation.

## 2. The four kinds

The criterion is the question a drawing answers, not its subject and not its
technique.

| kind | the question | the criterion | the drawings |
| --- | --- | --- | --- |
| `curve` | *how does it vary?* | the axis is continuous and the value exists **between** two samples: the shape is the message | EG, the six LFO shapes, `rates`, `ramps`, the LFO delay, level scaling, the pan EG, the keyboard level EG |
| `strip` | *how much is each one?* | the axis is a **finite enumeration** and nothing exists between two items | micro tunings (`diverging`), keyboard and split (`categorical`) |
| `boxes` | *how is it built?* | nodes and connections: the topology is the message | the six-operator algorithm, the container layout |
| `grid` | *comparison* | a composition of the three above in a matrix | the 2×3 operator envelopes, the 2×3 LFO shapes, the fractional-scaling panels, two algorithms side by side |

**The alphabet follows the kind.**  Braille (`U+2800`–`U+28FF`, a 2×4 dot grid per
cell) where a shape is drawn; a glyph-row where a value is listed; the box characters
where a topology is drawn.  `--glyphs` therefore has a meaning **only for `curve`**
— `braille`, `block` or `dot` — because a `▁▂▃` row has no alternative that a font
would need.

**The two fallbacks exist for a font without Braille**, and they are not the same
alphabet twice.  `block` fills a half cell (`▀▄█`, two bands), which is the coarser
picture and the only shape the block characters offer: Consolas, the font a page gives
a code block on Windows, carries eight of the sixteen in `U+2580`–`U+259F` and nothing
of `▁▂▃`.  `dot` puts a thin mark at one of three heights (`'`, `-`, `.`), all of them
Latin-1: three bands, in every font, and the three fonts measured agree on where the
ink sits within 0.05 em.  A mark above `U+00FF` would put the figure back in the hands
of the font, so `tests/test_envelope.py` refuses one.

**The kind is a decision, not a preference.**  Two cases were moved:

- the **pan EG is a `curve`**: its axis is time and the position exists between two
  instants. Before migration it was drawn as `●` on four rows, the wrong kind,
  not merely a different style;
- the **fractional scaling is a `grid` of `curve`s**, not a strip: the operator's
  level over the 61 keys is a shape, and the braille curve is the smallest way to
  draw it with 16 heights.

## 3. Original proposed interfaces — superseded

These prototypes record the initial design, not callable current signatures.
The implemented interfaces are documented in [`figures.md`](figures.md).

Plain data in, `str` out.  No dump, no `perf`, no `voice`, no file, no `print`: the
functions that pull numbers out of a `Bundle` or a performance are **adapters** and
they live in `report.py`, one level above.

```python
# dxconvey/figures/curve.py
def plot(series: list[Series], *, y: Axis, x: Axis | None = None,
         markers: list[Marker] = (), notes: dict[int, str] = {},
         width: int = 80, height: int = 12, glyphs=BRAILLE) -> str: ...

@dataclass(frozen=True)
class Series:          # one curve of a figure
    name: str
    points: list[tuple[float, float]]
    step: bool = False  # the value is drawn as a staircase, not interpolated

@dataclass(frozen=True)
class Axis:
    low: float
    high: float
    label: str = ""
    ticks: list[float] = ()
    curved: bool = False  # the amplitude axis: the position is not linear in dB
```

```python
# dxconvey/figures/strip.py
def diverging(values: list[float], *, labels: list[str], numbers: list[str],
              limit: float, width_per_item: int = 4) -> str: ...
def categorical(rows: list[Row], *, ticks: list[tuple[int, str]] = (),
                marker: int | None = None) -> str: ...

@dataclass(frozen=True)
class Row:             # a labelled band of cells, one cell per item
    label: str
    cells: list[str]   # the glyph of each item, "" for a blank cell
```

```python
# dxconvey/figures/boxes.py
def canvas(width: int, height: int) -> Boxes: ...     # the character canvas
#   .box(x, y, w, label)      a framed node
#   .line(x0, y0, x1, y1)     a connector, with the arrow it needs
#   .text(x, y, s)            a word inside the drawing
#   .render() -> str

# dxconvey/figures/grid.py
def grid(blocks: list[list[str]], *, columns: int = 2, gap: int = 2,
         align: str = "top") -> list[str]: ...
```

**What is deliberately not in the signatures:** a title, a legend and a heading.
They belong to the report, which knows what the file is; the figure knows only the
numbers.  A figure that prints its own title is a figure that cannot be used twice.

## 4. The invariants

| invariant | why | how it is checked |
| --- | --- | --- |
| every figure is **deterministic**: the same data gives the same bytes | a figure in a document is regenerated and compared | the tests that regenerate the figures of `docs/` |
| no line of a figure passes `REPORT_WIDTH` | a line the terminal breaks loses the columns of the table beside it | `test_the_report_is_as_wide_as_the_one_number_says` |
| a drawing keeps **its own measure**, narrower than the report | it is a picture, not a paragraph | the same test, on the drawings it knows |
| `--glyphs` exists on `curve` only | there is no alternative alphabet for a glyph-row | the CLI's help, and a refusal with exit 2 |
| a figure never writes to stderr and never touches a file | the report is stdout and nothing else | the CLI tests |
| a figure with no data raises, and the caller decides what to print | "nothing to draw" is the report's sentence, not the figure's | `ValueError` from `plot` and `diverging` |
| the adapters live in `report.py` | the layer must be callable without a dump | the import graph: nothing under `figures/` imports `bundle`, `dx7` or `report` |

The drawing primitives accept plain values, but `microtuning.py` still uses a
`_Preset` adapter to reuse report-level tuning presentation. Removing that adapter
is not a completed consequence of extracting the drawing layer.

## 5. The ten drawings, mapped

| drawing | kind | today | the command that produces it |
| --- | --- | --- | --- |
| the operator envelope | `curve` | `envelope.render_plot` | `envelope --plot`, `show voice --plots` |
| the six LFO shapes | `curve` | `lfo.render` | `lfo waves --plot` |
| the LFO speed table | `curve` | `lfo.rate_curve` + `render` | `lfo rates --plot` |
| the LFO delay ramps | `curve` | `lfo.delay_curve` + `render` | `lfo ramps 20,50,99 --plot` |
| keyboard level scaling | `curve` | `scaling.render_plot` | `scaling --plot` |
| the pan EG | `curve` | `report.pan_eg_lines` | within the performance sheet |
| the micro tunings | `strip` (diverging) | `report.tuning_figure` | `tuning presets N` |
| keyboard and split | `strip` (categorical) | `report.keyboard_lines` | within the performance sheet |
| the algorithm | `boxes` | `algorithms.render_diagram` | `algorithm N` |
| the container layout | `boxes` | `report.render_diagram` | `convert package FILE` |
| fractional key scaling | `grid` of `curve` | `report.fks_lines` | within the voice and performance sheets |
| the 2×3 grids | `grid` | `report.operator_envelope_grid`, `lfo.grid` | `show voice --plots`, `lfo waves --plot` |

The accepted shapes are: the micro tunings in twelve columns with the integer
cents under the notes and an adaptive limit snapped to 10 and capped at 50; the
keyboard as labelled rows; the fractional scaling as six panels over C2..C7 with one
curve per voice, `255`/`0` per panel and the split drawn through them.

## 6. Historical acceptance procedure

The steps below describe the original plan. The baseline files and scripts
named in step 0 are no longer part of the checkout.

**Step 0 — the baseline, before touching a line of code.**  **Done, 2026-10-20.**
`tools/figures_baseline.py` holds the case list — ten command lines and eight calls —
and writes one file per case into `tests/baseline/`; `--check` compares them by hand.
`tests/test_figures_baseline.py` runs the same list, one parametrised test per figure.
The net covers what the old tests did not: the pan EG (moving and flat), the keyboard
in the three key modes, a micro tuning, the 2×3 grid of the envelopes, and the
fractional scaling on a record built from the manual's 246-byte map.  Measured that it
holds: changing one glyph of `FKS_RAMP` fails exactly one test, and restoring it makes
the eighteen pass again.  The folder is deleted when the layer is finished (the figures
of `docs/` are pinned by their own regenerating tests), and it is the reason the
conversion below is safe.

**Step 1 — one drawing per commit, and neutral.**  A converted drawing must produce
**the same columns** as before.  A change of a column is not a side effect: it is a
decision, shown to the user with the old and the new side by side, and only then
applied.  The commit is named after the drawing, never after the module.

**Step 2 — accepted shape changes follow the neutral migration.**  Where the decision
changes the drawing (the micro tunings, the keyboard, the fractional scaling, the pan
EG moving to a curve), the change is a second pass, with its own comparison and its
own register entry.

**Step 3 — the documents.**  A new page, `figures.md`, beside this one, is the
reference an agent reads:
one figure per kind, its signature, and the command that produced the figure (rule 3:
a figure in a document is the output of a command, never a drawing).  It is written
when the functions exist, and `tests/test_docs.py` gains the check that the figures of
that page are regenerated.

## 7. Points that were open

- **`OFS`, the offset byte of fractional scaling** — **closed on 2026-10-20**, the
day after this contract was frozen.  The offset is added to the level of every key
group of that operator and the sum stops at 255:
`effective = clamp(level + OFS, 0, 255)`.  The source is the DX7II booklet
*Programming Fractional Scalings* p. 25 — *«Use the offset to brighten or darken
the overall scaling once you have set the curve. When a keygroup has reached its
maximum level (255) a positive offset won't make any change»* — quoted in
`docs/tool/performance-display.md` §8, listed in `docs/instrument/references.md`.
The ceiling is quoted; **the floor at 0 is inferred** (*«brighter or darker»*, and
a level cannot be negative) and it is marked as inferred wherever a figure depends
on it.
  **What it changes in the figures**: the curve of a panel is the **effective**
level, not the stored one, because that is what the instrument plays.  The label
keeps `▴12` / `▾20`, so the reader knows where the curve came from, and a group
that saturates shows as a flat top.  A record whose offset is 0 — the common case —
draws exactly the curve it draws today, which is why this decision does not move
the baseline.
- **The width of a two-panel grid inside a sheet.**  A performance sheet indents its
  figures to `SHEET_INDENT = 11`, so a row of two panels has `76 - 11 = 65` columns:
  with the left panel's five columns of axis, its `33` cells, the gap of three and the
  right panel's two (`6 + 33 + 2 + 2 + 33 = 76` is the figure outside the sheet).
  **One axis, not two**: the numbers are written on the left column of each
  row, so the right column keeps only the spine and its cells go to the curve.

## 8. Sequence of implementation

1. `figures/` with `glyphs.py` (moved) and `canvas.py` (the primitives moved out of
   `envelope.py`); `lfo.py` and `scaling.py` import from there.  Everything else
   unchanged — this step alone must be invisible.  **Done 2026-10-20**: the 18 figures
   of the baseline did not move, and `tests/test_figures_layer.py` now holds the
   import graph.
2. `figures/curve.py`: `envelope.render_plot`, `lfo.render` and `scaling.render_plot`
   become calls to the spine.  **Done 2026-10-20**, with one correction of this
   contract: not one `plot()` absorbing the three.  Read side by side, the three
   engines share the *spine* — the grid and its two mappings, the two ways of
   sampling, the rows that carry a value on the left, the axis line, the row of words
   — and each keeps a decoration that makes it that drawing (the envelope's markers,
   level names and key-event row; the LFO's legend; the level scaling's dotted zero,
   break point and two sentences).  A `plot()` carrying all of them would be a `plot()`
   with a dozen switches, which is the thing §1 says the layer must not be.  What
   exists is `Grid` (canvas, `column`/`cell`/`row`, `draw`, `polyline`, `vertical`),
   `Series` and `Axis`, `body_rows`, `axis_row`, `words_row`, `tick_values` — and the
   three drawings on top of them, 169 lines lighter, with a spine of 193 that the pan
   EG reuses for free.  The 18 figures of the baseline did not move.
3. The baseline of step 0 is already in place, before the shapes change.
4. `figures/strip.py`: the micro tunings and the keyboard, with the accepted shapes.
   **Done 2026-10-20**, and it carried the pan EG with it: the same pass that changed
   `report.keyboard_lines` and `report.tuning_figure` turned `pan_eg_lines` into a
   curve, because a drawing of the wrong kind is a defect of the same pass.  The
   baseline was regenerated for the four figures that changed shape, and the figures
   of `docs/instrument/lfo.md` and `docs/instrument/microtuning.md` were regenerated
   from their commands.
   
5. `figures/boxes.py` and the algorithm; the container layout.  **Done 2026-10-20**:
`Boxes` (a cell is a set of line directions, rendered as `─ │ ┌ ┬ ┐ └ ┴ ┘ ┼`) replaces
the private `_Canvas` of `algorithms.py`, which keeps only its routing; and `columns`
(a row of framed cells, with the offsets under them) draws the container layout.
Both shapes unchanged: the 18 figures of the baseline did not move, and the algorithm
diagrams were checked against their own self-consistency test.
6. `figures/grid.py` and the fractional scaling; the two 2×3 grids.  **Done 2026-10-20**
   for the grid and the fractional scaling — six braille panels over C2..C7 with one
   shared vertical scale per row, both voices in one panel, `--per-voice` for twelve.
   The envelope and LFO renderers prepare their own blocks and now use the shared
   `grid` function to arrange them.
7. the page `figures.md`, its row in `README.md`, and the regenerating test.
   **Done 2026-10-20**: `docs/tool/figures.md` carries the four kinds, the signature of
   each, five figures each produced by a command (the keyboard strip by
   `tools/strip-demo.py`, since the real one lives in a sheet that names a performance),
   the rules that hold everywhere and the checklist for adding a figure;
   `tests/test_docs.py::test_the_figures_of_the_layer_page_are_what_their_commands_print`
   runs every block.

Each step is a focused change, with the `pytest -q` count and the widest figure line
reported as acceptance evidence.
