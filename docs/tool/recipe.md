---
document_type: "guide"
completeness: "partial"
completeness_scope: "Static Dexed and OPS7 reconstruction instructions and missing-data handling."
verification: "Local source and regression tests; third-party mappings retain their cited snapshot dates."
limitations: "Practical emulator trials, OPS7 matrix details and tuning reconstruction remain open."
---

# The recipe: a performance on a software target

**Experimental.** This command ships with 0.1 as experimental. It prints setup instructions; it does not operate the plugins.

**[DX7II only]** A performance combines **A in single, or A and B in dual/split**, with
performance data: key mode, split point, detune, balance, pan, micro tuning and the two
sliders. Each voice also has controller ranges. [`convert`](convert-requirements.md)
exports DX7 voice data and records the transfer limits; a voice file does not recreate
the performance setup. The recipe connects those exported voices to software-target
settings, while keeping unverified mappings distinct from confirmed limits.

The instructions propose a different setup for each target:

* **Dexed:** use one instance per active part. For two parts, plan separate
  channels and balance in the host. Route keys for split or set detune for dual.
  A nonzero note shift is named under its instance: add it in the host or to the
  voice's transpose.
* **OPS7:** use one instrument with A active for single and both layers for
  dual or split. The proposed setup uses layer key ranges for split and
  `A/B Detune` for dual. Host automation may still be needed for panning.

The list of what the target does not model includes, for the performance, a pan
that moves or separates the voices, a total volume below 99, EG forced damping and
a key hold or soft foot switch. A stored pan in single mode has no effect and is not
listed.

Dual detune is a setup instruction only in dual mode. A nonzero value in
`stored` on a single or split [performance sheet](performance-display.md)
is inactive and is not part of the recipe.

That is what `dxconvey recipe` answers, and the answer is a **sheet, not a file**.

```bash
dxconvey recipe dexed FILE            # the recipe of every programmed performance
dxconvey recipe ops7 FILE --slot 3    # of one of them, for a two-layer instrument
dxconvey -q recipe ops7 FILE          # one row per matrix entry, for a script
```

