---
document_type: "reference"
completeness: "partial"
completeness_scope: "Implemented tags, behaviour axes, decision rules and historical evaluation."
verification: "Local declaration tables and regression tests; historical corpus figures are separately qualified."
limitations: "Some historical measurements are not reproducible here; heuristic validity is not acoustic proof."
---

# The sound taxonomy

Use `dxconvey instrument sound-type` to look up a tag and `dxconvey instrument
behaviour` to read the rules behind words such as `swell`. For one voice, use
`dxconvey show voice FILE --slot N --describe`. The classification is experimental:
confidence records how the settings and the name influenced the choice, not how
a listener would identify the sound. See the [short guide](sound-classification.md)
and [description examples](sound-description.md).

This document is the **decision** taken on 2026-10-17: what "what kind of sound is
it" means, on which levels it is answered, and with what evidence. Current
generated tables and reproducible evaluations carry their producing
commands. The 14,597-name research figures are historical (2026-10-17) and not
currently reproducible here.

A voice whose routed carriers all have **output level 0** has **no sounding carriers**.
It remains inspectable, but has no measured behaviour or sound type: attack, body,
spectrum and the other sonic axes are unavailable, not default values. The name cannot
supply a sound type without those measurements. This predicate does not cover arbitrary
time-dependent silence (for example, zero EG levels with nonzero output level).
Operator parameters and their programmed envelope model remain available.

## 0. Why three levels and not one

The old `SOUND` field was **one label mixing four axes**: the instrument (organ),
the gesture (percussive), the material (metallic) and the role (swell, sustained).
That is where the duplicates came from — no renaming could remove them:
`drawbar/organ` and `organ-like`, `percussive` three times, `strings/winds` one
family for two instruments.

The answer is not a better vocabulary: it is **separating the questions**.

| level | question | evidence | examples |
| --- | --- | --- | --- |
| **IMITATION** | what does it resemble? | a table of profiles over the behaviour; **the name confirms** | `piano`, `percussion/drum`, `pad` |
| **ORIGIN** | which machine does it evoke? | the name | `analog`, `digital`, `electro-mechanical` |
| **BEHAVIOUR** | how does it behave? | the bytes alone | `attack=instant`, `body=one_shot`, `spectrum=inharmonic` |

The rule that holds it together: **imitation does not pretend to be a measurement**.
It is a cultural convention, and it says so; behaviour is the only part that can be
"impeccable", because it is a predicate over the bytes.

## 1. Where the vocabulary comes from

The research (2026-10-17) looked at the taxonomies the world actually uses:

| source | what | lesson |
| --- | --- | --- |
| **GM-16** (1991) | 16 families × 8 programs | a standard, but it **mixes axes**: `Bass` is a register, `Ethnic` a culture, `Sound Effects` a function |
| **DX7 Librarian** (roundsquare) | 14,597 voices | it uses **exactly the 16 GM families**: the vocabulary exists, the model does not |
| **ManyMIDI DX/TX** | 6,225 patches | the useful granularity is **family + subtype** (`Brass: Warm`, `WW: Flute`, `Bells`, `Marimbas`) |
| **Spoogeworld** (DX7 archive) | 23 categories | `Layers` and `Splits` are **performance** categories, not voice ones |
| **Omnisphere** (modern) | 28 categories | modern browsers mix instrument and behaviour (`Synth Long/Short`, `Textures`, `Transitions`) |
| **Gelato / preset vendors** | 9 functions | `arp` and `drone` are ways of playing, not timbres |
| **Hornbostel–Sachs** | 5 organological classes | rigorous, useless for browsing a patch |

The **name vocabulary** (14,597 voices) confirms the split: `PIANO 226`, `STRINGS
220`, `BASS 187`, `BRASS 148`, `E.PIANO 124`, `E.ORGAN 101`, `CLAV 99`, `FLUTE 83`,
`PIPES 74`, `HORN 66`, `TRUMPET 63`, `CELLO 61`, `BELL 56`, `VOICE 55`, `GUITAR 51`,
`HARP 51`, `SAX 51`, `MARIMBA 48`, `RHODES 46` — plus an axis the GM does not have:
`MOOG 47`, `PPG 36`, `PROPHET 34`, `ANALOG 66`, the **machine imitated** (origin).

## 2. IMITATION: the 17 tags

