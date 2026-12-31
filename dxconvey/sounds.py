"""The frozen classifier and its measurement: families, tags and agreement.

The ``--describe`` narrative is no longer here: it lives in :mod:`taxonomy` and
uses ``render()`` from this module for the layout.  What remains is the vocabulary
of the first model — the families, the tags and ``agreement()``, which measures
them against the names of the factory banks — kept so that the measurement can be
repeated.
"""
from __future__ import annotations

import math
import textwrap

from . import algorithms, dx7

#: the width of a sheet: the description wraps like everything else
WIDTH = 76

#: label column of a sheet, so that the description lines up with the rest
LABEL = 11

# --------------------------------------------------------------------------
# Thresholds are stated in the text next to the value they judge. They are
# heuristic choices, not calibrated acoustic boundaries.
# --------------------------------------------------------------------------

#: a rate this low is "slow": the lower fifth of 0-99, where the DX7 manual puts
#: "the longest (slowest) RATE" — the same threshold `report.SLOW_RELEASE` uses
SLOW_RATE = 20
#: a rate this high is "instant"
FAST_RATE = 60
#: an attack below this is slow (a swell, not a strike): one law for the two models,
#: because the measure is the same one — the smallest R1 of the carriers that sound.
#: `taxonomy_data.ATTACK_SLOW` is this number, and the behaviour sheet prints it
#: (one word, one threshold)
SLOW_ATTACK = 35
#: a carrier that holds at least this level keeps sounding while the key is down
HOLDS = 45
#: a release this low leaves a long tail
LONG_RELEASE = 30
#: a modulator level this high is "bright", this low is "mellow"
BRIGHT_LEVEL = 75
MELLOW_LEVEL = 35
#: below this feedback amount the loop is barely audible (0-7, the voice's byte)
FEEDBACK_STRONG = 3
#: A fixed-frequency operator below this is not heard as a pitch, so it works as a
#: slow modulator.  The frequency itself is no longer a guess: `dx7.fixed_frequency`
#: computes it from the coarse and fine bytes (the MSFA/Dexed formula, whose two
#: ends — 1 Hz and 9,772 Hz — are what the DX7 Operating Manual publishes).  The
#: manual agrees on the use: *"You can create a chorusing effect by putting the
#: carrier in fixed-frequency mode below 3Hz"*.
FIXED_AUDIBLE_HZ = 20
#: an operator detune of at least 2 is a real detune (the neutral value is 7)
DETUNE_HEARABLE = 2
#: a carrier at or below this ratio sounds at least a sixth below the key; this
#: is a byte-level hint, not a musical role such as bass.
LOW_REGISTER_RATIO = 0.6
#: a ratio further than this from a whole multiple is a different partial (a bell)
#: rather than the same one out of tune (a piano, a beating pair)
INHARMONIC_CENTS = 50


#: the frequency ratio of one operator, one function for the whole package:
#: the coarse **and** the fine, multiplied — see `dx7.operator_ratio`
ratio = dx7.operator_ratio


def cents_off(value: float) -> float:
    """How far a ratio is from the nearest half multiple, in cents."""
    target = max(0.5, round(value * 2) / 2)
    return 1200 * math.log2(value / target)


def is_harmonic(block: dict) -> bool:
    """Is the operator on a multiple of the fundamental (0.5, 1, 2, …)?"""
    return abs(cents_off(ratio(block))) < 1e-6


def audible(voice) -> list[tuple[int, dict]]:
    """The operators that sound, as ``(op number, block)``.

    An operator at output level 0 modulates nothing with nothing, so it is out.
    ``voice.operators[0]`` is OP6: the blocks are stored in reverse order.
    """
    return [
        (6 - index, block)
        for index, block in enumerate(voice.operators)
        if block["output_level"] > 0
    ]