Replace `FILE` with the **original DX7II dump**, not a converted bank. The
number after `--slot` is a performance slot. For a bank import, run
`dxconvey convert banks FILE` separately and use its report to match each source
voice slot to the correct bank and position. For individual files and a register
per performance, use `dxconvey convert performances FILE --slot 3` with a
performance bank and its linked voices. Check the [target's import path](targets.md)
before choosing a layout. `recipe` itself writes no files.

## 1. What the sheet answers

| block | the question it answers |
| --- | --- |
| `status` | when a source supplement is absent, the recipe is incomplete and shows only known settings, with no factory substitution |
| `layer` | which of the three key modes this performance is: one voice, both on every key, or a split and where |
| `host` | how many instances (or instruments), and which settings are the host's rather than a parameter's |
| `voices` / `layers` | which voice each side loads, named with its slot in the dump |
| `detune`, `balance` | *(two-layer target)* the performance's `dual_detune` and `volume_balance`, and where they go |
| `instance N · slot name` | *(instance target)* the table of the four controllers, then the pitch bend and the portamento |
| `layer A · slot name` | *(two-layer target)* the layer's settings, then one row per controller **and destination** |
| `CS1`, `CS2`, `sliders` | what the sliders change, what loading the exported voice does not restore, and what software setup is still unverified |
| `stored`, `source` | inactive slider assignments in plain words, then raw parameter codes and stored routing for technical checking |
| `not modelled by the target` | settings outside the implemented target profile, not proof that no workaround exists |
| `loss` | count of settings outside the profile for parts with known supplements and for the layer |
| `unknown` | controller/function settings and losses that cannot be read because a voice supplement is absent |
| `note` | *(where the target's documentation stops)* what the sheet cannot verify and does not guess |

The default selection skips initialised performance slots. Use `--slot 3` for
one slot or repeat the option to combine slots and ranges, for example
`--slot 3 --slot 20-25`. Bank slots run from 1 to 32.

### Missing voices stop; missing supplements leave a known-only recipe

A single needs voice A; dual and split need both A and B. If a required voice is not in
the source, the command stops with exit 1 and identifies the performance, A/B label and
missing slot. A remaining B is never relabelled A. Selected performances are checked
before anything is printed, so a broken later performance cannot leave a partial batch
that looks successful; `--slot` can still select a complete performance on its own.

If the voices exist but a supplement is absent, the full sheet remains useful: it is
marked **Incomplete recipe**, keeps the known voices, layout and performance-derived
settings, and omits controller ranges, pitch bend, portamento and voice-mode values that
cannot be read. **No factory values are substituted.** Losses for that voice are unknown,
not zero and not confirmed target limitations. A known supplement for the other voice
still supplies its own values without changing A/B identity.

Quiet mode is the controller/matrix data form, not a partial reconstruction narrative.
If a required supplement is absent, it stops with exit 1, no stdout rows and a diagnostic
pointing to the full recipe. A fully known OPS7 matrix with no active rows also exits 1,
but says that no controller settings need listing, not that voices or data are missing.
These are defensive partial-source checks, not a claim that normal complete dumps lack
required voices or supplements.

## 2. The controllers: folded on one target, kept on the other

**[DX7II only]** — a DX7 has one set of controller ranges for the whole instrument, and
that is why a file cannot hold them. A DX7II wheel has **one range per destination**:
pitch, amplitude, EG bias, and `volume` for the pedals or `pitch bias` for breath and
after touch.

**On Dexed the three depths fold.** An instance has **one depth per controller
and one switch per destination**, exactly as a DX7 has one range and an assignment byte, so the sheet prints
the three numbers and then what the instance must be set to: the *largest*, with the
destinations that are not zero switched on.

**On OPS7 they do not.** Its modulation matrix has three destinations built for exactly
these controllers — `A► Patch ► Vibrato`, `Tremolo`, `EgBias`, documented as *"MW/Foot/
Breat/Aftertouch Pitch / Amplitude / EG Bias on original synths"* — so each range becomes
a row of its own: the three mapped destination values remain separate. This does not
verify the target's range scaling or preserve the whole performance.

| control | pitch | amp | EG bias | instance |
| --- | ---: | ---: | ---: | --- |
| mod wheel (CC 1) | *a* | *b* | *c* | `modWheel` max(*a*, *b*, *c*), and the destinations above zero |

An unused wheel prints a zero depth with `nothing on` (for example,
`modWheel 0 · nothing on`); the explicit assignment state is retained.

The rule is the one `convert` already applies to the DX7's function parameters
(**R3**, [`remapping-decisions.md`](remapping-decisions.md)): the largest range and a bit
per destination. `convert` computes requested settings per source voice and groups
equal target sets; a hardware DX7 can keep only one set active. A recipe uses one
set **per instance**, so voice B keeps its own
depth. What the recipe does not recover is the three depths themselves: on an instance
they are one number, and a wheel with pitch 61, amplitude 45 and EG bias 52 arrives as
61 with all three switched on.

**The MIDI message is not a plug-in binding.** Do not assume that a message
number establishes a particular CC-to-parameter mapping. Check the user's profile
(`midiCCMappings`, `source/midi/MidiCCHandler.h`). The sheet therefore prints the message
the controller arrives on — CC 1, CC 4, CC 2, channel pressure — and never a number the
program does not hold.

## 3. Reading the limits of the target profile

Two kinds of setting enter it.

* **Settings outside the implemented instance profile**, printed with their value: the
  volume range of foot controller 1, the pitch bias of breath and after touch, foot
  controller 2 and the MIDI in controller (an instance has one pedal and four
  controllers), the portamento mode and step, the fractional key scaling, the LFO
  trigger, the unison, the random pitch, the poly/mono mode. This is a profile boundary,
  not proof that no target or host can map an extra controller; OPS7 may permit extra
  matrix rows, which are not verified by the automatic profile.
* **The layer**: the pan (the three separate-output modes, and the pan envelope), and
  the forced damping of the EGs. Micro-tuning reconstruction is reported separately as
  source/transfer context, not counted as a confirmed unsupported-target setting.

Only what **this dump** sets is named: a field at the value of the initialisation voice
is the instrument's default, not a loss. The closing line counts them — *no parameter for
4 settings of voice A, 0 of voice B, 2 of the layer* — because a reconstruction that does
not account is what the precedent in [`other-tools.md`](other-tools.md) §10.3 lacks.
This count applies only where a source supplement is known. An absent supplement adds an
explicit unknown-loss statement and no numerical voice-loss count; it is not treated as
a known initialisation voice.

### Slider assignments are transfer evidence, not confirmed target losses

**[DX7II only]** The performance's CS1/CS2 assignments are not recreated by a DX7 voice
export. The full recipe names their parameter/code, stored A/B routing and active voices.
A B assignment in single is inactive; code 0 has no programmed effect; an unassigned
parameter is inactive; unknown codes or assignment bits are not interpreted. The source
parameter order follows the documented Yamaha table and still needs hardware verification.

For a known active assignment, the sheet says that the voice export does not recreate it
and that its **host mapping is unverified**. This is separate from the target loss count:
an untested host mapping is not proof that the target has no destination. No MIDI
substitute is invented. Quiet mode remains the controller/matrix rows only. Source
interpretation and automated checks precede the final Dexed/OPS7 trials; target-specific
customisation is deferred until those trials. The first reading uses plain sentences:
`CS1 changes … on voice A`, followed by the shared export/software warning. Stored inactive
B assignments come next, and technical codes/routing are retained in the final `source`
row. This presentation changes no source interpretation or exported bytes.

### Micro-tuning attribution, not verified reconstruction

**[DX7II only]** A stored B tuning switch in single is inactive. Tuning summaries and
transfer notes use only the voices this mode plays; if no active voice selects the
non-equal tuning, it is off and the export does not call it an audible tuning loss.

User 1/2 data is called present only when the selected memory has a valid matching
`MTMEM` block (memory 0/1). An edit-buffer, cartridge or other-memory block is not
proof of that identity. The sheet names the selected tuning, root and active voices,
and states that the voice export carries no micro-tuning data and target reconstruction
has not been verified. This context is separate from confirmed target losses. No Scala
file, tuning values or target setup is generated by this minimum provenance check; the
full tuning review and instrument trials remain deferred.

## 4. What the command does not do

* **It does not export voices or presets.** Use `convert` for the voice files.
* **It does not guess what a manual does not say.** Three facts of the OPS7 profile are
  not documented — the scale of a matrix `Range`, the labels of the source list, and how
  many rows the matrix holds — so the sheet prints the DX7II values and carries them in
  its `note` line. These points need verification against a running plugin.
* **It does not create a DX7 performance file.** `convert performances` exports the
  required DX7 voices and a reconstruction register; a DX7 has no DX7II performance
  memory. Neither command makes the original performance fit inside a DX7 voice file.
* **It does not write the Scala file** a two-layer target would need for a DX7II
  intonation: `Tuning → Scala File` takes a `.scl`, and the register names the step
  instead of claiming it is done.

## 5. Where the names come from

| claim | source |
| --- | --- |
| OPS7's two layers, its layer settings and its global `A/B Detune` | chipsynth OPS7 User's guide, version 1.007 of 2022-02-03 |
| the three matrix destinations `Patch ► Vibrato`, `Tremolo`, `EgBias`, and the pair source/destination of every matrix entry | the same guide, *Modulation Matrix* |
| `Tuning → Scala File`, `Scala Center`, `MTS-ESP` | the same guide, *Tuning* |
| `modWheel`, `modFoot`, `modBreath`, `modAftertouch`, each with one depth and three switches | Dexed `source/parameter/DexedApvts.cpp`, branch `master`, read 2026-10-22 |
| the depths and switches reach the engine as one range and three booleans | Dexed `source/parameter/ParametersMapper.cpp` |
| `pitchRangeUp`, `pitchRangeDown` and `pitchStep` are the voice's bend | the same mapper (`pitch_range_up`, `pitch_range_dn`, `pitch_step`) |
| `portamentoTm` is the portamento time | the same mapper (`portamento_cc`) |
| the CC map is the user's | Dexed `source/midi/MidiCCHandler.h` (`midiCCMappings`) |
| the four controller ranges per voice, the pan, the intonation | DX7II Voice Effect and performance data — [`../instrument/controllers.md`](../instrument/controllers.md), [`../instrument/panning.md`](../instrument/panning.md) |
| what a DX7 loses, and the R3 rule | [`dx7ii-to-dx7-conversion.md`](dx7ii-to-dx7-conversion.md), [`remapping-decisions.md`](remapping-decisions.md) |

The sheet is checked field by field by `tests/test_recipe.py`: a synthetic performance
with a distinct value in every field of the ACED record, the two voices the performance
names, the register's contents, the one width of the report, and — for the two-layer
target — the three ranges of one wheel kept apart, the sheet's silence about instances,
and the three limits printed as `note` lines. `tests/test_recipe_missing_data.py` checks
required voices, single-mode B, selected batches, known-only incomplete sheets, mixed
supplement provenance, unknown loss counts and quiet-mode refusals. The code is `dxconvey/recipe.py`.
