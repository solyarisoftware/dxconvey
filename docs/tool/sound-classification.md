---
document_type: "guide"
completeness: "substantial"
completeness_scope: "Short orientation to sound tags, behaviour and origin."
verification: "Local classification and narrative interfaces."
limitations: "Heuristic labels are not listening results; see the taxonomy for model gaps."
---

# Sound classification

Use an experimental **tag** such as `piano`, `organ` or `pad` to find voices
worth trying. Then read **behaviour** to compare how they are programmed.
Two voices tagged `pad` can have very different attacks and releases.

The tool reads settings and names, not audio. Optional **origin** words such as
`analog`, `digital`, `electro-mechanical` or `acoustic` come from the name.
They describe a possible reference sound, not the hardware that made the file.

Replace `FILE.syx` with your dump and `N` with a voice slot from the list.
Use `--sheet` for the construction and `--describe` for the classification evidence.

```bash
dxconvey show voice FILE.syx
dxconvey show voice FILE.syx --slot N --sheet
dxconvey show voice FILE.syx --slot N --describe
```

For example, these two lines from a voice sheet summarise the result:

```text
SOUND TYPE brass · certain
BEHAVIOUR  held note, short tail, harmonic, dark, rich, opening, drift
```

Here `certain` means the name agrees with the model's first choice. It does not
mean a listener would identify brass. `--describe` shows the rule and the settings
behind the description. For example, `dark` is an estimate from operator settings,
not a measurement of the audio spectrum.

The tag is the key you can type back: the list rows print it, and `--type` filters by
it.

```bash
dxconvey -q show voice FILE.syx --type pad    # voices tagged as pads
dxconvey -q instrument sound-type             # the 17 tags and their definitions
```

An unedited factory **INIT** slot has no tag. This does not apply to programmed
factory presets. If all routed carriers have output level 0, the model supplies
neither a tag nor a behaviour description. Neither case matches a `--type` filter.

The labels are heuristics derived from the voice data, not a guarantee of what a
patch will sound like.  The name can choose a tag only among readings permitted by the bytes:
the confidence is printed, and it says how much rests on the bytes.  The feature is
experimental; its tags, axes, thresholds and limits are described in
[`sound-taxonomy.md`](sound-taxonomy.md) and [`sound-description.md`](sound-description.md),
and `dxconvey instrument description` prints the vocabulary itself,
generated from the code that uses it.
