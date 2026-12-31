"""The sound taxonomy: imitation tags, origin qualifiers and behaviour axes.

**Additive.** Nothing here changes `sounds.py`: the frozen classifier keeps its 16
families, and this module holds the model the sheets print — 17 imitation tags with
an optional subtype, four origin qualifiers and fourteen behaviour axes.

Three levels, three kinds of evidence:

* **behaviour** — twelve axes computed from the voice bytes.  No names, no culture:
  a predicate, a threshold and the parameter that proves it.
* **imitation** — what the sound resembles, from a table of behaviour profiles,
  with the name allowed to **confirm** or to **choose inside what the bytes allow**,
  never against them.  Every answer carries *who decided*: ``certain`` (the name
  confirms the bytes' first reading), ``plausible`` (the bytes decided: no name, or
  one they do not allow) or ``name-only`` (the name picked another allowed reading,
  and it is the name's answer).
* **origin** — the machine the name evokes (``analog``, ``digital``,
  ``electro-mechanical``, ``acoustic``), an adjective beside the tag, never a tag.

**Where the parts live.**  The data — the seventeen tags with their words, the origin
qualifiers, the thresholds, the fourteen axes, the twenty cells and the neighbourhoods —
is `dxconvey/taxonomy_data.py`, declaration only.  This module is the code that reads it:
the arithmetic of the axes, the decision (`_readings`, `imitate`), the matching of a name
and the sheets the command line prints (`instrument behaviour`, `instrument sound-type`,
`instrument description`).  The names of the data are imported and re-exported here, so
`taxonomy.TAGS` and `taxonomy.CELLS` still answer, and the two halves are checked against
each other by `tests/test_taxonomy.py`.
"""
from __future__ import annotations

import re
import textwrap
from dataclasses import MISSING, dataclass, field, fields

from . import algorithms, dx7, sounds
from .taxonomy_data import (
    ABBREVIATIONS, ATTACK_INSTANT, ATTACK_SLOW, AXES, BANDS, BODY_HELD,
    BRIGHTNESS_BALANCED, BRIGHTNESS_BRIGHT, BRIGHTNESS_DARK, BY_NAME, CANNOT_SAY,
    CATEGORIES, CELLS, CONFIDENCE, DENSITY_PAIR, DENSITY_RICH, FEEDBACK_STRONG,
    HOMONYM_SUBTYPES, LFO_DELAY_DELAYED, MODIFIERS, NEUTRAL, ORIGINS, PITCH_BLIP_RATE,
    RELEASE_LONG, RELEASE_SHORT, SUBTYPES, TAGS, TOUCH_NAMES, TOUCH_TAGS, Axis, Cell,
    Category, Tag, _DECAYING, _HARMONIC_HIT, _HELD, _INHARMONIC_HIT, _NOISY, _SLOW, _STRUCK,
)


# --------------------------------------------------------------------------


#: The words that are too short to find inside a compound name.
_LONG_ENOUGH = 4


def category_of(tag: str) -> str | None:
    """The coarse word a tag belongs to, read from `CATEGORIES`.

    Every tag belongs to exactly one category, and a test says so: the fold is data,
    so a tag added to the dictionary without a family is a defect the test finds.
    """
    for category in CATEGORIES:
        if tag in category.tags:
            return category.name
    return None


def tags_of(word: str) -> frozenset[str]:
    """The tags one ``--type`` word selects: a tag's own name first, then a category.

    A tag wins over a category of the same name, which is why a category is named
    after its only tag only where the group *is* that tag: `--type bass` keeps meaning
    the seventeen-word tag, and the fold cannot change what an existing word selects.
    An unknown word answers the empty set.
    """
    folded = word.strip().lower()
    if folded in BY_NAME:
        return frozenset({folded})
    for category in CATEGORIES:
        if category.name == folded:
            return frozenset(category.tags)
    return frozenset()


def _prepare(name: str) -> str:
    """Upper case, the dotted abbreviations joined, and spaces around punctuation."""
    upper = name.upper()
    for glue in ("E.PIANO", "E.PNO", "E.ORGAN", "E.BASS", "E.GTR", "E.G"):
        upper = upper.replace(glue, glue.replace(".", ""))
    upper = re.sub(r"[^A-Z0-9]+", " ", upper)
    return " ".join(upper.split())


def _singular(token: str) -> str:
    if len(token) > 3 and token.endswith("S") and not token.endswith("SS"):
        return token[:-1]
    return token


#: Every word a name is matched against (tags, subtypes, origins), dots removed: the
#: words `tokens` must not cut, because `CP70` or `B3` is the word and `70` is not a slot.
_DICTIONARY = frozenset(
    word.replace(".", "")
    for words in (
        *(tag.words for tag in TAGS),
        *SUBTYPES.values(),
        *(vocabulary for _, vocabulary in ORIGINS),
    )
    for word in words
)


def tokens(name: str) -> list[str]:
    """The words of a name, normalized: abbreviations expanded, plurals singular.

    Trailing digits (``PAD2``, the slot number of a factory name) are stripped only
    when the whole token is not a dictionary word: ``CP70``, ``B3``, ``D50`` stay.
    """
    words: list[str] = []
    for token in _prepare(name).split():
        if token not in _DICTIONARY:
            token = re.sub(r"\d+$", "", token) or token
        token = ABBREVIATIONS.get(token, token)
        for part in _split_compound(token):
            words.append(_singular(part))
    return words


def _split_compound(token: str) -> list[str]:
    """``SYNBRASS`` → ``SYN BRASS``, but ``BASSOON`` stays one word.

    A compound is split only when the remainder starts with a known modifier and
    the whole token is not a dictionary word itself: ``EPIANO`` ends with
    ``PIANO``, and splitting it would lose the electric subtype.
    """
    if not token or len(token) < _LONG_ENOUGH:
        return [token]
    known = {word.replace(".", "") for tag in TAGS for word in tag.words}
    known |= {word.replace(".", "") for words in SUBTYPES.values() for word in words}
    if token in known:
        return [token]
    for tag in TAGS:
        for word in tag.words:
            word = word.replace(".", "")
            if len(word) < 3 or not token.endswith(word):
                continue
            prefix = token[: -len(word)]
            if prefix and prefix in MODIFIERS:
                return [prefix, word]
    return [token]


def _match(words: list[str], word: str) -> bool:
    return _singular(word.replace(".", "")) in words


