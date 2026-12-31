---
document_type: "reference"
completeness: "substantial"
completeness_scope: "The two pitch EG scaling tables, arithmetic and attribution."
verification: "Local conversion constants and cited source provenance."
limitations: "Neither table establishes measured acoustic equivalence on hardware."
---

# Pitch EG scaling tables: behaviour and provenance

**[DX7II only]** The pitch EG range setting lets a voice use a narrower range
than the DX7's fixed range. Copying its four levels unchanged can exaggerate
pitch movement. Start with the default `proportional` mapping. To retain more
of the programmed excursion at narrower ranges, try `--peg-factors halving`
with `convert`. Compare the levels in the loss register before listening.

## How the converter scales levels

Rule R2 rescales the four levels around 50, the neutral point:

```text
level' = trunc((level - 50) × factor / 50) + 50
```

The factor depends on the source voice's pitch EG range. `proportional` is the
default; `halving` is the alternative. These are choices for pitch EG scaling,
not overall conversion modes. See [the conversion specification](dx7ii-to-dx7-conversion.md#3-rule-r2--pitch-eg-levels-from-the-pitch-eg-range)
for the formula's implementation and limits.

| Source pitch EG range | `proportional` | `halving` |
| --- | ---: | ---: |
| 8 octaves | 50 | 50 |
| 4 octaves | 25 | 32 |
| 1 octave | 6.25 | 16 |
| 0.5 octave | 3.125 | 8 |

A factor of `50` leaves every level unchanged. `trunc` discards the fractional
part of the **signed displacement** before adding 50 back. At the one-octave
range the same four input levels give:

| Input levels | `proportional` (6.25) | `halving` (16) |
| --- | --- | --- |
| `0, 49, 51, 99` | `44, 50, 50, 56` | `34, 50, 50, 65` |

Both mappings bring 49 and 51 to neutral in this example. A larger factor does
not guarantee a change in every output level. These are parameter values, not
measured pitch deviations.

`--peg-factors` also accepts four comma-separated finite numbers between 0 and
50 inclusive, in the range order shown above. If the voice supplement is absent,
`convert_voice` leaves the voice unchanged and reports the DX7II losses as
unknown. It does not infer a range from the four levels.

## `proportional` — default

The factors follow the nominal range ratio: `factor = 50 × range / 8`. For
example, a four-octave range uses 25, half the factor of the eight-octave range.
This is a direct derivation from the declared ranges; it is not a claim that the
pitch response of the two instruments has been measured as acoustically
equivalent.

The values match the defaults documented by [**MK2toMK1**'s
`Settings_file_format.txt`](https://github.com/BobanSpasic/MK2toMK1/blob/main/Settings_file_format.txt),
by Boban Spasic. The settings file explains that the factors can be configured
in an INI file. This is a source attribution: `dxconvey` does not depend on or
copy code from MK2toMK1; its conversion implementation is independently
written.

## `halving` — alternative

This table keeps the 8-octave factor at 50 and reduces the other factors in steps:
32, 16 and 8. They are larger than the corresponding `proportional` values, so
this table preserves more pitch movement for the narrower ranges.

The values are used by **DXConvert / TXconvert**, by Martin Tarenskeen. In
[version 3.2.4](https://dxconvert.martintarenskeen.nl/DXconvert-3.2.4.zip),
`DXconvert/DXC.py` (`pre_write`) applies these factors to the pitch EG levels;
`DXconvert/dx7.py` (`amem2aced`) handles the related AMEM-to-ACED mapping,
including AMS. This is source provenance, not a software dependency or copied
implementation.

MK2toMK1's author describes the comparison this way in
`Settings_file_format.txt`:

> “For PEGR conversion, Martin uses the factors of 50, 32, 16 and 8. I trust
> Martin's experience, but this gave for me too much ‘slide’ effect for many
> voices. Some voices are also sliding with my settings, but far less compared
> to the Martin's factors.”

This is one author's report, not a controlled comparison. It suggests that
`halving` may preserve too much movement for some voices and that
`proportional` may still leave some movement. Neither table has been validated
against hardware here; the shipped report explicitly avoids claiming acoustic
equivalence.

## Attribution and implementation boundary

`dxconvey` uses published numeric factors and cites their authors and rationale.
It has no runtime dependency on either tool, and the conversion implementation
is independently written. The table names are descriptive labels in `dxconvey`;
the public repository's MIT license is separate from the licenses of the cited
programs.

The original sources, links and license details are listed in
[`../instrument/references.md`](../instrument/references.md). The factors in this
document explain the values shown by `--peg-factors` and in conversion reports.
