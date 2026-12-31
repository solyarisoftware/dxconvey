---
document_type: "reference"
completeness: "substantial"
completeness_scope: "All parser-declared commands and kinds."
verification: "Generated from the parser; checked against command output."
limitations: "Command coverage does not establish runtime or instrument correctness."
---

# The command line

A verb asks a question, a kind names the subject, the options come after
both.  A verb answers **with no options at all**: `show FILE` is the numbers
of a dump, and `instrument` is the machine itself — `instrument memory`
says what a voice is made of, `instrument envelope` how long an envelope
lasts, `instrument lfo` what a speed is worth.
`show counts` is the only kind that takes a list of dumps.

## The shape

Six groups, with every
verb and every kind in one line, with the page of each one further down.
It is the shape `dxconvey help map` prints: the same walk of the parser, so
the document and the tool cannot disagree about which commands exist.

**a dump (takes one .syx file)**

* `show` — read a dump: the numbers of it, or the sheets of one kind of entity
  * `show summary` — the numbers: what the file is, what it holds and what it lacks
  * `show all` — the complete inventory: performances, voices, instrument data and SysEx messages
  * `show voice` — one line per voice: slot, name, sound type, algorithm, usage, what a DX7 keeps
    and duplicate slots
  * `show portability` — what a DX7 voice file keeps, changes or cannot carry from each voice
  * `show performance` — one line per performance: slot, name, key mode, the two voices, detune,
    balance and note shift
  * `show sysex` — the SysEx messages of one dump: one row per message, with offsets
  * `show counts` — one count per dump, for a list of them: how much a set of banks holds
  * `show micro-tuning` — list the records of micro-tuning in a dump
  * `show key-scaling` — list the records of key-scaling in a dump
  * `show system` — list the records of system in a dump
  * `show other` — list the records of other in a dump

**the instrument (no dump needed)**

* `instrument` — what the machine does, and how a sound is named: memory, algorithm, tuning,
  envelope, scaling, lfo, description, behaviour, sound-type
  * `instrument memory` — what a voice, a performance and a file are made of
  * `instrument algorithm` — print the reference sheet of the 32 DX7 algorithms
  * `instrument tuning` — the intonations a performance can select, or the intonation of one voice
    * `instrument tuning presets` — [DX7II only] the thirteen intonations, with their cent values
    * `instrument tuning voice` — how far the carriers of one voice are from equal temperament
  * `instrument envelope` — how long an envelope lasts, in seconds, and what it looks like
  * `instrument scaling` — how loud an operator is along the keyboard (keyboard level scaling)
  * `instrument lfo` — the LFO: its six waveforms, what a speed is worth, and the delay
    * `instrument lfo waves` — the six waveforms of the voice byte, at a speed and a delay
    * `instrument lfo rates` — the speed 0-99 against its frequency
    * `instrument lfo ramps` — the delay against its two phases
    * `instrument lfo voice` — the LFO of one voice of a dump
  * `instrument description` — how a voice is described, in words: the tag, the behaviour, the
    confidence
  * `instrument behaviour` — the fourteen axes of behaviour, and the rule behind every word
  * `instrument sound-type` — how the tag is decided: the cells, the neighbourhood, the name

**the output (writes files)**

* `convert` — convert DX7II voices for a DX7 and report what changes or cannot be carried over
  * `convert banks` — one or two 32-voice DX7 banks, loadable by a DX7 or Dexed as a cartridge: the
    everyday answer, and what `convert FILE` does
  * `convert package` — the source and converted banks in one tree: DX7/ with the banks and their
    reports, DX7II/ with the source and its own, README.txt, all in a folder named after the dump
  * `convert voices` — one DX7 voice file per source voice, named after the voice, with its
    supplement when present; two voices of one name and one content share a file; also a register of
    the run
  * `convert performances` — one folder per performance: the voices it plays, and how to play it on
    a DX7

**a software target (takes one .syx file)**

* `recipe` — experimental setup instructions for a DX7II performance in Dexed or OPS7
  * `recipe dexed` — the recipe for Dexed: one instance per active part, one depth and three
    switches per controller
  * `recipe ops7` — the recipe for OPS7: one instrument, one or two active layers and proposed
    matrix rows

**a search over many dumps (takes a list)**

* `search` — which voices of a set of dumps answer a query: a tag, a name, the words of the
  behaviour

**the reference (help, the generated documents and the tool itself)**

* `help` — the help of the tool, of one command, or the map of all of them
* `about` — who wrote this tool, where it lives, and how to support it
* `docs` — print a generated reference document (markdown, to stdout)
  * `docs cli` — the whole command line (docs/tool/cli.md)
  * `docs algorithms` — the 32 algorithms (docs/instrument/dx7-algorithms.md)
  * `docs tuning` — the intonations (docs/instrument/microtuning.md)
  * `docs check` — check the three generated documents against their files (exit 1 if stale)

## The layers

* **a kind is a different answer, an option is a variation of one** —
  `show sysex`, `show counts`, `instrument lfo rates`,
  `instrument tuning voice` are kinds; `--in` reads the *same* answer
  from a dump;
* **one value per option** — `--name TEXT` or `--name=TEXT`; a value that
  repeats is written again (`--slot 3 --slot 7`, `--in a.syx --in b.syx`);
  options come after the verb and after the kind, and `--` ends them, so a
  file whose name starts with `-` can be named;
* **`-q`, before the verb** — one row per item instead of the sheet, in
  every verb that has a sheet; where the output is already rows it changes
  nothing;
* **the two questions of a reference** — a command that describes the
  instrument (`instrument algorithm`, `instrument tuning`,
  `instrument envelope`, `instrument scaling`, `instrument lfo`) prints
  the reference of the thing itself with no dump at all; `--in` answers the
  second question about a file: which voices use that algorithm, which
  performances select that intonation, which operator's envelope to
  measure. The counts behind those lines leave out the slots that still
  hold the factory INIT content;
* **`N`** — one number, `1,3,5`, repeated, or absent for all of them;
* **`--slot`** — `voice` 1-64 as the DX7II displays it, `performance`
  1-32 of its bank. In a single voice dump there is no slot number and the
  number is the position in the file (1..N), because the file says what the
  voice is, not where it lives;
* **`--name`** — a substring of the name, case insensitive;
* **`--all`** — include the zeroed slots, the factory INIT voices and the
  empty performances, which the default leaves out. A voice dump is never
  left out: with one voice in the file, the voice *is* the subject;
* **the depth** — `show voice` and `show performance` print one line
  per entity; `--sheet` draws its construction and `--describe` explains
  the sound; `show all` composes the complete inventory;