# --------------------------------------------------------------------------
# The fourteen behaviour axes
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Behaviour:
    """The measured half: fourteen axes, and four facts the classifier uses.

    Each axis has exactly one value.  ``touch`` is a set because a voice can route
    more than one controller; ``none`` is the empty set.  The four facts at the end
    (``additive``, ``low_register``, ``bright``, ``detuned``) are not axes: they
    are shortcuts over the same bytes that the profile table needs.
    """

    attack: str
    body: str
    release: str
    spectrum: str
    brightness: str
    density: str
    lfo_motion: str
    pitch_arc: str
    lfo_shape: str
    lfo_arrival: str
    feedback: str
    timbre: str
    layering: str
    touch: frozenset[str]
    additive: bool = False
    low_register: bool = False
    bright: bool = False
    detuned: bool = False

    def phrase(self, width: int = 65) -> str:
        """One line in plain words, as much as fits: the sheet's summary.

        The parts are added in priority order and the line stops when the next
        one would not fit; `as_dict()` keeps the full vector and `--describe`
        explains the evidence. The words are chosen for a musician, not for the code:
        ``drift with a pitch blip``, not ``lfo_motion=drift pitch_arc=blip``.
        """
        if self.attack == "instant" and self.body == "one_shot":
            onset = "instant hit"
        elif self.body == "one_shot":
            onset = "a hit"
        elif self.body == "swell":
            onset = "slow swell"
        elif self.body == "decaying":
            onset = "decays"
        elif self.attack == "slow":
            onset = "slow swell"
        else:
            onset = "held note"

        spectrum = {
            "harmonic": "harmonic",
            "inharmonic": "inharmonic",
            "fixed": "fixed pitch",
            "noise": "noisy",
        }[self.spectrum]
        if self.brightness not in ("none", "balanced"):
            spectrum += f", {self.brightness}"

        parts = [onset]
        if self.release in ("long", "infinite"):
            parts.append("no end" if self.release == "infinite" else "long tail")
        elif self.release == "short":
            parts.append("short tail")
        parts.append(spectrum)
        parts.append(
            {"thin": "one layer", "pair": "two layers", "rich": "rich", "dense": "dense"}[
                self.density
            ]
        )
        if self.timbre in ("opening", "closing"):
            parts.append(self.timbre)

        if self.lfo_motion != "static":
            motion = {
                "drift": "drift",
                "vibrato": "vibrato",
                "tremolo": "tremolo",
                "random": "random steps",
            }[self.lfo_motion]
            if self.pitch_arc == "blip":
                motion += " with a pitch blip"
            elif self.pitch_arc == "rise":
                motion += ", pitch rising"
            elif self.pitch_arc == "fall":
                motion += ", pitch falling"
            elif self.pitch_arc == "glide":
                motion += ", pitch gliding"
            parts.append(motion)
        elif self.pitch_arc != "static":
            parts.append(
                {
                    "rise": "pitch rising",
                    "fall": "pitch falling",
                    "blip": "pitch blip",
                    "glide": "pitch gliding",
                }[self.pitch_arc]
            )

        if self.lfo_shape in ("stepped", "pulse", "ramp"):
            parts.append({"stepped": "stepped", "pulse": "pulsing", "ramp": "ramp"}[self.lfo_shape])
        if self.lfo_arrival in ("delayed", "late"):
            parts.append(f"modulation {self.lfo_arrival}")
        if "velocity" not in self.touch:
            parts.append("no velocity")
        if self.feedback == "none":
            parts.append("no feedback")
        if self.layering == "single":
            parts.append("single layer")
        if self.additive:
            parts.append("additive")

        line = ""
        for part in parts:
            candidate = part if not line else f"{line}, {part}"
            if len(candidate) > width:
                break
            line = candidate
        return line

    def as_dict(self) -> dict:
        return {
            "attack": self.attack,
            "body": self.body,
            "release": self.release,
            "spectrum": self.spectrum,
            "brightness": self.brightness,
            "density": self.density,
            "lfo_motion": self.lfo_motion,
            "pitch_arc": self.pitch_arc,
            "lfo_shape": self.lfo_shape,
            "lfo_arrival": self.lfo_arrival,
            "feedback": self.feedback,
            "timbre": self.timbre,
            "layering": self.layering,
            "touch": sorted(self.touch),
            "additive": self.additive,
            "low_register": self.low_register,
            "bright": self.bright,
            "detuned": self.detuned,
        }


def _carriers(voice, alg) -> list[dict]:
    return [
        operator
        for operator in voice.operators
        if operator["output_level"] > 0 and operator["operator"] in alg.carriers
    ]


def _modulators(voice, alg) -> list[dict]:
    return [
        operator
        for operator in voice.operators
        if operator["output_level"] > 0 and operator["operator"] not in alg.carriers
    ]


def _attack(carriers: list[dict]) -> str:
    rate = min(operator["eg_rate_1"] for operator in carriers)
    if rate >= ATTACK_INSTANT:
        return "instant"
    if rate < ATTACK_SLOW:
        return "slow"
    return "fast"


def _body(attack: str, carriers: list[dict]) -> str:
    level = max(operator["eg_level_3"] for operator in carriers)
    # a slow attack is a swell even when the note dies at the end: the arrival is
    # what the word describes (a slow pad must not read as a bass)
    if attack == "slow":
        return "swell"
    if level == 0:
        return "one_shot"
    if level >= BODY_HELD:
        return "held"
    return "decaying"


def _release(carriers: list[dict]) -> str:
    if any(operator["eg_level_4"] > 0 for operator in carriers):
        return "infinite"
    rate = min(operator["eg_rate_4"] for operator in carriers)
    if rate <= RELEASE_LONG:
        return "long"
    if rate >= RELEASE_SHORT:
        return "short"
    return "medium"


def _spectrum(features: dict) -> str:
    """``noise`` means *no pitch reference*: every carrier is fixed and noisy.

    A carrier on an audible fixed frequency beside a whole-multiple operator is
    another partial, so ``inharmonic``.  A fixed carrier below
    `sounds.FIXED_AUDIBLE_HZ` is not a partial (the near-DC carrier a ratio modulator
    drives), and a fixed modulator is not counted.
    """
    fixed = features["carriers_fixed"]
    if fixed and not features["harmonic"] and not features["inharmonic"]:
        return "noise" if features["feedback"] >= 3 else "fixed"
    if features["inharmonic"]:
        return "inharmonic"
    if any(op in features["fixed_audible"] for op in fixed):
        return "inharmonic"
    return "harmonic"


def _brightness(voice, alg, features: dict) -> str:
    """How far the modulators reach: the ratio of the highest one.

    The **level** cannot measure it: most voices have a modulator at 80 or above,
    so the level saturates.  The ratio of the highest modulator sets how
    far the sidebands land, and fixed operators are compared with middle C.
    """
    modulators = _modulators(voice, alg)
    if not modulators:
        return "none"
    reach = [
        features["fixed_hz"].get(operator["operator"], 0.0) / 261.63
        if operator["osc_mode"]
        else sounds.ratio(operator)
        for operator in modulators
    ]
    highest = max(reach)
    if highest < BRIGHTNESS_DARK:
        return "dark"
    if highest < BRIGHTNESS_BALANCED:
        return "balanced"
    if highest < BRIGHTNESS_BRIGHT:
        return "bright"
    return "very bright"


def _density(carriers: list[dict]) -> str:
    """How many carriers sound at once: the layers inside one note."""
    count = len(carriers)
    if count < DENSITY_PAIR:
        return "thin"
    if count == DENSITY_PAIR:
        return "pair"
    if count <= DENSITY_RICH:
        return "rich"
    return "dense"


def _lfo_motion(voice, features: dict, supplement=None) -> str:
    """What the LFO does to the sound.  The pitch EG is a separate axis: the two
    coexist, and one used to hide the other.

    A route needs a depth **and** a sensitivity: the pitch is PMD with PMS, the
    amplitude is AMD with the AMS of an operator that sounds.  The sample & hold
    waveform is ``random`` only over one of the two.  The AMS is the file's —
    `dx7.ams_of` reads the supplement's three bits where the file carries them and
    the two of the voice block where it does not — so this axis and the sheet of
    `instrument lfo voice` read one map and cannot describe one voice two ways.
    """
    ams = dx7.ams_of(voice, supplement)
    pitch = features["lfo_pitch"]
    amplitude = bool(voice.lfo_amp_mod_depth) and any(
        ams[op] for op, _ in sounds.audible(voice)
    )
    if features["random_lfo"] and (pitch or amplitude):
        return "random"
    if pitch and features["lfo_fast"]:
        return "vibrato"
    if pitch:
        return "drift"
    if amplitude:
        return "tremolo"
    return "static"


