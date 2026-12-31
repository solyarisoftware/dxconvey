---
document_type: "design"
completeness: "substantial"
completeness_scope: "Implemented separation of inventories, construction sheets and portability."
verification: "Current parser and shared renderer regression tests; dated migration evidence is historical."
limitations: "A design record, not an announcement of code publication."
---

# Show: one list, one sheet, one portability answer

Start with `dxconvey show FILE` to see what the dump contains. Use a list to
find a slot, a sheet to see how the sound is built, and `show portability` to
check what would change in a DX7 voice file. None of these commands writes a file.

```bash
dxconvey show voice FILE
dxconvey show voice FILE --slot 1 --sheet
dxconvey show portability FILE --slot 1
```

Replace `FILE` with the dump path and `1` with a voice slot from the list.
A portability verdict describes data transfer, not a listening comparison.

## Choosing an answer

| Command | Answer | Machine |
| --- | --- | --- |
| `show FILE` / `show summary FILE` | Overview of the dump and its contents | [both] |
| `show voice FILE` | One filtered voice list | [both] |
| `show voice FILE --sheet` | Voice construction, including operator timing | [both] |
| `show performance FILE` | Performance list with voice assignments | **[DX7II only]** |
| `show performance FILE --sheet` | Performance structure and settings, without voice appendices | **[DX7II only]** |
| `show portability FILE` | What the move to a DX7 voice file preserves, adapts or omits | [both] |
| `show all FILE` | File identity, available inventories, instrument data and messages | [both] |

For a sound estimate instead of a construction sheet, use `--describe` on
`show voice` or `show performance`. The [sound description guide](sound-description.md)
explains the limits of these experimental labels. See the [CLI reference](cli.md)
for filter combinations. `--verbose` and `--details` are no longer accepted by
`show voice`, `show performance` or `show all`.

## Reading the lists

The voice list shows `slot`, `name`, `sound type`, `alg`, `used` and `same as slot`.
The extra `on a DX7` column appears only when the dump carries voice supplements
**[DX7II only]**. Its absence is not an `exact` verdict. `used` counts references
from programmed performances in this dump, not how often a musician plays a voice.
Duplicates require matching voice and supplement content, not just matching names.

**[DX7II only]** The performance list shows `slot`, `name`, `mode` (including
the split key), `voice A`, `voice B`, `detune`, `balance` and `shift A/B`.
In single mode, only A plays. A stored balance can still appear in the list;
it does not mean that B is active.

Use `--all` on a list to include initialised slots. This differs from `show all`,
which combines inventories and other data without printing individual sheets.
Put `-q` before `show` for rows without headings on either list.

Voice sheets retain musical controller-response facts, but do not append a
second technical loss register. Performance sheets include their own settings,
including those previously exposed only by the detailed sheet, without appending
voice envelope tables or algorithm reference chapters.

## Implementation map

The following checklist records the completed migration, not pending work.

### Parser and command handlers: `dxconvey/cli.py`

- Remove the two options only from the three approved kinds. Update their
  descriptions, refusal text and relevant command examples.
- Remove obsolete verbose dispatch and `_verbose_only` if it has no callers.
- Keep voice selection and portability dispatch shared, without accesses to
  deleted argparse attributes. Portability's explicit depth defaults were audited.
- Share the selected inventory renderer between filtered lists and `show all`.
- Preserve quiet output, name/type/slot filters, explicit factory-slot selection,
  missing linked voices, malformed-content handling and one-file arity.

### Rendering: `dxconvey/report.py`

- Consolidate `voice_table_heading`, `voice_brief_line` and
  `_voice_inventory_lines` around the approved columns and one source of row data.
- Reuse `_performance_inventory_lines` for filtered performance lists as well as
  the complete report; do not lose active tuning information from the old list.
- Make operator timing part of the CLI voice sheet; remove its extra technical
  parameter appendix from that answer.
- Reuse the settings portion of `render_performance(..., show_defaults=True)`.
  The implementation calls `render_performance_full(..., voice_appendices=False)`
  so fractional scaling figures survive without voice appendices.
- Make `render_text` the sole non-quiet `show all` surface, using the shared lists.
- Delete helpers only after checking non-CLI callers.

### Export boundary

`dxconvey/convert.py` calls `report.render_voice` when producing conversion
package text. Changing that renderer's defaults would also change exports.
The approved scope is the CLI: keep the export behaviour stable or isolate the
CLI sheet composition explicitly, and verify export tests. No silent export
format redesign is included in this authorization.

### Dependent figure option

`show performance FILE --per-voice` now requires `--sheet`. The FKS figure
remains part of the performance sheet, not a discarded voice appendix. A synthetic
CLI test compares the combined and per-voice figures and checks the 76-column
measure, so retaining the option means retaining its effect.

## Current blank-cell conventions

Performance inventories leave neutral zero detune, inapplicable single-mode detune,
zero balance and entirely zero note shifts blank. Partial shifts keep both values
(`0/+24`, `+12/0`). Missing voice B remains `-`. The legend explains these conventions.

Voice inventories leave `same as slot` blank when no duplicate exists. Actual peer
slots and usage counts of zero remain explicit. Standalone, quiet and composed lists
share the same row data; sheets retain explicit settings.