def features(voice, alg) -> dict:
    """Everything the classification looks at, all of it read from the bytes."""
    playing = audible(voice)
    carriers = [(op, block) for op, block in playing if op in alg.carriers]
    modulators = [(op, block) for op, block in playing if op not in alg.carriers]
    attack = [block["eg_rate_1"] for _, block in carriers]
    sustain = [block["eg_level_3"] for _, block in carriers]
    release = [block["eg_rate_4"] for _, block in carriers]
    # the rate at which a carrier falls to zero: what tells a piano from a drum
    decay = [
        min(block["eg_rate_2"], block["eg_rate_3"])
        for _, block in carriers
        if block["eg_level_3"] == 0
    ]
    harmonic, inharmonic, fixed = [], [], []
    for op, block in playing:
        if block["osc_mode"]:
            fixed.append(op)
        elif is_harmonic(block):
            harmonic.append(op)
        else:
            inharmonic.append(op)
    ratios = [
        ratio(block) for _, block in carriers if not block["osc_mode"]
    ]
    fixed_hz = {
        op: dx7.fixed_frequency(block["osc_freq_coarse"], block["osc_freq_fine"])
        for op, block in playing
        if block["osc_mode"]
    }
    levels = [block["output_level"] for _, block in modulators]
    return {
        "carriers": [op for op, _ in carriers],
        "modulators": [op for op, _ in modulators],
        "attack_slow": bool(attack) and min(attack) < SLOW_ATTACK,
        "attack_fast": bool(attack) and min(attack) >= FAST_RATE,
        "holds": bool(sustain) and max(sustain) >= HOLDS,
        "one_shot": bool(sustain) and max(sustain) == 0,
        "release_slow": bool(release) and min(release) <= LONG_RELEASE,
        "decay_instant": bool(decay) and all(rate >= FAST_RATE for rate in decay),
        "rings": bool(decay) and any(rate < FAST_RATE for rate in decay),
        "harmonic": harmonic,
        "inharmonic": inharmonic,
        "inharmonic_carriers": [op for op in inharmonic if op in alg.carriers],
        # a few cents off is a pair out of tune (it beats); hundreds of cents is
        # another partial altogether (a bell)
        "detuned_carriers": [
            op
            for op, block in carriers
            if op in inharmonic and abs(cents_off(ratio(block))) < INHARMONIC_CENTS
        ],
        "fixed_any": fixed,
        "fixed_sub": [
            op for op, hz in fixed_hz.items() if hz < FIXED_AUDIBLE_HZ
        ],
        "fixed_audible": [
            op for op, hz in fixed_hz.items() if hz >= FIXED_AUDIBLE_HZ
        ],
        "carriers_fixed": [op for op, block in carriers if block["osc_mode"]],
        "modulators_fixed": [op for op, block in modulators if block["osc_mode"]],
        # in fixed mode the frequency does not follow the key: a number of Hz
        # computed from coarse and fine (only coarse & 3 matters)
        "fixed_hz": fixed_hz,
        "feedback": voice.feedback,
        "feedback_at": alg.feedback.source if alg.feedback else None,
        "self_feedback": bool(alg.feedback and alg.feedback.is_self),
        "detuned": [
            op
            for op, block in playing
            if not block["osc_mode"]
            and abs(block["osc_detune"] - 7) >= DETUNE_HEARABLE
        ],
        "bright": bool(levels) and max(levels) >= BRIGHT_LEVEL,
        "mellow": bool(levels) and max(levels) <= MELLOW_LEVEL,
        "lfo_pitch": bool(voice.lfo_pitch_mod_depth and voice.pitch_mod_sensitivity),
        "lfo_amp": bool(voice.lfo_amp_mod_depth),
        "lfo_fast": voice.lfo_speed >= 55,
        "lfo_slow": voice.lfo_speed <= 20,
        "lfo_speed": voice.lfo_speed,
        "lfo_wave": voice.lfo_waveform,
        "random_lfo": voice.lfo_waveform == "sample&hold",
        "pitch_move": any(level != 50 for level in voice.pitch_eg_levels),
        "vel_carrier": any(block["key_vel_sensitivity"] for _, block in carriers),
        "vel_modulator": any(
            block["key_vel_sensitivity"] for _, block in modulators
        ),
        "rate_scaling": any(block["osc_rate_scaling"] for _, block in playing),
        "additive": not alg.modulations,
        "layered": len(
            {(block["eg_rate_1"], block["eg_level_3"]) for _, block in carriers}
        ) > 1,
        "modulator_closes": bool(modulators)
        and bool(sustain)
        and min(block["eg_level_3"] for _, block in modulators) < max(sustain),
        # a carrier at 0.50 speaks an octave below the key: a bass register
        "low_register": bool(ratios) and max(ratios) <= LOW_REGISTER_RATIO,
    }