One selected final tag per voice, with an optional subtype (`piano/electric`).
Name-derived candidates are separate from the selected tag.  The
subtypes are the only part of the vocabulary the bytes cannot decide: the name
carries them.

| tag | what it is | subtypes | DX7 words |
| --- | --- | --- | --- |
| `piano` | a piano, acoustic or electric | `acoustic`, `electric`, `toy` | PIANO, GRAND, RHODES, E.PIANO, HONKY, WURLY |
| `keys` | a keyboard that is not a piano | `clav`, `harpsichord` | CLAV, HARPSICH, CEMBALO |
| `organ` | a sustained pipe, drawbar or reed keyboard | `drawbar`, `pipe`, `accordion` | ORGAN, PIPES, B3, CHURCH, ACCORDION |
| `bell` | a struck object that rings | `tubular`, `chime`, `glockenspiel`, `celesta` | BELL, CHIME, GONG, CARILLON, GLOCK, CELESTA |
| `mallet` | a tuned bar or plate | `marimba`, `vibes`, `xylophone`, `kalimba` | MARIMBA, VIBE, XYLO, KALIMBA |
| `percussion` | a drum, a cymbal, a block | `drum`, `metal`, `noise`, `block`, `timpani`, `steel` | DRUM, PERC, TIMPANI, CONGA, BONGO, TABLA, SNARE, CYMBAL, COWBELL, SHAKER, BLOCK, CLAVE |
| `pluck` | a plucked or struck string | `guitar`, `harp`, `lute`, `sitar`, `koto`, `banjo` | GUITAR, HARP, LUTE, SITAR, KOTO, BANJO, PIZZICATO |
| `bass` | a bass register | `electric`, `acoustic`, `synth`, `sub` | BASS, E.BASS, SYN-BASS, WOOD BASS |
| `strings` | bowed strings, solo or section | `solo`, `ensemble`, `cello`, `violin`, `viola`, `pizzicato` | STRINGS, CELLO, VIOLIN, VIOLA, ORCHESTRA, ENSEMBLE |
| `brass` | a brass instrument or section | `trumpet`, `horn`, `trombone`, `tuba`, `section`, `synth` | BRASS, TRUMPET, HORN, TROMBONE, SYNBRS |
| `reed` | a reed instrument | `sax`, `oboe`, `clarinet`, `bassoon`, `harmonica` | SAX, OBOE, CLARINET, BASSOON, HARMONICA |
| `pipe` | a flute or whistle | `flute`, `piccolo`, `pan`, `whistle`, `ocarina` | FLUTE, PICCOLO, WHISTLE, PAN, OCARINA |
| `voice` | a human voice | `choir`, `solo`, `vox` | VOICE, VOX, CHOIR, CHORUS, OOH, AAH |
| `lead` | a monophonic synth line in front | `saw`, `square`, `mono`, `solo` | LEAD, SYN-LEAD, SOLO, MONO |
| `pad` | a held background of chords | `warm`, `sweep`, `texture`, `drone` | PAD, SWEEP, ATMOS, AMBIENT, DRONE |
| `fx` | noise, a transition, a hit, a place | `noise`, `texture`, `hit`, `transition`, `space` | FX, NOISE, SPACE, RAIN, TRAIN, LASER |
| `synth` | no acoustic referent | — | SYNTH, SYN, DIGI, FM, ANALOG, MOOG, PROPHET, PPG |

Rules of the name vocabulary:

* **normalization**: upper case, abbreviations (`STRG` → STRING, `BRS` → BRASS,
  `PNO` → PIANO, `GT` → GUITAR), plurals, `E.PIANO` → `EPIANO`;
* **compounds**: `SYNBRASS` → `SYN + BRASS` only with a prefix from `MODIFIERS`, so
  `BASSOON` does not become `BASS`;
* **the order of the tags is the dictionary's, not the name's**: the rule "the last
  noun is the head" was measured and **rejected** (76.1% against 80.0% with
  everything else equal), because `BELL-FLUTE` is a bell.  One exception remains: a
  name that says both `pluck` and `bass` is a bass (`PLUCK BASS`).

Historical research of 2026-10-17 reported **547/547** names with BASS and
**87/87** with PAD/SWEEP/ATMOS. That corpus is not available for current reproduction.