* **exit codes** — 0 done; 1 the file was read and the answer is
  "none" (no voice, no performance, no record of the kind asked for), or
  its content is malformed; 2 the command line was wrong — an unknown
  verb or option, a value out of range, options that cannot combine, or a
  path that does not exist;
* **stdout and stderr** — the report on stdout, the mistakes on stderr;
* **the map** — `help map` prints the shape of the whole command line,
  the six groups with every verb and every kind, one line each; it is read
  from the parser, and the pages carry what a map cannot: the options;
* **the generated documents** — `docs cli`, `docs algorithms` and
  `docs tuning` print a Markdown reference to stdout; redirect it to the
  documented path to regenerate that file, and `docs check` says which of
  the three is not what its command prints. They are the maintainer's
  commands: the musician's verbs print no markdown.

## The commands, as the parser prints them

### `dxconvey show`

```
usage: dxconvey show [-h] KIND ...

Read one DX7II dump — an All-Data dump, a bank, a dump of a single voice —
and report what it holds. Without a kind this is `summary`: what the file
is, how much of it there is, what it lacks and the counts, and it lists
nothing; one line per entity is `all`. With a kind it draws the sheets of
that kind of entity, the SysEx messages of the file, or the count of a set
of dumps, and the report is read-only: it never converts and never writes.

positional arguments:
  KIND
    summary       the numbers: what the file is, what it holds and what it
                  lacks
    all           the complete inventory: performances, voices, instrument
                  data and SysEx messages
    voice         one line per voice: slot, name, sound type, algorithm,
                  usage, what a DX7 keeps and duplicate slots
    portability   what a DX7 voice file keeps, changes or cannot carry from
                  each voice
    performance   one line per performance: slot, name, key mode, the two
                  voices, detune, balance and note shift
    sysex         the SysEx messages of one dump: one row per message, with
                  offsets
    counts        one count per dump, for a list of them: how much a set of
                  banks holds
    micro-tuning  list the records of micro-tuning in a dump
    key-scaling   list the records of key-scaling in a dump
    system        list the records of system in a dump
    other         list the records of other in a dump

options:
  -h, --help      show this help message and exit

One dump, one subject: an input is one .syx file, and `counts` is the one
kind that takes a list of them. The kinds are Yamaha's own blocks — voice is
VMEM with the AMEM supplement beside it, or the VCED of a single voice dump,
performance is PMEM, micro-tuning is MCT, key-scaling is FKS and system is
SYS — and `other` collects any universal dump recognised by its LM
identifier that has no kind of its own. `show FILE.syx` means `show
summary FILE.syx`, and one line per entity is `show all FILE.syx`.
```

#### `dxconvey show summary`

```
usage: dxconvey show summary [-h] FILE [FILE ...]

The numbers of one dump: what the file is, how much of it there is, what it
does not hold, and the counts — performances by mode, the intonations in use,
the voices distinct and referenced, the DX7II parameters set. It lists
nothing: one line per entity is `show all`, the full inventory is `show all`.
`show FILE` is this kind.

positional arguments:
  FILE        one .syx file (`counts` is the kind that takes a list)

options:
  -h, --help  show this help message and exit
```

#### `dxconvey show all`

```
usage: dxconvey show all [-h] FILE [FILE ...]

The complete inventory of one dump: the performance and voice lists,
instrument data and the SysEx message table. For the numbers alone, use `show
summary FILE`. For one entity's construction, use `show voice FILE --sheet` or
`show performance FILE --sheet`.

positional arguments:
  FILE        one .syx file (`counts` is the kind that takes a list)

options:
  -h, --help  show this help message and exit
```

#### `dxconvey show voice`

```
usage: dxconvey show voice [-h] [--slot N] [--name TEXT] [--type TYPE] [--all]
                           [--sheet | --describe] [--plots] [--glyphs MODE]
                           FILE

One line per voice — slot, name, sound type, algorithm, performance usage and
duplicate slots. With supplements, the list also shows what a DX7 keeps. Use
-q for rows alone. `show portability` explains what changes on a DX7.
`--sheet` draws the sheet of each voice instead: the algorithm it uses, its
carriers and feedback, and the six operators with their pitch, level and
envelope (four rates and four levels each) — the ratio column is the
*effective* ratio, coarse times fine, and `vel` is the velocity sensitivity of
the operator beside the level it modifies — plus what a reader has to know
before believing the numbers (rate scaling, EG bias, what a DX7 would do with
them), followed by the timing of each of the six operators. The envelope
belongs to the voice, so this is where it is shown; see
docs/instrument/envelope-generator.md. A sheet says what a reader has to know
before believing it: what a DX7 would do with the voice, and what nothing in
the file says. The portability verdict describes data transfer. `exact`:
structural transfer without adaptation or omission under the declared mapping
rules, not acoustic equivalence. `close`: everything arrives, but on coarser
values (the amplitude modulation sensitivity collapses, the pitch EG levels
are rescaled), so nothing is lost and the values move. `lossy`: a setting such
as a controller range or unison cannot be stored in a DX7 voice. A `?` means
the file carries supplements but not for that voice, so the file cannot say.

positional arguments:
  FILE           one .syx file

options:
  -h, --help     show this help message and exit
  --slot N       only voice N as the DX7II displays it (1-64); repeatable; in
                 a single voice dump, the position in the file
  --name TEXT    only voices whose name contains TEXT (case insensitive; with
                 --slot, both must match)
  --type TYPE    only voices whose sound type is TYPE (case insensitive;
                 repeatable, and then any of them) — one of the 17 words
                 `dxconvey instrument sound-type` lists, or one of the coarser
                 words of the catalogue (a family of them, see `instrument
                 sound-type`); a row prints the fine word
  --all          include the slots that still hold the factory voice, which
                 the default leaves out (not with a filter: --slot, --name,
                 --type); list them as table rows
  --sheet        the sheet instead of the line: the six operator envelopes
                 with their numbers
  --describe     explain the experimental sound estimate instead of drawing
                 the sheet: the tag, one phrase of behaviour, the bytes behind
                 every axis and what the file cannot say (docs/tool/sound-
                 description.md). The confidence after the tag says which of
                 the two decided: `certain` when the name confirms the bytes'
                 own reading, `plausible` when the bytes decided (there is no
                 name, or the name is one they do not allow) and `name-only`
                 when the name picked another reading they allow

the depth of the line and the sheet:
  --plots        draw one envelope figure per operator, in a 2 × 3 grid: six
                 figures at C4, sharing one time axis and one key-up, one
                 second after the slowest carrier reaches its sustain level
                 (the sheet, not --describe)
  --glyphs MODE  with --plots: how the figures are drawn — braille (2 × 4 dots
                 per cell, the default), block (a half block per cell) or dot
                 (three thin marks per cell) — the last two are for a font
                 without Braille, and dot is the finer of them
```