def family(f: dict) -> tuple[str, str]:
    """The kind of sound, with the evidence that decided it.

    The order matters and was tuned against the 640 named voices: the families
    with a strong proof first (additive, bells, percussion, plucked), then those
    that differ by *how the note starts and dies*, and the textures last.
    """
    if f["additive"]:
        if f["holds"] and f["attack_fast"]:
            return (
                "drawbar/organ",
                "six carriers, nothing modulating anything, held at full level: "
                "additive sines, an organ registration",
            )
        return (
            "additive stack",
            "nothing modulates anything: the note is a sum of sines and lives on "
            "its envelopes alone",
        )
    struck_bell = (
        len(f["inharmonic_carriers"]) > len(f["detuned_carriers"])
        or (f["carriers_fixed"] and f["harmonic"])
    )
    if struck_bell and (f["rings"] or f["release_slow"]) and not f["attack_slow"]:
        return (
            "mallet / bell",
            "the carriers themselves are not whole multiples of the fundamental "
            "(or do not follow the key) and the note rings on after the strike: a "
            "struck bar, a bell, a chime",
        )
    if f["carriers_fixed"] and f["decay_instant"]:
        return (
            "percussion / noise hit",
            "a carrier that does not follow the key and dies at once: a hit, not "
            "a note",
        )
    if f["one_shot"] and f["decay_instant"]:
        return (
            "percussive",
            "instant attack and instant decay, no sustain: a drum-like hit or a "
            "percussive attack layer",
        )
    if f["carriers_fixed"] and not f["inharmonic"]:
        return (
            "percussion / noise",
            "a carrier at a fixed frequency ("
            + _hz(f["fixed_hz"][f["carriers_fixed"][0]])
            + "): pitchless sound, metal or noise",
        )
    if f["one_shot"]:
        if f["attack_slow"]:
            return (
                "swell",
                "a slow attack that then decays to silence while the key is still "
                "held: the note breathes in and dies away, which is not how any "
                "plucked or struck instrument behaves",
            )
        if f["rings"] or f["release_slow"]:
            if f["inharmonic"]:
                return (
                    "metallic pluck",
                    "inharmonic partials that ring on after the strike: struck "
                    "metal, clavi, gong attack",
                )
            return (
                "plucked / piano",
                "harmonic ratios, decay to silence, a note that rings: the "
                "envelope of a struck or plucked string",
            )
        return ("percussive", "harmonic ratios, instant decay: a drum-like hit")
    if f["attack_slow"]:
        if f["release_slow"] and (f["layered"] or f["detuned"] or f["lfo_amp"]):
            return (
                "ambient texture",
                "slow swell, held body, long tail and internal movement: a "
                "texture, not an imitation of an instrument",
            )
        return (
            "strings/winds",
            "slow swell into a held body: a bowed or breathed sustain",
        )
    if f["attack_fast"] and f["feedback"] and f["vel_modulator"]:
        return (
            "brass",
            f"a feedback loop (OP{f['feedback_at']}, amount {f['feedback']} of 7), a "
            "fast attack and a modulator that follows the velocity: the spectrum "
            "opens as you play harder",
        )
    # one family for bowed and blown instruments: for the bytes they are the same
    # thing (a held harmonic body with a vibrato and no feedback).  The *evidence*
    # still says which of the two it looks like, and `#pad`/`#wind` are the tags
    # that keep the difference for a reader.
    if f["lfo_pitch"] and not f["feedback"]:
        when = "fast" if f["lfo_fast"] else "slow"
        return (
            "strings/winds",
            f"a held body with a {when} pitched vibrato (LFO speed {f['lfo_speed']}) "
            "and no feedback: a solo wind or bowed instrument",
        )
    if f["holds"] and not f["attack_fast"] and (
        f["detuned"] or f["layered"] or f["lfo_pitch"]
    ):
        return (
            "strings/winds",
            "a body that fills in rather than strikes: a softer attack, detuned or "
            "layered operators, a held sustain — strings or a section, not a solo "
            "instrument",
        )
    if f["holds"] and f["attack_fast"] and f["harmonic"] and not f["detuned"]:
        return (
            "organ-like",
            "fast attack, held body, harmonic ratios, no movement: a registration "
            "more than an instrument",
        )
    if f["fixed_sub"]:
        ops = f["fixed_sub"]
        return (
            "moving texture",
            f"OP{', OP'.join(map(str, ops))} run at a fixed frequency below the "
            f"audible range ({_hz(min(f['fixed_hz'][op] for op in ops))}): slow "
            "modulators, so the timbre drifts instead of holding still",
        )
    if f["modulator_closes"]:
        return (
            "electric piano / plucked synth",
            "a bright attack that mellows while the key is held: the modulator's "
            "envelope carries the timbre",
        )
    return ("sustained synth", "held body with steady modulation: a synth tone")


