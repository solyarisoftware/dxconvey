---
document_type: "reference"
completeness: "substantial"
completeness_scope: "Six waveforms, speed, delay, depth and effective sensitivity model."
verification: "Local LFO tables, generated curves and regression contracts reviewed."
limitations: "DX7II firmware AMS selection, waveform calibration and controller response remain unverified."
---

# The LFO — one slow oscillator, six waveforms, and what makes a note move

An operator makes the sound; the **low frequency oscillator** is what makes the
sound *move*. A vibrato on the pitch, a tremolo on the level, a "wow" on the
timbre: all three are one slow oscillator read by the six operators of a voice.
It is neither an envelope nor an operator. A DX7 uses a shared LFO;
**[DX7II only]** Multi mode provides independent operation for allocated notes.

Six controls plus `PMS` occupy five packed bytes: `wave`, `speed`,
`delay`, `PMD`, `AMD`, `sync`, with pitch modulation sensitivity
sharing the waveform byte, and the amplitudes' side left per operator, in
`AMS`. On a DX7II one bit stands beside them, in the supplement, and it says
whether the instrument runs **one** LFO or **sixteen**:

> There was only one LFO in the original DX7, so all voices were affected in
> exactly the same way by the LFO settings. In the new DX, there are sixteen
> LFOs, one for each voice. Even though all sixteen LFOs must have the same
> settings, they can now operate independently of each other if the LFO Mode
> parameter is set to Multi. — *DX7II FD/D Owner's Manual, p. 51*

This document is that oscillator: where its six numbers live (§1), what the six
waveforms are and what the signal means (§2), what a speed is worth in hertz
(§3), what the delay does to the first second of a note (§4), how the two depths
are multiplied by the sensitivities (§5), and what key sync and the DX7II mode
bit change (§6).

**What belongs to another document.** This one deliberately stops where the
neighbouring files start:

| the subject | the document |
| --- | --- |
| the operator's side of it: `AMS` per operator, and why the tremolo and EG bias share one path | [`operators.md`](operators.md) §6.4-§6.5 |
| the controllers that move a depth: the `pitch mod` and `amplitude mod` destinations of the wheel, the pedals, the breath and after touch | [`controllers.md`](controllers.md) §3, [`operators.md`](operators.md) §6.5 |
| the third thing a DX7II can read the LFO into: the pan, and its pan EG | [`panning.md`](panning.md) §1 |
| the bytes: the 128-byte voice record and the 35-byte DX7II supplement, field by field | [`dx7ii-sysex-format.md`](dx7ii-sysex-format.md) §5-§6 |
| what a conversion does with what lives only on a DX7II | [`dx7ii-to-dx7-conversion.md`](../tool/dx7ii-to-dx7-conversion.md) §4.2 |
| the words a classifier may put on a moving voice: `#vibrato`, `#drift`, `#tremolo` | [`sound-description.md`](../tool/sound-description.md) §3.2 |

**How the two machines are marked.** **[DX7II only]** means the DX7II FD/D has it
and a DX7 has not; **[both]** is written where a reader has a reason to suspect a
difference. The LFO itself is on both machines and its five bytes are the same
five. The DX7II adds the mode bit of §6 and wider `AMS` fields. The tags on the evidence are the repository's usual ones:
**[official]** Yamaha documentation, **[source]** another reference,
**[verified]** checked against the real dumps, **[open]** still a hypothesis.

**Where to see one.** `python3 -m dxconvey instrument lfo` prints the six waveforms *and draws
them*, two by three in one grid of Braille figures, with what shapes them — the two
depths, the key sync and the single/multi mode — while the
two laws are their own kinds: `python3 -m dxconvey instrument lfo rates` the speed 0-99 in
hertz and in seconds, `python3 -m dxconvey instrument lfo ramps` the delay as the model puts
it together; `python3 -m dxconvey instrument lfo voice FILE.syx --slot N` prints the LFO
of one voice — the only place a file can say what it does with it;
`python3 -m dxconvey instrument lfo voice FILE.syx --slot N --plot` draws the modulation of
that voice — the **vibrato with its axis in cents**, because the model knows what
`PMD` × `PMS` is worth (`PMS_SEMITONES`, §8.6), and the tremolo as the shape of the
carve, because the model has no calibrated dB table for `AMS`; a voice whose LFO is silent on
both sides says so in a line instead of drawing a flat curve; `python3 -m dxconvey instrument lfo rates --plot` draws the speed against the
frequency, and `python3 -m dxconvey instrument lfo ramps 20,50,99 --plot` the delay
against its two phases. Every figure of this document is one of those commands,
written above it.

With `voice --plot`, `--speed` and `--delay` override the figure only: pitch and
amplitude use the same effective timing, including the delay hold and ramp. The
sheet (and `-q` row) still describes the settings stored in the file, just as
`--wave` chooses a shape to draw without rewriting the voice. The dump is not changed.

---

## 0. The LFO in two minutes (for a player)

**What it is.** A DX7 has a shared slow oscillator. **[DX7II only]** Multi mode
provides independent LFO operation for allocated notes, with waveform, speed and depths. It is heard *through* the operators, never on its own: it does not make
a sound, it moves the three things an operator has — the pitch, the level, and
the depth of a modulation. Yamaha's own introduction:

> The Low Frequency Oscillator produces low-frequency sine, saw-tooth or square
> waves, or a SAMPLE/HOLD waveform. The LFO waveform can be used to apply
> vibrato, tremolo or "wow" effects to the voices. — *DX7 Operating Manual, LFO*

**The three things you set.** Everything else in the LFO block is one of these,
or the sensitivity that decides how much of it is heard:

| what you are setting | the parameters | what it decides |
| --- | --- | --- |
| **the shape of the movement** | `wave`, one of six | whether the pitch or the level slides (triangle, sine), steps (square, sample & hold) or sweeps in one direction and jumps back (the two sawtooths) |
| **how fast it moves** | `speed` 0-99: 0.0625 Hz to 47.2 Hz | a drift (under 1 Hz), a vibrato (4-8 Hz), a rough flutter (over 20 Hz) |
| **how much is heard** | `PMD` 0-99 × pitch modulation sensitivity 0-7, `AMD` 0-99 with `AMS` per operator (DX7: 0-3; DX7II: 0-7) | programmed pitch and amplitude modulation depths |

and around them: the **delay**, which is how long the instrument waits before the
movement starts (§4), the **key sync** bit and, on a DX7II, the **mode** bit that
selects shared or independent movement (§6). Two of the conditions
are worth memorising, because they are the usual reason a programmed vibrato is
silent: **`PMD` and `PMS` are multiplied, and so are `AMD` and `AMS`** — a depth
with a zero sensitivity is nothing at all (§5).

**The six waveforms, in a player's words.**

| waveform | what the note does |
| --- | --- |
| **triangle** | up and down evenly: the plainest vibrato and tremolo |
| **sine** | the same movement, rounded at the ends: a little more musical, a little less "swept" |
| **saw down** | slides one way and jumps back: a repeated downward sweep, heard as a fall, not as a wobble |
| **saw up** | the same, upward |
| **square** | two positions and no travelling: an on/off wobble, and on the pitch side a trill-like shudder |
| **sample & hold** | a new random value at every cycle: the "wow" of §2, which is why it is the one waveform that does not sound like a modulation |

**What to keep in mind, as a player.**

* **A vibrato is one setting for the whole voice.** The pitch side reaches all
  six operators with one number (`PMS`), so no operator can have a vibrato of
  its own; the amplitude side is the one that is per operator, and there `AMS` =
  0 means "this operator is not part of the tremolo" (`operators.md` §6.4).
* **The model holds modulation at zero, then fades its depth in over a ramp.**
  The hold and ramp are distinct parts of the delay model (§4).
* **The LFO of a DX7 is one for the whole instrument.** Every note sounding is
  moved by the same oscillator, in lockstep; a DX7II in multi mode gives each
  note its own, which is the difference you hear when you play a chord with a
  wide vibrato (§6).
* **Under about 1 Hz, modulation can read as pitch drift or a breathing level**,
  rather than the usual faster vibrato.

---

## 1. Where the LFO lives in the voice

Five bytes of the 128, plus one bit in the DX7II supplement, plus one number per
operator. The byte layout is `dx7ii-sysex-format.md` §5; here is what each field
does, with the values a file can hold:

| field | where | range | machine | what it is |
| --- | --- | --- | --- | --- |
| speed | byte 112 | 0-99 | [both] | the frequency, low to high (§3) |
| delay | byte 113 | 0-99 | [both] | how long the modulation is held off, and then how fast it comes in (§4) |
| `PMD` | byte 114 | 0-99 | [both] | the depth of the pitch side, multiplied by `PMS` (§5) |
| `AMD` | byte 115 | 0-99 | [both] | the depth of the amplitude side, multiplied by each operator's `AMS` (§5) |
| `LFW` waveform, `LKS` sync, `LPMS` | byte 116 | `\|LPMS(3)\|LFW(3)\|LKS(1)\|` | [both] | three bits of waveform (the six of §2), one bit of key sync, three bits of pitch modulation sensitivity 0-7 |
| `AMS` | the six operator blocks | 0-3 on a DX7, 0-7 on a DX7II | [both] | per operator: who takes part in the tremolo and in the EG bias (`operators.md` §6.4) |
| LFO mode | DX7II supplement, byte 4 bit 2 | single / multi | [DX7II only] | one LFO for every voice, or one per voice (§6) |

Three notes on that table.

* **The waveform field is three bits and the machine names six waveforms**, so
  two values are outside the documented list. Their waveform interpretation
  must not be invented from the representable byte alone.
* **`AMS` is wider on a DX7II** (0-7 instead of 0-3, three bits instead of two)
  and a DX7II keeps it twice: its own field for the parameter is three bits per
  operator in the supplement, and the voice block carries a second field of two bits
  beside it (§5). `convert` remaps 0-7 → 0-3: rule R1 (`remapping-decisions.md`).
* **Only one sensitivity is in the LFO block**: `PMS` shares byte 116 with the
  waveform and the sync bit, and `AMS` lives in each operator's 17 bytes, or in the
  supplement's bytes 1-3. That is why the same LFO block can be loud in one
  voice and inaudible in another.

---

## 2. The six waveforms

The model generates six shapes, and this is all of them, each drawn over two of
its own cycles at the speed the DX7 init voice carries (35, i.e. 5.57 Hz):