def _pitch_arc(voice) -> str:
    """The shape of the pitch EG: Schaeffer's evolution of pitch, as a value.

    ``blip`` is a fast excursion that comes back to the note; ``rise`` and
    ``fall`` are the destination; ``glide`` is a slow move that does not return.
    Four equal levels never move: away from 50 they are a constant offset, a
    transposition and not an arc, so ``static``.
    """
    levels = tuple(voice.pitch_eg_levels)
    if not levels or len(set(levels)) == 1:
        return "static"
    if voice.pitch_eg_rates and voice.pitch_eg_rates[0] >= PITCH_BLIP_RATE and levels[2:] == (50, 50):
        return "blip"
    if levels[-1] > levels[0]:
        return "rise"
    if levels[-1] < levels[0]:
        return "fall"
    return "glide"


def _lfo_shape(features: dict, motion: str) -> str:
    """The shape of the modulation: smooth, pulse, ramp or stepped."""
    if motion == "static":
        return "none"
    waveform = features["lfo_wave"]
    if waveform == "sample&hold":
        return "stepped"
    if waveform == "square":
        return "pulse"
    if waveform in ("saw up", "saw down"):
        return "ramp"
    return "smooth"  # sine, triangle


def _lfo_arrival(lfo_delay: int, motion: str) -> str:
    """When the modulation arrives: at once, after a delay, or late."""
    if motion == "static":
        return "none"
    if lfo_delay == 0:
        return "immediate"
    if lfo_delay <= LFO_DELAY_DELAYED:
        return "delayed"
    return "late"


def _feedback(amount: int) -> str:
    if amount == 0:
        return "none"
    if amount < FEEDBACK_STRONG:
        return "mild"
    return "strong"


def _timbre(voice, alg) -> str:
    carriers = _carriers(voice, alg)
    modulators = _modulators(voice, alg)
    if not modulators or not carriers:
        return "static"
    if any(operator["eg_level_3"] > operator["eg_level_1"] for operator in modulators):
        return "opening"
    if min(operator["eg_level_3"] for operator in modulators) < min(
        operator["eg_level_3"] for operator in carriers
    ):
        return "closing"
    return "static"


def behaviour_lines(quiet: bool = False, width: int = 100, verbose: bool = False) -> list[str]:
    """The fourteen axes and the rule behind every word: `instrument behaviour`.

    The words and the numbers are `AXES`, which is the statement of the same rule the
    functions apply; what is written here is only the shape of the answer.  With `-q`
    the axis names alone, one per line, because that is what a script wants to read.
    """
    if quiet:
        # one row per axis, and the row carries the question it answers: `attack`
        # alone is a word, `attack · how the note arrives` is the axis
        return [f"{axis.name} · {axis.question}" for axis in AXES]

    label = 14
    lines = [
        "the fourteen axes of behaviour, and the rule behind every word",
        "",
        *textwrap.wrap(
            "Every word of BEHAVIOUR is a threshold over a number the file holds: nothing "
            "here listens and nothing guesses, so the same voice is described the same way "
            "every time it is read.  The words are chosen for a musician; the number "
            "behind each one is the same one, always.",
            width,
        ),
        "",
    ]
    for axis in AXES:
        lines.extend(
            textwrap.wrap(
                axis.question,
                width,
                initial_indent=f"{axis.name:<{label}}",
                subsequent_indent=" " * label,
            )
        )
        head = f"{'':<{label}}measure: "
        lines.extend(
            textwrap.wrap(axis.measure, width, initial_indent=head,
                          subsequent_indent=" " * len(head))
        )
        widest = max(len(word) for word, _ in axis.words)
        for word, rule in axis.words:
            lines.extend(
                textwrap.wrap(
                    rule,
                    width,
                    initial_indent=f"{'':<{label}}{word:<{widest + 2}}",
                    subsequent_indent=f"{'':<{label}}{'':<{widest + 2}}",
                )
            )
        lines.append("")
    lines.extend(
        [
            "how the fourteen become one line",
            *textwrap.wrap(
                "The phrase starts with the onset — instant hit, a hit, slow swell, decays, "
                "held note — and then adds the tail, the spectrum, the layers, the timbre, "
                "the motion and the pitch, in that order. For details beyond the short phrase, "
                "use `dxconvey show voice FILE --slot N --describe`. The saturated axes — velocity, "
                "feedback, layering, the additive structure — appear only as exceptions: "
                "`no velocity`, `no feedback`, `single layer`, `additive`.",
                width,
            ),
        ]
    )
    if verbose:
        lines.extend(_axis_read_back(width))
    return lines


def _touch(voice, supplement) -> frozenset[str]:
    found = set()
    if any(operator["key_vel_sensitivity"] for operator in voice.operators):
        found.add("velocity")
    if supplement is not None:
        params = supplement.params
        for group, keys in (
            ("aftertouch", ("aftertouch_pitch_mod", "aftertouch_ampl_mod", "aftertouch_eg_bias")),
            ("modwheel", ("mod_wheel_pitch_mod", "mod_wheel_ampl_mod", "mod_wheel_eg_bias")),
            ("breath", ("breath_pitch_mod", "breath_ampl_mod", "breath_eg_bias")),
        ):
            if any(params.get(key) for key in keys):
                found.add(group)
    return frozenset(found)


def behaviour(voice, alg, supplement=None) -> Behaviour | None:
    """The fourteen axes, or no measurement when every routed carrier has output 0.

    This is an output-level predicate, not a test for time-dependent silence.
    """
    carriers = _carriers(voice, alg)
    if not carriers:
        return None
    features = sounds.features(voice, alg)
    attack = _attack(carriers)
    motion = _lfo_motion(voice, features, supplement)
    return Behaviour(
        attack=attack,
        body=_body(attack, carriers),
        release=_release(carriers),
        spectrum=_spectrum(features),
        brightness=_brightness(voice, alg, features),
        density=_density(carriers),
        lfo_motion=motion,
        pitch_arc=_pitch_arc(voice),
        lfo_shape=_lfo_shape(features, motion),
        lfo_arrival=_lfo_arrival(voice.lfo_delay, motion),
        feedback=_feedback(voice.feedback),
        timbre=_timbre(voice, alg),
        layering=(
            "detuned"
            if features["detuned"]
            else "layered"
            if features["layered"]
            else "single"
        ),
        touch=_touch(voice, supplement),
        additive=features["additive"],
        low_register=features["low_register"],
        bright=features["bright"],
        detuned=bool(features["detuned"]),
    )


# --------------------------------------------------------------------------
# The name: it confirms, it never decides
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Hit:
    tag: str
    subtype: str | None
    word: str


def name_tags(name: str) -> list[Hit]:
    """The imitation tags a name contains, most specific first, without duplicates."""
    words = tokens(name)
    hits: list[Hit] = []
    seen: set[tuple[str, str | None]] = set()

    for key, words_of_subtype in SUBTYPES.items():
        tag, _, subtype = key.partition("/")
        if not any(_match(words, word) for word in words_of_subtype):
            continue
        if (tag, subtype) not in seen:
            seen.add((tag, subtype))
            hits.append(Hit(tag, subtype, key))

    for tag in TAGS:
        if not any(_match(words, word) for word in tag.words):
            continue
        if not any(hit.tag == tag.name for hit in hits):
            hits.append(Hit(tag.name, None, tag.name))

    order = {tag.name: index for index, tag in enumerate(TAGS)}
    # A tag is named once: as its subtype when the name has one (the guard above),
    # and bare otherwise.  The tags follow the dictionary order, not the position in
    # the name: factory names are not consistent compounds — ``BELL-FLUTE`` is a bell
    # — and the measurement said so (80.0% against 76.1% for the head-noun rule).
    hits.sort(key=lambda hit: (order[hit.tag], hit.subtype or ""))
    return hits


