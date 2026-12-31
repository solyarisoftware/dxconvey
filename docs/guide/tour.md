# A tour of dxconvey

[Back to the README](../../README.md)

Every run below is real: the command line, then what `dxconvey` wrote. The examples
read `alienazi.syx`, a DX7II All Data dump.

## The example bank

> [!NOTE]
> **Use the example bank or bring your own.** I used my `alienazi` bank (Bank 01)
> to produce the outputs below. The bank is free of charge and comes in an encrypted
> archive (`alienazi.zip`). I send the product key by email on request, also free
> of charge. See [where to get the example files](https://solyaris.altervista.org/dxconvey.html#questions)
> on the project website. The key only opens the archive; it is not required by
> `dxconvey`. The bank has its own patch license and is not covered by the software's
> [MIT license](../../LICENSE.md).
>
> You do not need `alienazi` to try the tool. You can run
> `dxconvey show YOUR_FILE.syx` on your own dump or a publicly available DX7 or DX7II
> SysEx bank or voice. To try the performance examples, choose a DX7II All Data dump
> that contains performance data. The output will describe your file, not Bank 01.

**A figure is drawn so that it reads on a page.** The tool's default alphabet for a
curve is the Braille patterns (`U+2800`–`U+28FF`, a 2×4 dot grid per character cell), the
finest grid a terminal can hold — and one a code block here would show as a row of boxes,
because a page cannot be told which font to use and the code font of a Windows browser has
none. Every run below that draws therefore asks for `--glyphs dot`: three thin marks per
cell, made of the punctuation and the box drawing the tables already use, so the figure
survives any font. In a terminal the default stays finer — `dxconvey instrument envelope
--plot` — and `--glyphs block`, a half block per cell, is the third alphabet, for a font
that has the block elements and not the dots.

## The dump, at a glance

One line per question: what the file is, what it holds, and how its programmed
voices transfer to a DX7 voice file.

```console
$ dxconvey show summary alienazi.syx
alienazi.syx  --  12,128 bytes
  DX7II All-Data dump
  contents: 64 voices (2 banks), each a DX7 voice plus its DX7II supplement, 1 performance bank (32)
  not in this dump: micro tuning, fractional key scaling, system set-up

  performances    32 programmed  (25 dual, 5 single, 2 split)
  voices          59 distinct  out of 64 slots: 60 programmed, 4 factory INIT, 1 duplicate content
  used            43 voices  are referenced by the performances (17 programmed voices are not)
  DX7II only      57 of the 60 programmed voices use DX7II settings
  on a DX7        54 lossy · 1 close · 5 exact, of the 60 programmed voices
  tuning           5 performances use micro tuning
```

## The dump, message by message

Each row is one message: `at byte` is where it starts in the file and `size` is
its length. Rows 1-3 and 4-6 are the two halves of the voice bank, each opened
by a Receive Block message; row 7 is the performance bank. Bytes that belong to
no message would have a row of their own.

```console
$ dxconvey show sysex alienazi.syx
  alienazi.syx  ·  12,128 bytes  ·  DX7II All-Data dump

  MESSAGES  7 SysEx messages, in file order
    #  at byte  size  format  content                                            data  checksum
    1        0     7  -       receive block 0x19 0x4D 0x00 (voices 1-32)            3  none
    2        7  1128  0x06    voice supplements, slots 1-32 (AMEM, 32 × 35 B)    1120  ok
    3     1135  4104  0x09    voices, slots 1-32 (VMEM, 32 × 128 B)              4096  ok
    4     5239     7  -       receive block 0x19 0x4D 0x01 (voices 33-64)           3  none
    5     5246  1128  0x06    voice supplements, slots 33-64 (AMEM, 32 × 35 B)   1120  ok
    6     6374  4104  0x09    voices, slots 33-64 (VMEM, 32 × 128 B)             4096  ok
    7    10478  1650  0x7E    performances, slots 1-32 (PMEM, 32 × 51 B + name)  1642  ok

    at byte: where the message starts in the file · size: the whole message,
    F0 to F7 · data: the bytes after the header, without the checksum ·
    Receive Block selects internal voices 1-32 or 33-64 (Yamaha technical
    booklet p. 22)

  (AMEM and VMEM of a half pair slot by slot: `instrument memory map`)
```

## A voice, in full

One voice is six operators: the sheet says the routing, the touch, the controllers
and what a DX7 keeps, the four rates and levels of each operator, and its timing.
`--plots` draws the six envelopes on one time axis. This is the first voice of
`alienazi.syx`.

```console
$ dxconvey show voice alienazi.syx --slot 1 --sheet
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

operator timing at C4; programmed levels, one key-up at 2.66 s for all six
op          R1         R2         R3         R4  after key up
OP6     5.8 ms     2.66 s          - 3 min 48 s  silence in 3 min 48 s
OP5     0.4 ms     0.0 ms     200 ms 3 min 30 s  silence in 3 min 30 s
OP4     1.9 ms     0.0 ms     1.66 s     0.0 ms  silent at key up
OP3     0.1 ms      54 ms     253 ms     0.0 ms  silent at key up
OP2     5.0 ms     0.0 ms     6.0 ms     3.62 s  silence in 3.62 s
OP1     5.4 ms     0.0 ms     405 ms     918 ms  does not reach silence
```

## What changes on a DX7

The voice list gives a verdict; `show portability` explains it. Settings that
already fit are kept apart from adapted values and settings missing from the
DX7 voice file. Controller settings may need separate DX7 function settings;
loading the converted voice alone does not restore them.

```console
$ dxconvey show portability alienazi.syx --slot 1
VOICE 1 · Tabla-3
DX7II → DX7 voice file

portability lossy

unchanged
  amplitude modulation sensitivity (AMS)
    How strongly each operator responds to LFO amplitude modulation.
    OP1: 1 · OP2: 2 · OP3: 2
    These settings already fit the DX7's range; no change is needed.

set by hand on the DX7 (one setting for all voices)
  mod wheel
    The wheel controls EG bias, changing envelope levels.
    EG bias range  64
    On the DX7: range 64 · EG bias.

  after touch
    Key pressure controls pitch modulation.
    pitch modulation range   5
    On the DX7: range 5 · pitch.

no DX7 equivalent
  pitch bend
    The DX7II uses pitch bend mode high.

  after touch
    Key pressure controls pitch bias.
    pitch bias range  24

Loading the converted voice alone will not restore these settings or
controller responses. The values above are parameter settings, not measured
changes in volume or pitch.
```

## What a sound is called

A voice carries no word for what it is, so the tool says what it **imitates**: one
of seventeen tags, from `piano` to `synth`, never a claim about the sound itself.
Beside the tag it writes one phrase of **behaviour**, computed from the bytes on
fourteen axes — attack, body, release, spectrum, brightness, density, lfo_motion,
pitch_arc, lfo_shape, lfo_arrival, feedback, timbre, layering, touch — each a
threshold over the operators, the envelopes and the ratios. No model, no network,
no listening: the same file gives the same phrase every time.

The order is the argument. **The bytes** give the axes, **the axes** give the
behaviour, and **the phrase with the name of the voice** together give the tag — a
name may confirm the reading the bytes allow, or pick another one, but it never
decides against them. The confidence line says who decided: `certain`, `plausible`,
`name-only`, or `-` for a slot that still holds the factory voice.

The law of every axis is one command away (`instrument behaviour`), and so is the
table of the cells that give each tag (`instrument sound-type`, with `--verbose` for
the same table read the other way). This page shows the answer, not the law:

```console
$ dxconvey -q instrument description
SOUND TYPE · the tag the voice imitates, with its subtype and the confidence
BEHAVIOUR · one phrase of what the voice does, in the fourteen axes
rule · which reading of the cell table fired, in that reading's own words
why · the byte behind every adjective, one sentence per group
```

## Searching by the tag

Because the tag is a value and not a sentence, it can be searched: `--type` takes one
of the seventeen names, or one of the eight coarser words a sound library searches —
`--type struck` is the bells, the mallets and the percussion in one filter — and it
repeats. A word that is neither is refused (exit 2, with the page that lists both
levels), and a filter that matched nothing is a fact, not an error (exit 1).

`used` counts performances referring to that slot. `same as slot` identifies
identical voice and supplement contents, not merely identical names. A blank
duplicate-reference cell means no duplicate; zero usage counts stay explicit.

```console
$ dxconvey show voice alienazi.syx --type pad
31 voices (33 factory INIT not listed) · on a DX7: 31 lossy · 21 in performances

slot name        sound type    alg  used  on a DX7  same as slot
──── ──────────  ────────────  ───  ────  ────────  ────────────
   2 Respiri     pad            11     0  lossy
   4 Pulsazioni  pad            21     2  lossy
   5 Alien2000   pad            11     0  lossy
   6 SpacePig 3  pad            32     0  lossy
   9 Framura84   pad             2     1  lossy     24
  11 OpenSpace   pad             5     1  lossy
  13 Monique     pad             5     2  lossy
  17 NubiVacche  pad             5     1  lossy
  18 Gare 2000   pad            17     0  lossy
  19 BlackNoise  pad            27     0  lossy
  20 PazzaOrch1  pad            12     1  lossy
  21 Subatomo    pad            12     1  lossy
  22 PazzaOrch2  pad            12     1  lossy
  24 Framura84   pad             2     0  lossy     9
  26 RadioBot    pad             5     0  lossy
  27 Penombra    pad             5     0  lossy
  28 Incatata    pad            25     1  lossy
  29 Sabato20    pad             4     1  lossy
  30 VentiLenti  pad             6     0  lossy
  32 reversNois  pad            27     0  lossy
  33 carnivori   pad             9     1  lossy
  36 GiorgiCoro  pad             5     3  lossy
  37 ApiCattive  pad             1     1  lossy
  40 DownLife    pad             3     1  lossy
  44 De Chirico  pad            20     1  lossy
  45 moschini    pad             5     1  lossy
  49 lievottoni  pad             5     1  lossy
  54 Dedalo      pad            15     1  lossy
  55 AcquAfrica  pad             5     2  lossy
  57 choralarch  pad             5     2  lossy
  60 scherzavo   pad             5     1  lossy
```

## The performances

A performance combines one or two voices across the keyboard. The list shows
their slots and names, key mode, detune, stored balance and note shift. Active
alternate tunings appear below their rows; `--sheet` explains the full setup.
Neutral detune, balance and note shifts are left blank to highlight changes;
partial shifts such as `0/+24` retain both values. Sheets keep explicit settings.

```console
$ dxconvey show performance alienazi.syx
32 slots · 32 programmed · 25 dual, 5 single, 2 split

slot name                  mode      voice A        voice B        detune  balance  shift A/B
──── ────────────────────  ────────  ─────────────  ─────────────  ──────  ───────  ─────────
   1 PitecantropusErectus  dual      31 Orca Troia  23 Carlo Levi
   2 Antropos spaces       dual       4 Pulsazioni  34 soft wave                        0/+24
   3 sideral space bytes   split C4   7 SpacePig 2  10 SpacePig 5      3?               +12/0
   4 carnivori stupendi    dual      38 stupenda    33 carnivori        6       +1      +12/0
   5 Particelle Subatomo   dual      21 Subatomo    21 Subatomo         6               0/+12
   6 Stati Alterati        dual      35 TIMEWARP    35 TIMEWARP         7             -24/-12
   7 Random crazy sinfony  dual      20 PazzaOrch1  22 PazzaOrch2       4       +6      -2/+2
     tuning 1/4 tone preset 10 · root G · voice B
   8 DeChiricoGialloeNero  dual      44 De Chirico  13 Monique
   9 non morto non vivo    dual      64 OrzoWay     60 scherzavo
  10 Apocalipse noise      single    59 apocalipse  -
  11 Black woman walk      dual       4 Pulsazioni  55 AcquAfrica       4       +3
  12 voci dal sottosuolo   dual      36 GiorgiCoro  40 DownLife         2       +2      -24/0
  13 Lamenti della Terra   dual      15 Laments 3   14 Laments 2        2
     tuning 1/4 tone preset 10 · root C · voices A+B
  14 choralarch Entropia   dual      57 choralarch  36 GiorgiCoro       2               0/-16
  15 extrasensorial act    dual      29 Sabato20    54 Dedalo                   +1      -12/0
     tuning 1/4 tone preset 10 · root C · voices A+B
  16 nubivacche percosse   dual      17 NubiVacche   1 Tabla-3
  17 Time Warp             dual      42 TimeWarp1   42 TimeWarp1                        0/-12
  18 Nuvole serene         split C4  16 Nuvole 2    63 Nuvole 3
     tuning 1/4 tone preset 10 · root C · voices A+B
  19 Incantata, non scema  single    28 Incatata    -                          -14
  20 lieviottoni           single    49 lievottoni  -
  21 architetti cosmici    single    57 choralarch  -                           +2
     tuning 1/4 tone preset 10 · root C · voice A
  22 Fabrizia a Framura    dual      13 Monique      9 Framura84               +10
  23 Tanganika Free        dual      55 AcquAfrica  10 SpacePig 5       5       +7
  24 sono solo insetti     dual      45 moschini    43 Bordone..        5       -3
  25 Enterprise Messages   dual      48 Mr. Spock   10 SpacePig 5       3       -5
  26 pesci del mar salato  dual      34 soft wave    7 SpacePig 2               +7
  27 Colossal sinphony     dual      31 Orca Troia  61 Orca Vacca       3       -5      0/-12
  28 P. Gabriel cymbals    dual      51 CrashPiano  36 GiorgiCoro               +2
  29 Terzo mondo           dual      46 TerzoMondo  46 TerzoMondo       1             +19/+12
  30 TESTOII by Tsukamoto  dual      11 OpenSpace   37 ApiCattive       7               0/+24
  31 Tsukamoto I           dual      56 B.Maderna   52 FidatiDiMe               -6
  32 Tsukamoto II          single    56 B.Maderna   -

detune: dual detune between voice A and voice B (0-7) · balance: volume of
voice A against voice B (-50..+50) · shift A/B: note shift of each voice in
semitones · blank setting: zero, or detune not applicable in single mode ·
split C4: voice B starts at that key · detune with ?: stored in a split,
where its effect is not established · a single plays voice A alone, so it
has no voice B and no detune
```

## A performance, drawn

`--sheet` stops pointing and draws: which voice plays which keys, the sound of each
in words, the panning, the polyphony, the tuning, the switches — and the algorithm of
each voice as a block diagram. This one, the eighteenth, is a split, so the keyboard
is drawn too, band by band.

```console
$ dxconvey show performance alienazi.syx --slot 18 --sheet
PERFORMANCE 18 · Nuvole serene
LAYOUT     split at C4 · Voice A below · Voice B from C4 up
SOUND A    strings · plausible
SOUND B    strings · plausible
BEHAVIOUR  A: slow swell, no end, harmonic, dark, rich, drift, pitch gliding
           B: slow swell, no end, harmonic, dark, rich, drift, no velocity

voice A    16 Nuvole 2             algorithm  5  OP6 on itself
voice B    63 Nuvole 3             algorithm  5  OP6 on itself

MIDI response
  A        mod wheel: pitch 32, amplitude 31, EG bias 99
           after touch: pitch 21, amplitude 45, EG bias 38

timing     each voice's key comes up one second after its slowest carrier
           reaches its sustain level; programmed levels only, live
           velocity/controller offsets not applied
           note-on to silence · same scale for A and B

           ↑ note-on · ↓ note-off
           ─ key held · ╌ release · ┤ silence · ∞ no silence
           intervals, not amplitude; times on the right are from note-on
           positions rounded to the nearest cell

timing A   C3 · simulated note-off at 48.78 s
           0       10      20      30      40     50 s
           ├───────┼───────┼───────┼───────┼───────┤
       OP1 ↑──────────────────────────────────────↓∞  does not reach silence
       OP3 ↑──────────────────────────────────────↓∞  does not reach silence
       OP5 ↑──────────────────────────────────────↓∞  does not reach silence

timing B   C5 · simulated note-off at 48.78 s
           0       10      20      30      40     50 s
           ├───────┼───────┼───────┼───────┼───────┤
       OP1 ↑──────────────────────────────────────↓∞  does not reach silence
       OP3 ↑──────────────────────────────────────↓∞  does not reach silence
       OP5 ↑──────────────────────────────────────↓∞  does not reach silence

settings   balance +0 · split C4 · shift +0/+0
volume     total 99
sliders    CS1 Pitch EG Level 4 (86) on A+B · CS2 OP2 Key velocity (17) on A
switches   EG forced damping off · sustain foot switch A+B · foot switch
           portamento A+B · soft pedal range 0
polyphony  16 notes · A 8 (poly) + B 8 (poly)
pan        on-on · separated, moves both levels · control off
tuning     1/4 tone preset 10 · root C · voice A + voice B · not published

keys       61 keys, C2 to C7, one column per semitone
               C2          C3          C4          C5          C6         C7
           A   ████████████████████████│
           B                           │████████████████████████████████████
                                       ▲ split at C4

level EG   flat: levels 50/50/50/50 (constant level)

algorithms A three 2-operator pairs + B three 2-operator pairs
           both voices use algorithm 5: 22 of 128 voice bytes differ

           A+B · algorithm 5
           ┌─────┐  ┌─────┐  ┌─────┐
           │ OP2 │  │ OP4 │  │ OP6 │◀─╮
           └──┬──┘  └──┬──┘  └──┬──┴──╯
              │        │        │
           ┌──▼──┐  ┌──▼──┐  ┌──▼──┐
           │ OP1 │  │ OP3 │  │ OP5 │
           └──┬──┘  └──┬──┘  └──┬──┘
              └────────┼────────┘
                       ▼
                    OUTPUT
```

## A performance, read

`--describe` says what it sounds like instead of drawing it: the tag of each voice and
how sure it is, one phrase of behaviour, and the bytes behind every axis of that
answer, with what the file cannot say.

```console
$ dxconvey show performance alienazi.syx --slot 1 --describe
PERFORMANCE 1 · PitecantropusErectus

layout     two voices on every key: Orca Troia and Carlo Levi
           performance detune 0

voice A    strings · plausible
           slow swell, no end, harmonic, one layer, drift with a pitch blip

voice B    brass · plausible
           held note, long tail, inharmonic, dark, rich, opening

why A
  envelope attack slow (carrier R1 33 of 99), body swell, a slow attack that
           dies away (L3 0 of 99), release infinite (R4 32, L4 9).
  spectrum carriers at 1.00 times the key. The highest modulator reaches
           4.00 times the key, so balanced.
  density  thin, 1 carrier (OP1) and 5 modulators.
  LFO      a triangle at speed 43 with a delay of 32 — drift, smooth, late.
  pitch    the pitch EG levels (52, 49, 50, 50) at rates (73, 67, 99, 99) —
           blip.
  timbre   static, the modulators ending at L3 28 against the carriers' 0.
  feedback strong (5 of 7).
  layering detuned within this voice.
  touch    after touch, mod wheel, velocity.

why B
  envelope attack instant (carrier R1 67 of 99), body held (L3 99 of 99),
           release long (R4 21, L4 0).
  spectrum carriers at 2 Hz, 105 Hz, 1 Hz fixed (not the key). The highest
           modulator reaches 1.71 times the key, so dark.
  density  rich, 3 carriers (OP5, OP3, OP1) and 3 modulators.
  LFO      a triangle at speed 30 with a delay of 21 — drift, smooth,
           delayed.
  pitch    the pitch EG levels (52, 57, 50, 50) at rates (99, 34, 39, 0) —
           blip.
  timbre   opening, the modulators ending at L3 50 against the carriers' 96.
  feedback strong (5 of 7).
  layering detuned within this voice.
  touch    after touch, mod wheel, velocity.

limits     parameter-based description, not a listening test.
           Controller EG bias has not been measured in level steps.
           Brightness and density are parameter proxies, not acoustic
           measurements; no brightness-in-dB result is available.
```

## The porting, and its register

Two banks land next to the dump, each with the register that names, voice by voice,
what a DX7 keeps and what it does not — the three outcomes of the preamble, one line
per voice. This is `alienazi.syx` itself.

```console
$ dxconvey convert alienazi.syx -o out/
CONVERT  alienazi.syx → out
  2 banks · 64 voices · 9 exact, 1 close, 54 lossy
  pitch EG proportional · 50, 25, 6.25, 3.125

  alienazi_1-32.syx   32 voices · slots 1-32 · the register: alienazi_1-32.txt
  alienazi_33-64.syx  32 voices · slots 33-64 · the register: alienazi_33-64.txt
```

The register opens by saying what it does not claim, and then goes through the
settings voice by voice. These are its opening paragraphs — the file the command
above wrote:

<!-- dxconvey: bank-register -->
```text
alienazi_1-32 — DX7 bank 1 of 2
===============================

- source dump — alienazi.syx
- positions in this bank — 1-32 (DX7II slots 1-32)
- pitch EG table — proportional · 50, 25, 6.25, 3.125
- a voice is identified by its position inside this bank, which is what Dexed, a
  DX7 and any librarian show
- the DX7II slot in parentheses is where it came from: provenance, not position
- what this does not claim
  Only AMS and pitch EG levels are rewritten in the DX7 voice data. The
  register lists settings that a DX7 voice cannot store. Fractional scaling
  and the performance layer are not part of that voice. The result is not a
  verified acoustic copy of the DX7II voice.

- Before you play
  A DX7 keeps one set of function parameters for the whole instrument, while
  a DX7II keeps them per voice. Loading a voice does not restore these
  settings: check them when switching sounds. Controller proposals require
  configuration separately from the voice data; emulator instances need
  target-specific settings. Numeric preservation does not establish acoustic
  equivalence. No parameter change file is written: the values are recorded
  here, not sent.
```

## A reference sheet, and no file needed

The 32 algorithms are the same on every six-operator machine: `instrument algorithm
5` draws one, names its carriers and its feedback, and tells how it sounds.

```console
$ dxconvey instrument algorithm 5
the six-operator line · [both]
  the factory voices named in these notes are the 32 of Yamaha's DX7 ROM1A cartridge; the DX7II's
  VRC banks reuse several of those names with other contents

  algorithm 5  ·  three 2-operator pairs
    carriers    OP1 OP3 OP5
    modulators  OP2 → OP1 · OP4 → OP3 · OP6 → OP5
    feedback    OP6 on itself
    structure   3 stacks of 2: OP2 → OP1, OP4 → OP3, OP6 → OP5

    ┌─────┐  ┌─────┐  ┌─────┐
    │ OP2 │  │ OP4 │  │ OP6 │◀─╮
    └──┬──┘  └──┬──┘  └──┬──┴──╯
       │        │        │
    ┌──▼──┐  ┌──▼──┐  ┌──▼──┐
    │ OP1 │  │ OP3 │  │ OP5 │
    └──┬──┘  └──┬──┘  └──┬──┘
       └────────┼────────┘
                ▼
             OUTPUT

    how it sounds
      Three independent pairs, each a modulator onto its own carrier. Nothing is shared, so the
      result is close to additive synthesis with three coloured partials: each pair can be tuned to
      its own ratio and given its own envelope, and the feedback on OP6 makes the third pair the
      'sawtooth' one. It is the most used and the most forgiving algorithm of the DX7: almost any
      harmonic recipe can be built here, and one pair can be left as a pure sine for the
      fundamental.

    typical sounds
      · organs and flutes with several registrations
      · tubular bells, glockenspiel, celesta: the factory ORCH-CHIME and TUB BELLS use it
      · electric piano: the factory E.PIANO 1 has OP2 at ratio 14.00 modulating OP1 for the tine;
        the other operators are at 1.00
      · two- and three-part additive pads, choirs

    programming it
      Set the pairs to harmonic ratios of the fundamental (1, 2, 3, 4, 6, 8) and shape them with
      their own envelopes; OP2, OP4, OP6 control the brightness of their own pair only. Feedback on
      OP6 turns that pair into a near-sawtooth, which is the fastest route to a rich 'analogue'
      sound on the DX7.

    note
      The DX9 (4 operators) borrowed this one as its algorithm 5.
```

## One envelope, timed

The model turns four rates and four levels into seconds; the figure carries the
note-on, the key-up and the sustain, and the table under it gives every segment:

```console
$ dxconvey instrument envelope --rates 95,60,40,50 --levels 99,85,60,0 --plot --glyphs dot
the six-operator line · [both]
  dB
   0┤.'L1=99           '                                        -
    │.. L2=85          '                                        -
    │.''--..           '                                        -
 -20┤.'     ''-..      '                                        -
    │.'          ''--. 'L3=60                                   -
    │.'               ''''''''''''''''''''''''''''''''''''''''''-.
    │.'                '                                        - '.
 -40┤.'                '                                        -   -.
    │.'                '                                        -    '.
    │.'                '                                        -      -.
 -60┤.'                '                                        -        -.
    │.'                '                                        -         '.
    │.'                '                                        -           -.
    │.'                '                                        -             -.
 -80┤.'                '                                        -              '.
    │.'                '                                        -                -...
    └┴┴────────────────┴────────────────────────────────────────┴─────────────────┴──
             R3                         sustain                         R4
     R1 R2
     0       0.5 s       1 s      1.5 s      2 s       2.5 s      3 s       3.5 s
     ↑ note-on (key down)                                       ↓ note-off (key up)

segment  rate  goes to   distance  duration
R1         95  L1 99   +  50.0 dB  1.2 ms
R2         60  L2 85   -  10.5 dB  49 ms
R3         40  L3 60   -  18.1 dB  801 ms
sustain     -  (held)              2.00 s
R4         50  L4  0   -  61.3 dB  850 ms
note-on: the level jumps at once to -50 dB, where the first rise starts
total 3.70 s (key up at 2.85 s)

  the times are the chip's envelope model (Dexed / msfa), not a measurement of this instrument
  docs/instrument/envelope-generator.md §9
```