<!-- figure: dxconvey instrument lfo waves --wave triangle --plot --no-table --cycles 2 --width 74 --height 10 -->
```text
the six-operator line · [both]
  mod
    1┤                 ⡠⠚⢦⡀                                ⢀⡴⠓⢄                 
     │               ⡠⠊   ⠙⢦⡀                            ⢀⡴⠋   ⠑⢄               
  0.5┤             ⣠⠊       ⠙⢆                          ⡰⠋       ⠑⣄             
     │           ⣠⠞⠁          ⠑⢄                      ⡠⠊          ⠈⠳⣄           
     │         ⢠⠞⠁              ⠑⢄                  ⡠⠊              ⠈⠳⡄         
    0┤       ⢀⠔⠁                 ⠈⠳⣄              ⣠⠞⠁                 ⠈⠢⡀       
     │     ⢀⠔⠁                     ⠈⠳⣄          ⣠⠞⠁                     ⠈⠢⡀     
 -0.5┤   ⢀⡴⠁                         ⠈⠣⡀      ⢀⠜⠁                         ⠈⢦⡀   
     │ ⢀⡴⠋                             ⠈⠢⡀  ⢀⠔⠁                             ⠙⢦⡀ 
   -1┤⡴⠋                                 ⠈⠢⡔⠁                                 ⠙⢦
     └┬────────────────────────────────────┬───────────────────────────────────┬
      0                                 180 ms                            359 ms
      speed 35 · triangle
```
<!-- figure: dxconvey instrument lfo waves --wave "saw down" --plot --no-table --cycles 2 --width 74 --height 10 -->
```text
the six-operator line · [both]
  mod
    1┤                  ⢸⠒⠤⣀                                 ⡟⠲⢤⣀               
     │                  ⢸   ⠉⠲⢤⣀                             ⡇  ⠈⠙⠢⢄⡀           
  0.5┤                  ⢸      ⠈⠙⠲⢄⡀                         ⡇      ⠈⠑⠢⣄⡀       
     │                  ⢸          ⠈⠑⠢⢄⡀                     ⡇          ⠉⠓⠦⣄    
     │                  ⢸              ⠉⠓⠦⣄                  ⡇              ⠉⠒⠤⣀
    0┤⠉⠒⠤⣀              ⡇                  ⠙⠲⢤⣀              ⡇                  
     │    ⠙⠲⢤⣀          ⡇                     ⠈⠑⠢⢄⡀          ⡇                  
 -0.5┤       ⠈⠙⠢⢄⡀      ⡇                         ⠈⠑⠦⣄⡀      ⡇                  
     │           ⠈⠑⠢⣄⡀  ⡇                             ⠉⠓⠦⣀   ⡇                  
   -1┤               ⠉⠓⠦⡇                                 ⠉⠒⠤⡇                  
     └┬────────────────────────────────────┬───────────────────────────────────┬
      0                                 180 ms                            359 ms
      speed 35 · saw down
```
<!-- figure: dxconvey instrument lfo waves --wave "saw up" --plot --no-table --cycles 2 --width 74 --height 10 -->
```text
the six-operator line · [both]
  mod
    1┤               ⣀⡤⠖⡇                                 ⣀⠤⠒⡇                  
     │           ⢀⡠⠔⠋⠁  ⡇                             ⣀⡤⠖⠉   ⡇                  
  0.5┤       ⢀⣠⠔⠊⠁      ⡇                         ⢀⡠⠖⠋⠁      ⡇                  
     │    ⣠⠴⠚⠉          ⡇                     ⢀⡠⠔⠊⠁          ⡇                  
     │⣀⠤⠒⠉              ⡇                  ⣠⠴⠚⠉              ⡇                  
    0┤⠁                 ⢸              ⣀⡤⠖⠋⠁                 ⡇              ⣀⠤⠒⠉
     │                  ⢸          ⢀⡠⠔⠊⠁                     ⡇          ⣀⡤⠖⠋    
 -0.5┤                  ⢸      ⢀⣠⠴⠊⠁                         ⡇      ⢀⡠⠔⠋⠁       
     │                  ⢸   ⣀⠴⠚⠉                             ⡇  ⢀⣠⠔⠊⠁           
   -1┤                  ⢸⠤⠒⠉                                 ⣧⠴⠚⠉               
     └┬────────────────────────────────────┬───────────────────────────────────┬
      0                                 180 ms                            359 ms
      speed 35 · saw up
```
<!-- figure: dxconvey instrument lfo waves --wave square --plot --no-table --cycles 2 --width 74 --height 10 -->
```text
the six-operator line · [both]
  mod
    1┤⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⡇                  ⡏⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⡇                  
     │                  ⡇                  ⡇                 ⡇                  
  0.5┤                  ⡇                  ⡇                 ⡇                  
     │                  ⡇                  ⡇                 ⡇                  
     │                  ⡇                  ⡇                 ⡇                  
    0┤                  ⢸                 ⢸                  ⡇                  
     │                  ⢸                 ⢸                  ⡇                  
 -0.5┤                  ⢸                 ⢸                  ⡇                  
     │                  ⢸                 ⢸                  ⡇                  
   -1┤                  ⢸⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣸                  ⣇⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀
     └┬────────────────────────────────────┬───────────────────────────────────┬
      0                                 180 ms                            359 ms
      speed 35 · square
```
<!-- figure: dxconvey instrument lfo waves --wave sine --plot --no-table --cycles 2 --width 74 --height 10 -->
```text
the six-operator line · [both]
  mod
    1┤     ⢀⡤⠒⠉⠉⠙⠲⢄                             ⢀⠴⠚⠉⠉⠑⠢⣄                        
     │    ⡰⠋       ⠑⣄                         ⢀⡔⠁      ⠈⠳⡀                      
  0.5┤  ⢀⠞          ⠈⢢⡀                      ⣠⠊          ⠘⢆                     
     │ ⣠⠃             ⠱⡀                    ⡰⠁             ⢣⡀                   
     │⡰⠁               ⠘⣄                  ⡜                ⠱⡀                  
    0┤⠁                 ⠈⢆                ⡜⠁                 ⠘⡄               ⢀⠎
     │                   ⠈⢣             ⢀⠎                    ⠈⢆             ⢠⠋ 
 -0.5┤                     ⠱⡄          ⡠⠋                      ⠈⠣⡀          ⡴⠁  
     │                      ⠈⢦⡀      ⢀⠜⠁                         ⠙⢄       ⣠⠎    
   -1┤                        ⠙⠢⢄⣀⣀⡤⠖⠁                             ⠑⠦⣄⣀⣀⠤⠚⠁     
     └┬────────────────────────────────────┬───────────────────────────────────┬
      0                                 180 ms                            359 ms
      speed 35 · sine
```
<!-- figure: dxconvey instrument lfo waves --wave sample\&hold --plot --no-table --cycles 2 --width 74 --height 10 -->
```text
the six-operator line · [both]
  mod
    1┤                                                                          
     │                                                                          
  0.5┤                                                                          
     │                                                                          
     │⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⡆                                    
    0┤                                     ⠓⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒⠒
     │                                                                          
 -0.5┤                                                                          
     │                                                                          
   -1┤                                                                          
     └┬────────────────────────────────────┬───────────────────────────────────┬
      0                                 180 ms                            359 ms
      speed 35 · sample&hold
```

