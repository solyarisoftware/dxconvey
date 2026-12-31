---
document_type: "guide"
completeness: "substantial"
completeness_scope: "Index of the selected documentation."
verification: "Generated from the staged documents and their descriptive metadata."
limitations: "Completeness estimates describe coverage, not correctness or hardware validation."
---

# Documentation

Start with [the quickstart](tool/quickstart.md).

Source and regression checks do not establish physical-instrument or emulator
equivalence. Trials inside the target programs have not been made.

Completeness is a qualitative estimate within each page's stated scope:
**substantial** covers the main subject, **partial** has identified gaps, and
**outline** is a starting point. Read each page's verification and limitations
fields as well; coverage is not a guarantee of accuracy or instrument equivalence.

## Guides

- [Reading a performance sheet](tool/performance-sheets.md) — substantial: Short orientation and pointer to the detailed performance sheet reference.
- [Read a dump, export voices, keep the loss register](tool/quickstart.md) — substantial: Installation, inspection, export and the route to target recipes.
- [The recipe: a performance on a software target](tool/recipe.md) — partial: Static Dexed and OPS7 reconstruction instructions and missing-data handling.
- [`search`: find a voice across DX7 and DX7II dumps](tool/search.md) — substantial: Search vocabulary, matching, output and exclusions.
- [Sound classification](tool/sound-classification.md) — substantial: Short orientation to sound tags, behaviour and origin.
- [`--describe`: why a voice gets its sound label](tool/sound-description.md) — substantial: Narrative blocks, confidence, evidence and limits.

## Reference

- [The controllers — the wheel, the pedals, the breath, the pressure and MIDI](instrument/controllers.md) — substantial: Controller sources, destinations, ranges and conversion boundaries.
- [Detune — the pitch of one operator, and how far a voice sits from equal temperament](instrument/detune.md) — substantial: Operator ratios, detune and voice-level tuning interpretation.
- [The 32 DX7 algorithms — routing, diagrams and what they sound like](instrument/dx7-algorithms.md) — substantial: All 32 routings, with programming notes.
- [Yamaha DX7II SysEx formats — what these files contain, byte by byte](instrument/dx7ii-sysex-format.md) — partial: Packed voice, supplement and performance layouts with broader block references.
- [envelope-generator.md — the operator EG of a DX7 and DX7II voice](instrument/envelope-generator.md) — substantial: Operator envelope model, timing arithmetic, generated figures and release conventions.
- [Feedback: which signal comes back?](instrument/feedback.md) — substantial: Feedback paths, post-envelope behaviour and programming consequences.
- [The function parameters — the fourteen settings a DX7 keeps beside the voices](instrument/function-parameters.md) — substantial: Fourteen separate DX7 settings and controller range/assign reconstruction.
- [DX7 and DX7II: from a key press to the audio output](instrument/hardware.md) — partial: Source-derived hardware architecture of the DX7 and DX7II.
- [Key velocity — the keyboard as a level input, operator by operator](instrument/key-velocity.md) — substantial: Initial velocity, operator sensitivity and modeled level response.
- [keyboard-level-scaling.md — the level of an operator along the keyboard](instrument/keyboard-level-scaling.md) — substantial: Keyboard scaling model, curves, grouping and fractional-scaling distinction.
- [The LFO — one slow oscillator, six waveforms, and what makes a note move](instrument/lfo.md) — substantial: Six waveforms, speed, delay, depth and effective sensitivity model.
- [The memory of the instrument](instrument/memory.md) — partial: Memory blocks, record relationships and file representation.
- [Micro tuning: the eleven presets, and the cents Yamaha publishes](instrument/microtuning.md) — partial: Preset identities and available published tuning values.
- [MIDI: channels, programme changes and dumps](instrument/midi.md) — partial: Channels, live events, bulk transfer and system configuration.
- [The operator — one sine oscillator, its level, and the two jobs it can do](instrument/operators.md) — substantial: Operator parameters, modulation, level paths and machine differences.
- [Panning: where a performance puts its sound](instrument/panning.md) — substantial: DX7II performance pan modes, sources and report illustrations.
- [Polyphony: how many notes, and what happens when they run out](instrument/polyphony.md) — partial: Published note capacities, unison allocation and release discussion.
- [References](instrument/references.md) — partial: Source catalogue, attribution and evidence boundaries.
- [SysEx files: the message, the block, the file](instrument/sysex-files.md) — partial: Message/block/file distinctions and supported format families.
- [The command line](tool/cli.md) — substantial: All parser-declared commands and kinds.
- [The `convert` contract: DX7II dumps for a DX7](tool/convert-requirements.md) — substantial: All four export kinds, file safety and loss-register requirements.
- [Converting DX7II voices for the DX7](tool/dx7ii-to-dx7-conversion.md) — substantial: Conversion rules, separate function settings and format limits.
- [Reading and building figures](tool/figures.md) — substantial: Drawing primitives, their interfaces and reproducible examples.
- [Pitch EG scaling tables: behaviour and provenance](tool/peg-tables.md) — substantial: The two pitch EG scaling tables, arithmetic and attribution.
- [Reading a DX7II performance sheet](tool/performance-display.md) — substantial: Performance fields, sheet composition and generated figures.
- [The sound taxonomy](tool/sound-taxonomy.md) — partial: Implemented tags, behaviour axes, decision rules and historical evaluation.
- [Choosing a DX7 bank or an individual voice for your target](tool/targets.md) — partial: Target file formats and MiniDexed bank naming.

## Development and design

- [The DX7 voice is the pivot — the data model behind this project](instrument/dx7-voice-as-pivot.md) — partial: Shared voice-core architecture and device-extension boundaries.
- [Reading aligned reports and sheets](tool/alignment.md) — substantial: Output columns, wrapping and the shared inventory and sheet surfaces.
- [Preparing documentation for publication](tool/publishing.md) — partial: Documentation staging, inspection and explicit publication gates.
- [Remapping a DX7II voice for a DX7: the decision register](tool/remapping-decisions.md) — substantial: The chosen remapping rules, alternatives, evidence and decision limits.
- [Show: one list, one sheet, one portability answer](tool/show-simplification.md) — substantial: Implemented separation of inventories, construction sheets and portability.
- [The version, and what it promises](tool/versioning.md) — substantial: Version metadata, publication state and command-line compatibility promises.

## Proposals (not implemented)

- [The linter: a proposal, not a command](tool/lint.md) — partial: Proposed findings, correction boundaries and command shape.

## Historical reviews

- [Requirements of the figures — the drawing layer](tool/figures-requirements.md) — substantial: Accepted drawing-layer design and its completed migration sequence.
- [Implementation review — architecture and bounded corrections](tool/implementation-review.md) — partial: Dated architecture map, technical audit findings and correction boundaries.
- [Moving DX7II voices to a DX7: what other tools preserve](tool/other-tools.md) — partial: Dated comparison of extraction, remapping and loss reporting in other tools.