#: what each family is called when it becomes a tag of imitation
IMITATION = {
    "drawbar/organ": "#organ",
    "additive stack": "#additive",
    "mallet / bell": "#bell",
    "percussion / noise hit": "#percussion",
    "percussion / noise": "#percussion",
    "percussive": "#percussion",
    "metallic pluck": "#pluck",
    "plucked / piano": "#pluck",
    "swell": "#swell",
    "ambient texture": "#texture",
    "brass": "#brass",
    "strings/winds": "#strings",
    "organ-like": "#organ",
    "moving texture": "#texture",
    "electric piano / plucked synth": "#epiano",
    "sustained synth": "#synth",
}

#: the order tags are shown in: what it is, then how it behaves
TAG_ORDER = (
    "#pad", "#ambient", "#swell", "#percussive", "#bass", "#bell", "#mallet",
    "#pluck", "#epiano", "#piano", "#organ", "#brass", "#wind", "#synth",
    "#percussion", "#metal", "#noise", "#additive", "#texture", "#sustained",
    "#harmonic", "#inharmonic", "#bright", "#mellow", "#detuned", "#feedback",
    "#vibrato", "#drift", "#tremolo", "#tremolo-slow", "#random", "#pitch-blip",
    "#touch-dynamics", "#layered",
)


def tags(f: dict, kind: str) -> list[str]:
    """The tags of a voice: one of imitation from the family, then the behaviour.

    Two families on purpose: the imitation ones (#brass, #bell, #organ) say what
    the sound resembles, the descriptive ones (#pad, #detuned, #bright) say how
    it behaves.  Every tag here is the consequence of a predicate over the bytes;
    when a tag has no predicate it does not exist (docs/tool/sound-description.md §3).
    """
    out = {IMITATION.get(kind)}
    # one family, two tags: a bowed section or a solo wind.  `#pad` is a tag of its
    # own (a held body that takes its time to arrive), not a family, and it can sit
    # next to either of them.
    if kind == "strings/winds" and f["lfo_pitch"] and not f["feedback"]:
        out.discard("#strings")
        out.add("#wind")
    if f["one_shot"] and not f["attack_slow"]:
        out.add("#percussive")
    if f["holds"] and f["attack_slow"]:
        out.add("#pad")
    if f["holds"]:
        out.add("#sustained")
    if f["low_register"]:
        out.add("#bass")
    if f["inharmonic"]:
        out.add("#inharmonic")
    if f["fixed_audible"] or (f["inharmonic"] and f["one_shot"]):
        out.add("#metal")
    if f["fixed_audible"]:
        out.add("#noise")
    if f["fixed_sub"]:
        out.add("#texture")
    if f["harmonic"] and not f["inharmonic"] and not f["fixed_any"]:
        out.add("#harmonic")
    if f["feedback"] >= FEEDBACK_STRONG:
        out.add("#feedback")
    if f["detuned"]:
        out.add("#detuned")
    if f["lfo_pitch"]:
        out.add("#vibrato" if f["lfo_fast"] else "#drift")
    if f["lfo_amp"]:
        out.add("#tremolo" if f["lfo_fast"] else "#tremolo-slow")
    if f["random_lfo"]:
        out.add("#random")
    if f["pitch_move"]:
        out.add("#pitch-blip")
    if f["vel_carrier"]:
        out.add("#touch-dynamics")
    if f["bright"]:
        out.add("#bright")
    if f["mellow"]:
        out.add("#mellow")
    if f["layered"]:
        out.add("#layered")
    if f["detuned"] and f["lfo_slow"] and f["layered"]:
        out.add("#ambient")
    return [tag for tag in TAG_ORDER if tag in out]


# --------------------------------------------------------------------------
# the words about the mechanics: each consequence carries the number that proves
# it, so that a reader can disagree with the adjective and check the byte
# --------------------------------------------------------------------------


