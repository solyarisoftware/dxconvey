---
document_type: "historical"
completeness: "partial"
completeness_scope: "Dated architecture map, technical audit findings and correction boundaries."
verification: "Historical static inspections and recorded synthetic regressions, not a fresh full implementation audit."
limitations: "Source sizes and checkpoints are dated; instrument accuracy and residual findings remain unverified."
---

# Implementation review — architecture and bounded corrections

To check what a DX7 voice file can preserve, use `dxconvey show portability FILE`.
To understand how the tool reaches that answer and writes an export, follow the
path from the SysEx messages to the decoded voices and the loss register below.
For current commands see the [CLI reference](cli.md).

**Reading the dates.** Sections 1–8 record the architecture on 2026-10-26.
Module sizes, proposed next steps and test results there are historical. Section 9
summarises subsequent corrections. Neither is a hardware validation or a guarantee
of acoustic equivalence.

### Implementation notes checked on 2026-12-28

- `pyproject.toml` requires Python 3.11 or newer. The installed command calls
  `dxconvey.cli:main`; the runtime has no third-party package dependencies.
- `portability.py` renders the voice-file assessment. A verdict describes the
  transfer of settings, not a measurement of sound. `recipe.py` produces
  [reconstruction instructions](recipe.md), not a plug-in preset.
- Flat exports and packages share `convert.preflight_output` and
  `output.write_complete_file`. An existing target is not replaced. If a later
  write fails, earlier complete files can remain. Keep the original dump.
- `documentation.py` lists the selected tool documents. `publication.py`
  removes marked internal passages for the documentation build. Generating
  a local documentation tree does not publish it.



## 1. Purpose and limits

This map explains how the implementation fits together before deciding whether anything
should change. It is not a refactoring plan or a certificate of correctness.

The original review combined selective source inspection, a Python AST inventory
and a reading of drawing-boundary tests. It did not examine every function body
or run tests, builds, generators or conversions in that phase.

## 2. Overall shape

The implementation is a domain-oriented Python package, with reusable computation and
rendering components, rather than a strict stack of separate model/service/view packages.
The runtime uses the standard library; setuptools supplies the installed CLI entry point.
`python -m dxconvey` and the installed command both reach `cli.main`.

```text
CLI parsing and dispatch                           cli.py
    |
    +-- file read / aggregate                      bundle.py
    |       +-- framing, checksum, message types   sysex.py
    |       +-- musical record decoding            dx7.py
    |
    +-- inspection / sheets                        report.py, memory.py
    +-- analysis / reference models                domain modules below
    +-- search                                     search.py -> taxonomy.py
    +-- reconstruction instructions                recipe.py
    +-- conversion                                 convert.py
            +-- bank artifact construction
            +-- flat output writing
            +-- package composition / writing      package.py

Shared presentation: text.py, figures/*
Shared domain declarations: dx7 field registries, taxonomy_data.py
```

This diagram describes major flows, not every import or a proven acyclic dependency graph.
I/O is not restricted to the CLI: bundle loading, conversion writers, package writers and
document checks also access files.

## 3. Module responsibilities

| Area | Modules | Main responsibility |
| --- | --- | --- |
| Entry and metadata | `__main__.py`, `__init__.py`, `about.py` | CLI entry, version/date, tool identity |
| Integration | `cli.py` | Parser, normalization, validation, dispatch, help and CLI documentation |
| Wire format | `sysex.py` | Message framing, formats, checksum and structural problems |
| Decoded records | `dx7.py` | Voices, supplements, performances, field metadata, codecs and reference values |
| File aggregate | `bundle.py` | Assemble decoded messages, attach supplements, lookups and file discovery |
| Reporting | `report.py`, `memory.py` | Dump/entity sheets, inventories, diagrams and memory references |
| Transformation | `convert.py`, `package.py` | Conversion, loss evidence, artifact planning, naming and output writing |
| Topology | `algorithms.py` | Algorithms, feedback, topology lookup, diagrams and reference generation |
| Time and keyboard models | `envelope.py`, `scaling.py`, `lfo.py` | Computation, structured results, tables and figures |
| Tuning | `intonation.py`, `microtuning.py` | Per-voice pitch interpretation versus preset/reference documentation |
| Classification | `sounds.py`, `taxonomy_data.py`, `taxonomy.py` | Features, declared taxonomy, behaviour and sound-type decisions |
| Queries | `search.py` | Criteria and hits over bundles, reusing the taxonomy |
| Reconstruction | `recipe.py` | Software-target settings/instructions, not plugin-file export |
| Shared text | `text.py` | Report width and pluralization |
| Shared drawing | `figures/{canvas,curve,glyphs,grid,boxes,strip}.py` | Generic geometry, alphabets, curves, frames and composition |

The October AST inventory found **30 Python files** under `dxconvey/`. At that time the major source sizes were
`cli.py` 4,919 lines, `report.py` 3,544, `algorithms.py` 2,291, `dx7.py` 1,995,
`convert.py` and `taxonomy.py` 1,470 each. These include declarations, prose and reference
data: size is a navigation signal, not evidence that a module should be split.