def origins(name: str) -> list[str]:
    """The machine qualifiers a name evokes, in the order of `ORIGINS`."""
    words = tokens(name)
    return [
        origin
        for origin, vocabulary in ORIGINS
        if any(_match(words, word) for word in vocabulary)
    ]


# --------------------------------------------------------------------------
# The profile table: behaviour to imitation, with a confidence
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Guess:
    #: ``None`` for a factory slot or a voice with no sounding carriers.
    #: Neither has a measured sound type; the label distinguishes the two.
    tag: str | None
    subtype: str | None
    confidence: str
    behaviour: Behaviour | None
    name: tuple[Hit, ...] = field(default_factory=tuple)
    reason: str = ""
    #: The machine qualifiers that add something: an origin already implied by
    #: the subtype is not repeated (a ``piano/electric`` is not also
    #: ``electro-mechanical``; a ``Dx E.pf`` is ``digital``).
    origins: tuple[str, ...] = ()
    #: The tag the bytes' own reading would have given, when the **name** decided
    #: another one: ``None`` when the two agree, and when no name was read.  A field
    #: and not a phrase, so a reader asks instead of parsing `reason`.
    overridden: str | None = None

    @property
    def label(self) -> str:
        if self.behaviour is None:
            return "- · no sounding carriers"
        if self.tag is None:
            return "- · factory slot, no voice of its own"
        tag = f"{self.tag}/{self.subtype}" if self.subtype else self.tag
        parts = [tag]
        if self.origins:
            parts.append("+".join(self.origins))
        parts.append(self.confidence)
        return " · ".join(parts)

    def behaviour_phrase(self, width: int = 65) -> str:
        """The measured phrase, or the reason there is no sonic measurement."""
        if self.behaviour is None:
            return "unavailable: all routed carriers have output level 0"
        return self.behaviour.phrase(width)


#: The origin a subtype already implies.  ``electric`` covers the
#: electro-mechanical piano; ``acoustic`` repeats the acoustic subtype.
IMPLIED_ORIGINS: dict[str, set[str]] = {
    "electric": {"electro-mechanical"},
    "acoustic": {"acoustic"},
}


def _origins_that_add(found: list[str], subtype: str | None) -> tuple[str, ...]:
    """The origins worth printing: the ones the subtype does not already say."""
    implied = IMPLIED_ORIGINS.get(subtype or "", set())
    return tuple(origin for origin in found if origin not in implied)


#: The names of the factory initialisation.  A slot that still holds the factory
#: voice carries a *placeholder*, not a claim about a sound: factory slots are named
#: ``INIT VOICE``, and the word ``VOICE`` in that name would be enough to make every
#: one of them a choir while the bytes say organ.
PLACEHOLDER = re.compile(r"^\s*(init(\s*voice)?|initial(\s*voice)?)\s*$", re.IGNORECASE)


def is_placeholder(voice, name: str = "") -> bool:
    """True when the slot holds the factory initialisation: there is no sound type.

    The fact is the bytes' (`dx7.INIT_VOICE`): a factory slot is an empty slot, so the
    answer has no tag at all — not a wrong one, and not a word for "empty" in a
    vocabulary of sounds.  Its **name** is a placeholder too, and a placeholder name is
    never evidence, on a factory slot or on a programmed voice.
    """
    return bool(getattr(voice, "is_init", False))


def _named(hits: tuple[Hit, ...], tag: str) -> bool:
    return any(hit.tag == tag for hit in hits)


def _subtype(hits: tuple[Hit, ...], tag: str) -> str | None:
    for hit in hits:
        if hit.tag == tag and hit.subtype:
            return hit.subtype
    return None


def _readings(
    b: Behaviour,
) -> tuple[list[tuple[str, str | None, str]], set[str]]:
    """The behaviour's own reading (best first) and every tag it can support.

    The default is what the bytes say when nobody names the voice.  The allowed
    set is the neighbourhood: the tags a name may pick from **without inventing
    evidence**.  A name outside it loses to the bytes.
    """
    defaults: list[tuple[str, str | None, str]] = []
    allowed: set[str] = set()

    if b.spectrum == "noise":
        allowed = {"bell", "mallet", "percussion", "fx"}
        if b.body in ("one_shot", "decaying"):
            defaults = [("percussion", "noise", "no pitch reference and a struck, short body")]
        else:
            defaults = [("fx", "noise", "no pitch reference over a held body")]
        defaults.append(("fx", "noise", "no pitch reference: a noise, not an instrument"))

    elif b.body == "one_shot":
        if b.spectrum == "fixed":
            allowed = {"mallet", "bell", "percussion"}
            defaults = [("percussion", "metal", "a fixed carrier and an instant decay: a hit")]
        elif b.spectrum == "inharmonic":
            allowed = {"bell", "mallet", "percussion", "piano", "pluck", "bass", "voice", "reed", "pipe", "fx"}
            if b.release in ("long", "infinite"):
                defaults = [("bell", None, "inharmonic partials that ring after the strike")]
            else:
                defaults = [("percussion", "metal", "inharmonic and short: struck metal")]
        else:
            allowed = {
                "piano", "keys", "mallet", "pluck", "percussion", "bell",
                "bass", "pad", "brass", "strings", "lead", "pipe", "reed", "fx",
            }
            defaults = [("pluck", None, "harmonic one-shot that rings: a plucked or struck string")]
        if b.low_register:
            allowed |= {"bass"}
            defaults = [("bass", None, "the carriers speak in the bass register")] + defaults

    elif b.body == "swell" or (b.body == "held" and b.attack == "slow"):
        allowed = {"pad", "strings", "reed", "pipe", "voice", "fx", "bell", "mallet", "organ", "percussion", "pluck"}
        if b.spectrum == "inharmonic":
            # a slow swell of inharmonic partials is not a strike: nothing was hit, and
            # the partials are simply not a harmonic series.  That is common in
            # texture banks of a DX7II, which this line would otherwise turn into
            # bells — so the reading is a texture, and a
            # name that says `bell` can still pick it, because `bell` stays allowed
            defaults = [
                ("pad", "texture", "a slow swell of inharmonic partials: a texture, not a strike")
            ]
        elif b.lfo_motion in ("vibrato", "drift"):
            defaults = [("strings", None, "a slow body with a pitched vibrato")]
        elif b.layering in ("detuned", "layered") or b.release in ("long", "infinite"):
            defaults = [("pad", None, "a slow, layered body with a long tail")]
        else:
            defaults = [("pad", None, "a slow body that fills in")]
        defaults.append(("fx", "texture", "a slow body with random or inharmonic motion"))

    elif b.body == "decaying":
        # the note dies while the key is still down: a struck or plucked body,
        # not an organ and not a pad
        allowed = {"piano", "keys", "mallet", "bell", "pluck", "bass", "pad", "lead", "strings", "voice", "percussion", "fx", "synth"}
        if b.low_register:
            defaults = [("bass", None, "the carriers speak in the bass register")]
        if b.timbre == "closing":
            defaults.append(("piano", "electric", "the modulator closes while the carriers hold"))
        if b.release in ("long", "infinite"):
            defaults.append(("pluck", None, "a decaying body that rings on after the strike"))
        if not defaults:
            defaults = [("pluck", None, "a harmonic body that dies while held")]
        defaults.append(("pad", None, "a decaying body with movement"))
        defaults.append(("synth", None, "a decaying body with steady modulation"))

    else:  # held, fast or instant attack
        allowed = {
            "organ", "brass", "strings", "reed", "pipe", "voice", "lead",
            "pad", "bass", "piano", "keys", "bell", "mallet", "percussion", "fx", "synth",
        }
        if b.low_register:
            defaults = [("bass", None, "the carriers speak in the bass register")]
        if b.feedback == "strong" and "velocity" in b.touch and not b.additive:
            defaults.append(("brass", None, "feedback, a fast attack and a velocity-sensitive modulator"))
        if b.additive or (b.spectrum == "harmonic" and b.lfo_motion == "static" and b.timbre == "static"):
            defaults.append(("organ", None, "nothing moves: held, harmonic and static"))
        if b.lfo_motion in ("vibrato", "drift"):
            defaults.append(("strings", None, "a held body with a pitched vibrato"))
        if b.feedback in ("mild", "strong") and b.bright:
            defaults.append(("lead", None, "bright, fast and fed back: a synth lead"))
        if b.layering in ("detuned", "layered"):
            defaults.append(("pad", None, "a held body, detuned or layered"))
        defaults.append(("synth", None, "held body with steady modulation"))

    return defaults, allowed