#: The families a factory name implies, in priority order: a regular expression on
#: the name in upper case, and the family it names. Factory names provide the
#: labels used for the experimental regression measurement in ``tests/test_sounds.py``.
EXPECTED_FAMILIES = (
    (r"E\.? ?PIANO|E\.PF|EP-|E\.GRAND|HONKY|TOY PIANO|CLAV-E|TACK|COTTONBALL|VINTAGE EP|OLDIES", "epiano"),
    (r"^PIANO|^POP PIANO|^SOFT PIANO|^HARD TOUCH|PIANO LOW", "piano"),
    # The percussion objects come before the instrument words: a ``Bass Drum``
    # is not a bass, ``Claves`` is not a clav, ``Syn.Clap`` is not a synth, and
    # ``TaikoTom`` is not a koto.
    (r"DRUM|SNARE|^TOM|TOM\.|CONGA|BONGO|CLAVE|TIMBALE|BLOCK|CASTANET|CABASA|TAMBOURIN|TRIANGLE|CRASH|CRASHER|HI-HAT|COWBELL|AGOGO|SHAKER|MARACAS|TIMPANI|SLEIGHBELL|FLEXATONE|TABLA|TAIKO|GRANCASSA|SIDESTICK|STEEL DRUM|CLAP|GUIRO|QUIJADA|WINDCHIME|GAMELAN|SAMBA|ECHO TOMS|TAMB", "percussion"),
    (r"SYNORGAN|^E\.ORGAN|^P\.ORGAN|^ORGAN|PIPES|CHURCH", "organ"),
    (r"CLAV|HARPSICH|CEMBALO|SYN.CLAV|CEMBAL|CLAVI", "clav"),
    (r"GUITAR|GUIT|GT\.|BANJO|SITAR|KOTO|MANDLIN|MANDOLIN|THUMBPICK|BAKKET|ZIMBALON|UKLELE|CHALLANGO|SYAMISEN|FOLK|AC\.GUI|ELEC\.GUI|THIRD MAN", "plucked"),
    (r"HARP|CELESTA|MUSIC BOX|ZIMBOOR", "harp"),
    (r"MARIMBA|XYLOPHONE|XYLO|GLOCK|VIB\.|VIBE|VIBRAPHONE|MALLET|MALLT", "mallet"),
    (r"BELL|CHIME|CARILLON|GAMEL|CRYSTAL|GONG", "bell"),
    (r"STRINGS|STRING|STRG|VIOLIN|CELLO|CON\.BASS|PIZZICATO|BOW|ENSAMB|ORCHESTRA|ORCH -", "strings"),
    (r"BRASS|TRUMPET|TRUMP|TROMBONE|TBONE|TUBA|HORN|FLUGEL|MUTE\.TRP|BR-", "brass"),
    (r"SAX", "wind"),
    (r"FLUTE|PICCOLO|OBOE|CLARINET|BASSOON|PAN FLUTE|PANFLUTE|QUENA|RECORDER|SHAKUHACH|BAGPIPE|HARMONICA|HARMO\.|WHISTLE|OCARINA|WOOFLUTE|TOYFLUTE|BAMBOO", "wind"),
    (r"ACCORDION", "accordion"),
    (r"BASS", "bass"),
    (r"SYN-LEAD|SAW LEAD|REED LEAD|ATT\.LEAD|RESO\.LEAD|XYLO\.LEAD|BRASSLEAD|REFS|SYNBRASS|SYNORGAN|SYN\.|SYNTH", "synth"),
    (r"CHORUS|DIGI ?VOICE|HAH-VOICE|DIGIVOICE|ANA\.|BRA\.SWEEP|VOICE 1|BRASSTRING", "pad"),
    (r"NOIS|TRAIN|TAKE OFF|WATERDROP|BUBBLES|HELICOPTER|TYPEWRITER|HEART|AMBULANCE|POLICE|SIREN|SPACE|JUNGL|BIRD|INSECT|TALKING|SEA SIDE|EARTHQUAKE|SCRATCH|ROARING|COIL|WHAT|LAZY BEND|SPOON|MUKKURI|PITFALL|FLY-AWAY|BASEMENT|SLEDGE|CATCH IT|BAD TRIP|BIG BEN|STOPP|ENCORE|BLOW BRASS|GLASSHARP|SILENTBELL|SIDESTICK", "effect"),
)