## 4. Principal flows and data contracts

### Reading a dump

`cli._one` / `_dumps` -> `bundle.load` -> `Bundle.from_file` -> `from_bytes` ->
`sysex.parse` -> `Bundle._assemble` -> `dx7` decoders.

`sysex.Message` retains original bytes, offset, payload and validation problems;
`sysex.Dump` retains the blob, messages and junk intervals. Parsing is independent of
musical interpretation. `Bundle` aggregates banks and standalone records and joins
VMEM/AMEM or VCED/ACED data, including supplements preceding their voice messages.
Not every recognised wire record has a dedicated musical dataclass.

`dx7.Voice` retains packed voice bytes and decoded fields; `Supplement` exposes parameters
through `AMEM_FIELDS`; `Performance` retains voice references and performance settings.
Operator fields and some conversion evidence use dictionaries, alongside dataclasses.
There is no single universal record representation.

### Reporting and analysis

`report.voice_record` combines decoded fields, algorithm topology and supplement evidence.
Report functions consume the shared domain implementations rather than each reconstructing
every calculation. Domain modules offer intermediate models: `envelope.Trace`,
`scaling.Scaling` / `Run`, `lfo.Settings`, `intonation.Carrier` / `Reading`, and
`taxonomy.Behaviour` / `Guess`.

Adapters include `Scaling.from_operator`, `Settings.of` and `intonation.read`;
`envelope.trace` accepts numeric inputs directly. Computation and rendering functions
are often separate within the same module, not separated into different packages.

### Search

`search.hits` iterates voices and uses `taxonomy.imitate` before applying criteria.
Search and voice classification therefore share a decision implementation.

### Conversion and packages

`cli.cmd_convert` selects bank, voice, performance or package conversion.
`convert_voice` returns transformed bytes and mapping notes. `build_bank` collects
portability evidence, frames the resulting bank and reparses generated bytes.

`bank_artifacts` constructs named SysEx/report byte pairs before writing. Flat bank
conversion and `package.package_contents` reuse this builder. Package composition adds
the original dump, source report, optional adjacent licence and README;
`convert_package` writes the resulting relative-path/bytes plan.

Individual voice conversion adds deduplication and collision naming. Performance
conversion resolves referenced voices and exports voices plus reconstruction/loss
information; it does not create a DX7 performance record.

## 5. Existing reuse and important coupling

**Established reuse**

- Wire parsing and musical decoding have distinct modules.
- Bank/package output shares artifact construction.
- Search shares classification with other consumers.
- Domain computations expose callable interfaces independent of argparse.
- Generic drawing is extracted into a subpackage; domain callers provide values and axes.
- Supplement field metadata is shared by decoding, conversion evidence and references.
- Generated documents are checked against their generators instead of maintained as copies.

**Coupling to investigate, not defects already established**

- `cli.py` combines command definition, policy validation, dispatch and document generation.
- `report.py` is consumed by conversion/package code as well as read-only inspection.
- `convert.py` combines transformation, naming, narrative evidence and filesystem output.
- Several domain modules contain both computation and presentation. Splitting them would
  require a concrete reuse or maintenance benefit, not merely a preference for more files.
- `dx7` registries have many consumers: field changes have a broad semantic impact.
- The October review asked whether flat and package writers could share preflight
  and file creation. They now do, as described in the December notes above.
- Performance export computes evidence and later calls `_converted_voice` again while
  building messages. Repeated work is observed; a harmful consequence is not demonstrated.

## 6. Tests and evidence

The suite contains numerical/model tests, synthetic-format tests, real-corpus regression,
CLI behaviour checks, generated-document contracts and public-staging integration checks.
These categories are mixed within some test modules.

`tests/patches.py` centralizes corpus paths and the `requires_collection` sentinel.
`tests/test_cli_synthetic.py` builds framed messages and minimal banks from init records,
uses temporary paths and invokes `cli.main` directly. These are useful existing seams
for future regression tests without private dumps.

Some modules skip at module scope when a particular dump or corpus is absent; others
skip only individual corpus-backed cases. A sentinel proves that one input exists,
not that all expected inputs are present. No count of independently runnable tests or
coverage percentage was measured here.

`tests/test_figures_layer.py` explicitly checks drawing-layer independence, frame reuse
and primitive callers. The inspected import helper ignores relative imports; a later
focused check should establish exactly which dependency forms its guard detects.
No forbidden current dependency was demonstrated by this observation.

Numerical agreement, corpus regression, snapshot agreement and physical-instrument
accuracy are different evidence. A green snapshot alone cannot establish model accuracy.

## 7. Build and tooling

At review time, `pyproject.toml` declared Python >=3.9, setuptools, no runtime dependencies
and dynamic version metadata. This review did not test interpreter compatibility or wheel
contents. The current minimum is Python 3.11.

- `docs cli`, `docs algorithms`, `docs tuning` return generated Markdown;
  `_generated_document` and `_check_documents` share generation paths.
- `tools/figures_refresh.py` executes figure provenance commands. Its normal mode writes
  documents; `--check` avoids those rewrites but still executes commands.
