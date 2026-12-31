"""The data of the sound taxonomy: the dictionary, the axes, the cells, the words.

Everything here is **declaration** — no computation and no reading of a file: the
seventeen tags with their definitions, subtypes and words; the origin qualifiers; the
thresholds of the behaviour model; the fourteen axes with the rule of every word; the
twenty cells of the tag table with the neighbourhoods a name may pick from; the
confidence words and the three bands of evidence.

The code that *uses* it is `dxconvey/taxonomy.py`: the arithmetic that measures an axis
on a voice, the decision that turns a cell and a name into a tag, the matching of a name
and the sheets that print the result — and it re-exports these names, so `taxonomy.TAGS`
and `taxonomy.CELLS` still answer.  The split is a division of labour, not a fence: the
sheets format the same constants the functions compare against, and every cell is checked
against `_readings()` by `tests/test_taxonomy.py`.

A second copy of this table would be a second truth.  It lives here once, and the code
beside it is its only reader.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import sounds


# The dictionary: 17 imitation tags, each with its subtypes and its words
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Tag:
    """One imitation tag: what a musician would look under."""

    name: str
    definition: str
    subtypes: tuple[str, ...]
    words: tuple[str, ...]


TAGS: tuple[Tag, ...] = (
    Tag(
        "piano",
        "a piano, acoustic or electric, or a toy one",
        ("acoustic", "electric", "toy"),
        ("PIANO", "PNO", "GRAND", "RHODES", "EPIANO", "HONKY", "UPRIGHT", "WURLY", "WURLI", "CP70"),
    ),
    Tag(
        "keys",
        "a keyboard instrument that is not a piano: clav, harpsichord",
        ("clav", "harpsichord"),
        ("CLAV", "CLAVI", "CLAVINET", "HARPSICH", "HARPSICHORD", "HARPSI", "CEMBALO", "CEMBAL"),
    ),
    Tag(
        "organ",
        "a sustained keyboard of pipes, drawbars or reeds",
        ("drawbar", "pipe", "accordion"),
        ("ORGAN", "ORG", "PIPES", "PIPE", "B3", "DRAWBAR", "CHURCH", "ACCORDION", "CALIOPE", "HAMMOND"),
    ),
    Tag(
        "bell",
        "a struck object that rings: bell, chime, gong, glockenspiel",
        ("tubular", "chime", "glockenspiel", "celesta"),
        ("BELL", "CHIME", "GONG", "CARILLON", "GLOCK", "GLOKENSPL", "CELESTA", "MUSICBOX"),
    ),
    Tag(
        "mallet",
        "a tuned bar or plate struck by a mallet: marimba, vibes, xylophone",
        ("marimba", "vibes", "xylophone", "kalimba"),
        ("MARIMBA", "VIBE", "VIBES", "VIBRAPHONE", "XYLO", "XYLOPHONE", "KALIMBA", "MALLET", "MALLT", "GLOCK"),
    ),
    Tag(
        "percussion",
        "a struck drum, cymbal, block or shaker",
        ("drum", "metal", "noise", "block", "timpani", "steel"),
        ("DRUM", "PERC", "PRC", "AGOGOBELL", "SAMBA", "TIMPANI", "TIMBALES", "TIMBALE", "CONGA", "BONGO", "TABLA", "TOM", "SNARE", "KICK", "CLAP", "HAT", "CYMBAL", "CRASH", "RIDE", "GONG", "BLOCK", "CLAVE", "CASTANET", "TAMB", "TAMBOURIN", "SHAKER", "MARACAS", "CABASA", "GUIRO", "QUIJADA", "TRIANGLE", "STEELDRUM", "TAIKO", "GRANCASSA", "SIDESTICK", "FLEXATONE", "SLEIGHBELL", "WINDCHIME", "AGOGO", "COWBELL", "WOODBLOCK", "SDRUM", "BDRUM"),
    ),
    Tag(
        "pluck",
        "a plucked or struck string: guitar, harp, lute, sitar, koto",
        ("guitar", "harp", "lute", "sitar", "koto", "banjo"),
        ("GUITAR", "GTR", "GUIT", "HARP", "LUTE", "SITAR", "KOTO", "BANJO", "MANDOLIN", "MANDLIN", "PIZZ", "UKULELE", "UKLELE", "DULCIMER", "BALALAIKA", "NYLON", "FRETLESS", "PLUCK", "PLUK", "THUMBPICK", "BAKKET", "SYAMISEN", "TAISHOKOTO", "ZIMBALON"),
    ),
    Tag(
        "bass",
        "a bass register: electric, acoustic or synth",
        ("electric", "acoustic", "synth", "sub"),
        ("BASS", "BS", "SUB", "BASSES", "ODDBASS", "HARDBASS", "SYNBASS"),
    ),
    Tag(
        "strings",
        "bowed strings, solo or in section",
        ("solo", "ensemble", "cello", "violin", "viola", "pizzicato"),
        ("STRINGS", "STRING", "STRG", "STG", "STRGS", "STR", "CELLO", "VIOLIN", "VIOLA", "ORCHESTRA", "ORCH", "ENSEMBLE", "ENS", "SECTION", "TREMOLO", "BOW", "CONBASS", "PIZZICATO"),
    ),
    Tag(
        "brass",
        "a brass instrument or a brass section",
        ("trumpet", "horn", "trombone", "tuba", "section", "synth"),
        ("BRASS", "BRS", "TRUMPET", "TRUMP", "HORN", "TROMBONE", "TBONE", "TUBA", "FLUGEL", "SYNBRASS", "SYNBRS", "BTRUMPET", "BRASSHORNS"),
    ),
    Tag(
        "reed",
        "a reed instrument: sax, oboe, clarinet, bassoon",
        ("sax", "oboe", "clarinet", "bassoon"),
        ("SAX", "OBOE", "CLARINET", "BASSOON", "HARMONICA", "HRMNCA", "ENGLISHHORN", "BAGPIPE", "SHAW", "SHANAI", "REED"),
    ),
    Tag(
        "pipe",
        "a flute or whistle: air, not a reed",
        ("flute", "piccolo", "pan", "whistle", "ocarina"),
        ("FLUTE", "FLT", "PICCOLO", "WHISTLE", "WHISL", "PANFLUTE", "PAN", "RECORDER", "OCARINA", "SHAKUHACHI", "SHAKUHACH", "WOOFLUTE", "TOYFLUTE", "BAMBOO", "QUENA"),
    ),
    Tag(
        "voice",
        "a human voice, solo or in choir",
        ("choir", "solo", "vox"),
        ("VOICE", "VOICES", "VOX", "CHOIR", "CHORUS", "OOH", "AAH", "VOCAL", "FVOICE", "ALTVOX", "FEMALE", "MALE"),
    ),
    Tag(
        "lead",
        "a monophonic synth line in front",
        ("saw", "square", "mono", "solo"),
        ("LEAD", "SYNLEAD", "SOLO", "MONO", "SAWLEAD", "REEDLEAD", "RESOLEAD"),
    ),
    Tag(
        "pad",
        "a held background of chords",
        ("warm", "sweep", "texture", "drone"),
        ("PAD", "SWEEP", "TEXTURE", "ATMOS", "AMBIENT", "WARM", "DRONE", "STRINGMACHINE"),
    ),
    Tag(
        "fx",
        "noise, a transition, a hit or a place: no instrument",
        ("noise", "texture", "hit", "transition", "space"),
        ("FX", "EFFECT", "NOISE", "NOIS", "SPACE", "RAIN", "WIND", "TRAIN", "TAKE", "LASER", "EXPLOSION", "WATER", "WATERDROP", "BUBBLE", "WASP", "STING", "HIT", "IMPACT", "SCIFI", "TAKEOFF", "ERUPT", "STORM", "BIRD", "GLASS", "SHIMMER", "SIREN", "HELICOPTER", "INSECT", "SCRATCH", "ROARING", "SPOON", "SLEDGE", "TROPICBIRD", "AMBULANCE", "POLICE"),
    ),
    Tag(
        "synth",
        "no acoustic referent: the sound is the synthesis",
        (),
        ("SYNTH", "SYN", "DIGI", "DIGITAL", "FM", "ANALOG", "MOOG", "PROPHET", "PPG", "JUNO", "OBERHEIM"),
    ),
)


BY_NAME: dict[str, Tag] = {tag.name: tag for tag in TAGS}


# The fold: the coarser words a catalogue searches, over the seventeen tags
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Category:
    """One of the eight coarse words: a family of tags, and why they are one family.

    The seventeen tags are the fine level — what a voice imitates — and they are read
    one voice at a time, so they are as many as the imitation needs.  A reader coming
    from a sound library searches a coarser level: *the struck things*, *the blown
    ones*.  The fold follows **how the sound leaves the instrument**, which is the one
    axis that covers all seventeen without pretending that an organ and a guitar are
    the same family.  Two tags are the coarse word already — `bass` is a register and
    not a family — so their group holds that tag alone: the fold is not obliged to
    invent a word where the tag is already as coarse as the catalogue goes.
    """

    name: str
    tags: tuple[str, ...]
    reason: str


CATEGORIES: tuple[Category, ...] = (
    Category(
        "keyed",
        ("piano", "keys", "organ"),
        "a keyboard under the hands, and a body that rings: the sound follows the key",
    ),
    Category(
        "struck",
        ("bell", "mallet", "percussion"),
        "something is hit, and the strike is the sound",
    ),
    Category(
        "plucked",
        ("pluck",),
        "a string pinched or picked, and the finger lets it ring",
    ),
    Category(
        "bowed",
        ("strings",),
        "a string driven by friction, so the note can swell after it starts",
    ),
    Category(
        "blown",
        ("brass", "reed", "pipe"),
        "a column of air, driven by a lip, a reed or an edge",
    ),
    Category(
        "sung",
        ("voice",),
        "a throat: the only family whose resonator is a body and a word",
    ),
    Category(
        "synthetic",
        ("lead", "pad", "fx", "synth"),
        "no acoustic referent at all, which is what the lead, the pad and the effect have",
    ),
    Category(
        "bass",
        ("bass",),
        "a register rather than a family: the one coarse word that is the tag itself",
    ),
)


#: The words of each subtype, keyed ``tag/subtype``.  A subtype is printed beside
#: the tag (``piano/electric``) and is taken from the name only: the bytes do not
#: distinguish an acoustic piano from an electric one by construction.
SUBTYPES: dict[str, tuple[str, ...]] = {
    "piano/acoustic": ("GRAND", "UPRIGHT", "ACOUSTIC", "HONKY", "TOYPIANO"),
    "piano/electric": ("RHODES", "EPIANO", "WURLY", "WURLI", "CP70", "TACK", "ELECTRICPIANO"),
    "piano/toy": ("TOYPIANO", "TOY"),
    "keys/clav": ("CLAV", "CLAVI", "CLAVINET"),
    "keys/harpsichord": ("HARPSICH", "HARPSICHORD", "HARPSI", "CEMBALO", "CEMBAL"),
    "organ/drawbar": ("DRAWBAR", "B3", "HAMMOND"),
    "organ/pipe": ("PIPES", "PIPE", "CHURCH", "CALIOPE"),
    "organ/accordion": ("ACCORDION",),
    "bell/tubular": ("TUBBELL", "TUBBELLS", "TUBULAR"),
    "bell/chime": ("CHIME", "MUSICBOX"),
    "bell/glockenspiel": ("GLOCK", "GLOKENSPL"),
    "bell/celesta": ("CELESTA",),
    "mallet/marimba": ("MARIMBA",),
    "mallet/vibes": ("VIBE", "VIBES", "VIBRAPHONE"),
    "mallet/xylophone": ("XYLO", "XYLOPHONE"),
    "mallet/kalimba": ("KALIMBA",),
    "percussion/drum": ("DRUM", "SNARE", "TOM", "KICK", "CONGA", "BONGO", "TABLA", "TAIKO"),
    "percussion/metal": ("CYMBAL", "CRASH", "RIDE", "GONG", "TRIANGLE", "COWBELL", "SLEIGHBELL", "AGOGO", "AGOGOBELL", "SAMBA"),
    "percussion/noise": ("HAT", "SHAKER", "MARACAS", "CABASA", "GUIRO", "QUIJADA", "TAMB", "TAMBOURIN", "CLAP", "SIDESTICK"),
    "percussion/block": ("BLOCK", "CLAVE", "CASTANET", "WOODBLOCK"),
    "percussion/timpani": ("TIMPANI", "TIMBALES", "TIMBALE"),
    "percussion/steel": ("STEELDRUM",),
    "pluck/guitar": ("GUITAR", "GTR", "GUIT", "NYLON"),
    "pluck/harp": ("HARP", "DULCIMER"),
    "pluck/lute": ("LUTE", "DULCIMER"),
    "pluck/koto": ("KOTO",),
    "pluck/banjo": ("BANJO", "MANDOLIN", "BALALAIKA", "BAKKET", "SYAMISEN", "TAISHOKOTO", "ZIMBALON"),
    "pluck/sitar": ("SITAR", "KOTO", "BANJO", "MANDOLIN", "BALALAIKA"),
    "bass/electric": ("EBASS",),
    "bass/acoustic": ("WOODBASS", "DB", "UPRIGHT", "ACOUSTICBASS"),
    "bass/synth": ("SYNBASS", "BS"),
    "bass/sub": ("SUB",),
    "strings/solo": ("SOLO",),
    "strings/ensemble": ("ENSEMBLE", "ENS", "SECTION", "ORCHESTRA", "ORCH"),
    "strings/cello": ("CELLO",),
    "strings/violin": ("VIOLIN",),
    "strings/viola": ("VIOLA",),
    "strings/pizzicato": ("PIZZ", "PIZZICATO"),
    "brass/trumpet": ("TRUMPET", "TRUMP"),
    "brass/horn": ("HORN",),
    "brass/trombone": ("TROMBONE", "TBONE"),
    "brass/tuba": ("TUBA",),
    "brass/section": ("BRASSHORNS", "SECTION"),
    "brass/synth": ("SYNBRASS", "SYNBRS"),
    "reed/sax": ("SAX",),
    "reed/oboe": ("OBOE", "ENGLISHHORN"),
    "reed/clarinet": ("CLARINET",),
    "reed/bassoon": ("BASSOON",),
    "reed/harmonica": ("HARMONICA", "HRMNCA"),
    "pipe/flute": ("FLUTE", "FLT"),
    "pipe/piccolo": ("PICCOLO",),
    "pipe/pan": ("PANFLUTE", "PAN"),
    "pipe/whistle": ("WHISTLE", "WHISL"),
    "pipe/ocarina": ("OCARINA",),
    "voice/choir": ("CHOIR", "CHORUS"),
    "voice/solo": ("SOLO",),
    "voice/vox": ("VOX", "FVOICE", "ALTVOX"),
    "lead/saw": ("SAWLEAD", "SAW"),
    "lead/square": ("SQUARE", "SQR"),
    "lead/mono": ("MONO",),
    "lead/solo": ("SOLO",),
    "pad/warm": ("WARM",),
    "pad/sweep": ("SWEEP",),
    "pad/texture": ("TEXTURE", "ATMOS", "AMBIENT"),
    "pad/drone": ("DRONE",),
    "fx/noise": ("NOISE", "NOIS"),
    "fx/hit": ("HIT", "IMPACT"),
    "fx/transition": ("RISER", "DROP"),
    "fx/space": ("SPACE", "RAIN", "WIND", "STORM", "BIRD"),
    "fx/texture": ("TEXTURE", "ATMOS", "AMBIENT"),
}

#: The bytes' subtype of one tag that a name-picked tag never inherits, although both
#: keys exist: the word names two sounds.  The bytes' ``piano/electric`` is the
#: electro-mechanical piano, and ``bass/electric`` is an electric bass.
HOMONYM_SUBTYPES: frozenset[tuple[str, str]] = frozenset({
    ("piano/electric", "bass/electric"),
})


#: The origin qualifiers: the machine the name evokes, never a category.
ORIGINS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("electro-mechanical", ("RHODES", "WURLY", "WURLI", "CLAVINET", "CP70", "PIANET", "TACK")),
    ("analog", ("ANALOG", "ANLG", "MOOG", "PROPHET", "JUNO", "OBERHEIM", "OB-", "MINIMOOG", "CS80", "ARP", "BRUTE")),
    ("digital", ("DIGITAL", "DIGI", "FM", "PPG", "DX7", "DX", "WAVE", "SAMPLE", "M1", "D50")),
    ("acoustic", ("ACOUSTIC", "GRAND", "UPRIGHT", "NYLON")),
)

#: The prefixes a compound name is split on: `SYNBRASS` is `SYN` + `BRASS`.
MODIFIERS: tuple[str, ...] = (
    "SYN", "E", "ELEC", "ELECTRIC", "DIGI", "DIGITAL", "ANALOG", "HARD", "SOFT",
    "WOOD", "WOODEN", "STEEL", "TUB", "TUBULAR", "ORCH", "MUTE", "LOG", "METAL",
    "SAW", "WARM", "DARK", "BRIGHT", "BIG", "FAT", "NEW", "OLD", "CRYSTAL",
    "CHINA", "TEMPLE", "HAND", "BOW", "BOWING", "PLUCK", "PLUK", "GLASS",
    "MELODY", "SILVER", "STONE", "MALT", "AGOGO", "FLEX", "WIND", "CHIME",
    "CHORUS", "ANA", "SYNTH", "CRASH", "TOM", "TAIKO", "BRASS",
)

#: Whole-token abbreviations of the factory vocabulary.
ABBREVIATIONS: dict[str, str] = {
    "STRG": "STRING", "STG": "STRING", "STRGS": "STRING", "STR": "STRING",
    "BRS": "BRASS", "GT": "GUITAR", "GTR": "GUITAR", "GUIT": "GUITAR",
    "PNO": "PIANO", "ORG": "ORGAN", "PERC": "PERCUSSION", "PRC": "PERCUSSION",
    "BS": "BASS", "VIB": "VIBES", "VIBE": "VIBES", "HRMNCA": "HARMONICA",
    "TBN": "TROMBONE", "FLT": "FLUTE", "ENS": "ENSEMBLE", "ORCH": "ORCHESTRA",
    "SYN": "SYNTH", "ANLG": "ANALOG", "DIGI": "DIGITAL", "EP": "EPIANO",
    "TUB": "TUBULAR", "CLAV": "CLAVINET", "HARPSI": "HARPSICHORD",
    "HARPSICH": "HARPSICHORD", "XYLO": "XYLOPHONE", "PERC": "PERCUSSION",
    "SYNBRS": "SYNBRASS", "WHISL": "WHISTLE", "SDRUM": "SNARE", "EPNO": "EPIANO",
    "PF": "EPIANO", "HARMO": "HARMONICA",
}


#: The thresholds of the behaviour model, each in **one** place: the function that
#: chooses the word and the sheet that explains the word read the same number, so the
#: page cannot describe a rule the classifier does not apply.  `docs/tool/sound-taxonomy.md`
#: is written from `AXES`, and `tests/test_taxonomy.py` checks that the words of the
#: sheet are exactly the words the functions can return.
ATTACK_INSTANT = 60        # attack: R1 at or above — the note starts at once
ATTACK_SLOW = sounds.SLOW_ATTACK  # attack: R1 below — a slow arrival
BODY_HELD = 45             # body: L3 at or above — the note holds while the key is down
RELEASE_LONG = 30          # release: R4 at or below — a long tail
RELEASE_SHORT = 60         # release: R4 at or above — a short one
BRIGHTNESS_DARK = 2        # brightness: the highest modulator ratio below
BRIGHTNESS_BALANCED = 5    # …below; and below BRIGHTNESS_BRIGHT the next word
BRIGHTNESS_BRIGHT = 10
DENSITY_PAIR = 2           # density: carriers equal to … a pair
DENSITY_RICH = 4           # …up to; above, dense
LFO_DELAY_DELAYED = 30     # lfo_arrival: the delay up to; above, late
FEEDBACK_STRONG = 3        # feedback: the amount at or above
PITCH_BLIP_RATE = 60       # pitch_arc: the first rate of a blip


# --------------------------------------------------------------------------
# The law of each axis: the sheet `instrument behaviour` prints
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Axis:
    """One of the fourteen axes: what it measures, and the rule of every word.

    The functions above choose the word; this is the *statement* of the same rule, and
    the two are checked against each other (`tests/test_taxonomy.py`): every word here
    is a word a function can return, and every word a function returns is here.  The
    numbers are the constants, never typed twice.
    """

    name: str
    question: str
    measure: str
    words: tuple[tuple[str, str], ...]


AXES: tuple[Axis, ...] = (
    Axis(
        "attack",
        "how the note arrives",
        "the smallest R1 (rate 1) of the carriers that sound",
        (
            ("instant", f"R1 {ATTACK_INSTANT} or more"),
            ("fast", f"R1 from {ATTACK_SLOW} to {ATTACK_INSTANT - 1}"),
            ("slow", f"R1 below {ATTACK_SLOW}"),
        ),
    ),
    Axis(
        "body",
        "what the note does while the key is down",
        "the largest L3 (level 3) of the carriers, and the attack",
        (
            ("swell", "the attack is slow: the note arrives and settles, whatever L3 does"),
            ("one_shot", f"L3 is 0: the note dies by itself, the level reaching zero"),
            ("held", f"L3 from {BODY_HELD} to 99: the note holds while the key is down"),
            ("decaying", f"L3 from 1 to {BODY_HELD - 1}: the note falls but does not reach silence"),
        ),
    ),
    Axis(
        "release",
        "how the note ends after the key is up",
        "L4 and the smallest R4 (rate 4) of the carriers",
        (
            ("infinite", "any L4 is above 0: the note never stops on its own"),
            ("long", f"R4 {RELEASE_LONG} or less"),
            ("medium", f"R4 from {RELEASE_LONG + 1} to {RELEASE_SHORT - 1}"),
            ("short", f"R4 {RELEASE_SHORT} or more"),
        ),
    ),
    Axis(
        "spectrum",
        "whether the partials are whole multiples of the key",
        "the ratio of every sounding operator, and the fixed-frequency ones; "
        f"{sounds.INHARMONIC_CENTS} cents is the line between out of tune and another partial",
        (
            ("harmonic", "every operator is a whole multiple of the key (0.5, 1, 2, …)"),
            ("inharmonic", "an operator is off a whole multiple, or a sounding carrier sits on "
                           f"an audible fixed frequency ({sounds.FIXED_AUDIBLE_HZ} Hz or more) "
                           "and another operator is a whole multiple"),
            ("fixed", "every sounding carrier is on a fixed frequency, no operator is a whole "
                      f"multiple or off one, and the feedback is below {FEEDBACK_STRONG}"),
            ("noise", "the same, with the feedback at "
                      f"{FEEDBACK_STRONG} or more: no pitch reference at all"),
        ),
    ),
    Axis(
        "brightness",
        "how far the modulators reach",
        "the highest modulator ratio; a fixed modulator is divided by middle C (261.63 Hz), "
        "because what matters is where its sidebands land",
        (
            ("none", "there is no modulator: nothing reaches at all"),
            ("dark", f"the ratio is below {BRIGHTNESS_DARK}"),
            ("balanced", f"from {BRIGHTNESS_DARK} to {BRIGHTNESS_BALANCED - 1}"),
            ("bright", f"from {BRIGHTNESS_BALANCED} to {BRIGHTNESS_BRIGHT - 1}"),
            ("very bright", f"{BRIGHTNESS_BRIGHT} or more"),
        ),
    ),
    Axis(
        "density",
        "how many layers a single note has",
        "the number of carriers that sound",
        (
            ("thin", "one carrier"),
            ("pair", f"{DENSITY_PAIR} carriers"),
            ("rich", f"{DENSITY_PAIR + 1} to {DENSITY_RICH} carriers"),
            ("dense", f"more than {DENSITY_RICH} carriers"),
        ),
    ),
    Axis(
        "lfo_motion",
        "what the LFO does to the sound",
        "the LFO waveform, its speed, and what it is routed to — pitch, amplitude or both",
        (
            ("static", "no LFO routed, or the LFO has no destination that sounds"),
            ("tremolo", "the amplitude only: a pulsing volume"),
            ("drift", "the pitch, slowly: it sags and wanders"),
            ("vibrato", "the pitch, fast: a musical vibrato"),
            ("random", "the sample & hold waveform: random steps"),
        ),
    ),
    Axis(
        "pitch_arc",
        "the shape of the pitch envelope",
        "the four pitch EG levels, and the first rate",
        (
            ("static", "the four levels are equal: no move — a constant offset is a "
                       "transposition, not an arc"),
            ("blip", f"the first rate is {PITCH_BLIP_RATE} or more and the last two levels are at "
                     "50: an excursion that comes back"),
            ("rise", "the last level is above the first: the pitch climbs"),
            ("fall", "the last level is below the first: the pitch drops"),
            ("glide", "the last level equals the first and the EG is not at rest: a slow move"),
        ),
    ),
    Axis(
        "lfo_shape",
        "the shape of the modulation",
        "the LFO waveform, when the LFO moves at all",
        (
            ("none", "the LFO is static: there is no shape"),
            ("smooth", "sine or triangle"),
            ("pulse", "square"),
            ("ramp", "saw up or saw down"),
            ("stepped", "sample & hold"),
        ),
    ),
    Axis(
        "lfo_arrival",
        "when the modulation arrives",
        "the LFO delay of the voice",
        (
            ("none", "the LFO is static"),
            ("immediate", "the delay is 0"),
            ("delayed", f"the delay is 1 to {LFO_DELAY_DELAYED}"),
            ("late", f"the delay is above {LFO_DELAY_DELAYED}"),
        ),
    ),
    Axis(
        "feedback",
        "how hard the operator feeds back on itself",
        "the feedback amount of the algorithm",
        (
            ("none", "0"),
            ("mild", f"1 to {FEEDBACK_STRONG - 1}"),
            ("strong", f"{FEEDBACK_STRONG} or more"),
        ),
    ),
    Axis(
        "timbre",
        "which way the timbre moves while the note sounds",
        "L3 against L1, of the modulators and of the carriers",
        (
            ("static", "nothing moves, or there is no modulator"),
            ("opening", "a modulator ends (L3) above where it started (L1): the sound brightens"),
            ("closing", "a modulator ends below the smallest carrier's L3: the sound darkens"),
        ),
    ),
    Axis(
        "layering",
        "the layers and their tuning",
        "the detune and the unison of the operators",
        (
            ("single", "one layer, nothing detuned"),
            ("layered", "two or more layers, in tune"),
            ("detuned", "two or more layers, detuned against each other"),
        ),
    ),
    Axis(
        "touch",
        "what the player can move while the note sounds",
        "the key velocity sensitivity of the operators, and the controllers of the DX7II "
        "supplement — a set, because a voice can route more than one",
        (
            ("velocity", "an operator has a key velocity sensitivity above 0"),
            ("after touch", "the supplement routes after touch to pitch, amplitude or EG bias"),
            ("mod wheel", "the supplement routes the mod wheel"),
            ("breath", "the supplement routes breath"),
            ("none", "nothing of the above: an empty set"),
        ),
    ),
)


# --------------------------------------------------------------------------
# The table of the tag: the cells `instrument sound-type` prints
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Cell:
    """One cell of the table behind the tag: when it is reached, and what it reads.

    The **claim** of the sheet, and it is checked against the code: every cell carries
    the axis values that reach it (`probe`) and what it says the bytes answer there —
    `tests/test_taxonomy.py` builds a `Behaviour` from the probe and asks `_readings()`
    whether the claim holds, for every cell.  The sentences are the code's own words,
    compared character for character: a sheet that drifts from the table fails a test
    instead of misleading a reader.
    """

    name: str
    when: str
    probe: dict
    first: tuple[str, str | None, str]
    allowed: frozenset[str]

    @property
    def tag(self) -> str:
        return self.first[0]

    @property
    def sentence(self) -> str:
        return self.first[2]


#: The neighbourhoods, named once: several cells allow the same set of tags.
_NOISY = frozenset({"bell", "mallet", "percussion", "fx"})
_STRUCK = frozenset({"bell", "mallet", "percussion"})
_INHARMONIC_HIT = frozenset(
    {"bell", "mallet", "percussion", "piano", "pluck", "bass", "voice", "reed", "pipe", "fx"}
)
_HARMONIC_HIT = frozenset(
    {"piano", "keys", "mallet", "pluck", "percussion", "bell", "bass", "pad", "brass",
     "strings", "lead", "pipe", "reed", "fx"}
)
_SLOW = frozenset(
    {"pad", "strings", "reed", "pipe", "voice", "fx", "bell", "mallet", "organ",
     "percussion", "pluck"}
)
_DECAYING = frozenset(
    {"piano", "keys", "mallet", "bell", "pluck", "bass", "pad", "lead", "strings", "voice",
     "percussion", "fx", "synth"}
)
_HELD = frozenset(
    {"organ", "brass", "strings", "reed", "pipe", "voice", "lead", "pad", "bass", "piano",
     "keys", "bell", "mallet", "percussion", "fx", "synth"}
)

#: The cells, in the order `_readings()` tests them: the first that matches decides what
#: the bytes answer, and the neighbourhood of tags a name may pick from.
CELLS: tuple[Cell, ...] = (
    Cell(
        "noise · short",
        "no pitch reference at all, and a struck or a short body",
        {"spectrum": "noise", "body": "one_shot"},
        ("percussion", "noise", "no pitch reference and a struck, short body"),
        _NOISY,
    ),
    Cell(
        "noise · held",
        "no pitch reference at all, over a body that does not stop",
        {"spectrum": "noise", "body": "held", "attack": "fast"},
        ("fx", "noise", "no pitch reference over a held body"),
        _NOISY,
    ),
    Cell(
        "one shot · fixed",
        "the level reaches zero, and the carriers sit on fixed frequencies",
        {"body": "one_shot", "spectrum": "fixed", "attack": "fast"},
        ("percussion", "metal", "a fixed carrier and an instant decay: a hit"),
        _STRUCK,
    ),
    Cell(
        "one shot · inharmonic · rings",
        "the level reaches zero, the partials are not whole multiples, and the note rings on",
        {"body": "one_shot", "spectrum": "inharmonic", "attack": "fast", "release": "long"},
        ("bell", None, "inharmonic partials that ring after the strike"),
        _INHARMONIC_HIT,
    ),
    Cell(
        "one shot · inharmonic · short",
        "the same, with a note that stops at once",
        {"body": "one_shot", "spectrum": "inharmonic", "attack": "fast", "release": "short"},
        ("percussion", "metal", "inharmonic and short: struck metal"),
        _INHARMONIC_HIT,
    ),
    Cell(
        "one shot · harmonic",
        "the level reaches zero and the partials are whole multiples",
        {"body": "one_shot", "spectrum": "harmonic", "attack": "fast"},
        ("pluck", None, "harmonic one-shot that rings: a plucked or struck string"),
        _HARMONIC_HIT,
    ),
    Cell(
        "slow arrival · inharmonic",
        "a slow attack, and the partials are not whole multiples",
        {"body": "swell", "spectrum": "inharmonic"},
        ("pad", "texture", "a slow swell of inharmonic partials: a texture, not a strike"),
        _SLOW,
    ),
    Cell(
        "slow arrival · vibrato",
        "a slow attack over a pitched vibrato",
        {"body": "swell", "spectrum": "harmonic", "lfo_motion": "vibrato"},
        ("strings", None, "a slow body with a pitched vibrato"),
        _SLOW,
    ),
    Cell(
        "slow arrival · layered",
        "a slow attack, layered or detuned, or with a long tail",
        {"body": "swell", "spectrum": "harmonic", "layering": "detuned"},
        ("pad", None, "a slow, layered body with a long tail"),
        _SLOW,
    ),
    Cell(
        "slow arrival · single",
        "a slow attack and nothing that moves it",
        {"body": "swell", "spectrum": "harmonic", "layering": "single", "release": "short",
         "lfo_motion": "static"},
        ("pad", None, "a slow body that fills in"),
        _SLOW,
    ),
    Cell(
        "decays · closing",
        "the note dies while the key is down, and a modulator closes",
        {"body": "decaying", "timbre": "closing", "release": "short"},
        ("piano", "electric", "the modulator closes while the carriers hold"),
        _DECAYING,
    ),
    Cell(
        "decays · rings",
        "the note dies while the key is down and rings on after it",
        {"body": "decaying", "timbre": "static", "release": "long", "lfo_motion": "static",
         "layering": "single"},
        ("pluck", None, "a decaying body that rings on after the strike"),
        _DECAYING,
    ),
    Cell(
        "decays",
        "the note dies while the key is down, and nothing else is decided",
        {"body": "decaying", "timbre": "static", "release": "short", "lfo_motion": "static",
         "layering": "single"},
        ("pluck", None, "a harmonic body that dies while held"),
        _DECAYING,
    ),
    Cell(
        "held · brass",
        "a held note with a strong feedback, a fast attack and a velocity-sensitive modulator",
        {"body": "held", "attack": "fast", "feedback": "strong", "touch": frozenset({"velocity"}),
         "spectrum": "harmonic", "lfo_motion": "static", "timbre": "static", "layering": "single",
         "release": "short"},
        ("brass", None, "feedback, a fast attack and a velocity-sensitive modulator"),
        _HELD,
    ),
    Cell(
        "held · organ",
        "a held note where nothing moves, or where nothing modulates at all",
        {"body": "held", "attack": "fast", "additive": True, "spectrum": "harmonic",
         "lfo_motion": "static", "timbre": "static", "layering": "single", "release": "short"},
        ("organ", None, "nothing moves: held, harmonic and static"),
        _HELD,
    ),
    Cell(
        "held · vibrato",
        "a held note with a pitched vibrato",
        {"body": "held", "attack": "fast", "lfo_motion": "vibrato", "spectrum": "harmonic",
         "timbre": "static", "layering": "single", "release": "short"},
        ("strings", None, "a held body with a pitched vibrato"),
        _HELD,
    ),
    Cell(
        "held · lead",
        "a held note, bright, fed back and fast",
        {"body": "held", "attack": "fast", "feedback": "mild", "bright": True, "additive": False,
         "spectrum": "inharmonic", "lfo_motion": "static", "timbre": "static",
         "layering": "single", "release": "short"},
        ("lead", None, "bright, fast and fed back: a synth lead"),
        _HELD,
    ),
    Cell(
        "held · detached",
        "a held note, detuned or layered",
        {"body": "held", "attack": "fast", "layering": "detuned", "additive": False,
         "spectrum": "inharmonic", "lfo_motion": "static", "timbre": "static",
         "release": "short"},
        ("pad", None, "a held body, detuned or layered"),
        _HELD,
    ),
    Cell(
        "held · nothing else",
        "a held note the cells above do not claim: the bytes say nothing but `synth`",
        {"body": "held", "attack": "fast", "additive": False, "spectrum": "inharmonic",
         "lfo_motion": "static", "timbre": "static", "feedback": "none", "bright": False,
         "layering": "single", "release": "short"},
        ("synth", None, "held body with steady modulation"),
        _HELD,
    ),
    Cell(
        "the bass register",
        "the carriers speak in the bass: a one-shot, a decaying and a held body take it first",
        {"body": "held", "attack": "fast", "low_register": True},
        ("bass", None, "the carriers speak in the bass register"),
        _HELD,
    ),
)


#: How the tags of `_touch` are printed: the words the rest of the tool uses for
#: the same controller ("mod wheel" in the AMEM block, "after touch" in the sheet).
TOUCH_NAMES = {"aftertouch": "after touch", "modwheel": "mod wheel"}

#: The members of the `touch` axis, in the order the words are given: the internal tag of
#: each controller, which `TOUCH_NAMES` prints.  One list, because the axis is a set and
#: a set with two sources is a set that disagrees with itself.
TOUCH_TAGS = ("velocity", *TOUCH_NAMES, "breath", "none")


#: What the three confidence words mean, said where the answer prints them.
CONFIDENCE = (
    ("certain", "the name names the reading the bytes give first"),
    ("plausible", "the bytes decided: no name, or a name they do not allow"),
    ("name-only", "the name picked another reading the bytes allow: the name decided"),
)

#: The three bands of every sentence: the invariant the whole taxonomy is built on.
BANDS = (
    ("derived", "the bytes and their arithmetic: the envelopes, the ratios, the "
                "carriers, the LFO, the detune"),
    ("cited", "texts we verified: the character of an algorithm, what it sounds like"),
    ("not sayable", "nothing published measures it and no recording was heard: the "
                    "brightness in dB, how long, how it really sounds"),
)


#: A plain voice in every axis a cell does not decide by: the base of every probe, and the
#: reason a cell can name three axes and stay readable.  The test of the cells uses it too.
NEUTRAL: dict = {
    "attack": "fast", "body": "held", "release": "short", "spectrum": "harmonic",
    "brightness": "none", "density": "thin", "lfo_motion": "static", "pitch_arc": "static",
    "lfo_shape": "none", "lfo_arrival": "none", "feedback": "none", "timbre": "static",
    "layering": "single", "touch": frozenset(),
}


#: The closing note of every narrative: what the parameters cannot say.
CANNOT_SAY = (
    "what this cannot say: what a controller's EG bias is worth in level steps "
    "(not measured), how bright it is in dB (no level-to-dB curve), or how it "
    "really sounds (no recording was heard).  Brightness and density are proxies "
    "of the parameters, not measurements."
)