#### `dxconvey show portability`

```
usage: dxconvey show portability [-h] [--slot N] [--name TEXT] [--type TYPE]
                                 [--all]
                                 FILE

What loading a DX7 voice file can preserve from a voice: settings that already
fit, values that change, and DX7II settings the file cannot store. Musical
explanations come before parameter values. Only supplement settings away from
factory defaults are listed; this is an assessment, not a comparison with a
converted file. Pitch EG changes use the converter's default proportional
mapping. -q prints one portability verdict per voice. The portability verdict
describes data transfer. `exact`: structural transfer without adaptation or
omission under the declared mapping rules, not acoustic equivalence. `close`:
everything arrives, but on coarser values (the amplitude modulation
sensitivity collapses, the pitch EG levels are rescaled), so nothing is lost
and the values move. `lossy`: a setting such as a controller range or unison
cannot be stored in a DX7 voice. A `?` means the file carries supplements but
not for that voice, so the file cannot say.

positional arguments:
  FILE         one .syx file

options:
  -h, --help   show this help message and exit
  --slot N     only voice N as the DX7II displays it (1-64); repeatable; in a
               single voice dump, the position in the file
  --name TEXT  only voices whose name contains TEXT (case insensitive; with
               --slot, both must match)
  --type TYPE  only voices whose sound type is TYPE (case insensitive;
               repeatable, and then any of them) — one of the 17 words
               `dxconvey instrument sound-type` lists, or one of the coarser
               words of the catalogue (a family of them, see `instrument
               sound-type`); a row prints the fine word
  --all        include factory voice slots (not with --slot, --name or --type)
```

#### `dxconvey show performance`

```
usage: dxconvey show performance [-h] [--slot N] [--name TEXT] [--all]
                                 [--sheet | --describe] [--per-voice]
                                 FILE

One line per performance — slot, name, key mode, and the two voices, detune,
balance and note shift, opened by one line that counts them by key mode (and
-q for the rows alone). `--sheet` draws the sheet of each performance instead:
which voice plays which keys, and the DX7 algorithm of every voice drawn as a
block diagram. Single, dual and split performances all reduce to the algorithm
of voice A and, when it sounds, of voice B. A sheet says what a reader has to
know before believing it: what a DX7 would do with the voice, and what nothing
in the file says.

positional arguments:
  FILE         one .syx file

options:
  -h, --help   show this help message and exit
  --slot N     only performance slot N of its bank (1-32); repeatable
  --name TEXT  only performances whose name contains TEXT (case insensitive;
               with --slot, both must match)
  --all        include the empty performance slots, which the default leaves
               out (not with --slot or --name)
  --sheet      the sheet instead of the line: which voice plays which keys,
               and the algorithm of each
  --describe   explain the experimental sound estimate instead of drawing the
               sheet: the tag, one phrase of behaviour, the bytes behind every
               axis and what the file cannot say (docs/tool/sound-
               description.md). The confidence after the tag says which of the
               two decided: `certain` when the name confirms the bytes' own
               reading, `plausible` when the bytes decided (there is no name,
               or the name is one they do not allow) and `name-only` when the
               name picked another reading they allow

the depth of the line and the sheet:
  --per-voice  with --sheet: the fractional key scaling of a performance as
               twelve panels, one per operator per voice, instead of the six
               where the two curves share a panel
```

#### `dxconvey show sysex`

```
usage: dxconvey show sysex [-h] [--slot N] [--op K] FILE

The SysEx messages of the file, in the order they arrive: one row per message,
with its offset, its size, its format, its content and its checksum — what the
dump is made of, before any of it is read. One file, not the format:
`instrument memory` says how the blocks of the family are made and how they
stand to each other, and reads no dump.

positional arguments:
  FILE        one .syx file

options:
  -h, --help  show this help message and exit
  --slot N    the layout of the messages, then the same table with the bytes
              of that entity beside each row: one voice of a bank or of a
              voice dump, or one performance when the dump holds no voice.
              Repeats
  --op K      with --slot: which of the six operators the operator table
              carries (1-6, default: 1)
```

#### `dxconvey show counts`

```
usage: dxconvey show counts [-h] FILE [FILE ...]

One row per dump — performances, dual, single, split, distinct voices — and
the totals: how much a set of banks holds, to be audited. The only kind that
takes several files, or a directory of them. A path that does not exist is
refused; a file that is there but cannot be read is named and left out, and
the rest are still counted.

positional arguments:
  FILE        a .syx file, or a directory of them

options:
  -h, --help  show this help message and exit
```

#### `dxconvey show micro-tuning`

```
usage: dxconvey show micro-tuning [-h] FILE

The micro tuning records (mct). Each record is named with its offset and its
size, and with the verdict on the checksum the file carries. Micro-tuning
positions and deviations are decoded when the record is supported; unread
records are explicitly named.

positional arguments:
  FILE        one .syx file

options:
  -h, --help  show this help message and exit
```

#### `dxconvey show key-scaling`

```
usage: dxconvey show key-scaling [-h] FILE

The fractional key scaling records (fks). Each record is named with its offset
and its size, and with the verdict on the checksum the file carries.
Fractional key-scaling records are listed here; decoded curves are used by the
applicable performance sheets. These are the fractional key scaling (FKS)
records of a dump, not the keyboard level scaling of one operator: `dxconvey
instrument scaling` models that.

positional arguments:
  FILE        one .syx file

options:
  -h, --help  show this help message and exit
```

#### `dxconvey show system`

```
usage: dxconvey show system [-h] FILE

The system set-up (sys). Each record is named with its offset and its size,
and with the verdict on the checksum the file carries. The twenty MIDI
settings of a system set-up are read, with their ranges and their factory
values; the rest of that record is not, and the command says which part it
reads.

positional arguments:
  FILE        one .syx file

options:
  -h, --help  show this help message and exit
```

#### `dxconvey show other`

```
usage: dxconvey show other [-h] FILE

Any other universal dump, recognised by its lm identifier. Each record is
named with its offset and its size, and with the verdict on the checksum the
file carries. The bytes are not decoded, and the command says so instead of
printing numbers it does not read.

positional arguments:
  FILE        one .syx file

options:
  -h, --help  show this help message and exit
```

