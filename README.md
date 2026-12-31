# dxconvey

**Explore Yamaha DX7 and DX7II patches. Convert DX7II voices to DX7 and see what changes.**

> [!WARNING]
> **ALPHA release.** dxconvey 0.1 (31 December 2026) is an early version: the command
> line may still change, and no result has been verified by listening or on hardware.

## Where it comes from

In the 1990s I programmed my own patches on a DX7IIFD. Thirty years later I wanted
to play them again on a software DX7, and at the end of 2023 I
[asked the Dexed community](https://github.com/asb2m10/dexed/discussions/405) how to
do it.

Boban Spasic answered, explained how DX7II voice data differs from DX7 data, and
wrote [MK2toMK1](https://github.com/BobanSpasic/MK2toMK1), a converter in Pascal,
within days of the exchange. I am grateful to him: the points he raised made me want
to understand what a conversion really has to deal with.

That curiosity became `dxconvey`. I started again from scratch in Python, a language
I feel more at home with, beginning with a small command-line converter from DX7II to
DX7. Working alongside a coding agent, I found myself drawn ever deeper into the
architecture of the DX7 and DX7II: what each byte means, what an operator does, why a
patch sounds the way it does. I had a lot of fun studying it, and the project grew well
beyond the converter into a tool that also analyses and reports on the SysEx dumps of
these instruments.

Rewriting it in Python had two aims. The first was a terminal interface that tells you
a lot, with charts and diagrams that are clear and pleasant to look at without leaving
the terminal. The second was to shape the command line as a set of verbs, so that one
day a coding agent can use it as a tool and an LLM can assist in programming DX
patches. That second step is an intention, not something this release does.

It reads DX7 and DX7II data. TX802 and four-operator data are only partly recognised
and are not decoded.

## Quick start

You need Python 3.11 or newer. There are no other dependencies.

```bash
git clone https://github.com/solyarisoftware/dxconvey.git
cd dxconvey
python3 -m venv .venv
. .venv/bin/activate
pip install .
```

Then, on a SysEx dump of your own:

```bash
dxconvey show YOUR_FILE.syx              # what the file holds
dxconvey show portability YOUR_FILE.syx  # what a DX7 voice file would change
dxconvey convert YOUR_FILE.syx -o out/   # write the DX7 banks and their registers
```

The [quickstart](docs/tool/quickstart.md) covers Windows and macOS too.

## What you can do

| you want to | command | in 0.1 |
| --- | --- | --- |
| [convert DX7II voices to DX7](#convert-dx7ii-voices-to-dx7), with a register of losses | `convert`, `show portability` | implemented and tested |
| [understand a dump, a voice or a performance](#understand-a-patch) | `show` | implemented and tested |
| learn how the instrument works, with no file | `instrument` | implemented and tested |
| find voices across several dumps | `search` | experimental |
| set up a DX7II performance in Dexed or OPS7 | `recipe` | experimental |

A SysEx file stores settings, not audio. `dxconvey` reads DX7 banks and voices and
DX7II dumps, voices and performances; it never changes the file it reads.

## Convert DX7II voices to DX7

`convert` writes DX7 banks next to a register that names, voice by voice, what was
kept, adapted or left behind. `show portability` previews the same answer without
writing anything.

```console
$ dxconvey convert alienazi.syx -o out/
CONVERT  alienazi.syx → out
  2 banks · 64 voices · 9 exact, 1 close, 54 lossy
  pitch EG proportional · 50, 25, 6.25, 3.125

  alienazi_1-32.syx   32 voices · slots 1-32 · the register: alienazi_1-32.txt
  alienazi_33-64.syx  32 voices · slots 33-64 · the register: alienazi_33-64.txt
```

The example reads `alienazi.syx`, the author's own DX7II bank. You do not need it:
any DX7II dump works. See [the example bank](docs/guide/tour.md#the-example-bank).

### What a conversion can carry

`convert` maps DX7II voices to the DX7 and writes a register of what the format can
carry. It does not promise that the result sounds the same on both instruments.
The porting is a translation with three outcomes, and the tool keeps them apart
rather than merging them into "converted":

| what can happen to a DX7II parameter | which ones | how it is treated |
| --- | --- | --- |
| **remap** it into the 128 bytes of a DX7 voice | the amplitude modulation sensitivity (0-7 → 0-3), the four pitch EG levels (rescaled from the range the DX7II voice declares) | rewritten by a named rule, so the voice arrives as close as the format allows |
| **declare or configure separately**, because a DX7 voice file cannot hold it | controller and portamento function settings; unison detune, fractional scaling, LFO trigger and performance data | the register distinguishes separate settings from unsupported features and unknowns |
| **silence** it | — | never: nothing is dropped without a line in the register |

So the claim is not *lossless*, and it is not even *declared against silent*: it is
**remapped and declared** — the closest the DX7 format allows, under a rule that is
written down and citable, with the residue in writing. The result is not a verified
acoustic copy of the DX7II voice, and the register says so in its own words.

Two equations show where those limits come from:

```text
DX7II bank voice  = 128-byte DX7 voice record + 35-byte packed AMEM supplement
DX7II performance = Voice A [+ Voice B in dual/split] + performance data
```

The individual edit buffers are a different representation: **155-byte VCED plus
49-byte expanded ACED**, not a 35-byte ACED message. AMEM uses 35 packed bytes per
bank voice; current individual exports use the documented 49-byte form and reject
earlier 35-byte format-05 input. The DX7II keeps additional parameters beside its
DX7 voice data. Some settings
already fit the DX7, some need adaptation, and others cannot be stored in its
voice file. The verdict is **exact**, **close** or **lossy**, voice by voice;
carrying additional settings does not automatically mean losing them. The performance layer —
single, dual or split, the detune, the balance, the split point, the slider
assignment, the tuning — is a third object that a DX7 does not have, and it points to
its active voices by slot number. Extracting their core bytes alone does not
rebuild the performance; the register separates preserved data, adaptations,
separate configuration and unverified reconstruction.

### Where to play the result

No listening test and no plug-in trial has been made with 0.1. This table says what
each program is documented to load, not that the result sounds like a DX7II.

| program | what to give it | not verified |
| --- | --- | --- |
| [Dexed](https://asb2m10.github.io/dexed/) (open source) | a bank from `convert banks`; `recipe dexed` for performances | loading and sound of the output, the recipe |
| [chipsynth OPS7](https://www.plogue.com/products/chipsynth-ops7.html) | a bank from `convert banks`; `recipe ops7` for two layers | loading, layer setup, the recipe |
| [MiniDexed](https://github.com/probonopd/MiniDexed) | a numbered bank: `convert banks --bank-id N` | loading on the device |
| [hexter](https://github.com/smbolton/hexter) | a DX7 bank | loading and sound |
| [Arturia DX7 V](https://www.arturia.com/products/software-instruments/dx7-v/overview) | a DX7 bank; its manual excludes DX7II files | loading of the exported bank |
| [FM8](https://www.native-instruments.com/products/fm8) | a DX7 bank | loading and sound |

See [docs/tool/targets.md](docs/tool/targets.md) for file layouts and sources.

## Understand a patch

### The envelopes of a voice, drawn

Four rates and four levels per operator are all a DX7 envelope is, and the tool turns
them into seconds. `--plots` adds the six operators to the voice sheet, on one time
axis and one key-up: the sheet is repeated so that the figures travel with the
numbers they came from. The figure names the level of every segment, the note-on is
at the left edge and the key-up is the dashed column; a curve with a `▸` is cut there
because its release outlasts the voice — OP5 rings for three minutes.

```console
$ dxconvey show voice alienazi.syx --slot 1 --plots --glyphs dot
VOICE 1 · Tabla-3
────────────────────────────────────────────────────────────────────
SOUND TYPE percussion/drum · name-only
BEHAVIOUR  decays, no end, harmonic, bright, two layers, pitch falling

algorithm  10 · a 3-operator stack with feedback plus two summed modulators
carriers   OP1 OP4 · 2 of 6 reach the output
feedback   OP3 on itself

           ┌─────┐
           │ OP3 │◀─╮
           └──┬──┴──╯
              │
           ┌──▼──┐     ┌─────┐  ┌─────┐
           │ OP2 │     │ OP5 │  │ OP6 │
           └──┬──┘     └──┬──┘  └──┬──┘
              │           ├────────┘
           ┌──▼──┐     ┌──▼──┐
           │ OP1 │     │ OP4 │
           └──┬──┘     └──┬──┘
              └─────┬─────┘
                    ▼
                 OUTPUT

MIDI response
           velocity OP1 OP4 KVS 1 (carriers louder), OP2 KVS 5 (modulators
           brighter), OP3 KVS 6 (modulators brighter)
           mod wheel: EG bias 64
           after touch: pitch 5, pitch bias 24

timing     key up one second after the slowest carrier reaches its sustain
           level; programmed levels only, live velocity/controller offsets
           not applied
           note-on to silence

           ↑ note-on · ↓ note-off
           ─ key held · ╌ release · ┤ silence · ∞ no silence
           intervals, not amplitude; times on the right are from note-on
           positions rounded to the nearest cell

carriers   C4 · simulated note-off at 2.66 s
           0       1       2       3       4       5 s
           ├───────┼───────┼───────┼───────┼───────┤
       OP1 ↑────────────────────↓╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌∞  does not reach silence
       OP4 ↑────────────┤                             1.66 s

envelopes  R = rates 0-99 (0 = slowest) · L = levels 0-99 (0 = silence)
op   role          ratio  det  level vel  R1 R2 R3 R4    L1 L2 L3 L4  RS
OP6  modulator d1   5.00   +4     66   0  69  0 49  0    99 11 96  0   0
OP5  modulator d1   19Hz   -5     70   0  95 24 46  0    99 99 87  0   0
OP4  carrier        5.00   +7     99   1  89 98 47 50    99 99  0  0   0
OP3  modulator d2   4.00   -7     60   6  99 47 40 75    93 66  0  0   7
OP2  modulator d1  257Hz   +0     96   5  75 14 69 35    99 99 91  0   2
OP1  carrier      1.00Hz   -1     98   1  75 55 50 34    99 99 31 13   2

LFO        triangle · speed 0 · delay 0 · PMD 0 · PMS 0 · AMD 0 · AMS OP1 1,
           OP2 2, OP3 2 · key sync off
pitch EG   R 52 45 99 0 · L 45 50 5 9 (50 = no shift)
transpose  -24 semitones · oscillator key sync off
scaling    OP3 · break C5 · left -LIN 88 · right +LIN 74
           OP4 · break C2 · left +LIN 99 · right -LIN 99
           OP6 · break F3 · left +LIN 24

volume     OP1 has the slowest release among the sounding carriers (lowest
           R4)
keyboard   rate scaling OP1 2, OP2 2, OP3 7. A scaled envelope runs faster
           in the treble and slower in the bass, so the rates above are not
           one time
EG bias    mod wheel can offset the levels live: the table is the rest
           position
portability lossy · 4 settings not in DX7 voice data (after touch, mod
            wheel, pitch bend)

figures    the six operator envelopes at C4, one figure each; the six
           figures share one time axis and one key-up, one second after the
           slowest carrier reaches its sustain level
────────────────────────────────────────────────────────────────────────────────────────────────────
OP1 carrier                                         OP2 modulator · depth 1
  dB
   0┤..                              -               │.................................
 -20┤.'.                             -               │. L1=99                         -''--..
    │. '.                            -               │. L3=91                         -      ''--.▸
 -40┤.  '. L3=31                     -               │.                               -
    │.    ----------------------------..             │.                               -
 -60┤.                               -  '''---..     │.                               -
 -80┤.                               -          ''   │.                               -
    │.                               -               │.                               -
    └↑────┴──────────────────────────↓──────────┴─   └↑───────────────────────────────↓───────────┴
     0   0.5 s  1 s  1.5 s  2 s  2.5 s  3 s  3.5 s
OP3 modulator · depth 2                             OP4 carrier
  dB
   0┤                                -               │.-.                             -
 -20┤                                -               │.  '.                           -
    │ L1=93                          -               │.    '-.                        -
 -40┤. L2=66                         -               │. L1=99 '-.                     -
    │..                              -               │.         '-.                   -
 -60┤.'.                             -               │.            '-.                -
 -80┤. -. L3=0                       -               │.               -.   L3=0       -
    │.  '.........................................   │.                 '-.........................
    └↑┴──┴───────────────────────────↓────────────   └↑───────────────────┴───────────↓────────────
     0   0.5 s  1 s  1.5 s  2 s  2.5 s  3 s  3.5 s
OP5 modulator · depth 1                             OP6 modulator · depth 1
  dB
   0┤                                -               │                                -
 -20┤ L1=99                          -               │ L1=99                          - L2=11
    │.-..........................................▸   │.''''''''''''''''''''''''-------------------▸
 -40┤.  L3=87                        -               │.                               -
    │.                               -               │.                               -
 -60┤.                               -               │.                               -
 -80┤.                               -               │.                               -
    │.                               -               │.                               -
    └↑─┴─────────────────────────────↓───────────┴   └↑───────────────────────────────↓───────────┴
     0   0.5 s  1 s  1.5 s  2 s  2.5 s  3 s  3.5 s

     depth: number of modulation links to a carrier (longest path), not modulation amount
     ↑ note-on (key down) at 0; ↓ note-off (key up) at 2.66 s; same columns in every panel
     display window 3.69 s; one time axis for the six
     programmed carrier envelopes: OP1 does not reach silence
     ▸ cut at the edge, because their releases outlast it: OP2 (3.62 s), OP5 (3 min 30 s),
       OP6 (3 min 48 s)

operator timing at C4; programmed levels, one key-up at 2.66 s for all six
op          R1         R2         R3         R4  after key up
OP6     5.8 ms     2.66 s          - 3 min 48 s  silence in 3 min 48 s
OP5     0.4 ms     0.0 ms     200 ms 3 min 30 s  silence in 3 min 30 s
OP4     1.9 ms     0.0 ms     1.66 s     0.0 ms  silent at key up
OP3     0.1 ms      54 ms     253 ms     0.0 ms  silent at key up
OP2     5.0 ms     0.0 ms     6.0 ms     3.62 s  silence in 3.62 s
OP1     5.4 ms     0.0 ms     405 ms     918 ms  does not reach silence
```

The [tour](docs/guide/tour.md) shows the other answers in full: the dump summary and
its messages, a voice sheet, sound type and behaviour, performances drawn and
described, the conversion register and the reference sheets.

## A knowledge base, not only a tool

Building `dxconvey` meant collecting what is known about the DX7 and the DX7II from
manuals, source code and web research, and writing it down as Markdown while the code
was being implemented: a wiki written to be read by people and by language models.

- [docs/instrument/](docs/instrument/): how the machines work — operators, algorithms,
  envelopes, LFO, controllers, memory and the SysEx formats.
- [docs/tool/](docs/tool/): the conversion rules, the choices behind them, the other
  tools and the open points.

Each document states its completeness, how it was verified and its limits. Treat them
as sourced notes, not as hardware measurements. They are also the groundwork for
future work with coding agents, such as a natural-language `converse`.
Start from the [documentation index](docs/README.md).

## The command line

The **verb** says what you want; the **kind** says which answer; the **options** say how
that answer is varied. The verb alone answers with the shortest useful answer; a kind is
a different answer — never a flag — and the options come after both, because an option
never changes the subject.

The verbs answer five kinds of question: what is in a dump (`show`, `search`), what the
machine does with no file at all (`instrument`), what a porting to the DX7 costs
(`convert`), how a software target plays a performance (`recipe`), and how the tool
itself works (`about`, `help`, `docs`). The map is a command, not this table — `help map` lists
every verb and every kind, and `--tree` draws it (the next block).

Two shortcuts, because they are the two questions asked most: `dxconvey FILE.syx` is
`show summary FILE.syx`, and `dxconvey convert FILE.syx` writes the DX7 banks in a folder
beside the dump. `converse`, a natural-language interface to instrument data, is a later
goal; it is **not** part of the current CLI.

This is the map the tool prints about itself:

```console
$ dxconvey help map --tree
the map of the command line

A verb says what you want, a kind says which answer, and the options come after
both.  `dxconvey VERB -h` is the page of a verb, `dxconvey VERB KIND -h` the
page of a kind, and `dxconvey help VERB KIND` prints the same one.

a dump (takes one .syx file)
└─ show             read a dump: the numbers of it, or the sheets of one kind of entity
   ├─ summary       the numbers: what the file is, what it holds and what it lacks
   ├─ all           the complete inventory: performances, voices, instrument data and SysEx messages
   ├─ voice         one line per voice: slot, name, sound type, algorithm, usage, what a DX7 keeps
                    and duplicate slots
   ├─ portability   what a DX7 voice file keeps, changes or cannot carry from each voice
   ├─ performance   one line per performance: slot, name, key mode, the two voices, detune, balance
                    and note shift
   ├─ sysex         the SysEx messages of one dump: one row per message, with offsets
   ├─ counts        one count per dump, for a list of them: how much a set of banks holds
   ├─ micro-tuning  list the records of micro-tuning in a dump
   ├─ key-scaling   list the records of key-scaling in a dump
   ├─ system        list the records of system in a dump
   └─ other         list the records of other in a dump

the instrument (no dump needed)
└─ instrument       what the machine does, and how a sound is named: memory, algorithm, tuning,
                    envelope, scaling, lfo, description, behaviour, sound-type
   ├─ memory        what a voice, a performance and a file are made of
   ├─ algorithm     print the reference sheet of the 32 DX7 algorithms
   ├─ tuning        the intonations a performance can select, or the intonation of one voice
   │  ├─ presets    [DX7II only] the thirteen intonations, with their cent values
   │  └─ voice      how far the carriers of one voice are from equal temperament
   ├─ envelope      how long an envelope lasts, in seconds, and what it looks like
   ├─ scaling       how loud an operator is along the keyboard (keyboard level scaling)
   ├─ lfo           the LFO: its six waveforms, what a speed is worth, and the delay
   │  ├─ waves      the six waveforms of the voice byte, at a speed and a delay
   │  ├─ rates      the speed 0-99 against its frequency
   │  ├─ ramps      the delay against its two phases
   │  └─ voice      the LFO of one voice of a dump
   ├─ description   how a voice is described, in words: the tag, the behaviour, the confidence
   ├─ behaviour     the fourteen axes of behaviour, and the rule behind every word
   └─ sound-type    how the tag is decided: the cells, the neighbourhood, the name

the output (writes files)
└─ convert          convert DX7II voices for a DX7 and report what changes or cannot be carried over
   ├─ banks         one or two 32-voice DX7 banks, loadable by a DX7 or Dexed as a cartridge: the
                    everyday answer, and what `convert FILE` does
   ├─ package       the source and converted banks in one tree: DX7/ with the banks and their
                    reports, DX7II/ with the source and its own, README.txt, all in a folder named
                    after the dump
   ├─ voices        one DX7 voice file per source voice, named after the voice, with its supplement
                    when present; two voices of one name and one content share a file; also a
                    register of the run
   └─ performances  one folder per performance: the voices it plays, and how to play it on a DX7

a software target (takes one .syx file)
└─ recipe           experimental setup instructions for a DX7II performance in Dexed or OPS7
   ├─ dexed         the recipe for Dexed: one instance per active part, one depth and three switches
                    per controller
   └─ ops7          the recipe for OPS7: one instrument, one or two active layers and proposed
                    matrix rows

a search over many dumps (takes a list)
└─ search           which voices of a set of dumps answer a query: a tag, a name, the words of the
                    behaviour

the reference (help, the generated documents and the tool itself)
├─ help             the help of the tool, of one command, or the map of all of them
├─ about            who wrote this tool, where it lives, and how to support it
└─ docs             print a generated reference document (markdown, to stdout)
   ├─ cli           the whole command line (docs/tool/cli.md)
   ├─ algorithms    the 32 algorithms (docs/instrument/dx7-algorithms.md)
   ├─ tuning        the intonations (docs/instrument/microtuning.md)
   └─ check         check the three generated documents against their files (exit 1 if stale)
```

The map reads in six groups:

- **`show`** reads one dump. The kind picks the subject: the summary, the voices,
  the performances, what a DX7 voice file keeps, the raw SysEx messages or the other
  records. It never writes a file.
- **`instrument`** explains the machine without any dump: memory, algorithms,
  tunings, envelopes, keyboard scaling, the LFO, and the words that describe a sound.
- **`convert`** is the one group that writes DX7 files: banks, a package, single
  voices or the voices of each performance, with a register of losses.
- **`recipe`** (experimental) prints setup instructions for Dexed or OPS7. It does
  not operate either program.
- **`search`** finds voices across several dumps by name, sound type or behaviour.
- **`help`, `about`, `docs`** describe the tool itself.

`dxconvey VERB -h` and `dxconvey VERB KIND -h` give the options of each command; the
full reference is [docs/tool/cli.md](docs/tool/cli.md).

## Alpha status and roadmap

**Implemented and tested:** reading and reporting dumps, the reference sheets of the
instrument, and the export of DX7 banks, voices and packages with their registers.
The tests check the software against the documented formats, not against an instrument.

| feature | state in 0.1 |
| --- | --- |
| sound type and behaviour, `--describe`, `search` | **experimental**: estimated from voice parameters, not from listening |
| `recipe` for Dexed and OPS7 | **experimental**: written instructions, not tried inside either program |
| `search` over performances | not available: voices only |
| TX802 and four-operator data | partly recognised, not decoded |
| natural-language interface, persistent catalogue | [roadmap](ROADMAP.md) |
| comparison with DX7 or DX7II hardware | not done |

What may come next is in [ROADMAP.md](ROADMAP.md).

## Other tools

`dxconvey` is not the first tool to handle these dumps. DXconvert, MK2toMK1, Dexed,
DXcompanion, DX7II-Librarian and bipluk each do things it does not, such as editing or
live use with a synth. A dated comparison, with its limits, is in
[docs/tool/other-tools.md](docs/tool/other-tools.md).

## Project principles

- **Explain the patch:** connect the stored settings to how the patch is built and
  how it is programmed to respond, without claiming to have heard it.
- **Explain the export:** report the choices of a porting and what it costs,
  voice by voice, instead of leaving the loss to be discovered on the instrument.
- **Trace claims:** base format descriptions on Yamaha documentation and on
  inspected data, and write down the rule when a value has to be rescaled.
- **Read first:** never rewrite a source file; write output only where asked, and
  never over an existing one.
- **Keep the tool distinct from sound libraries:** this repository is for the
  software, not a patch collection — and no dump is shipped here, because the
  licence of the sounds forbids redistribution. The examples above read a bank
  that is published as a package, and they link it.

The software is licensed under [MIT](LICENSE.md). That license does not apply to
separately published sound files.

## The questions a DX7 owner asks

**Can my DX7 load a DX7II All-Data dump as it is?** A DX7 voice file or 32-voice
bank is the appropriate input, not the complete DX7II memory arrangement. The dump's
VMEM messages already contain the common packed DX7 voice core. Extracting that core
is different from adapting it: `convert` applies the explicit AMS and pitch-EG rules
where needed, and writes a register beside the resulting banks. It does not send MIDI.

**Will the converted voice sound the same?** Acoustic equivalence has not been
verified, and the tool does not promise it. Core voice data is preserved except for
AMS bits and four pitch-EG levels when remapping requires changes. Some supplement
settings have separate DX7 function counterparts; others have no destination, are
inactive, or remain unknown. The register distinguishes those cases instead of
calling every extra setting an audible loss.

**Is there a lossless "save as DX7"?** Not as a general guarantee. Some voices fit
without adaptation under the declared rules; others need remapping or separate
function settings. A DX7 voice file cannot recreate the DX7II performance layer,
user-tuning setup or every supplement feature. The register explains the source
settings and reconstruction limits; a successful export is not a verified acoustic copy.

## Supporting the work

The tool is MIT-licensed and stays free. If you want to support the work
around it — these pages, the notes on the instrument, the open-source
tools — there is a donate button in the **Sponsor** menu of this repository:

- **[Donate with PayPal](https://www.paypal.com/donate/?hosted_button_id=AEV3EVJEUFM32)**

It is a donation, not a purchase: nothing is unlocked, nothing changes in the
license, and no support is promised in exchange. The minimum is 5 EUR, for a
practical reason — below that the PayPal fee takes most of it. The same button
is on the [dxconvey page](https://solyaris.altervista.org/dxconvey.html) and on
the [DX7 collection page](https://solyaris.altervista.org/mesmerism.html).

Buying the DX7II patch banks is a separate thing: those are sound files sold on
the collection page, not funding for this software.

## Questions and corrections

Questions, corrections and objections belong in
[Discussions](https://github.com/solyarisoftware/dxconvey/discussions), in the
**Q&A** category — there the answer that settled it can be marked, and the next
reader finds it instead of asking again. Bugs and defined change requests go to
[Issues](https://github.com/solyarisoftware/dxconvey/issues); see
[CONTRIBUTING.md](CONTRIBUTING.md).

There is no contact address here on purpose. A thread in the open is the same
conversation as a private letter, except that it stays readable.

DX7, DX7II and TX802 are Yamaha trademarks. This project is not affiliated with
Yamaha.