#: Which of *our* families counts as a hit for each expected family.  It is a
#: declared, debatable table — the two vocabularies were built by different
#: people for different purposes — and it is part of the measurement, not a trick.
FAMILY_MATCHES = {
    "piano": {"plucked / piano", "electric piano / plucked synth"},
    "epiano": {"electric piano / plucked synth", "plucked / piano", "mallet / bell"},
    "organ": {"organ-like", "drawbar/organ", "additive stack", "moving texture"},
    "clav": {"plucked / piano", "metallic pluck", "electric piano / plucked synth"},
    "plucked": {"plucked / piano", "metallic pluck", "mallet / bell", "electric piano / plucked synth"},
    "harp": {"plucked / piano", "mallet / bell", "electric piano / plucked synth"},
    "mallet": {"mallet / bell", "percussive", "moving texture"},
    "bell": {"mallet / bell", "moving texture", "metallic pluck"},
    "strings": {"strings/winds", "moving texture", "ambient texture", "organ-like"},
    "brass": {"brass", "organ-like", "moving texture"},
    "wind": {"strings/winds", "organ-like", "moving texture", "brass"},
    "accordion": {"organ-like", "moving texture", "brass", "strings/winds"},
    "bass": {"electric piano / plucked synth", "organ-like", "brass", "moving texture"},
    "synth": {"sustained synth", "brass", "moving texture", "organ-like", "strings/winds"},
    "pad": {"strings/winds", "ambient texture", "moving texture", "organ-like"},
    "percussion": {"percussion / noise", "percussion / noise hit", "percussive", "mallet / bell"},
    "effect": {"percussion / noise", "percussion / noise hit", "percussive", "moving texture", "metallic pluck", "mallet / bell"},
}


def expected_family(name: str) -> str | None:
    """The family a factory name implies, or None when the name is invented."""
    import re

    upper = name.upper()
    for pattern, family in EXPECTED_FAMILIES:
        if re.search(pattern, upper):
            return family
    return None


def agreement(bundles) -> tuple[int, int, list[tuple]]:
    """Measure the rules against the names: (hits, measurable, disagreements).

    Every voice whose name implies a family is classified and compared; names
    that do not suggest a sound category are skipped because they provide no
    useful expectation.
    """
    hits = measurable = 0
    misses: list[tuple] = []
    for bundle in bundles:
        for voice in bundle.voices:
            want = expected_family(voice.name)
            if want is None:
                continue
            alg = algorithms.by_number(voice.algorithm + 1)
            f = features(voice, alg)
            got = family(f)[0]
            measurable += 1
            if got in FAMILY_MATCHES[want]:
                hits += 1
            else:
                misses.append(
                    (bundle.path.name, voice.name.strip(), want, got,
                     " ".join(tags(f, got)))
                )
    return hits, measurable, misses


def _speed(rate: int) -> str:
    slow, fast = SLOW_RATE, FAST_RATE
    if rate >= 90:
        return "instant"
    if rate >= fast:
        return "very fast"
    if rate >= 35:
        return "quick"
    if rate <= slow:
        return "slow"
    return "moderate"


def _hz(value: float) -> str:
    """A fixed frequency, formatted in one place only (`dx7.hz_label`)."""
    return dx7.hz_label(value)


def _article(word: str) -> str:
    return ("an " if word[0] in "aeiou" else "a ") + word


def _count(number: int, thing: str) -> str:
    """``one carrier``, ``two carriers``: small counts read better in words."""
    words = ("no", "one", "two", "three", "four", "five", "six")
    word = words[number] if number < len(words) else str(number)
    return f"{word} {thing}" if number == 1 else f"{word} {thing}s"


def _level_word(level: int) -> str:
    if level == 0:
        return "silence"
    if level >= 90:
        return "full"
    if level >= 60:
        return "strong"
    if level <= 10:
        return "very low"
    return "partly open"


# --------------------------------------------------------------------------
# the blocks
# --------------------------------------------------------------------------

def render(blocks: list[tuple[str | None, str]], width: int = WIDTH) -> list[str]:
    """Lay the blocks out in the columns of a sheet: label at 0, text at 11.

    ``None`` as a label means a continuation line.  Long tags are never split:
    a tag cut in half (#tremolo- / slow) would read as two tags.
    """
    lines: list[str] = []
    for label, text in blocks:
        lead = " " * LABEL if label is None else f"{label:<{LABEL}}"
        wrapped = textwrap.wrap(
            text,
            width=width - len(lead),
            break_long_words=False,
            break_on_hyphens=False,
        ) or [""]
        lines.append(lead + wrapped[0])
        lines += [" " * LABEL + part for part in wrapped[1:]]
    return lines