def _reason_for(tag: str, defaults: list[tuple[str, str | None, str]]) -> str:
    for default_tag, _, reason in defaults:
        if default_tag == tag:
            return reason
    return f"the bytes allow {tag}, and the name is what picks it"


def _inherited_subtype(best: tuple[str, str | None, str], tag: str) -> str | None:
    """The bytes' subtype, when it is one of ``tag``'s own and names the same sound."""
    best_tag, subtype, _ = best
    if subtype is None:
        return None
    key = f"{tag}/{subtype}"
    if key not in SUBTYPES or (f"{best_tag}/{subtype}", key) in HOMONYM_SUBTYPES:
        return None
    return subtype


def imitate(voice, alg, name: str = "", supplement=None) -> Guess:
    """The tag, the subtype and the confidence of one voice.

    * ``certain`` — the name names the behaviour's own first reading;
    * ``plausible`` — the **bytes** decided: there is no name, or the name names a
      tag the behaviour does not allow and is dropped;
    * ``name-only`` — the name names another reading the behaviour allows, and the
      bytes cannot tell them apart (a flute from a bowed string): the **name**
      decided, and the word says so instead of hiding it behind ``plausible``.

    The third word used to mean *"the bytes had nothing better than ``synth``"*, and
    that case is now a part of it: what the word names is *who decided*, not how poor
    the evidence was.  The classifier's agreement on the factory names is 91.2%,
    where the name and the measurement read the same words.
    """
    b = behaviour(voice, alg, supplement)
    if b is None:
        return Guess(None, None, "none", None)
    if is_placeholder(voice, name):
        # the axes are true of these bytes, and they are printed; what is absent is
        # the sound type, because a factory slot holds no voice of its own
        return Guess(None, None, "none", b)
    # a placeholder label is not a claim about a sound, in any slot: the bytes decide
    hits = () if PLACEHOLDER.match(name or "") else tuple(name_tags(name))
    defaults, allowed = _readings(b)
    best = defaults[0]
    # the name's own head noun comes first (name_tags is already in that order)
    named = [hit for hit in hits if hit.tag in allowed]
    # ``PLUCK BASS``: the technique qualifies the instrument, so a name that
    # carries both is a bass.  Not a rule of English compounds (those were
    # measured and rejected); one pair, with a reason.
    if "bass" in allowed and any(hit.tag == "bass" for hit in named):
        named.sort(key=lambda hit: 0 if hit.tag == "bass" else 1)
    if "fx" in allowed and any(hit.tag == "fx" for hit in named):
        named.sort(key=lambda hit: 0 if hit.tag == "fx" else 1)

    if not named:
        return Guess(
            best[0], best[1], "plausible", b, hits, best[2],
            _origins_that_add(origins(name), best[1]),
        )

    pick = named[0]
    if pick.tag == best[0]:
        subtype = pick.subtype or best[1]
        return Guess(
            best[0], subtype, "certain", b, hits, best[2],
            _origins_that_add(origins(name), subtype),
        )
    # the name picked another reading the bytes allow: whatever the bytes could say,
    # the answer is the name's, and `name-only` is the word that says who decided.
    # The bytes' subtype belonged to their own tag, so it crosses only where it is
    # also the picked tag's and names the same sound.
    subtype = pick.subtype or _inherited_subtype(best, pick.tag)
    confidence = "name-only"
    return Guess(
        pick.tag,
        subtype,
        confidence,
        b,
        hits,
        _reason_for(pick.tag, defaults) + f" (the bytes' own reading was {best[0]})",
        _origins_that_add(origins(name), subtype),
        overridden=best[0],
    )


def _reading_of(cell: Cell) -> tuple:
    """What the bytes answer in the cell, with the probe of the cell over a plain voice."""
    defaults, allowed = _readings(Behaviour(**dict(NEUTRAL, **cell.probe)))
    return defaults[0], allowed


def _depends(cell: Cell) -> tuple[str, ...]:
    """The axes whose word **changes the answer** of this cell: computed, never written.

    A cell names the axes it needs to be reached (`probe`), but that is not the same
    question as *what its reading depends on*: the layer of a held note decides nothing
    about a lead — until a detuned layer lets `pad` fire first.  So the dependency is
    measured: one word at a time, the probe is moved and the reading asked again.  The
    sheet prints this, not the probe, and nothing in it can be out of date.
    """
    base = _reading_of(cell)[0]  # the whole reading: tag, subtype and the sentence
    found: list[str] = []
    for axis in AXES:
        if axis.name == "touch":
            choices = [frozenset({tag}) for tag in TOUCH_TAGS if tag != "none"]
        else:
            choices = [word for word, _ in axis.words]
        for word in choices:
            probe = dict(NEUTRAL, **cell.probe)
            probe[axis.name] = word
            if _readings(Behaviour(**probe))[0][0] != base:
                found.append(axis.name)
                break
    for low in (True, False):
        probe = dict(NEUTRAL, **cell.probe)
        probe["low_register"] = low
        if _readings(Behaviour(**probe))[0][0] != base:
            found.append("low_register")
            break
    return tuple(found)


def _cells_by_tag() -> list[tuple[Tag, list[Cell]]]:
    """The table read the other way: for each of the seventeen tags, the cells that read it.

    A tag with no cell is a tag the bytes never answer alone — `keys`, `mallet`, `reed`,
    `pipe`, `voice`: the model reaches them only through a name, inside the neighbourhood
    of a cell that reads something else.  That is a property of the model, not an omission,
    and the sheet says it in words.
    """
    return [(tag, [cell for cell in CELLS if cell.tag == tag.name]) for tag in TAGS]