**Eight coarse words sit over the seventeen** — `keyed`, `struck`, `plucked`,
`bowed`, `blown`, `sung`, `synthetic`, `bass` — because a reader coming from a sound
library searches *the struck things*, not `bell` and `mallet` one at a time.  The fold
follows **how the sound leaves the instrument**, the one axis that covers all
seventeen without pretending that an organ and a guitar are the same family; it is
declared once (`CATEGORIES` in `dxconvey/taxonomy_data.py`) and §5 prints it with the
reason of every group.  Two tags are the coarse word already — `bass` is a register,
not a family — and their group holds that tag alone, because the fold is not obliged to
invent a word where the tag is as coarse as the catalogue goes.  A tag wins over a
category of the same name, so an existing `--type` word keeps selecting what it
selected.

## 3. ORIGIN: the 4 qualifiers

They are **adjectives**, not categories: `piano/electro-mechanical`, `lead/analog`,
`pad/digital`.  They exist because 258 names out of 14,597 name another machine — the
measure of 2026-10-17, not re-measured since (the limit is in §7).

| origin | what it evokes | words |
| --- | --- | --- |
| `electro-mechanical` | an electric piano or clav | RHODES, WURLY, CLAVINET, CP70, TACK |
| `analog` | an analog synthesizer | ANALOG, MOOG, PROPHET, JUNO, OBERHEIM, CS80 |
| `digital` | a digital machine | DIGI, FM, PPG, DX, WAVE, SAMPLE, D50 |
| `acoustic` | an acoustic instrument | ACOUSTIC, GRAND, UPRIGHT, NYLON |

**An origin is printed only when it adds something to the subtype.**  A
`piano/electric` is not also `electro-mechanical` (the subtype already says it);
a `piano/electric` made on a DX7 is `piano/electric · digital`, and that is a
second fact.  The rule is in `_origins_that_add()`: `electric` implies
`electro-mechanical`, `acoustic` implies `acoustic`.

## 4. BEHAVIOUR: the 14 axes

The axes describe programmed behaviour using repeatable tests on voice settings.
The labels draw on concepts such as attack time, spectral change and the evolution
of pitch and intensity. A threshold makes a decision reproducible; it does not
establish that a listener will hear the predicted effect.

The table is not written here by hand: it **is** the command, and the command reads
the same constants the classifier compares against, so the page cannot describe a
threshold the code does not apply (`tests/test_taxonomy.py` runs it again and
compares).

`--verbose` adds the table read the other way: each word of each axis, the cells it
selects and the tag they read — the dependency is **measured**, moving one word at a
time and asking the reading again, so a cell appears under an axis it does not name when
changing that axis lets a competing cell fire first.

<!-- behaviour: dxconvey instrument behaviour -->