### `dxconvey instrument`

```
usage: dxconvey instrument [-h] KIND ...

Answer on the instrument itself, whatever dump one owns. Nothing is read:
the answer is the same for every file, which is why no file is asked for.

The kinds are the machine's own parts — its memory, the routing of the 32
algorithms, the thirteen intonations, the envelope of one operator, the key
scaling of one operator, and the LFO — and, last, the words the tool names a
sound with: a tag of imitation, a phrase of behaviour and the confidence
that says who decided, with the law behind the words: `behaviour` for the
fourteen axes, `sound-type` for the cells that turn them into a tag, `description`
for the vocabulary and the work flow that holds them together.  Each one
answers with no option at all: it prints
the instrument's own default.  The envelope and the key scaling are
arithmetic, so their answer is in seconds and decibels, which no manual
prints; the options are the parameters of the model (`--rates`,
`--left-depth`, `--wave`), a seed read from a dump (`--in`, `--slot`), or
the figure (`--plot`).

The answers are the six-operator line's own, and each one opens by saying
which machine it is about: `[both]`, or `[DX7II only]` for the thirteen
intonations, which the DX7 does not have.  Inside a sheet, a line that holds
on one machine only carries its own tag — the LFO of a voice, for instance,
is one per instrument on a DX7 and one per voice on a DX7II.

positional arguments:
  KIND
    memory       what a voice, a performance and a file are made of
    algorithm    print the reference sheet of the 32 DX7 algorithms
    tuning       the intonations a performance can select, or the intonation
                 of one voice
    envelope     how long an envelope lasts, in seconds, and what it looks
                 like
    scaling      how loud an operator is along the keyboard (keyboard level
                 scaling)
    lfo          the LFO: its six waveforms, what a speed is worth, and the
                 delay
    description  how a voice is described, in words: the tag, the behaviour,
                 the confidence
    behaviour    the fourteen axes of behaviour, and the rule behind every
                 word
    sound-type   how the tag is decided: the cells, the neighbourhood, the
                 name

options:
  -h, --help     show this help message and exit

A dump is a different question: `dxconvey show FILE.syx` says what a file
holds, and it is where a voice of a file is measured — the sheet of a
voice, with its six envelopes, is `show voice --sheet`.
```

#### `dxconvey instrument memory`

```
usage: dxconvey instrument memory [-h] [--details] [KIND]

The structure of the instrument, in Yamaha's own words: a DX7 voice is **Voice
data** — the six operators, the pitch EG, the algorithm, the LFO, the name —
and a DX7II voice is the same Voice data with **Voice Effect data** beside it,
the 35 bytes a DX7 kept once for the whole instrument (DX7II FD/D Owner's
Manual, p. 53). A performance names two of the 64 voices and carries no voice
of its own. `data` — Yamaha's own phrase, the manual's appendix «is organised
by data type» — says which data types each file of the family carries, and
what this tool does with the TX802's performance bank. No dump is read: the
answer is the same for every file, which is why the command takes none.

positional arguments:
  KIND        voice, performance, data or map (default: all four)

options:
  -h, --help  show this help message and exit
  --details   one row per parameter, with the offset and the mask it lives in,
              in the blocks that are byte packed
```

#### `dxconvey instrument algorithm`

```
usage: dxconvey instrument algorithm [-h] [--in PATH] [--used] [N ...]

Print the routing of the DX7 algorithms of the six-operator line — DX7, DX7S,
DX7II and TX802 carry the same 32, unchanged: carriers, modulators, feedback,
a Unicode block diagram and the notes on how each one sounds. The four-
operator machines (DX9, DX21, TX81Z and the rest) have eight algorithms of
their own, which are out of scope. With --in the sheets also say which voices
of that dump use them — the slots still holding the factory INIT voice do not
count.

positional arguments:
  N           algorithm numbers 1..32, also as a comma separated list
              (default: all)

options:
  -h, --help  show this help message and exit
  --in PATH   the one dump (.syx file) to say who uses these algorithms: the
              sheet says what one file does with it
  --used      only the algorithms the dump of --in uses (needs --in)
```

#### `dxconvey instrument tuning`

```
usage: dxconvey instrument tuning [-h] {presets,voice} ...

The thirteen intonations a performance can select — the eleven presets Yamaha
built in and the two user memories beside them — drawn the way a performance
sheet draws them: the notes of the octave with their deviation from equal
temperament. The cent values are Yamaha's own (TX802 owner's manual, Micro
Tuning Data Table); the presets the manual never tabulated say so, and the two
user memories hold no published values. A performance carries the selection; a
dump may also contain separate tuning-data messages. `tuning voice` answers
the other half of the question: how far the carriers of *one voice* are from
equal temperament, in the language of docs/instrument/detune.md §8 — in tune,
chorused, off the grid, not on the keyboard.

positional arguments:
  {presets,voice}
    presets        [DX7II only] the thirteen intonations, with their cent
                   values
    voice          how far the carriers of one voice are from equal
                   temperament

options:
  -h, --help       show this help message and exit
```

##### `dxconvey instrument tuning presets`

```
usage: dxconvey instrument tuning presets [-h] [--in PATH] [--used] [--plot]
                                          [N ...]

The thirteen intonations, one sheet each: the notes of the octave with their
deviation from equal temperament, and — with --in — which performances of that
dump select them, the factory INIT performances not counting.

positional arguments:
  N           preset numbers 1..13, also as a comma separated list (default:
              all)

options:
  -h, --help  show this help message and exit
  --in PATH   the one dump (.syx file) to count what its performances select
              (a list of dumps is `docs tuning --in`)
  --used      only the intonations the dump of --in uses (needs --in)
  --plot      with all thirteen: draw the thirteen figures instead of one
              comparison table of their cents
```

##### `dxconvey instrument tuning voice`

```
usage: dxconvey instrument tuning voice [-h] --slot N [--key N] [--snap CENTS]
                                        FILE

Measure the carriers of one voice against the tempered grid, in the language
of docs/instrument/detune.md §8: in tune, chorused, off the grid, not on the
keyboard. The fields whose unit nobody has measured are reported as notes
instead of folded into the number.

positional arguments:
  FILE          one .syx file

options:
  -h, --help    show this help message and exit
  --slot N      the voice N as the DX7II displays it, 1-64
  --key N       the MIDI note the cents are measured at (default: 60, middle
                C): a fixed carrier does not follow the keyboard, and a detune
                is wider in the bass, so the key is part of the number
  --snap CENTS  how far a carrier may sit from the nearest tempered partial
                before the voice is called off the grid (default: 5 cent); the
                in-tune threshold is 1 cent and is not settable -- it is what
                a listener hears as one pitch
```