def _axis_values() -> list[tuple[Axis, str, list[Cell]]]:
    """For each word of each axis, the cells whose table names it.

    A cell names the axes it is decided by (`Cell.probe`), so this is the association read
    from the condition, not written twice.
    """
    depends = {cell.name: _depends(cell) for cell in CELLS}
    found: list[tuple[Axis, str, list[Cell]]] = []
    for axis in AXES:
        for word, _ in axis.words:
            cells = [
                cell for cell in CELLS
                if axis.name in depends[cell.name] and _reading_of(cell)[0][0] != ""
                and axis.name != "touch"
                and cell.probe.get(axis.name) == word
            ]
            if axis.name == "touch":
                cells = [
                    cell for cell in CELLS
                    if "touch" in depends[cell.name]
                    and word in {TOUCH_NAMES.get(tag, tag) for tag in cell.probe.get("touch", ())}
                ]
            found.append((axis, word, cells))
    return found


def _read_back(width: int) -> list[str]:
    """What `--verbose` adds to `instrument sound-type`: the tag, and where it comes from."""
    def wrap(text: str, head: str, indent: int) -> list[str]:
        return textwrap.wrap(text, width, initial_indent=" " * indent + head,
                             subsequent_indent=" " * (indent + len(head))) or [head]

    lines = ["", "the table read the other way: for each tag, the cells that give it",
             "first, and the axes their reading depends on"]
    width_of_tag = max(len(tag.name) for tag in TAGS) + 2
    never = []
    for tag, cells in _cells_by_tag():
        if not cells:
            never.append(tag.name)
            lines.extend(
                [f"  {tag.name:<{width_of_tag}}never the first reading of the bytes: only a "
                 "name can ask for it"]
            )
            continue
        for index, cell in enumerate(cells):
            name = tag.name if index == 0 else ""
            axes = " · ".join(_depends(cell))
            lines.extend(
                textwrap.wrap(
                    f"{cell.name}  [{axes}]", width,
                    initial_indent=f"  {name:<{width_of_tag}}",
                    subsequent_indent=" " * (2 + width_of_tag),
                )
            )
    lines.append("")
    if never:
        lines.extend(
            wrap(
                f"{len(never)} of the seventeen are never first — {', '.join(never)} — "
                "because the bytes cannot tell them apart from what their cell reads: a clav "
                "from a piano, a marimba from a ring, a flute from a bowed string.  They exist "
                "as a tag only when a name picks one inside the neighbourhood.",
                head="",
                indent=2,
            )
        )
    return lines


def _axis_read_back(width: int) -> list[str]:
    """What `--verbose` adds to `instrument behaviour`: the word, and the tags it opens."""
    def wrap(text: str, head: str, indent: int) -> list[str]:
        return textwrap.wrap(text, width, initial_indent=" " * indent + head,
                             subsequent_indent=" " * (indent + len(head))) or [head]

    lines = ["", "how a word leads to a tag: the cells a word of an axis selects"]
    rows = [
        (f"{axis.name} = {word}", cells)
        for axis, word, cells in _axis_values()
        if cells
    ]
    label = max(len(head) for head, _ in rows) + 2 if rows else 0
    for head, cells in rows:
        readings = ", ".join(f"{cell.name} ({cell.tag})" for cell in cells)
        lines.extend(
            textwrap.wrap(
                readings, width,
                initial_indent=" " * 2 + head.ljust(label),
                subsequent_indent=" " * (2 + label),
            )
        )
    lines.append("")
    lines.extend(
        wrap(
            "A word is here when a cell depends on its axis **and** names that word: the "
            "dependency is measured, one word at a time, asking the reading again — so a "
            "cell can appear under an axis it does not name, because changing that axis "
            "lets a competing cell fire first.",
            head="",
            indent=2,
        )
    )
    return lines


def sound_type_lines(quiet: bool = False, width: int = 100, verbose: bool = False) -> list[str]:
    """How the tag is decided: `instrument sound-type`.

    The table is `CELLS`, the words are `TAGS`, `SUBTYPES` and `CONFIDENCE`: the answer is
    written from the data the classifier reads, and `tests/test_taxonomy.py` checks every
    cell against `_readings()`.
    """
    if quiet:
        # one row per tag, with the imitation it stands for
        return [f"{tag.name} · {tag.definition}" for tag in TAGS]

    def wrap(text: str, head: str = "", indent: int = 0) -> list[str]:
        return textwrap.wrap(
            text, width, initial_indent=" " * indent + head,
            subsequent_indent=" " * (indent + len(head)),
        ) or [head]

    lines = [
        "how the tag is decided: the bytes first, the name inside what they allow",
        "",
        *wrap(
            "The tag is an imitation of a sound, never a statement of what a voice is.  Two "
            "kinds of evidence meet here, and they are not equal: the bytes always have the "
            "last word on which readings are possible, and a name can only choose among them."
        ),
        "",
        "the three questions, in order",
        *wrap(
            "the cells below: the behaviour's own first reading, and the fourteen axes it "
            "rests on", head="1 the bytes  ", indent=2,
        ),
        *wrap(
            "the tags it names, kept only if the cell allows them: a name that asks for a "
            "tag the bytes do not allow is dropped, in silence", head="2 the name   ", indent=2,
        ),
        *wrap(
            "the name may confirm the reading of the bytes (`certain`), pick another one "
            "the cell allows (`name-only`: the name decided) or be dropped by them "
            "(`plausible`: the bytes decided); it never decides against them",
            head="3 the order  ", indent=2,
        ),
        "",
        "the cells, and the reading each one gives first",
    ]
    label = 30
    tag_width = max(len(cell.tag) for cell in CELLS) + 2
    for cell in CELLS:
        lines.extend(
            textwrap.wrap(
                cell.sentence, width,
                initial_indent=f"  {cell.name:<{label}}{cell.tag:<{tag_width}}",
                subsequent_indent=f"  {'':<{label}}{'':<{tag_width}}",
            )
        )
    groups: dict[frozenset[str], list[str]] = {}
    for cell in CELLS:
        groups.setdefault(cell.allowed, []).append(cell.name)
    lines.append("")
    lines.append("the neighbourhood of every cell: the tags a name may pick from it")
    for allowed, names in groups.items():
        order = [tag.name for tag in TAGS if tag.name in allowed]
        lines.extend(textwrap.wrap(", ".join(names), width, initial_indent="  ",
                                   subsequent_indent="    "))
        lines.extend(textwrap.wrap(" ".join(order), width, initial_indent="      ",
                                   subsequent_indent="      "))
    lines.extend(
        wrap(
            "Inside a cell, two tags also jump the queue when the cell allows them: `bass`, "
            "because a technique qualifies the register (`PLUCK BASS` is a bass), and `fx`, "
            "because a place or a noise is not an instrument whatever else the name says."
        )
    )
    # the fold, printed from `CATEGORIES`: the coarse word, the tags under it, and the
    # reason the group is one group.  The sheet keeps printing the fine word — the tag
    # is what a row names — so this section is the second level, not a replacement
    lines.extend(
        [
            "",
            "the coarser words: the eight of a sound library, over the seventeen",
            *wrap(
                "A catalogue searches a coarser level than a voice imitates, and `--type` "
                "takes these words too: `--type struck` is the bells, the mallets and the "
                "percussion in one filter.  The fold follows how the sound leaves the "
                "instrument; a row still prints the fine word."
            ),
        ]
    )
    category_label = max(len(category.name) for category in CATEGORIES) + 2
    tags_width = max(len(", ".join(category.tags)) for category in CATEGORIES) + 2
    for category in CATEGORIES:
        lines.extend(
            textwrap.wrap(
                category.reason, width,
                initial_indent=f"  {category.name:<{category_label}}"
                f"{', '.join(category.tags):<{tags_width}}",
                subsequent_indent=f"  {'':<{category_label}}{'':<{tags_width}}",
            )
        )
    lines.extend(
        [
            "",
            "the words a name is read by",
            *wrap(
                "The dictionary is searched for the tag's own words — the subtype words "
                "first, because a subtype is more specific than its tag — and the order of "
                "the seventeen tags decides the order of the readings, never the position "
                "in the name: `BELL-FLUTE` is a bell, measured at 80.0% against 76.1% for "
                "the head-noun rule."
            ),
        ]
    )
    for tag in TAGS:
        if tag.words:
            lines.extend(
                textwrap.wrap(
                    " ".join(tag.words), width,
                    initial_indent=f"  {tag.name:<{max(len(t.name) for t in TAGS) + 2}}",
                    subsequent_indent=" " * (max(len(t.name) for t in TAGS) + 4),
                )
            )
    lines.extend(
        [
            "",
            "the subtype words, searched before the tag's own",
            *wrap(", ".join(f"{key}" for key in SUBTYPES)),
            "",
            "the confidence, and what each word costs",
        ]
    )
    confidence_label = max(len(word) for word, _ in CONFIDENCE) + 2
    for word, meaning in CONFIDENCE:
        lines.extend(
            textwrap.wrap(
                meaning, width,
                initial_indent=f"  {word:<{confidence_label}}",
                subsequent_indent=" " * (2 + confidence_label),
            )
        )
    if verbose:
        lines.extend(_read_back(width))
    return lines