```console
$ dxconvey instrument behaviour
the six-operator line · [both]
the fourteen axes of behaviour, and the rule behind every word

Every word of BEHAVIOUR is a threshold over a number the file holds: nothing here listens and
nothing guesses, so the same voice is described the same way every time it is read.  The words are
chosen for a musician; the number behind each one is the same one, always.

attack        how the note arrives
              measure: the smallest R1 (rate 1) of the carriers that sound
              instant  R1 60 or more
              fast     R1 from 35 to 59
              slow     R1 below 35

body          what the note does while the key is down
              measure: the largest L3 (level 3) of the carriers, and the attack
              swell     the attack is slow: the note arrives and settles, whatever L3 does
              one_shot  L3 is 0: the note dies by itself, the level reaching zero
              held      L3 from 45 to 99: the note holds while the key is down
              decaying  L3 from 1 to 44: the note falls but does not reach silence

release       how the note ends after the key is up
              measure: L4 and the smallest R4 (rate 4) of the carriers
              infinite  any L4 is above 0: the note never stops on its own
              long      R4 30 or less
              medium    R4 from 31 to 59
              short     R4 60 or more

spectrum      whether the partials are whole multiples of the key
              measure: the ratio of every sounding operator, and the fixed-frequency ones; 50 cents
                       is the line between out of tune and another partial
              harmonic    every operator is a whole multiple of the key (0.5, 1, 2, …)
              inharmonic  an operator is off a whole multiple, or a sounding carrier sits on an
                          audible fixed frequency (20 Hz or more) and another operator is a whole
                          multiple
              fixed       every sounding carrier is on a fixed frequency, no operator is a whole
                          multiple or off one, and the feedback is below 3
              noise       the same, with the feedback at 3 or more: no pitch reference at all

brightness    how far the modulators reach
              measure: the highest modulator ratio; a fixed modulator is divided by middle C (261.63
                       Hz), because what matters is where its sidebands land
              none         there is no modulator: nothing reaches at all
              dark         the ratio is below 2
              balanced     from 2 to 4
              bright       from 5 to 9
              very bright  10 or more

density       how many layers a single note has
              measure: the number of carriers that sound
              thin   one carrier
              pair   2 carriers
              rich   3 to 4 carriers
              dense  more than 4 carriers

lfo_motion    what the LFO does to the sound
              measure: the LFO waveform, its speed, and what it is routed to — pitch, amplitude or
                       both
              static   no LFO routed, or the LFO has no destination that sounds
              tremolo  the amplitude only: a pulsing volume
              drift    the pitch, slowly: it sags and wanders
              vibrato  the pitch, fast: a musical vibrato
              random   the sample & hold waveform: random steps

pitch_arc     the shape of the pitch envelope
              measure: the four pitch EG levels, and the first rate
              static  the four levels are equal: no move — a constant offset is a transposition, not
                      an arc
              blip    the first rate is 60 or more and the last two levels are at 50: an excursion
                      that comes back
              rise    the last level is above the first: the pitch climbs
              fall    the last level is below the first: the pitch drops
              glide   the last level equals the first and the EG is not at rest: a slow move

lfo_shape     the shape of the modulation
              measure: the LFO waveform, when the LFO moves at all
              none     the LFO is static: there is no shape
              smooth   sine or triangle
              pulse    square
              ramp     saw up or saw down
              stepped  sample & hold

lfo_arrival   when the modulation arrives
              measure: the LFO delay of the voice
              none       the LFO is static
              immediate  the delay is 0
              delayed    the delay is 1 to 30
              late       the delay is above 30

feedback      how hard the operator feeds back on itself
              measure: the feedback amount of the algorithm
              none    0
              mild    1 to 2
              strong  3 or more

timbre        which way the timbre moves while the note sounds
              measure: L3 against L1, of the modulators and of the carriers
              static   nothing moves, or there is no modulator
              opening  a modulator ends (L3) above where it started (L1): the sound brightens
              closing  a modulator ends below the smallest carrier's L3: the sound darkens

layering      the layers and their tuning
              measure: the detune and the unison of the operators
              single   one layer, nothing detuned
              layered  two or more layers, in tune
              detuned  two or more layers, detuned against each other

touch         what the player can move while the note sounds
              measure: the key velocity sensitivity of the operators, and the controllers of the
                       DX7II supplement — a set, because a voice can route more than one
              velocity     an operator has a key velocity sensitivity above 0
              after touch  the supplement routes after touch to pitch, amplitude or EG bias
              mod wheel    the supplement routes the mod wheel
              breath       the supplement routes breath
              none         nothing of the above: an empty set

how the fourteen become one line
The phrase starts with the onset — instant hit, a hit, slow swell, decays, held note — and then adds
the tail, the spectrum, the layers, the timbre, the motion and the pitch, in that order. For details
beyond the short phrase, use `dxconvey show voice FILE --slot N --describe`. The saturated axes —
velocity, feedback, layering, the additive structure — appear only as exceptions: `no velocity`, `no
feedback`, `single layer`, `additive`.
```

For details omitted from a voice's short phrase, use `show voice FILE --slot N
--describe`. The `--verbose` option above belongs to `instrument behaviour`,
not `show voice`. `swell` is one possible `body` value, not a separate axis.

## 5. The decision: the cells, the neighbourhood, the name

Two kinds of evidence meet in a tag, and they are not equal: the **bytes** decide
which readings are possible, the **name** may only choose among them.  The bytes speak
through the cells below — one per combination of behaviour axes, each with the
sentence that justifies it — and a name that asks for a tag outside the cell's
neighbourhood loses, in silence.

As in §4, the table is not written here: it **is** the command, and every cell is
checked against `_readings()` by `tests/test_taxonomy.py::test_every_cell_of_the_sheet_is_a_cell_of_the_code`,
which builds a behaviour from the axes the cell names and asks the code whether it
answers what the cell claims.

`--verbose` adds the same table read the other way: for each of the seventeen tags, the
cells that give it first and the axes their reading depends on.  It is there that the
model shows a fact worth knowing: **five of the seventeen tags — `keys`, `mallet`, `reed`,
`pipe`, `voice` — are never the first reading of the bytes.**  No cell reads them, because
the bytes cannot tell a clav from a piano, a marimba from a ring, a flute from a bowed
string; they exist as a tag only when a name picks one inside the neighbourhood of a cell
that reads something else.

<!-- sound-type: dxconvey instrument sound-type -->

```console
$ dxconvey instrument sound-type
the six-operator line · [both]
how the tag is decided: the bytes first, the name inside what they allow