Four things about those figures.

**The signal is not centred on zero: it runs from 0 to 1, and 0.5 is the rest
position.** The two consumers read it as two different deviations, and the
figures plot the one the operator feels:

* the **pitch** side takes `signal - 0.5`, so the curve above is a deviation up
  and down around the note — which is why the vertical axis says `mod` and runs
  from −1 to +1;
* the **amplitude** side takes `1 - signal` and *subtracts* it from the level, so
  the tremolo carves the level down where the curve is **low**, and never adds:
  the operator's programmed level is the ceiling (`operators.md` §5, §6.4).

**Where each waveform turns.** The triangle starts at the bottom of its cycle and
peaks in the middle; the square is high over the first half and low over the
second; the sine starts at its centre and rises. The two sawtooths are the odd
ones, and the model is explicit (`Lfo::getsample`): **`saw down` falls from the
middle of the cycle**, reaches its lowest point half a cycle in, and then starts
again from the top — so the jump is at the middle of the cycle and not at its
beginning. Nothing in the manual says where a sawtooth turns; what the field
does say is which of the two it is. **[open]**

**`sample & hold` is a generator, not a shape.** Its value changes once per cycle
and holds in between, and the values are the model's own eight-bit sequence
(§8.3): the figures here are the model's, not a measurement of a DX7's noise.

**The manual names four waveforms and the machine has six.** The sentence quoted
in §0 (*"sine, saw-tooth or square waves, or a SAMPLE/HOLD waveform"*) counts the
two sawtooths as one and never mentions the triangle, which is the waveform the
init voice carries. The six names the code uses are the six values of the field:
`triangle`, `saw down`, `saw up`, `square`, `sine`, `sample&hold`.

---

## 3. The speed: what a number 0-99 is worth

`dxconvey` uses **hexter's table**, interpolated from Jamie Bullock's
measurements. The largest relative difference between Dexed's `lfoSource`
entries and hexter's table is about 6.41% of the hexter value (speed 84).
This compares **table entries**, not rendered rates. Dexed's phase increment
includes a factor of `4,437,500,000 / 2³²` (about 1.0334). At speed 99 its
49.261084 entry therefore implies about 50.90 Hz before integer rounding.
The following values are the ones used by `dxconvey`:

| speed | frequency | one cycle |
| --- | --- | --- |
| 0 | 0.0625 Hz | 16.0 s |
| 10 | 1.57 Hz | 638 ms |
| 20 | 3.21 Hz | 312 ms |
| 30 | 4.80 Hz | 208 ms |
| 35 (the init voice) | 5.57 Hz | 180 ms |
| 50 | 7.89 Hz | 127 ms |
| 75 | 20.1 Hz | 50 ms |
| 99 | 47.2 Hz | 21 ms |

`python3 -m dxconvey instrument lfo rates` prints all hundred. As a curve, the scale looks
like this — flat at the bottom, and steep from about speed 60 up:

<!-- figure: dxconvey instrument lfo rates --plot --no-table --width 74 --height 10 -->
```text
the six-operator line · [both]
   Hz
   50┤                                                                        ⢀⡠
     │                                                                     ⢀⡠⠒⠁ 
   40┤                                                                  ⡠⠤⠒⠁    
     │                                                               ⢀⡠⠒⠁       
   30┤                                                            ⡠⠔⠒⠁          
   20┤                                                       ⢀⣀⠔⠊⠉              
     │                                                   ⣀⡠⠒⠊⠁                  
   10┤                                             ⣀⣀⣀⠤⠔⠉                       
     │                     ⢀⣀⣀⣀⣀⣀⠤⠤⠤⠤⠤⠤⠒⠒⠒⠒⠒⠒⠒⠉⠉⠉⠉⠉                             
    0┤⣀⣀⣀⡠⠤⠤⠤⠤⠤⠔⠒⠒⠒⠒⠊⠉⠉⠉⠉⠉⠉⠁                                                    
     └┬─────────────────┬──────────────────┬───────────────────────────────────┬
      0                25                 50                                  99
      speed
```

Three things to read out of it.

* **The low half of the scale is where the slow movements live.** Speeds 0-30
  span 0.0625 to 4.8 Hz, i.e. from a sixteen-second cycle to a fifth of a
  second: everything that can be heard as a drift, a breathing or a slow sweep.
  The 4–8 Hz vibrato band covers speeds 26–50 in this table.
* **The last third is fast and steep.** Speed 75 is already above 20 Hz, which is
  beyond a vibrato and into a flutter or a rough edge; a few steps there are a
  large change.
* **The scale is a table, not a formula.** The steps are not equal: between
  speeds 0 and 1 the frequency nearly doubles. From 98 to 99 it rises by
  about 1.18 Hz. Neither software table establishes the contents of a Yamaha ROM.

**What a speed is worth in a *voice*.** Nothing musical is claimed: `speed` is
one number for the whole voice ([both]), it applies to both sides at once — the
vibrato and the tremolo of a voice share the same oscillator. The sensitivities
in §5 affect depth, not speed.

---

## 4. The delay: nothing at all, and then a ramp

The delay is the LFO's own envelope: it decides **when the movement starts**. The
manual is short about it:

> This creates a delay between initial key closure and application of LFO
> modulation. A setting of 0 results in no delay — LFO modulation begins the
> instant a key is pressed — and a setting of 99 creates the longest delay. —
> *DX7 Operating Manual, LFO*

What the model does with that sentence is two phases, and the first of them is
not a fade:

* **the hold**: the modulation is multiplied by zero for a time, so there is no
  movement at all;
* **the ramp**: the depth then comes in *linearly*, from nothing to the value the
  voice programmed.

At delay 1 both phases last about 37 ms. The ramp reaches its maximum of
about 666 ms at **delay 52** and stays there. The hold catches up at **67**
and exceeds the ramp from **68** onwards. Totals are rounded independently:

| delay | nothing for | then a ramp of | in all |
| --- | --- | --- | --- |
| 1 | 37 ms | 37 ms | 74 ms |
| 10 | 53 ms | 56 ms | 109 ms |
| 25 | 102 ms | 111 ms | 213 ms |
| 33 | 148 ms | 167 ms | 315 ms |
| 50 | 313 ms | 333 ms | 646 ms |
| 70 | 735 ms | 666 ms | 1.40 s |
| 90 | 1.71 s | 666 ms | 2.37 s |
| 99 | 2.66 s | 666 ms | 3.33 s |

`python3 -m dxconvey instrument lfo ramps` prints all hundred. The shape of the law, for
three delays, is this:

<!-- figure: dxconvey instrument lfo ramps 20,50,99 --plot --no-table --width 74 --height 10 -->
```text
the six-operator line · [both]
depth
    1┤    ⡇        ⢀⡏                                                         ⢠⠎
     │   ⢰⠁        ⡜                                                        ⢀⡴⠁ 
 0.75┤   ⢸        ⣸⠁                                                       ⣠⠞   
     │   ⡼       ⢰⠃                                                      ⢀⡴⠃    
     │   ⡇      ⢀⡏                                                      ⢠⠎      
  0.5┤  ⢀⡇      ⡞                                                      ⡴⠁       
     │  ⢸      ⡸⠁                                                    ⣠⠎         
 0.25┤  ⢸     ⢰⠃                                                   ⢀⡴⠁          
     │  ⡏    ⢀⡏                                                   ⣠⠏            
    0┤⣀⣀⣇⣀⣀⣀⣀⣞⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⣀⡴⠁             
     └┬─────────────────┬──────────────────┬─────────────────┬─────────────────┬
      0              833 ms             1.67 s            2.50 s          3.33 s
      delay 20  delay 50  delay 99
```

and this is what it does to a note: a fast vibrato at speed 35, held off for
three quarters of a second and then brought in over two thirds of one:

<!-- figure: dxconvey instrument lfo waves --wave sine --speed 35 --delay 70 --plot --no-table --cycles 3 --width 74 --height 10 -->
```text
the six-operator line · [both]
  mod
    1┤                                                              ⣀       ⡜⢣  
     │                                                             ⢰⠁⢇     ⢠⠃⠈⡆ 
  0.5┤                                                    ⢀⠎⢣      ⡇ ⢸     ⢸  ⢣ 
     │                                            ⡠⠲⡄     ⡜  ⡇    ⢸  ⠈⡆    ⡇  ⢸ 
     │                                   ⢀⣀⢤⣀    ⡜⠁ ⠘⡄   ⢠⠃  ⢸    ⡜   ⢇   ⢀⠇  ⠈⡆
    0┤⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⠁  ⠈⠳⢄⣀⠞    ⢱   ⡎    ⡇  ⢀⠇   ⢸   ⢸    ⡇
     │                                                ⢣ ⡰⠁    ⢱  ⢸    ⠈⡆  ⡜    ⢸
 -0.5┤                                                 ⠉⠁     ⠈⡆ ⡇     ⢇  ⡇    ⠘
     │                                                         ⠘⠚      ⢸ ⢸      
   -1┤                                                                  ⢇⠎      
     └┬───────┬────────┬───────┬────────┬────────┬───────┬────────┬───────┬─────
      0    180 ms   359 ms  539 ms   719 ms   898 ms  1.08 s   1.26 s  1.44 s
      speed 35 · sine
```

Four notes.

* **The LFO keeps running while the delay holds it back.** The oscillator's phase
  is not reset by the delay: what is delayed is the *depth*. The consequence is
  that after the ramp the movement does not start from the beginning of its cycle
  — it is already somewhere in the middle of it.
* **The ramp is linear in time, and the hold is a staircase.** The hold's
  increments are packed in the model (`(16 + (a & 15)) << (1 + (a >> 4))`) and the
  ramp has a second, masked one, so some pairs of neighbouring delays differ by a
  millisecond and others by tens; from delay 52 up the ramp is the same 666 ms
  whatever the hold does.
* **A delay of 99 is 3.33 s, and nothing in the manual says so.** The number is
  the model's arithmetic (Dexed's counter, `Lfo::reset`/`getdelay`), not Yamaha's:
  the manual gives 0 and 99 and no seconds. Whether a real DX7 holds and then
  ramps, or fades in from the first instant, is **[open]**.
* **When the delay starts again.** Dexed calls `lfo.keydown()` for a new note
  only if no existing voice has its `keydown` flag set. This tests held keys,
  not whether release tails are audible. The precise hardware retrigger rules
  remain **[open]** on both instruments.

---

## 5. The two depths, and the two sensitivities that scale them

There are two depths and two sensitivities, and the four numbers combine in pairs
— which is the single most useful thing to know before wondering why a
programmed LFO cannot be heard:

```text
   programmed vibrato  = PMD (0-99) scaled by PMS (0-7, the voice)
   programmed tremolo  = AMD (0-99) scaled by AMS (DX7: 0-3; DX7II: 0-7, per operator)
```

* **The pitch side is one setting for the whole voice** ([both]). Its sensitivity
  is `LPMS` in the LFO byte, 0-7, and the manual states what it is for:
  *"This value sets the modulation sensitivity for all operators"*. `PMD` × `PMS`
  = 0 means no programmed vibrato. With nonzero `PMS`, a controller can
  still introduce vibrato even when `PMD` is zero.
* **The amplitude side is one depth and six sensitivities.** `AMD` is the
  voice's, `AMS` is each operator's, so the same tremolo can touch the carriers
  only, the modulators only, or nothing at all — and this is also the sensitivity
  the controller EG bias is scaled by (`operators.md` §6.4-§6.5) **[both]**. An
  operator at output level 0 has no level to carve: its `AMS` is set and the voice
  still has no audible tremolo, which is why the sheet of `instrument lfo voice`
  names only the operators that sound.
* **Which of the two fields the six `AMS` come from, [DX7II only].** A DX7II keeps
  three bits per operator in its supplement and the voice block carries two in a
  second field of its own, and a file usually states both. `dxconvey` reads the
  supplement where it sets a value and the block where it holds 0 — the `or` of rule
  R1 — and the sheet of `instrument lfo voice` and the `lfo_motion` axis of
  `sound-taxonomy.md` §4 read that one map, so neither can describe a voice the other
  does not. Where both fields contributed, the sheet names the operators the block
  supplied, on a line of its own; a column of one source costs no line, because the
  file already says which field it is. A DX7 file carries no supplement and answers
  as it always did.
* **Controllers provide another source of depth.** A
  `pitch mod` assignment on the wheel, the pedals, the breath or after touch is
  *the depth of the pitch side*; an `amplitude mod` assignment is *the depth of
  the amplitude side*. That is `operators.md` §6.5, and it is why a controller
  can seem dead: with the sensitivity at zero the LFO has no path to the operator
  at all.
* **What the tremolo does to a level is subtract.** The model multiplies
  `1 - signal` by the depth, so the operator's programmed level is its ceiling
  and the LFO carves down from there; the vibrato, being a pitch deviation, goes
  both ways (`operators.md` §6.4).

---

## 6. Key sync, and the mode of a DX7II

Two bits, one on each side of the two machines, and they are not the same
question.

**Key sync (`LKS`), one bit of the voice, [both].** It decides whether the shared
LFO's *phase* is reset when a phrase begins. The manual:

> When SYNC is ON LFO modulation begins at the same point in the LFO waveform
> since the LFO is free running in this mode. — *DX7 Operating Manual, LFO*