def reference_lines(quiet: bool = False, width: int = 100) -> list[str]:
    """How a voice is described, in words: the answer of `instrument description`.

    The two halves of one description, and the workflow that produces them: the bytes
    give the **behaviour** (fourteen axes, one phrase), and the behaviour together with
    the name gives the **tag** — which is an imitation, the sound this voice resembles,
    never the sound it *is*.

    Everything that is data is read from it — the seventeen tags with their
    definitions, the fourteen axes, the three confidence words — so the answer
    cannot describe a vocabulary the classifier no longer has.  What is written by
    hand is the shape of the argument: the two lines a sheet prints, the three
    bands of evidence, and what the tag does *not* claim.
    """
    label = 15

    def block(head: str, text: str) -> list[str]:
        out = textwrap.wrap(
            text,
            width,
            initial_indent=f"{head:<{label}}",
            subsequent_indent=" " * label,
        )
        return out or [head]

    if quiet:
        # one row per part of a description — the two lines a sheet prints, the rule
        # behind the phrase, and the sentence that says why.  It was the list
        # of tags, which `instrument sound-type -q` already prints, and two kinds that
        # answer `-q` with the same rows are one kind
        return [
            "SOUND TYPE · the tag the voice imitates, with its subtype and the confidence",
            "BEHAVIOUR · one phrase of what the voice does, in the fourteen axes",
            "rule · which reading of the cell table fired, in that reading's own words",
            "why · the byte behind every adjective, one sentence per group",
        ]

    lines = [
        "how a voice is described, in words",
        "",
        *block("SOUND TYPE", "the tag this voice imitates — never what it is — with "
                             "its subtype, the origin qualifiers and the confidence"),
        *block("BEHAVIOUR", "one phrase of what the voice does, in the axes below"),
        *block("rule", "which reading of the cell table fired, in that reading's own "
                       "words — and, when the name picked another one, both readings"),
        *block("why", "the byte behind every adjective, one sentence per group: "
                      "`dxconvey show voice FILE --slot N --describe`"),
        "",
        "the workflow that produces the two lines",
        *block("  the bytes", "give the fourteen axes below: predicates over the "
                              "operators, the envelopes, the ratios, the LFO and the "
                              "supplement, each with a threshold"),
        *block("  the axes", "give BEHAVIOUR, one phrase: a description that walked the "
                             "fourteen in order would read like a form"),
        *block("  the phrase", "and the name of the voice together give SOUND TYPE.  The "
                               "tag is the profile the axes allow, and the name may "
                               "confirm it or pick another reading — never decide "
                               "against the bytes"),
        "",
        "the three bands of every sentence",
    ]
    for name, text in BANDS:
        lines.extend(block(f"  {name}", text))
    lines += [
        "",
        "the axes of BEHAVIOUR",
        *textwrap.wrap(
            # fourteen axes; the four facts that follow them in the dataclass
            # (`additive`, `low_register`, `bright`, `detuned`) are shortcuts over
            # the same bytes, not axes a phrase walks
            " · ".join(
                item.name for item in fields(Behaviour) if item.default is MISSING
            ),
            width,
            initial_indent="  ",
            subsequent_indent="  ",
        ),
        "",
        "the confidence",
    ]
    for name, text in CONFIDENCE:
        lines.extend(block(f"  {name}", text))
    # the fourth row is the absence, and it is a row of this table because it answers
    # the same question: what the field says.  A word for "empty" would be a word in a
    # vocabulary of sounds, which is one word too many
    lines.extend(
        block(
            "  -",
            "the slot still holds the factory initialisation: there is no sound type, "
            "the row prints `-`, and no --type matches it",
        )
    )
    lines += ["", f"the {len(TAGS)} tags, and what each one means"]
    for tag in TAGS:
        lines.extend(
            textwrap.wrap(
                tag.definition,
                width,
                initial_indent=f"  {tag.name:<13} ",
                subsequent_indent=f"  {'':<13} ",
            )
        )
    return [line.rstrip() for line in lines]


def describe(voice, alg, name: str = "", supplement=None) -> str:
    """One line: ``piano/electric · certain``, the label a sheet would print."""
    return imitate(voice, alg, name, supplement).label