The tag is an imitation of a sound, never a statement of what a voice is.  Two kinds of evidence
meet here, and they are not equal: the bytes always have the last word on which readings are
possible, and a name can only choose among them.

the three questions, in order
  1 the bytes  the cells below: the behaviour's own first reading, and the fourteen axes it rests on
  2 the name   the tags it names, kept only if the cell allows them: a name that asks for a tag the
               bytes do not allow is dropped, in silence
  3 the order  the name may confirm the reading of the bytes (`certain`), pick another one the cell
               allows (`name-only`: the name decided) or be dropped by them (`plausible`: the bytes
               decided); it never decides against them

the cells, and the reading each one gives first
  noise · short                 percussion  no pitch reference and a struck, short body
  noise · held                  fx          no pitch reference over a held body
  one shot · fixed              percussion  a fixed carrier and an instant decay: a hit
  one shot · inharmonic · rings bell        inharmonic partials that ring after the strike
  one shot · inharmonic · short percussion  inharmonic and short: struck metal
  one shot · harmonic           pluck       harmonic one-shot that rings: a plucked or struck string
  slow arrival · inharmonic     pad         a slow swell of inharmonic partials: a texture, not a
                                            strike
  slow arrival · vibrato        strings     a slow body with a pitched vibrato
  slow arrival · layered        pad         a slow, layered body with a long tail
  slow arrival · single         pad         a slow body that fills in
  decays · closing              piano       the modulator closes while the carriers hold
  decays · rings                pluck       a decaying body that rings on after the strike
  decays                        pluck       a harmonic body that dies while held
  held · brass                  brass       feedback, a fast attack and a velocity-sensitive
                                            modulator
  held · organ                  organ       nothing moves: held, harmonic and static
  held · vibrato                strings     a held body with a pitched vibrato
  held · lead                   lead        bright, fast and fed back: a synth lead
  held · detached               pad         a held body, detuned or layered
  held · nothing else           synth       held body with steady modulation
  the bass register             bass        the carriers speak in the bass register

the neighbourhood of every cell: the tags a name may pick from it
  noise · short, noise · held
      bell mallet percussion fx
  one shot · fixed
      bell mallet percussion
  one shot · inharmonic · rings, one shot · inharmonic · short
      piano bell mallet percussion pluck bass reed pipe voice fx
  one shot · harmonic
      piano keys bell mallet percussion pluck bass strings brass reed pipe lead pad fx
  slow arrival · inharmonic, slow arrival · vibrato, slow arrival · layered, slow arrival · single
      organ bell mallet percussion pluck strings reed pipe voice pad fx
  decays · closing, decays · rings, decays
      piano keys bell mallet percussion pluck bass strings voice lead pad fx synth
  held · brass, held · organ, held · vibrato, held · lead, held · detached, held · nothing else, the
    bass register
      piano keys organ bell mallet percussion bass strings brass reed pipe voice lead pad fx synth
Inside a cell, two tags also jump the queue when the cell allows them: `bass`, because a technique
qualifies the register (`PLUCK BASS` is a bass), and `fx`, because a place or a noise is not an
instrument whatever else the name says.

the coarser words: the eight of a sound library, over the seventeen
A catalogue searches a coarser level than a voice imitates, and `--type` takes these words too:
`--type struck` is the bells, the mallets and the percussion in one filter.  The fold follows how
the sound leaves the instrument; a row still prints the fine word.
  keyed      piano, keys, organ        a keyboard under the hands, and a body that rings: the sound
                                       follows the key
  struck     bell, mallet, percussion  something is hit, and the strike is the sound
  plucked    pluck                     a string pinched or picked, and the finger lets it ring
  bowed      strings                   a string driven by friction, so the note can swell after it
                                       starts
  blown      brass, reed, pipe         a column of air, driven by a lip, a reed or an edge
  sung       voice                     a throat: the only family whose resonator is a body and a
                                       word
  synthetic  lead, pad, fx, synth      no acoustic referent at all, which is what the lead, the pad
                                       and the effect have
  bass       bass                      a register rather than a family: the one coarse word that is
                                       the tag itself

