---
document_type: "guide"
completeness: "substantial"
completeness_scope: "Narrative blocks, confidence, evidence and limits."
verification: "Local narrative implementation and tests."
limitations: "Behaviour uses parameter proxies, not acoustic measurements."
---

# `--describe`: why a voice gets its sound label

Use `--describe` instead of `--sheet` to see which settings led to a sound
label. A voice description explains the classification rule. A performance
description **[DX7II only]** separates the active parts and their evidence.
The labels are experimental estimates, not listening results.

Replace `N` with a voice slot in the first command and a performance slot in
the second. The numbers need not be the same.

```bash
dxconvey show voice FILE.syx --slot N --describe
dxconvey show performance FILE.syx --slot N --describe
```

## 1. What it prints

Illustrative excerpt with an example name and shortened evidence:

```text
VOICE 16 · Example Voice

sound type strings · plausible
           slow swell, no end, harmonic, dark, rich, drift, pitch gliding

rule       a slow body with a pitched vibrato

why
  envelope attack slow (carrier R1 9 of 99), body swell, a slow attack
           that dies away (L3 0 of 99), release infinite ...
  spectrum carriers at 0.50 times the key, the highest modulator reaching
           1.52 times the key, so dark.
  density  rich, 3 carriers (OP5, OP3, OP1) and 3 modulators.
  LFO      a triangle at speed 2 with a delay of 33 — drift, smooth, late.
           ...

limits     parameter-based description, not a listening test.
           Controller EG bias has not been measured in level steps.
           Brightness and density are parameter proxies, not acoustic
           measurements; no brightness-in-dB result is available.
```

* **`sound type`** — the tag, its optional subtype, the origin qualifiers and the
  **confidence** (see §2), then one phrase of behaviour, the same the sheet prints.
* **`rule`** — **which reading of the table fired**, in the words of that reading
  (`taxonomy.CELLS`, the cells `instrument sound-type` prints).  It is the answer to
  *"why is this a bell?"* that the axes alone cannot give: they are the evidence, this
  is the rule the evidence landed in.  Two shapes, and the confidence says which one to
  expect: the sentence of the cell when the bytes decided (`plausible`) or the name
  confirmed them (`certain`), and — when the name picked another reading the cell allows
  (`name-only`) — the same sentence followed by *"(the bytes' own reading was X)"*, so
  the two readings are visible side by side.  A factory slot prints no `rule`: it has no
  tag, and no rule chose it.
* **`why`** — one sentence per group of axes, each with the number that proves it:
  rates, levels, ratios, the highest modulator, the carriers, the LFO speed and
  delay, the pitch EG.  An adjective never stands alone.
* **`limits`** — the limits: the controller EG bias is not measured, brightness has
  no dB curve, and there was no listening test.  Brightness and density are
  **proxies** of the parameters, not measurements.

A performance separates `layout`, each sounding `voice A` / `voice B`,
`why A` / `why B`, and `limits` with blank lines. Each `why` heading introduces
short axis labels (`envelope`, `spectrum`, `density`, `LFO`, `pitch`, `timbre`,
`feedback`, `layering`, `touch`), with values and wrapped continuations at column
11. An unmeasurable layer instead prints a `data` explanation, never invented axes.

In dual mode, `performance detune N` explicitly names the performance setting.
`layering detuned within this voice` is a separate voice-level verdict: it comes
from the detune of sounding ratio-mode operators, through `sounds.features()`
and the behaviour classifier, not from the performance's dual detune field.
Feedback and layering have separate rows; limits state that the description is
parameter-based, not a listening test.

The layers carry no `rule`: a performance describes A in single mode or A and B in dual/split,
and the rule of a voice is one command away
(`show voice FILE --slot N --describe`). Voice descriptions use the same
axis formatter and limits block, with an unqualified `why` heading. Their `rule`
remains a separate paragraph above the evidence.

## 2. The confidence

| value | when | who decided |
| --- | --- | --- |
| `certain` | the name names the reading the bytes give first | both, agreeing |
| `plausible` | there is no name, or the name is one the bytes do not allow | the bytes |
| `name-only` | the name picks another reading the bytes allow | the name |

An incompatible name is ignored for tag selection. A misleading name can still
change the tag if it points to an allowed alternative. Suppose the settings favour
`brass` but also allow `strings`. With no recognisable name the result is
`brass · plausible`; `BRASS` gives `brass · certain`, while `STRINGS` gives
`strings · name-only`. The synthesis settings have not changed.

Confidence describes **how the tag was chosen**, not a probability, the reliability
of the person who named the patch or the outcome of a listening test. See
[`sound-taxonomy.md`](sound-taxonomy.md) §6.

## 3. The axes the narrative walks

**attack, body, release, spectrum, brightness, density, lfo_motion, pitch_arc,
lfo_shape, lfo_arrival, feedback, timbre, layering, touch** — the definitions, the
thresholds and the evidence are in [`sound-taxonomy.md`](sound-taxonomy.md) §4.

The vocabulary itself — the seventeen tags with their definitions, the fourteen axes,
the three bands of evidence and the three words of confidence — is what
`dxconvey instrument description` prints, generated from `dxconvey/taxonomy.py`; this
document is the shape of the narrative that uses it.

The four saturated axes (`feedback`, `layering`, `touch`, the additive structure)
appear only as exceptions in the phrase — `no velocity`, `no feedback`,
`single layer`, `additive` — because in most patches they hold the same value.

## 4. What it cannot say

* **Duration in seconds**: not in this narrative.  The sheet computes it from the
  rate model at the stored output levels. `instrument envelope --velocity`
  applies a key-velocity offset when studying an individual operator; the voice
  and performance sheets do not take that override. The controller EG bias is not modelled, because its scale
  in dB is not published: the number is a model, not a stopwatch.
* **Measured brightness**: the model uses modulator ratios as a proxy. It does
  not analyse the audio spectrum or measure brightness in dB.
* **The sound itself**: the narrative is derived from the parameters, not from a
  recording or a listening test.
* **Live playing**: velocity, mod wheel, pedals and after touch change the result
  while playing. A dump can store performance settings, not a recording of
  the player's gestures.