(the sentence is garbled in the transcription; what it says that can be used is that
with sync on the modulation always begins at the same point of the waveform —
and with sync off the LFO is free running, so a note joins the wave wherever it
happens to be). In the model, `Lfo::keydown()` sets the phase to the middle of
the cycle when the bit is set, and only then; the delay, on the other hand,
restarts at every phrase whether the bit is set or not.

**LFO mode, one bit of the DX7II supplement, [DX7II only].** This is the quote of
the introduction: **single** is one LFO for every voice, exactly as on a DX7 —
so all the notes of a chord are moved together, in the same phase and with the
same waveform — and **multi** is sixteen oscillators, one per voice, each with
its own phase. In the SysEx documentation of the same instrument the address
`0x18 0D` is called *LFO trigger* and holds the same two values; the manual's
panel calls it *LFO Mode*, and `dxconvey` prints it as `mode` in the sheet of a
voice.

Three consequences worth spelling out:

* **Multi allows independent movement.** Staggered notes can enter at
  different phases. Independent operation does not guarantee a phase difference.
* **A DX7 is always in single mode**, and a DX7II file converted to a DX7 loses
  the bit and keeps the single behaviour (`dx7ii-to-dx7-conversion.md` §4.2).
* **Delay retriggering is a separate question.** Independent oscillators
  alone do not prove independent delay counters. `dxconvey` plots a single
  onset, not a sequence of overlapping notes.

---

## 7. What a corpus does with it

The counts of the patches a lab may hold — how many voices program this and
how they do it — are kept beside the corpus they describe, not in this
document, which is about the instrument.
## 8. What is not verified

1. **No measurement of ours.** The speed table is a measurement (Jamie Bullock's,
   interpolated by hexter), and Dexed's table is a second reading of it; the
   waveforms, the delay and the sample & hold sequence are *implementations*. No
   number in this document was measured on a DX7 or a DX7II by this repository.
2. **The absolute depth of each waveform.** The model's signal runs 0..1 and its
   rest position is 0.5; whether a real DX7's square is a full-scale step or a
   half-scale one, and whether its sine is as wide as its triangle, is not
   measured here. What is verified is where the two consumers read the signal
   from — `signal - 0.5` on the pitch side, `1 - signal` on the amplitude side
   **[source: Dexed `dx7note.cc`]** — because that is what decides the *shape* of
   the movement.
3. **The sample & hold sequence.** The model's generator is eight bits with a
   multiplier of 179 and an addend of 17, seeded here from 0; a real DX7's
   sequence and Dexed's initial generator state are not established here. The figures of §2 are therefore reproducible but not a DX7's noise.
4. **Where the phase starts.** That Dexed's key sync resets the phase to the
   *near the middle* of the cycle (`(1U << 31) - 1` before phase advance) is a model detail; the figures here start
   the cycle at 0. Which point of the waveform "the same point" of the manual is,
   is **[open]**.
5. **The delay law, and its seconds.** That the hold is at zero and the ramp is
   linear, and all the times of §4, are the model's arithmetic; the manual gives
   no seconds at all, and whether a real instrument holds and ramps or fades in
   from the first instant is not measured. The staircase of the hold (the packed
   increments) is a model artefact that may not be the instrument's.
6. **Pitch modulation sensitivity is a code, not a semitone value.** The
   model maps it to semitones using hexter's
   `dx7_voice_pms_to_semitones` (`dxconvey.lfo.PMS_SEMITONES`), which is what the
   two models draw as a relative ramp with the unit left out. It is the same choice
   §3 made for the speed, and it costs the models nothing: normalized at `PMS` 1,
   hexter's semitones and Dexed's `pitchmodsenstab` agree within **4.4%** (the
   widest gap at `PMS` 4 and 7).

   | `PMS` | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
   | --- | --- | --- | --- | --- | --- | --- | --- | --- |
   | semitones at `PMD` 99 | 0 | 0.45 | 0.90 | 1.47 | 2.59 | 4.23 | 6.98 | **12.0** |

   The depth is linear in `PMD` — `PMS_SEMITONES[pms] * pmd / 99` — so the table is
   read as the adopted programmed pitch-modulation depth at PMD 99; controller depth is separate, and two things in
   it belong to its author and not to the instrument: the value he measured at
   `PMS` 7 is **11.722111** and the table says **12.0**, a full octave, on purpose;
   and an apparent ~0.1 semitone positive bias in the data is dropped. What the
   table is **not** is a measurement of a DX7II: hexter cites Bullock's
   `TX-data-1/PMD` and `TX-data-2/ENV`.
7. **Values outside the six named waveforms** have no documented waveform
   interpretation; file readability does not establish instrument behaviour.
8. **Which of the two `AMS` fields a DX7II reads.** A DX7II keeps the parameter
   twice: its own field for it is three bits per operator in the supplement, and the
   two bits of the voice block are a second field, not a copy of the first — over the
   voices of a corpus the two disagree in both directions. Which of the two the
   firmware takes when both are set is written in no file, and the conversion
   register says as much (`remapping-decisions.md`, D2). What `dxconvey` reads is its
   own rule and nothing more than that: the supplement where it sets a value, the
   block where it holds 0 — the `or` of R1, so that the sheet, the axis and the
   register agree with each other. **[open]**

---

## 9. Sources

**Yamaha**