the words a name is read by
The dictionary is searched for the tag's own words — the subtype words first, because a subtype is
more specific than its tag — and the order of the seventeen tags decides the order of the readings,
never the position in the name: `BELL-FLUTE` is a bell, measured at 80.0% against 76.1% for the
head-noun rule.
  piano       PIANO PNO GRAND RHODES EPIANO HONKY UPRIGHT WURLY WURLI CP70
  keys        CLAV CLAVI CLAVINET HARPSICH HARPSICHORD HARPSI CEMBALO CEMBAL
  organ       ORGAN ORG PIPES PIPE B3 DRAWBAR CHURCH ACCORDION CALIOPE HAMMOND
  bell        BELL CHIME GONG CARILLON GLOCK GLOKENSPL CELESTA MUSICBOX
  mallet      MARIMBA VIBE VIBES VIBRAPHONE XYLO XYLOPHONE KALIMBA MALLET MALLT GLOCK
  percussion  DRUM PERC PRC AGOGOBELL SAMBA TIMPANI TIMBALES TIMBALE CONGA BONGO TABLA TOM SNARE
              KICK CLAP HAT CYMBAL CRASH RIDE GONG BLOCK CLAVE CASTANET TAMB TAMBOURIN SHAKER
              MARACAS CABASA GUIRO QUIJADA TRIANGLE STEELDRUM TAIKO GRANCASSA SIDESTICK FLEXATONE
              SLEIGHBELL WINDCHIME AGOGO COWBELL WOODBLOCK SDRUM BDRUM
  pluck       GUITAR GTR GUIT HARP LUTE SITAR KOTO BANJO MANDOLIN MANDLIN PIZZ UKULELE UKLELE
              DULCIMER BALALAIKA NYLON FRETLESS PLUCK PLUK THUMBPICK BAKKET SYAMISEN TAISHOKOTO
              ZIMBALON
  bass        BASS BS SUB BASSES ODDBASS HARDBASS SYNBASS
  strings     STRINGS STRING STRG STG STRGS STR CELLO VIOLIN VIOLA ORCHESTRA ORCH ENSEMBLE ENS
              SECTION TREMOLO BOW CONBASS PIZZICATO
  brass       BRASS BRS TRUMPET TRUMP HORN TROMBONE TBONE TUBA FLUGEL SYNBRASS SYNBRS BTRUMPET
              BRASSHORNS
  reed        SAX OBOE CLARINET BASSOON HARMONICA HRMNCA ENGLISHHORN BAGPIPE SHAW SHANAI REED
  pipe        FLUTE FLT PICCOLO WHISTLE WHISL PANFLUTE PAN RECORDER OCARINA SHAKUHACHI SHAKUHACH
              WOOFLUTE TOYFLUTE BAMBOO QUENA
  voice       VOICE VOICES VOX CHOIR CHORUS OOH AAH VOCAL FVOICE ALTVOX FEMALE MALE
  lead        LEAD SYNLEAD SOLO MONO SAWLEAD REEDLEAD RESOLEAD
  pad         PAD SWEEP TEXTURE ATMOS AMBIENT WARM DRONE STRINGMACHINE
  fx          FX EFFECT NOISE NOIS SPACE RAIN WIND TRAIN TAKE LASER EXPLOSION WATER WATERDROP BUBBLE
              WASP STING HIT IMPACT SCIFI TAKEOFF ERUPT STORM BIRD GLASS SHIMMER SIREN HELICOPTER
              INSECT SCRATCH ROARING SPOON SLEDGE TROPICBIRD AMBULANCE POLICE
  synth       SYNTH SYN DIGI DIGITAL FM ANALOG MOOG PROPHET PPG JUNO OBERHEIM

