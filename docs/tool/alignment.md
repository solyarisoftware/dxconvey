---
document_type: "design"
completeness: "substantial"
completeness_scope: "Output columns, wrapping and the shared inventory and sheet surfaces."
verification: "Local renderer and CLI regression contracts."
limitations: "A presentation contract, not a guarantee for every extreme numeric input."
---

# Reading aligned reports and sheets

Use a monospaced font and a terminal at least 100 columns wide for standard reports.
A voice or performance sheet normally fits in 76 columns. If a column looks shifted,
check whether the terminal wrapped the line. A blank cell can indicate a neutral or
inapplicable setting; it does not automatically mean that data is missing.

## 1. What a space may mean

Distinguish spaces inside a value from the padding that aligns values across rows:

* a column separates a **label** from its **value**, and the reader follows it down the
  page: the label of the row above and the value of the row below must not be able to
  look like one thing;
* a separator is one space, or the `·` the sheets use between facts of the same rank;
* padding a single line to make one number sit under another is not a column, it is a
  line that lies about its neighbours.

## 2. The rules

| rule | what it says | where it comes from |
| --- | --- | --- |
| **A1 the measure** | an answer stays inside the width of its kind: `REPORT_WIDTH` (100) for prose and tables, and a drawing keeps its own measure (`VOICE_WIDTH` and `PERFORMANCE_WIDTH` are both 76; the six-operator plot grid uses the report width) | `dxconvey/text.py`, `dxconvey/report.py` |
| **A2 the label column** | in a sheet, a labelled row is `label`, one or more spaces, `value`, and the value starts at the sheet's **base column** — 11 characters, `LABEL_COLUMN` in `report.py` | `_note` and the literal rows of the sheets |
| **A3 the block** | a label that does not fit the base column is allowed **as a block label**: it opens a group, it moves the value column of *that group*, and every line of the group — the wrapped continuation included — starts at exactly that column.  A group never mixes two columns | `_note`'s widening |
| **A4 the wrap** | a value that wraps continues **under itself**, never under the label, and never at column zero | `_note`, `_fill`, the sheets' own wrapping |
| **A5 the tables** | in a table, a text column is left-aligned, a numeric column is right-aligned and its digits end on one column; a header sits over its column | the operator table, `show counts` |
| **A6 the figure** | in a drawing, the axis label sits against the axis (the `┤` or `│` of the frame), the tick labels are right-aligned to the axis, and the panel's text never crosses the axis | `figures/`, `envelope.py`, `scaling.py` |
| **A7 no invisible ink** | no line ends with a space, and no column is filled with a value that means "nothing" (a dash column, an `(s)`, a `value 0`) | `tests/test_alignment.py` checks trailing spaces; the inventory tests check blank cells |

## 3. Label width and reading the output

Column numbers here are zero-based. `_note` reserves the larger of 11 spaces and
the label length plus one. These examples illustrate the spacing, not a promise
that both labels appear in every CLI sheet:

| the line | label | column | the decision |
| --- | --- | --- | --- |
| `portability lossy · remapped AMS; 4 settings not in DX7 voice data` | `portability` (11) | 12 | **stands**: it is a block label of the voice sheet, and its continuation lines move with it (rule A3).  One column of its own, used by nothing else |
| `foot switch sustain A+B` | `foot switch` (11) | 12 | Standalone renderer label. The complete CLI performance sheet groups foot-switch settings under `switches`. |

`MIDI response` is now a heading above A/B groups, not a repeated row label.
Each group's values (`velocity`, `mod wheel`, `after touch`) start at the base
column 11; continuation lines stay there.

What would *not* stand, and is a defect when it appears: a **single row** of a group at a
different column from its group (a column that moves for one line is not a column), a
continuation line that starts at column zero, and a table row whose digits do not end on
the column of its neighbours.  The first is the one to watch when a new note is added to a
sheet: the label is a choice, and a label is written to fit — `portability` was 11
characters by luck, and a 14-character label would be a 14-character column for one
block.

The block labels are the reason `_note` takes no `column` argument: the rule is *the block
decides its own column*, not *the sheet decides one for everything*.  A session that
wants one column for the whole sheet changes the rule on this page first — it is a
different reading of the surface, not a bug fix.

### Voice sheet blocks

The voice sheet separates its description, algorithm identity and diagram,
MIDI response, carrier timing, and operator table with blank lines. The algorithm
diagram starts at value column 11, as in a performance sheet. `MIDI response`
is one heading, with velocity and active controller destinations at column 11.
The voice has no A/B tags: there is only one voice in this sheet.

Carrier timing uses the performance sheet's timeline renderer, with the same
characters and silence-floor convention, but without a reference to an A/B
comparison. `carriers` states C4 and the common model key-up once. An early
silence ends before key-up, while a final level above the floor shows infinity
instead of a finite ending. The sole voice sheet includes the six-operator timing
table. Duration cells have an explicit space separator even when a formatted
duration fills the whole cell; the timing heading wraps within 76 columns. The
table is separated from preceding notes by a blank line. A second technical
parameter appendix is not attached: transfer effects belong to portability.