* **DX7 Operating Manual**, *Edit Mode*, `LFO`: the waveforms (*"sine, saw-tooth
  or square waves, or a SAMPLE/HOLD waveform"*), `SPEED`, `DELAY` (*"A setting of
  0 results in no delay … a setting of 99 creates the longest delay"*), `PMD` and
  `AMD` (*"separate from the effect of the controllers"*), `SYNC`. Transcription:
  [chipple.net, Edit Mode](https://www.chipple.net/dx7/english/edit.mode.html).
  **[official]**
* **DX7 Operating Manual**, *Edit Mode*, `MOD. SENSITIVITY`: *"Sensitivity to
  pitch moulation is variable from 0 to 7. This value sets the modulation
  sensitivity for all operators"*, the amplitude side per operator, and *"This
  parameter must be greater than 0 before any amplitude or pitch modulation can
  be applied"*. **[official]**
* **DX7 Operating Manual**, *Function Mode*: the controllers, whose `PITCH`,
  `AMPLITUDE` and `EG BIAS` assignments are *depths* of this oscillator (*"The
  amount of LFO modulation applied can be controlled using the modulation wheel,
  foot controller, breath controller or keyboard after touch once appropriate
  WAVE, SPEED, DELAY and KEY SYNC parameters are set"*). Transcription:
  [chipple.net, Function Mode](https://www.chipple.net/dx7/english/function.mode.html).
  **[official]**
* **DX7II FD/D Owner's Manual**, p. 51, the new voice parameters: *"There was
  only one LFO in the original DX7 … In the new DX, there are sixteen LFOs, one
  for each voice … if the LFO Mode parameter is set to Multi"*.
  [PDF](https://spectralplex.com/wp-content/uploads/2019/07/dx7IId-synthesizer-manual.pdf),
  [Yamaha library](https://usa.yamaha.com/files/download/other_assets/7/320817/DX7IIE.PDF).
  **[official]**
* **DX7 MIDI Data Format Sheet** (the same text Dexed ships): the packed byte 116
  of the voice, `|LPMS|LFW|LKS|`, and the ranges of the four parameters around
  it ([abdn copy](https://homepages.abdn.ac.uk/d.j.benson/pages/dx7/sysex-format.txt)).
  **[transcription]**
* **DX7II MIDI System Exclusive information**: the parameter addresses of the
  same fields — `0x01 09` speed, `0x01 0A` delay, `0x01 0B`/`0x01 0C` the two
  depths, `0x01 0D` LFO key sync, `0x01 0E` the waveform, and `0x18 0D` for the
  trigger/mode bit of the supplement
  ([tonmeister transcription](http://www.tonmeister.ca/personal/geoff/emusic/dx7iisysex.html)).
  **[transcription]**

**Measurements and implementations**

* **hexter** (GPL-2.0), `src/dx7_voice_tables.c`: `dx7_voice_lfo_frequency`,
  *"This table converts LFO speed to frequency in Hz. It is based on
  interpolation of Jamie Bullock's measurements"* — the table this document and
  `dxconvey/lfo.py` use (0.062506 Hz to 47.174400 Hz) — and
  `dx7_voice_pms_to_semitones`, the sensitivity table of §8.6.
  **[measurement, second hand]**
* **Dexed / music-synthesizer-for-android** (Apache-2.0): [`source/msfa/lfo.cc`](https://github.com/asb2m10/dexed/blob/master/source/msfa/lfo.cc)
  and `lfo.h` — the six waveforms (`Lfo::getsample`), the speed table
  (`lfoSource`, 0.062541 to 49.261084 Hz), the delay's two increments and its
  32-bit state (`Lfo::reset`, `Lfo::getdelay`: **a hold at zero and then a linear
  ramp**), and `Lfo::keydown` (the phase reset and the delay restart);
  `source/msfa/dx7note.cc` — the two consumers (`(lfo_val - (1<<23))` on the
  pitch side, `(1<<24) - lfo_val` on the amplitude side, which is why the tremolo
  only subtracts); [`source/PluginProcessor.cpp`](https://github.com/asb2m10/dexed/blob/master/source/PluginProcessor.cpp)
  — the shared LFO and the `triggerLfo` check in `keydown` (§4).
  **[tool, primary evidence]**
* **Jamie Bullock**: hexter credits his measurements for both the speed
  interpolation and the pitch sensitivity estimates. **[measurement, second hand]**

**This repository**

* `dx7ii-sysex-format.md` §5 (bytes 112-116) and §6 (the supplement: the mode
  bit, address `0x18 0D`). **[verified]**
* `operators.md` §6.4 (the two sides of the LFO at the operator, `AMS`, the EG
  bias sharing its path) and §6.5 (the controllers as depths).
* `dx7ii-to-dx7-conversion.md` §4.2 (what a DX7II loses on the way to a DX7) and
  `remapping-decisions.md` (rule R1 for `AMS`).
* `sound-description.md` §3.2 (the `#vibrato`, `#drift`, `#tremolo` and `#random`
  tags the counts of §7 quote) and `panning.md` §1 (the LFO as the pan's source).
* `dxconvey/lfo.py` — the model behind every number and figure here (the two
  speed tables, the six waveforms, the delay law, the figure renderer) — and
  `dxconvey/cli.py`, the `lfo` command; `tests/test_lfo.py` reruns each figure of
  this document and compares it with the file.