the subtype words, searched before the tag's own
piano/acoustic, piano/electric, piano/toy, keys/clav, keys/harpsichord, organ/drawbar, organ/pipe,
organ/accordion, bell/tubular, bell/chime, bell/glockenspiel, bell/celesta, mallet/marimba,
mallet/vibes, mallet/xylophone, mallet/kalimba, percussion/drum, percussion/metal, percussion/noise,
percussion/block, percussion/timpani, percussion/steel, pluck/guitar, pluck/harp, pluck/lute,
pluck/koto, pluck/banjo, pluck/sitar, bass/electric, bass/acoustic, bass/synth, bass/sub,
strings/solo, strings/ensemble, strings/cello, strings/violin, strings/viola, strings/pizzicato,
brass/trumpet, brass/horn, brass/trombone, brass/tuba, brass/section, brass/synth, reed/sax,
reed/oboe, reed/clarinet, reed/bassoon, reed/harmonica, pipe/flute, pipe/piccolo, pipe/pan,
pipe/whistle, pipe/ocarina, voice/choir, voice/solo, voice/vox, lead/saw, lead/square, lead/mono,
lead/solo, pad/warm, pad/sweep, pad/texture, pad/drone, fx/noise, fx/hit, fx/transition, fx/space,
fx/texture

the confidence, and what each word costs
  certain    the name names the reading the bytes give first
  plausible  the bytes decided: no name, or a name they do not allow
  name-only  the name picked another reading the bytes allow: the name decided