#### `dxconvey instrument envelope`

```
usage: dxconvey instrument envelope [-h] [--rates R1,R2,R3,R4]
                                    [--levels L1,L2,L3,L4] [--in PATH]
                                    [--name TEXT | --slot N] [--op N]
                                    [--output-level N] [--rate-scaling N]
                                    [--note N] [--velocity N] [--kvs N]
                                    [--sustain SECONDS | --hold SECONDS]
                                    [--plot] [--axis {db,level,amplitude}]
                                    [--width CELLS] [--height ROWS]
                                    [--glyphs MODE] [--no-table]
                                    [--window SECONDS]

Run one DX7 envelope (four rates, four levels) through the timing model of
docs/instrument/envelope-generator.md and print the duration of every segment.
With no numbers it is the init voice's envelope; with --rates and --levels it
is the envelope you write; with --in it is an operator of a dump. With --plot
it also draws the curve. Give --levels more than once to put several curves in
one figure.

options:
  -h, --help            show this help message and exit
  --rates R1,R2,R3,R4   four rates 0-99 (0 = slowest); one number is used four
                        times
  --levels L1,L2,L3,L4  four levels 0-99 (0 = silence)
  --in PATH             the dump (.syx file) to read an operator from: the
                        arithmetic of those bytes in seconds and decibels,
                        with controls for an individual operator's model
                        beyond the stored timings in `show voice --sheet`
  --name TEXT           the voice whose name contains TEXT (with --in)
  --slot N              the voice N as the DX7II displays it, 1-64 (with --in)
  --op N                the operator 1-6 (with --in)

the key and the velocity:
  --output-level N      operator output level 0-99 (default 99, or the
                        operator's)
  --rate-scaling N      keyboard rate scaling 0-7 (default 0, or the
                        operator's)
  --note N              MIDI note played, for the rate scaling (default 60,
                        middle C)
  --velocity N          MIDI velocity 0-127: apply the key-velocity offset
                        (default: none, the stored output level)
  --kvs N               key velocity sensitivity 0-7 (default: the operator's
                        with --in; required with --rates/--levels)

the stretch:
  --sustain SECONDS     how long the key stays down after L3 is reached
                        (default 2)
  --hold SECONDS        key up this long after the key went down (instead of
                        --sustain)

the figure:
  --plot                draw the curve as well (Braille characters)
  --axis {db,level,amplitude}
                        vertical axis: dB below the maximum (default), level
                        0-99 or linear amplitude
  --width CELLS         width in characters (default 80)
  --height ROWS         height in rows (default 16)
  --glyphs MODE         how the figure is drawn: braille (2 × 4 dots per cell,
                        the default), block (a half block per cell) or dot
                        (three thin marks per cell) — the last two are for a
                        font without Braille, and dot is the finer of them
  --no-table            the figure only
  --window SECONDS      with --plot: the first SECONDS of the envelope instead
                        of the whole of it, so that a long one can be read —
                        the table still names every segment
```

#### `dxconvey instrument scaling`

```
usage: dxconvey instrument scaling [-h] [--in PATH] [--name TEXT | --slot N]
                                   [--op N] [--break-point N] [--left-depth N]
                                   [--right-depth N] [--left-curve NAME]
                                   [--right-curve NAME] [--curves NAME]
                                   [--output-level N] [--note N] [--slope]
                                   [--octaves N] [--plot] [--axis {db,level}]
                                   [--width CELLS] [--height ROWS]
                                   [--glyphs MODE] [--no-table]

Run the keyboard level scaling of one operator — break point, left and right
depth, left and right curve — through the model of docs/instrument/keyboard-
level-scaling.md and print the level it takes away or adds on every key. With
no numbers it is the init voice's operator, which scales nothing; with the
flags it is the operator you write; with --in it is an operator of a dump.
`--curves` draws one curve of each shape instead, at the depth of 99. With
--plot it also draws the map, as a staircase, because the scaling steps every
three keys and never between them. This is the keyboard level scaling (KLS) of
one operator, not the fractional key scaling (FKS) records a DX7II dump can
carry: those are `show key-scaling FILE.syx`.

options:
  -h, --help          show this help message and exit
  --in PATH           the dump (.syx file) to read an operator from
  --name TEXT         the voice whose name contains TEXT (with --in)
  --slot N            the voice N as the DX7II displays it, 1-64 (with --in)
  --op N              the operator 1-6 (with --in)
  --break-point N     break point 0-99: 0 is A0 and 39 is C4, the value the
                      DX7 ships with (default 39)
  --left-depth N      left depth 0-99: how far the scaling goes below the
                      break point
  --right-depth N     right depth 0-99: how far it goes above
  --left-curve NAME   left curve: -LIN, -EXP, +EXP, +LIN or 0-3 (default
                      -LIN); a sign is quoted, because the shell and argparse
                      read it as an option: --left-curve=-LIN
  --right-curve NAME  right curve, the same choices; a sign is quoted:
                      --right-curve=+EXP
  --curves NAME       one curve to draw, or 'all' for the four shapes; may be
                      repeated, and a sign is quoted: --curves=-LIN
  --output-level N    operator output level 0-99 (default 99, or the
                      operator's)
  --note N            read one key 0-127 instead of the table

the slope:
  --slope             instead of the map: what an octave of each curve is
                      worth, against its depth
  --octaves N         with --slope: how many octaves from the break point
                      (default 1)

the figure:
  --plot              draw the map as well (Braille characters)
  --axis {db,level}   vertical axis: dB (default) or level steps
  --width CELLS       width in characters (default 80)
  --height ROWS       height in rows (default 13)
  --glyphs MODE       how the figure is drawn: braille (2 × 4 dots per cell,
                      the default), block (a half block per cell) or dot
                      (three thin marks per cell) — the last two are for a
                      font without Braille, and dot is the finer of them
  --no-table          the figure only
```

#### `dxconvey instrument lfo`

```
usage: dxconvey instrument lfo [-h] {waves,rates,ramps,voice} ...

Describe the low frequency oscillator as the model of docs/instrument/lfo.md
computes it: the six waveforms of the voice byte, the speed 0-99 in hertz (the
table hexter carries, from measurements of a real DX7, with Dexed's beside
it), the delay — the modulation is held at zero and then comes in over a ramp
— the two depths, the key sync bit and the single/multi mode of a DX7II. With
no kind it is the reference of the six waveforms and of the two depths, and it
points at the two laws: `rates` for the speed against its frequency, `ramps`
for the delay against its two phases. `voice` is the LFO of one voice of a
dump — the only place a file can say what a voice does with it.

positional arguments:
  {waves,rates,ramps,voice}
    waves               the six waveforms of the voice byte, at a speed and a
                        delay
    rates               the speed 0-99 against its frequency
    ramps               the delay against its two phases
    voice               the LFO of one voice of a dump

options:
  -h, --help            show this help message and exit
```

