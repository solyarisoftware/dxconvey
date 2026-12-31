"""A musician-facing assessment of what a DX7 voice file can carry."""

from __future__ import annotations

import textwrap

from . import dx7
from .convert import convert_voice
from .report import VOICE_WIDTH, carries_supplements


def _paragraph(text: str, indent: int = 0) -> list[str]:
    pad = " " * indent
    return textwrap.wrap(
        text, width=VOICE_WIDTH, initial_indent=pad, subsequent_indent=pad,
        break_long_words=False, break_on_hyphens=False,
    )


_CONTROLLER_SUBJECTS = {
    "mod wheel": "The wheel", "after touch": "Key pressure",
    "breath controller": "Breath input", "foot controller 1": "The first pedal",
    "foot controller 2": "The second pedal", "MIDI in controller": "MIDI controller input",
}
_DESTINATIONS = {
    "pitch mod range": "pitch modulation", "amplitude mod range": "amplitude modulation",
    "EG bias range": "EG bias", "volume range": "volume", "pitch bias range": "pitch bias",
}
_GROUP_EXPLANATIONS = {
    "key scaling": "Selects fractional keyboard level scaling.",
    "pitch": "Sets random pitch variation.",
    "voice mode": "Sets whether notes overlap or play one at a time.",
    "unison": "Sets unison layering and detune.",
    "pitch bend": "Sets how the pitch bend control moves the pitch.",
    "portamento": "Sets how notes glide from one pitch to another.",
    "foot controller 1": "Sets the first pedal's controller assignment and response.",
}


def _lost_group(group: str, items: list[tuple]) -> list[str]:
    lines = ["  " + group]
    if group == "LFO":
        mode = items[0][0].render(items[0][1])
        if mode == "multi":
            return lines + _paragraph(
                "The DX7II uses a separate LFO for each note (multi mode).", 4
            ) + _paragraph(
                "The DX7 uses one shared LFO: notes follow the same modulation cycle.", 4
            )
        return lines + _paragraph(f"The DX7II uses LFO mode {mode}.", 4)
    if group == "pitch bend" and len(items) == 1 and items[0][0].name == "pitch_bend_mode":
        return lines + _paragraph(f"The DX7II uses pitch bend mode {items[0][0].render(items[0][1])}.", 4)
    if group in _CONTROLLER_SUBJECTS and all(field.short in _DESTINATIONS for field, *_ in items):
        active = [_DESTINATIONS[field.short] for field, value, _ in items if value]
        if active:
            destinations = active[0] if len(active) == 1 else ", ".join(active[:-1]) + " and " + active[-1]
            explanation = f"{_CONTROLLER_SUBJECTS[group]} controls {destinations}"
            if active == ["EG bias"]:
                explanation += ", changing envelope levels"
            lines.extend(_paragraph(explanation + ".", 4))
        else:
            lines.extend(_paragraph("These controller response ranges are set to zero.", 4))
        labels = [_DESTINATIONS[field.short] + " range" for field, *_ in items]
        width = max(map(len, labels))
        lines.extend(
            f"    {label:<{width}}  {field.render(value):>2}"
            for label, (field, value, _) in zip(labels, items)
        )
        return lines
    if group == "pitch EG":
        for field, value, _ in items:
            if field.name == "pitch_eg_by_velocity":
                explanation = (
                    "How hard you play changes the pitch envelope."
                    if value else "The pitch envelope does not follow how hard you play."
                )
            elif field.name == "pitch_eg_rate_scaling_depth":
                explanation = (
                    "The pitch envelope runs faster on higher notes."
                    if value else "Keyboard rate scaling does not speed up the pitch envelope."
                )
            else:
                raise ValueError(f"unknown nonportable pitch EG field: {field.name}")
            lines.extend(_paragraph(explanation, 4))
    else:
        lines.extend(_paragraph(_GROUP_EXPLANATIONS[group], 4))
    for field, value, _ in items:
        lines.extend(_paragraph(f"{field.short}: {field.render(value)}.", 4))
    return lines


def _by_hand(supplement, items: list[tuple]) -> list[str]:
    """What the DX7's own panel can restore: the source setting, then what to set.

    A DX7 has one range per controller and three assignment switches, so unlike
    amounts per destination collapse to the largest one, and the line says so.
    """
    settings = {item.number: item.value for item in dx7.function_parameters(supplement)}
    ranges = {label: (number, fields) for number, label, fields in dx7.FUNCTION_CONTROLLERS}
    groups: dict[str, list[tuple]] = {}
    for item in items:
        groups.setdefault(item[0].group, []).append(item)
    lines: list[str] = []
    for index, (group, members) in enumerate(groups.items()):
        if index:
            lines.append("")
        lines.extend(_lost_group(group, members))
        if group not in ranges:
            continue
        number, fields = ranges[group]
        targets = [
            dx7.CONTROLLER_DESTINATIONS[bit] for bit in range(3)
            if settings[number + 1] & (1 << bit)
        ]
        text = f"On the DX7: range {settings[number]} · " + (
            ", ".join(targets) or "nothing assigned")
        if len({supplement.params[field] for field in fields} - {0}) > 1:
            text += " (one range for all of them)"
        lines.extend(_paragraph(text + ".", 4))
    return lines