def _evidence(voice, alg, b: Behaviour | None) -> list[str]:
    """The bytes behind the measurement, or the reason none is available."""
    if b is None:
        return ["all routed carriers have output level 0; no sonic measurements are available."]
    features = sounds.features(voice, alg)
    carriers = _carriers(voice, alg)
    modulators = _modulators(voice, alg)
    rates = [operator["eg_rate_1"] for operator in carriers]
    levels = [operator["eg_level_3"] for operator in carriers]
    release = [operator["eg_rate_4"] for operator in carriers]
    last = [operator["eg_level_4"] for operator in carriers]
    names = lambda ops: ", ".join(f"OP{operator['operator']}" for operator in ops)

    ratios = [
        f"{sounds.ratio(operator):.2f}" for operator in carriers if not operator["osc_mode"]
    ]
    fixed = [
        f"{features['fixed_hz'][operator['operator']]:.0f} Hz"
        for operator in carriers
        if operator["osc_mode"]
    ]
    reach = [
        features["fixed_hz"].get(operator["operator"], 0.0) / 261.63
        if operator["osc_mode"]
        else sounds.ratio(operator)
        for operator in modulators
    ]
    top = max(reach) if reach else 0.0

    # "carriers at 5.00, 1 Hz" read as two numbers of the same kind: a ratio is a
    # multiple of the key, a fixed operator does not follow the key at all
    # the same ratio three times ("0.50, 0.50, 0.50 times the key") is one fact
    # said three times: the count is in the density sentence that follows
    places = " and ".join(
        place
        for place in (
            ", ".join(dict.fromkeys(ratios)) + " times the key" if ratios else "",
            ", ".join(dict.fromkeys(fixed)) + " fixed (not the key)" if fixed else "",
        )
        if place
    )

    body_note = ""
    if b.body == "swell":
        body_note = (
            ", a slow attack that dies away"
            if max(levels) == 0
            else ", a slow attack that settles into the level"
        )
    fixed_modulators = [
        f"{features['fixed_hz'][operator['operator']]:.0f} Hz"
        for operator in modulators
        if operator["osc_mode"]
    ]
    if modulators:
        spectrum_note = (
            f" The highest modulator reaches {top:.2f} times the key, so {b.brightness}."
        )
        if fixed_modulators:
            spectrum_note += f" Fixed modulators sit at {', '.join(fixed_modulators)}."
    else:
        spectrum_note = " No modulator, so there is no brightness to measure."
    sentences = [
        f"the envelope: attack {b.attack} (carrier R1 {min(rates)} of 99), body "
        f"{b.body}{body_note} (L3 {max(levels)} of 99), release {b.release} "
        f"(R4 {min(release)}, L4 {max(last)}).",
        f"the spectrum: carriers at {places or 'none audible'}." + spectrum_note,
        f"the density: {b.density}, "
        f"{len(carriers)} carrier{'' if len(carriers) == 1 else 's'} "
        f"({names(carriers) or 'none'})"
        + (
            f" and {len(modulators)} modulator"
            f"{'' if len(modulators) == 1 else 's'}."
            if modulators
            else ", no modulators."
        ),
    ]
    if b.lfo_motion != "static":
        sentences.append(
            f"the LFO: a {features['lfo_wave']} at speed {voice.lfo_speed} with a delay "
            f"of {voice.lfo_delay} — {b.lfo_motion}, {b.lfo_shape}, {b.lfo_arrival}."
        )
    if b.pitch_arc != "static":
        sentences.append(
            f"the pitch arc: the pitch EG levels {tuple(voice.pitch_eg_levels)} at rates "
            f"{tuple(voice.pitch_eg_rates)} — {b.pitch_arc}."
        )
    elif voice.pitch_eg_levels and voice.pitch_eg_levels[0] != 50:
        sentences.append(
            f"the pitch arc: the pitch EG holds all four levels at {voice.pitch_eg_levels[0]}"
            " — static: a constant offset, a transposition and not an arc."
        )
    sentences.append(
        f"the timbre path: {b.timbre}, "
        + (
            f"the modulators ending at L3 "
            f"{min(operator['eg_level_3'] for operator in modulators)} against the "
            f"carriers' {min(levels)}."
            if modulators
            else "no modulator, so no path to follow."
        )
    )
    sentences.append(
        f"the feedback: {b.feedback} ({voice.feedback} of 7), the layering {b.layering}."
    )
    if b.touch:
        sentences.append(
            "the touch: "
            + ", ".join(TOUCH_NAMES.get(tag, tag) for tag in sorted(b.touch))
            + "."
        )
    else:
        sentences.append("the touch: nothing follows the velocity or a controller.")
    return sentences


def describe_voice(bundle, voice) -> str:
    """The narrative of one voice: the tag, the phrase, and the bytes behind it."""
    alg = algorithms.by_number(voice.algorithm + 1)
    guess = imitate(voice, alg, voice.name, supplement=bundle.supplement_for(voice))
    blocks: list[tuple[str | None, str]] = [
        ("sound type", guess.label),
        (None, guess.behaviour_phrase()),
    ]
    if guess.reason:
        # the rule that chose the tag, one line above the bytes that fired it: `why`
        # says which byte carries each adjective, this says which reading of the table
        # the voice fell in, and whether the name confirmed it or picked another one.
        # Without it a reader asking "why is this a bell?" gets the evidence and not
        # the rule
        blocks.extend([(None, ""), ("rule", guess.reason)])
    lines = [dx7.voice_heading(voice), "", *sounds.render(blocks)]
    # Blank section separators are empty lines, never padded value rows.
    lines = [line.rstrip() for line in lines]
    lines.extend(["", "why", *_description_evidence(voice, alg, guess.behaviour)])
    lines.extend(["", *_description_limits()])
    return "\n".join(lines)


def _description_limits() -> list[str]:
    return sounds.render([
        ("limits", "parameter-based description, not a listening test."),
        (None, "Controller EG bias has not been measured in level steps."),
        (None, "Brightness and density are parameter proxies, not acoustic "
         "measurements; no brightness-in-dB result is available."),
    ])


def _description_evidence(voice, alg, behaviour) -> list[str]:
    """Lay out the shared evidence as named axes, without changing the verdicts."""
    sentences = _evidence(voice, alg, behaviour)
    if behaviour is None:
        return sounds.render([("  data", sentences[0])])
    labels = {
        "the envelope": "envelope", "the spectrum": "spectrum",
        "the density": "density", "the LFO": "LFO",
        "the pitch arc": "pitch", "the timbre path": "timbre",
        "the touch": "touch",
    }
    blocks = []
    for sentence in sentences:
        axis, _, text = sentence.partition(": ")
        if axis == "the feedback":
            blocks.extend([
                ("  feedback", f"{behaviour.feedback} ({voice.feedback} of 7)."),
                ("  layering", f"{behaviour.layering} within this voice."),
            ])
        else:
            blocks.append(("  " + labels[axis], text))
    return sounds.render(blocks)


def describe_performance(bundle, perf) -> str:
    """The narrative of a performance: the layout, one block per sounding layer.

    The voices a performance names can be **absent**: a performance bank alone, or the
    record of the edit buffer, carries the settings and no voice at all, and the
    narrative must not read ``voice_a.name`` of a `None`, which would be a traceback for
    every file of that shape.  A missing voice is named by the slot the record points
    at, which is what the row of `show performance` prints.
    """
    voice_a = bundle.voice_at(perf.voice_a + 1)
    voice_b = bundle.voice_at(perf.voice_b + 1) if perf.layer_mode else None

    def name(voice, slot: int) -> str:
        return voice.name if voice is not None else (
            f"the voice of slot {slot} (not in this dump)"
        )

    if perf.layer_mode == 0:
        scene = f"one voice, alone: {name(voice_a, perf.voice_a + 1)}"
    elif perf.layer_mode == 1:
        scene = (
            f"two voices on every key: {name(voice_a, perf.voice_a + 1)} and "
            f"{name(voice_b, perf.voice_b + 1)}"
        )
    else:
        scene = (
            f"a split at {dx7.note_name(perf.split_point)}: "
            f"{name(voice_a, perf.voice_a + 1)} below it, "
            f"{name(voice_b, perf.voice_b + 1)} from there up"
        )

    lines = [dx7.performance_heading(perf), "", *sounds.render([("layout", scene)])]
    if perf.layer_mode == 1:
        lines.extend(sounds.render([(None, f"performance detune {perf.dual_detune}")]))
    guesses = {}
    for label, voice in (("A", voice_a), ("B", voice_b)):
        if voice is None:
            continue
        alg = algorithms.by_number(voice.algorithm + 1)
        guess = imitate(voice, alg, voice.name, supplement=bundle.supplement_for(voice))
        guesses[label] = (voice, alg, guess)
        lines.extend(["", *sounds.render([
            (f"voice {label}", guess.label), (None, guess.behaviour_phrase()),
        ])])

    for label, (voice, alg, guess) in guesses.items():
        lines.extend(["", f"why {label}", *_description_evidence(voice, alg, guess.behaviour)])
    lines.extend(["", *_description_limits()])
    return "\n".join(lines)