##### `dxconvey instrument lfo waves`

```
usage: dxconvey instrument lfo waves [-h] [--wave NAME] [--speed N]
                                     [--delay N] [--plot] [--cycles N]
                                     [--seconds SECONDS] [--width CELLS]
                                     [--height ROWS] [--glyphs MODE]
                                     [--no-table]

The six waveforms the voice byte can name, drawn at a speed and a delay:
triangle, saw down, saw up, square, sine, sample & hold.

options:
  -h, --help         show this help message and exit
  --wave NAME        one waveform to draw, or 'all' for the six; may be
                     repeated
  --speed N          the LFO speed 0-99 (default: the voice's, or 35 without a
                     voice)
  --delay N          the LFO delay 0-99 (default: the voice's, or 0 without a
                     voice)
  --plot             draw the curve as well (Braille characters)
  --cycles N         with --plot: how many cycles of the LFO the figure holds
                     (default 2)
  --seconds SECONDS  with --plot: the window in seconds instead of cycles
  --width CELLS      with --plot: width in characters (72 for one figure, 45
                     per panel in the grid of shapes)
  --height ROWS      with --plot: height in rows (11 for one figure, 8 per
                     panel in the grid of shapes)
  --glyphs MODE      how the figure is drawn: braille (2 × 4 dots per cell,
                     the default), block (a half block per cell) or dot (three
                     thin marks per cell) — the last two are for a font
                     without Braille, and dot is the finer of them
  --no-table         with --plot: the figure only
```

##### `dxconvey instrument lfo rates`

```
usage: dxconvey instrument lfo rates [-h] [--plot] [--width CELLS]
                                     [--height ROWS] [--glyphs MODE]
                                     [--no-table]

The law of the speed: what each of the hundred values of the speed byte is
worth in hertz, from the table measured on a real DX7.

options:
  -h, --help     show this help message and exit
  --plot         draw the curve as well (Braille characters)
  --width CELLS  with --plot: width in characters (72 for one figure, 45 per
                 panel in the grid of shapes)
  --height ROWS  with --plot: height in rows (11 for one figure, 8 per panel
                 in the grid of shapes)
  --glyphs MODE  how the figure is drawn: braille (2 × 4 dots per cell, the
                 default), block (a half block per cell) or dot (three thin
                 marks per cell) — the last two are for a font without
                 Braille, and dot is the finer of them
  --no-table     with --plot: the figure only
```

##### `dxconvey instrument lfo ramps`

```
usage: dxconvey instrument lfo ramps [-h] [--plot] [--width CELLS]
                                     [--height ROWS] [--glyphs MODE]
                                     [--no-table]
                                     [DELAY ...]

The law of the delay: for each value of the delay byte, how long the
modulation is held at zero and how long the ramp that follows lasts.

positional arguments:
  DELAY          the delays 0-99 to show (default: all of them; required for
                 --plot)

options:
  -h, --help     show this help message and exit
  --plot         draw curves for the selected DELAYs (requires at least one)
  --width CELLS  with --plot: width in characters (72 for one figure, 45 per
                 panel in the grid of shapes)
  --height ROWS  with --plot: height in rows (11 for one figure, 8 per panel
                 in the grid of shapes)
  --glyphs MODE  how the figure is drawn: braille (2 × 4 dots per cell, the
                 default), block (a half block per cell) or dot (three thin
                 marks per cell) — the last two are for a font without
                 Braille, and dot is the finer of them
  --no-table     with --plot: the figure only
```

##### `dxconvey instrument lfo voice`

```
usage: dxconvey instrument lfo voice [-h] [--name TEXT | --slot N]
                                     [--wave NAME] [--speed N] [--delay N]
                                     [--plot] [--cycles N] [--seconds SECONDS]
                                     [--width CELLS] [--height ROWS]
                                     [--glyphs MODE] [--no-table]
                                     FILE

The LFO of one voice: its waveform, speed, delay, the two depths, the key sync
bit and the single/multi mode, with the figure of the modulation it produces.

positional arguments:
  FILE               one .syx file

options:
  -h, --help         show this help message and exit
  --name TEXT        the voice whose name contains TEXT
  --slot N           the voice N as the DX7II displays it, 1-64
  --wave NAME        one waveform to draw, or 'all' for the six; may be
                     repeated
  --speed N          the LFO speed 0-99 (default: the voice's, or 35 without a
                     voice)
  --delay N          the LFO delay 0-99 (default: the voice's, or 0 without a
                     voice)
  --plot             draw the curve as well (Braille characters)
  --cycles N         with --plot: how many cycles of the LFO the figure holds
                     (default 2)
  --seconds SECONDS  with --plot: the window in seconds instead of cycles
  --width CELLS      with --plot: width in characters (72 for one figure, 45
                     per panel in the grid of shapes)
  --height ROWS      with --plot: height in rows (11 for one figure, 8 per
                     panel in the grid of shapes)
  --glyphs MODE      how the figure is drawn: braille (2 × 4 dots per cell,
                     the default), block (a half block per cell) or dot (three
                     thin marks per cell) — the last two are for a font
                     without Braille, and dot is the finer of them
  --no-table         with --plot: the figure only
```

#### `dxconvey instrument description`

```
usage: dxconvey instrument description [-h]

How `show voice FILE --describe` explains the experimental sound label: the
bytes give the **behaviour** — fourteen axes, one phrase (`BEHAVIOUR slow
swell, no end, harmonic …`) — and the behaviour with the name of the voice
gives the **tag**, which is an imitation of a sound and not a statement of
what the voice *is* (`SOUND TYPE strings · name-only`). It is the loudest
claim the tool makes about a sound, so here is what it rests on: the seventeen
tags with their definitions, the fourteen behaviour axes, the three bands
every sentence belongs to — derived from the bytes, cited from a verified
text, or not sayable at all — and the three words of confidence. The tag never
says what a voice *is*: it says which sound it imitates, and a name the bytes
do not allow loses to the bytes. Brightness and density are proxies of the
parameters, not measurements; nothing here replaces listening. The thresholds
and the evidence of every axis are docs/tool/sound-taxonomy.md §4, the shape
of the narrative is docs/tool/sound-description.md.

options:
  -h, --help  show this help message and exit
```