def read_range(supplement) -> list[tuple]:
    """The source fields outside their documented range, with the field itself."""
    fields = {field.name: field for field in dx7.AMEM_FIELDS}
    return [
        (fields[name], value, (low, high))
        for name, value, (low, high) in dx7.out_of_range(supplement, "supplement")
    ]


def render_voice_portability(bundle, voice, *, quiet: bool = False) -> str:
    """Assess stored voice data, not a converted file or an observed sound.

    The converter supplies actual target values with its default PEG mapping;
    the shared supplement verdict remains the same as in the voice list.
    """
    supplement = bundle.supplement_for(voice)
    missing = supplement is None and carries_supplements(bundle)
    level = "?" if missing else supplement.portability().level if supplement else "exact"
    converted = convert_voice(voice, supplement)[0]
    if quiet:
        return f"{voice.slot_label:>4} {voice.name:10} {level}"
    lines = [dx7.voice_heading(voice),
             "DX7II → DX7 voice file" if supplement or missing else "128-byte voice data → DX7 voice file",
             "", f"portability {level}"]
    if level == "close":
        lines.extend(_paragraph("No settings are excluded, but values are adapted to the DX7.", 2))
    if missing:
        return "\n".join(lines + [""] + _paragraph(
            "This file carries DX7II supplements, but none is linked to this voice. "
            "Controller settings and other DX7II differences are unknown."
        ))
    if supplement is None:
        return "\n".join(lines + ["", "unchanged"] + _paragraph(
            "The stored DX7 voice data can be kept as it is. No DX7II supplement "
            "is present; only those 128 bytes are assessed.", 2
        ))
    changed = supplement.changed()
    sections: dict[str, list[str]] = {"unchanged": [], "changed": []}
    effective_ams = dx7.ams_of(voice, supplement)
    for heading in sections:
        operators = [int(field.name.removeprefix("ams_op")) for field, *_ in changed
                     if field.group == "AMS"]
        entries = []
        for op in sorted(operators):
            before = effective_ams[op]
            after = converted[(6 - op) * 17 + 13] & 3
            if (before == after) == (heading == "unchanged"):
                entries.append(f"OP{op}: {before}" if before == after else f"OP{op}: {before} → {after}")
        if entries:
            sections[heading].extend(["  amplitude modulation sensitivity (AMS)", *_paragraph(
                "How strongly each operator responds to LFO amplitude modulation.", 4
            ), *_paragraph(" · ".join(entries), 4), *_paragraph(
                "These settings already fit the DX7's range; no change is needed."
                if heading == "unchanged" else
                "The DX7 has fewer sensitivity settings; these values map to its maximum of 3.", 4
            )])
    if any(field.name == "pitch_eg_range" for field, *_ in changed):
        before, after = tuple(voice.raw[106:110]), tuple(converted[106:110])
        heading = "unchanged" if before == after else "changed"
        if sections[heading]:
            sections[heading].append("")
        sections[heading].extend(["  pitch envelope", *_paragraph(
            "The DX7II pitch EG range is represented by rescaling the four pitch "
            "levels for the DX7's fixed range (default proportional mapping).", 4
        )])
        if len(set(before)) == 1 and before[0] != 50 and after == (50,) * 4:
            sections[heading].extend(_paragraph(
                "The four equal levels set a constant pitch offset, not a rise or fall. "
                "Conversion brings them all to 50 (neutral), so this offset is lost "
                "when the values are quantized to whole steps.", 4
            ))
        sections[heading].extend(_paragraph(f"Levels: {before} → {after}.", 4))
    for heading, body in sections.items():
        if body:
            lines.extend(["", heading, *body])
    lost: dict[str, list[tuple]] = {}
    by_hand: list[tuple] = []
    for item in changed:
        if item[0].name in dx7.FUNCTION_SETTING_FIELDS:
            by_hand.append(item)
        elif item[0].name not in dx7.REMAPPED_FIELDS:
            lost.setdefault(item[0].group, []).append(item)
    if by_hand:
        lines.extend(["", "set by hand on the DX7 (one setting for all voices)",
                      *_by_hand(supplement, by_hand)])
    if lost:
        lines.extend(["", "no DX7 equivalent"])
        for index, (group, items) in enumerate(lost.items()):
            if index:
                lines.append("")
            lines.extend(_lost_group(group, items))
    if by_hand or lost:
        lines.extend(["", *_paragraph(
            "Loading the converted voice alone will not restore these settings "
            "or controller responses. The values above are parameter settings, "
            "not measured changes in volume or pitch."
        )])
    elif not changed:
        lines.extend(["", "unchanged", *_paragraph("No DX7II-only voice settings are set.", 2)])
    outside = read_range(supplement)
    if outside:
        lines.extend(["", "outside the documented range"])
        for field, value, (low, high) in outside:
            lines.extend(_paragraph(
                f"{field.label}: {value}, where the DX7II documents {low}-{high}. "
                "The value is reported unchanged; it is not clipped, and this is not "
                "a reading of what the instrument does with it.", 4,
            ))
    return "\n".join(lines)
