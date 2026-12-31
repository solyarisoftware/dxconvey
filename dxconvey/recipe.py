"""Experimental instructions for reconstructing a DX7II performance in software.

Single uses A; dual and split use A and B. A DX7 voice does not store the
performance layer. The two profiles propose different ways to set it up:

* ``mode="instance"`` — one instance per voice (Dexed): an instance is an instrument, so
  it has its own global controller set, and the host carries the split, the detune and the
  balance across two channels or two tracks;
* ``mode="layer"`` — one instrument with two layers (OPS7, the DX1/DX5 inheritance): the
  plugin holds both voices, so the split is its key range, the detune its global setting,
  and the host carries nothing but the pan envelope.

Either way the answer is not a file: it is a **recipe**, a sheet that says what to set
where, and the register of settings outside the selected profile.  It is a reconstruction and not a
conversion (`docs/tool/other-tools.md` §10.3), and it names the emulator because it
depends on it.

**Where the claims come from.**  For Dexed: ``modWheel``, ``modFoot``, ``modBreath``,
``modAftertouch`` — one depth and three destination switches each — in
``source/parameter/DexedApvts.cpp``, wired in ``source/parameter/ParametersMapper.cpp``,
with ``pitchRangeUp``/``pitchRangeDown``/``pitchStep`` and ``portamentoTm``; the CC map is
the user's (``source/midi/MidiCCHandler.h``).  For OPS7: the user's guide, version 1.007 of
2022-02-03 — the layer parameters (``Patch On/Off``, ``Transpose``, ``Volume``, ``Pan``,
``MIDI Channel``, ``Lo/Hi Key``, ``Pitch Bend Range``, ``Pitch Bend Step``, ``Sustain
Pedal``, ``Portamento``, ``Monophonic``), the global ``A/B Detune``, and the three special
destinations of the modulation matrix that exist for exactly these controllers: ``A / B►
Patch ► Vibrato``, ``Tremolo``, ``EgBias`` — *"MW/Foot/Breat/Aftertouch Pitch / Amplitude /
EG Bias on original synths"*.

Three consequences the sheets must not hide:

* **a Dexed depth is one per instance**, as it is one per DX7: a DX7II wheel with pitch 61,
  amplitude 45 and EG bias 52 cannot keep three depths there, so the sheet prints the
  largest and the destinations that are on — the rule R3 of
  `docs/tool/remapping-decisions.md`, applied to the instance instead of to the DX7's
  function parameters.  **OPS7 keeps the three**, one matrix row each, because its matrix
  has a destination per destination;
* **Dexed maps no CC by default** (the table is the user's, in ``midiCCMappings``) and the
  labels of OPS7's matrix *sources* are not published in its manual: in both cases the
  sheet prints the wire a controller arrives on — CC 1, CC 4, CC 2, channel pressure —
  and not a binding or a label that has not been read;
* **the scale of an OPS7 ``Range`` and the number of rows its matrix holds are not
  documented**: the sheet prints the DX7II value and says so in its `note` line, because a
  number dressed as the plugin's setting would be a claim the source does not support.

The destinations an instance has no parameter for (foot 1 volume, the pitch bias of breath
and after touch, foot controller 2, the MIDI in controller, the fractional key scaling, the
LFO trigger, the unison) are named in the register with their value, and counted per voice:
a reconstruction that does not account is what the precedent in `other-tools.md` §10.3
lacks.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass

from . import dx7, report
from .bundle import Bundle
from .text import REPORT_WIDTH, plural

#: the label column of a sheet, as `sounds.LABEL` is for the description
LABEL = 9


@dataclass(frozen=True)
class Control:
    """One controller of the target: a wire, one row per destination, and the lost ones.

    ``destinations`` are the ACED fields the target can take, ``lost`` the ones it cannot:
    a destination of the same controller that no parameter of the emulator models, and
    that therefore enters the register instead of the setting row.  ``parameter`` is the
    name an instance-mode target gives the destination set as a whole (Dexed's one depth);
    a layer-mode target names each destination instead, in ``Target.destinations``.
    """

    name: str
    wire: str
    destinations: tuple[tuple[str, str], ...]
    parameter: str = ""
    lost: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Target:
    """One software target: the shape of the reconstruction, and its own parameter names."""

    name: str
    label: str
    #: ``instance`` — one instance per voice; ``layer`` — one instrument, two layers
    mode: str
    #: what the host carries, by key mode: the layer is the host's, not a parameter
    host: dict[int, str]
    controls: tuple[Control, ...]
    #: the target's own destination for each word of a controller (`{layer}` is A or B)
    destinations: dict[str, str]
    bend: tuple[str, str, str]
    #: the parameter a portamento time goes to; the mode has no counterpart on either
    portamento: str
    #: the groups of the supplement the target has no parameter for, with the reason
    unmapped: tuple[tuple[str, str], ...]
    #: why the pan of the layer is not carried, and what the intonation becomes
    pan_reason: str
    tuning: str
    #: what the sheet cannot say and does not guess, one sentence per limit
    caveats: tuple[str, ...] = ()
    #: the line the help prints for this kind
    summary: str = ""
    source: str = ""


DEXED = Target(
    name="dexed",
    label="Dexed",
    mode="instance",
    host={
        0: "voice A only, and the CC map is the user's",
        1: "the detune and the balance stay in the host, and the CC map is the user's",
        2: "the split and the balance stay in the host, and the CC map is the user's",
    },
    controls=(
        Control(
            "mod wheel", "CC 1",
            (
                ("mod_wheel_pitch_mod", "pitch"),
                ("mod_wheel_ampl_mod", "amp"),
                ("mod_wheel_eg_bias", "EG bias"),
            ),
            "modWheel",
        ),
        Control(
            "foot controller 1", "CC 4",
            (
                ("foot1_pitch_mod", "pitch"),
                ("foot1_ampl_mod", "amp"),
                ("foot1_eg_bias", "EG bias"),
            ),
            "modFoot",
            lost=(("foot1_volume", "volume"),),
        ),
        Control(
            "breath controller", "CC 2",
            (
                ("breath_pitch_mod", "pitch"),
                ("breath_ampl_mod", "amp"),
                ("breath_eg_bias", "EG bias"),
            ),
            "modBreath",
            lost=(("breath_pitch_bias", "pitch bias"),),
        ),
        Control(
            "after touch", "channel pressure",
            (
                ("aftertouch_pitch_mod", "pitch"),
                ("aftertouch_ampl_mod", "amp"),
                ("aftertouch_eg_bias", "EG bias"),
            ),
            "modAftertouch",
            lost=(("aftertouch_pitch_bias", "pitch bias"),),
        ),
    ),
    destinations={},
    bend=("pitchRangeUp", "pitchRangeDown", "pitchStep"),
    portamento="portamentoTm",
    unmapped=(
        ("foot controller 2", "a second pedal: the instance has one"),
        ("MIDI in controller", "a sixth controller: the instance has four"),
        ("foot_ctrl_as_cs1", "the slider routing is the host's"),
        ("key scaling", "an instance scales normally"),
        ("LFO", "an instance runs one LFO for the instrument"),
        ("pitch", "no parameter"),
        ("pitch EG", "no parameter"),
        ("voice mode", "an instance plays the polyphony its host gives it"),
        ("unison", "no parameter"),
    ),
    pan_reason="no parameter — MiniDexed implements it, Dexed does not",
    tuning="the instance is equal temperament",
    summary="one instance per active part, one depth and three switches per controller",
    source="`source/parameter/`, branch master, read 2026-10-22",
)

OPS7 = Target(
    name="ops7",
    label="OPS7",
    mode="layer",
    host={
        0: "one layer on, and nothing in the host",
        1: "the plugin holds both layers, so nothing but the pan envelope is the host's",
        2: "the plugin holds both layers and its key range is the split, so nothing but "
           "the pan envelope is the host's",
    },
    controls=(
        Control(
            "mod wheel", "CC 1",
            (
                ("mod_wheel_pitch_mod", "pitch"),
                ("mod_wheel_ampl_mod", "amp"),
                ("mod_wheel_eg_bias", "EG bias"),
            ),
        ),
        Control(
            "foot controller 1", "CC 4",
            (
                ("foot1_pitch_mod", "pitch"),
                ("foot1_ampl_mod", "amp"),
                ("foot1_eg_bias", "EG bias"),
            ),
            lost=(("foot1_volume", "volume"),),
        ),
        Control(
            "breath controller", "CC 2",
            (
                ("breath_pitch_mod", "pitch"),
                ("breath_ampl_mod", "amp"),
                ("breath_eg_bias", "EG bias"),
            ),
            lost=(("breath_pitch_bias", "pitch bias"),),
        ),
        Control(
            "after touch", "channel pressure",
            (
                ("aftertouch_pitch_mod", "pitch"),
                ("aftertouch_ampl_mod", "amp"),
                ("aftertouch_eg_bias", "EG bias"),
            ),
            lost=(("aftertouch_pitch_bias", "pitch bias"),),
        ),
    ),
    destinations={
        "pitch": "{layer}► Patch ► Vibrato",
        "amp": "{layer}► Patch ► Tremolo",
        "EG bias": "{layer}► Patch ► EgBias",
    },
    bend=("Pitch Bend Range", "Pitch Bend Range", "Pitch Bend Step"),
    portamento="Portamento Time",
    unmapped=(
        ("foot controller 2", "a second pedal: possible as extra matrix rows, one per "
                              "destination, with the pedal's CC as the source"),
        ("MIDI in controller", "a sixth controller: possible the same way, as matrix rows"),
        ("foot_ctrl_as_cs1", "no slider code in the plugin"),
        ("key scaling", "the plugin is a DX7: it scales normally"),
        ("LFO", "the plugin runs one LFO for the instrument"),
        ("pitch", "no parameter"),
        ("pitch EG", "no parameter"),
        ("voice mode", "`Monophonic` is one voice, where a DX7II mono mode keeps 8"),
        ("unison", "no parameter"),
    ),
    pan_reason="the plugin has one static `Pan` per layer, and the DX7II's pan effect "
               "moves it",
    tuning="a Scala file (`.scl`) through `Tuning → Scala File`, which the tool does not "
           "write",
    summary="one instrument, one or two active layers and proposed matrix rows",
    caveats=(
        "the matrix `Range` is printed as the DX7II value (0-99): the plugin's own scale is "
        "not documented, and this sheet does not guess it",
        "the labels of the matrix `Source` list are not published either: the sheet names "
        "the wire the controller arrives on",
        "the number of rows the matrix holds is not documented, and this layer asks for "
        "three rows per controller",
    ),
    source="the user's guide, version 1.007 of 2022-02-03",
)

#: The targets the recipe knows, by the word that selects them: the kind of the verb.
TARGETS = {target.name: target for target in (DEXED, OPS7)}


@dataclass(frozen=True)
class Setting:
    """One row of an instance: a controller and the bytes of the voice.

    ``values`` are the numbers of the destinations this controller has; ``depth`` is the
    one setting an instance takes from them.
    """

    control: Control
    values: dict[str, int]

    @property
    def depth(self) -> int:
        return max(self.values.values()) if self.values else 0

    @property
    def switches(self) -> tuple[str, ...]:
        return tuple(word for field, word in self.control.destinations if self.values[field])

    def instance(self) -> str:
        """The parameter and its value, with the destinations that are on."""
        if not self.depth:
            return f"{self.control.parameter} 0 · nothing on"
        return f"{self.control.parameter} {self.depth} · " + ", ".join(self.switches)


def supplement_field(name: str) -> dx7.AmemField:
    """The ACED field of that name, from the one table that declares them."""
    return next(field for field in dx7.AMEM_FIELDS if field.name == name)


class SourceError(ValueError):
    """A requested recipe cannot be reconstructed from this source."""


def supplement_of(bundle: Bundle, voice) -> dict | None:
    """Known source settings, never a factory fallback for an absent record."""
    record = bundle.supplement_for(voice)
    return record.params if record is not None else None


def settings(bundle: Bundle, voice, target: Target) -> list[Setting]:
    """What the instance of one voice is set to, controller by controller."""
    params = supplement_of(bundle, voice)
    if params is None:
        return []
    return [
        Setting(control, {field: params[field] for field, _ in control.destinations})
        for control in target.controls
    ]


def register(bundle: Bundle, performance, voice, target: Target) -> list[str]:
    """The settings of one voice no parameter of this target models, with their value.

    Only what this dump sets is named: a field at the value of the initialisation voice
    is not a loss, it is the instrument's default, and the sheet is about this file.
    """
    params = supplement_of(bundle, voice)
    if params is None:
        return []  # no confirmed losses; the sheet marks their count as unknown
    defaults = dx7.DEFAULT_SUPPLEMENT.params
    lines = []
    for group, reason in target.unmapped:
        # a group of the supplement, or one field of a group with other homes;
        # a remapped field is already in the voice `convert` writes
        fields = [
            field for field in dx7.AMEM_FIELDS
            if group in (field.group, field.name) and field.name not in dx7.REMAPPED_FIELDS
        ]
        changed = [field for field in fields if params[field.name] != defaults[field.name]]
        if not changed:
            continue
        values = ", ".join(
            f"{field.short.lower()} {field.render(params[field.name])}" for field in changed
        )
        label = group if group != fields[0].name else fields[0].label
        lines.append(f"{label} ({values}): {reason}")
    for control in target.controls:
        for field, word in control.lost:
            if params[field] == defaults[field]:
                continue
            lines.append(f"{control.name} {word} range {params[field]}: no parameter")
    for name, reason in (
        ("pitch_bend_mode", "no parameter"),
        ("portamento_mode", "no parameter"),
        ("portamento_step", "the plugin's glissando is a switch of its own"),
    ):
        field = supplement_field(name)
        if params[name] == defaults[name]:
            continue
        lines.append(f"{field.label} {field.render(params[name])}: {reason}")
    return lines


def performance_register(bundle: Bundle, performance, target: Target) -> list[str]:
    """The performance data no target models: what the host can carry, and what nothing can.

    The pan is named when the performance selects one of the three separate-output
    modes — mode 0 is `mix`, where the two voices go to the same output and there is
    nothing to model.  The initialisation performance is `on-on`, so a pan of the
    layer is the normal case and not a programmed choice: it is called a loss anyway,
    because no target has an output to route.
    """
    lines = []
    if report.pan_is_active(performance):
        pan = f"pan {dx7.PAN_MODES[performance.pan_mode]}"
        if performance.pan_control_range:
            pan += (
                f", control range {performance.pan_control_range} "
                f"({dx7.PAN_ASSIGN[performance.pan_control_assign]})"
            )
        lines.append(f"{pan}: {target.pan_reason}")
        if report.pan_eg_moves(performance):
            lines.append("the pan envelope: an automation curve, if the host has one")
    if performance.total_volume != 99:
        lines.append(
            f"total volume {performance.total_volume} (99 is full): no one parameter for "
            "the performance level"
        )
    playing = 3 if performance.layer_mode else 1
    assign = dx7.FOOT_SWITCH_ASSIGN[performance.foot_switch_assign]
    if assign in ("key hold", "soft") and performance.foot_switch & playing:
        lines.append(f"foot switch {assign}: no parameter")
    if performance.eg_forced_damping:
        lines.append("EG forced damping on: no parameter")
    return lines


def host_lines(performance, noun: str = "instance", labels: tuple[str, str] = ("1", "2")) -> list[str]:
    """What the host itself carries: the layer, the keyboard, the transposition.

    ``noun`` is what this target calls one side of a performance — an *instance* when it
    is a program per voice, a *layer* when one program holds both — and ``labels`` are the
    words its own interface puts on the two, A and B or 1 and 2.
    """
    first, second = labels
    if performance.layer_mode == 0:
        return [f"single: one {noun}, voice A across the keyboard"]
    if performance.layer_mode == 1:
        return [
            f"dual: {plural(2, noun)} on every key, {performance.dual_detune} units apart "
            "in pitch so they beat" if performance.dual_detune else
            f"dual: {plural(2, noun)} on every key"
        ]
    return [
        f"split at {dx7.note_name(performance.split_point)}: {noun} {first} below it, "
        f"{noun} {second} from there up"
    ]


def render(
    bundle: Bundle, performance, target: Target, quiet: bool = False,
    width: int = REPORT_WIDTH,
) -> list[str]:
    """The recipe of one performance, in the shape the target has."""
    layers = []
    missing = []
    for label, slot in zip("AB", performance.voice_slots):
        voice = bundle.voice_at(slot)
        if voice is None:
            missing.append(f"missing required voice {label} (slot {slot})")
        else:
            layers.append(voice)
    if missing:
        identity = (
            f"performance at position {performance.position}" if performance.standalone
            else f"performance {performance.slot}"
        )
        raise SourceError(f"{identity}: {'; '.join(missing)}; no recipe was produced")
    unknown = [
        label for label, voice in zip("AB", layers)
        if supplement_of(bundle, voice) is None
    ]
    if unknown and quiet:
        raise SourceError(
            f"supplement absent for voice {' + '.join(unknown)}: controller rows "
            "cannot be reconstructed; use the full recipe to see only known settings"
        )
    lines = (
        _layers_sheet(bundle, performance, target, layers, quiet, width)
        if target.mode == "layer"
        else _instances_sheet(bundle, performance, target, layers, quiet, width)
    )
    if unknown:
        lines[2:2] = [_wrapped(
            "status", "Incomplete recipe: supplement absent for voice "
            + " + ".join(unknown) + ". Only known settings are shown; "
            "no factory values are substituted.", width,
        ), ""]
    return lines


def _head(
    performance, target: Target, width: int, instances: str, voices: str,
    noun: str = "instance", labels: tuple[str, str] = ("1", "2"),
) -> list[str]:
    """The four lines every sheet opens with: what it is, and who holds what."""
    lines = [
        f"RECIPE · {target.label} · PERFORMANCE {performance.slot} · {performance.name}",
        "",
        _wrapped("layer", host_lines(performance, noun, labels)[0], width),
        _wrapped("host", f"{instances}: {target.host[performance.layer_mode]}", width),
        _wrapped("layers" if noun == "layer" else "voices", voices, width),
    ]
    if performance.layer_mode == 2 and performance.dual_detune:
        lines.append(_wrapped(
            "detune",
            f"dual detune {performance.dual_detune} is stored: the manual disagrees on "
            "whether it sounds in a split",
            width,
        ))
    return lines


def _closing(
    bundle: Bundle, performance, target: Target, layers: list, labels: str, width: int,
) -> list[str]:
    """The register of what nothing models, and the count of it."""
    not_modelled: list[str] = []
    for label, voice in zip(labels, layers):
        for line in register(bundle, performance, voice, target):
            not_modelled.append(f"voice {label}  {line}")
        supplement = bundle.supplement_for(voice)
        if supplement is not None:
            fields = {field.name: field for field in dx7.AMEM_FIELDS}
            for name, value, (low, high) in dx7.out_of_range(supplement, "supplement"):
                not_modelled.append(
                    f"voice {label}  {fields[name].label} {value}: outside the documented "
                    f"{low}-{high}; the target setting may not accept it"
                )
    for line in performance_register(bundle, performance, target):
        not_modelled.append("layer    " + line)
    lines: list[str] = []
    slider_rows = report.slider_transfer_rows(performance)
    if slider_rows:
        lines.append("")
        for label, detail in slider_rows:
            lines.append(_wrapped(label, detail, width))
    if performance.microtuning_active:
        summary = report.tuning_summary(
            performance, in_file=bundle.has_micro_tuning(performance.microtuning_table),
        )
        lines += ["", _wrapped(
            "tuning", f"{summary}. The voice export does not carry micro-tuning data. "
            f"Recreating it for this target has not been verified. {target.tuning}", width,
        )]
    if not_modelled:
        lines.append("")
        lines.append("not modelled by the target")
        for line in not_modelled:
            lines.extend(_hanging(line, width))
    counts = [
        plural(len(register(bundle, performance, voice, target)), "setting")
        + f" of voice {label}"
        for label, voice in zip(labels, layers)
        if supplement_of(bundle, voice) is not None
    ]
    for label, voice in zip(labels, layers):
        if supplement_of(bundle, voice) is None:
            lines.append(_wrapped(
                "unknown", f"Losses for voice {label} are unknown: supplement absent.", width,
            ))
    counts.append(
        plural(len(performance_register(bundle, performance, target)), "setting")
        + " of the layer"
    )
    lines.append("")
    lines.append(_wrapped("loss", "no parameter for " + ", ".join(counts), width))
    if target.caveats:
        lines.append("")
        for caveat in target.caveats:
            lines.append(_wrapped("note", caveat, width))
    return lines


def _instances_sheet(
    bundle: Bundle, performance, target: Target, layers: list, quiet: bool, width: int,
) -> list[str]:
    """One instance per voice: the sheet of a target that is an instrument each."""
    rows = [(index, setting) for index, voice in enumerate(layers, start=1)
            for setting in settings(bundle, voice, target)]
    if quiet:
        return [
            f"instance {index}  {setting.control.name:<18} "
            f"{setting.control.parameter} {setting.depth:>2}  "
            f"{','.join(setting.switches) or '-'}  {setting.control.wire}"
            for index, setting in rows
        ]

    named = " · ".join(
        f"voice {label} {voice.global_slot or voice.slot_label} {voice.name}"
        for label, voice in zip("AB", layers)
    )
    instances = plural(len(layers), "instance")
    if len(layers) > 1:
        instances += ", a channel each"
    lines = _head(
        performance, target, width, instances,
        named + ".  Each instance loads the DX7 voice `convert` writes for it",
    )
    if performance.layer_mode and performance.volume_balance != 50:
        lines.append(_wrapped(
            "balance",
            f"volume balance {performance.volume_balance - 50:+d}: set it between the "
            "two instances in the host",
            width,
        ))
    # the label column is as wide as the longest control of this target, so the
    # wire — `channel pressure` is the long one — cannot push the numbers aside
    label_width = max(len(f"{control.name} ({control.wire})") for control in target.controls)

    def instance_row(label: str, detail: str, setting: str) -> list[str]:
        # the table writes 25 columns between the label and the instance; when the
        # parameter names make the row longer than the sheet, the setting goes on
        # its own line, indented under the label
        gap = max(25 - len(detail), 1)
        line = f"  {label:<{label_width}} {detail}{'':<{gap}} {setting}"
        if len(line) <= width:
            return [line]
        return [f"  {label:<{label_width}} {detail}", f"      {setting}"]

    for index, voice in enumerate(layers, start=1):
        lines.append("")
        lines.append(f"instance {index} · {voice.global_slot or voice.slot_label} {voice.name}")
        shift = (performance.note_shift_a if index == 1 else performance.note_shift_b) - 24
        if shift:
            lines.extend(instance_row(
                "note shift", f"{shift:+d} semitones",
                "add it in the host or to the voice's transpose",
            ))
        if supplement_of(bundle, voice) is None:
            lines.append(_wrapped(
                "unknown", "Controller ranges, pitch bend, portamento and voice mode "
                "cannot be read: supplement absent.", width,
            ))
            continue
        lines.append(
            f"  {'control':<{label_width}} {'pitch':>5}  {'amp':>5}  {'EG bias':>7}   instance"
        )
        for setting in settings(bundle, voice, target):
            values = [setting.values.get(field) for field, _ in setting.control.destinations]
            cells = "  ".join(f"{'—' if value is None else value:>5}" for value in values[:2])
            third = values[2] if len(values) > 2 else None
            label = f"{setting.control.name} ({setting.control.wire})"
            lines.append(
                f"  {label:<{label_width}} {cells}  "
                f"{'—' if third is None else f'{third:>7}'}   {setting.instance()}"
            )
        params = supplement_of(bundle, voice)
        up, down, step = target.bend
        lines.extend(instance_row(
            "pitch bend",
            f"range {params['pitch_bend_range']}, step {params['pitch_bend_step']}",
            f"{up} {params['pitch_bend_range']} · {down} {params['pitch_bend_range']} · "
            f"{step} {params['pitch_bend_step']}",
        ))
        lines.extend(instance_row(
            "portamento",
            f"time {params['portamento_time']}",
            f"{target.portamento} {params['portamento_time']}",
        ))
    return lines + _closing(bundle, performance, target, layers, "AB", width)


def _layer_rows(performance, bundle: Bundle, voice, label: str) -> list[tuple[str, str]]:
    """The settings of one layer of a two-layer instrument: *(what, the plugin's setting)*."""
    params = supplement_of(bundle, voice)
    shift = performance.note_shift_a if label == "A" else performance.note_shift_b
    if performance.layer_mode == 2:
        key_range = (
            f"C-1 to {dx7.note_name(performance.split_point - 1)}"
            if label == "A"
            else f"{dx7.note_name(performance.split_point)} to G8"
        )
    else:
        key_range = "every key"
    mask = 1 if label == "A" else 2
    on = bool(performance.layer_mode) or label == "A"
    return [
        ("patch", f"Patch {label} {'on' if on else 'off'}"
                  + ("" if performance.layer_mode else " · the only layer in single")),
        ("key range", f"Lo/Hi Key {key_range}"),
        ("transpose", f"Transpose {shift - 24:+d}"),
        *([
            ("pitch bend",
             f"Pitch Bend Range {params['pitch_bend_range']} · "
             f"Pitch Bend Step {params['pitch_bend_step']}"),
            ("portamento", f"Portamento Time {params['portamento_time']}"),
            ("voice mode", "Monophonic " + ("on" if params["poly_mode"] else "off")),
        ] if params is not None else []),
        ("sustain pedal",
         f"Sustain Pedal {'on' if performance.sustain_foot_switch & mask else 'off'}"),
    ]


def _layers_sheet(
    bundle: Bundle, performance, target: Target, layers: list, quiet: bool, width: int,
) -> list[str]:
    """One instrument with two layers: the sheet of a plugin that holds both voices."""
    labels = "AB"[: len(layers)]
    if quiet:
        rows = []
        for label, voice in zip(labels, layers):
            params = supplement_of(bundle, voice)
            for control in target.controls:
                for field, word in control.destinations:
                    if not params[field]:
                        continue
                    destination = target.destinations[word].format(layer=label)
                    rows.append(
                        f"layer {label}  {control.name:<18} {control.wire:<16} "
                        f"{destination:<26} {params[field]:>2}"
                    )
        return rows

    named = " · ".join(
        f"layer {label} {voice.global_slot or voice.slot_label} {voice.name}"
        for label, voice in zip(labels, layers)
    )
    lines = _head(
        performance, target, width, plural(1, "instrument"),
        named + ".  Each layer loads the DX7 bank `convert` writes, into its own A or B "
        "bank of 32 patches",
        noun="layer",
        labels=("A", "B"),
    )
    if performance.layer_mode == 1:
        lines.append(_wrapped(
            "detune", f"A/B Detune {performance.dual_detune}", width
        ))
    lines.append(_wrapped(
        "balance",
        f"volume balance {performance.volume_balance - 50:+d}: the DX7II has one control "
        "here and the plugin has one `Volume` per layer",
        width,
    ))

    label_width = max(
        max(len(row[0]) for row in _layer_rows(performance, bundle, layers[0], labels[0])),
        max(len(f"{control.name} ({control.wire})") for control in target.controls),
    )
    for label, voice in zip(labels, layers):
        lines.append("")
        lines.append(f"layer {label} · {voice.global_slot or voice.slot_label} {voice.name}")
        for name, setting in _layer_rows(performance, bundle, voice, label):
            lines.append(f"  {name:<{label_width}} {setting}")
        if supplement_of(bundle, voice) is None:
            lines.append(_wrapped(
                "unknown", "Controller ranges, pitch bend, portamento and voice mode "
                "cannot be read: supplement absent.", width,
            ))
            continue
        lines.append("")
        lines.append(
            f"  {'matrix':<{label_width}} {'destination':<26} {'range':>5}"
        )
        params = supplement_of(bundle, voice)
        silent = []
        for control in target.controls:
            first = True
            for field, word in control.destinations:
                if not params[field]:
                    continue
                source = f"{control.name} ({control.wire})" if first else ""
                first = False
                destination = target.destinations[word].format(layer=label)
                lines.append(
                    f"  {source:<{label_width}} {destination:<26} {params[field]:>5}"
                )
            if first:
                silent.append(f"{control.name} ({control.wire})")
        if silent:
            lines.extend(_hanging(
                "nothing set, so no row: " + ", ".join(silent), width,
                indent="  " + " " * (label_width + 1),
            ))
    return lines + _closing(bundle, performance, target, layers, labels, width)


def _wrapped(label: str, text: str, width: int) -> str:
    """A label and a paragraph that wraps under it, the columns of the sheet kept."""
    return "\n".join(
        textwrap.wrap(
            text,
            width,
            initial_indent=f"{label:<{LABEL}} ",
            subsequent_indent=" " * (LABEL + 1),
        )
    )


def _hanging(text: str, width: int, indent: str = "  ") -> list[str]:
    """A register line under its label: the first line says the label, the rest align."""
    return textwrap.wrap(
        text, width, initial_indent=indent, subsequent_indent=indent + "  "
    )