#### `dxconvey instrument behaviour`

```
usage: dxconvey instrument behaviour [-h] [--verbose]

The law of the model behind `BEHAVIOUR`: the fourteen axes, what each one
measures in the bytes, and the threshold that turns the number into the word
(`attack` is `instant` when the smallest R1 of the carriers is 60 or more,
`slow` below 35). Every word of a sheet comes from here, so nothing in the
description is an impression: the same voice is described the same way every
time it is read. It also says how the fourteen become one line — the order of
the parts, the 65 characters, the axes that appear only as exceptions. What
the axes do not say is in `instrument description`: which sentences are
derived from the bytes, which are cited, and which nothing published can say.
With `-q`, the fourteen names alone, one per line.

options:
  -h, --help  show this help message and exit
  --verbose   add the table read the other way: each word of each axis, the
              cells it selects and the tag they read — computed from the same
              cells, so it cannot disagree with the table above
```

#### `dxconvey instrument sound-type`

```
usage: dxconvey instrument sound-type [-h] [--verbose]

The rule behind `SOUND TYPE`: two kinds of evidence meet here and they are not
equal. The **bytes** have the last word on which readings are possible — the
cells of this table, one per combination of behaviour axes, each with the
sentence that justifies it — and a **name** can only choose among the tags the
cell allows. A name that asks for anything else loses to the bytes, and the
sheet says so. It also prints the neighbourhood of every cell, the words a
name is read by (the seventeen dictionaries, with the subtype words searched
first) and the three confidences with what each one costs. With `-q`, the
seventeen tag names, one per line. The axes the cells rest on are `instrument
behaviour`; the vocabulary and the work flow are `instrument description`.

options:
  -h, --help  show this help message and exit
  --verbose   add the table read the other way: for each of the seventeen
              tags, the cells that give it first, with the axes their reading
              depends on — and the five that no cell gives, which only a name
              can ask for
```

### `dxconvey convert`

```
usage: dxconvey convert [-h] [-o OUT] [--bank-id N] [--function-params MODE]
                        [--slot N] [--peg-factors TABLE] [KIND] [FILE]

Carry a DX7II dump to a DX7: 32-voice banks, a package with the banks and
source, individual voice files, or one folder per performance. The DX7 voice
keeps the shared voice data; conversion remaps amplitude modulation
sensitivity (AMS) and rescales the pitch EG. The report identifies settings
not represented in the DX7 voice file. DX7 function settings can be recorded
or written separately, but remain instrument-wide. Existing output files are
never overwritten.

positional arguments:
  KIND FILE             the kind of answer, then one .syx file; with the file
                        alone the answer is `banks`, the cartridge

options:
  -h, --help            show this help message and exit
  -o, --out OUT         where to write: default a folder named after the dump
                        with `-dx7` beside it, which is never overwritten
  --bank-id N           number the banks from N, the way MiniDexed reads them
                        off the card: `000007_bank_1-32.syx`, the second bank
                        taking N+1. The number is part of the name, so it is
                        the bank a tone generator selects; see
                        docs/tool/targets.md
  --function-params FUNCTION_PARAMS
                        DX7 settings stored at instrument level, not in voice
                        files: register (default: list settings in reports),
                        sysex (also write parameter-change one 14-message file
                        per setting), off (omit shared settings
                        sections/files; per-voice findings remain)
  --slot N              only this slot: the DX7II voice slots (1-64) with
                        `voices`, or the positions in a single-voice dump; the
                        performance slots (1-32) with `performances`.
                        Repeatable (`--slot 3 --slot 45-50`: one slot or one
                        range per option). A bank is 32 slots written whole,
                        so `banks` and `package` refuse it
  --peg-factors proportional|halving|a,b,c,d
                        pitch EG scaling table: proportional
                        (50,25,6.25,3.125, default), halving (50,32,16,8), or
                        four numbers in 0..50. These are alternatives for
                        pitch EG scaling, not conversion modes; see
                        docs/tool/peg-tables.md

the shapes: `convert` alone, the kinds and what each writes; `convert FILE`,
the banks, which is the everyday answer; `convert KIND FILE`, that kind.  One
file at a time.

the kinds:
  banks         one or two 32-voice DX7 banks, loadable by a DX7 or Dexed as a
                cartridge: the everyday answer, and what `convert FILE` does
  package       the source and converted banks in one tree: DX7/ with the
                banks and their reports, DX7II/ with the source and its own,
                README.txt, all in a folder named after the dump
  voices        one DX7 voice file per source voice, named after the voice,
                with its supplement when present; two voices of one name and
                one content share a file; also a register of the run
  performances  one folder per performance: the voices it plays, and how to
                play it on a DX7
```

### `dxconvey recipe`

```
usage: dxconvey recipe [-h] KIND ...

Experimental: read the original DX7II dump and print proposed settings for
voice A in single, or A and B in dual or split. No files are written and
no plug-in is run. Missing voices stop the recipe; missing supplements
leave unknown settings in the full sheet and prevent quiet output.

positional arguments:
  KIND
    dexed     the recipe for Dexed: one instance per active part, one depth
              and three switches per controller
    ops7      the recipe for OPS7: one instrument, one or two active layers
              and proposed matrix rows

options:
  -h, --help  show this help message and exit

Choose a target and a performance slot, for example:
  dxconvey recipe dexed FILE --slot 3
  dxconvey recipe ops7 FILE --slot 3

Dexed: use the largest depth and enable each active destination.
OPS7: keep source depths separate; matrix scaling is unverified.
The register describes limits of the selected profile, not every possible
host setup. Use `convert` separately to export voices or banks.
```

#### `dxconvey recipe dexed`

```
usage: dxconvey recipe dexed [-h] [--slot N] FILE

Experimental: read the original DX7II dump and print proposed settings for
voice A in single, or A and B in dual or split. No files are written and
no plug-in is run. Missing voices stop the recipe; missing supplements
leave unknown settings in the full sheet and prevent quiet output.

Dexed: one instance per active part, one depth and three switches per controller.
Profile source: `source/parameter/`, branch master, read 2026-10-22.

positional arguments:
  FILE        one .syx file

options:
  -h, --help  show this help message and exit
  --slot N    only this performance slot (1-32), or a range (`--slot 3 --slot
              20-25`); without it, every programmed performance in the dump
```

#### `dxconvey recipe ops7`