```

## 6. The measurement

```console
python3 tools/confusion-matrix.py --taxonomy
```

**497/545 = 91.2%** agreement with the factory-name table. The classifier itself
uses names, so this is not an independent test of recognition from synthesis
parameters or audio. A listener's agreement was not measured.

Historical comparison (the old model: 326/545 =
59.8%, 334/545 = 61.3% with the corrected table).  The classes that matter:

These columns answer different questions, not the two margins of one class-confusion
matrix. **Name-family recall** asks whether the expected family accepts the predicted
tag; **predicted-tag precision** asks whether names accept that specific tag. A name
family can accept several imitation tags. Thus the 14/14 for the name family `pad`
and 2/8 for the predicted imitation tag `pad` have different populations and numerators;
they must not be combined as one class's precision/recall or F1.

| name family | recall against accepted tags | precision of predicted tag(s) |
| --- | ---: | ---: |
| `percussion` | **100%** (80/80) | 89.9% (80/89) |
| `bass` | **100%** (21/21) | 80.8% |
| `pad` | **100%** (14/14 name-family matches) | 25.0% (2/8 predicted-tag matches) |
| `organ` | **100%** | 100% |
| `clav` | **100%** | 100% |
| `brass` | 98.0% | 92.5% |
| `wind` (pipe + reed) | **100%** | 89.5% / 95.8% |
| `piano` | 92.9% | 100% |
| `strings` | 87.5% | 87.5% |
| `plucked` | 94.4% | 91.4% |
| `mallet` | 85.7% | 100% |
| `bell` | 94.6% | 87.5% |
| `effect` | 59.1% | — |

**And how much of that 91.2% is the name.**  `tools/confusion-matrix.py` prints the word
`name-only`, which is the share of answers the name decided:



The lesson is about the design, not about the corpus.



## 7. The limits, declared

* **Subtype evidence varies.** Some rules suggest a subtype from parameters alone,
  such as `percussion/metal`. A recognised name can supply a more specific subtype.
  Neither route proves which instrument the programmer intended to imitate.
* **The dictionary covers 41.3% of the 14,597 names** for the whole vocabulary:
  creative names (`FILTHYFDBK`, `ANNA`) may give the dictionary no usable clue.
  The parameters can still yield a tag.  Measured on 2026-10-17 and **not re-measured** since: no command in
  the tool holds that corpus, and the dictionary correction of 2026-10-27 changed what the
  six digit-ended words `B3`, `CP70`, `CS80`, `D50`, `M1` and `DX7` match — five of them
  matched nothing before, `DX7` only through `DX`. Current coverage has not
  been measured.  The 258 names of §3 are the same measurement and the same date.
* **A bass is partly a register**: the bytes give the ratio (≤ 0.6 = an octave
  down), not the keyboard you will play it on.  A bass at ratio 1.0 is
  indistinguishable from a lead: the name says it, and the confidence is `name-only`
  — the word that says the name decided.
* **The name can choose, not merely confirm**, inside the readings the bytes allow.
  Name-derived choices depend on whether names describe instruments at all.
  
* **`effect` is a bag**: noises, hits, transitions and places.  The bytes have no
  word for "effect", and the old model's class collected them all.
* **The phrase is a summary, not the vector**: it stops at 65 characters and drops
  what does not fit, in priority order.  The full vector and the bytes are in
  `--describe` and in `Behaviour.as_dict()`.

## 8. Searching by the tag

The tag is the **key**; the sheet's label is the **description**.  The key is one of
the seventeen words, lowercase, closed — the same word the classifier computes and
the same word a reader can type back:

```bash
dxconvey -q show voice FILE.syx --type pad
```

This prints the current voice inventory rows without headings, not carrier/R4 appendices.
Use `show voice FILE.syx --slot N --sheet` for construction details.

* the **row** of `-q` prints the tag, after the name, because a filter whose argument
  is invisible is a guess; the subtype, the origins and the confidence stay in the
  sheet (`SOUND TYPE bell · plausible`) and in `--describe`, where a sentence can hold
  them;
* **`--type TYPE`** filters `show voice` — case insensitive, repeatable, and then any
  of them.  A word is one of the seventeen, **or one of the eight coarse ones**: `--type
  struck` is the bells, the mallets and the percussion in one filter, and the row still
  prints the fine word.  A word that is neither is a mistake in the command line (exit
  2, and the sentence names `instrument sound-type`, which prints both levels); a word
  that is one of them and matches no voice is an empty answer (exit 1).  The filter
  reads the same `imitate()` the sheet reads, and the fold through `taxonomy.tags_of`,
  so the coarse word is one rule and not a second table;
* **one voice list** carries the sound type alongside algorithm, performance usage,
  DX7 portability when supplements are present, and duplicate slots. The same rows appear in `show all FILE`;
  there is no alternate verbose voice table;
* **a factory slot has no sound type**: a slot that still holds the factory voice is
  an empty slot, so the answer carries no tag at all (`-`, `confidence` `none`), the row
  prints `-`, and no `--type` matches it.  Not a word for "empty" in a vocabulary of
  sounds, and not the bytes' best guess dressed as one.  A name that is the factory's
  own label (`INIT VOICE`) is a placeholder in any slot and never feeds the name path.
  Placeholder text must not supply a sonic classification;
* `show performance` takes no `--type`: single mode uses A, but dual and split use
  A and B. A filter over two answers would need to say which one it means — a syntax, not a
  word;
* **the same words over a set of dumps** are the verb `search`
  ([`search.md`](search.md)): `--type` takes the tag *or one of the eight coarse words*, a
  name is a piece of a name, and `--sound` takes a word of the fourteen behaviour axes —
  `search DIR --type struck --sound decaying` asks where the struck things that decay
  are, across every dump in the folder.

## 9. Where the code is

| file | what |
| --- | --- |
| `dxconvey/taxonomy_data.py` | the **data**, declaration only: the dictionary (`TAGS`, `SUBTYPES`, `ORIGINS`, `MODIFIERS`, `ABBREVIATIONS`), the thresholds, `AXES`, `CELLS` with the neighbourhoods, `TOUCH_TAGS`, `CONFIDENCE`, `BANDS` |
| `dxconvey/taxonomy.py` | the **code** that reads it: the arithmetic of the axes (`behaviour`), the decision (`_readings`, `imitate`), the matching of a name, and the three sheets (`behaviour_lines`, `sound_type_lines`, `reference_lines`) |
| `tests/test_taxonomy.py` | the dictionary, the name traps, one value per axis, `brass` only when held, a strike is never a `pluck`, the three confidences |
| `tools/confusion-matrix.py --taxonomy` | the measurement |
| `dxconvey/taxonomy.py` | also `describe_voice()` and `describe_performance()`: the narrative of `--describe` |
| `dxconvey instrument behaviour` / `instrument sound-type` | the two laws, and with `--verbose` the same tables read the other way |
| `dxconvey/report.py` | `SOUND TYPE <tag>/<sub> · <confidence>` and `BEHAVIOUR` in the voice sheet, `SOUND`/`SOUND A`/`SOUND B` and `BEHAVIOUR A`/`B` in the performance sheet |
| `docs/tool/sound-description.md` | what `--describe` prints, the confidence, the axes and the limits |
| `docs/tool/sound-classification.md` | the musician-facing entry point: the tag, the confidence, what the sheet says |
| `dxconvey instrument description` | the vocabulary itself, generated from `TAGS` and `Behaviour`: the seventeen tags with their definitions, the fourteen axes, the three bands, the confidence, and `-q` for the four description fields; use `-q instrument sound-type` for the tags |