- `tools/build_public_section.py` builds public example content; it was not executed.
- Seeded random patches and invented-data drawing demos complement real dumps.
- Download tools, transcription comparisons, classification measurements and audio
  measurements have different purposes and external prerequisites; they are not all
  independent correctness or hardware-validation tests.

## 8. Original assessment and follow-up questions

The project already has meaningful modularization and substantial component reuse.
The map does not justify a broad rewrite. The most useful next unit of inspection is
**the parser-to-model boundary**: `sysex.py` -> `dx7.py` -> `bundle.py`.

A focused review there should ask:

1. What does each layer guarantee, and what invalid data can reach the next layer?
2. Are bank and standalone records represented consistently without invented provenance?
3. Do shared consumers interpret missing supplements and parsing problems consistently?
4. Which guarantees have synthetic tests, and which rely only on collection examples?

Subsequent candidates are conversion artifact planning/writing, CLI/report responsibilities,
and corpus-independent test execution. These are review candidates, not approved changes.
Any demonstrated bug should receive a reproducing test before an approved correction;
any proposed refactor needs a concrete benefit and preserved-behaviour tests.

The initial review proposed inspection rather than a rewrite. The next section
records which concerns led to corrections.

## 9. Technical findings and bounded corrections

These corrections address software behaviour. They do not establish how a
physical instrument or emulator will respond.

### Wire format and aggregate identity

- Short terminated inputs such as `F0 F7` and `F0 43 00 F7` raised exceptions.
  Minimum-header guards and safe unknown-format names now retain malformed diagnostics.
- With two voice banks and one supplement bank, attachment and ordinal lookup could
  disagree. The attached supplement is now authoritative; arbitrary ambiguous streams
  still need an association policy.
- Universal bulk messages missing their ten-byte LM identifier now report that problem.
- Requests no longer count as held tuning/system data. A request is not evidence that
  the requested memory is present.
- Unsupported original status nibbles remain opaque and malformed instead of aliasing
  supported messages through masking.
- Ordinary seven-bit payloads report high-bit bytes. FKS retains its documented eight-bit
  exception; this is not a blanket rule for all Yamaha formats.

### Export safety and naming

- Unsafe stems, duplicate targets, file/directory conflicts and blocked ancestors are
  checked before output creation. Symlink aliases are compared by resolved target.
- Artifacts are written privately, closed, then linked under their final name without
  replacement. Short writes, close failures and unsupported links fail safely. Earlier
  complete files may remain; no whole-run transaction, power-loss durability, hostile
  concurrent containment or universal filesystem support is claimed.
- Individual voice paths follow register filename order without changing collision
  ownership or content deduplication.
- Every derived bank ID respects the tool's six-digit `1..999999` contract, not an
  independently established six-digit MiniDexed restriction.

### Numerical and drawing consistency

- Zero hold releases through R4 from the initial state without indexing an empty trace.
  Coincident-event ordering is a software-model convention.
- Full-MIDI scaling lookups consult the model outside the reference sampling span;
  off-grid break-point semantics were not redesigned.
- LFO speed/delay overrides reach the plotted pitch curve; source table values stay put.
- Interrupted operator traces keep durations under named R1–R4 columns.
- CLI nonfinite numeric values are refused before output. Finite extremes remain a
  separate arithmetic/layout/resource question.
- Envelope ticks extend beyond the original finite ladder. LFO sample times avoid an
  overflowing intermediate product when the result fits; genuine phase overflow remains.
- Staircases hold each sample until the next column, then rise there. This establishes
  quantized renderer consistency, not exact hardware event timing.
- Per-key tuning alteration uses the whole-table half-quantum tolerance; ordinary
  equal-temperament storage residuals are not counted as altered keys.

### Classification and effective sensitivity

- Routed carriers all at output level zero imply no measured sonic behaviour/type,
  while keeping inspection and name search. This is not a general silence model.
- Name-selected tags inherit compatible subtypes only. Significant dictionary digits
  are kept, and the dead comparison appending duplicate bare-tag candidates is fixed.
- Inactive LFO routes read static; an audible fixed carrier beside a ratio operator
  reads inharmonic; equal pitch EG levels are transposition, not a glide. These are
  parameter heuristics, not acoustic measurements.
- AMS indexing follows operator numbering, not storage order. Nonzero supplement AMS
  otherwise voice-block AMS is shared consistently with conversion. Which field DX7II
  firmware actually reads remains unverified.

### Search and performance sheets

- `search` now distinguishes matching files with the same basename using parent
  directories and counts distinct matching paths, not just filenames.
- **[DX7II only]** A missing linked voice prevents a performance sheet only when
  that part is needed: A in single, A and B in dual or split. The inventory can
  still show the performance settings. The keyboard caption follows the visible
  MIDI range, including splits outside the usual 61-key window.

### Residuals and limits

Some classification labels, ambiguous associations, velocity headroom, off-grid scaling,
extreme numeric/layout/resource policies and heuristic wording still need their own
reproductions and decisions. Drawing import tests do not exhaustively detect relative
imports. Regression and snapshot agreement are not physical MIDI, acoustic or target
reconstruction validation.