```
usage: dxconvey recipe ops7 [-h] [--slot N] FILE

Experimental: read the original DX7II dump and print proposed settings for
voice A in single, or A and B in dual or split. No files are written and
no plug-in is run. Missing voices stop the recipe; missing supplements
leave unknown settings in the full sheet and prevent quiet output.

OPS7: one instrument, one or two active layers and proposed matrix rows.
Profile source: the user's guide, version 1.007 of 2022-02-03.

positional arguments:
  FILE        one .syx file

options:
  -h, --help  show this help message and exit
  --slot N    only this performance slot (1-32), or a range (`--slot 3 --slot
              20-25`); without it, every programmed performance in the dump
```

### `dxconvey search`

```
usage: dxconvey search [-h] [--type TYPE] [--name TEXT] [--sound WORD]
                       FILE [FILE ...]

Find the voices of one or more dumps that answer a query, and say **where**
each one is: the file, the slot, the name, the tag and the algorithm. The
criteria are the words the sheets already print — a tag or one of the eight
categories of `--type`, a piece of the name, and the words of the fourteen
behaviour axes of `instrument behaviour`. Repeated --type is OR; behaviour
criteria combine with AND. Matching files with the same name include enough
parent directories to distinguish them. Use the source path for `show voice
FILE --slot N --sheet`. `-q` prints the rows without the summary line.

positional arguments:
  FILE          a .syx file, or a directory of them

options:
  -h, --help    show this help message and exit
  --type TYPE   only voices whose sound type is TYPE — one of the 17 tags or
                one of the 8 coarse words, as `show voice --type` takes them
                (repeatable, and then any of them)
  --name TEXT   only voices whose name contains TEXT (case insensitive)
  --sound WORD  only voices that behave in a way the word names (repeatable,
                and then all of them) — one of the words of the fourteen axes,
                which `dxconvey instrument behaviour` prints: `--sound
                decaying --sound inharmonic`
```

### `dxconvey help`

```
usage: dxconvey help [-h] [--tree] [COMMAND ...]

Print the help of the whole command line — the same page as `dxconvey --help`
— the help of one command (the same page as `dxconvey COMMAND -h`), or the map
of all of them: `dxconvey help map` names the six groups, the verbs and every
kind, one line each, so the shape of the tool can be read in one page — and
`--tree` draws that same map with its branches, without the full path on every
line.

positional arguments:
  COMMAND     the command whose help to print — `show voice` for the page of a
              kind, `map` for the whole shape (default: the whole command
              line)

options:
  -h, --help  show this help message and exit
  --tree      draw the map with its branches instead of one line per command:
              the shape of the tool at a glance, without the full path on
              every line (only with `help map`)
```

### `dxconvey about`

```
usage: dxconvey about [-h]

The tool's own page: the version it is and the day that number was written,
what it does in one line, and the state the number carries — on a 0.x line the
command line may still change. Then the author, the page of the project, the
repository and the donation link: one row per fact, so the two addresses can
be copied. `--version` prints the number alone, for a script. The licence is
not on this page — the file `LICENSE` says it — and neither is an inbox: the
channel of a program is the tracker of its repository.

options:
  -h, --help  show this help message and exit
```

### `dxconvey docs`

```
usage: dxconvey docs [-h] {cli,algorithms,tuning,check} ...

Print one of the three documents this command generates from the code: the
command line (docs/tool/cli.md), the 32 algorithms
(docs/instrument/dx7-algorithms.md) and the intonations
(docs/instrument/microtuning.md). Redirect it to the file it documents to
regenerate that file: these three pages are generated and never edited by
hand, and the rest of `docs/` is written by hand and printed by no verb.
`check` prints no document: it compares the three files with what their
commands print now, and says which of them are stale. These are the
maintainer's commands: the musician's verbs print no markdown.

positional arguments:
  {cli,algorithms,tuning,check}
    cli                 the whole command line (docs/tool/cli.md)
    algorithms          the 32 algorithms (docs/instrument/dx7-algorithms.md)
    tuning              the intonations (docs/instrument/microtuning.md)
    check               check the three generated documents against their
                        files (exit 1 if stale)

options:
  -h, --help            show this help message and exit
```

#### `dxconvey docs cli`

```
usage: dxconvey docs cli [-h]

The reference of the command line: every verb, every kind and every option,
read from the parser itself, so the page and the tool cannot diverge. It is
the file `docs/tool/cli.md`, generated with `dxconvey docs cli >
docs/tool/cli.md`: this page is never edited by hand, and a verb or an option
that the parser does not declare is not in it.

options:
  -h, --help  show this help message and exit
```

#### `dxconvey docs algorithms`

```
usage: dxconvey docs algorithms [-h] [--in PATH]

One sheet per algorithm: the routing box with its carriers and modulators, the
formula in FM terms, and the voices of a set of dumps that use it. It is the
file `docs/instrument/dx7-algorithms.md`, generated with `dxconvey docs
algorithms > docs/instrument/dx7-algorithms.md`; with no `--in` the counts
come from the reference dumps the checkout names, if any, and the document
says so where they are missing.

options:
  -h, --help  show this help message and exit
  --in PATH   a dump (.syx file), or a directory of them, whose statistics the
              document counts; repeat it to name more than one (default: the
              reference dumps the checkout names, if any)
```

#### `dxconvey docs tuning`

```
usage: dxconvey docs tuning [-h] [--in PATH]

The eleven micro tuning presets and the cents Yamaha publishes — the table the
performance record does not carry — with the performances of a set of dumps
that select each one. It is the file `docs/instrument/microtuning.md`,
generated with `dxconvey docs tuning > docs/instrument/microtuning.md`; with
no `--in` the counts come from the reference dumps, and the document says so
where they are missing.

options:
  -h, --help  show this help message and exit
  --in PATH   a dump (.syx file), or a directory of them, whose statistics the
              document counts; repeat it to name more than one (default: the
              reference dumps the checkout names, if any)
```

#### `dxconvey docs check`

```
usage: dxconvey docs check [-h]

Compare the three files `docs` generates — `docs/tool/cli.md`,
`docs/instrument/dx7-algorithms.md`, `docs/instrument/microtuning.md` — with
what their commands print now: one row each, the path, the command and `up to
date`, `stale` or `not found`, with exit 1 when one of them is not what its
command prints. A stale file is regenerated by running the command and
redirecting it over the path, and the file travels in the same change. The
paths are read where this package lives, and the two instrument documents
count the statistics of the checkout's reference dumps when it names any; a
checkout that names none compares them with the counts left out.

options:
  -h, --help  show this help message and exit
```