Voice and performance sheets use stored operator levels: neither accepts a
`--velocity` override. A chosen velocity is an experiment in
`instrument envelope`, with `--in FILE --op N` to read one operator's KVS or
`--kvs` with manually supplied parameters. This keeps the stored voice sheet
separate from a model of one playing condition. Internal envelope calculations
remain available and tested; this is a CLI boundary, not a model removal.

### Shared voice inventory

`show voice FILE` and the VOICES section of `show all FILE` share row data:
slot, name, sound type, algorithm, performance usage, the DX7 verdict when
supplements are carried, and duplicate slots. Duplicate identity compares voice
and supplement data, not the name. Feedback and operator details belong to the
sheet. The report uses `REPORT_WIDTH`, not the narrower sheet measure.

The default list omits factory slots; `--all` includes them and filters can name
a factory slot explicitly. The complete inventory compresses omitted factory
slot ranges beneath its table. A dump without supplements has no verdict column.

### Shared performance inventory

**[DX7II only]** `show performance FILE` and the PERFORMANCES section of `show all FILE` share
the performance list, including `detune` (dual detune),
`balance` and `shift A/B`. A split names its key in the mode column
(`split C4`); the column is as wide as the widest mode of the file, because
`split D#4` is nine characters. Neutral zero detune, zero balance and entirely
zero shifts are blank. In split mode the list can show a nonzero stored dual
detune. The [performance sheet](performance-display.md) marks it as inactive:
only dual uses it. In single, B is inactive (`-`), detune is blank and a
nonzero stored balance is still printed. A performance of the edit buffer has slot `-`. Empty slots are one line
under the table, with consecutive slots compressed (`factory INIT slots: 7-32`), as
for voices. The legend names only what the table holds: split and single are
explained when the file has one.

### Message table

The MESSAGES section of `show all` lists every SysEx message in file
order: number, `at byte` (where it starts), `size` (F0 to F7), `format` (the
bulk-dump format byte, `-` for a message that is not a bulk dump), content,
`data` (bytes after the header, without the checksum) and `checksum` (`ok`,
`BAD`, or `none` for a message without one). Byte numbers carry no thousands
separator, because they are read against a hex editor and the format documents.
Bank messages name their slot range. Only the exact parameter changes
`0x19 0x4D 0x00` and `0x19 0x4D 0x01` are identified as Yamaha Receive Block
changes selecting internal voices 1-32 or 33-64; other parameter changes keep
their generic name. The content column is as wide as its widest row, so no row
shifts the two numeric columns.

### Voice list columns

Slot, algorithm and usage columns are right-aligned. `used` counts performances
referencing the slot. `same as slot` names identical contents, compressing runs
of slot numbers. A voice without sounding carriers has no invented sound type
(`-`); its sheet explains the absence. A missing supplement is `?`, not a claim
of exact portability. Filtered lists retain column labels. `-q` prints the same
row data without headings or legends; `show all` uses the shared rows.

### Voice-file portability

`show portability FILE` is a separate question: what loading a DX7 voice file
can preserve of each voice. It uses the same slot, name and sound-type filters
as `show voice`, plus `--all` for factory slots. It replaces the retired
`show voice --why` flag. `--sheet` is the complete construction sheet; it does
not append a second transfer report.

The dedicated portability sheet separates `unchanged`, `changed`,
`set by hand on the DX7` and `no DX7 equivalent`. It explains each setting musically
before printing values, and under each controller says which single range and
destinations to set. Controller destinations have one range per row, with values
aligned within their group; no packed range list can leave a value on its own
continuation line. The LFO mode explanation distinguishes a separate LFO per
note on the DX7II in multi mode from the shared LFO of a DX7. Nonportable
pitch EG settings explain separately whether playing strength changes the
pitch envelope and whether it runs faster on higher notes; each explanation
appears only for a setting actually listed in that group.
Only supplement settings away from factory defaults are listed.
AMS values already in the DX7 range are not described as changes; actual AMS
and pitch EG targets come from the converter with its default proportional
mapping. `close` explains that settings are retained with adapted values. If
four identical non-neutral pitch levels all map to 50, the sheet explains that
the constant pitch offset becomes neutral through whole-step quantization; this
sentence is not used for a moving envelope or an offset that survives mapping.
This is an assessment, not a diff against another file or a measurement
of the sound. A file without DX7II supplements assesses only its 128-byte voice
data; an individually missing supplement in a file that carries them stays
unknown (`?`). No unsupported settings or controller response are invented.

Normal sheets fit 76 columns. `-q show portability` prints one slot, name and
shared portability verdict per voice, without a heading or explanation.

## 4. What is reviewed, and how

`tests/test_alignment.py` checks representative commands for width, trailing
spaces, label positions, wrapping and numeric alignment. `tests/test_cli.py`
adds report and sheet width checks. The review covered:

`show` (summary), `show all`, `show voice`, `show voice --sheet`,
`--describe`, `--plots --glyphs dot`, `show performance`, `show performance --sheet`,
`--describe`, `show portability`, `show sysex`, `show counts`, `instrument behaviour`,
`sound-type`, `algorithm`, `tuning`, `memory`, and the two sheets of the drawing layer.

These checks cover the tested inputs, not every possible path or plot size.
For example, `search` keeps file labels intact, including parent directories
needed to distinguish matching paths. Long labels can exceed the report width.
